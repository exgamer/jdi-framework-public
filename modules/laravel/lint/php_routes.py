#!/usr/bin/env python3
"""Routes of a PHP subproject (`Entrypoints/**/routes.php`) — no PHP, by parsing text.

    python3 modules/laravel/lint/php_routes.py <subproject dir> <root namespace> [--profile <profile>] [--base REV]

Called by the `laravel` profile (`profile.py`, `check`) after phpstan. Profile — the run's analyzer profile (`laravel` or
one over it): rules of module `laravel` and the core (`routes:middleware-alias`, `routes:no-id-constraint`,
`routes:permission-403` for Laravel authorization, `routes:auth`, `routes:throttle`); a profile with `ROUTES` (per its module's conventions) — plus `routes:api-response-first` (the SDK's response
middleware), `routes:permission-403` for `permission:` too, `routes:openapi-present`, `routes:openapi-codes` and
`routes:url-kebab-plural`.

Rules (name — in the module's `RULES.md`, column "Config rule"):
- `routes:api-response-first` — a top-level group or route of routes.php: the first middleware is the response middleware
  (tag `api-response-not-first`): `api.response`, the `ApiResponseMiddleware` alias from the project's `bootstrap/app.php`,
  `ApiResponseMiddleware::class` itself or a `$middleware->group(…)` group containing it; a group where it is not first — one
  finding in `bootstrap/app.php`; no response middleware in the subproject's routes.php nor in `bootstrap/app.php` — the rule
  is not checked, an output line says so;
- `routes:middleware-alias` — route middleware `X::class` that has an alias in `bootstrap/app.php`
  (tag `route-middleware-not-aliased`);
- `routes:no-id-constraint` — an id parameter constraint in the path (`whereNumber`/`where`/`whereIn`/`whereAlphaNumeric`/
  `whereUuid`/`whereUlid` on `id`, `*_id`, `*Id`; `Route::pattern(s)`) — id ≤ 0 or non-numeric gives 404 instead of 422
  (tag `route-id-constrained`);
- `routes:permission-403` — a route under an authorization middleware (own or a group's: `can:…`, `->can(…)`,
  `Authorize::class`/`Authorize::using(…)`; with `ROUTES` — also `permission:…`) on a controller method `[X::class, 'method']`
  with OpenAPI attributes: they have a 403 response (tag `swagger-status-mismatch`); a method without
  `#[OA\\Get|Post|…]` — not checked without `ROUTES` (with it — `routes:openapi-present`);
- `routes:openapi-present` — the routed controller method has `#[OA\\Get|Post|Put|Patch|Delete]` (tag `controller-missing-swagger`);
- `routes:openapi-codes` — its attributes have `500`, `401` under `auth`/`auth:*`, `503` with `@throws OperationFailedAppException`
  (tag `swagger-status-mismatch`);
- `routes:openapi-404` — `404` in the attributes of a route with `{id}`/`{…_id}`/`{…Id}` in the path; none on `index`/`create`
  (tag `swagger-status-mismatch`);
- `routes:openapi-tag` — the first OpenAPI tag is `'{Context} {Subproject}: {Entity}'` or `'{Context}: {Entity}'`, its head
  starting with the groups' `prefix('{subproject}/{context}')` / `prefix('{context}')` read backwards (case, `-`, `_` ignored;
  a prefix with a `{parameter}` — only the form) (tag
  `controller-missing-swagger`);
- `routes:url-kebab-plural` — static URI segments in kebab-case; a segment whose plural is a segment of another route of the
  file — singular (tag `url-not-by-scheme`);
- `routes:auth` — a route without `auth`/`auth:<guard>` (own, enclosing groups, `Route::group(['middleware' => …])`, a
  `bootstrap/app.php` group or alias) while other routes of its file have it; an authentication endpoint (the last static
  segment of the full path or last part of the full name: a word login, logout, signin, signout, signup, sign in/out/up,
  forgot; only otp/get/send/request/resend/verify/check/confirm words with otp in the segment or the previous one;
  register or registration as the whole segment — first or after one with a word of the auth context or
  user/users/account/accounts/customer/client; the previous segment skips api, v<N>, mobile, web; a word refresh,
  token(s), verify, verification, reset after a segment with a word of the auth context: auth, oauth, token(s), otp,
  password, login, email, phone, jwt, session) and an explicit `->withoutMiddleware('auth…')` — not
  checked (tag `missing-auth-middleware`). A route — `Route::<verb>(…)` or a chain with the verb later
  (`Route::middleware(…)->get(…)`, `Route::prefix(…)->post(…)`); its own chain's middleware counts;
- `routes:throttle` — a route whose path, name or group prefix has a word login/otp/reset/register/verify/promo/coupon/invite
  (whole words) without `throttle` — unless `bootstrap/app.php` (`throttleApi()`, the api group, the global stack) or
  `app/Http/Kernel.php` throttles; a route under authentication or authorization — a line «candidate — verify», not
  counted (tag `missing-rate-limiting`).
With `--base` — only findings touched by added diff lines (`git diff -U0 REV`, new files — whole): the id constraint line,
the group/route chain for `api.response`, the chain of the route, enclosing groups or the controller method attributes
for 403, the route or its groups' chains for auth and throttle; deleted lines (removed `'api.response'`, removed 403 attribute) are not visible; old lines of a changed
routes.php are not task findings. Exit code: 0 — clean (lines «candidate — verify» do not count), 1 — findings, 2 — git failed.
"""
from __future__ import annotations
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lint"))
import lint  # noqa: E402  — module profiles; core diff_silence (--base)
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lang"))
from terms import en  # noqa: E402

API = "api.response"
API_CLASS = "ApiResponseMiddleware"
# a middleware list item: `X::class` (with or without `. ':param'`) or a string
TOKEN = re.compile(r"""\\?([A-Za-z_][\w\\]*)::class(?:\s*\.\s*(['"])(?:\\.|(?!\2).)*\2)?|(['"])((?:\\.|(?!\3).)*)\3""")
VERBS = r"get|post|put|patch|delete|options|any|match"
ID_PARAM = re.compile(r"^(id|\w+_id|\w+Id)$")
CONSTRAINTS = r"whereNumber|whereAlphaNumeric|whereAlpha|whereUuid|whereUlid|whereIn|where"


class Source:
    """PHP text without comments (positions and lines kept), bracket depth and an "inside a string" flag per character."""

    def __init__(self, text: str):
        out, instr = list(text), [False] * len(text)
        i, n = 0, len(text)
        while i < n:
            c = text[i]
            if c in "'\"":
                j = i + 1
                while j < n and text[j] != c:
                    j += 2 if text[j] == "\\" else 1
                for k in range(i, min(j + 1, n)):
                    instr[k] = True
                i = j + 1
            elif text.startswith("//", i) or c == "#" and not text.startswith("#[", i):
                j = text.find("\n", i)
                j = n if j < 0 else j
                out[i:j] = " " * (j - i)
                i = j
            elif text.startswith("/*", i):
                j = text.find("*/", i + 2)
                j = n if j < 0 else j + 2
                out[i:j] = [ch if ch == "\n" else " " for ch in text[i:j]]
                i = j
            else:
                i += 1
        self.code, self.instr = "".join(out), instr
        self.depth, d = [0] * n, 0
        for k, ch in enumerate(self.code):
            if not instr[k] and ch in ")]}":
                d -= 1
            self.depth[k] = d
            if not instr[k] and ch in "([{":
                d += 1

    def line(self, pos: int) -> int:
        return self.code.count("\n", 0, pos) + 1

    def close(self, open_pos: int) -> int:
        """Position of the matching closing bracket."""
        d = self.depth[open_pos]
        for k in range(open_pos + 1, len(self.code)):
            if not self.instr[k] and self.code[k] in ")]}" and self.depth[k] == d:
                return k
        return len(self.code)

    def code_matches(self, pattern: str, start: int = 0, end: int | None = None):
        for m in re.finditer(pattern, self.code[start:end] if end is not None else self.code[start:]):
            if not self.instr[start + m.start()]:
                yield start + m.start(), m

    def strings(self, start: int, end: int) -> list[str]:
        return [m.group(2) for m in re.finditer(r"(['\"])((?:\\.|(?!\1).)*)\1", self.code[start:end])]


# route-registrar methods a verb-later chain may start with (`Route::middleware(…)->get(…)`); not `Route::getRoutes()->get()`
REGISTRAR = r"middleware|withoutMiddleware|prefix|name|as|domain|where\w*|scopeBindings|withoutScopedBindings"


def statements(src: Source) -> list[dict]:
    """`Route::…;` chains: start, end, depth, prefix up to `->group(` and the group body."""
    out = []
    for pos, _ in src.code_matches(r"\bRoute::"):
        d = src.depth[pos]
        end = next((k for k in range(pos, len(src.code)) if src.code[k] == ";" and not src.instr[k] and src.depth[k] == d), len(src.code))
        group = next((p for p, _ in src.code_matches(r"->\s*group\s*\(", pos, end) if src.depth[p] == d), None)
        body = None
        if group is not None:
            op = src.code.index("(", group)
            body = (op, src.close(op))
        # the route call: `Route::get(…)` or the verb later in the chain — `Route::middleware(…)->get(…)`, `Route::prefix(…)->post(…)`
        verb = pos if re.match(rf"Route::\s*({VERBS})\s*\(", src.code[pos:]) else None
        if verb is None and group is None and re.match(rf"Route::\s*(?:{REGISTRAR})\s*\(", src.code[pos:]):
            verb = next((p for p, _ in src.code_matches(rf"->\s*(?:{VERBS})\s*\(", pos, end) if src.depth[p] == d), None)
        out.append({"pos": pos, "end": end, "depth": d, "chain_end": group if group is not None else end, "body": body,
                    "route": verb is not None, "verb_pos": verb})
    return out


def tokens(src: Source, start: int, end: int, imports: dict[str, str]) -> list[tuple[str, str | None, int]]:
    """Middleware list items in order: (as written, full class name for `X::class` or None, position)."""
    out = []
    for m in TOKEN.finditer(src.code[start:end]):
        if m.group(1):
            out.append((m.group(1) + "::class", resolve(m.group(1), imports), start + m.start()))
        else:
            out.append((m.group(4), None, start + m.start()))
    return out


def resolve(name: str, imports: dict[str, str]) -> str:
    head, _, rest = name.partition("\\")
    return imports[head] + ("\\" + rest if rest else "") if head in imports else name


def middleware_tokens(src: Source, st: dict, imports: dict[str, str]) -> list[tuple[str, str | None, int]]:
    """Middleware of the chain in declaration order (without nested groups)."""
    out = []
    for p, m in src.code_matches(r"(?:Route::|->)\s*middleware\s*\(", st["pos"], st["chain_end"]):
        if src.depth[p] != st["depth"]:
            continue
        op = p + len(m.group(0)) - 1
        out += tokens(src, op, src.close(op), imports)
    return out


def middlewares(src: Source, st: dict) -> list[str]:
    """String middleware of the chain in declaration order (without nested groups)."""
    return [t for t, cls, _ in middleware_tokens(src, st, {}) if cls is None]


class App:
    """Middleware registration in the project's `bootstrap/app.php`: aliases (`$middleware->alias`) and groups (`group`,
    `appendToGroup`, `prependToGroup`). The file is searched from the subproject dir up to the project root (`composer.json`)."""

    def __init__(self, sub: Path):
        self.path, self.aliases, self.groups, self.lines = None, {}, {}, {}
        self.stack, self.throttle_api = [], False
        for d in [sub, *sub.parents]:
            if (d / "bootstrap" / "app.php").is_file():
                self.path = d / "bootstrap" / "app.php"
                break
            if (d / "composer.json").is_file() or (d / ".git").exists():
                break
        if not self.path:
            return
        text = self.path.read_text(encoding="utf-8")
        src, imports = Source(text), uses(text)
        for p, m in src.code_matches(r"->\s*alias\s*\(\s*\["):
            op = p + len(m.group(0)) - 1
            for a in re.finditer(r"""(['"])([^'"]+)\1\s*=>\s*\\?([A-Za-z_][\w\\]*)::class""", src.code[op:src.close(op)]):
                self.aliases[a.group(2)] = resolve(a.group(3), imports)
        for p, m in src.code_matches(r"""->\s*(group|appendToGroup|prependToGroup)\s*\(\s*(['"])([\w.:-]+)\2\s*,"""):
            op = src.code.index("(", p)
            items = tokens(src, p + len(m.group(0)), src.close(op), imports)
            name, kind = m.group(3), m.group(1)
            cur = self.groups.get(name, [None] if kind != "group" else [])  # None — the default Laravel group contents are unknown
            self.groups[name] = items + cur if kind == "prependToGroup" else (cur + items if kind == "appendToGroup" else items)
            self.lines.setdefault(name, src.line(p))
        # global stack and the api group: `->append/prepend/use(…)`, `->api(append: …)`, `->throttleApi()`
        self.stack = []
        for p, m in src.code_matches(r"->\s*(?:append|prepend|use|api)\s*\("):
            op = p + len(m.group(0)) - 1
            removed = []  # `remove: [ … ]` or `remove: X::class` — up to the next argument
            for k, r in src.code_matches(r"\bremove\s*:\s*", op, src.close(op)):
                v = k + len(r.group(0))
                removed.append((v, src.close(v) if src.code[v] == "[" else next(
                    (i for i in range(v, src.close(op)) if src.code[i] == "," and not src.instr[i] and src.depth[i] == src.depth[v]), src.close(op))))
            self.stack += [t for t in tokens(src, op, src.close(op), imports) if not any(a <= t[2] <= b for a, b in removed)]
        self.throttle_api = next(src.code_matches(r"->\s*throttleApi\s*\("), None) is not None
        kernel = self.path.parent.parent / "app" / "Http" / "Kernel.php"  # Laravel ≤ 10: global stack and the api group
        if kernel.is_file():
            ktext = kernel.read_text(encoding="utf-8")
            ksrc, kimports = Source(ktext), uses(ktext)
            for p, m in ksrc.code_matches(r"""\$middleware\s*=\s*\[|(['"])api\1\s*=>\s*\["""):
                op = p + len(m.group(0)) - 1
                self.stack += tokens(ksrc, op, ksrc.close(op), kimports)

    def is_api(self, token: str, cls: str | None, seen=()) -> bool:
        """The item is the response middleware: `api.response`, its alias, the class itself or a group where it is first."""
        if cls is not None:
            return cls.rsplit("\\", 1)[-1] == API_CLASS
        if token == API or (token in self.aliases and self.aliases[token].rsplit("\\", 1)[-1] == API_CLASS):
            return True
        group = self.groups.get(token)
        return bool(group) and group[0] is not None and token not in seen and self.is_api(group[0][0], group[0][1], seen + (token,))

    def api_inside(self, token: str) -> bool:
        """A group containing the response middleware, but not first."""
        return any(x is not None and self.is_api(x[0], x[1]) for x in self.groups.get(token, [])[1:])

    def is_kind(self, token: str, cls: str | None, kind: tuple, seen=()) -> bool:
        """The item is middleware of a kind (`AUTH`, `THROTTLE`): by name, class, alias or a group containing it."""
        names, classes = kind
        if cls is not None:
            return cls.rsplit("\\", 1)[-1] in classes
        if token in names or token.startswith(tuple(n + ":" for n in names)) \
                or "auth" in names and token.startswith("auth.") and token != "auth.session":  # AuthenticateSession lets guests through
            return True
        alias = self.aliases.get(token.split(":", 1)[0])
        if alias:
            return alias.rsplit("\\", 1)[-1] in classes
        return token not in seen and any(x is not None and self.is_kind(x[0], x[1], kind, seen + (token,))
                                         for x in self.groups.get(token, []))

    def throttled(self) -> bool:
        """`bootstrap/app.php` (or `app/Http/Kernel.php`) throttles the global stack or the api group."""
        return self.throttle_api or any(x is not None and self.is_kind(x[0], x[1], THROTTLE)
                                        for x in self.stack + self.groups.get("api", []))

    def alias_of(self, cls: str) -> str | None:
        return next((a for a, c in sorted(self.aliases.items()) if c == cls), None)


def uses(text: str) -> dict[str, str]:
    out = {}
    for full, alias in re.findall(r"^use\s+([\w\\]+)(?:\s+as\s+(\w+))?\s*;", text, re.M):
        out[alias or full.rsplit("\\", 1)[-1]] = full
    return out


def action(sub: Path, root: str, src: Source, st: dict, imports) -> dict | None:
    """The route's controller method `[X::class, 'method']` of the subproject: file, text, attribute region before it."""
    act = re.search(r"\[\s*\\?([\w\\]+)::class\s*,\s*['\"](\w+)['\"]\s*\]", src.code[st["pos"]:st["end"]])
    if not act:
        return None
    name, method = act.groups()
    fqcn = resolve(name, imports)
    if not fqcn.startswith(root + "\\"):
        return None
    ctrl = sub / (fqcn[len(root) + 1:].replace("\\", "/") + ".php")
    if not ctrl.is_file():
        return None
    text = ctrl.read_text(encoding="utf-8")
    fn = re.search(rf"\bfunction\s+{method}\s*\(", text)
    if not fn:
        return None
    prev = max(text.rfind("\n    }\n", 0, fn.start()), text.rfind("\n{\n", 0, fn.start()), 0)
    return {"ctrl": ctrl, "method": method, "head": text[prev:fn.start()], "first": text.count("\n", 0, prev) + 1,
            "line": text.count("\n", 0, fn.start()) + 1}


def code_in(head: str, code: int, const: str) -> bool:
    return re.search(rf"response:\s*(?:['\"]?{code}['\"]?|[\w\\]*::{const})\b", head) is not None


AUTHORIZE = "Illuminate\\Auth\\Middleware\\Authorize"
# middleware kinds: (names — `name` or `name:…`; `auth.*` aliases except `auth.session` count as auth too, classes by short name)
AUTH = (("auth", "auth.basic"), ("Authenticate", "AuthenticateWithBasicAuth"))
THROTTLE = (("throttle",), ("ThrottleRequests", "ThrottleRequestsWithRedis"))
# a guessable value: words of the path, name and group prefixes (whole words, camelCase split)
# an authentication endpoint itself — by the last static segment of its full path or the last part of its full name:
# `AUTH_ENDPOINT` words; only `OTP_WORDS` with `otp` in it or in the previous segment (`get-otp`, `otp/send`, not
# `otp-settings`); `register`/`registration` as the whole segment, first or after an `AUTH_CONTEXT`/`ACCOUNT` one (not
# `devices/register`); `CONDITIONAL` after an `AUTH_CONTEXT` one (`token/refresh`, `password/reset`, `auth.otp.verify`).
# The previous segment — skipping `SKIPPED` ones (`api/v1/register`, `mobile/register` — `register` first).
AUTH_ENDPOINT = re.compile(r"\b(?:login|logout|signin|signout|signup|sign (?:in|out|up)|forgot)\b")
OTP_WORDS = {"otp", "get", "send", "request", "resend", "verify", "check", "confirm"}
REGISTER = {"register", "registration"}
SKIPPED = re.compile(r"api|v\d+|mobile|web")
ACCOUNT = {"user", "users", "account", "accounts", "customer", "client"}
CONDITIONAL = re.compile(r"\b(?:refresh|tokens?|verify|verification|reset)\b")
AUTH_CONTEXT = {"auth", "oauth", "token", "tokens", "otp", "password", "login", "email", "phone", "jwt", "session"}
CANDIDATE = "candidate — verify"  # the same marker as line rules (`tools/lint/greps.py`): printed, not counted
BRUTE = re.compile(r"(login|otp|reset|register|registration|verify|verification|promo|promocode|coupon|invite|invitation)s?")


def authorization(src: Source, chains: list[dict], imports: dict[str, str], sdk: bool) -> str | None:
    """The first authorization middleware of the route's and enclosing groups' chains: `can:…`, `->can(…)`,
    `Authorize::class`/`Authorize::using(…)`; with an SDK profile — also `permission:…`."""
    for st in chains:
        for tok, cls, _ in middleware_tokens(src, st, imports):
            if cls is None and (tok.startswith("can:") or sdk and tok.startswith("permission:")):
                return tok
            if cls == AUTHORIZE:
                return tok
        for p, m in src.code_matches(r"->\s*can\s*\(|\bAuthorize::\s*using\s*\(", st["pos"], st["chain_end"]):
            if src.depth[p] == st["depth"] or "using" in m.group(0):
                return "Authorize::using(…)" if "using" in m.group(0) else "->can(…)"
    return None


def check_swagger(routes: Path, src: Source, st: dict, own: list[str], encl: list[dict], act: dict, perm: str | None,
                  sdk: bool = True) -> list[tuple]:
    """SDK module conventions on the route's controller method: OpenAPI attributes; `500`; `401` under `auth`; `403` under
    an authorization middleware (`perm`); `503` when the method declares `@throws OperationFailedAppException`. Without an
    SDK profile — only `403` under `perm`, on a method with OpenAPI attributes."""
    mws = own + [m for g in encl for m in middlewares(src, g)]
    ctrl, head, line = act["ctrl"], act["head"], act["line"]
    where = f"{ctrl.stem}::{act['method']}() ({routes.name}:{src.line(st['pos'])})"
    # chains of enclosing groups too: middleware added to an existing group's chain touches its routes
    spans = [(routes, src.line(st["pos"]), src.line(st["end"])), (ctrl, act["first"], line)] \
        + [(routes, src.line(g["pos"]), src.line(g["chain_end"])) for g in encl]
    if not re.search(r"#\[\s*OA\\(Get|Post|Put|Patch|Delete)\b", head):
        return [] if not sdk else [(ctrl, line, f"{where} has no OpenAPI attribute #[OA\\Get|Post|Put|Patch|Delete] (controller-missing-swagger)", spans)]
    if not sdk:
        return [] if not perm or code_in(head, 403, "HTTP_FORBIDDEN") else \
            [(ctrl, line, f"route under {perm} — OpenAPI attributes of {where} have no 403 response (swagger-status-mismatch)", spans)]
    out = []
    need = [(500, "HTTP_INTERNAL_SERVER_ERROR", "every endpoint")]
    auth = next((m for m in mws if m == "auth" or m.startswith("auth:")), None)
    if auth:
        need.append((401, "HTTP_UNAUTHORIZED", f"route under {auth}"))
    if perm:
        need.append((403, "HTTP_FORBIDDEN", f"route under {perm}"))
    if re.search(r"@throws\s+\\?(?:[\w\\]*\\)?OperationFailedAppException\b", head):
        need.append((503, "HTTP_SERVICE_UNAVAILABLE", "@throws OperationFailedAppException"))
    m = re.match(rf"(?:Route::|->)\s*(?:{VERBS})\s*\(\s*(['\"])([^'\"]*)\1", src.code[st["verb_pos"]:])
    if m and ID_PATH.search(m.group(2)):
        need.append((404, "HTTP_NOT_FOUND", f"id in the path {m.group(2)}"))
    elif act["method"] in ("index", "create", "store") and code_in(head, 404, "HTTP_NOT_FOUND"):
        out.append((ctrl, line, f"{where} — 404 only on endpoints looking up a record by id, not on {act['method']} (swagger-status-mismatch)", spans))
    for code, const, why in need:
        if not code_in(head, code, const):
            out.append((ctrl, line, f"{why} — OpenAPI attributes of {where} have no {code} response (swagger-status-mismatch)", spans))
    tag = re.search(r"tags:\s*\[\s*['\"]([^'\"]+)['\"]", head)
    if tag and not TAG_FORM.fullmatch(tag.group(1)):
        out.append((ctrl, line, f"{where} — OpenAPI tag '{tag.group(1)}' is not '{{Context}} {{Subproject}}: {{Entity}}' or "
                                f"'{{Context}}: {{Entity}}' (controller-missing-swagger)", spans))
    elif tag:
        # the head by the group prefix: `{subproject}/{context}` — '{Context} {Subproject}', `{context}` — '{Context}'
        pre = [p for g in encl for p in re.findall(r"->\s*prefix\s*\(\s*['\"]([^'\"]+)['\"]", src.code[g["pos"]:g["chain_end"]])]
        allsegs = [x for x in "/".join(pre).strip("/").split("/") if x]
        segs = [] if any(x.startswith("{") for x in allsegs) else allsegs  # a path parameter — not the context form
        norm = lambda x: re.sub(r"[-_\s]", "", x).lower()  # noqa: E731
        have = [norm(w) for w in tag.group(1).split(":", 1)[0].split()]
        # the prefix gives the head's first words: `{subproject}/{context}` — both, `{context}` — the first one
        if 1 <= len(segs) <= 2 and have[:len(segs)] != [norm(x) for x in reversed(segs)]:
            want = " ".join(x.replace("-", " ").title().replace(" ", "") for x in reversed(segs))
            out.append((ctrl, line, f"{where} — OpenAPI tag '{tag.group(1)}': the head by the route prefix "
                                    f"'{'/'.join(segs)}' starts with '{want}' (controller-missing-swagger)", spans))
    return out


ID_PATH = re.compile(r"\{(?:id|\w+_id|\w+Id)\}")
TAG_FORM = re.compile(r"[A-Z][\w-]*(?: [A-Z][\w-]*)?: \S.*")


def check_urls(routes: Path, src: Source, sts: list[dict]) -> list[tuple]:
    """URL segments of the file's routes: kebab-case; a singular segment where another route of the file has its plural
    (`tariff/copy` next to `tariffs/{id}`) — `url-not-by-scheme`."""
    uris = []
    for st in sts:
        m = re.match(rf"(?:Route::|->)\s*(?:{VERBS})\s*\(\s*(['\"])([^'\"]*)\1", src.code[st["verb_pos"]:]) if st["route"] else None
        if m:
            uris.append((st, [x for x in m.group(2).strip("/").split("/") if x and not x.startswith("{")]))
    static = {x for _, segs in uris for x in segs}
    out = []
    for st, segs in uris:
        bad = next((x for x in segs if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", x)), None)
        why = f"segment '{bad}' is not kebab-case" if bad else None
        single = next((x for x in segs if x + "s" in static or x[:-1] + "ies" in static and x.endswith("y")), None)
        if single and not why:
            why = f"segment '{single}' is singular, the file's other routes use its plural"
        if why:
            out.append((routes, src.line(st["pos"]), f"URL of the route: {why} — kebab-case, plural (url-not-by-scheme)",
                        [(routes, src.line(st["pos"]), src.line(st["pos"]))]))
    return out


def array_groups(src: Source, imports: dict[str, str]) -> list[dict]:
    """`Route::group([…], …)`: the call's span, middleware of the `'middleware' => …` key, `prefix`/`as` values."""
    out = []
    for pos, m in src.code_matches(r"\bRoute::\s*group\s*\(\s*\["):
        paren, arr = src.code.index("(", pos), pos + len(m.group(0)) - 1
        end, d = src.close(arr), src.depth[arr] + 1
        toks, words, named = [], [], []
        for k in re.finditer(r"""(['"])(middleware|prefix|as)\1\s*=>\s*""", src.code[arr:end]):  # a key — a string itself
            p = arr + k.start()
            if src.depth[p] != d:
                continue
            v = p + len(k.group(0))
            stop = src.close(v) + 1 if src.code[v] == "[" else next(
                (i for i in range(v, end) if src.code[i] in ",]" and not src.instr[i] and src.depth[i] == d), end)
            if k.group(2) == "middleware":
                toks += [(t, c) for t, c, _ in tokens(src, v, stop, imports)]
            else:
                words += src.strings(v, stop)
                named += [(k.group(2), x) for x in src.strings(v, stop)[:1]]
        out.append({"pos": pos, "chain_end": end, "span": (paren, src.close(paren)), "tokens": toks, "words": words, "named": named})
    return out


def taken_off(app: App, src: Source, own: dict, imports, kind: tuple) -> bool:
    """The route's own `->withoutMiddleware(…)` names middleware of the kind."""
    for p, m in src.code_matches(r"->\s*withoutMiddleware\s*\(", own["pos"], own["chain_end"]):
        op = p + len(m.group(0)) - 1
        if src.depth[p] == own["depth"] and any(app.is_kind(t, c, kind) for t, c, _ in tokens(src, op, src.close(op), imports)):
            return True
    return False


def has_kind(app: App, src: Source, chains: list[dict], arrays: list[dict], imports, kind: tuple) -> bool:
    """Middleware of a kind in the route's chain, its enclosing groups or array groups; `withoutMiddleware(…)` of the
    route itself takes it off."""
    if taken_off(app, src, chains[0], imports, kind):
        return False
    using = re.compile(rf"\b(?:{'|'.join(kind[1])})::\s*using\s*\(")
    for st in chains:
        if any(app.is_kind(t, c, kind) for t, c, _ in middleware_tokens(src, st, imports)):
            return True
        if any(src.depth[p] >= st["depth"] for p, _ in src.code_matches(using.pattern, st["pos"], st["chain_end"])):
            return True
    return any(app.is_kind(t, c, kind) for g in arrays for t, c in g["tokens"])


def auth_endpoint(src: Source, chains: list[dict], arrays: list[dict], uri: str) -> bool:
    """The route is an authentication endpoint: the last static segment of its full path (group prefixes and its own path)
    or the last part of its full name (group `as`/`name` and its own) — see `AUTH_ENDPOINT`."""
    parts = sorted([(g["pos"], k, v) for g in arrays for k, v in g["named"]]
                   + [(p, m.group(1), m.group(3)) for st in chains
                      for p, m in src.code_matches(r"""(?:Route::|->)\s*(prefix|as|name)\s*\(\s*(['"])([^'"]*)\2""", st["pos"], st["end"])
                      if src.depth[p] == st["depth"]])
    path = "/".join([v for _, k, v in parts if k == "prefix"] + [uri])
    name = "".join(v for _, k, v in parts if k != "prefix")
    words = lambda x: " ".join(w.lower() for w in re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", x))  # noqa: E731
    for segs in ([words(x) for x in path.split("/") if x and not x.startswith("{")], [words(x) for x in name.split(".") if x]):
        if not segs:
            continue
        before = [x for x in segs[:-1] if not SKIPPED.fullmatch(x)]  # `api/v1/register` — `register` first
        last, prev = set(segs[-1].split()), set(before[-1].split()) if before else None
        if (AUTH_ENDPOINT.search(segs[-1]) or last <= OTP_WORDS and ("otp" in last or prev and "otp" in prev)
                or segs[-1] in REGISTER and (prev is None or prev & (AUTH_CONTEXT | ACCOUNT))
                or CONDITIONAL.search(segs[-1]) and prev and prev & AUTH_CONTEXT):
            return True
    return False


def route_words(src: Source, chains: list[dict], arrays: list[dict], uri: str) -> list[str]:
    """Words of the route's path, its name and the groups' `prefix`/`as`/`name`: whole words, camelCase split, lower case."""
    texts = [uri] + [w for g in arrays for w in g["words"]]
    for st in chains:
        for p, m in src.code_matches(r"""(?:Route::|->)\s*(?:prefix|as|name)\s*\(\s*(['"])([^'"]*)\1""", st["pos"], st["chain_end"]):
            if src.depth[p] == st["depth"]:
                texts.append(m.group(2))
    return [w.lower() for t in texts for w in re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", t)]


def check_route_guards(sub: Path, app: App, routes: list[dict]) -> list[tuple]:
    """`missing-auth-middleware`: a route without `auth`/`auth:<guard>` while other routes of its file have it; an
    authentication endpoint itself (sign-in, login, refresh, token, otp…) and an explicit `->withoutMiddleware('auth…')`
    are not findings. `missing-rate-limiting`: a route whose path or name has a guessable-value word (login, otp, reset,
    register, verify, promo, coupon, invite) without `throttle` — unless `bootstrap/app.php` throttles the global stack or
    the api group; a route under authentication or authorization — a candidate (`CANDIDATE`), not a finding."""
    by_file = {}
    for r in routes:
        by_file[r["file"]] = by_file.get(r["file"], False) or r["auth"]
    throttled = app.throttled()
    out = []
    for r in routes:
        where = f"route {r['verb'].upper()} '{r['uri']}'"
        if not r["auth"] and not r["exempt"] and by_file[r["file"]] and not r["endpoint"]:
            out.append((r["file"], r["line"], f"{where} has no auth/auth:<guard> in its or its groups' middleware, while other "
                        "routes of the file require it — add authentication or give the reason in the MR (missing-auth-middleware)", r["spans"]))
        word = next((w for w in r["words"] if BRUTE.fullmatch(w)), None)
        if word and not throttled and not r["throttle"]:
            msg = (f"{where} ('{word}' — a guessable value) has no throttle in its or its groups' middleware — throttle:… or a "
                   "RateLimiter with hit() on a failed attempt (missing-rate-limiting)")
            if r["auth"] or r["authz"]:  # a logged-in caller: an attempt counter in the service is not visible here
                msg = f"{CANDIDATE}: {msg.replace(' (missing-rate-limiting)', ', the caller is authenticated — check an attempt limit (missing-rate-limiting)')}"
            out.append((r["file"], r["line"], msg, r["spans"]))
    return out


def check(sub: Path, root: str, profile=None) -> tuple[list[tuple], list[str]]:
    """Findings `(file, line, message, [(file, first line, last line), …])` — the last: lines whose change touches the
    finding (for `--base`), and notes. `profile` — the run's analyzer profile: with `ROUTES` in it — plus the response
    middleware, 403 for `permission:` and the other OpenAPI rules."""
    findings, notes = [], []
    files = sorted(sub.glob("Entrypoints/**/routes.php"))
    app = App(sub)
    texts = {f: f.read_text(encoding="utf-8") for f in files}
    sdk_routes = bool(profile) and getattr(lint.load(profile), "ROUTES", False)  # route rules of a profile with ROUTES
    api_known = sdk_routes and (any(re.search(rf"['\"]{re.escape(API)}['\"]|\b{API_CLASS}::class", x) for x in texts.values())
                         or any(app.is_api(a, None) for a in app.aliases))
    if sdk_routes and files and not api_known:
        notes.append(f"no response middleware ('{API}', alias of {API_CLASS} in bootstrap/app.php, {API_CLASS}::class) in any "
                     "routes.php or bootstrap/app.php — routes:api-response-first was not checked")
    guards = []  # routes for missing-auth-middleware and missing-rate-limiting
    inside = set()  # bootstrap/app.php groups where the response middleware is not first and which stand first in routes
    for f in files:
        text = texts[f]
        src, imports = Source(text), uses(text)
        sts = statements(src)
        arrays = array_groups(src, imports)
        for st in sts:
            toks = middleware_tokens(src, st, imports)
            own = [t for t, cls, _ in toks if cls is None]
            for tok, cls, p in toks:
                alias = app.alias_of(cls) if cls else None
                if alias:
                    findings.append((f, src.line(p), f"{tok} in middleware — the class has alias '{alias}' ({app.path.parent.name}/app.php): "
                                     "use the alias (route-middleware-not-aliased)", [(f, src.line(p), src.line(p))]))
            if api_known and st["depth"] == 0 and (st["route"] or st["body"]):
                if toks and app.api_inside(toks[0][0]) and not app.is_api(toks[0][0], toks[0][1]):
                    inside.add(toks[0][0])
                elif not toks or not app.is_api(toks[0][0], toks[0][1]):
                    first = f"the first is '{toks[0][0]}'" if toks else "no middleware"
                    where = "of a route group" if st["body"] else "of a route outside a group"
                    findings.append((f, src.line(st["pos"]), f"response middleware ({API} or alias of {API_CLASS}) is not first {where}: {first} (api-response-not-first)",
                                     [(f, src.line(st["pos"]), src.line(st["chain_end"]))]))
            for p, m in src.code_matches(rf"(?:->\s*(?:{CONSTRAINTS})|Route::\s*patterns?)\s*\(", st["pos"], st["chain_end"]):
                if src.depth[p] != st["depth"]:
                    continue
                op = p + len(m.group(0)) - 1
                ids = [s for s in src.strings(op, src.close(op)) if ID_PARAM.match(s)]
                if ids:
                    call = re.sub(r"[\s>(-]|Route::", "", m.group(0))
                    findings.append((f, src.line(p), f"{call}('{ids[0]}') — id constraint in the path: id ≤ 0 or non-numeric gives 404 instead of 422; "
                                     "validate in the Request (route-id-constrained)", [(f, src.line(p), src.line(src.close(op)))]))
            if st["route"]:
                encl = [g for g in sts if g["body"] and g["body"][0] < st["pos"] < g["body"][1]]
                arr = [g for g in arrays if g["span"][0] < st["pos"] < g["span"][1]]
                m = re.match(rf"""(?:Route::|->)\s*({VERBS})\s*\(\s*(?:\[[^\]]*\]\s*,\s*)?(['"])([^'"]*)\2""", src.code[st["verb_pos"]:])
                uri = m.group(3) if m else ""
                guards.append({"file": f, "line": src.line(st["pos"]),
                               "verb": m.group(1) if m else "route", "uri": uri,
                               "auth": has_kind(app, src, [st, *encl], arr, imports, AUTH),
                               "exempt": taken_off(app, src, st, imports, AUTH),
                               "throttle": has_kind(app, src, [st, *encl], arr, imports, THROTTLE),
                               "authz": authorization(src, [st, *encl], imports, True) is not None,
                               "words": route_words(src, [st, *encl], arr, uri),
                               "endpoint": auth_endpoint(src, [st, *encl], arr, uri),
                               "spans": [(f, src.line(g["pos"]), src.line(g["chain_end"])) for g in [st, *encl, *arr]]
                               + [(f, src.line(st["pos"]), src.line(st["end"]))]})
                perm = authorization(src, [st, *encl], imports, sdk_routes)
                act = action(sub, root, src, st, imports) if sdk_routes or perm else None
                if act:
                    findings += check_swagger(f, src, st, own, encl, act, perm, sdk_routes)
        if sdk_routes:
            findings += check_urls(f, src, sts)
    findings += check_route_guards(sub, app, guards)
    for g in sorted(inside):
        first = app.groups[g][0]
        findings.append((app.path, app.lines[g], f"response middleware ({API_CLASS}) is not first in middleware group '{g}': the first is "
                         f"'{first[0] if first else 'the default Laravel group contents'}' (api-response-not-first)",
                         [(app.path, app.lines[g], app.lines[g])]))
    return findings, notes


def touched(findings: list[tuple], sub: Path, base: str):
    """Findings touched by added diff lines against `base` (None — git failed)."""
    import diff_silence
    added = diff_silence.added_lines(sub, base)  # paths from the subproject dir
    if added is None:
        return None
    def hit(path: Path, first: int, last: int) -> bool:
        try:
            rel = path.resolve().relative_to(sub).as_posix()
        except ValueError:
            return False
        return any(first <= n <= last for n in added.get(rel, ()))
    return [x for x in findings if any(hit(*span) for span in x[3])]


def main(argv: list[str]) -> int:
    base = profile = None
    if "--base" in argv:
        k = argv.index("--base")
        base, argv = argv[k + 1], argv[:k] + argv[k + 2:]
    if "--profile" in argv:
        k = argv.index("--profile")
        profile, argv = argv[k + 1], argv[:k] + argv[k + 2:]
        profiles = {k for k, stack in lint.names()[1].items() if stack == "php"}
        if profile not in profiles:
            sys.exit(f"--profile {profile}: only {', '.join(sorted(profiles))} available")
    if len(argv) < 2:
        sys.exit(__doc__)
    sub, root = Path(argv[0]).resolve(), argv[1].strip("\\")
    findings, notes = check(sub, root, profile)
    if base:
        findings = touched(findings, sub, base)
        if findings is None:
            return 2
    for f, line, msg, _ in findings:
        print(f"{f}:{line}: {msg}")
    for n in notes:
        print(f"routes: {n}")
    real = [x for x in findings if not x[2].startswith(CANDIDATE)]
    cand = len(findings) - len(real)
    print(f"routes: route files: {len(list(sub.glob('Entrypoints/**/routes.php')))}; {en('real.findings')}: {len(real)}"
          + (f"; candidates: {cand}" if cand else ""))
    return 1 if real else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
