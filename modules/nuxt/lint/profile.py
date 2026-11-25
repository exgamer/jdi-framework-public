#!/usr/bin/env python3
"""Nuxt profile of the Vue engine (`modules/vue/lint/engine.py`; slot `lint.engine` of module `nuxt`): rules on `.vue`, `.ts`,
`.js` files and `nuxt.config.*`, host only. Finding — `file:line: message (tag) 🪪 nuxt:<id>`. Project facts (`context`):
`ssr: false` in `nuxt.config.*` (or on the route rule `/**`) — server render rules (`browser-top-level`, `module-state`) do not run (a client-only app has
no shared server state); no `shared/api/` folder (FSD API client) — `fetch-bypass` is a candidate: the project's client file is
unknown; a client-only app closed from indexing (a robots meta `noindex` in `app.head` or `X-Robots-Tag: noindex` on `/**`) — `page-seo` does not
run. Rules — `RULES.md` next to this file; proof — `maintain/tools/check/lint-proof/vue.py`.
"""
from __future__ import annotations

import re
from pathlib import Path

NAME = "nuxt"
RULES = {  # id: (tag, message)
    "client-legacy": ("nuxt-client-check-legacy", "`process.client`/`process.server` — `import.meta.client`/`import.meta.server`"),
    "browser-top-level": ("hydration-mismatch", "a browser API at the top level of `<script setup>` — runs on the server: `onMounted` or `if (import.meta.client)`"),
    "module-state": ("ssr-shared-state", "a module-level `ref`/`reactive` — one instance for every server request: `useState('key', init)`"),
    "async-data-no-key": ("async-data-key-incomplete", "`useAsyncData` without a key — a key with every request parameter first"),
    "fetch-bypass": ("api-client-bypassed", "`$fetch`/`useFetch` outside the API client (`shared/api/`) and the server client (`server/utils/`)"),
    "public-secret": ("secret-in-client-bundle", "a secret-named key in `runtimeConfig.public` — shipped to every browser"),
    "config-env": ("runtime-config-baked", "`process.env` in nuxt.config — baked at build; `runtimeConfig` with an empty default, `NUXT_*` at run time"),
    "route-noindex": ("seo-missing", "a `routeRules` route with `ssr: false` without `X-Robots-Tag: noindex`"),
    "page-seo": ("seo-missing", "a page without `useSeoMeta`"),
}
CANDIDATES: set[str] = set()

CONFIG = re.compile(r"(^|/)nuxt\.config\.(ts|js|mjs|mts)$")
CODE = (".vue", ".ts", ".js", ".mjs", ".mts")
TESTS = re.compile(r"\.(test|spec)\.\w+$|(^|/)(tests?|e2e|__tests__|__mocks__|cypress)/")
LEGACY = re.compile(r"\bprocess\.(?:client|server)\b")
BROWSER = re.compile(r"(?<![\w.$])(?<!typeof )(?:window|document|localStorage|sessionStorage|navigator)\s*\.|(?<![\w.$])matchMedia\s*\(")
STATE = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+[\w$]+\s*(?::[^=]+)?=\s*(?:ref|reactive|shallowRef|shallowReactive)\s*[<(]", re.M)
ASYNC_DATA = re.compile(r"\buse(?:Lazy)?AsyncData\s*(?:<[^()]*?>)?\s*\(")
FUNC = re.compile(r"\s*(?:async\s+)?(?:function\b|\([^()]*\)\s*(?::[^=]+)?=>|[\w$]+\s*=>)")
FETCH = re.compile(r"(?<![\w$.])(?:\$fetch|useFetch|useLazyFetch)\s*(?:<[^()]*?>)?\s*\(")
CLIENT_DIRS = re.compile(r"(^|/)shared/api/|(^|/)server/utils/")
SECRET_KEY = re.compile(r"(?i)secret|password|private|token|service_?role")
PAGE = re.compile(r"^(?:app/)?pages/.+\.vue$")  # route files; FSD page slices (`src/pages/`) — not routes
SEO = re.compile(r"\buse(?:Server)?SeoMeta\s*\(")


def context(project: Path) -> dict:
    """Project facts the rules depend on: client-only app (`ssr: false`), an FSD API client folder."""
    cfg = next((project / f"nuxt.config.{e}" for e in ("ts", "js", "mjs", "mts") if (project / f"nuxt.config.{e}").is_file()), None)
    text = strip_comments(cfg.read_text(encoding="utf-8", errors="replace")) if cfg else ""
    fsd = any((project / d / "shared" / "api").is_dir() for d in ("src", "app", "."))
    spa = bool(re.search(r"^\s{0,4}ssr\s*:\s*false\b", text, re.M)
               or re.search(r"""['"]/\*\*['"]\s*:\s*\{[^{}]*\bssr\s*:\s*false\b""", text))  # whole app or route rule `/**`
    closed = spa and whole_noindex(text)
    return {"spa": spa, "closed": closed, "candidates": set() if fsd else {"fetch-bypass"}}


def whole_noindex(text: str) -> bool:
    """The whole app is closed from indexing: a robots meta with `noindex` (`app.head`) or `noindex` on the route rule `/**`;
    `noindex` on another route rule closes only that route."""
    if re.search(r"""\{[^{}]*\bname\s*:\s*['"]robots['"][^{}]*\bnoindex\b|\{[^{}]*\bnoindex\b[^{}]*\bname\s*:\s*['"]robots['"]""", text):
        return True
    rr = re.search(r"\brouteRules\s*:\s*\{", text)
    return bool(rr) and any(k == "/**" and "noindex" in v for _, k, v in entries(block(text, rr.end() - 1)))


def strip_comments(text: str) -> str:
    """JS/TS comments blanked (newlines kept — line numbers and offsets stay); strings and template literals left as they are."""
    out, i, n, quote = list(text), 0, len(text), None
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote or (c == "\n" and quote != "`"):
                quote = None
        elif c in "'\"`":
            quote = c
        elif text.startswith("//", i) and (i == 0 or text[i - 1] != ":"):  # not the `//` of a URL outside quotes
            j = text.find("\n", i)
            j = n if j < 0 else j
            out[i:j] = " " * (j - i)
            i = j
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out[i:j] = [x if x == "\n" else " " for x in text[i:j]]
            i = j
            continue
        i += 1
    return "".join(out)


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def block(text: str, start: int) -> str:
    """The `{…}` block opening at `start` (brace matching, strings not parsed)."""
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start:i + 1]
    return text[start:]


def entries(body: str):
    """(offset, key, value block) of `key: {…}` entries at the top level of an object body."""
    depth, i = 0, 1
    while i < len(body) - 1:
        c = body[i]
        if c == "{":
            if depth == 0:
                m = re.search(r"(['\"]?)([^'\"\s,{}]+)\1\s*:\s*$", body[:i])
                if m:
                    val = block(body, i)
                    yield m.start(2), m.group(2), val
                    i += len(val)
                    continue
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1


def args(text: str, start: int) -> list[str]:
    """Top-level arguments of a call whose `(` ends at `start` (brackets matched, strings not parsed)."""
    out, depth, cur = [], 0, start
    for i in range(start, len(text)):
        c = text[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return out + [text[cur:i]]
            depth -= 1
        elif c == "," and depth == 0:
            out.append(text[cur:i])
            cur = i + 1
    return out


def keyless(call_args: list[str]) -> bool:
    """`useAsyncData(handler)` / `(handler, options)`: the first argument is a function, the second is not — no key; a key
    getter `(() => key, handler)` and a literal key are keys (`conventions.md` item 10)."""
    return bool(call_args) and bool(FUNC.match(call_args[0])) and not (len(call_args) > 1 and FUNC.match(call_args[1]))


def top_level(script: str) -> list[int]:
    """Offsets in a `<script setup>` body at brace/paren depth 0 (setup code that runs on the server)."""
    out, depth = [], 0
    marks = {m.start() for m in BROWSER.finditer(script)}
    for i, c in enumerate(script):
        if c in "{([":
            depth += 1
        elif c in "})]":
            depth -= 1
        elif depth == 0 and i in marks:
            out.append(i)
    return out


def check_config(text: str) -> list[tuple[int, str]]:
    out = [(line_of(text, m.start()), "config-env") for m in re.finditer(r"\bprocess\.env\b", text)]
    rc = re.search(r"\bruntimeConfig\s*:\s*\{", text)
    if rc:
        body = block(text, rc.end() - 1)
        pub = next(((o, v) for o, k, v in entries(body) if k == "public"), None)
        if pub:
            base = rc.end() - 1 + pub[0]
            pub_start = base + body[pub[0]:].index("{")
            for m in re.finditer(r"(?m)^\s*(['\"]?)([\w$-]+)\1\s*:", pub[1]):
                if SECRET_KEY.search(m.group(2)):
                    out.append((line_of(text, pub_start + m.start(2)), "public-secret"))
    rr = re.search(r"\brouteRules\s*:\s*\{", text)
    if rr:
        body = block(text, rr.end() - 1)
        for off, _, val in entries(body):
            if re.search(r"\bssr\s*:\s*false\b", val) and "noindex" not in val:
                out.append((line_of(text, rr.end() - 1 + off), "route-noindex"))
    return out


def check_file(rel: str, text: str, ctx: dict) -> list[tuple[int, str]]:
    """(line, rule id) of the nuxt rules on one file."""
    if not rel.endswith(CODE) or TESTS.search(rel):
        return []
    code = strip_comments(text)
    if CONFIG.search(rel):
        return check_config(code)
    out = [(line_of(code, m.start()), "client-legacy") for m in LEGACY.finditer(code)]
    out += [(line_of(code, m.start()), "async-data-no-key") for m in ASYNC_DATA.finditer(code) if keyless(args(code, m.end()))]
    if not CLIENT_DIRS.search(rel):
        out += [(line_of(code, m.start()), "fetch-bypass") for m in FETCH.finditer(code)]
    if not ctx.get("spa"):
        if rel.endswith(".vue"):
            for m in re.finditer(r"<script\b[^>]*\bsetup\b[^>]*>(.*?)</script>", code, re.S):
                out += [(line_of(code, m.start(1) + o), "browser-top-level") for o in top_level(m.group(1))]
        elif not re.search(r"\.client\.\w+$|(^|/)nuxt\.config\.", rel):
            out += [(line_of(code, m.start()), "module-state") for m in STATE.finditer(code)]
    if PAGE.search(rel) and "<template" in code and not SEO.search(code) and not ctx.get("closed"):
        out.append((1, "page-seo"))
    return out
