#!/usr/bin/env python3
"""Usages of what the diff changed (`approaches/process/impact-analysis.md`, «Implicit», «Tests, Swagger, config»), any stack.

  impact.py <project> --base REV [--sub DIR]     (DIR — only files under it; task folders of either layout, `.jdi/`, `vendor/` — never)

From the diff since REV (changed and new files):
- enum value (a string in a `*enum*` file: Go `X = "v"`, PHP `case X = 'v'`): removed — each remaining use of «v» outside
  that file — finding (`impact-unhandled-usage`); added — each file holding ≥ 2 of the file's other values but not «v»
  (`switch`/`match`, `in:`, Swagger `enums`, dictionaries) — candidate (`enum-list-drift`), and a line «new value — show its
  consumer» (`status-without-consumer`);
- environment variable read in added lines (`Getenv`, `LookupEnv`, `env:"…"`, `envconfig:"…"`, `env('…')`, `getenv('…')`):
  absent from an existing `.env.example`/`.env.dist`/`.env.sample` — finding; absent from `README*`, `docs/`,
  `documentation/` — candidate (`impact-unhandled-usage`);
- exported Go function/type, PHP class/function declaration removed and not declared again: each remaining use — finding;
  declared again with other parameters — each call outside the file — candidate (`impact-unhandled-usage`);
- route (PHP `Route::get('…'`, Go `.GET("…"`/`HandleFunc("…"`) path of ≥ 2 segments with a static one of ≥ 3 letters, or
  PHP route name (`->name('…')`, with a dot), removed and not declared again: each remaining use in another file (tests,
  Swagger, docs, clients — any text file; a path — after `/`, its `{id}`/`:id` as any segment) — finding
  (`impact-unhandled-usage`);
- response code (`response()->json(…, N)`, `HTTP_*`, `http.Status*`, `abort(N`, `c.JSON(N`) of a changed non-test file:
  removed and not added — the file's Swagger (`response: N`, `@Success`/`@Failure N`) and tests asserting it (`assertStatus(N)`,
  `assertNotFound()`…, `http.StatusX`) whose path holds the file's stem (`TariffController` → `Tariff`) — candidates;
  added — the file has Swagger annotations without it — candidate (`swagger-status-mismatch`).
Output — `file:line: message (tag) 🪪 impact:<kind>`, candidates — `… candidate — verify: …` (up to SHOW_MAX lines, findings
first, the rest — a count); summary
`impact: files: N; findings: M; candidates: K`. Not seen: response texts, routes from a variable or a prefix-only change,
events, names by string — by `impact-analysis.md`. Exit: 0 — no findings, 1 — findings, 2 — bad arguments or base.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import workdir  # noqa: E402 — the task folder prefixes

SHOW_MAX = 60  # finding and candidate lines printed (findings first); the rest — a count
SKIP = re.compile(r"(^|/)(vendor|node_modules|\.git|\.jdi|storage)/|^(?:"
                  + "|".join(map(re.escape, workdir.task_prefixes())) + ")")
SOURCE = re.compile(r"\.(go|php|py|ts|tsx|js|jsx|vue|kt|swift|java|ya?ml|json)$")
ENUM_FILE = re.compile(r"enum", re.I)
ENUM_VALUE = re.compile(r"""^\s*(?:case\s+\w+\s*=\s*|\w+\s+(?:\w+\s+)?=\s*|const\s+\w+\s*=\s*)["']([\w.:-]+)["']""")
ENV_READ = re.compile(r"""(?:Getenv|LookupEnv)\(\s*"(\w+)"|(?:env|envconfig):"(\w+)|\b(?:env|getenv)\(\s*['"](\w+)['"]""")
ENV_FILES = (".env.example", ".env.dist", ".env.sample")
ROUTE = re.compile(r"""Route::(?:get|post|put|patch|delete|options|any)\(\s*['"]([^'"]*)['"]|\.(?:GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|Handle|HandleFunc)\(\s*"([^"]*)\"""")
ROUTE_NAME = re.compile(r"""->name\(\s*['"]([\w.-]+)['"]""")
CODES = {200: "OK", 201: "CREATED|Created", 202: "ACCEPTED|Accepted", 204: "NO_CONTENT|NoContent", 400: "BAD_REQUEST|BadRequest",
         401: "UNAUTHORIZED|Unauthorized", 403: "FORBIDDEN|Forbidden", 404: "NOT_FOUND|NotFound", 409: "CONFLICT|Conflict",
         413: "REQUEST_ENTITY_TOO_LARGE|RequestEntityTooLarge", 415: "UNSUPPORTED_MEDIA_TYPE|UnsupportedMediaType",
         422: "UNPROCESSABLE_ENTITY|UnprocessableEntity", 429: "TOO_MANY_REQUESTS|TooManyRequests",
         500: "INTERNAL_SERVER_ERROR|InternalServerError", 502: "BAD_GATEWAY|BadGateway", 503: "SERVICE_UNAVAILABLE|ServiceUnavailable"}
ASSERT = {200: "Ok", 201: "Created", 204: "NoContent", 400: "BadRequest", 401: "Unauthorized", 403: "Forbidden", 404: "NotFound",
          409: "Conflict", 422: "Unprocessable", 429: "TooManyRequests"}
TEST_FILE = re.compile(r"(^|/)tests?/|_test\.go$|Test\.php$|\.(test|spec)\.\w+$")


def code_names(n: int) -> str:
    return "|".join(rf"HTTP_{x}\b|Status{x}\b" for x in CODES.get(n, "").split("|") if x)


def codes_in(lines: list[str]) -> set[int]:
    """Response codes a line returns: `json(…, N)`, `abort(N`, `setStatusCode(N`, `c.JSON(N`, `HTTP_*`, `http.Status*`."""
    out = set()
    for ln in lines:
        if re.search(r"\bresponse\s*:", ln) or ln.lstrip().startswith(("*", "//", "#")):  # Swagger, comments
            continue
        for m in re.finditer(r"(?:json\([^;]*,\s*|abort\(\s*|setStatusCode\(\s*|\.(?:JSON|Status|AbortWithStatus\w*)\(\s*)([1-5]\d\d)\b", ln):
            out.add(int(m.group(1)))
        for n in CODES:
            if re.search(rf"(?:Response::|http\.){'(?:' + code_names(n) + ')'}", ln):
                out.add(n)
    return out


def swagger_has(text: str, n: int) -> bool:
    return re.search(rf"response:\s*['\"]?{n}\b|@(?:Success|Failure)\s+{n}\b|response:\s*[\w\\]*::(?:{code_names(n)})", text) is not None


def asserts(text: str, n: int) -> list[int]:
    rx = rf"assertStatus\(\s*{n}\b|\b{n},\s*\$?\w*(?:->|\.)(?:getStatusCode|Code|status)|{code_names(n)}"
    if n in ASSERT:
        rx += rf"|assert{ASSERT[n]}\(\)"
    return [text.count("\n", 0, m.start()) + 1 for m in re.finditer(rx, text)]


def path_rx(path: str):
    """A route path as a regex over URLs in any text (after `/`): `{id}`/`:id` — any segment; None — fewer than 2 segments or
    no static segment of ≥ 3 letters (one word matches any text)."""
    segs = [x for x in path.strip("/").split("/") if x]
    if len(segs) < 2 or not any(re.fullmatch(r"[A-Za-z][\w-]{2,}", x) for x in segs):
        return None
    body = "/".join(r"[^/'\"\s?]+" if x.startswith(("{", ":")) else re.escape(x) for x in segs)
    return re.compile(rf"(?<=/){body}(?=['\"?\s#)`]|/?$)", re.M)


DECL = [re.compile(r"^func\s+(?:\([^)]*\)\s*)?([A-Z]\w*)\s*(\([^)]*\))?"), re.compile(r"^type\s+([A-Z]\w*)\s"),
        re.compile(r"^\s*(?:final\s+|abstract\s+)?(?:class|interface|trait|enum)\s+(\w+)"),
        re.compile(r"^\s*public\s+(?:static\s+)?function\s+(\w+)\s*(\([^)]*\))?")]


def git(project: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=project, capture_output=True, text=True)
    if r.returncode:
        print(f"impact.py: git {' '.join(args)}: {r.stderr.strip()}")
        sys.exit(2)
    return r.stdout


def diff(project: Path, base: str, sub: str) -> dict[str, tuple[list[str], list[str]]]:
    """{file: (added lines, removed lines)} — changed files plus new files not in git."""
    out: dict[str, tuple[list[str], list[str]]] = {}
    cur = old = None
    for line in git(project, "diff", "-U0", "--no-color", base, "--", sub).splitlines():
        if line.startswith("diff --git "):
            cur = old = None
        elif cur is None and line.startswith("--- "):
            old = line[6:] if line.startswith("--- a/") else None
        elif cur is None and line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else old
            if cur:
                out.setdefault(cur, ([], []))
        elif cur and line.startswith("+"):
            out[cur][0].append(line[1:])
        elif cur and line.startswith("-"):
            out[cur][1].append(line[1:])
    for f in git(project, "ls-files", "--others", "--exclude-standard", "--", sub).split():
        p = project / f
        if p.is_file():
            out[f] = (p.read_text(encoding="utf-8", errors="replace").splitlines(), [])
    return {f: v for f, v in out.items() if not SKIP.search(f)}


def files(project: Path, sub: str) -> dict[str, str]:
    names = git(project, "ls-files", "--cached", "--others", "--exclude-standard", "--", sub).split()
    out = {}
    for f in names:
        p = project / f
        if not SKIP.search(f) and p.is_file() and p.stat().st_size < 1_000_000:
            out[f] = p.read_text(encoding="utf-8", errors="replace")
    return out


def uses(texts: dict[str, str], word: str, skip: set[str], code_only=True) -> list[tuple[str, int]]:
    rx = re.compile(rf"(?<![\w$-]){re.escape(word)}(?![\w-])")
    out = []
    for f, t in texts.items():
        if f in skip or (code_only and not SOURCE.search(f)):
            continue
        for m in rx.finditer(t):
            out.append((f, t.count("\n", 0, m.start()) + 1))
    return out


def check(project: Path, base: str, sub: str = ".") -> int:
    changed = diff(project, base, sub)
    texts = files(project, sub)
    found, cand = [], []
    # enum values
    for f, (add, rem) in changed.items():
        if not ENUM_FILE.search(Path(f).name):
            continue
        new = {m.group(1) for ln in add if (m := ENUM_VALUE.match(ln))}
        old = {m.group(1) for ln in rem if (m := ENUM_VALUE.match(ln))}
        siblings = {m.group(1) for ln in texts.get(f, "").splitlines() if (m := ENUM_VALUE.match(ln))} - new
        for v in sorted(old - new):
            for g, n in uses(texts, v, {f}):
                found.append(f"{g}:{n}: removed enum value «{v}» ({f}) still used (impact-unhandled-usage) 🪪 impact:enum-removed")
        for v in sorted(new - old):
            cand.append(f"{f}:1: candidate — verify: new value «{v}» — show its consumer (status-without-consumer) 🪪 impact:enum-new")
            if len(siblings) < 2:
                continue
            for g, t in texts.items():
                if g == f or not SOURCE.search(g):
                    continue
                have = [s for s in siblings if re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", t)]
                if len(have) >= 2 and not re.search(rf"(?<![\w-]){re.escape(v)}(?![\w-])", t):
                    line = min(t.count("\n", 0, t.find(s)) + 1 for s in have if s in t)
                    cand.append(f"{g}:{line}: candidate — verify: lists {len(have)} values of {f} without the new «{v}» "
                                f"(enum-list-drift) 🪪 impact:enum-list")
    # environment variables
    env_files = [e for e in ENV_FILES if (project / e).is_file()]
    docs = {f: t for f, t in texts.items() if re.match(r"(README[^/]*|docs/|documentation/)", f)}
    for f, (add, _) in changed.items():
        for i, ln in enumerate(add):
            for m in ENV_READ.finditer(ln):
                name = next(g for g in m.groups() if g)
                for e in env_files:
                    if not re.search(rf"^\s*#?\s*{name}\s*=", (project / e).read_text(encoding="utf-8", errors="replace"), re.M):
                        found.append(f"{f}:1: variable {name} is not in {e} (impact-unhandled-usage) 🪪 impact:env")
                if not any(name in t for t in docs.values()):
                    cand.append(f"{f}:1: candidate — verify: variable {name} has no line in README/docs (impact-unhandled-usage) 🪪 impact:env-docs")
    # declarations
    added_decl, removed_decl = {}, {}
    for f, (add, rem) in changed.items():
        for lines, into in ((add, added_decl), (rem, removed_decl)):
            for ln in lines:
                for rx in DECL:
                    if m := rx.match(ln):
                        into.setdefault(m.group(1), (f, (m.group(2) if m.lastindex and m.lastindex > 1 else None) or ""))
    for name, (f, params) in sorted(removed_decl.items()):
        if len(name) < 4:
            continue
        if name not in added_decl:
            for g, n in uses(texts, name, {f}):
                found.append(f"{g}:{n}: removed {name} ({f}) still used (impact-unhandled-usage) 🪪 impact:symbol-removed")
        elif params and added_decl[name][1] and re.sub(r"\s", "", params) != re.sub(r"\s", "", added_decl[name][1]):
            for g, n in uses(texts, name, {added_decl[name][0]}):
                cand.append(f"{g}:{n}: candidate — verify: {name} parameters changed ({added_decl[name][0]}) (impact-unhandled-usage) "
                            f"🪪 impact:symbol-signature")
    # routes: removed path or name, not declared again
    decl = {"path": (set(), set()), "name": (set(), set())}
    where = {}
    for f, (add, rem) in changed.items():
        for k, lines in ((0, add), (1, rem)):
            for ln in lines:
                for m in ROUTE.finditer(ln):
                    decl["path"][k].add(m.group(1) if m.group(1) is not None else m.group(2))
                    where.setdefault(m.group(1) if m.group(1) is not None else m.group(2), f)
                for m in ROUTE_NAME.finditer(ln):
                    decl["name"][k].add(m.group(1))
                    where.setdefault(m.group(1), f)
    for kind, (add, rem) in decl.items():
        for v in sorted(rem - add):
            rx = path_rx(v) if kind == "path" else re.compile(rf"""(?<![\w.-]){re.escape(v)}(?![\w-])""")
            if rx is None or (kind == "name" and v.count(".") < 1):
                continue
            for g, t in texts.items():
                if g == where[v]:
                    continue
                for m in rx.finditer(t):
                    found.append(f"{g}:{t.count(chr(10), 0, m.start()) + 1}: removed route {kind} «{v}» ({where[v]}) still used "
                                 f"(impact-unhandled-usage) 🪪 impact:route-removed")
    # response codes of a changed file
    for f, (add, rem) in changed.items():
        if TEST_FILE.search(f) or not SOURCE.search(f) or f not in texts:
            continue
        new, old = codes_in(add), codes_in(rem)
        stem = re.sub(r"(Controller|Handler|Handlers|_handler|_controller)$", "", Path(f).stem, flags=re.I)
        tests = {g: t for g, t in texts.items() if TEST_FILE.search(g) and len(stem) >= 4 and stem.lower() in g.lower()}
        for n in sorted(old - new):
            if swagger_has(texts[f], n):
                cand.append(f"{f}:1: candidate — verify: response {n} is no longer returned here, its Swagger still has it "
                            f"(swagger-status-mismatch) 🪪 impact:status-removed")
            for g, t in sorted(tests.items()):
                for line in asserts(t, n)[:3]:
                    cand.append(f"{g}:{line}: candidate — verify: asserts response {n} that {f} no longer returns "
                                f"(impact-unhandled-usage) 🪪 impact:status-removed")
        for n in sorted(new - old):
            if re.search(r"#\[OA\\|@(?:Success|Failure|Router)\b", texts[f]) and not swagger_has(texts[f], n):
                cand.append(f"{f}:1: candidate — verify: new response {n} — not in this file's Swagger "
                            f"(swagger-status-mismatch) 🪪 impact:status-new")
    lines = list(dict.fromkeys(found + cand))
    for line in lines[:SHOW_MAX]:
        print(line)
    if len(lines) > SHOW_MAX:
        print(f"… {len(lines) - SHOW_MAX} more — findings first; handle these and run impact.py again (or --sub DIR)")
    print(f"impact: files: {len(changed)}; findings: {len(set(found))}; candidates: {len(set(cand))}")
    return 1 if found else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Usages of what the diff changed")
    ap.add_argument("project")
    ap.add_argument("--base", required=True)
    ap.add_argument("--sub", default=".")
    a = ap.parse_args(argv)
    return check(Path(a.project).resolve(), a.base, a.sub)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
