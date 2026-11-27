"""Names behind the map's authorization marks (schema — `README.md`, `auth` of an HTTP entry and `cred` of a call): which
middleware or wrapper names protect a route, which are known not to, and which header, query or env names carry
credentials. Stack parts import it — one list for every stack; names only, values are never read. A name in neither
list is unknown: the mark is then not determined (no field), never `[]`."""
from __future__ import annotations

import re

# a protecting middleware: authentication, a token, a key, a signature, a required user or client credentials
PROTECT = re.compile(r"auth|jwt|token|bearer|apikey|signature|signed|hmac|basic|sanctum|passport|guard|protect|verify|"
                     r"session|login|oauth|oidc|keycloak|requireuser|currentuser|currentadmin|principal|requireadmin|requirepermission|"
                     r"credential|clientcert|mtls|^requires?$")  # `require(Permission.X)`, Starlette `requires(...)`
# names with a protecting word that do not protect (checked first)
NOT_PROTECT = re.compile(r"csrf|startsession|^authsession$|authenticatesession|throttl|ratelimit|limiter|sharederrors|"
                         r"errorsfromsession|redirectifauthenticated|^guest$|sessionlog(?!in)|logsession|"
                         r"^get(async|db)?session$|^getdb$|sessionmaker|unitofwork|^getuow$")  # a DB session dependency (FastAPI)
# known not to protect: rate limits, CORS, CSRF, bindings, body format, logging, tracing, recovery, headers, caching
PLAIN = re.compile(r"cors|bindings|json|"
                   r"^log(?!in)|logger|logging|logrequest|requestlog|httplog|recover|panic|requestid|requestinfo|requestcontext|gzip|compress|"
                   r"timeout|metric|trace|tracing|otel|sentry|debug|etag|cache|secureheaders|responseheaders|securityheaders|"
                   r"cookie|trimstrings|convertemptystring|maintenance|trustprox|trusthost|validatepostsize|apiresponse|"
                   r"formattedresponse|responseformat|^api$|^web$|realip|stripslash|cleanpath|heartbeat|nocache|locale|"
                   r"contenttype|requirejson|jsonbody|bodylimit|bodysize|methodoverride|static|readiness|liveness")
# a header or query parameter carrying credentials; an env variable holding them
CRED_NAME = re.compile(r"authorization|apikey|accesskey|token|secret|signature|xauth|bearer|password|credential|cookie")
CRED_ENV = re.compile(r"TOKEN|KEY|SECRET|PASS|AUTH|CRED|SIGN")
# a word near a request that may carry credentials: not recognized to the end — the call's `cred` is not determined
CRED_WORD = re.compile(r"auth|token|cookie|apikey|api_key|secret|bearer|credential|password|signature|hmac|oauth", re.I)


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def kind(name: str) -> str:
    """protect | plain | unknown: `auth:sanctum`, `JWTAuthMiddleware`, `mw.RequireUser` — protect; `throttle:60`,
    `VerifyCsrfToken`, `auth.session`, `LoggerMiddleware` — plain; `amw.Middleware`, `can:edit` — unknown."""
    n = norm(name)
    tail = norm(re.split(r"[.\\]", name)[-1])  # `mw.Throttle` — by the last part too
    if NOT_PROTECT.search(n):
        return "plain"
    if PROTECT.search(n):
        return "protect"
    return "plain" if PLAIN.search(n) or PLAIN.search(tail) else "unknown"


def protects(name: str) -> bool:
    return kind(name) == "protect"


def verdict(found: list[str], kinds: list[str], known: bool = True) -> list[str] | None:
    """The `auth` mark from the names around a route and their kinds: protecting names — the list; every name plain
    and everything around read (`known`) — []; else None (not determined)."""
    hits = list(dict.fromkeys(n for n, k in zip(found, kinds) if k == "protect"))
    if hits:
        return hits
    return [] if known and all(k == "plain" for k in kinds) else None


def cred_name(name: str) -> bool:
    """`Authorization`, `X-Api-Key`, `api_token` — a credential header or parameter; `X-Request-Id` — not."""
    return bool(CRED_NAME.search(norm(name)))


def cred_kind(header: str, value: str) -> str:
    """bearer | basic | header: by the header and its value's text (`"Bearer " + token`)."""
    if norm(header) == "authorization":
        v = value.lower()
        return "bearer" if "bearer" in v else "basic" if "basic" in v else "header"
    return "header"


def residue(text: str, spans: list[tuple[int, int]]) -> bool:
    """A credential word (`CRED_WORD`) in the text outside the recognized spans — something not read to the end."""
    return any(not any(a <= m.start() < b for a, b in spans) for m in CRED_WORD.finditer(text))
