#!/usr/bin/env python3
"""Hot spots of a repository by its git history — the system audit's picture of the code (`approaches/process/
system-audit.md#hotspots`); no network, no dependencies.

  hotspots.py <repo> [--rev REV] [--months 12] [--json] [--top 15]
      over the last N months before REV (its commit date, not today — a pinned audit repeats):
      - churn — commits touching a code file; complexity — its branch count (`if`, `for`, `while`, `case`, `catch`,
        `&&`, `||`, `elif`, `except` outside comments) — one measure for every language;
      - a hot spot — churn × complexity: a file with both at or above the repository's 90th percentile and at least
        `MIN_CHURN` commits and `MIN_COMPLEXITY` branches — `code-hotspot`, the top `MAX_FINDINGS` by the product;
      - a module with one owner — a code folder (two levels from the root) with at least `OWNER_FILES` code files and
        `OWNER_COMMITS` commits, one author making ≥ 90 % of them — `single-owner-module`;
      - abandoned code — a code file of ≥ `OLD_LINES` lines untouched for 24 months — a line (a hint with `--json`).
      Lines for people: up to N (`--top`) of each kind — hot by the product, owners, abandoned; `--json` — findings (`tools/findings`,
      source `scanner:git`) and hint rows `{"hint": true, …}`. Not a git work tree, no history in the window —
      «not run: <reason>» (stderr with `--json`). Exit: 0; 2 — bad arguments.
Generated, vendored and test files are not code here (`SKIP_PARTS`, `TEST`). Proof — `maintain/tools/check/lint-proof/
hotspots.py`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "findings"))
from findings import make, write  # noqa: E402

CODE = {".go", ".php", ".js", ".jsx", ".ts", ".tsx", ".vue", ".py", ".java", ".kt", ".cs", ".rb", ".dart", ".swift",
        ".c", ".cc", ".cpp", ".h", ".rs", ".scala"}
SKIP_PARTS = {"vendor", "node_modules", "dist", "build", "generated", "migrations", ".nuxt", ".output", "docs"}
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(_test\.go|Test\.php|\.(test|spec)\.[jt]sx?)$")
BRANCH = re.compile(r"\b(if|for|foreach|while|case|catch|elif|except|elseif)\b|&&|\|\|")
COMMENT = re.compile(r"//[^\n]*|#[^\n]*|/\*.*?\*/", re.S)
MIN_CHURN, MIN_COMPLEXITY, MAX_FINDINGS = 8, 30, 10
OWNER_FILES, OWNER_COMMITS, OWNER_SHARE = 5, 20, 0.9
OLD_LINES, OLD_MONTHS = 300, 24


def git(repo: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    if p.returncode:
        raise RuntimeError((p.stderr.strip().splitlines() or ["git failed"])[0])
    return p.stdout


def is_code(path: str) -> bool:
    return Path(path).suffix in CODE and not set(path.split("/")[:-1]) & SKIP_PARTS and not TEST.search(path)


def complexity(repo: Path, rev: str, files: list[str]) -> dict[str, int]:
    """{file: branch count} of the files at REV (one measure for every language — one percentile)."""
    out = {}
    for f in files:
        try:
            out[f] = len(BRANCH.findall(COMMENT.sub("", git(repo, "show", f"{rev}:{f}"))))
        except RuntimeError:
            continue
    return out


def since(end: dt.datetime, months: int) -> str:
    return (end - dt.timedelta(days=round(months * 30.44))).date().isoformat()


def pct(values: list[int], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))] if s else 0


def analyse(repo: Path, rev: str, months: int) -> tuple[list[dict], list[dict], list[str]]:
    """(findings, hints, lines)."""
    end = dt.datetime.fromisoformat(git(repo, "log", "-1", "--format=%cI", rev).strip())
    log = git(repo, "log", rev, f"--since={since(end, months)}", "--no-merges", "--format=@%ae", "--name-only")
    churn, authors = Counter(), defaultdict(Counter)
    who = ""
    for line in log.splitlines():
        if line.startswith("@"):
            who = line[1:].lower()
        elif line and is_code(line):
            churn[line] += 1
            authors["/".join(line.split("/")[:2]) if line.count("/") >= 2 else line.split("/")[0]][who] += 1
    if not churn:
        raise RuntimeError(f"no commits to code files in the last {months} months")
    tree = set(git(repo, "ls-tree", "-r", "--name-only", rev).splitlines())
    live = [f for f in churn if f in tree]
    cx = complexity(repo, rev, live)
    c90, x90 = pct([churn[f] for f in live], 0.9), pct(list(cx.values()), 0.9)
    ranked = sorted(live, key=lambda f: churn[f] * cx.get(f, 0), reverse=True)
    found, hints, lines = [], [], []
    hot = [f for f in ranked if churn[f] >= max(c90, MIN_CHURN) and cx.get(f, 0) >= max(x90, MIN_COMPLEXITY)]
    for f in hot[:MAX_FINDINGS]:
        found.append(make("code-hotspot", "[WARNING]", "scanner:git", f"changed {churn[f]} times in {months} months, "
                          f"complexity {cx[f]} — the riskiest place to change", file=f, key="hotspot", project=None))
    lines += [f"hot: {f} — {churn[f]} commits × complexity {cx.get(f, 0)}" for f in ranked]
    files_of = Counter("/".join(f.split("/")[:2]) if f.count("/") >= 2 else f.split("/")[0] for f in tree if is_code(f))
    for folder, by in sorted(authors.items()):
        total = sum(by.values())
        top, n = by.most_common(1)[0]
        if files_of.get(folder, 0) >= OWNER_FILES and total >= OWNER_COMMITS and n / total >= OWNER_SHARE:
            found.append(make("single-owner-module", "[INFO]", "scanner:git", f"{round(100 * n / total)} % of {total} "
                              f"commits in {months} months by one author — knowledge in one head", file=folder,
                              key="owner", project=None))
            lines.append(f"one owner: {folder} — {n} of {total} commits")
    recent = set(git(repo, "log", rev, f"--since={since(end, OLD_MONTHS)}", "--format=", "--name-only").splitlines())
    for f in sorted(x for x in tree if is_code(x) and x not in recent):
        try:
            n = git(repo, "show", f"{rev}:{f}").count("\n")
        except RuntimeError:
            continue
        if n >= OLD_LINES:
            hints.append({"hint": True, "file": f, "line": 0, "source": "scanner:git", "rule": "abandoned",
                          "what": f"{n} lines untouched for {OLD_MONTHS} months — still used, or dead code?"})
            lines.append(f"abandoned: {f} — {n} lines, untouched {OLD_MONTHS} months")
    return found, hints, lines


def main() -> int:
    ap = argparse.ArgumentParser(description="Hot spots of a repository by its git history.")
    ap.add_argument("repo")
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    repo = Path(a.repo).resolve()
    if not repo.is_dir():
        print(f"no folder {repo}", file=sys.stderr)
        return 2
    try:
        found, hints, lines = analyse(repo, a.rev, max(1, a.months))
    except RuntimeError as e:
        print(f"hotspots: not run: {e}", file=sys.stderr if a.json else sys.stdout)
        return 0
    if a.json:
        write(found)
        for h in hints:
            print(json.dumps(h, ensure_ascii=False))
        return 0
    print(f"hotspots: {sum(1 for f in found if f['tag'] == 'code-hotspot')} hot spots, "
          f"{sum(1 for f in found if f['tag'] == 'single-owner-module')} one-owner modules, {len(hints)} abandoned files")
    for kind in ("hot:", "one owner:", "abandoned:"):  # each kind cut apart — the owners are not hidden by hot rows
        rows = [x for x in lines if x.startswith(kind)]
        for x in rows[:a.top]:
            print(f"  {x}")
        if len(rows) > a.top:
            print(f"  … and {len(rows) - a.top} more {kind[:-1]} (--top)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
