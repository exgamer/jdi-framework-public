#!/usr/bin/env python3
"""Line rules of a stack (grep on the host, no analyzer): rows — `lint/greps.json` of every module in the run chain
(`lint.py <stack>` with the project's profile: language, framework, SDK module). Engines call `check` after their analyzers; the PHP stand and
proofs — the command line.

    python3 tools/lint/greps.py <dir> <stack or profile> [--base REV]   (dir — Go project root, PHP subproject)
    python3 tools/lint/greps.py <dir> <module> [--base REV]   — a module without an analyzer (direction: frontend, mobile, devops)

Row (`greps.json` — a list): `id`, `tag`, `message`, `include`/`exclude` (globs on the path from <dir>, `*/x/*` also matches
at the root), one of:
- `regex` — a finding per match (multiline mode); `skip` — a regex on the matched line that drops it (like `grep -v`);
  `known` — `{regex, include}`: group 1 of `regex` counts only if it is among group 1 values of `known.regex` over the
  `known.include` files of the whole <dir> (constant equal to an enum value);
- `missing` — a finding (line 1) when the file has no match;
- `pairs` — `{regex, min, share}`: value sets (group 1) of the `include` files; a pair sharing ≥ `min` values and ≥ `share`
  of the smaller set, one of the two in scope — a finding on that file (enum copies).
- `restates` — a regex with groups `text` (a comment) and `name` (the declared identifier): a finding when the comment's
  words, without the leading name and filler words, are all words of the name (`GetUserByID` — «Get user by id»);
- `wall` — `{decl, comment, body}`: a function declaration (`decl`, a regex on its line) under a comment of ≥ `comment` prose
  lines (before the first `@tag`; bare `/**`, `*/` lines not counted) with a body of ≤ `body` lines (braces).
- `name` — a finding (line 1) when the file name does not match the regex;
- `sibling` — `[regex, replacement]` on the path: a finding (line 1) when the rewritten path is not a file (`.up.sql` → `.down.sql`).
`unless` — a regex on the whole file: when it matches, the row gives nothing in that file (an import of a DB driver in a test —
only without the `integration` build tag).
`code: "go"` — a `regex` match counts only when it starts in Go code: not inside a string, rune, raw string or comment (a fixture
of Go source in a raw string is data).
`candidate: true` — a line «candidate — verify» that the reviewer decides by the rule text; it does not fail the run.
`diff_only: true` — only with a base (a whole-project run would print noise). `lock: {package, min}` — the row applies only when
the nearest `composer.lock` (<dir> or a parent) has `package` at version ≥ `min` (an API deprecated from a version on).
Blade templates (`*.blade.php`) — only for a row whose `include` names `*.blade.php`.
Scope: with a base — changed and new files, otherwise all files; in a git work tree files git ignores (`.gitignore`: builds, dependencies) are never read. Output — `file:line: message (tag) 🪪 grep:<id>`, summary `greps: files: N; findings: M; candidates: K`.
Exit: 0 — no findings (candidates allowed), 1 — findings. Proof — `maintain/tools/check/lint-proof/greps.py`.
"""
from __future__ import annotations

import bisect
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import workdir  # noqa: E402 — the task folder prefixes

SKIP =["*/vendor/*", "*/node_modules/*", "*/storage/*", "*/.git/*", "*/.jdi/*", "*/.venv/*", "*/__pycache__/*"]
BLADE = "*.blade.php"  # a template, not PHP code: only a row whose `include` names it reads it


def rows(name: str) -> list[dict]:
    """Rows of the module chain of the stack or profile `name` (general to specific); not a `lint.engine` key — the module
    `name` itself (a direction without an analyzer)."""
    import lint
    allm, entries = lint._entries()
    if name not in entries and name not in allm:
        sys.exit(f"greps.py: no stack, profile or module «{name}»")
    out = {}  # id → row: a row of a more specific module replaces the general one with the same id (its own message, globs)
    for m in lint.chain(lint.links(name)[-1][0] if name in entries else name, allm):
        f = Path(allm[m]["_dir"]) / "lint" / "greps.json"
        if f.is_file():
            out.update({r["id"]: dict(r, module=m) for r in json.loads(f.read_text(encoding="utf-8"))})
    return list(out.values())


def matches(rel: str, globs: list[str]) -> bool:
    return any(fnmatch.fnmatch("/" + rel, g) or fnmatch.fnmatch(rel, g) for g in globs)


def changed(project: Path, sub: str, base: str) -> list[str]:
    """Files of the subproject (`.` — whole project) changed against `base` plus new ones not in git — paths from the project root;
    task artifacts and scripts (task folders of either layout) are not product code."""
    # `-z`: names as they are (a space, non-ASCII — git quotes them otherwise)
    diff = subprocess.check_output(["git", "diff", "--name-only", "-z", "--diff-filter=ACMR", base, "--", sub, ":!.jdi"],
                                   cwd=project).decode("utf-8", "replace").split("\0")
    new = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z", "--", sub, ":!.jdi"],
                                  cwd=project).decode("utf-8", "replace").split("\0")
    prefix = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=project, capture_output=True, text=True).stdout.strip()
    return sorted(f for f in {f.removeprefix(prefix) for f in diff} | set(new)
                  if f and not f.startswith(workdir.task_prefixes()))


def _all(root: Path) -> list[str]:
    """Every file under `root`: in a git work tree — tracked and new, not ignored (builds `dist/`, dependencies, caches
    are not project code); outside git — the whole tree."""
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "--", "."], cwd=root, capture_output=True)
    names = [f for f in r.stdout.decode("utf-8", "replace").split("\0") if f and (root / f).is_file()] if r.returncode == 0 else []
    if not names:  # not a work tree, or `root` itself ignored
        names = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    return sorted(f for f in names if not matches(f, SKIP))


def _text(root: Path, rel: str, cache: dict) -> str:
    if rel not in cache:
        cache[rel] = (root / rel).read_text(encoding="utf-8", errors="replace")
    return cache[rel]


def _values(root: Path, every: list[str], spec: dict, cache: dict) -> dict[str, set[str]]:
    return {f: set(re.findall(spec["regex"], _text(root, f, cache), re.M)) for f in every if not matches(f, [BLADE])
            if matches(f, spec["include"]) and not matches(f, spec.get("exclude", []))}


FILLER = {"a", "an", "the", "of", "by", "for", "to", "from", "in", "on", "with", "and", "or", "is", "it", "this", "that",
          "returns", "return", "method", "function", "func", "new", "given"}


def _words(text: str) -> list[str]:
    """Lowercase words of an identifier or a phrase: camelCase, snake_case, ID → id; a plural `s` dropped."""
    parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+|[^\W\dA-Za-z_]+", text)  # the last — other scripts (Cyrillic)
    return [w.lower().removesuffix("s") if len(w) > 3 else w.lower() for w in parts]


def _restates(text: str, name: str) -> bool:
    said = _words("\n".join(l for l in text.splitlines() if not re.match(r"^\s*\*?\s*@", l)))
    if said and said[:len(_words(name))] == _words(name) and len(said) > len(_words(name)):
        said = said[len(_words(name)):]  # Go form «Name Description»
    said = [w for w in said if w not in FILLER]
    return bool(said) and set(said) <= set(_words(name))


PROSE = re.compile(r"^\s*(?://+|#(?!\[)|/\*+|\*(?!/))\s*(?!@)\S")  # a comment line with text, not a `@tag` or bare marker


def _walls(text: str, spec: dict) -> list[tuple[int, str]]:
    lines, out = text.split("\n"), []
    for i, line in enumerate(lines):
        if not re.search(spec["decl"], line):
            continue
        j = i - 1  # one comment block right above: a `/* … */` block, or else consecutive `//`/`#` lines
        if j >= 0 and lines[j].rstrip().endswith("*/"):
            while j >= 0 and "/*" not in lines[j]:
                j -= 1
            j -= 1
        else:
            while j >= 0 and re.match(r"^\s*(?://|#(?!\[))", lines[j]):
                j -= 1
        block = lines[j + 1:i]
        tag = next((n for n, l in enumerate(block) if re.match(r"^\s*\*?\s*@", l)), len(block))
        prose = sum(bool(PROSE.match(l)) for l in block[:tag])  # the description before the first tag (`@param`, `@OA\…`)
        if prose < spec["comment"]:
            continue
        depth, k, opened = 0, i, False
        while k < len(lines):
            depth += lines[k].count("{") - lines[k].count("}")
            opened = opened or "{" in lines[k]
            if opened and depth <= 0:
                break
            k += 1
        if opened and k - i - 1 <= spec["body"]:
            out.append((i + 1, f" — {prose} comment lines over a {k - i - 1}-line body"))
    return out


def _go_literals(text: str) -> list[tuple[int, int]]:
    """Spans [start, end) of Go strings, runes, raw strings and comments — one left-to-right scan."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and text[i + 1:i + 2] in ("/", "*"):
            close = "\n" if text[i + 1] == "/" else "*/"
            j = text.find(close, i + 2)
            end = n if j < 0 else j if close == "\n" else j + 2
        elif c == "`":
            end = text.find("`", i + 1) + 1 or n
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            end = min(j + 1, n)
        else:
            i += 1
            continue
        out.append((i, end))
        i = end
    return out


def _in_spans(spans: list[tuple[int, int]], pos: int) -> bool:
    k = bisect.bisect_right(spans, (pos, float("inf"))) - 1
    return k >= 0 and spans[k][0] <= pos < spans[k][1]


def _hits(root: Path, rel: str, row: dict, every: list[str], scope: set[str], cache: dict) -> list[tuple[int, str]]:
    text = _text(root, rel, cache)
    if row.get("unless") and re.search(row["unless"], text, re.M):
        return []
    if "wall" in row:
        return _walls(text, row["wall"])
    if "restates" in row:
        return [(text.count("\n", 0, m.start("name")) + 1, "") for m in re.finditer(row["restates"], text, re.M)
                if _restates(m.group("text"), m.group("name"))]
    if "missing" in row:
        return [] if re.search(row["missing"], text) else [(1, "")]
    if "name" in row:
        return [] if re.search(row["name"], rel.rsplit("/", 1)[-1]) else [(1, "")]
    if "sibling" in row:
        other = re.sub(row["sibling"][0], row["sibling"][1], rel)
        return [] if other == rel or (root / other).is_file() else [(1, f" — no {other}")]
    if "pairs" in row:
        sets = cache.setdefault(("pairs", row["id"]), {f: v for f, v in _values(root, every, dict(row["pairs"], include=row["include"],
                                                                                         exclude=row.get("exclude", [])), cache).items() if v})
        mine, p = sets.get(rel, set()), row["pairs"]
        out = []
        for other, vals in sets.items():
            common = mine & vals
            if other != rel and mine and len(common) >= p["min"] and len(common) / min(len(mine), len(vals)) >= p["share"] \
                    and (other not in scope or other > rel):  # a pair of two scope files — once
                out.append((1, f" — {len(common)} values in common with {other}"))
        return out
    known = None
    if "known" in row:
        known = cache.setdefault(("known", row["id"]), set().union(*_values(root, every, row["known"], cache).values()))
    out = []
    lits = _go_literals(text) if row.get("code") == "go" else None
    for m in re.finditer(row["regex"], text, re.M):
        if lits is not None and _in_spans(lits, m.start()):
            continue
        start = text.rfind("\n", 0, m.start()) + 1
        end = text.find("\n", m.end())
        line = text[start:end if end >= 0 else len(text)]
        if row.get("skip") and re.search(row["skip"], line):
            continue
        if known is not None and m.group(1) not in known:
            continue
        out.append((text.count("\n", 0, m.start()) + 1, ""))
    return out


def _version(text: str) -> tuple[int, ...] | None:
    """`2.6.4`, `v2.10`, `2.7.0-RC1` → (2, 6, 4), (2, 10, 0), (2, 7, 0): padded to three parts (`2.6` = `2.6.0`), a pre-release
    suffix dropped (`2.7.0-RC1` is already the 2.7 API); a branch (`dev-master`, `2.x-dev`) — None."""
    m = re.match(r"v?(\d+(?:\.\d+)*)(?:-[\w.]+)?$", text.strip())
    if not m or text.strip().endswith("-dev"):
        return None
    parts = [int(x) for x in m.group(1).split(".")]
    return tuple(parts + [0] * (3 - len(parts))) if len(parts) < 3 else tuple(parts)


def locked(root: Path, spec: dict) -> bool:
    """`spec` = {package, min}: the nearest `composer.lock` from `root` up has `package` at a release version ≥ `min`;
    no lock, no package or a branch version (`dev-…`) — False."""
    for d in [root, *root.parents]:
        f = d / "composer.lock"
        if f.is_file():
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return False
            for p in data.get("packages", []) + data.get("packages-dev", []):
                if p.get("name") == spec["package"]:
                    have, need = _version(str(p.get("version", ""))), _version(spec["min"])
                    if have is None or need is None:
                        return False
                    n = max(len(have), len(need))  # 2.6.4 = 2.6.4.0
                    return have + (0,) * (n - len(have)) >= need + (0,) * (n - len(need))
            return False
    return False


def framework_copies(root: Path) -> set[str]:
    """Files the installer put into the project (role copies `.claude/skills/jdi*`, agents…) — field `files` of
    `.jdi/framework/VERSION`: framework text, not project code; none or unreadable — empty."""
    try:
        return set(json.loads((root / ".jdi" / "framework" / "VERSION").read_text(encoding="utf-8")).get("files", {}))
    except (OSError, ValueError, AttributeError):
        return set()


def check(root: Path, rules: list[dict], files: list[str] | None = None) -> int:
    """Rules on `files` (paths from `root`; None — every file under `root`); prints findings; 1 — findings.
    The framework's own copies in the project (`framework_copies`) are not checked."""
    own = framework_copies(root)
    rules = [r for r in rules if "lock" not in r or locked(root, r["lock"])]
    every = [f for f in _all(root) if f not in own]
    scope = every if files is None else [f for f in files if f not in own and (root / f).is_file() and not matches(f, SKIP)]
    cache: dict = {}
    seen, found, cand = set(), 0, 0
    for rel in scope:
        for row in rules:
            if not matches(rel, row["include"]) or matches(rel, row.get("exclude", [])) or (row.get("diff_only") and files is None):
                continue
            if matches(rel, [BLADE]) and BLADE not in [g.rsplit("/", 1)[-1] for g in row["include"]]:
                continue
            seen.add(rel)
            for line, extra in _hits(root, rel, row, every, set(scope), cache):
                if row.get("candidate"):
                    cand += 1
                    print(f"{rel}:{line}: candidate — verify: {row['message']}{extra} ({row['tag']}) 🪪 grep:{row['id']}")
                else:
                    found += 1
                    print(f"{rel}:{line}: {row['message']}{extra} ({row['tag']}) 🪪 grep:{row['id']}")
    print(f"greps: files: {len(seen)}; findings: {found}; candidates: {cand}", flush=True)
    return 1 if found else 0


def main(argv: list[str]) -> int:
    base = None
    if "--base" in argv:
        k = argv.index("--base")
        base, argv = argv[k + 1], argv[:k] + argv[k + 2:]
    if len(argv) != 2:
        sys.exit(__doc__)
    root = Path(argv[0]).resolve()
    files = None
    if base:
        top = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=root, text=True).strip())
        sub = root.relative_to(top).as_posix() if root != top else "."
        pre = "" if sub == "." else sub + "/"
        files = [f[len(pre):] for f in changed(top, sub, base) if f.startswith(pre)]
    return check(root, rows(argv[1]), files)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
