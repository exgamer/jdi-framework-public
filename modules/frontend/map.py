#!/usr/bin/env python3
"""Web client part of the project map — `map.build` slot (schema — core `tools/map/README.md`): what a client calls,
for a client without a stack module of its own (a JS/TS app: Nuxt, Vue, React, plain).

  map.py <project>   stdout — part JSON: `calls` — outbound HTTP calls with a known address: a client made by
                     `$fetch.create`/`ofetch.create`/`axios.create` with `baseURL` (in the file or returned by a wrapper
                     function — `const api = useApi()`; its `get/post/put/patch/delete('/p')`), `$fetch`/`useFetch`/
                     `fetch`/`axios.<verb>` with a template `` `${base}/p` `` or a URL helper of the file (`$fetch(url('/me'))`,
                     `const url = (p) => `${base}/auth${p}``; method — `method: 'POST'` of the options), a type
                     argument nested twice (`api.get<Page<Row<T>>>('/p')`);
                     `base` — the env variable of the address: a runtime config key (`config.public.apiBase` →
                     `process.env.X` in `nuxt.config.*`, else the Nuxt name `NUXT_PUBLIC_API_BASE`), `import.meta.env.X`,
                     `process.env.X`; a path prefix of `baseURL` (`` `${base}/admin` ``) joins the path; `cred` — a bearer
                     `Authorization` set in the wrapper or the call (names only), else no field (not determined);
                     `env` — the variable names read; `inputs` — the script file endings
                     units — a code file's purpose (its header comment; a slice's public `index` — its README first
                     line or the names it exports), exported types (interfaces, type aliases, classes, enums; a `.vue`
                     file — a component named by the file), functions, project files it imports (relative, tsconfig
                     `paths` with `extends`/`references`); layout — Feature-Sliced Design slices as modules
                     (`<root>/entities|features|widgets|pages/<slice>/`, its segments as the module's layers, `index` —
                     «public api»; `shared/<segment>`, `app/<segment>`; FSD roots — as `lint/layers.py` finds them);
                     entries — Pinia stores (`defineStore('id'`), routes of a vue-router config (`path` with nested
                     `children` → the component file: its name or lazy `import()`); a framework's own file routes — in
                     its stack part
A path with no literal start (a variable), a relative `$fetch('/p')` without a base (the app's own server), files under
`node_modules`, build output, tests, `*.config.*` — not read. Parsing — regular expressions, one pass per file, no node.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

_lspec = importlib.util.spec_from_file_location("fsd_layers", Path(__file__).resolve().parent / "lint" / "layers.py")
fsd = importlib.util.module_from_spec(_lspec)  # FSD roots, tsconfig aliases, import resolution — one source with the check
_lspec.loader.exec_module(fsd)

EXT = (".ts", ".js", ".mjs", ".cjs", ".tsx", ".jsx", ".vue")
SKIP = {"node_modules", "dist", "build", ".nuxt", ".output", ".next", "coverage", "public", "tests", "test", "e2e",
        "cypress", "__tests__", "playwright"}
TEST_FILE = re.compile(r"\.(?:spec|test|cy|e2e)\.\w+$")
MAX_FILES, MAX_BYTES = 5000, 400_000
VERB = r"(get|post|put|patch|delete)"
CONFIG_KEY = re.compile(r"(?:useRuntimeConfig\(\)|\bconfig|\bruntimeConfig)\.(public\.)?(\w+)")
ENV_READ = re.compile(r"(?:import\.meta\.env|process\.env)\.([A-Z_][A-Z0-9_]*)")
ASSIGN = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*(?::\s*[\w<>\[\]| ]+)?=\s*([^\n;]+)")
CREATE = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*(?:\$fetch|ofetch|axios)\.create\(\s*\{")
WRAPPER = re.compile(r"(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(|(?:export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>")
USES = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*(?:await\s+)?(\w+)\(\s*\)")
GENERIC = r"(?:<(?:[^<>()]|<(?:[^<>()]|<[^<>()]*>)*>)*>)?"  # a type argument, nested twice: `get<Page<Row<T>>>(`
CALL_VERB = re.compile(rf"\b(\w+)\s*\.\s*{VERB}\s*{GENERIC}\(\s*")
DIRECT = re.compile(rf"(?<![\w.])(\$fetch|useFetch|useLazyFetch|fetch|ofetch|\w+)\s*{GENERIC}\(\s*(?=[`'\"])")
URL_FN = re.compile(r"\b(?:const|let)\s+(\w+)\s*=\s*\(\s*(\w+)\s*(?::\s*string)?\s*\)\s*(?::\s*string\s*)?=>\s*(`[^`\n]*`)")
FETCH = r"(\$fetch|useFetch|useLazyFetch|fetch|ofetch)"
VIA_FN = re.compile(rf"(?<![\w.]){FETCH}\s*{GENERIC}\(\s*(\w+)\(\s*(?=['\"`])")  # $fetch(url('/me'))
METHOD = re.compile(r"\bmethod\s*:\s*['\"`](\w+)['\"`]", re.I)
BEARER = re.compile(r"Authorization['\"]?\s*[:,]\s*[`'\"]?\s*Bearer", re.I)


def files(root: Path):
    n = 0
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).parts
        if p.suffix not in EXT or SKIP & set(rel[:-1]) or any(x.startswith(".") for x in rel[:-1]) \
                or TEST_FILE.search(p.name) or p.name.startswith(("nuxt.config", "vite.config", "vitest.config")):
            continue
        try:
            if not p.is_file() or p.stat().st_size > MAX_BYTES:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        n += 1
        if n > MAX_FILES:
            return
        yield p.relative_to(root).as_posix(), text


def snake(name: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).upper()


def runtime_envs(root: Path) -> dict:
    """Runtime config key → env variable: `key: process.env.X` in `nuxt.config.*`, else the Nuxt override name
    (`public.apiBase` → `NUXT_PUBLIC_API_BASE`, a private key — `NUXT_<KEY>`)."""
    out = {}
    for p in sorted(root.glob("nuxt.config.*")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"runtimeConfig\s*:\s*\{", text)
        if not m:
            continue
        body = block(text, m.end() - 1)
        pub = re.search(r"\bpublic\s*:\s*\{", body)
        pub_body = block(body, pub.end() - 1) if pub else ""
        for scope, part in (("public.", pub_body), ("", body.replace(pub_body, ""))):
            for k in re.finditer(r"(\w+)\s*:\s*([^,\n]+)", part):
                if k.group(1) == "public":
                    continue
                env = ENV_READ.search(k.group(2))
                out[scope + k.group(1)] = env.group(1) if env else \
                    ("NUXT_PUBLIC_" if scope else "NUXT_") + snake(k.group(1))
    return out


def block(text: str, pos: int) -> str:
    """Body of the `{…}` opened at pos."""
    depth = 0
    for k in range(pos, min(len(text), pos + 200_000)):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0:
            return text[pos + 1:k]
    return text[pos + 1:]


def literal(text: str, pos: int) -> str | None:
    """The string literal at pos (`'…'`, `"…"`, `` `…` ``) with its quotes; else None."""
    q = text[pos:pos + 1]
    if q not in ("'", '"', "`"):
        return None
    k = pos + 1
    depth = 0
    while k < len(text) and k - pos < 600:
        ch = text[k]
        if ch == "\\":
            k += 2
            continue
        if q == "`" and text.startswith("${", k):
            depth += 1
            k += 2
            continue
        if depth and ch == "}":
            depth -= 1
        elif not depth and ch == q:
            return text[pos:k + 1]
        k += 1
    return None


def env_of(expr: str, names: dict, renv: dict) -> str | None:
    """Env variable of an address expression: a runtime config key, `import.meta.env.X`, `process.env.X`, a name bound
    to one of them (`names`)."""
    m = ENV_READ.search(expr)
    if m:
        return m.group(1)
    m = CONFIG_KEY.search(expr)
    if m:
        return renv.get((m.group(1) or "") + m.group(2)) or renv.get("public." + m.group(2))
    m = re.fullmatch(r"\s*(\w+)\s*", expr)
    return names.get(m.group(1)) if m else None


def split(lit: str, names: dict, renv: dict) -> tuple[str, str | None] | None:
    """A literal → (path, env of the address): `` `${base}/p/${id}` `` → (`/p/{}`, env of base); `'/p'` → (`/p`, None);
    no path — None."""
    body = lit[1:-1]
    env = None
    m = re.match(r"\$\{([^}]*)\}", body) if lit[0] == "`" else None
    if m:
        env = env_of(m.group(1), names, renv)
        body = body[m.end():]
    if not body.startswith("/"):
        return None
    path = re.sub(r"\$\{[^}]*\}", "{}", body).split("?", 1)[0]
    return path.rstrip("/") or "/", env


def bases(text: str, renv: dict) -> tuple[dict, dict]:
    """(name → env, name → path prefix) of a file's address variables: `const base = config.public.apiBase`,
    `const baseURL = `${base}/admin``."""
    names, prefix = {}, {}
    for m in ASSIGN.finditer(text):
        name, expr = m.group(1), m.group(2).strip()
        env = env_of(expr.split(" as ")[0].split("||")[0].split("??")[0], names, renv)
        if env:
            names[name] = env
            continue
        if expr.startswith("`"):
            got = split(literal(expr, 0) or expr, names, renv)
            if got and got[1]:
                names[name], prefix[name] = got[1], got[0]
    return names, prefix


def clients(text: str, renv: dict) -> dict:
    """name → (env, prefix, bearer) of the clients a file creates with a `baseURL`."""
    names, prefix = bases(text, renv)
    out = {}
    for m in CREATE.finditer(text):
        opts = block(text, m.end() - 1)
        b = re.search(r"\bbaseURL\s*(?::\s*([^\n]+?))?\s*(?:,|\n|$)", opts)
        if not b:
            continue
        expr = (b.group(1) or "baseURL").strip()
        lit = literal(expr, 0)
        if lit:
            got = split(lit, names, renv) if lit[1:2] != "/" else ("".join(lit[1:-1]), None)
            env, pre = (got[1], got[0]) if got else (env_of(lit[3:-2] if lit.startswith("`${") else "", names, renv), "")
        else:
            env, pre = names.get(expr) or env_of(expr, names, renv), prefix.get(expr, "")
        out[m.group(1)] = (env, (pre or "").rstrip("/"), bool(BEARER.search(opts) or BEARER.search(text)))
    return out


def wrappers(all_files: list[tuple[str, str]], renv: dict) -> dict:
    """Wrapper function name → (env, prefix, bearer): a function whose body creates a client and returns its verbs."""
    out = {}
    for _, text in all_files:
        made = clients(text, renv)
        if not made:
            continue
        for m in WRAPPER.finditer(text):
            name = m.group(1) or m.group(2)
            start = text.find("{", m.end())
            body = block(text, start) if start >= 0 else ""
            inside = [c for n, c in made.items() if re.search(rf"\b{n}\b", body)]
            if inside and re.search(rf"\breturn\b[\s\S]*\b{VERB}\s*[:(]", body):
                out[name] = inside[0]
    return out


def url_fns(text: str, names: dict, renv: dict) -> dict:
    """name → (path prefix, env) of a file's URL helpers: `const url = (p: string) => `${base}/admin${p}``."""
    out = {}
    for m in URL_FN.finditer(text):
        head = m.group(3)[:-1]
        if not head.endswith("${" + m.group(2) + "}"):
            continue
        head = head[:-len(m.group(2)) - 3] + "`"
        got = split(head, names, renv) if head[1:-1].lstrip("$") and not re.fullmatch(r"`\$\{[^}]*\}`", head) else None
        env = got[1] if got else env_of(head[3:-2], names, renv) if head.startswith("`${") else None
        if env:
            out[m.group(1)] = ((got[0] if got else "").rstrip("/"), env)
    return out


def calls(root: Path, all_files: list | None = None) -> tuple[list[dict], list[dict]]:
    renv = runtime_envs(root)
    all_files = list(files(root)) if all_files is None else all_files
    wrap = wrappers(all_files, renv)
    out, env_seen = [], {}
    for rel, text in all_files:
        for m in ENV_READ.finditer(text):
            env_seen.setdefault(m.group(1), rel)
        names, _ = bases(text, renv)
        local = clients(text, renv)
        via = {m.group(1): wrap[m.group(2)] for m in USES.finditer(text) if m.group(2) in wrap}
        via.update(local)

        def add(pos, verb, path, env, bearer):
            c = {"method": verb.upper(), "path": path, "file": rel, "line": text.count("\n", 0, pos) + 1}
            if env:
                c["base"] = env
            if bearer:
                c["cred"] = [{"kind": "bearer", "header": "Authorization", "env": None}]
            if c not in out:
                out.append(c)

        for m in CALL_VERB.finditer(text):  # api.get('/p'), axios.post(`${base}/p`)
            recv, verb = m.group(1), m.group(2)
            lit = literal(text, m.end())
            if not lit or (recv not in via and recv != "axios"):
                continue
            got = split(lit, names, renv)
            if not got:
                continue
            env, pre, bearer = via.get(recv, (None, "", False))
            add(m.start(), verb, (pre if not got[1] else "") + got[0], got[1] or env, bearer)
        for m in DIRECT.finditer(text):  # $fetch(`${base}/p`, {method: 'POST'}), a created client apiFetch('/p')
            fn = m.group(1)
            if fn not in ("$fetch", "useFetch", "useLazyFetch", "fetch", "ofetch") and fn not in local:
                continue
            lit = literal(text, m.end())
            got = split(lit, names, renv) if lit else None
            if not got:
                continue
            env, pre, bearer = local.get(fn, (None, "", False))
            opts = text[m.end() + len(lit):m.end() + len(lit) + 400].split(")\n", 1)[0]
            own = re.search(r"\bbaseURL\s*:\s*(\w+)", opts)  # $fetch('/p', {baseURL: base})
            if own and not (got[1] or env):
                env, pre = names.get(own.group(1)), ""
            if not (got[1] or env):
                continue  # no address: the app's own server or unknown
            verb = METHOD.search(opts)
            add(m.start(), verb.group(1) if verb else "GET", (pre if not got[1] else "") + got[0], got[1] or env,
                bearer or bool(BEARER.search(opts)))
        helper = url_fns(text, names, renv)
        for m in VIA_FN.finditer(text):  # $fetch(url('/me'), {method: 'POST'}) — a URL helper of the file
            if m.group(2) not in helper:
                continue
            lit = literal(text, m.end())
            got = split(lit, names, renv) if lit else None
            if not got or got[1]:
                continue
            pre, env = helper[m.group(2)]
            opts = text[m.end() + len(lit):m.end() + len(lit) + 400].split(")\n", 1)[0]
            verb = METHOD.search(opts)
            add(m.start(), verb.group(1) if verb else "GET", pre + got[0], env, bool(BEARER.search(opts)))
    return out, [{"name": k, "file": v} for k, v in sorted(env_seen.items())]


# — modules: units, FSD layout, stores, vue-router routes —

CONFIG = re.compile(r"\.config\.\w+$")
TOOL_FILE = re.compile(r"(?:vitest|jest|playwright|cypress|vite)\.")  # test runner setup files — not app code
SCRIPT = re.compile(r"(<script\b[^>]*>)(.*?)</script>", re.S | re.I)
EXPORT_TYPE = re.compile(r"^export\s+(?:declare\s+)?(?:abstract\s+)?(?:const\s+)?(class|interface|type|enum)\s+(\w+)", re.M)
EXPORT_FN = re.compile(r"^export\s+(?:default\s+)?(?:async\s+)?function\s*\*?\s*(\w+)", re.M)
EXPORT_CONST = re.compile(r"^export\s+const\s+(\w+)\s*(?::[^=\n]+)?=\s*(?:async\b\s*)?(\(|\w+\s*=>|function\b|\w+\()", re.M)
BARREL = re.compile(r"^export\s+(?:type\s+)?\{([^}]*)\}\s*from\s*['\"]([^'\"]+)['\"]", re.M)
STORE = re.compile(r"\b(?:export\s+)?const\s+(\w+)\s*=\s*defineStore\(\s*(?:['\"`]([^'\"`]+)['\"`]|\{\s*id\s*:\s*['\"]([^'\"]+))")
COMMENT = re.compile(r"^[ \t]*(?:/\*\*?([\s\S]*?)\*/|//([^\n]*))", re.M)
NOT_DOC = re.compile(r"^(?:eslint|@ts-|@vitest|prettier|author\b|@\w+|#|<reference|copyright\b|todo\b)", re.I)
ROUTE_PATH = re.compile(r"\bpath\s*:\s*(['\"`])([^'\"`]*)\1")
RANK = ["kind:component", "*"]


def app_files(all_files: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """App code of the files read: without `*.config.*` and test runner setup files."""
    return [(r, t) for r, t in all_files if not CONFIG.search(Path(r).name) and not TOOL_FILE.match(Path(r).name)]


def script(rel: str, text: str) -> str:
    """Code of a file: a `.vue` file — its `<script>` blocks, the rest blanked (line numbers kept)."""
    if rel.endswith(".vue"):
        out, last = [], 0
        for m in SCRIPT.finditer(text):
            out.append("\n" * text.count("\n", last, m.start(2)))
            out.append(m.group(2))
            last = m.end(2)
        text = "".join(out)
    return text


def doc_of(text: str, names: set) -> str:
    """Purpose in one line: the first comment before the first export (none — anywhere in the code), without tool
    directives and authorship; a leading word that is the file's own name (`useX Does…`) dropped."""
    first = re.search(r"^export\b", text, re.M)
    for m in COMMENT.finditer(text):
        if first and m.start() > first.start():
            break
        for line in (m.group(1) if m.group(1) is not None else m.group(2)).split("\n"):
            line = line.strip().lstrip("*").strip()
            if not line or NOT_DOC.match(line):
                continue
            word = line.split(" ", 1)
            if len(word) == 2 and word[0] in names:
                line = word[1]
            return line[:120]
    return ""


def barrel_names(text: str) -> list[str]:
    """Names a public `index` re-exports: `export { a, b as c, default as D } from './x'`."""
    out = []
    for m in BARREL.finditer(text):
        for n in m.group(1).split(","):
            n = re.sub(r"^\s*type\s+", "", n).strip()
            if n:
                out.append(n.split(" as ")[-1].strip())
    return out


class Resolver:
    """Import specifier → a project file: relative path, tsconfig `paths` (with `extends`/`references` — generated
    configs included), FSD layer aliases (`lint/layers.py`), `~/`/`@/` — tsconfig `paths`, else the source folder a
    framework part passes (`src`; none — not resolved, never guessed), `~~/`/`@@/` — the package."""

    def __init__(self, root: Path, rels: set, src: str | None = None):
        self.root, self.rels, self.pkgs, self.fsd_roots, self.src = root, rels, {}, fsd.roots(root), src

    def pkg(self, d: Path):
        if d not in self.pkgs:
            pkg = fsd.package_root(d, self.root)
            src = pkg / self.src if self.src is not None else None
            self.pkgs[d] = (pkg, fsd.aliases(pkg), src)
        return self.pkgs[d]

    def file(self, p: Path) -> str | None:
        try:
            rel = Path(os.path.normpath(p)).relative_to(self.root).as_posix()
        except ValueError:
            return None
        for c in [rel] + [rel + e for e in EXT] + [f"{rel}/index{e}" for e in EXT]:
            if c in self.rels:
                return c
        return None

    def __call__(self, spec: str, importer: str) -> str | None:
        f = self.root / importer
        pkg, paths, src = self.pkg(f.parent)
        m = re.match(r"^(~~|@@|~|@)/(.*)$", spec)
        if m and not any(p and spec.startswith(p) for p, _, _ in paths):
            base = pkg if m.group(1) in ("~~", "@@") else src
            return self.file(base / m.group(2)) if base else None
        for r in self.fsd_roots:
            p = fsd.resolve(spec, f, r, paths)
            if p:
                return self.file(p)
        p = fsd.resolve(spec, f, pkg, paths)
        return self.file(p) if p else None


def fsd_layout(root: Path, rels: list[str]) -> list[dict]:
    """Layout rules of each FSD root: a slice of `entities|features|widgets|pages` — a module (id — its path), its
    segment folders — the module's layers, `index` — «public api»; `shared/<segment>`, `app/<segment>` — a module each."""
    out = []
    for r in fsd.roots(root):
        pre = r.relative_to(root).as_posix()
        pre = "" if pre == "." else pre + "/"
        inner = [x[len(pre):].split("/") for x in rels if x.startswith(pre)]
        segs = sorted({p[2] for p in inner if p[0] in fsd.SLICED | {"pages"} and len(p) >= 4})
        sliced = rf"^(?P<domain>{re.escape(pre)}(?:entities|features|widgets|pages))/(?P<module>[^/]+)/"
        out += [{"match": sliced + re.escape(s) + "/", "layer": s} for s in segs]
        out += [{"match": sliced + r"index\.\w+$", "layer": "public api"}, {"match": sliced + r"[^/]+$", "layer": ""},
                {"match": rf"^(?P<domain>{re.escape(pre)}(?:shared|app))/(?P<module>[^/]+)/", "layer": ""}]
    return out


def vue_routes(rel: str, code: str, resolve) -> list[dict]:
    """Routes of a vue-router config: `path` literals by object nesting (`children` — relative to the parent), the
    component — a name, or a lazy `import('…')` → its file; the entry goes to the component's file when it is found."""
    out, stack, depth, last = [], [], 0, 0
    for m in ROUTE_PATH.finditer(code):
        depth += code.count("{", last, m.start()) - code.count("}", last, m.start())
        last = m.start()
        while stack and stack[-1][0] >= depth:
            stack.pop()
        p = m.group(2)
        full = p if p.startswith("/") else (stack[-1][1].rstrip("/") + "/" + p if stack else "/" + p)
        stack.append((depth, full))
        tail = code[m.end():m.end() + 600]
        tail = tail[:next((k for k in range(len(tail)) if tail.count("}", 0, k) > tail.count("{", 0, k)), len(tail))]
        tail = tail.split("path:", 1)[0]
        comp = re.search(r"\bcomponents?\s*:\s*(?:\{\s*\w+\s*:\s*)?(?:\(\)\s*=>\s*import\(\s*['\"]([^'\"]+)['\"]|(\w+))", tail)
        target, file = None, rel
        if comp and comp.group(1):
            file = resolve(comp.group(1), rel) or rel
            target = Path(comp.group(1)).stem
        elif comp:
            target = comp.group(2)
            imp = re.search(rf"\bimport\s+{target}\s+from\s*['\"]([^'\"]+)['\"]", code)
            file = (resolve(imp.group(1), rel) if imp else None) or rel
        elif re.search(r"\bredirect\s*:", tail):
            target = "redirect"
        out.append({"kind": "page", "name": full or "/", **({"target": target} if target else {}), "file": file})
    return out


def structure(root: Path, all_files: list[tuple[str, str]]) -> dict:
    """Part fields of the modules: units, FSD layout, store and vue-router entries."""
    code_files = app_files(all_files)
    rels = {r for r, _ in code_files}
    resolve = Resolver(root, rels)
    units, entries = [], []
    for rel, text in code_files:
        code = fsd.strip_comments(script(rel, text))
        types = [{"name": m.group(2), "kind": m.group(1), "line": code.count("\n", 0, m.start()) + 1}
                 for m in EXPORT_TYPE.finditer(code)]
        if rel.endswith(".vue") and Path(rel).stem[:1].isupper():  # a route or layout file (`edit.vue`) — not a component name
            types.insert(0, {"name": Path(rel).stem, "kind": "component", "line": 1})
        funcs = list(dict.fromkeys([m.group(1) for m in EXPORT_FN.finditer(code)] + [m.group(1) for m in EXPORT_CONST.finditer(code)]))
        imports = []
        for m in fsd.IMPORTS.finditer(code):
            f = resolve(m.group(1), rel)
            if f and f != rel and f not in imports:
                imports.append(f)
        names = {t["name"] for t in types} | set(funcs) | {Path(rel).stem}
        u = {"file": rel, "doc": doc_of(script(rel, text), names)}
        if Path(rel).stem == "index" and not rel.endswith(".vue"):
            readme = Path(root / rel).parent / "README.md"
            line = ""
            try:
                line = next((x.strip("# ").strip() for x in readme.read_text(encoding="utf-8").split("\n")
                             if x.strip() and not x.startswith("<")), "") if readme.is_file() else ""
            except OSError:
                pass
            exported = barrel_names(code) + funcs + [t["name"] for t in types]
            if line or exported:
                u.update(doc=line[:120] or "exports: " + ", ".join(exported[:6]) + (f" +{len(exported) - 6}" if len(exported) > 6 else ""),
                         doc_kind="package")
        for k, v in (("types", types), ("funcs", funcs), ("imports", imports)):
            if v:
                u[k] = v
        units.append(u)
        for m in STORE.finditer(code):
            entries.append({"kind": "store", "name": m.group(2) or m.group(3), "target": m.group(1), "file": rel})
        if "createRouter(" in code or re.search(r"\bRouteRecordRaw\b", code):
            entries += vue_routes(rel, code, resolve)
    return {"units": units, "entries": entries, "layout": fsd_layout(root, sorted(rels)), "rank": RANK}


def main():
    root = Path(sys.argv[1]).resolve()
    all_files = list(files(root))
    found, env = calls(root, all_files)
    print(json.dumps({**structure(root, all_files), "calls": found, "env": env, "inputs": list(EXT) + ["README.md"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
