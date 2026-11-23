#!/usr/bin/env python3
"""Go part of the project map — `map.build` slot (schema — core `tools/map/README.md`).

  map.py <project>   stdout — part JSON: units (packages, types, exported methods, interfaces and their implementations,
                     imports within the project; a file with a syntax error — `parse_error`), entries (main, HTTP routes
                     net/http, gin, chi, echo, gorilla/mux; cobra commands; migrations), layer layout (`structure.md`)
                     from the root of each Go module (monorepo: a package's module — the nearest `go.mod` upwards);
                     env — variable names read in code (`env_reads`): `os.Getenv`/`os.LookupEnv` with a literal name,
                     struct tags `env:"NAME"`, `envconfig:"NAME"` and an UPPER_CASE `mapstructure:"NAME"` (viper reads
                     those from the environment); non-test files only, names only, never values;
                     calls — outbound HTTP (`calls`): the gosdk request builder, `http.NewRequest`, a client wrapper
                     `x.client.GetJSON(ctx, "/p")` (the receiver named client/http/api/rest/gateway) outside router
                     files; a path — literals and string constants starting with `/` joined, a value between them
                     `{}`; the address variable — from the package constructor's arguments elsewhere (fields read from env, literal names; URL/HOST/ADDR-like);
                     `auth` of a route — protecting middleware (`routes`), `cred` of a call — credentials sent
                     (`cred_marks`); not determined — no field; fields — named struct fields with the line and the
                     names of their `json`, `db`, `form` tags (`aliases`)

Parsing — `map/` (Go, standard library only, go/ast; built into the cache once per source version, no network).
An implementation of an exported interface — a type of the same Go module that has all its methods with the same
signatures (types compared without the package name); methods of embedded project structs and interfaces are in the
set, an interface with an embedded external (or unknown) type is not matched. Routes are searched in every file that
imports a router; a router is there but 0 routes — note «routes: not recognized».
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "map"))
import auth as names  # noqa: E402  — protecting and credential names, one list for every stack

SRC = Path(__file__).resolve().parent / "map"
CACHE = Path.home() / ".cache" / "jdi"
# core layer layout in plain Go (structure.md#paths) from the Go module root: domain/module in each layer
LAYERS = [
    (r"internal/domains/(?P<domain>[\w-]+)/(?P<module>[\w-]+)/", "domain", False),
    (r"internal/workflows/(?P<domain>[\w-]+)/(?P<module>[\w-]+)/", "workflow", True),
    (r"internal/entrypoints/(?:[\w-]+/)*?(?P<domain>[\w-]+)/(?P<module>[\w-]+)/[^/]+$", "entrypoint", True),
    (r"internal/infrastructure/[\w-]+/(?:[\w-]+/)*?(?P<domain>[\w-]+)/(?P<module>[\w-]+)/[^/]+$", "infrastructure", True),
]
# main module type first (schema — the `rank` field): service, interface, command; DTO, errors — last
RANK = [r"Service(Interface)?$", "kind:interface", r"(Command|Query|Workflow|Handler|Controller|Repository)$", "*",
        r"(Dto|DTO|Enum|Exception|Error|Request|Response|Mapper|Model|Resource)$"]
INPUTS = [".go", "go.mod", ".sql"]
QUAL = re.compile(r"\b\w+\.(?=[A-Za-z_])")
COBRA = re.compile(r'^\s*Use:\s*"([^"]+)"', re.M)  # console command (cobra)
VERBS = "GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|CONNECT|TRACE"
CALL = re.compile(rf"\b(\w+)\.({VERBS}|Any|Get|Post|Put|Patch|Delete|Head|Options|Connect|Trace|Handle|HandleFunc|Method|"
                  r"MethodFunc|Route|Group)\(")
SUBROUTER = re.compile(r'(\w+)\s*:?=\s*(\w+)\.PathPrefix\(\s*"([^"]*)"\s*\)\.Subrouter\(\)')  # gorilla/mux
STR = re.compile(r'^\s*"([^"]*)"\s*$')
SEL = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
MUX_USE = re.compile(r"\bNewServeMux\(|\.(?:Handle|HandleFunc)\(")


def binary() -> Path:
    files = [SRC / "go.mod"] + sorted(SRC.glob("*.go"))
    digest = hashlib.sha1(b"".join(f.name.encode() + b"\0" + f.read_bytes() for f in files)).hexdigest()[:10]
    out = CACHE / f"gomap-{digest}"
    if not out.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="gomap-src-", dir=CACHE))
        for f in files:
            shutil.copyfile(f, work / f.name)
        env = dict(os.environ, GOFLAGS="-mod=mod", GOPROXY="off", GOWORK="off")
        try:
            r = subprocess.run(["go", "build", "-o", str(out), "."], cwd=work, env=env, capture_output=True, text=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        if r.returncode:
            sys.exit("Go parser (map/) failed to build:\n" + r.stderr)
    return out


def layout(modules: list[dict]) -> list[dict]:
    """Layout rules from the root of each Go module; a module not at the root — its directory as the `root` group of the map module name."""
    roots = sorted({m["dir"] for m in modules} or {"."}, key=lambda d: (-len(d), d))
    out = []
    for d in roots:
        head = "^" if d == "." else f"^(?P<root>{re.escape(d)})/"
        for rx, layer, join in LAYERS:
            rule = {"match": head + rx, "layer": layer}
            if join:
                rule["join"] = True
            out.append(rule)
    return out


def method_sets(data: dict) -> dict:
    """(directory, type) → (methods with signatures without packages, set complete): with embedded project types."""
    idx = {(p["dir"], t["name"]): t for p in data["packages"] or [] for f in p["files"] for t in f.get("types") or []}
    memo = {}

    def walk(key, seen):
        if key in memo:
            return memo[key]
        t = idx.get(key)
        if t is None or key in seen:
            return {}, False
        own = {m: QUAL.sub("", s) for m, s in (t.get("sigs") or {}).items()}
        full, complete = {}, True
        for e in t.get("embeds") or []:
            if e.get("ext"):
                complete = False
                continue
            sub, ok = walk((e["dir"], e["name"]), seen | {key})
            full.update(sub)
            complete &= ok
        full.update(own)
        memo[key] = (full, complete)
        return memo[key]

    return {k: walk(k, frozenset()) for k in idx}


def mask(text: str) -> str:
    """Strings, runes and comments → spaces of the same length: brackets are counted only in code."""
    out, i, n = list(text), 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
        elif c == "/" and text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
        elif c in "\"'`":
            j = i + 1
            while j < n and text[j] != c and not (c != "`" and text[j] == "\n"):
                j += 2 if text[j] == "\\" and c != "`" else 1
            j += 1
            for k in range(i + 1, min(j - 1, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        else:
            i += 1
            continue
        for k in range(i, j):
            if out[k] != "\n":
                out[k] = " "
        i = j
    return "".join(out)


def close(code: str, pos: int, opening: str, closing: str) -> int:
    """Position of the matching closing bracket for the opening one at pos (no pair — end of text)."""
    depth = 0
    for i in range(pos, len(code)):
        if code[i] == opening:
            depth += 1
        elif code[i] == closing:
            depth -= 1
            if depth == 0:
                return i
    return len(code)


def split_args(code: str, text: str, start: int, end: int) -> list[tuple[str, int]]:
    """Top-level call arguments: (source text, start)."""
    out, depth, s = [], 0, start
    for i in range(start, end):
        c = code[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            out.append((text[s:i], s))
            s = i + 1
    if text[s:end].strip():
        out.append((text[s:end], s))
    return out


def target_of(arg: str) -> str:
    """Handler for display: `h.X`, `h.X()`, a function name; a wrapper `Wrap(http.HandlerFunc(h.X), …)` — the first `h.X`
    without a call."""
    a = arg.strip()
    m = re.fullmatch(r"([A-Za-z_][\w.]*)(?:\(\s*\))?", a)
    if m:
        return m.group(1)
    if a.startswith("func"):
        return "func"
    for s in SEL.finditer(a):
        rest = a[s.end():].lstrip()
        if not rest.startswith("(") or re.match(r"\(\s*\)", rest):
            return s.group(0)
    return ""


def join_path(prefix: str, path: str) -> str:
    p = prefix if path in ("", "/") and prefix else prefix + path
    return re.sub(r"/{2,}", "/", p) or "/"


USE = re.compile(r"\b(\w+)\.Use\(")
WITH = re.compile(r"\b(\w+)\.With\(")  # chi: r.With(mw).Get("/p", h)
AFTER_WITH = re.compile(rf"\s*\.({VERBS}|Get|Post|Put|Patch|Delete|Head|Options|Handle|HandleFunc|Method|MethodFunc|Route|Group)\(")
CTOR = re.compile(r"\b(\w+)\s*:?=\s*(?:gin\.(?:New|Default)|chi\.NewRouter|echo\.New|http\.NewServeMux|mux\.NewRouter)\(")
WRAPPER = re.compile(r"(?:^|\.)(?:Wrap|Chain|Handler|Middleware)\w*$", re.I)
NOT_MW = {"http.HandlerFunc", "http.Handler", "http.StripPrefix"}


def mw_names(code: str, skip: str = "") -> list[str]:
    """Middleware names of one masked argument: an identifier (`authMW`, `auth.APIKey`), a constructor's callee
    (`mw.JWT(cfg)` → `mw.JWT`), the parts of a wrapper (`Wrap(http.HandlerFunc(h.X), adminAuth)` → `adminAuth`), an inline
    `func` — `func` (unknown); `skip` — the handler itself (`h.Login` is no middleware)."""
    a = code.strip()
    if not a or a == skip:
        return []
    if a.startswith("func"):
        return ["func"]
    if re.fullmatch(r"[A-Za-z_][\w.]*(?:\(\s*\))?", a):
        n = re.sub(r"\(\s*\)$", "", a)
        return [] if n in (skip, "nil") else [n]
    call = re.match(r"([A-Za-z_][\w.]*)\s*\(", a)
    if not call:
        return [a[:40]]  # an expression not read — unknown
    callee = call.group(1)
    if callee in NOT_MW or WRAPPER.search(callee):
        end = close(a, call.end() - 1, "(", ")")
        return [n for x, _ in split_args(a, a, call.end(), end) for n in mw_names(x, skip)]
    return [] if callee == skip else [callee]


def leaves(code: str, v: str) -> bool:
    """The router `v` leaves the file's reach: passed to a call, assigned, returned — anything but a receiver
    (`v.Get(…)`), `ListenAndServe(addr, v)` or `Handler: v`."""
    for m in re.finditer(rf"(?<![\w.]){re.escape(v)}\b(?!\s*(?:\.|:?=[^=]))", code):
        before = code[max(0, m.start() - 60):m.start()]
        if re.match(r"\s+\*?[A-Za-z_][\w.]*", code[m.end():]) and re.search(r"[(,]\s*$", before):
            continue  # a parameter of the same name: `func(r chi.Router)`
        if not re.search(r"(?:ListenAndServe(?:TLS)?\(\s*[^,()]*,\s*|Handler\s*:\s*)$", before):
            return True
    return False


def routes(text: str, file: str) -> list[dict]:
    """Routes of a file: net/http ServeMux, gin, chi, echo, gorilla/mux; group prefixes (`g := r.Group("/p")`,
    `r.Route("/p", func(r chi.Router) {...})`, `PathPrefix().Subrouter()`) — within their block. `auth` of a route
    (`../../tools/map/auth.py`, `verdict`) — from the names of its middleware arguments, its handler's wrappers
    (`mux.Handle("/p", auth(h))`, `Wrap(http.HandlerFunc(h.X), adminAuth)`), `Use` of its router and groups in scope,
    `With(mw)` (chi), a wrap of the router created in the file (`Wrap(mux, auth)`): protecting names — the list; [] —
    only for a router created in the file that never leaves it (used as a receiver, served by `ListenAndServe` or
    `Handler:`) with every name known not to protect; else no field (a router from elsewhere may get `Use` there)."""
    code = mask(text)
    blocks, stack = [], []
    for i, c in enumerate(code):
        if c == "{":
            stack.append(i)
        elif c == "}" and stack:
            blocks.append((stack.pop(), i))
    binds = []  # (variable, prefix, start, end, inherited protecting names, parent variable)
    uses = []  # (variable, protecting names, start, end)

    def bind_of(var: str, pos: int):
        return max((b for b in binds if b[0] == var and b[2] <= pos <= b[3]), key=lambda b: b[2], default=None)

    def prefix(var: str, pos: int) -> str:
        best = bind_of(var, pos)
        return best[1] if best else ""

    def mw_at(var: str, pos: int) -> list[str]:
        best = bind_of(var, pos)
        own = [n for v, ns, s, e in uses if v == var and s <= pos <= e for n in ns]
        return list(dict.fromkeys((best[4] if best else []) + own))

    def root(var: str, pos: int) -> str:
        seen = set()
        while (b := bind_of(var, pos)) and b[5] and var not in seen:
            seen.add(var)
            var, pos = b[5], b[2]
        return var

    def scope_end(pos: int) -> int:
        inner = [e for s, e in blocks if s < pos < e]
        return min(inner) if inner else len(code)

    created = {m.group(1) for m in CTOR.finditer(code)}
    wraps = {}  # a router created here → protecting names of the call wrapping it (`Wrap(mux, auth)`)
    for v in created:
        for m in re.finditer(rf"(?<![\w.]){re.escape(v)}\b(?!\s*(?:\.|:?=))", code):
            start = max((s for s, e in blocks if s < m.start() < e), default=-1) + 1
            opened = []
            for k in range(start, m.start()):
                if code[k] == "(":
                    opened.append(k)
                elif code[k] == ")" and opened:
                    opened.pop()
            outer = None  # the outermost call wrapping v: a wrapper by name (`Wrap`, `Chain`) or a protecting one (`auth(mux)`)
            for k in reversed(opened):
                callee = re.search(r"([\w.]+)\s*$", code[:k])
                if not callee or not (WRAPPER.search(callee.group(1)) or names.protects(callee.group(1))):
                    break
                outer = callee.start()
            if outer is not None:
                wraps.setdefault(v, []).extend(mw_names(code[outer:close(code, code.index("(", outer), "(", ")") + 1], v))
    escaped = {v for v in created if leaves(code, v)}
    echo = "labstack/echo" in text
    events = sorted([(m.start(), "call", m.group(1), m.group(2), m.end() - 1, []) for m in CALL.finditer(code)] +
                    [(m.start(), "use", m.group(1), "", m.end() - 1, []) for m in USE.finditer(code)] +
                    [(m.start(), "sub", m, "", 0, []) for m in SUBROUTER.finditer(text)], key=lambda x: x[0])
    for m in WITH.finditer(code):
        end = close(code, m.end() - 1, "(", ")")
        nxt = AFTER_WITH.match(code, end + 1)
        if nxt:
            events.append((m.start(), "call", m.group(1), nxt.group(1), nxt.end() - 1,
                           [n for a, st in split_args(code, text, m.end(), end) for n in mw_names(code[st:st + len(a)])]))
    events.sort(key=lambda x: x[0])
    out = []
    for pos, kind, recv, meth, open_at, extra in events:
        if kind == "sub":
            m = recv
            binds.append((m.group(1), prefix(m.group(2), pos) + m.group(3), pos, scope_end(pos), mw_at(m.group(2), pos),
                          m.group(2)))
            continue
        end = close(code, open_at, "(", ")")
        args = split_args(code, text, open_at + 1, end)
        if not args:
            continue
        if kind == "use":
            uses.append((recv, [n for a, st in args for n in mw_names(code[st:st + len(a)])], pos, scope_end(pos)))
            continue
        lit = STR.match(args[0][0])
        if meth in ("Route", "Group"):
            base = prefix(recv, pos) + (lit.group(1) if lit else "")
            inherit = mw_at(recv, pos) + extra
            fn = next(((a, s) for a, s in args if a.lstrip().startswith("func")), None)
            if fn:  # chi: Route("/p", func(r chi.Router) {...}), Group(func(r chi.Router) {...})
                inner = re.match(r"\s*func\s*\(\s*(\w+)", fn[0])
                body = code.find("{", fn[1])
                if inner and 0 <= body < end:
                    binds.append((inner.group(1), base, body, close(code, body, "{", "}"), inherit, recv))
            elif lit:  # gin, echo: g := r.Group("/p", mw…)
                assign = re.search(r"(\w+)\s*:?=\s*$", code[max(0, pos - 80):pos])
                if assign:
                    more = [n for a, st in args[1:] for n in mw_names(code[st:st + len(a)])]
                    binds.append((assign.group(1), base, pos, scope_end(pos), inherit + more, recv))
            continue
        if meth in ("Method", "MethodFunc"):  # chi: Method("GET", "/p", h)
            path = STR.match(args[1][0]) if len(args) > 2 else None
            if not (lit and path):
                continue
            verb, route, rest = lit.group(1).upper(), path.group(1), args[2:]
        elif meth in ("Handle", "HandleFunc"):
            if not lit or len(args) < 2:
                continue
            path = STR.match(args[1][0]) if len(args) > 2 else None
            if path and re.fullmatch(VERBS, lit.group(1)):  # gin: Handle("GET", "/p", h)
                verb, route, rest = lit.group(1), path.group(1), args[2:]
            else:
                pat = re.match(rf"(?:({VERBS})\s+)?(\S*)$", lit.group(1))
                if not pat:
                    continue
                verb, route, rest = pat.group(1), pat.group(2), args[1:]
            if not verb:  # gorilla/mux: .Methods("GET")
                after = re.match(r'\s*\.Methods\(\s*"(\w+)"', text[end + 1:end + 80])
                verb = after.group(1).upper() if after else "ANY"
        else:  # gin, echo, chi: r.GET("/p", mw, h.X), r.Get("/p", h.X)
            if not lit or len(args) < 2 or not re.match(r"^(/|:|$)", lit.group(1)):
                continue
            verb, route, rest = ("ANY" if meth == "Any" else meth.upper()), lit.group(1), args[1:]
        item = {"kind": "http", "name": f"{verb} {join_path(prefix(recv, pos), route)}", "file": file}
        tgt = target_of(args[-1][0])
        if tgt:
            item["target"] = tgt
        handler = rest[0] if echo else rest[-1]  # echo: e.GET("/p", h, mw…); others — the handler last
        top = root(recv, pos)
        found = mw_at(recv, pos) + extra + [n for n in wraps.get(top, []) if names.protects(n)]
        for a, st in rest:
            found += mw_names(code[st:st + len(a)], target_of(a) if (a, st) == handler else "")
        mark = names.verdict(found, [names.kind(n) for n in found], top in created and top not in escaped)
        if mark is not None:
            item["auth"] = mark
        out.append(item)
    return out


ENV_CALL = re.compile(r'\bos\.(?:Getenv|LookupEnv)\(\s*"([A-Za-z_][A-Za-z0-9_]*)"')
STRUCT_TAG = re.compile(r"`([^`\n]*)`")
ENV_TAG = re.compile(r'(?:^|\s)(?:env|envconfig):"([A-Za-z_][A-Za-z0-9_]*)|(?:^|\s)mapstructure:"([A-Z][A-Z0-9]*_[A-Z0-9_]*)"')
COMMENT = re.compile(r"/\*.*?\*/|(?:^|(?<=\s))//[^\n]*", re.S)  # `http://` in a string is not a comment


def env_reads(project: Path, files: list[str]) -> list[dict]:
    """[{"name", "file"}] — variables read in code, the first file in path order; comments skipped, tags only inside a
    struct tag (backticks)."""
    out = {}
    for f in sorted(files):
        try:
            text = COMMENT.sub("", (project / f).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        tags = [m for t in STRUCT_TAG.finditer(text) for m in ENV_TAG.finditer(t.group(1))]
        for m in [*ENV_CALL.finditer(text), *tags]:
            name = next(g for g in m.groups() if g)
            out.setdefault(name, {"name": name, "file": f})
    return sorted(out.values(), key=lambda e: e["name"])


BUILDER = re.compile(r"\bNew(Get|Post|Put|Patch|Delete)HttpRequestBuilder\b")  # gosdk request builder; type args skipped
NEW_REQUEST = re.compile(r"\bhttp\.NewRequest(?:WithContext)?\(")
CLIENT_CALL = re.compile(r"\.(Get|Post|Put|Patch|Delete)[A-Z]?\w*\(")  # a client wrapper: c.GetJSON(ctx, "/p", …)
FIELD_TAG = re.compile(r'^\s*(\w+)\s+[^`\n]*`[^`\n]*(?:mapstructure|env|envconfig):"([A-Z][A-Z0-9_]*)"', re.M)
FIELD_ENV = re.compile(r'\b(\w+)\s*[:=]\s*[\w.]*\(\s*"([A-Z][A-Z0-9]*_[A-Z0-9_]*)"')  # Field: env.URL("X"), x = os.Getenv("X")
ADDRESS = re.compile(r"URL|URI|HOST|ADDR|ENDPOINT", re.I)
CLIENT_RECV = re.compile(r"client|http|api|rest|gateway", re.I)
FORMAT_ARG = re.compile(r"%[-+# 0-9.]*[a-zA-Z]")


LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"|`([^`]*)`')


def concat(arg: str) -> list[str]:
    """Top-level operands of `a + "b" + f(c)` (strings and brackets respected)."""
    parts, depth, start, i = [], 0, 0, 0
    while i < len(arg):
        ch = arg[i]
        if ch in "\"`":
            m = LITERAL.match(arg, i)
            i = m.end() if m else len(arg)
            continue
        depth += ch in "([{"
        depth -= ch in ")]}"
        if ch == "+" and not depth:
            parts.append(arg[start:i].strip())
            start = i + 1
        i += 1
    return parts + [arg[start:].strip()]


def url_path(arg: str, consts: dict | None = None) -> str | None:
    """The request path in a URL argument: `fmt.Sprintf("%s/p/%d", base, id)`, `base + "/p/" + id + "/q"`, `"/p"`,
    `host + eventPath` (a string constant starting with `/`, `consts`) → `/p/{}/q`: literals joined, a value between
    them — `{}`; no literal starting with `/` (after a leading `%s` of the base) — None."""
    consts = consts or {}
    paths = {k: v for k, v in consts.items() if v.startswith("/")}
    arg = " + ".join(f'"{paths[op.split(".")[-1]]}"' if op.split(".")[-1] in paths and re.fullmatch(r"[\w.]+", op)
                     else op for op in concat(arg)) if paths and "Sprintf" not in arg else arg
    lit = LITERAL.search(arg)
    if not lit:
        return None
    if "Sprintf" in arg[:lit.start()]:
        path = lit.group(1) if lit.group(1) is not None else lit.group(2)
        path = FORMAT_ARG.sub("{}", re.sub(r"^%[sv]", "", path))
    else:
        path = ""
        for op in concat(arg):
            m = LITERAL.fullmatch(op)
            if m:
                path += m.group(1) if m.group(1) is not None else m.group(2)
            elif path:  # a value after the first literal; before it — the base address
                path += "{}"
    path = path.split("?", 1)[0]
    return path if path.startswith("/") else None


def field_envs(project: Path, files: list[str]) -> dict:
    """Struct field or variable → the env variables it is read from (tags `mapstructure`/`env`/`envconfig`, a call with a
    literal UPPER_CASE name); one name in several structs (`Billing.URL`, `CityParking.URL`) — all of them."""
    out: dict[str, set] = {}
    for f in files:
        try:
            text = (project / f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in [*FIELD_TAG.finditer(text), *FIELD_ENV.finditer(text)]:
            out.setdefault(m.group(1), set()).add(m.group(2))
    return out


def selector_envs(chain: list[str], envs: dict) -> list[str]:
    """Env variables of a selector `cfg.Billing.URL`: the last field's; several — the one naming the previous field
    (`BILLING_URL`), else all (the caller lists them, nothing is guessed)."""
    names = sorted(envs.get(chain[-1], ()))
    if len(names) > 1 and len(chain) > 1:
        own = [n for n in names if re.sub(r"[^a-z0-9]", "", chain[-2].lower()) in n.lower().replace("_", "")]
        names = own if len(own) == 1 else names
    return names


def call_base(project: Path, file: str, files: list[str], envs: dict, texts: dict) -> list[str]:
    """Env variables with an address that the client in `file` is built from: the arguments of its package's constructor
    `<pkg>.New…(…)` in other files — selectors of fields read from env and literal names; only address-like names
    (URL, HOST, ADDR…). Several — all, sorted (the system map asks); none — []."""
    pkg = Path(file).parent.name
    found = set()
    for f in files:
        if Path(f).parent == Path(file).parent:
            continue
        text = texts.get(f)
        if text is None:
            try:
                text = texts[f] = (project / f).read_text(encoding="utf-8", errors="replace")
            except OSError:
                texts[f] = ""
                continue
        if f"{pkg}.New" not in text:
            continue
        code = mask(text)
        for m in re.finditer(rf"\b{re.escape(pkg)}\.New\w*\(", code):
            span = text[m.end():close(code, m.end() - 1, "(", ")")]
            names = [n for sel in re.findall(r"\w+(?:\.\w+)+", span) for n in selector_envs(sel.split("."), envs)
                     if sel.split(".")[-1] in envs]
            names += re.findall(r'"([A-Z][A-Z0-9]*_[A-Z0-9_]*)"', span)
            found |= {n for n in names if ADDRESS.search(n)}
    return sorted(found)


HEADER_SET = re.compile(r'\.(?:Header\.)?(?:Set|Add)\(\s*(?:"([^"]+)"|([\w.]+))\s*,\s*([^\n]*)')
HEADER_INDEX = re.compile(r'\.Header\[\s*(?:"([^"]+)"|([^\]]+))\]\s*=\s*([^\n]*)')
BASIC = re.compile(r"\.SetBasicAuth\(([^\n]*)")
HEADER_MAP = re.compile(r"(SetRequestHeaders|SetHeaders|SetQueryParams|http\.Header)\s*\(?\s*")
HOLDER = re.compile(r"\b(\w+)\s*:?=\s*(?:[\w.]*\.(?:Header|URL\.Query\(\))|url\.Values\s*\{|make\(\s*url\.Values|http\.Header\s*\{)")
HIDDEN = re.compile(r"\bAddCookie\(|\bRawQuery\s*=|\bSetCookie\(|\.Header\s*=")
URL_QUERY = re.compile(r'[?&]([\w.-]+)=')
CONST = re.compile(r'\b(\w+)\s*=\s*"([^"]+)"')
OWN_CLIENT = re.compile(r"\bhttp\.(?:Client\s*\{|DefaultClient\b|Get\(|Post\(|PostForm\(|Head\()")
TRANSPORT = re.compile(r"\bRoundTrip\(|\bTransport\s*:|RoundTripper|oauth2|clientcredentials|\.Client\(\s*ctx")


REQUEST_VAR = re.compile(r"\b(\w+)\s*(?:,\s*\w+\s*)?:?=\s*http\.NewRequest(?:WithContext)?\(")


def handed(text: str) -> bool:
    """A request (`req, _ := http.NewRequest(…)`) passed to a call other than `….Do(req)` or `http.…` — a signer, an
    option, a decorator may add credentials there (`signer.Sign(req)`, `o(req)`)."""
    code = mask(text)
    for var in {m.group(1) for m in REQUEST_VAR.finditer(code)} - {"_", "err"}:
        for m in re.finditer(rf"(?<![\w.]){re.escape(var)}\b(?!\s*(?:\.|:?=[^=]))", code):
            opened, depth = None, 0
            for k in range(m.start() - 1, max(-1, m.start() - 400), -1):
                depth += {")": 1, "(": -1}.get(code[k], 0)
                if depth < 0:
                    opened = k
                    break
            if opened is None:
                continue
            callee = re.search(r"([\w.]*)\s*$", code[:opened]).group(1)
            if callee and not (callee.endswith(".Do") or callee.startswith("http.") or callee in ("Do", "len")):
                return True
    return False


def cred_marks(text: str, envs: dict, shared: dict | None = None) -> tuple[list[dict], bool]:
    """Credentials a request built in Go text sends: `Header.Set/Add` and `Header[…] =` of a credential header (a
    literal or a constant of the text), `SetBasicAuth`, a header or query map literal (gosdk `SetRequestHeaders`,
    `SetQueryParams`, `http.Header{…}`), `Set/Add` on a header or query holder (`h := req.Header`,
    `v := req.URL.Query()`), `?token=` in a URL literal; and whether something is not read to the end (opaque): a header
    name from a variable, a map from a variable, `AddCookie`, `RawQuery =`, a credential word (`auth.CRED_WORD`) outside
    what was recognized (comments skipped). `shared` — string constants of the project (`requestid.HeaderName`)."""
    text = COMMENT.sub("", text)
    consts = {**(shared or {}), **{m.group(1): m.group(2) for m in CONST.finditer(text)}}
    holders = {m.group(1) for m in HOLDER.finditer(text)}
    out, opaque, spans = [], bool(HIDDEN.search(text)), []

    def add(kind, name, value, span):
        out.append({"kind": kind, "header": name, "env": value_env(value, envs)})
        spans.append(span)

    def header_name(lit, ident):
        """(name, read): a literal, a constant of the text, a credential-like identifier; else not read."""
        if lit is not None:
            return lit, True
        name = consts.get(ident.strip().split(".")[-1])
        return (name, True) if name else (ident.strip(), names.cred_name(ident))

    for m in HEADER_SET.finditer(text):
        recv = re.search(r"([\w.]+)$", text[:m.start()])
        on_header = m.group(0).startswith(".Header.")
        if not on_header and not (recv and recv.group(1).split(".")[-1] in holders):
            continue
        query = not on_header and bool(re.search(r"\b%s\s*:?=\s*(?:[\w.]*URL\.Query|url\.Values|make\(\s*url\.Values)"
                                                 % re.escape(recv.group(1).split(".")[-1]), text))
        name, read = header_name(m.group(1), m.group(2) or "")
        if not read:
            opaque = True
        elif names.cred_name(name):
            add("query" if query else names.cred_kind(name, m.group(3)), name, m.group(3), (m.start(), m.end()))
        else:
            spans.append((m.start(), m.end()))
    for m in HEADER_INDEX.finditer(text):
        name, read = header_name(m.group(1), m.group(2) or "")
        if not read:
            opaque = True
        elif names.cred_name(name):
            add(names.cred_kind(name, m.group(3)), name, m.group(3), (m.start(), m.end()))
    for m in BASIC.finditer(text):
        add("basic", "Authorization", m.group(1), (m.start(), m.end()))
    for m in HEADER_MAP.finditer(text):
        query = m.group(1) == "SetQueryParams"
        body = re.match(r"(?:map\[string\](?:\[\])?string)?\s*\{", text[m.end():])
        if not body:
            opaque |= m.group(1) != "http.Header"
            continue
        start = m.end() + body.end() - 1
        stop = close(mask(text), start, "{", "}")
        inner = text[start + 1:stop]
        opaque |= bool(re.search(r"(?:^|,)\s*[A-Za-z_][\w.]*\s*:", inner))  # a key from a constant or variable
        for k in re.finditer(r'"([^"]+)"\s*:\s*([^,\n}]*)', inner):
            if names.cred_name(k.group(1)):
                add("query" if query else names.cred_kind(k.group(1), k.group(2)), k.group(1), k.group(2), (m.start(), stop))
    for lit in LITERAL.finditer(text):
        value = lit.group(1) if lit.group(1) is not None else lit.group(2)
        if "?" in value or value.startswith("&"):
            for q in URL_QUERY.finditer(value):
                if names.cred_name(q.group(1)):
                    out.append({"kind": "query", "header": q.group(1), "env": None})
                    spans.append((lit.start(), lit.end()))
    opaque |= handed(text)
    line_spans = [(text.rfind("\n", 0, a) + 1, (text.find("\n", b) + 1 or len(text) + 1) - 1) for a, b in spans]
    opaque |= names.residue(text, line_spans)
    return [x for n, x in enumerate(out) if x not in out[:n]], opaque


def value_env(value: str, envs: dict) -> str | None:
    """The credential env variable of a value: a literal UPPER_CASE name (`os.Getenv("X")`) or a selector of a field read
    from env (`cfg.Billing.Token`); one — it, else None."""
    lit = re.findall(r'"([A-Z][A-Z0-9]*_[A-Z0-9_]*)"', value)
    sel = [n for x in re.findall(r"\w+(?:\.\w+)+", value) if x.split(".")[-1] in envs
           for n in selector_envs(x.split("."), envs)]
    found = sorted({n for n in lit + sel if names.CRED_ENV.search(n)})
    return found[0] if len(found) == 1 else None


def package_text(project: Path, folder: Path, files: list[str], texts: dict) -> str:
    """Non-test Go files of one package (folder), joined."""
    out = []
    for f in files:
        if Path(f).parent == folder and not f.endswith("_test.go"):
            if f not in texts:
                try:
                    texts[f] = (project / f).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    texts[f] = ""
            out.append(texts[f])
    return "\n".join(out)


def site_envs(project: Path, folders: list[Path], files: list[str], envs: dict, texts: dict) -> list[str]:
    """Credential env variables among the arguments of the packages' constructors `<pkg>.New…(…)` elsewhere (as
    `call_base` does for the address)."""
    found = set()
    for folder in folders:
        pkg = folder.name
        for f in files:
            text = texts.get(f)
            if Path(f).parent == folder or not text or f"{pkg}.New" not in text:
                continue
            code = mask(text)
            for m in re.finditer(rf"\b{re.escape(pkg)}\.New\w*\(", code):
                span = text[m.end():close(code, m.end() - 1, "(", ")")]
                got = [n for sel in re.findall(r"\w+(?:\.\w+)+", span) if sel.split(".")[-1] in envs
                       for n in selector_envs(sel.split("."), envs)] + re.findall(r'"([A-Z][A-Z0-9]*_[A-Z0-9_]*)"', span)
                found |= {n for n in got if names.CRED_ENV.search(n)}
    return sorted(found)


def wrapper_folder(text: str, recv_field: str, pkg_text: str, files: list[str]) -> Path | None:
    """The project package of a client wrapper: the type of field `recv_field` (`client *httpclient.Client`) → its import
    path → the project folder whose path ends it."""
    t = re.search(rf"\b{re.escape(recv_field)}\s+\*?(\w+)\.\w+", pkg_text)
    imp = re.search(rf'(?:\b{t.group(1)}\s+)?"([^"]*/{t.group(1)})"', text) if t else None
    if not imp:
        imp = re.search(rf'\b{t.group(1)}\s+"([^"]+)"', text) if t else None
    if not imp:
        return None
    dirs = {Path(f).parent for f in files}
    hit = [d for d in dirs if d.as_posix() != "." and imp.group(1).endswith("/" + d.as_posix())]
    return max(hit, key=lambda d: len(d.as_posix())) if hit else None


def request_cred(text: str, envs: dict, near: list[str], shared: dict) -> list[dict] | None:
    """`cred` of requests built in a package's text: marks; a credential env among constructor arguments — `header:
    null`; none — [] only when nothing is opaque and the package builds its own `http.Client` (or the default one)
    without a custom transport or oauth2, else None (an injected client may add them)."""
    marks, opaque = cred_marks(text, envs, shared)
    for c in marks:
        if not c["env"] and len(near) == 1:
            c["env"] = near[0]
    if marks:
        return marks
    if near:
        return [{"kind": "header", "header": None, "env": x} for x in near]
    return [] if not opaque and OWN_CLIENT.search(text) and not TRANSPORT.search(text) else None


def chain_end(code: str, pos: int) -> int:
    """End of a method chain whose first call opens at pos: `.SetJSONBody(…).GetResult()`."""
    end = close(code, pos, "(", ")")
    while True:
        m = re.match(r"\s*\.\s*\w+\s*\(", code[end + 1:])
        if not m:
            return end + 1
        end = close(code, end + m.end(), "(", ")")


def calls(project: Path, files: list[str], skip: set[str]) -> list[dict]:
    """[{"base", "method", "path", "file", "line", "cred"}] — outbound HTTP calls: the gosdk request builder,
    `http.NewRequest`, a client wrapper `x.GetJSON(ctx, "/p")` (files without a router only — `r.Get("/p", h)` is a
    route); `base` — the env variable of the address (`call_base`), several — `bases`, none — no field; `cred` — the
    credentials sent: the builder's chain, the request's package (`request_cred`), a wrapper — its package and the
    caller's; a credential env among constructor arguments without a header read — `header: null`; not determined — no
    field."""
    envs, texts, out, shared = field_envs(project, files), {}, [], {}
    for f in files:
        try:
            for m in CONST.finditer(COMMENT.sub("", (project / f).read_text(encoding="utf-8", errors="replace"))):
                if m.group(1) not in shared or names.cred_name(m.group(2)):  # one credential value wins
                    shared[m.group(1)] = m.group(2)
        except OSError:
            pass
    for f in sorted(files):
        if f.endswith("_test.go") or "/testdata/" in "/" + f:
            continue
        try:
            text = texts[f] = (project / f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        code = mask(text)
        found = []
        consts = {**shared, **{m.group(1): m.group(2) for m in CONST.finditer(COMMENT.sub("", text))}}
        for rx, kind in ((BUILDER, "builder"), (NEW_REQUEST, "request"), (CLIENT_CALL, "client")):
            if kind == "client" and f in skip:
                continue
            for m in rx.finditer(code):
                open_at = m.end() - 1
                if kind == "builder":  # NewGetHttpRequestBuilder[builder.Response[T]](ctx, url)
                    open_at = m.end()
                    while open_at < len(code) and code[open_at] == "[":
                        open_at = close(code, open_at, "[", "]") + 1
                    if open_at >= len(code) or code[open_at] != "(":
                        continue
                args = split_args(code, text, open_at + 1, close(code, open_at, "(", ")"))
                field = ""
                if kind == "builder":
                    method, url = m.group(1).upper(), args[1][0] if len(args) > 1 else ""
                elif kind == "request":
                    args = args[1:] if "WithContext" in m.group(0) else args
                    if len(args) < 2:
                        continue
                    verb = re.search(r'http\.Method(\w+)|"(\w+)"', args[0][0])
                    method = (verb.group(1) or verb.group(2)).upper() if verb else "ANY"
                    url = args[1][0]
                else:  # the receiver names an HTTP client: `r.client.GetJSON`, `api.Get`; `cache.Get`, `r.Get` — not
                    recv = re.search(r"(\w+)\s*$", code[:m.start()])
                    if not recv or not CLIENT_RECV.search(recv.group(1)):
                        continue
                    method, field = m.group(1).upper(), recv.group(1)
                    url = next((a for a, _ in args if url_path(a, consts)), "")
                path = url_path(url, consts)
                if path:
                    found.append(({"method": method, "path": path, "file": f, "line": text.count("\n", 0, m.start()) + 1},
                                  kind, field, text[m.start():chain_end(code, open_at)] if kind == "builder" else ""))
        if found:
            bases = call_base(project, f, files, envs, texts)
            folder = Path(f).parent
            own = package_text(project, folder, files, texts)
            creds = {}
            for c, kind, field, chain in found:
                if len(bases) == 1:
                    c["base"] = bases[0]
                elif bases:
                    c["bases"] = bases
                key = (kind, field)
                if kind == "builder":  # the whole request is in the chain; assigned and finished later — not read
                    marks, opaque = cred_marks(chain, envs, shared)
                    done = re.search(r"\.\s*(?:GetResult|Do)\(", chain)
                    creds[key] = marks if marks or (done and not opaque) else None
                    if creds[key]:
                        near = site_envs(project, [folder], files, envs, texts)
                        for x in creds[key]:
                            x["env"] = x["env"] or (near[0] if len(near) == 1 else None)
                elif key not in creds:
                    wrap = wrapper_folder(text, field, own, files) if kind == "client" else folder
                    if wrap is None:
                        creds[key] = None
                    else:
                        near = site_envs(project, sorted({folder, wrap}), files, envs, texts)
                        body = own if wrap == folder else own + "\n" + package_text(project, wrap, files, texts)
                        creds[key] = request_cred(body, envs, near, shared)
                if creds[key] is not None:
                    c["cred"] = creds[key]
                out.append(c)
    return out


def main():
    project = Path(sys.argv[1]).resolve()
    if not shutil.which("go"):
        sys.exit("no go — cannot build the Go parser")
    r = subprocess.run([str(binary()), str(project)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"Go parser: {r.stderr.strip()[-300:]}")
    data = json.loads(r.stdout)
    sets = method_sets(data)
    ifaces = []  # (package.Interface, directory, Go module, methods)
    for p in data["packages"] or []:
        for f in p["files"]:
            for t in f.get("types") or []:
                ms, complete = sets[(p["dir"], t["name"])]
                if t["kind"] == "interface" and ms and complete and t["name"][:1].isupper():
                    ifaces.append((f"{p['name']}.{t['name']}", p["dir"], p.get("module"), set(ms.items())))
    units, entries, router_files = [], [], []
    for p in data["packages"] or []:
        if p.get("main"):
            main_go = next((f["file"] for f in p["files"] if f["file"].endswith("main.go")), p["files"][0]["file"])
            entries.append({"kind": "main", "name": p["dir"], "file": main_go})
        for i, f in enumerate(p["files"]):
            if f.get("parse_error"):
                units.append({"file": f["file"], "types": [], "parse_error": f["parse_error"]})
                continue
            types = []
            for t in f.get("types") or []:
                exported = [m for m in t.get("methods") or [] if m[:1].isupper()]
                if not (t["name"][:1].isupper() or exported):
                    continue
                item = {"name": t["name"], "kind": t["kind"], "line": t["line"], "methods": exported}
                if t["kind"] != "interface":
                    have = set(sets[(p["dir"], t["name"])][0].items())
                    impl = [n if d != p["dir"] else n.split(".", 1)[1]
                            for n, d, mod, ms in ifaces if mod == p.get("module") and have and ms <= have]
                    if impl:
                        item["implements"] = impl
                types.append(item)
            unit = {"file": f["file"], "types": types, "funcs": f.get("funcs") or [], "imports": f.get("imports") or []}
            if i == 0 and p.get("doc"):
                unit["doc"], unit["doc_kind"] = re.sub(r"^Package \w+\s+", "", p["doc"]), "package"
            else:
                doc = next((t["doc"].removeprefix(t["name"] + " ") for t in f.get("types") or []
                            if t.get("doc") and t["name"][:1].isupper()), "")
                if doc:
                    unit["doc"] = doc
            units.append(unit)
            if "/migrations/" in "/" + f["file"] and Path(f["file"]).stem[:1].isdigit():
                entries.append({"kind": "migration", "name": Path(f["file"]).stem, "file": f["file"]})
                continue
            legacy = re.search(r"(?:^|/)routes?\.go$", f["file"]) or "/entrypoints/" in f["file"]
            if not (f.get("routers") or legacy):
                continue
            text = (project / f["file"]).read_text(encoding="utf-8", errors="replace")
            if f.get("routers") and (set(f["routers"]) - {"net/http"} or MUX_USE.search(text)):
                router_files.append(f["file"])
            entries += routes(text, f["file"])
            entries += [{"kind": "console", "name": m.group(1).split()[0], "file": f["file"]} for m in COBRA.finditer(text)]
    for sql in sorted(project.glob("**/migrations/**/*.sql")):
        rel = sql.relative_to(project).as_posix()
        if not rel.startswith("vendor/") and "/vendor/" not in rel and "/testdata/" not in rel:
            entries.append({"kind": "migration", "name": sql.stem, "file": rel})
    go_files = [f["file"] for p in data["packages"] or [] for f in p["files"]]
    routed = set(router_files) | {f for f in go_files if re.search(r"(?:^|/)routes?\.go$", f)}  # `r.Get("/p", h)` — a route
    fields = [{"file": f["file"], "type": t["name"], "name": x["name"], "line": x["line"],
               **({"aliases": x["aliases"]} if x.get("aliases") else {})}
              for p in data["packages"] or [] for f in p["files"] for t in f.get("types") or [] for x in t.get("fields") or []]
    part = {"units": units, "entries": entries, "layout": layout(data.get("modules") or []), "inputs": INPUTS,
            "rank": RANK, "main_layer": "domain", "env": env_reads(project, go_files),
            "calls": calls(project, go_files, routed), "fields": fields}
    if router_files and not any(e["kind"] == "http" for e in entries):
        part["notes"] = ["routes: not recognized — the router is imported by " + ", ".join(router_files[:3]) +
                         (f" +{len(router_files) - 3}" if len(router_files) > 3 else "") + " (read the files)"]
    print(json.dumps(part, ensure_ascii=False))


if __name__ == "__main__":
    main()
