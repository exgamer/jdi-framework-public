#!/usr/bin/env python3
"""Leak check — secrets and personal data in what leaves the agent: changed files, a commit (`core/principles.md`,
«Secrets stay out of context», «live-data»).

  leaks.py scan <project> (--files F ... [--base REV] | --base REV | --staged) [--message TEXT]
      — findings, one per line `<file>:<line>: <kind> <rule>`; the value itself is never printed. Only what the change
        adds: with --base — the lines added since REV in tracked files and whole new files (an old value of a touched
        file is not reported again); --files alone — these files whole; --staged — the lines the commit adds;
        --message — also a text (a commit message, an MR description), reported as `<message>`.
  leaks.py scan <project> --history [--rev REV] [--json]
      — secrets in every line ever committed on every branch, with --rev — only in the history of REV (an audit: the
        pinned commit, not the branches beside it); personal data — not here. One secret at one `file:line` (one rule) —
        one finding, the newest commit and how many commits added it; a test path (`TEST_PATH`: tests, fixtures,
        testdata, `*_test.*`, `*.test.*`, `*.spec.*`) — [INFO] «a test value is likely» (a real one there is rotated
        too), elsewhere [SECURITY]. `--json` — findings JSONL in the schema of `tools/findings/findings.py` (lines past
        the limit and «not run» — on stderr); up to 50 printed, the rest counted. A secret there is rotated, not only
        deleted.
  Exit (--history): 2 — not run (no repository, a git error).
  Exit: 0 — clean or personal data only (candidates: a line «candidate — verify», the reviewer decides); 1 — a secret;
  2 — bad arguments.

Secrets — `gitleaks` when installed (hundreds of key formats; `core/tools.json`, not required), and always the
framework's own patterns: private keys, cloud and VCS tokens, API keys, a password or token literal assigned in code or
config, a URL with a password. Personal data — the framework's patterns only (gitleaks does not look for it): e-mail,
phone, 12-digit ИИН, a Luhn-valid card number; skipped: example domains (`example.com`…), the standard test cards
(4111…, 4242…, 5555…), files under tests/fixtures/testdata only for cards and phones that are known test values.
A line with `leaks:allow` is skipped (a deliberate value: a public key, a documented test token). Skipped files:
binaries, lock files, `vendor/`, `node_modules/`, `.git/`, `.jdi/` (except the two below). Task artifacts `{TASKS}/` at any depth (and the old layout's, ARTIFACTS) — scanned
in what is committed or already is (`--staged`, `--history`, the stop before a commit); in `--base` and `--files` — only
when the project commits them (`.jdi/settings.json` `task_artifacts`: `committed`). Program folders (`workdir.PARALLEL_REL`,
decisions of `/jdi-parallel`) — always scanned, whatever `task_artifacts` is.
Also a library: `scan_texts`, `commit_check` — for runtime hooks (stop before a commit: the index and what the line's
`git add` stages; a failure — an exception, the hook asks «NOT CHECKED»); `redact` — secret values in a text for people
masked (`core/principles.md#results-masked`; documents — slot `pdf.render`).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import workdir  # noqa: E402 — the one source of the work folder, task and program folder paths

ALLOW = "leaks:allow"
CANDIDATE = "candidate — verify"  # the same marker as line rules (`tools/lint/greps.py`): not a failure
TEST_PATH = re.compile(r"(^|/)(tests?|testdata|fixtures?|__tests__)/|_test\.\w+$|Test\.php$|\.(test|spec)\.\w+$|"
                       r"(^|/)test_[^/]+\.py$")  # a test file; the one definition (`tools/selfcheck/selfcheck.py` too)
SKIP_DIRS = ("vendor/", "node_modules/", ".git/", ".jdi/", "dist/", "build/")
ARTIFACTS = workdir.LEGACY_TASKS + "/"  # the old layout's task artifacts, from the project root; the new form — `skipped`
SKIP_FILES = re.compile(r"(?:\.lock|-lock\.json|\.sum|\.min\.js|\.map|\.svg|\.png|\.jpe?g|\.gif|\.ico|\.pdf|\.zip|\.gz|"
                        r"\.woff2?|\.ttf|\.jar|\.so|\.dylib|\.exe)$")
SECRETS = [
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")),
    ("aws-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{60,}\b")),
    ("gitlab-token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("slack-token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("stripe-key", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}")),
    ("google-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("url-password", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s/@]{4,}@[\w.-]+", re.I)),
    ("secret-literal", re.compile(r"(?i:\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|private[_-]?key|token|"
                                  r"client[_-]?secret)\w*)[\"']?\s*[:=]\s*[\"']([A-Za-z0-9+/=_.!@#*~^-]{12,})[\"']")),
]
def secret_like(value: str) -> bool:
    """A literal that looks like a credential, not a name: letters and digits mixed, not an UPPER_SNAKE env name or a
    header name, not one repeated character class."""
    return (bool(re.search(r"\d", value)) and bool(re.search(r"[A-Za-z]", value))
            and not re.fullmatch(r"[A-Z0-9_]+", value) and not re.fullmatch(r"[A-Za-z]+(?:-[A-Za-z]+)+", value))


PLACEHOLDER = re.compile(r"(?i)change[-_]?me|example|placeholder|your[-_]|dummy|xxxx|\*{4}|<[^>]+>|\$\{|(?:^|[:=\s\x22\x27])\$[A-Za-z_]\w*(?=@|[\x22\x27\s;,]|$)|"
                         r"\{\{|test[-_]?secret|secret[-_]?here|redacted|not[-_]?a[-_]?secret|:(?:password|pass)@")
EMAIL = re.compile(r"(?<![\w@])(?!git@)[\w.+-]+@((?:[\w-]+\.)+[A-Za-z]{2,})(?![\w.-]*[:/])\b")  # not git@host:, not pkg@v1
EMAIL_SAFE = re.compile(r"(?i)^\d+x\.|\.(?:png|jpe?g|gif|svg|webp|ico|css|js|ts|go|php|py|md|json|ya?ml|lock|txt)$|"
                        r"(?:^|\.)(?:example\.(?:com|org|net)|test|localhost|invalid|local|domain\.com)$|noreply|"
                        r"no-reply|users\.noreply\.github\.com")
PHONE = re.compile(r"(?<![\w+])(?:\+7|8)[ (-]*7\d{2}[ )-]*\d{3}[ -]*\d{2}[ -]*\d{2}(?!\d)")
IIN = re.compile(r"(?<![\w-])\d{12}(?![\w-])")
CARD = re.compile(r"(?<![\w-])(?:\d[ -]?){13,19}(?![\w-])")
TEST_CARDS = {"4111111111111111", "4242424242424242", "5555555555554444", "4000056655665556", "5105105105105100",
              "378282246310005", "6011111111111117", "4012888888881881", "2223003122003222"}


def luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def iin_ok(d: str) -> bool:
    """A plausible ИИН: a real date of birth and the century digit 1–6 (not every 12-digit id)."""
    mm, dd, c = int(d[2:4]), int(d[4:6]), d[6]
    return 1 <= mm <= 12 and 1 <= dd <= 31 and c in "123456"


def line_findings(text: str) -> list[tuple[int, str, str]]:
    """[(line number, kind, rule)] of one text; kind — `secret` or `personal`."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if ALLOW in line:
            continue
        for rule, rx in SECRETS:
            m = rx.search(line)
            if m and rule == "secret-literal" and not secret_like(m.group(1)):
                continue
            if m and not (rule in ("secret-literal", "url-password", "jwt") and PLACEHOLDER.search(m.group(0))):
                out.append((n, "secret", rule))
                break
        if any(EMAIL_SAFE.search(m.group(1)) is None for m in EMAIL.finditer(line)):
            out.append((n, "personal", "e-mail"))
        if PHONE.search(line):
            out.append((n, "personal", "phone"))
        if any(iin_ok(m.group(0)) for m in IIN.finditer(line)):
            out.append((n, "personal", "iin"))
        for m in CARD.finditer(line):
            d = re.sub(r"\D", "", m.group(0))
            if 13 <= len(d) <= 19 and luhn(d) and d not in TEST_CARDS and len(set(d)) > 2:
                out.append((n, "personal", "card"))
                break
    return out


PEM_BLOCK = re.compile(r"(-----BEGIN [A-Z ]*PRIVATE KEY-----)[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)")
URL_PASSWORD = re.compile(r"(://[^\s:/@]+:)([^\s/@]{4,})(@)")
URL_TOKEN_USER = re.compile(r"(://)([^\s:/@]{16,})(@)")  # a token as the URL user (`https://<token>@host`) — masked by `redact` (output, reports), not a stop pattern


def hide(value: str) -> str:
    """A secret value for people (`core/principles.md#results-masked`): 16+ characters — the first 4 and `…`, else `…`."""
    return value[:4] + "…" if len(value) >= 16 else "…"


def redact(text: str) -> tuple[str, int]:
    """Secret values in a text for people (a report, a diagram) → `hide`; (text, count). The scan's patterns; a
    `leaks:allow` line is masked too: a result for people is not code."""
    count = 0

    def masked(m, rule):
        nonlocal count
        whole = m.group(0)
        if rule in ("secret-literal", "url-password", "jwt") and PLACEHOLDER.search(whole):
            return whole
        if rule == "secret-literal":
            if not secret_like(m.group(1)):
                return whole
            count += 1
            start = m.start(1) - m.start(0)
            return whole[:start] + hide(m.group(1)) + whole[start + len(m.group(1)):]
        count += 1
        if rule == "url-password":
            return URL_PASSWORD.sub(lambda p: p.group(1) + hide(p.group(2)) + p.group(3), whole, 1)
        if rule == "private-key":
            return m.group(1) + "…"
        return hide(whole)
    for rule, rx in [("private-key", PEM_BLOCK)] + [s for s in SECRETS if s[0] != "private-key"]:
        text = rx.sub(lambda m, r=rule: masked(m, r), text)

    def user(m):
        nonlocal count
        if m.group(2).endswith("…") or PLACEHOLDER.search(m.group(2)):
            return m.group(0)
        count += 1
        return m.group(1) + hide(m.group(2)) + m.group(3)
    return URL_TOKEN_USER.sub(user, text), count


def skipped(rel: str, artifacts: bool = True) -> bool:
    """Not scanned: SKIP_DIRS at any depth, SKIP_FILES; task artifacts too unless `artifacts`. Task folders (any depth) and
    program folders (`workdir.PARALLEL_REL`) are checked before `.jdi/` of SKIP_DIRS: programs — always scanned."""
    padded = f"/{rel}"
    if SKIP_FILES.search(rel) or any(f"/{d}" in padded for d in SKIP_DIRS if d != ".jdi/"):
        return True
    if f"/{workdir.PARALLEL_REL}/" in padded:
        return False
    if f"/{workdir.TASKS_REL}/" in padded:
        return not artifacts
    if f"/{workdir.WORK}/" in padded:
        return True
    return not artifacts and rel.startswith(ARTIFACTS)


def artifacts_committed(project: Path) -> bool:
    """The project commits its task artifacts (`.jdi/settings.json` `task_artifacts`, `tools/modules/settings.py`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    import settings  # noqa: PLC0415 — `.jdi/settings.json`'s owner
    return settings.choice(project, "task_artifacts") == "committed"


def gitleaks(texts: dict[str, str]) -> list[tuple[str, int, str]]:
    """[(file, line, rule)] by gitleaks over a temp copy of the texts; not installed or failed — []."""
    exe = shutil.which("gitleaks")
    if not exe or not texts:
        return []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "src"
        for rel, text in texts.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        report = Path(tmp) / "report.json"
        common = ["--report-format", "json", "--report-path", str(report), "--exit-code", "0", "--no-banner", "--redact"]
        for argv in ([exe, "dir", str(root), *common], [exe, "detect", "--no-git", "--source", str(root), *common]):
            r = subprocess.run(argv, capture_output=True, text=True)
            if r.returncode == 0 and report.is_file():
                break
        else:
            return []
        try:
            found = json.loads(report.read_text(encoding="utf-8") or "[]")
        except ValueError:
            return []
    out = []
    for f in found if isinstance(found, list) else []:
        rel = str(Path(f.get("File", "")).relative_to(root)) if f.get("File", "").startswith(str(root)) else f.get("File", "")
        out.append((rel, int(f.get("StartLine") or 0), f"gitleaks:{f.get('RuleID', '?')}"))
    return out


def scan_lines(lines: dict[str, list[tuple[int, str]]]) -> list[tuple[str, int, str, str]]:
    """[(file, line, kind, rule)] over {path: [(line number, text)]} — the lines a change adds; secrets by gitleaks and
    own patterns, personal data by own."""
    out = []
    for rel, rows in lines.items():
        for n, text in rows:
            out += [(rel, n, kind, rule) for _, kind, rule in line_findings(text)]
    have = {(f, n) for f, n, k, _ in out if k == "secret"}
    texts = {rel: "\n".join(t for _, t in rows) for rel, rows in lines.items() if rows}
    for rel, idx, rule in gitleaks(texts):
        rows = lines.get(rel, [])
        if 1 <= idx <= len(rows):
            n, text = rows[idx - 1]
            if (rel, n) not in have and ALLOW not in text:
                out.append((rel, n, "secret", rule))
    return sorted(out)


def scan_texts(texts: dict[str, str]) -> list[tuple[str, int, str, str]]:
    """[(file, line, kind, rule)] over {path: whole text}."""
    return scan_lines({rel: list(enumerate(text.splitlines(), 1)) for rel, text in texts.items()})


MAX_LINES = 20000  # a commit or a run bigger than this — the rest is not scanned (the hook must stay quick)


def parse_added(stream, limit: int, stop: bool = False,
                artifacts: bool = True) -> tuple[dict[str, list[tuple[int, str]]], int]:
    """The one parser of added lines — `git diff -U0` and `git log -p -U0` with `@@@commit <hash>` markers:
    ({file, or `file@commit` after a marker: [(line, text)]}, added lines past `limit` — counted, not kept; with `stop` —
    reading stops at the first one, the count is only a flag); renames, binaries and skipped paths (`skipped`,
    `artifacts`) — not taken."""
    out, commit, cur, n, total, left = {}, "", None, 0, 0, 0
    for raw in stream:
        line = raw.rstrip("\n")
        if line.startswith("@@@commit "):
            commit, cur = line.split(" ", 1)[1].strip(), None
        elif line.startswith("+++ "):
            path = line[4:]
            cur = path[2:] if path.startswith("b/") else None
            if cur and skipped(cur, artifacts):
                cur = None
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            n = int(m.group(1)) if m else 0
        elif cur and line.startswith("+"):
            if total >= limit:
                left += 1
                if stop:  # the history: no point reading the rest of a huge log — counted as «at least»
                    break
                continue
            out.setdefault(f"{cur}@{commit}" if commit else cur, []).append((n, line[1:]))
            n, total = n + 1, total + 1
    return out, left


def diff_lines(project: Path, args: list[str], files=None, artifacts: bool = True,
               strict: bool = False) -> dict[str, list[tuple[int, str]]]:
    """{file: [(line, text)]} of the lines `git diff -U0 <args>` adds (renames and binaries — skipped); `strict` — see
    `git`."""
    diff = git(project, "diff", "-U0", "--no-color", "--no-ext-diff", *args, "--", *(files or []), strict=strict)
    return parse_added(diff.splitlines(), MAX_LINES, artifacts=artifacts)[0]


def untracked(project: Path, files=None, artifacts: bool = True) -> dict[str, list[tuple[int, str]]]:
    names = git(project, "ls-files", "--others", "--exclude-standard", "--", *(files or [])).splitlines()
    return {rel: list(enumerate(t.splitlines(), 1))
            for rel, t in read_files(project, [n for n in names if n], artifacts).items()}


HISTORY_MAX = 400000  # added lines of the whole history scanned, newest first; past it — the log is not read further
HISTORY_SECONDS = 600


def history_lines(project: Path, rev: str = "") -> tuple[dict[str, list[tuple[int, str]]], int, str]:
    """({`file@commit`: [(line, text)]} of the lines every commit of every branch (`rev` — of its history only) added,
    newest first; non-zero — the limit HISTORY_MAX was reached and older commits are not read; the reason it did not
    run, or ""). The log is streamed, not read whole."""
    if git(project, "rev-parse", "--git-dir").strip() == "":
        return {}, 0, "not a git repository"
    if rev and not git(project, "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").strip():
        return {}, 0, f"no commit {rev}"
    import threading  # noqa: PLC0415
    try:
        p = subprocess.Popen(["git", "log", "-p", "-U0", "--no-color", "--no-ext-diff", "--format=@@@commit %H",
                              *([rev, "--"] if rev else ["--all"])],
                             cwd=project, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    except OSError as e:
        return {}, 0, f"git: {e.strerror or e}"
    timed_out = threading.Event()

    def kill():  # the time limit holds while the log is being read
        timed_out.set()
        p.kill()

    timer = threading.Timer(HISTORY_SECONDS, kill)
    timer.start()
    try:
        with p.stdout:
            out, left = parse_added(p.stdout, HISTORY_MAX, stop=True)
            if left:  # stopped at the limit — the rest is not read
                p.kill()
    finally:
        timer.cancel()
    code = p.wait()
    if timed_out.is_set():
        return out, left, f"git log over {HISTORY_SECONDS} s"
    if left:
        return out, left, ""
    return out, left, "" if code == 0 else f"git log exit {code}"


GIT_SECONDS = 10  # one git call of the stop before a commit (`strict`); the hook answers before the runtime's limit


DEADLINE = None  # monotonic time the stop's git calls end by (set by the core `guard.decide_items`); None — no total


def git(project: Path, *args, strict: bool = False) -> str:
    """Output of a git call; a git error — "". Not run or over the time limit: "" (20 s), with `strict` (the stop before
    a commit) — the exception, past GIT_SECONDS or past DEADLINE (the hook's total, then at once)."""
    timeout = GIT_SECONDS if strict else 20
    if strict and DEADLINE is not None:
        timeout = min(timeout, DEADLINE - time.monotonic())
        if timeout <= 0:
            raise subprocess.TimeoutExpired(["git", *args], 0)
    try:
        r = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        if strict:
            raise
        return ""
    return r.stdout if r.returncode == 0 else ""


def report(found) -> tuple[list[str], bool]:
    lines, secret = [], False
    for rel, n, kind, rule in found:
        secret |= kind == "secret"
        tail = "remove it, use the environment or a secret store" if kind == "secret" else \
            f"{CANDIDATE}: personal data in an outgoing text — synthetic or masked (core/principles.md, «live-data»)"
        lines.append(f"{rel}:{n}: {kind} {rule} — {tail}")
    return lines, secret


COMMIT = re.compile(r"(?:^|[;&|(]\s*)(?:cd\s+(\S+)\s*&&\s*)?git(?:\s+-C\s+(\S+))?\s+commit\b(?!-)([^;&|]*)")
MESSAGE = re.compile(r"""(?:\s-[a-zA-Z]*m|\s--message)(?:\s+|=)(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+))""")
FILE_MSG = re.compile(r"""\s(?:-F|--file)(?:\s+|=)("[^"]+"|'[^']+'|\S+)""")


UNTRACKED_MAX = 500  # untracked files the stop before a commit reads; more — a failure (the hook asks «NOT CHECKED»)
UNTRACKED_BYTES = 20_000_000


def line_staged(root: Path, command: str) -> dict[str, list[tuple[int, str]]]:
    """What the line's `git add` stages beyond the index (`tools/guard/gitadd.py`; `root` — the folder the line runs in,
    git takes the paths from it): its paths — the lines added against
    HEAD and untracked files under them (`-f` — ignored ones too); a line it does not parse — every change of the working
    tree and every untracked file of the repository (listed from its root, not from `root`); no `git add` — nothing. More than UNTRACKED_MAX files or UNTRACKED_BYTES — RuntimeError."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gitadd import added  # noqa: PLC0415 — the one parser of a line's `git add`
    ga = added([command])
    if ga is not None and not ga.paths:
        return {}
    paths = None if ga is None else list(ga.paths)
    out = diff_lines(root, ["HEAD"], paths, strict=True)  # no paths — git diff covers the whole tree from any folder
    # a line not parsed (`git add -A`, `cd .. && git add -A`) may stage the whole tree: untracked files from its root
    top = root if ga is not None else Path(git(root, "rev-parse", "--show-toplevel", strict=True).strip() or root)
    listed = git(top, "ls-files", "--others", *([] if ga is not None and ga.force else ["--exclude-standard"]), "-z",
                 "--", *(paths or []), strict=True)
    names = [n for n in listed.split("\0") if n and not skipped(n)]
    size = sum((top / n).stat().st_size for n in names if (top / n).is_file())
    if len(names) > UNTRACKED_MAX or size > UNTRACKED_BYTES:
        raise RuntimeError(f"{len(names)} untracked files, {size} bytes: over the limit "
                           f"({UNTRACKED_MAX} files, {UNTRACKED_BYTES} bytes)")
    for rel, text in read_files(top, names).items():
        out.setdefault(rel, list(enumerate(text.splitlines(), 1)))
    return out


def commit_check(project: Path, command: str, cwd=None) -> tuple[str, str] | None:
    """For a stop before a commit: (decision, reason) — a secret in the lines the commit adds or in its message — deny;
    personal data only — ask; clean or not a commit — None. Understands `-a`/`--all`, a pathspec, `-C <dir>`,
    `cd <dir> &&`, `-m`/`-am`/`--message`, `-F <file>`, a `git add` in the same line (`line_staged`). `cwd` — the folder
    the line runs in (the runtime hook's `cwd`): `-C`, `cd`, `-F` and the `git add` paths are resolved from it; None —
    from the project root. A git call over GIT_SECONDS or too many untracked files — an exception (the caller asks «NOT
    CHECKED»)."""
    m = COMMIT.search(command or "")
    if not m:
        return None
    where = Path(m.group(2) or m.group(1) or ".").expanduser()
    base = Path(cwd) if cwd else project
    root = (base / where).resolve() if not where.is_absolute() else where
    if not root.is_dir() or (not (root / ".git").exists() and not git(root, "rev-parse", "--git-dir")):
        return None
    rest = m.group(3)
    lines = diff_lines(root, ["--cached"], strict=True)
    if re.search(r"\s-[a-zA-Z]*a[a-zA-Z]*\b|\s--all\b", rest) or re.search(r"\s--\s+\S", rest):
        for rel, rows in diff_lines(root, [], strict=True).items():  # -a / a pathspec: the working tree changes too
            lines.setdefault(rel, rows)
    for rel, rows in line_staged(root, command).items():
        lines.setdefault(rel, rows)
    msg = " ".join(next(g for g in x.groups() if g is not None) for x in MESSAGE.finditer(rest))
    fm = FILE_MSG.search(rest)
    if fm:
        try:
            msg += " " + (root / fm.group(1).strip("'\"")).read_text(encoding="utf-8")[:20000]
        except OSError:
            pass
    if msg.strip():
        lines["<message>"] = list(enumerate(msg.splitlines(), 1))
    found, secret = report(scan_lines(lines))
    if not found:
        return None
    head = "JDI: a secret in the commit — not committed: " if secret else "JDI: personal data in the commit — commit anyway? "
    return ("deny" if secret else "ask", head + "; ".join(found[:5]) + (f" (+{len(found) - 5} more)" if len(found) > 5 else "")
            + " (tools/guard/leaks.py)")


def read_files(project: Path, files: list[str], artifacts: bool = True) -> dict[str, str]:
    out = {}
    for rel in files:
        p = project / rel
        if skipped(rel, artifacts) or not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        try:
            out[rel] = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # a binary
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Secrets and personal data in outgoing files and texts.")
    ap.add_argument("cmd", choices=["scan"])
    ap.add_argument("project")
    ap.add_argument("--files", nargs="+")
    ap.add_argument("--base")
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--message")
    ap.add_argument("--history", action="store_true", help="every line ever committed on every branch (an audit)")
    ap.add_argument("--rev", help="with --history: only the history of this commit or branch")
    ap.add_argument("--json", action="store_true", help="with --history: secrets as findings JSONL (tools/findings)")
    a = ap.parse_args()
    if (a.json or a.rev) and not a.history:
        ap.error("--json and --rev go with --history")
    if a.history and (a.files or a.base or a.staged or a.message):
        ap.error("--history scans the whole history — without --files, --base, --staged, --message")
    if a.history:
        return history(Path(a.project).resolve(), a.json, a.rev or "")
    if not (a.files or a.base or a.staged) or (a.staged and (a.files or a.base)):
        ap.error("one of: --files F … [--base REV], --base REV, --staged, --history")
    project = Path(a.project).resolve()
    if a.staged:
        lines = diff_lines(project, ["--cached"])
    elif a.base:  # the lines added since the base (tracked) and whole new files — not old values of a touched file
        arts = artifacts_committed(project)
        lines = diff_lines(project, [a.base], a.files, arts)
        for rel, rows in untracked(project, a.files, arts).items():
            lines.setdefault(rel, rows)
    else:
        lines = {rel: list(enumerate(t.splitlines(), 1))
                 for rel, t in read_files(project, a.files, artifacts_committed(project)).items()}
    if a.message:
        lines["<message>"] = list(enumerate(a.message.splitlines(), 1))
    found, secret = report(scan_lines(lines))
    for line in found:
        print(line)
    engine = "gitleaks + framework patterns" if shutil.which("gitleaks") else "framework patterns (gitleaks not installed)"
    print(f"leaks: files {len(lines)}, findings {len(found)}{' — a secret' if secret else ''} ({engine})")
    return 1 if secret else 0


HISTORY_SHOW = 50  # printed secrets; the rest — a count (--json — all, for tools)


def history_found(lines: dict[str, list[tuple[int, str]]]) -> list[tuple[str, int, str, str, int]]:
    """[(file, line, rule, newest commit, commits)] — the secrets of the history lines, one per `file:line` and rule
    (the log streams newest first: the key read first is the newest)."""
    order = {key: i for i, key in enumerate(lines)}
    out: dict[tuple[str, int, str], list] = {}
    for key, n, kind, rule in sorted(scan_lines(lines), key=lambda x: order.get(x[0], 0)):
        if kind != "secret":
            continue
        file, _, commit = key.rpartition("@")
        out.setdefault((file, n, rule), [file, n, rule, commit, 0])[4] += 1
    return [tuple(row) for _, row in sorted(out.items())]


def history_what(file: str, rule: str, commits: int) -> tuple[str, str]:
    """(level, text) of a history secret: a test path — [INFO], a test value is likely."""
    times = f" in {commits} commits" if commits > 1 else ""
    if TEST_PATH.search(file):
        return "[INFO]", (f"secret-like value ({rule}) in a test path{times} — a test value is likely; a real one — "
                          f"rotate it: the value stays in the git history")
    return "[SECURITY]", f"secret ({rule}) committed{times} — rotate it: the value stays in the git history"


def history(project: Path, as_json: bool, rev: str = "") -> int:
    """Secrets in the git history (`rev` — of its history only): each — `file@commit:line` (the newest commit that
    added it), the value never printed; it stays in the history, so the answer is to rotate it, not only to delete the
    line. Personal data is not looked for here (old test data floods it). Exit: 0 — clean or test paths only; 1 — a
    secret; 2 — not run (no repository, no commit, a git error)."""
    lines, left, why = history_lines(project, rev)
    if why:
        print(f"leaks history: not run — {why}", file=sys.stderr if as_json else sys.stdout)
        return 2
    found = history_found(lines)
    real = sum(1 for f, *_ in found if not TEST_PATH.search(f))
    tail = f"; older commits past {HISTORY_MAX} added lines — not scanned" if left else ""
    if as_json:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "findings"))
        from findings import make, write  # noqa: PLC0415
        rows = []
        for f, n, rule, commit, k in found:
            level, what = history_what(f, rule, k)
            rows.append(make("hardcoded-secret", level, "scanner:leaks", what, file=f, line=n, key=f"{f}:{n}:{rule}",
                             commit=commit))
        write(rows)
        if tail:
            print(f"leaks history: {tail.lstrip('; ')}", file=sys.stderr)
        return 1 if real else 0
    for f, n, rule, commit, k in found[:HISTORY_SHOW]:
        level, what = history_what(f, rule, k)
        print(f"{f}@{commit}:{n}: {level} {what}")
    if len(found) > HISTORY_SHOW:
        print(f"… and {len(found) - HISTORY_SHOW} more (--json — all)")
    engine = "gitleaks + framework patterns" if shutil.which("gitleaks") else "framework patterns (gitleaks not installed)"
    print(f"leaks history: commits×files {len(lines)}, secrets {real}, in test paths {len(found) - real} ({engine}){tail}")
    return 1 if real else 0


if __name__ == "__main__":
    sys.exit(main())
