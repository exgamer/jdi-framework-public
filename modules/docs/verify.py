#!/usr/bin/env python3
"""Documents check (slot `verify.commands` of module docs, form — `results/docs.md`).

  verify.py <project root> <task key>

`{TASKS}/<key>/docs.md`: filled lines «Reader:» (who, and what they can do after reading) and «Platforms:»; section «Files» — list lines «- `<path>` — <type> — …», type one
of tutorial, how-to, reference, explanation, readme (Diátaxis; Russian «Файлы» accepted too). A listed file not `.md` —
a `note:` line, not checked. In each `.md`, outside code blocks: relative link `[…](path#anchor)` — the file exists, the
anchor is a heading (as on GitHub) or `<a id>`; external link — `https?://host.zone/…` without spaces; a backticked path
with `/`, or a file name with a known extension (`todo.json`) — exists from the project root or the document's folder
(`<…>`, `*`, `{…}` — a pattern, not a path). A code block opens with a language. Structure: a heading level skipped
(`##` → `####`); an empty section (a heading followed by a heading of the same or a higher level, or the end; not
`[Unreleased]` of Keep a Changelog); `TODO`, `TBD`, `FIXME` outside code and link text; a block closes by the same fence char
of at least the opening length; an image with empty alt text `![](…)`; link text «here», «link», «click here» (and Russian
forms). Type `readme` — sections «Install» and «Usage».
Kind (optional, after the type: «— how-to (runbook) —»; by path — `docs/adr/NNNN-*.md` is adr, `CHANGELOG.md` is
changelog): adr — «Status: … — YYYY-MM-DD», sections Context, Considered options (2 or more items), Decision outcome,
Consequences, file `docs/adr/NNNN-<title>.md`; in its folder numbers unique and without gaps, `README.md` (if any) names
each; runbook — What it means, Diagnose, Mitigate, Escalate; postmortem — Impact, Timeline (UTC), Causes, «Action items»
table with Owner, Due (ISO date), Tracker filled; onboarding — «Goal:», Access as the first stage, First task; runbook
and onboarding — «Owner:» and «Last checked: YYYY-MM-DD» (not after today, `DOCS_TODAY`) above the first section;
changelog — `## [Unreleased]` first, `## [x.y.z] - YYYY-MM-DD` (`[YANKED]` allowed) newest first, `###` groups only
Added, Changed, Deprecated, Removed, Fixed, Security in this order, `[x.y.z]: https://…` for each version. A block «```<lang> run» (bash, sh, python) runs on a temporary copy of the project (no `.git`), from its root,
60 s; the next block «```text output» — its expected output (stdout and stderr, trimmed; a line `...` — any lines).
Commands belong to the project: run only in a project you trust, like its tests.
Exit: 0 — clean; 1 — findings as `file:line: message`; 2 — no `docs.md` or file list.
"""
import datetime
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "lang"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from terms import en, forms, is_term, starts  # noqa: E402
import workdir  # noqa: E402 — the task folder

LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]*)(?:\s+\"[^\"]*\")?\)|<(https?://[^>]*)>")
URL = re.compile(r"https?://[\w-]+(\.[\w-]+)+(:\d+)?(/\S*)?")
EXT = r"\.(?:md|json|ya?ml|toml|py|sh|js|ts|go|php|txt|env|ini|cfg|conf|lock|sql|csv|xml|html|css)"
PATH = re.compile(r"`([\w.-]+(?:/[\w.-]+)+/?|[\w-][\w.-]*" + EXT + r")`")
TYPES = ("tutorial", "how-to", "reference", "explanation", "readme")
LEFTOVER = re.compile(r"\b(TODO|TBD|FIXME)\b")
NO_ALT = re.compile(r"!\[\s*\]\(")
VAGUE = re.compile(r"(?<!!)\[\s*(here|click here|this|link|this link|read more|здесь|тут|сюда|ссылка|по ссылке)\s*\]\(", re.I)
FENCE = re.compile(r"\s*(```+|~~~+)(.*)$")
UNRELEASED = re.compile(r"#{1,6}\s+\[?unreleased\]?\s*$", re.I)  # Keep a Changelog: may be empty
LINK_TEXT = re.compile(r"(?<!!)\[[^\]]*\]\([^)]*\)")
RUN = {"bash": ["bash", "-c"], "sh": ["sh", "-c"], "shell": ["sh", "-c"], "python": [sys.executable, "-c"]}
DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
ADR_FILE = re.compile(r"(\d{4})-[\w.-]+\.md$")
VERSION = re.compile(r"\[(\d+)\.(\d+)\.(\d+)(?:-([\w.]+))?\] - (\S+)( \[YANKED\])?$")
GROUPS = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
# kind → (H2 heading terms it must have, rule quoted in a finding); a heading matches by prefix after a stage number
KINDS = {
    "adr": (("docs.kind.context", "docs.kind.options", "docs.kind.decision", "docs.kind.consequences"),
            "ADR: status with date, context, two or more options, decision, consequences (checklist.md#adr)"),
    "runbook": (("docs.kind.means", "docs.kind.diagnose", "docs.kind.mitigate", "docs.kind.escalate"),
                "Runbook: what the alert means and its impact, diagnose steps, mitigation, escalation (checklist.md#runbook)"),
    "postmortem": (("docs.kind.impact", "docs.kind.timeline", "docs.kind.causes", "docs.kind.actions"),
                   "Postmortem: impact in numbers; UTC timeline; trigger and contributing factors; action items with "
                   "owner, due date, tracker link (checklist.md#postmortem)"),
    "onboarding": (("docs.kind.access", "docs.kind.first_task"),
                   "Onboarding: a goal, ordered stages, access requests first, a first task (checklist.md#onboarding)"),
    "changelog": ((), "Changelog: `[Unreleased]` on top, version with ISO date, Keep a Changelog groups (checklist.md#changelog)"),
}
OWNED = ("runbook", "onboarding")  # checklist.md#owner: a fast-ageing document names its owner and the last check date


def slug(title):
    s = re.sub(r"<[^>]+>", "", title).strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"\s", "-", s)


def anchors(path):
    text = path.read_text(encoding="utf-8")
    out, seen = set(re.findall(r"<a id=\"([^\"]+)\"", text)), {}
    for t in re.findall(r"^#{1,6}\s+(.+?)\s*#*$", text, re.M):
        s = slug(t)
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(s if n == 0 else f"{s}-{n}")
    return out


def fence(line, opened):
    """(event, state): `open`, `close` or None; a block closes only by the same char, at least as long, no info string."""
    m = FENCE.match(line)
    if not m:
        return None, opened
    if opened is None:
        return "open", m.group(1)
    if m.group(1)[0] == opened[0] and len(m.group(1)) >= len(opened) and not m.group(2).strip():
        return "close", None
    return None, opened


def blocks(lines):
    """[(start line, lang, flags, text)] of fenced code blocks."""
    out, cur, opened = [], None, None
    for i, line in enumerate(lines, 1):
        m, opened = fence(line, opened)
        if m == "open":
            info = FENCE.match(line).group(2).split()
            cur = (i, info[0].lower() if info else "", [x.lower() for x in info[1:]], [])
        elif m == "close":
            out.append(cur[:3] + ("\n".join(cur[3]),))
            cur = None
        elif cur is not None:
            cur[3].append(line)
    return out


def same(got, want):
    """Output matches the expected block; a line `...` matches any lines."""
    rx = r"\n".join(".*?" if ln.strip() in ("...", "…") else re.escape(ln.rstrip()) for ln in want.strip().split("\n"))
    return re.fullmatch(rx, "\n".join(ln.rstrip() for ln in got.strip().split("\n")), re.S) is not None


def run_examples(root, rel, lines, copy):
    errors, found = [], blocks(lines)
    for k, (i, lang, flags, code) in enumerate(found):
        if "run" not in flags:
            continue
        if lang not in RUN:
            errors.append(f"{rel}:{i}: a runnable block — only {', '.join(RUN)}")
            continue
        if copy[0] is None:
            copy[0] = Path(tempfile.mkdtemp(prefix="docs-run-")) / "p"
            shutil.copytree(root, copy[0], ignore=shutil.ignore_patterns(".git"), symlinks=True)
        try:
            r = subprocess.run(RUN[lang] + [code], cwd=copy[0], capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            errors.append(f"{rel}:{i}: example did not finish in 60 s")
            continue
        nxt = found[k + 1] if k + 1 < len(found) else None
        if r.returncode:
            errors.append(f"{rel}:{i}: example exit {r.returncode}: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")
        elif nxt and "output" in nxt[2] and not same(r.stdout + r.stderr, nxt[3]):
            got = (r.stdout + r.stderr).strip().splitlines()
            errors.append(f"{rel}:{nxt[0]}: expected output differs from the run: «{got[0] if got else ''}» …")
    return errors


def structure(rel, i, line, heads, last, errors):
    """Heading levels and empty sections: `heads` — open headings [level, line, has text]; returns the last level."""
    h = re.match(r"(#{1,6})\s+\S", line)
    if not h:
        if line.strip():
            for x in heads:
                x[2] = True
        return last
    level = len(h.group(1))
    if last and level > last + 1:
        errors.append(f"{rel}:{i}: heading level skipped: h{last} → h{level}")
    while heads and heads[-1][0] >= level:
        _, at, text = heads.pop()
        if not text:
            errors.append(f"{rel}:{at}: empty section — no text before the next heading")
    for x in heads:
        x[2] = True
    heads.append([level, i, bool(UNRELEASED.match(line))])
    return level


def today():
    v = os.environ.get("DOCS_TODAY", "")
    return datetime.date.fromisoformat(v) if v else datetime.date.today()


def iso(s):
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def heads_of(lines):
    """[(line, level, text)] of headings outside code blocks."""
    out, opened = [], None
    for i, line in enumerate(lines, 1):
        event, opened = fence(line, opened)
        if event or opened:
            continue
        m = re.match(r"(#{1,6})\s+(.+?)\s*#*$", line)
        if m:
            out.append((i, len(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2)).strip()))
    return out


def body(lines, heads, at):
    """Lines of the section whose heading is at line `at` (to the next heading of the same or a higher level)."""
    level = next(lv for i, lv, _ in heads if i == at)
    end = next((i for i, lv, _ in heads if i > at and lv <= level), len(lines) + 1)
    return lines[at:end - 1]


def line_with(lines, key):
    """(line number, text after the term) of the first line holding `<term>`; (None, "") — none."""
    for i, ln in enumerate(lines, 1):
        for f in forms(key):
            k = ln.find(f)
            if k >= 0 and (k == 0 or not ln[k - 1].isalnum()):
                return i, ln[k + len(f):]
    return None, ""


def semver(m):
    pre = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in (m.group(4) or "").split(".") if x)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), 0 if pre else 1, pre)


def check_changelog(rel, lines, heads):
    """Keep a Changelog (guides/changelog.md): `[Unreleased]` first, `## [x.y.z] - YYYY-MM-DD` newest first, groups of
    the six in order, a version link at the bottom for each version."""
    errors, rule = [], KINDS["changelog"][1]
    h2 = [(i, t) for i, lv, t in heads if lv == 2]
    if not h2 or not UNRELEASED.match("## " + h2[0][1]):
        errors.append(f"{rel}:{h2[0][0] if h2 else 1}: the first version section is not `## [Unreleased]` — "
                      "«Section `## [Unreleased]` at the top collects changes before a release» (guides/changelog.md)")
    last, versions = None, []
    for i, text in h2:
        if UNRELEASED.match("## " + text):
            continue
        m = VERSION.fullmatch(text)
        if not m:
            errors.append(f"{rel}:{i}: version heading «{text}» — `## [1.4.0] - 2026-03-01`, the version and an ISO 8601 "
                          f"date (guides/changelog.md; {rule})")
            continue
        if not iso(m.group(5)):
            errors.append(f"{rel}:{i}: date «{m.group(5)}» is not ISO 8601 YYYY-MM-DD ({rule})")
        key = semver(m)
        if last is not None and key >= last:
            errors.append(f"{rel}:{i}: version {text.split(']')[0][1:]} is not older than the one above — "
                          "«Newest version first» (guides/changelog.md)")
        last = key
        versions.append(text.split("]")[0][1:])
    pos = -1
    for i, lv, text in heads:
        if lv == 2:
            pos = -1
        elif lv == 3:
            g = next((k for k, x in enumerate(GROUPS) if text.lower() == x.lower()), None)
            if g is None:
                errors.append(f"{rel}:{i}: group «{text}» — only {', '.join(GROUPS)} (guides/changelog.md)")
            elif g <= pos:
                errors.append(f"{rel}:{i}: group «{text}» out of order — «Groups in this order: "
                              f"{', '.join(GROUPS)}» (guides/changelog.md)")
            else:
                pos = g
    links = set(re.findall(r"^\[([^\]]+)\]:\s*https?://\S+", "\n".join(lines), re.M))
    errors += [f"{rel}:1: no version link `[{v}]: https://…` at the bottom — «Version links at the bottom» "
               "(guides/changelog.md)" for v in versions if v not in links]
    return errors


def check_kind(root, rel, kind, lines):
    """Required sections and lines of a document kind (KINDS, `results/<kind>.md`)."""
    errors, (need, rule), heads = [], KINDS[kind], heads_of(lines)
    if kind == "changelog":
        return check_changelog(rel, lines, heads)
    h2 = [(i, re.sub(r"^\d+[.)]?\s*", "", t)) for i, lv, t in heads if lv == 2]
    found = {k: next((i for i, t in h2 if starts(t, k)), None) for k in need}
    errors += [f"{rel}:1: {kind} without section «{en(k)}» — {rule}" for k, at in found.items() if at is None]
    if kind == "adr":
        at, rest = line_with(lines, "docs.status")
        if at is None or not DATE.search(rest):
            errors.append(f"{rel}:{at or 1}: no line «{en('docs.status')} <status> — <YYYY-MM-DD>» — «**Status**: "
                          "proposed, accepted, rejected, deprecated, superseded by ADR-NNNN. Plus the date.» (guides/adr.md)")
        if not ADR_FILE.search(rel) or "/adr/" not in "/" + rel:
            errors.append(f"{rel}:1: ADR file not `docs/adr/NNNN-<short-title>.md` (guides/adr.md#form)")
        at = found.get("docs.kind.options")
        if at and sum(bool(re.match(r"\s*(?:\d+[.)]|[-*+])\s+\S", ln)) for ln in body(lines, heads, at)) < 2:
            errors.append(f"{rel}:{at}: «{en('docs.kind.options')}» has fewer than two options — «at least two real "
                          "ones, each with pros and cons» (guides/adr.md)")
    if kind == "postmortem":
        at = found.get("docs.kind.timeline")
        if at and "utc" not in next(t for i, t in h2 if i == at).lower():
            errors.append(f"{rel}:{at}: timeline heading without UTC — «**Timeline** in UTC» (guides/operations.md#postmortem)")
        at = found.get("docs.kind.actions")
        if at:
            rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in body(lines, heads, at)
                    if ln.lstrip().startswith("|")]
            head = rows[0] if rows else []
            col = {k: next((n for n, c in enumerate(head) if is_term(c, k)), None)
                   for k in ("docs.col.owner", "docs.col.due", "docs.col.tracker")}
            if not rows or None in col.values():
                errors.append(f"{rel}:{at}: «{en('docs.kind.actions')}» — a table with columns Owner, Due, Tracker — "
                              "«each has an owner, a due date, a priority and a tracker link» (guides/operations.md#postmortem)")
            else:
                for n, r in enumerate(rows[1:], 1):
                    if set("".join(r)) <= set("-: "):
                        continue
                    cell = lambda k: r[col[k]] if col[k] < len(r) else ""  # noqa: E731
                    bad = [en(k) for k in ("docs.col.owner", "docs.col.tracker") if not cell(k)]
                    bad += [] if iso(cell("docs.col.due")) else [en("docs.col.due") + " (YYYY-MM-DD)"]
                    if bad:
                        errors.append(f"{rel}:{at}: action item «{r[0]}» without {', '.join(bad)} — «each has an owner, "
                                      "a due date, a priority and a tracker link» (guides/operations.md#postmortem)")
    if kind == "onboarding":
        at, rest = line_with(lines, "docs.goal")
        if at is None or not rest.strip():
            errors.append(f"{rel}:1: no line «{en('docs.goal')} <what you can do at the end>» — «The goal is stated» "
                          "(guides/onboarding.md#path)")
        if found.get("docs.kind.access") and h2 and h2[0][0] != found["docs.kind.access"]:
            errors.append(f"{rel}:{found['docs.kind.access']}: access is not the first stage — «Access requests … start "
                          "it first» (guides/onboarding.md#path)")
    if kind in OWNED:
        top = lines[:max(1, (h2[0][0] if h2 else len(lines)))]
        o, rest = line_with(top, "docs.owner")
        c, when = line_with(top, "docs.checked")
        d = iso(DATE.search(when).group(1)) if DATE.search(when) else None
        if o is None or not re.match(r"\s*[^\s.<]", rest):
            errors.append(f"{rel}:1: no line «{en('docs.owner')} <team>» at the top — «A fast-ageing document (runbook, "
                          "onboarding, setup) names its owner and the last check date» (checklist.md#owner)")
        if c is None or d is None:
            errors.append(f"{rel}:{c or 1}: no «{en('docs.checked')} <YYYY-MM-DD>» at the top — «A fast-ageing document "
                          "(runbook, onboarding, setup) names its owner and the last check date» (checklist.md#owner)")
        elif d > today():
            errors.append(f"{rel}:{c}: «{en('docs.checked')}» {d} is in the future (checklist.md#owner)")
    return errors


def adr_folder(root, folder):
    """ADR numbers in `folder` (guides/adr.md): unique, no gaps («numbers in order, never reused»); the index
    `README.md`, when present, names each ADR («number, title, status»)."""
    errors, nums = [], {}
    for f in sorted(folder.glob("*.md")):
        m = re.match(r"(\d{4})-", f.name)
        if m:
            nums.setdefault(int(m.group(1)), []).append(f)
    rel = lambda f: f.relative_to(root).as_posix()  # noqa: E731
    for n, fs in sorted(nums.items()):
        if len(fs) > 1:
            errors.append(f"{rel(fs[1])}:1: ADR number {n:04d} used twice ({', '.join(f.name for f in fs)}) — «numbers in "
                          "order, never reused» (guides/adr.md#form)")
    have = sorted(nums)
    for a, b in zip(have, have[1:]):
        if b != a + 1:
            errors.append(f"{rel(nums[b][0])}:1: ADR numbers skip {a + 1:04d}…{b - 1:04d} — «numbers in order» "
                          "(guides/adr.md#form)")
    index = folder / "README.md"
    if index.is_file():
        text = index.read_text(encoding="utf-8")
        for n, fs in sorted(nums.items()):
            if not any(f.name in text for f in fs) and not re.search(r"(?<!\d)0*" + str(n) + r"(?!\d)", text):
                errors.append(f"{rel(index)}:1: the index does not name ADR {fs[0].name} — «Keep an index: "
                              "`docs/adr/README.md` — number, title, status» (guides/adr.md#life)")
    return errors


def check(root, rel, kind, copy, sort=None):
    path, errors, opened = root / rel, [], None
    lines = path.read_text(encoding="utf-8").split("\n")
    heads, last = [], 0
    for i, line in enumerate(lines, 1):
        event, opened = fence(line, opened)
        if event:
            if event == "open" and not FENCE.match(line).group(2).strip():
                errors.append(f"{rel}:{i}: code block without a language")
            for x in heads:
                x[2] = True
            continue
        if opened:
            continue
        last = structure(rel, i, line, heads, last, errors)
        prose = re.sub(r"`[^`]*`", "", line)
        marker = LEFTOVER.search(LINK_TEXT.sub("", prose))
        if marker:
            errors.append(f"{rel}:{i}: «{marker.group(1)}» left in the text")
        if NO_ALT.search(prose):
            errors.append(f"{rel}:{i}: image without alt text")
        if VAGUE.search(prose):
            errors.append(f"{rel}:{i}: link text «{VAGUE.search(prose).group(1)}» does not name the target")
        for target, auto in LINK.findall(line):
            target = target or auto
            if re.match(r"[a-z]+:", target):
                if target.startswith(("http://", "https://")) and not URL.fullmatch(target):
                    errors.append(f"{rel}:{i}: URL «{target}» not in the format https://host.zone/path")
                continue
            file, _, anchor = target.partition("#")
            dest = (path.parent / file).resolve() if file else path
            if file and not dest.exists():
                errors.append(f"{rel}:{i}: link to «{file}» — no such file")
            elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
                errors.append(f"{rel}:{i}: no anchor «#{anchor}» in {file or rel}")
        for p in PATH.findall(re.sub(r"\[[^\]]*\]\([^)]*\)", "", line)):
            if not (root / p).exists() and not (path.parent / p).exists():
                errors.append(f"{rel}:{i}: path `{p}` — not in the project")
    errors += [f"{rel}:{at}: empty section — no text before the next heading" for _, at, text in heads if not text]
    if kind == "readme":
        heads = re.findall(r"^#{2,3}\s+(.+)", "\n".join(lines), re.M)
        errors += [f"{rel}:1: README without section «{en(k)}»" for k in ("docs.install", "docs.usage")
                   if not any(starts(h, k) for h in heads)]
    if sort:
        errors += check_kind(root, rel, sort, lines)
    return errors + run_examples(root, rel, lines, copy)


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    try:
        lst = (workdir.task_dir(root, sys.argv[2]) / "docs.md").relative_to(root).as_posix()
    except ValueError as e:
        print(f"verify.py: {e}")
        return 2
    if not (root / lst).is_file():
        print(f"no {lst} — nothing to check")
        return 2
    files, section, errors, notes = [], "", [], []
    text = (root / lst).read_text(encoding="utf-8")
    for key, what, why in (("docs.reader", "<who, and what they can do after reading>", " (checklist.md#reader)"),
                           ("docs.platforms", "<OS, shell>", "")):
        if not any(ln.startswith(f) and ln[len(f):].strip() for ln in text.split("\n") for f in forms(key)):
            errors.append(f"{lst}:1: no line «{en(key)} {what}»{why}")
    for i, line in enumerate(text.split("\n"), 1):
        if line.startswith("## "):
            section = line[3:].strip()
        elif is_term(section, "docs.section.files") and line.startswith("- "):
            m = re.search(r"`([^`]+)`", line)
            kind = next((t for t in TYPES if re.search(r"—\s*" + t + r"\b", line, re.I)), None)
            given = re.search(r"—\s*(?:" + "|".join(TYPES) + r")\s*\(([\w-]+)\)", line, re.I)
            path = m.group(1) if m else ""
            sort = (given.group(1).lower() if given else "adr" if re.search(r"(?:^|/)adr/\d{4}-[^/]+\.md$", path)
                    else "changelog" if path.rsplit("/", 1)[-1].lower() == "changelog.md" else None)
            if not m or not (root / m.group(1)).is_file():
                errors.append(f"{lst}:{i}: no file {m.group(1) if m else '(path not in backticks)'}")
            elif not kind:
                errors.append(f"{lst}:{i}: no document type «— {' | '.join(TYPES)} —»")
            elif sort and sort not in KINDS:
                errors.append(f"{lst}:{i}: kind «{sort}» — one of {', '.join(KINDS)} (results/<kind>.md)")
            elif not m.group(1).endswith(".md"):
                notes.append(f"note: {m.group(1)} — not .md, not checked")
            else:
                files.append((m.group(1), kind, sort))
    if not files and not errors:
        print(f"{lst}: section «{en('docs.section.files')}» has no .md file — nothing to check")
        print("\n".join(notes))
        return 2
    copy = [None]
    try:
        for f, kind, sort in files:
            errors += check(root, f, kind, copy, sort)
        for folder in sorted({(root / f).parent for f, _, sort in files if sort == "adr"}):
            errors += adr_folder(root, folder)
    finally:
        if copy[0] is not None:
            shutil.rmtree(copy[0].parent, ignore_errors=True)
    for e in errors + notes:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
