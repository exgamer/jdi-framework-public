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
A path with no literal start (a variable), a relative `$fetch('/p')` without a base (the app's own server), files under
`node_modules`, build output, tests — not read. Parsing — regular expressions, one pass per file, no node.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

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


def calls(root: Path) -> tuple[list[dict], list[dict]]:
    renv = runtime_envs(root)
    all_files = list(files(root))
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


def main():
    root = Path(sys.argv[1]).resolve()
    found, env = calls(root)
    print(json.dumps({"calls": found, "env": env, "inputs": list(EXT)},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
