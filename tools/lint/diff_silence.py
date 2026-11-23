#!/usr/bin/env python3
"""Silenced checks in a diff (`core/principles.md`, "Honest result"; tag `check-silenced`) — by parsing text.

    python3 tools/lint/diff_silence.py <project> --base REV [--sub <subproject>] [--stack <stack or profile>]

Looks only at **added lines** of the diff against the revision (`git diff`) and new task files (not in git — whole).
Does not run without `--base`: a full run is not a diff, old project suppressions are not task findings. Called from
`tools/lint/lint.py` with `--base` (silence profiles of the stack chain). With `--sub` (monorepo) — only subproject files
and analyzer configs of the profile's `SUB_ROOT` in the project root and the subproject. Without `--stack` — profiles of all stacks.

This is the mechanism; what counts as silencing is decided by the language **silence profile**: the `SILENCE` attribute of
the `lint.engine` slot file (stack engine or SDK module profile) — a Python module with fields:
- `FILES` — {file kind: (file name regex, `"code"` or `"config"`)}; `config` comments are `#`, parsed by indentation
  (YAML, neon);
- `MARKERS` — marker regexes removed from the reason text; `NOT_REASON` — a comment line with them is not a reason for
  the next line; `DOC_TAG` — a docblock line with a tag, not a reason (or `None`);
- `code_findings(lines, added, path, kind, h)` — findings in code [(line, text)]; `h` — core helpers
  (`h.explained(lines, i)`, `h.message(lines, i, regex)`, `h.WORD`);
- `CONFIG` — {config kind: (block keys where an entry disables a check; `weaken(key, value, lines, old_text)` →
  finding text or `None`)}; `SUB_ROOT` — config kinds also looked at in the project root with `--sub`.
Profile rules (name — in the modules' `lint/RULES.md` tables, column "Config rule") — in its docstring.
A reason is a comment with text on the same line or right above: a line marker — a `//`/`#` comment above, a tag inside a
docblock — the docblock line above, an attribute under a docblock — the docblock's last paragraph (`prev_comment_reason`);
for a config entry — also on its
parent (list item, block key) if that is added in the diff too. Exit code: 0 — clean, 1 — findings, 2 — git failed.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
from terms import en  # noqa: E402

TAG = "check-silenced"
WORD = re.compile(r"[^\W\d_]{3,}")  # a reason word: 3+ letters (any alphabet)
KEY = re.compile(r"^\s*(?:-\s+)?([\w.-]+)\s*:(?:\s|$)")


def git(project: Path, *args):
    return subprocess.run(["git", *args], cwd=project, capture_output=True, text=True)


def added_lines(project: Path, base: str):
    """{file: set of added line numbers} — diff with the revision and new files (not in git) whole; paths relative to `project`."""
    d = git(project, "diff", "-U0", "--no-color", "--no-ext-diff", "--relative", "--diff-filter=ACMR", base, "--", ".")
    if d.returncode:
        print(f"silence: git diff {base} failed — {d.stderr.strip()}", flush=True)
        return None
    out, path, line = {}, None, 0
    for row in d.stdout.splitlines():
        if row.startswith("+++ "):
            path = row[6:] if row.startswith("+++ b/") else None
            continue
        m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", row)
        if m:
            line = int(m.group(1))
            continue
        if path and row.startswith("+"):
            out.setdefault(path, set()).add(line)
            line += 1
    for f in git(project, "ls-files", "--others", "--exclude-standard", "--", ".", ":!.jdi").stdout.splitlines():
        p = project / f
        if p.is_file():
            try:
                n = len(p.read_text(encoding="utf-8").splitlines())
            except UnicodeDecodeError:
                continue
            out[f] = set(range(1, n + 1))
    return out


def kind(path: str, profiles):
    """(profile, file kind, parsing `code`/`config`) by file name — the first profile whose `FILES` knows it; else None."""
    name = Path(path).name
    for prof in profiles:
        for k, (pattern, style) in prof.FILES.items():
            if re.search(pattern, name):
                return prof, k, style
    return None


def comment_text(line: str, style: str) -> str:
    """Comment text in the line (without comment markers); empty — no comment."""
    s = line.strip()
    if style == "config":
        m = re.search(r"(?:^|\s)#\s?(.*)$", line)
        return m.group(1) if m else ""
    for start in ("//", "/*", "*", "#"):
        if s.startswith(start) and not s.startswith("#["):
            return s.lstrip("/*#").rstrip("*/ ")
    m = re.search(r"(?://|/\*|(?<!\S)#(?!\[))\s*(.*?)(?:\*/)?\s*$", s)
    return m.group(1) if m else ""


def has_reason(text: str, prof) -> bool:
    """A reason is text with at least one word besides the profile's silence markers."""
    for marker in prof.MARKERS:
        text = marker.sub(" ", text)
    return bool(WORD.search(text))


def prev_nonblank(lines, i):
    j = i - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    return j


def prev_comment_reason(lines, i, prof, style) -> bool:
    """A reason above line `i` (blank lines before it skipped), by where the marker stands:
    - an attribute (`#[CodeCoverageIgnore]`) right under a docblock — the docblock element's own: the docblock's last
      paragraph counts (a `*/` line and tag lines — `@author`, profile DOC_TAG — passed, not a reason; an empty ` *` line or
      the block's first line ends it: a summary above an empty line is not a reason);
    - a tag inside a docblock (`* @codeCoverageIgnore`) — the previous docblock line, not a tag line;
    - a line marker (`// @phpstan-ignore-next-line`, `… // @phpstan-ignore-line`, `//nolint`) — only a `//` or `#` comment
      right above; a docblock (a method description) is not its reason.
    A suppression marker of its own (profile NOT_REASON) is never a reason."""
    cur = lines[i].strip()
    j = prev_nonblank(lines, i)
    if j < 0:
        return False

    def plain(k):
        s = lines[k].strip()
        if any(r.search(s) for r in prof.NOT_REASON):
            return None
        return s

    if style == "code" and cur.startswith("#["):
        while j >= 0:
            s = plain(j)
            if s is None or not s.startswith(("/*", "*")):
                return False
            tag = prof.DOC_TAG and prof.DOC_TAG.match(s)
            if not tag and has_reason(comment_text(lines[j], style), prof):
                return True
            if s.startswith("/*") or (s != "*/" and not tag and not comment_text(lines[j], style).strip()):
                return False
            j -= 1
        return False
    s = plain(j)
    if s is None:
        return False
    if style == "config":
        ok = s.startswith("#")
    elif cur.startswith(("*", "/**")) and not cur.startswith("*/"):
        ok = s.startswith(("/*", "*")) and s != "*/" and not (prof.DOC_TAG and prof.DOC_TAG.match(s))
    else:
        # a one-line block comment `/* reason */` counts too; a docblock `/** … */` describes the element, not the marker
        ok = s.startswith("//") or (s.startswith("#") and not s.startswith("#[")) or (
            s.startswith("/*") and not s.startswith("/**") and s.endswith("*/"))
    return ok and has_reason(comment_text(lines[j], style), prof)


def explained(lines, i, prof, style) -> bool:
    return has_reason(comment_text(lines[i], style), prof) or prev_comment_reason(lines, i, prof, style)


def message(lines, i, pattern) -> bool:
    """A message string with a word (regex group 2) is a reason; the call may wrap onto the next lines."""
    m = pattern.search("\n".join(lines[i:i + 3]))
    return bool(m and m.start() < len(lines[i]) and WORD.search(m.group(2)))


def helpers(prof, style):
    """Core helpers for the profile's `code_findings`."""
    return SimpleNamespace(WORD=WORD, explained=lambda lines, i: explained(lines, i, prof, style), message=message)


def indent(line):
    return len(line) - len(line.lstrip(" \t"))


def is_content(line):
    s = line.strip()
    return bool(s) and not s.startswith("#")


def parents(lines, i):
    """Indexes of the line's parents by indentation (nearest first)."""
    out, cur = [], indent(lines[i])
    for j in range(i - 1, -1, -1):
        if is_content(lines[j]) and indent(lines[j]) < cur:
            out.append(j)
            cur = indent(lines[j])
            if cur == 0:
                break
    return out


def config_findings(lines, added, prof, kind_, old_text):
    keys, weaken = prof.CONFIG[kind_]
    out, items = [], set()
    for n in sorted(added):
        i = n - 1
        if i >= len(lines) or not is_content(lines[i]):
            continue
        line = lines[i]
        km = KEY.match(line)
        key = km.group(1) if km else None
        value = line.split(":", 1)[1].split("#")[0].strip() if km else ""
        what = weaken(key, value, lines, old_text) if key else None
        if what is None:
            chain = [i] + parents(lines, i)
            block = next((k for k, j in enumerate(chain) if (KEY.match(lines[j]) or [None, None])[1] in keys), None)
            if block is None:
                continue
            if km and not value:  # key without value (the block itself, `rules:`) — entries are below
                continue
            # a whole block entry (outer list item under the block) — one finding
            item = ([j for j in chain[:block] if lines[j].lstrip().startswith("-")] or [i])[-1]
            if item in items:
                continue
            items.add(item)
            name = KEY.match(lines[chain[block]]).group(1)
            what = f"new entry in `{name}`"
            # reason on the line itself or on its parents up to the block key inclusive, if they are new too
            anchors = [j for j in chain[:block + 1] if j == i or (j + 1) in added]
            if any(explained(lines, j, prof, "config") for j in anchors):
                continue
            out.append((n, what + " without a reason comment"))
            continue
        if not explained(lines, i, prof, "config"):
            out.append((n, what + " without a reason comment"))
    return out


def in_scope(path: str, sub, profiles) -> bool:
    """With `--sub` — subproject files and the profile's `SUB_ROOT` configs in the project or subproject root (the rest is not the task)."""
    if not sub:
        return True
    sub = sub.strip("/").removeprefix("./")
    if path.startswith(sub + "/"):
        return True
    k = kind(path, profiles)
    return bool(k) and k[1] in k[0].SUB_ROOT and str(Path(path).parent) in (".", sub)


def findings(project: Path, base: str, sub=None, profiles=None):
    profiles = all_profiles() if profiles is None else profiles
    added = added_lines(project, base)
    if added is None:
        return None, 0
    added = {k: v for k, v in added.items() if in_scope(k, sub, profiles)}
    res, files = [], 0
    for path in sorted(added):
        k = kind(path, profiles)
        p = project / path
        if not k or not p.is_file():
            continue
        prof, kind_, style = k
        files += 1
        lines = p.read_text(encoding="utf-8").splitlines()
        if style == "code":
            found = prof.code_findings(lines, added[path], path, kind_, helpers(prof, style))
        else:
            old = git(project, "show", f"{base}:./{path}")
            found = config_findings(lines, added[path], prof, kind_, old.stdout if old.returncode == 0 else None)
        res += [(path, n, msg) for n, msg in found]
    return res, files


def all_profiles(stack=None):
    """Silence profiles (`SILENCE`) of `lint.engine` slot files: of the `stack` chain or of all stacks and profiles."""
    import lint
    names = [n for _, n, _ in lint.links(stack)] if stack else sorted(lint._entries()[1])
    out = []
    for n in names:
        prof = getattr(lint.load(n), "SILENCE", None)
        if prof is not None and prof not in out:
            out.append(prof)
    return out


def check(project: Path, base: str, sub=None, profiles=None) -> int:
    """Run for lint.py: findings as `file:line: [tag] …` and the summary line `silence: …`."""
    res, files = findings(project, base, sub, profiles)
    if res is None:
        return 2
    for path, n, msg in res:
        print(f"{path}:{n}: [{TAG}] {msg}", flush=True)
    print(f"silence: {en('lint.files')}: {files}; {en('real.findings')}: {len(res)}", flush=True)
    return 1 if res else 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Silenced checks in a diff — added lines only")
    p.add_argument("project")
    p.add_argument("--base", required=True, help="revision to diff against (task diff)")
    p.add_argument("--sub", help="monorepo subproject: only its files and analyzer configs in the project and subproject root")
    p.add_argument("--stack", help="stack or profile (lint.engine slot): only its silence profiles; without — all stacks")
    a = p.parse_args(argv)
    return check(Path(a.project).expanduser().resolve(), a.base, a.sub, all_profiles(a.stack))


if __name__ == "__main__":
    sys.exit(main())
