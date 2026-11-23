#!/usr/bin/env python3
"""Laravel part of the project map — `map.build` slot (schema — core `tools/map/README.md`); read after the `php`
module part («layers» assembly): layer layout (`structure.md#paths`) and entries the language does not see.

  map.py <project>   stdout — part JSON: layout `app/Domains/<Domain>/<Module>/` and the layers attached to it;
                     entries — routes in `routes.php` and `routes/*.php` (method, path with group and file-include
                     prefixes → controller@method; `resource`/`apiResource` — the standard action set; `routes/api.php` —
                     with the `apiPrefix` from `bootstrap/app.php`, else `api`),
                     console commands (`$signature`), queue jobs (`ShouldQueue`), migrations `database/migrations/` —
                     to the module of the model with the same table (`$table`); tables — columns from Schema builder
                     migrations (`schema_tables`; raw SQL in `DB::statement` and names from config are not read);
                     env — variable names read by `env('NAME')` with a literal name (`env_reads`; a name built at run
                     time is not read; names only, never values); calls — outbound HTTP (`calls`): `$this->client->getJson('/p')`,
                     `Http::get(config('k') . '/p')`, `Http::baseUrl(config('k'))->get('/p')` (any verb only with `Http::` in the statement or a receiver
                     named client/http/api/rest/gateway/guzzle/repo; files under any `routes/` skipped; a path —
                     concatenation joined, a value `{}`); an address built in code (`split_url`): `$host . self::PATH`,
                     `"{$this->baseUrl}/p"`, `sprintf('%s/p', $host)`, a local `$url`, an absolute `http://{$ip}/p` (host
                     dropped, no variable); a client wrapper class (`http_chain`: an ancestor named like an HTTP client)
                     — `$this->get('/p')`, `$this->request(Verb::POST, '/p')` with the path prefix and the host of its
                     address-named methods (`base_methods`); the address variable — the config key → `env()` in
                     `config/*.php` (a config helper `Helper::url()` returning `config('k')` too), else the class binding
                     in a provider (±15 lines); a client a local gets from a factory (`$repo = $this->factory->make(
                     $host, self::BASE)`) — the path prefix of its prefix/path/base-named parameter (`factory_prefix`);
                     `auth` of a route — protecting middleware (`RouteAuth`), `cred` of a call — credentials sent
                     (`facade_cred`, `client_cred`); not determined — no field; fields — the names of a model's
                     `$fillable`, `$guarded`, `$hidden`, `$visible`, `$appends`, the keys of `$casts`/`casts()` and of a
                     request's `rules()` with the line (`model_fields`)

Parsing — shared with the language part (`../php/map.py`), no container, no composer. Not recognized (grep them):
`Route::controller(X::class)->group(...)` (method without a class), `Route::match([...])`, `Route::view`/`redirect`,
routes from variables and loops, prefixes from config.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("php_map", Path(__file__).resolve().parent.parent / "php" / "map.py")
php = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(php)
# route middleware parsing — shared with the analyzer's `missing-auth-middleware` (`lint/php_routes.py`)
_rspec = importlib.util.spec_from_file_location("php_routes", Path(__file__).resolve().parent / "lint" / "php_routes.py")
pr = importlib.util.module_from_spec(_rspec)
_rspec.loader.exec_module(pr)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "map"))
import auth as names  # noqa: E402  — protecting and credential names, one list for every stack

LAYOUT = [
    {"match": r"(?:^|/)Domains/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "domain"},
    {"match": r"(?:^|/)Workflows/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "workflow", "join": True},
    {"match": r"(?:^|/)Entrypoints/\w+/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "entrypoint", "join": True},
    {"match": r"(?:^|/)Infrastructure/\w+/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "infrastructure", "join": True},
]
Q = r"['\"]"
ROUTE = re.compile(rf"(?:Route::|->)(get|post|put|patch|delete|options|any)\(\s*{Q}([^'\"]*){Q}\s*,\s*(?:"
                   rf"\[\s*([\w\\]+)::class\s*,\s*{Q}(\w+){Q}\s*\]|([\w\\]+)::class|{Q}([\w\\]+)@(\w+){Q})", re.I)
RESOURCE = re.compile(rf"Route::(resource|apiResource)\(\s*{Q}([^'\"]+){Q}\s*,\s*(?:([\w\\]+)::class|{Q}([\w\\]+){Q})"
                      r"(?:\s*\)((?:\s*->\s*\w+\([^;]*?\))*))?")
PREFIX = re.compile(rf"prefix\(\s*{Q}([^'\"]*){Q}\s*\)|{Q}prefix{Q}\s*=>\s*{Q}([^'\"]*){Q}")
# route file include with a prefix: Route::prefix('p')->group(base_path('routes/x.php')),
# Route::group(['prefix' => 'p'], __DIR__ . '/../routes/x.php')
INCLUDE = re.compile(rf"(?:prefix\(\s*{Q}([^'\"]*){Q}\s*\)|\[[^\]]*{Q}prefix{Q}\s*=>\s*{Q}([^'\"]*){Q}[^\]]*\])[^;]*?"
                     rf"{Q}([^'\"]*\.php){Q}")
API = re.compile(rf"\bapi\s*:\s*[^,)]*{Q}([^'\"]*\.php){Q}")
WEB = re.compile(rf"\bweb\s*:\s*[^,)]*{Q}([^'\"]*\.php){Q}")
API_PREFIX = re.compile(rf"\bapiPrefix\s*:\s*{Q}([^'\"]*){Q}")
ACTIONS = [("index", "GET", ""), ("create", "GET", "/create"), ("store", "POST", ""), ("show", "GET", "/{%s}"),
           ("edit", "GET", "/{%s}/edit"), ("update", "PUT", "/{%s}"), ("destroy", "DELETE", "/{%s}")]
SIGNATURE = re.compile(r"\$signature\s*=\s*['\"]\s*([\w:.-]+)")
TABLE = re.compile(r"\$table\s*=\s*'([\w.]+)'")
# Schema builder migrations: the up() part, files by name (Laravel's run order)
SCHEMA = re.compile(r"Schema::(?:connection\([^)]*\)\s*->\s*)?(create|table|drop|dropIfExists|rename|dropColumns)\(\s*")
NAME_ARG = re.compile(r"(['\"])([\w.]+)\1|\$this->(\w+)|(?:self|static)::(\w+)|\$(\w+)")
PROP = re.compile(r"(?:const\s+(?:\??\w+\s+)?(\w+)|(?:private|protected|public|var)\s+(?:static\s+)?(?:\??\w+\s+)?\$(\w+))\s*=\s*['\"]([\w.]+)['\"]")
LOCAL = re.compile(r"\$(\w+)\s*=\s*['\"]([\w.]+)['\"]")
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT = re.compile(r"^[ \t]*(?://|#)[^\n]*$|(?<=[;{,(])[ \t]*//[^\n]*", re.M)
STR = re.compile(r"['\"](\w+)['\"]")
TWO_NAMES = {"timestamps": ["created_at", "updated_at"], "timestampsTz": ["created_at", "updated_at"],
             "nullableTimestamps": ["created_at", "updated_at"]}
DEFAULT_NAME = {"id": "id", "softDeletes": "deleted_at", "softDeletesTz": "deleted_at", "rememberToken": "remember_token",
                "uuid": "uuid", "ulid": "ulid", "ipAddress": "ip_address", "macAddress": "mac_address"}
MORPHS = {"morphs", "nullableMorphs", "uuidMorphs", "nullableUuidMorphs", "ulidMorphs", "nullableUlidMorphs", "numericMorphs",
          "nullableNumericMorphs"}
NOT_COLUMN = {"index", "unique", "primary", "foreign", "spatialIndex", "fullText", "rawIndex", "dropIndex", "dropUnique",
              "dropPrimary", "dropForeign", "dropFullText", "dropSpatialIndex", "renameIndex", "comment", "engine",
              "charset", "collation", "temporary", "dropIfExists", "drop", "rename", "after"}


def group_end(text: str, pos: int, inline: bool) -> int:
    """End of the group closure after pos (by brackets): ->group(function () {...}); a prefix in the group array (inline)
    — the first closure after it; no group — end of file."""
    g = pos if inline else text.find("group(", pos)
    b = text.find("{", g) if g >= 0 else -1
    if b < 0:
        return len(text)
    depth = 0
    for i in range(b, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return i
    return len(text)


def file_prefixes(files: dict) -> dict:
    """Route file prefix from its include (`bootstrap/app.php`, `*ServiceProvider.php`): path tail → prefix;
    `routes/api.php` — `apiPrefix` from `withRouting`, else `api` (as Laravel sets it)."""
    out = {}
    for f, i in files.items():
        if "text" not in i or not (f == "bootstrap/app.php" or f.endswith("ServiceProvider.php")):
            continue
        for m in INCLUDE.finditer(i["text"]):
            out[norm(m.group(3))] = (m.group(1) or m.group(2) or "").strip("/")
        a = API.search(i["text"])
        if a:
            p = API_PREFIX.search(i["text"])
            out.setdefault(norm(a.group(1)), (p.group(1) if p else "api").strip("/"))
    return out


def norm(path: str) -> str:
    """'/../routes/api.php', './routes/api.php' → 'routes/api.php' (matched by the file path tail)."""
    return re.sub(r"^(?:\.{0,2}/)+", "", path)


def singular(word: str) -> str:
    return word[:-3] + "y" if word.endswith("ies") else word[:-1] if word.endswith("s") and not word.endswith("ss") else word


PATH_STR = re.compile(r"(['\"])([^'\"]*\.php)\1")


def mw_calls(src, st: dict, imports: dict, word: str = "middleware") -> tuple[list, bool]:
    """Items of the chain's `->middleware(…)` (or `withoutMiddleware`) calls at its depth and whether one is opaque (a
    variable or a constant — not a string or `X::class`)."""
    out, opaque = [], False
    for p, m in src.code_matches(rf"(?:Route::|->)\s*{word}\s*\(", st["pos"], st["chain_end"]):
        if src.depth[p] != st["depth"]:
            continue
        op = p + len(m.group(0)) - 1
        toks = pr.tokens(src, op, src.close(op), imports)
        arg = src.code[op + 1:src.close(op)]
        opaque |= bool(re.search(r"\$\w", arg) or arg.strip() and not toks)
        out += toks
    return out, opaque


class RouteAuth:
    """The `auth` mark of a route (`../../tools/map/auth.py`, `verdict`): middleware of the route, its groups, its file's
    include (`bootstrap/app.php`, a service provider: `Route::middleware(…)->group('routes/x.php')`,
    `Route::group(['middleware' => …], …)`), the `api`/`web` group of `bootstrap/app.php` or `app/Http/Kernel.php`, the
    global stack and the controller (`controller`); a name — by itself, its alias class or the members of its group. A
    list — protected; [] — every name known not to protect and everything read; None — not determined (an unknown name,
    a middleware from a variable, a route file whose include was not found)."""

    def __init__(self, root: Path, files: dict, by_fq: dict):
        self.app, self.files, self.by_fq = pr.App(root), files, by_fq
        self.groups = dict(self.app.groups)
        self.stack, self.by_group, self.includes, self.kinds = [], {}, {}, {}
        boot = files.get("bootstrap/app.php", {}).get("text", "")
        if boot:
            src, imports = pr.Source(boot), pr.uses(boot)
            for p, m in src.code_matches(r"->\s*(append|prepend|use|api|web)\s*\("):
                op = p + len(m.group(0)) - 1
                end = src.close(op)
                cut = next((k for k, _ in src.code_matches(r"\bremove\s*:", op, end)), end)  # `remove:` — taken off
                toks = [t for t in pr.tokens(src, op, end, imports) if t[2] < cut or m.group(1) in ("append", "prepend", "use")]
                (self.stack if m.group(1) in ("append", "prepend", "use") else self.by_group.setdefault(m.group(1), [])).extend(toks)
            for rx, kind in ((API, "api"), (WEB, "web")):
                hit = rx.search(boot)
                if hit:
                    self.kinds[norm(hit.group(1))] = kind
        kernel = files.get("app/Http/Kernel.php", {}).get("text", "")  # Laravel ≤ 10
        if kernel:
            src, imports = pr.Source(kernel), pr.uses(kernel)
            groups = re.search(r"\$middlewareGroups\s*=\s*\[", src.code)
            for p, m in src.code_matches(r"\$middleware\s*=\s*\[|=>\s*\["):
                op = p + len(m.group(0)) - 1
                toks = pr.tokens(src, op, src.close(op), imports)
                key = re.search(r"""(['"])([\w.:-]+)\1\s*$""", src.code[:p])
                if m.group(0).startswith("$"):
                    self.stack += toks
                elif key and groups and groups.end() <= p < src.close(groups.end() - 1):  # a `$middlewareGroups` entry
                    self.groups.setdefault(key.group(2), toks)
        for f, i in files.items():
            if "text" in i and (f == "bootstrap/app.php" or f.endswith("ServiceProvider.php")):
                self.read_includes(i["text"])

    def read_includes(self, text: str):
        """Route files included with a middleware chain or array group: path tail → (items, opaque)."""
        src, imports = pr.Source(text), pr.uses(text)
        sts, arrays = pr.statements(src), pr.array_groups(src, imports)
        for m in PATH_STR.finditer(src.code):
            pos = m.start()
            if not src.instr[pos] or "route" not in m.group(2).lower():
                continue
            chains = [st for st in sts if st["pos"] <= pos <= st["end"]]
            if not chains:
                continue
            toks, opaque = [], False
            for st in chains:
                t, o = mw_calls(src, st, imports)
                toks, opaque = toks + t, opaque or o
            toks += [(t, c, 0) for g in arrays if g["span"][0] < pos < g["span"][1] for t, c in g["tokens"]]
            old = self.includes.get(norm(m.group(2)), ([], False))
            self.includes[norm(m.group(2))] = (old[0] + toks, old[1] or opaque)

    def named(self, token: str, cls: str | None, seen=()) -> list[tuple[str, str]]:
        """(name, kind) of one middleware item (`auth.kind`): a group (`api`, `web`, own) — by its members first; else by its
        class, its alias class or itself; a group with unknown default contents — plain for `api`/`web` (Laravel's
        defaults), else unknown."""
        if cls is not None:
            short = cls.rsplit("\\", 1)[-1]
            return [(short, names.kind(short))]
        if token in self.groups and token not in seen:  # a group — by its contents first (`api` may be redefined)
            return self.members(token, seen)
        own = names.kind(token)
        alias = self.app.aliases.get(token.split(":", 1)[0])
        if alias and own != "protect":
            own = names.kind(alias.rsplit("\\", 1)[-1])
        return [(token, own)]

    def members(self, token: str, seen=()) -> list[tuple[str, str]]:
        out = []
        for x in self.groups[token] or []:
            out += [(token, "plain" if token in ("api", "web") else "unknown")] if x is None \
                else self.named(x[0], x[1], seen + (token,))
        return out or [(token, "plain")]

    def controller(self, fq: str, method: str, seen=()) -> tuple[list, bool]:
        """Middleware the controller adds to `method`: `$this->middleware(…)` (with `->only`/`->except`), `HasMiddleware`
        `middleware()` (strings, `new Middleware(…, only:, except:)`), `#[Middleware(…)]` on the class or the method; the
        project parent class too. Whether all is read: a variable, an unread list or a class outside the project — no."""
        f = self.by_fq.get(fq)
        if not f:
            return [], fq.startswith("Illuminate\\") or fq in ("", "Closure")
        text = self.files[f]["text"]
        src, imports = pr.Source(text), pr.uses(text)
        info, toks, known = self.files[f], [], True

        def applies(after: str) -> bool | None:
            only = re.search(r"(?:->\s*only\s*\(|\bonly\s*:)\s*(\[[^\]]*\]|['\"][^'\"]*['\"])", after)
            exc = re.search(r"(?:->\s*except\s*\(|\bexcept\s*:)\s*(\[[^\]]*\]|['\"][^'\"]*['\"])", after)
            if re.search(r"(?:->\s*(?:only|except)\s*\(|\b(?:only|except)\s*:)\s*[^\['\"\s]", after):
                return None
            return (not only or method in re.findall(r"\w+", only.group(1))) and \
                not (exc and method in re.findall(r"\w+", exc.group(1)))

        for p, m in src.code_matches(r"\$this\s*->\s*middleware\s*\("):
            op = p + len(m.group(0)) - 1
            end = src.close(op)
            stop = src.code.find(";", end)
            ok = applies(src.code[end:stop if stop >= 0 else len(src.code)])
            arg = src.code[op + 1:end]
            t = pr.tokens(src, op, end, imports)
            known &= ok is not None and not re.search(r"\$\w", arg) and bool(t)
            toks += t if ok else []
        hm = re.search(r"function\s+middleware\s*\(\s*\)", src.code)
        if hm:
            body = braced(src.code, hm.end())
            start = src.code.find(body, hm.end())
            for p, m in src.code_matches(r"new\s+(?:\\?[\w\\]*\\)?Middleware\s*\(", start, start + len(body)):
                op = p + len(m.group(0)) - 1
                end = src.close(op)
                first = re.match(r"\s*([^,]*)", src.code[op + 1:end]).group(1)
                ok = applies(src.code[op + 1:end])
                t = pr.tokens(src, op, op + 1 + len(first), imports)
                known &= ok is not None and bool(t) and "$" not in first
                toks += t if ok else []
            rest = re.sub(r"new\s+[\w\\]*Middleware\s*\((?:[^()]|\([^()]*\))*\)", "", body)
            known &= "$" not in rest and "function" not in rest
            rs = pr.Source(rest)
            toks += [t for t in pr.tokens(rs, 0, len(rest), imports)]
        decl = info["decl"].start() if "decl" in info else 0
        fn = re.search(rf"function\s+{re.escape(method)}\s*\(", text)
        for p, m in src.code_matches(r"#\[\s*(?:\\?[\w\\]*\\)?Middleware\s*\("):
            op = p + len(m.group(0)) - 1
            nxt = re.compile(r"function\s+(\w+)\s*\(").search(text, p)
            if p < decl or nxt and fn and nxt.start() == fn.start():
                t = pr.tokens(src, op, src.close(op), imports)
                known &= bool(t)
                toks += t
        parent = re.search(r"\bextends\s+\\?([\w\\]+)", info["decl"].group(0) if "decl" in info else "")
        if parent and fq not in seen:
            pfq = parent.group(1) if "\\" in parent.group(1) else info["uses"].get(parent.group(1), f"{info['ns']}\\{parent.group(1)}")
            t, k = self.controller(pfq.lstrip("\\"), method, seen + (fq,))
            toks, known = toks + t, known and k
        return toks, known

    def base(self, rel: str) -> tuple[list, bool]:
        """Middleware items every route of the file gets and whether they are all known: the global stack, the file's
        include and its `api`/`web` group."""
        tail = next((k for k in sorted(self.includes, key=len, reverse=True) if rel == k or rel.endswith("/" + k)), None)
        kind = next((v for k, v in self.kinds.items() if rel == k or rel.endswith("/" + k)), None) \
            or {"routes/api.php": "api", "routes/web.php": "web"}.get(rel)
        toks, known = list(self.stack), tail is not None or kind is not None
        if tail:
            toks += self.includes[tail][0]
            known &= not self.includes[tail][1]
        if kind:
            toks += [(kind, None, 0)] + self.by_group.get(kind, [])
        return toks, known

    def route(self, rel: str, view: tuple, pos: int, fq: str = "", method: str = "") -> list[str] | None:
        src, sts, arrays, imports = view
        own = max((st for st in sts if st["pos"] <= pos <= st["chain_end"]), key=lambda st: st["pos"], default=None)
        chains = ([own] if own else []) + [g for g in sts if g["body"] and g["body"][0] < pos < g["body"][1]]
        toks, known = self.base(rel)
        off = []
        for st in chains:
            t, o = mw_calls(src, st, imports)
            toks, known = toks + t, known and not o
            off += [x[0].split(":", 1)[0] for x in mw_calls(src, st, imports, "withoutMiddleware")[0]]
        toks += [(t, c, 0) for g in arrays if g["span"][0] < pos < g["span"][1] for t, c in g["tokens"]]
        if fq:
            t, k = self.controller(fq, method or "__invoke")
            toks, known = toks + t, known and k
        pairs = [(n, k) for t, c, _ in toks if t.split(":", 1)[0] not in off for n, k in self.named(t, c)
                 if n.split(":", 1)[0] not in off]
        return names.verdict([n for n, _ in pairs], [k for _, k in pairs], known)


def routes(rel: str, info: dict, by_fq: dict, base: str = "", guard: RouteAuth | None = None) -> list[dict]:
    text = info["text"]
    if guard:
        src = pr.Source(text)
        imports = pr.uses(text)
        view = (src, pr.statements(src), pr.array_groups(src, imports), imports)
    spans = [(m.start(), group_end(text, m.end(), m.group(2) is not None), (m.group(1) or m.group(2) or "").strip("/"))
             for m in PREFIX.finditer(text)]
    out = []

    def add(pos, verb, uri, cls, method):
        prefix = "/".join(p for p in [base] + [p for s, e, p in spans if s < pos < e] if p)
        path = "/" + "/".join(x for x in (prefix, uri.strip("/")) if x)
        fq = info["uses"].get(cls, f"{info['ns']}\\{cls}".lstrip("\\")) if "\\" not in cls else cls.lstrip("\\")
        target = php.short(cls) + (f"@{method}" if method else "")
        item = {"kind": "http", "name": f"{verb} {path}", "target": target, "file": by_fq.get(fq, rel)}
        mark = guard.route(rel, view, pos, fq, method) if guard else None
        if mark is not None:
            item["auth"] = mark
        out.append(item)

    for m in ROUTE.finditer(text):
        add(m.start(), m.group(1).upper(), m.group(2), m.group(3) or m.group(5) or m.group(6), m.group(4) or m.group(7))
    for m in RESOURCE.finditer(text):
        names = m.group(2).strip("/").split(".")
        chain = m.group(5) or ""
        only = re.search(r"->\s*only\(([^)]*)\)", chain)
        exc = re.search(r"->\s*except\(([^)]*)\)", chain)
        keep = set(re.findall(r"\w+", only.group(1))) if only else None
        drop = set(re.findall(r"\w+", exc.group(1))) if exc else set()
        parents = "/".join(f"{n}/{{{singular(n)}}}" for n in names[:-1])
        uri = "/".join(x for x in (parents, names[-1]) if x)
        for action, verb, tail in ACTIONS:
            if m.group(1) == "apiResource" and action in ("create", "edit"):
                continue
            if (keep is not None and action not in keep) or action in drop:
                continue
            add(m.start(), verb, uri + (tail % singular(names[-1]) if "%s" in tail else tail), m.group(3) or m.group(4), action)
    return out


def braced(text: str, pos: int) -> str:
    """Body of the first `{…}` block at or after pos (by brackets); none — empty."""
    b = text.find("{", pos)
    if b < 0:
        return ""
    depth = 0
    for i in range(b, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[b + 1:i]
    return text[b + 1:]


def snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def column_ops(body: str, var: str) -> list[tuple[str, list[str]]]:
    """Column operations of a Blueprint closure in order: ("add" | "drop", names) and ("rename", [old, new])."""
    out = []
    for m in re.finditer(rf"\${var}\s*->\s*(\w+)\(([^;]*)", body):
        method, args = m.group(1), m.group(2)
        names = STR.findall(args.split(")")[0] if not args.lstrip().startswith("[") else args.split("]")[0])
        if method in NOT_COLUMN:
            continue
        if method == "renameColumn" and len(names) >= 2:
            out.append(("rename", names[:2]))
        elif method in ("dropColumn", "dropColumns", "dropConstrainedForeignId"):
            out.append(("drop", names))
        elif method == "dropRememberToken":
            out.append(("drop", ["remember_token"]))
        elif method == "dropConstrainedForeignIdFor":
            cls = re.match(r"\s*([\w\\]+)::class", args)
            out.append(("drop", names[:1] or ([snake(cls.group(1).rsplit("\\", 1)[-1]) + "_id"] if cls else [])))
        elif method in ("dropTimestamps", "dropTimestampsTz"):
            out.append(("drop", ["created_at", "updated_at"]))
        elif method in ("dropSoftDeletes", "dropSoftDeletesTz"):
            out.append(("drop", names[:1] or ["deleted_at"]))
        elif method == "dropMorphs" and names:
            out.append(("drop", [f"{names[0]}_id", f"{names[0]}_type"]))
        elif method in TWO_NAMES:
            out.append(("add", TWO_NAMES[method]))
        elif method in MORPHS and names:
            out.append(("add", [f"{names[0]}_id", f"{names[0]}_type"]))
        elif method == "foreignIdFor":
            cls = re.match(r"\s*([\w\\]+)::class", args)
            col = names[0] if names else (snake(cls.group(1).rsplit("\\", 1)[-1]) + "_id" if cls else "")
            out.append(("add", [col] if col else []))
        elif method in DEFAULT_NAME:
            out.append(("add", names[:1] or [DEFAULT_NAME[method]]))
        elif names and not method.startswith("drop"):
            out.append(("add", names[:1]))
    return out


def schema_tables(files: dict) -> list[dict]:
    """Tables from Schema builder migrations (a `migrations` folder, files by name — Laravel's run order; only `up()`):
    create, table, drop/dropIfExists, rename, dropColumns; a name — literal, `$this->prop`, `self::CONST`/`static::CONST`,
    a local variable of `up()` with a literal value; a name from config, an array (`$tableNames['x']`) or a concatenation —
    skipped; a file without `up()` and commented-out lines — skipped."""
    tables: dict = {}
    migs = sorted((f for f, i in files.items() if "text" in i and "/migrations/" in "/" + f.lower()
                   and "Schema::" in i["text"]), key=lambda f: Path(f).name)
    for f in migs:
        text = files[f]["text"]
        up = re.search(r"function\s+up\s*\(", text)
        if not up:
            continue
        part = LINE_COMMENT.sub("", BLOCK_COMMENT.sub("", braced(text, up.end())))
        props = {(m.group(1) or m.group(2)): m.group(3) for m in PROP.finditer(text)}
        locals_ = {m.group(1): m.group(2) for m in LOCAL.finditer(part)}

        def name_at(pos):
            m = NAME_ARG.match(part, pos)
            if not m:
                return None, pos
            if not re.match(r"\s*[,)]", part[m.end():]):  # $tableNames['x'], 'a' . 'b' — not a plain name
                return None, m.end()
            return (m.group(2) or props.get(m.group(3) or m.group(4) or "") or locals_.get(m.group(5) or "")), m.end()

        for m in SCHEMA.finditer(part):
            op = m.group(1)
            name, end = name_at(m.end())
            if not name:
                continue
            if op in ("drop", "dropIfExists"):
                tables.pop(name, None)
                continue
            if op == "rename":
                new, _ = name_at(re.match(r"\s*,\s*", part[end:]).end() + end if re.match(r"\s*,", part[end:]) else end)
                if new and name in tables:
                    tables[new] = {**tables.pop(name), "name": new, "file": f}
                continue
            t = tables.setdefault(name, {"name": name, "columns": [], "file": f})
            t["file"] = f
            if op == "dropColumns":
                drop = set(STR.findall(part[end:part.find(")", end) if not re.match(r"\s*,\s*\[", part[end:])
                                             else part.find("]", end)]))
                t["columns"] = [c for c in t["columns"] if c not in drop]
                continue
            fn = re.compile(r"\b(function|fn)\s*\([^)]*?\$(\w+)\s*\)\s*(?::\s*[\w\\?]+\s*)?(=>)?").search(part, end)
            if not fn or (nxt := SCHEMA.search(part, end)) and nxt.start() < fn.start():
                continue
            closure = part[fn.end():part.find(";", fn.end())] if fn.group(3) else braced(part, fn.end())
            for kind, names in column_ops(closure, fn.group(2)):
                if kind == "add":
                    t["columns"] += [c for c in names if c and c not in t["columns"]]
                elif kind == "drop":
                    t["columns"] = [c for c in t["columns"] if c not in names]
                else:
                    t["columns"] = [names[1] if c == names[0] else c for c in t["columns"]]
    return list(tables.values())


ENV_READ = re.compile(r"(?<![\w>:$])\\?env\(\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]")  # env(…), \\env(…); not ->env, ::env


def env_reads(files: dict) -> list[dict]:
    """[{"name", "file"}] — variables read by `env('NAME')` (Laravel helper) with a literal name, the first file in path order;
    tests are skipped (a test's own variables are not the service's environment)."""
    out = {}
    for f in sorted(files):
        i = files[f]
        if "text" not in i or f.startswith("tests/") or "/tests/" in "/" + f:
            continue
        for m in ENV_READ.finditer(i["text"]):
            out.setdefault(m.group(1), {"name": m.group(1), "file": f})
    return sorted(out.values(), key=lambda e: e["name"])


VERB = r"(get|post|put|patch|delete)"
CLIENT = re.compile(rf"->{VERB}(?:Json|JSON)?\(\s*(['\"])(/[^'\"]*)\2", re.I)  # $this->client->getJson("/p/{$id}")
CONFIG_URL = re.compile(rf"(?:->|::){VERB}\(\s*config\(\s*{Q}([\w.-]+){Q}\s*\)\s*\.\s*(['\"])(/[^'\"]*)\3", re.I)  # Http::get(config('k').'/p')
BASE_URL = re.compile(rf"baseUrl\(\s*config\(\s*{Q}([\w.-]+){Q}")
CONFIG_TOKEN = re.compile(rf"{Q}(\w+){Q}\s*=>\s*(?:(\[)|env\(\s*{Q}(\w+){Q})|(\[)|(\])")
CONFIG_KEY = re.compile(rf"{Q}([a-z_][\w-]*\.[\w.-]+){Q}")
ENV_NAME = re.compile(rf"env\(\s*{Q}(\w+){Q}")
ADDRESS = re.compile(r"url|uri|host|addr|endpoint", re.I)
CLIENT_RECV = re.compile(r"client|http|api|rest|gateway|guzzle|repo", re.I)


def config_envs(files: dict) -> dict:
    """`services.cityparking.base_url` → `CITYPARKING_BASE_URL`: `'key' => env('NAME')` in `config/*.php`, nested arrays
    walked by brackets."""
    out = {}
    for f, i in files.items():
        if not re.fullmatch(r"config/[\w-]+\.php", f) or "text" not in i:
            continue
        stack = [Path(f).stem]
        for m in CONFIG_TOKEN.finditer(i["text"]):
            key, opened, env, bare, closed = m.groups()
            if key and opened:
                stack.append(key)
            elif key and env:
                out[".".join(s for s in stack + [key] if s)] = env
            elif bare:
                stack.append("")
            elif closed and len(stack) > 1:
                stack.pop()
    return out


def interpolate(path: str) -> str:
    return re.sub(r"\{\$[^}]*\}|\$\w+(?:->\w+)*", "{}", path).split("?", 1)[0]


def concat_tail(text: str, pos: int) -> str:
    """The rest of a concatenation after a path literal ending at `pos`: `'/p/' . $id . '/q'` → `{}/q` (literals as is,
    a value — `{}`)."""
    out = ""
    while True:
        m = re.match(r"\s*\.(?![.=])\s*", text[pos:])
        if not m:
            return out
        pos += m.end()
        lit = re.match(r"(['\"])((?:[^'\"\\]|\\.)*)\1", text[pos:])
        if lit:
            out += lit.group(2)
            pos += lit.end()
            continue
        depth, i = 0, pos
        while i < len(text) and (depth or text[i] not in ".,);"):
            depth += text[i] in "(["
            depth -= text[i] in ")]"
            i += 1
        if i == pos:
            return out
        out += "{}"
        pos = i


def http_client(text: str, at: int) -> bool:
    """A `->get(` at `at` is an HTTP call: the statement has `Http::`, or the receiver is named like a client
    (`$this->client->getJson`); `$request->get`, `Storage::disk()->get` — not."""
    stmt = text[text.rfind(";", 0, at) + 1:at]
    recv = re.search(r"(\w+)\s*$", stmt)
    return "Http::" in stmt or bool(recv and CLIENT_RECV.search(recv.group(1)))


def windows(f: str, i: dict, files: dict) -> list[str]:
    """Text within 15 lines of `<Class>::class` or `new <Class>(` of the class of `f` in other files — a service
    provider's binding, where its client is built."""
    cls = i["decl"].group(2) if "decl" in i else None
    out = []
    for g, j in files.items() if cls else ():
        if g == f or "text" not in j or cls not in j["text"]:
            continue
        lines = j["text"].split("\n")
        for n, line in enumerate(lines):
            if re.search(rf"\b{re.escape(cls)}::class\b|\bnew\s+{re.escape(cls)}\(", line):
                out.append("\n".join(lines[max(0, n - 15):n + 16]))
    return out


def window_envs(texts: list[str], envs: dict) -> list[str]:
    """Env variables named in the texts: config keys → `env()` in `config/*.php` and `env('NAME')`."""
    return [envs[k] for w in texts for k in CONFIG_KEY.findall(w) if k in envs] + [x for w in texts for x in ENV_NAME.findall(w)]


def call_bases(f: str, i: dict, files: dict, envs: dict) -> list[str]:
    """Env variables with the address the client class of `f` is built with (`windows`); address-like only."""
    return sorted({x for x in window_envs(windows(f, i, files), envs) if ADDRESS.search(x)})


# an address built in code: `$host . self::PATH`, `"{$this->baseUrl}/p"`, `sprintf('%s/p', $host)`, a local `$url`; the
# address part — `config('k')`, `env('X')`, a static helper returning one (`Helper::serviceUrl()`), a property or a local
# assigned from them (two steps at most)
ARG_VERB = re.compile(rf"->{VERB}(?:Json|JSON)?\(\s*(?!['\"]/|\))", re.I)
THIS_VERB = re.compile(rf"\$this\s*->\s*{VERB}(?:Json|JSON)?\(\s*", re.I)
THIS_REQUEST = re.compile(r"\$this\s*->\s*(?:request|send)\(\s*[\w\\]+::(GET|POST|PUT|PATCH|DELETE)\b\s*,\s*")
HELPER = re.compile(rf"static\s+function\s+(\w+)\s*\([^)]*\)[^{{;]*\{{\s*return\s+(?:\(\w+\)\s*)?(?:\w*trim\(\s*)?"
                    rf"((?:config|env)\(\s*{Q}[\w.-]+{Q})")
RETURNS = re.compile(r"function\s+(\w+)\s*\(\s*\)\s*:\s*\??string\s*\{")
SCHEME = re.compile(r"^(?:https?:)?//[^/]*")
DEPTH = 2


def helpers(files: dict) -> dict:
    """`Class::method` → the `config(…)`/`env(…)` its static method returns (a project config helper)."""
    out = {}
    for i in files.values():
        if "decl" in i:
            for m in HELPER.finditer(i["text"]):
                out[f"{i['decl'].group(2)}::{m.group(1)}"] = m.group(2)
    return out


def first_arg(text: str, pos: int) -> str:
    """The argument starting at `pos` — up to a top-level comma or the closing bracket (quotes and brackets kept)."""
    return text[pos:arg_end(text, pos)].strip()


def arg_end(text: str, pos: int) -> int:
    """The end of the argument starting at `pos` (`first_arg`); 400 characters at most."""
    depth, quote, k = 0, "", pos
    while k < len(text) and k - pos < 400:
        ch = text[k]
        if quote:
            quote = "" if ch == quote and text[k - 1] != "\\" else quote
        elif ch in "'\"":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if not depth:
                break
            depth -= 1
        elif ch == "," and not depth:
            break
        k += 1
    return k


def concat_tokens(expr: str) -> list[str]:
    """`a . 'b' . f(c, d)` → [`a`, `'b'`, `f(c, d)`]: split by a top-level concatenation dot."""
    out, depth, quote, start = [], 0, "", 0
    for k, ch in enumerate(expr):
        if quote:
            quote = "" if ch == quote and expr[k - 1] != "\\" else quote
        elif ch in "'\"":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "." and not depth and not re.match(r"\.[.=]|\d", expr[k + 1:k + 3]) and (k == 0 or expr[k - 1] != "."):
            out.append(expr[start:k].strip())
            start = k + 1
    return [x for x in out + [expr[start:].strip()] if x]


def assigned(text: str, var: str, before: int) -> tuple[str, int] | None:
    """The last `$var = <expr>;` (or `$this->var = …`) before `before` — (expr, its position); a property — anywhere."""
    rx = rf"\$this\s*->\s*{re.escape(var[7:])}\s*=(?!=)\s*([^;]+);" if var.startswith("$this->") else \
        rf"\${re.escape(var[1:])}\s*=(?!=)\s*([^;]+);"
    hits = [m for m in re.finditer(rx, text) if var.startswith("$this->") or m.start() < before]
    return (hits[-1].group(1).strip(), hits[-1].start()) if hits else None


def url_parts(expr: str, ctx: dict, at: int, depth: int = 0) -> list[tuple[str, str]]:
    """An address expression → [("lit", text) | ("expr", code)]: literals and constants as text, interpolation and
    `sprintf` placeholders split, `rtrim`/`trim` unwrapped, a variable — its assignment (DEPTH steps)."""
    out = []
    for tok in concat_tokens(expr):
        tok = re.sub(r"^\((?:string)\)\s*", "", tok)
        m = re.fullmatch(r"\\?(?:rtrim|ltrim|trim|strval)\((.*)\)", tok, re.S)
        if m:
            out += url_parts(first_arg(m.group(1), 0), ctx, at, depth)
            continue
        m = re.fullmatch(r"\\?sprintf\((.*)\)", tok, re.S)
        if m and re.match(r"\s*['\"]", m.group(1)):
            args, k, body = [], 0, m.group(1)
            while k < len(body):
                end = arg_end(body, k)
                args.append(body[k:end].strip())
                k = end + 1
            fmt, rest = args[0][1:-1], args[1:]
            for n, piece in enumerate(re.split(r"%[sd]", fmt)):
                if n:
                    out += url_parts(rest[n - 1], ctx, at, depth) if n - 1 < len(rest) else [("expr", "?")]
                if piece:
                    out.append(("lit", piece))
            continue
        if re.fullmatch(r"'[^']*'", tok):
            out.append(("lit", tok[1:-1]))
            continue
        if re.fullmatch(r'"[^"]*"', tok):
            for n, piece in enumerate(re.split(r"(\{\$[^}]*\}|\$\w+(?:->\w+)*)", tok[1:-1])):
                if n % 2:
                    out += url_parts(piece.strip("{}"), ctx, at, depth)
                elif piece:
                    out.append(("lit", piece))
            continue
        m = re.fullmatch(r"(?:self|static|\\?[\w\\]+)::([A-Z_][A-Z0-9_]*)", tok)
        if m and (ctx["consts"].get(tok.split("\\")[-1]) or ctx["consts"].get(m.group(1))) is not None:
            out.append(("lit", ctx["consts"].get(tok.split("\\")[-1]) or ctx["consts"][m.group(1)]))
            continue
        if re.fullmatch(r"\$(?:this\s*->\s*)?\w+", tok) and depth < DEPTH:
            a = assigned(ctx["text"], re.sub(r"\s", "", tok), at)
            if a:
                out += url_parts(a[0], ctx, a[1], depth + 1)
                continue
        out.append(("expr", tok))
    return out


def addr_env(parts: list[tuple[str, str]], ctx: dict) -> str | None:
    """The env variable of an address made of `parts` (exprs): `config('k')`, `env('X')`, a config helper."""
    for kind, code in parts:
        if kind != "expr":
            continue
        h = re.fullmatch(r"\\?(?:[\w\\]+\\)?(\w+::\w+)\(\s*\)", code)
        v = value_env(ctx["helpers"].get(h.group(1), "") if h else code, ctx["envs"])
        if v:
            return v
    return None


def split_url(expr: str, ctx: dict, at: int) -> tuple[str, str | None] | None:
    """(path, env of the address) of a URL expression; no path literal — None. An absolute literal (`http://…`) — the
    host dropped, no env."""
    parts = url_parts(expr, ctx, at)
    for n, (kind, code) in enumerate(parts):
        if kind != "lit" or not re.match(r"/|(?:https?:)?//", code):
            continue
        env, rest = addr_env(parts[:n], ctx), parts[n:]
        if SCHEME.match(code):
            env, tail = None, SCHEME.sub("", code)
            k = 1
            while not tail.startswith("/") and k < len(rest):  # `"http://{$ip}/p"` — the host is an expression
                tail = rest[k][1] if rest[k][0] == "lit" else ""
                k += 1
            if not tail.startswith("/"):
                return None
            rest = [("lit", tail[tail.find("/"):])] + rest[k:]
        path = "".join(c if k == "lit" else "{}" for k, c in rest)
        return interpolate(path), env
    return None


def http_chain(f: str, i: dict, files: dict, by_fq: dict, by_short: dict) -> list[str]:
    """Files of the class of `f` and its project ancestors when one of its ancestors is an HTTP client base (the name —
    client/http/api/rest/gateway/guzzle: a wrapper `extends HttpClientBase`); else []."""
    chain, cur = [f], i
    for _ in range(3):
        m = re.search(r"\bextends\s+([\w\\]+)", cur["decl"].group(3)) if "decl" in cur else None
        if not m:
            return []
        name = m.group(1)
        if re.search(r"client|http|api|rest|gateway|guzzle", php.short(name), re.I):
            return chain
        fq = name.lstrip("\\") if "\\" in name else cur["uses"].get(name, f"{cur['ns']}\\{name}".lstrip("\\"))
        g = by_fq.get(fq) or by_short.get(php.short(name))
        if not g or g in chain or "text" not in files[g]:
            return []
        chain.append(g)
        cur = files[g]
    return []


def base_methods(chain: list[str], files: dict, ctx: dict) -> tuple[str, str | None]:
    """(path prefix, env of the host) of an HTTP client wrapper: its address-named methods (`url|uri|host|endpoint|path|
    prefix`) returning a literal path (the prefix) or an address (the env); the class first, then its ancestors."""
    prefix, env = None, None
    for g in chain:
        text = files[g]["text"]
        for m in RETURNS.finditer(text):
            if not re.search(r"url|uri|host|addr|endpoint|path|prefix", m.group(1), re.I):
                continue
            body = braced(text, m.end() - 1)
            ret = list(re.finditer(r"\breturn\s+([^;]+);", body))
            if not ret:
                continue
            # a local of the body resolved in the body, a property — in the class
            parts = url_parts(ret[-1].group(1), {**ctx, "text": body + "\n" + text}, ret[-1].start())
            if prefix is None and len(parts) == 1 and parts[0][0] == "lit" and parts[0][1].startswith("/"):
                prefix = parts[0][1].rstrip("/")
            elif env is None:
                env = addr_env(parts, {**ctx, "text": text})
    return prefix or "", env


FACTORY = re.compile(r"\$this\s*->\s*(\w+)\s*->\s*(\w+)\s*\((.*)\)\s*$", re.S)
PREFIX_PARAM = re.compile(r"prefix|path|base", re.I)


def factory_prefix(text: str, at: int, i: dict, files: dict, by_fq: dict, ctx: dict) -> str:
    """The path prefix of a client a local is made with: `$repo = $this->factory->make($host, self::BASE)` before `at`,
    the factory method of the property's project class or interface has a prefix/path/base-named parameter — the
    argument passed (a literal or a constant starting with `/`), else its literal default (`string $baseUrl = '/v1'`);
    else ""."""
    recv = re.search(r"(?<![>\w])\$(\w+)\s*$", text[text.rfind(";", 0, at) + 1:at])
    if not recv or recv.group(1) == "this":
        return ""
    got = assigned(text, "$" + recv.group(1), at)
    m = FACTORY.fullmatch(got[0]) if got else None
    if not m:
        return ""
    t = re.search(rf"(?<![\w$>])([A-Z\\][\w\\]*)\s+\${m.group(1)}\b", text)
    cls = t.group(1) if t else ""
    fq = cls.lstrip("\\") if "\\" in cls else i["uses"].get(cls, f"{i['ns']}\\{cls}".lstrip("\\"))
    decl = files.get(by_fq.get(fq, ""), {}).get("text", "")
    sig = re.search(rf"function\s+{m.group(2)}\s*\(", decl)
    if not sig:
        return ""
    params, k, body = [], sig.end(), decl
    while k < len(body) and body[k - 1] != ")":
        end = arg_end(body, k)
        params.append(body[k:end].strip())
        k = end + 1
    args, k, call = [], 0, m.group(3)
    while k < len(call):
        end = arg_end(call, k)
        args.append(call[k:end].strip())
        k = end + 1
    for n, prm in enumerate(params):
        pm = re.search(r"\$(\w+)\s*(?:=\s*(['\"])(/[^'\"]*)\2)?", prm)
        if not pm or not PREFIX_PARAM.search(pm.group(1)):
            continue
        if n < len(args) and args[n]:
            parts = url_parts(args[n], ctx, at)
            value = parts[0][1] if len(parts) == 1 and parts[0][0] == "lit" else ""
        else:
            value = pm.group(3) or ""
        if value.startswith("/"):
            return value.rstrip("/")
    return ""


# Http facade methods that build a request without hidden headers; another `Http::x` — a macro or a hook: not read
HTTP_PLAIN = {"get", "post", "put", "patch", "delete", "head", "send", "baseUrl", "acceptJson", "asJson", "asForm", "accept",
              "contentType", "timeout", "connectTimeout", "retry", "withOptions", "withUrlParameters", "withUserAgent",
              "withoutVerifying", "withBody", "attach", "asMultipart", "maxRedirects", "withoutRedirecting", "throw",
              "throwIf", "withToken", "withBasicAuth", "withDigestAuth", "withHeaders", "withHeader", "replaceHeaders",
              "withQueryParameters", "pool", "async", "sink", "fake", "withCookies"}
CRED_CALL = re.compile(r"(?:->|::)\s*with(Token|BasicAuth|DigestAuth)\s*\(")
CRED_ARRAY = re.compile(rf"(?:(?:->|::)\s*(withHeaders|replaceHeaders|withQueryParameters)\s*\(|{Q}(headers|query){Q}\s*=>|"
                        r"RequestOptions::(HEADERS|QUERY)\s*=>)\s*")
AUTH_OPTION = re.compile(rf"(?:{Q}auth{Q}|RequestOptions::AUTH)\s*=>")  # Guzzle `'auth' => [user, password]`
PAIR = re.compile(rf"{Q}([\w.-]+){Q}\s*=>\s*([^,\]]+)|([\w\\]+::\w+(?:->value)?)\s*=>\s*([^,\]]+)")
ONE_HEADER = re.compile(rf"(?:->|::)\s*withHeader\(\s*{Q}([\w-]+){Q}\s*,\s*([^)]*)\)")
HIDDEN = re.compile(r"HandlerStack|->\s*push\s*\(|withMiddleware\s*\(|withRequestMiddleware\s*\(|beforeSending\s*\(|"
                    r"withOptions\s*\(\s*[^\[\s)]|withCookies\s*\(")
CONST_DEF = re.compile(rf"\b(?:const|case)\s+(?:\w+\s+)?(\w+)\s*=\s*{Q}([^'\"]+){Q}")


def constants(files: dict) -> dict:
    """String constants and backed enum cases of the project: `Class::NAME` and `NAME` → value (`self::AUTH_HEADER`,
    `HeaderEnum::REQUEST_ID->value`); a credential value wins a name clash."""
    out = {}
    for i in files.values():
        if "text" not in i:
            continue
        cls = i["decl"].group(2) if "decl" in i else ""
        for m in CONST_DEF.finditer(i["text"]):
            for k in (f"{cls}::{m.group(1)}", m.group(1)):
                if k not in out or names.cred_name(m.group(2)):
                    out[k] = m.group(2)
    return out


def bracket(text: str, pos: int) -> str:
    """Body of the `[…]` or `(…)` opened at pos (by brackets)."""
    depth = 0
    for k in range(pos, len(text)):
        depth += text[k] in "[("
        depth -= text[k] in "])"
        if depth == 0:
            return text[pos + 1:k]
    return text[pos + 1:]


def value_env(expr: str, envs: dict) -> str | None:
    """The env variable of a value: `config('k')` → `env()` of the key, `env('NAME')`; else None."""
    c = re.search(rf"config\(\s*{Q}([\w.-]+){Q}", expr)
    e = ENV_NAME.search(expr)
    return envs.get(c.group(1)) if c else e.group(1) if e else None


def cred_marks(text: str, envs: dict, consts: dict | None = None) -> tuple[list[dict], bool]:
    """Credentials a request built in the text sends (`withToken`, `withBasicAuth`, `withHeaders([...])`, Guzzle
    `'headers' => [...]`, `RequestOptions::HEADERS`, `'auth' =>`, query parameters; a key — a literal or a project
    constant, `consts`) and whether something is not read to the end (opaque): an array from a variable, a key from a
    variable or an unknown constant, a Guzzle handler stack, a request hook, a credential word (`auth.CRED_WORD`)
    outside what was recognized (comments skipped)."""
    text = LINE_COMMENT.sub("", BLOCK_COMMENT.sub("", text))
    consts = consts or {}
    out, opaque, spans = [], bool(HIDDEN.search(text)), []

    def add(kind, name, value, span):
        out.append({"kind": kind, "header": name, "env": value_env(value, envs)})
        spans.append(span)

    for m in CRED_CALL.finditer(text):
        arg = bracket(text, m.end() - 1)
        add("bearer" if m.group(1) == "Token" else "basic", "Authorization", arg, (m.start(), m.end() + len(arg) + 1))
    for m in AUTH_OPTION.finditer(text):
        add("basic", "Authorization", text[m.end():m.end() + 120].split("]")[0], (m.start(), m.end()))
    for m in CRED_ARRAY.finditer(text):
        query = (m.group(1) or m.group(2) or m.group(3)).lower() in ("withqueryparameters", "query")
        if text[m.end():m.end() + 1] != "[":
            opaque = True
            continue
        body = bracket(text, m.end())
        spans.append((m.start(), m.end() + len(body) + 2))
        opaque |= bool(re.search(r"\$\w+\s*=>|\.\.\.\s*\$", body))
        for k in PAIR.finditer(body):
            name, value = (k.group(1), k.group(2)) if k.group(1) else (k.group(3), k.group(4))
            if k.group(3):
                ref = re.sub(r"->value$", "", k.group(3)).lstrip("\\")
                short = ref.rsplit("\\", 1)[-1]
                const = consts.get(short) or consts.get(short.split("::")[-1]) if not short.startswith(("self::", "static::")) \
                    else consts.get(short.split("::")[-1])
                if const is None:
                    opaque = True
                    continue
                name = const
            if names.cred_name(name):
                out.append({"kind": "query" if query else names.cred_kind(name, value), "header": name,
                            "env": value_env(value, envs)})
    for m in ONE_HEADER.finditer(text):
        if names.cred_name(m.group(1)):
            add(names.cred_kind(m.group(1), m.group(2)), m.group(1), m.group(2), (m.start(), m.end()))
    lines = [(text.rfind("\n", 0, a) + 1, (text.find("\n", b) + 1 or len(text) + 1) - 1) for a, b in spans]
    opaque |= names.residue(text, lines)
    return out, opaque


def unique(items: list[dict]) -> list[dict]:
    return [x for n, x in enumerate(items) if x not in items[:n]]


def client_cred(f: str, i: dict, recv: str, files: dict, envs: dict, by_fq: dict, consts: dict) -> list[dict] | None:
    """`cred` of a client wrapper call `$this-><recv>->getJson(…)`: the client property's class — Laravel's Http factory
    (requests built in the file itself), a project class (its file) or Guzzle (headers set where it is bound) — and the
    class's binding (`windows`); a credential env there without a header read — `header: null`. Not found — None."""
    t = re.search(rf"(?<![\w$>])([A-Z\\][\w\\]*)\s+\${recv}\b", i["text"])  # `HttpClient $client` (property, promoted)
    cls = t.group(1) if t else ""
    fq = cls.lstrip("\\") if "\\" in cls else i["uses"].get(cls, f"{i['ns']}\\{cls}".lstrip("\\"))
    near = windows(f, i, files)
    if fq.startswith("Illuminate\\Http\\Client\\") or cls in ("Factory", "PendingRequest"):
        texts = [i["text"]]
    elif fq in by_fq and "text" in files.get(by_fq[fq], {}):
        texts = [i["text"], files[by_fq[fq]]["text"]]
    elif fq.startswith("GuzzleHttp\\") and near:
        texts = [i["text"]]
    else:
        return None
    marks, opaque = cred_marks("\n".join(texts + near), envs, consts)
    secret = sorted({x for x in window_envs(near, envs) if names.CRED_ENV.search(x)})
    for c in marks:
        if not c["env"] and len(secret) == 1:
            c["env"] = secret[0]
    if not marks and secret:
        marks = [{"kind": "header", "header": None, "env": x} for x in secret]
    return None if opaque and not marks else unique(marks)


def facade_cred(stmt: str, envs: dict, hooked: bool, consts: dict) -> list[dict] | None:
    """`cred` of an `Http::…` statement: the whole request is built in it; a macro or a global hook — None unless
    credentials are seen."""
    marks, opaque = cred_marks(stmt, envs, consts)
    opaque |= hooked or any(m not in HTTP_PLAIN for m in re.findall(r"Http::\s*(\w+)", stmt))
    return unique(marks) if marks or not opaque else None


def calls(files: dict) -> list[dict]:
    """[{"base", "method", "path", "file", "line", "cred"}] — outbound HTTP calls outside route files: a client wrapper
    `->getJson('/p/{$id}')`, `Http::get(config('k') . '/p')`, `Http::baseUrl(config('k'))->get('/p')`; `base` — the env
    variable of the address (the config key in the call, else `call_bases`), several — `bases`; `cred` — credentials sent
    (`facade_cred`, `client_cred`; not determined — no field); tests skipped."""
    envs, out = config_envs(files), []
    by_fq = {i["fq"]: f for f, i in files.items() if "fq" in i}
    hooked = any(re.search(r"Http::\s*global\w*\(", i.get("text", "")) for i in files.values())
    consts = constants(files)
    by_short = {}
    for f, i in files.items():
        if "decl" in i:
            by_short.setdefault(i["decl"].group(2), f)
    ctx0 = {"envs": envs, "consts": consts, "helpers": helpers(files)}
    for f in sorted(files):
        i = files[f]
        if "text" not in i or f.startswith(("tests/", "config/")) or "/tests/" in "/" + f or "/routes/" in "/" + f \
                or Path(f).name == "routes.php":
            continue
        text, found = i["text"], []
        ctx = {**ctx0, "text": text}

        def statement(at):
            stop = text.find(";", at)
            return text[text.rfind(";", 0, at) + 1:stop if stop >= 0 else len(text)]

        for m in CONFIG_URL.finditer(text):
            found.append(({"method": m.group(1).upper(), "path": interpolate(m.group(4) + concat_tail(text, m.end())), "file": f,
                           "line": text.count("\n", 0, m.start()) + 1}, envs.get(m.group(2)), statement(m.start())))
        for m in CLIENT.finditer(text):
            if not http_client(text, m.start()):
                continue
            stmt = text[text.rfind(";", 0, m.start()) + 1:m.start()]
            b = BASE_URL.search(stmt)
            found.append(({"method": m.group(1).upper(), "path": factory_prefix(text, m.start(), i, files, by_fq, ctx)
                           + interpolate(m.group(3) + concat_tail(text, m.end())), "file": f,
                           "line": text.count("\n", 0, m.start()) + 1}, envs.get(b.group(1)) if b else None, statement(m.start())))
        for m in ARG_VERB.finditer(text):  # an address built in code: `$this->client->get($host . self::PATH)`
            if not http_client(text, m.start()):
                continue
            got = split_url(first_arg(text, m.end()), ctx, m.start())
            if got:
                stmt = text[text.rfind(";", 0, m.start()) + 1:m.start()]
                b = BASE_URL.search(stmt)
                own = "" if got[1] or SCHEME.match(first_arg(text, m.end()).strip("'\"")) else \
                    factory_prefix(text, m.start(), i, files, by_fq, ctx)
                found.append(({"method": m.group(1).upper(), "path": own + got[0], "file": f,
                               "line": text.count("\n", 0, m.start()) + 1}, got[1] or (envs.get(b.group(1)) if b else None),
                              statement(m.start())))
        chain = http_chain(f, i, files, by_fq, by_short) if "decl" in i else []
        if chain:  # a client wrapper class: `$this->get('/p')`, `$this->request(Verb::POST, self::PATH)`
            prefix, host = base_methods(chain, files, ctx0)
            marks, _ = cred_marks("\n".join(files[g]["text"] for g in chain), envs, consts)
            for rx in (THIS_VERB, THIS_REQUEST):
                for m in rx.finditer(text):
                    got = split_url(first_arg(text, m.end()), ctx, m.start())
                    if not got:
                        continue
                    path = got[0] if got[1] or SCHEME.match(first_arg(text, m.end()).strip("'\"")) else prefix + got[0]
                    found.append(({"method": m.group(1).upper(), "path": path, "file": f,
                                   "line": text.count("\n", 0, m.start()) + 1}, got[1] or host,
                                  ("wrapper", unique(marks) if marks else None)))
        if not found:
            continue
        bases, clients = None, {}
        for c, own, stmt in found:
            if own:
                c["base"] = own
            else:
                bases = call_bases(f, i, files, envs) if bases is None else bases
                if len(bases) == 1:
                    c["base"] = bases[0]
                elif bases:
                    c["bases"] = bases
            if isinstance(stmt, tuple):  # a wrapper's own call: credentials seen in its classes, else not determined
                cred = stmt[1]
            elif "Http::" in stmt:
                cred = facade_cred(stmt, envs, hooked, consts)
            else:
                r = re.search(r"\$(?:this\s*->\s*)?(\w+)\s*->\s*(?:get|post|put|patch|delete)\w*\s*\(", stmt, re.I)
                name = r.group(1) if r else ""
                if name not in clients:
                    clients[name] = client_cred(f, i, name, files, envs, by_fq, consts) if name else None
                cred = clients[name]
            if cred is not None:
                c["cred"] = cred
            out.append(c)
    return out


MODEL_LISTS = re.compile(r"\$(fillable|guarded|hidden|visible|casts|appends)\s*=\s*\[")
LIST_NAME = re.compile(r"(['\"])([\w.*-]+)\1\s*(?:,|\]|$)")
RULES = re.compile(r"function\s+(?:rules|casts)\s*\([^)]*\)[^{]*\{")
RULE_KEY = re.compile(r"(['\"])([\w.*-]+)\1\s*=>")


def model_fields(files: dict) -> list[dict]:
    """Field names Laravel keeps outside properties: a model's `$fillable`, `$hidden`… entries, the keys of `$casts` (or
    `casts()`) and of a request's `rules()` array (`items.*.phone` — `phone`), each with its line."""
    out = []
    for f, i in files.items():
        if "decl" not in i:
            continue
        text, cls = i["text"], i["decl"].group(2)
        spans = [(m.end() - 1, RULE_KEY if m.group(1) == "casts" else LIST_NAME) for m in MODEL_LISTS.finditer(text)]
        for m in RULES.finditer(text):
            ret = text.find("return", m.end())
            arr = text.find("[", ret) if ret >= 0 else -1
            if arr >= 0 and text.count("}", m.end(), arr) == 0:
                spans.append((arr, RULE_KEY))
        for start, rx in spans:
            body = bracket(text, start)
            for k in rx.finditer(body):
                name = k.group(2).split(".")[-1]
                if name and name != "*":
                    out.append({"file": f, "type": cls, "name": name,
                                "line": text[:start + 1 + k.start(2)].count("\n") + 1})
    return out


def main():
    root = Path(sys.argv[1]).resolve()
    files = php.parse(root)
    by_fq = {i["fq"]: f for f, i in files.items() if "fq" in i}
    bases = file_prefixes(files)
    guard = RouteAuth(root, files, by_fq)
    entries, tables = [], {}
    for f, i in files.items():
        if "text" not in i:
            continue
        if Path(f).name == "routes.php" or f.startswith("routes/"):
            base = next((p for k, p in sorted(bases.items(), key=lambda x: -len(x[0])) if f == k or f.endswith("/" + k)),
                        "api" if f == "routes/api.php" else "")
            entries += routes(f, i, by_fq, base, guard)
        if "decl" not in i:
            continue
        head = i["decl"].group(3)
        sig = SIGNATURE.search(i["text"])
        if sig and re.search(r"\bextends\b", head):
            entries.append({"kind": "console", "name": sig.group(1), "file": f})
        if re.search(r"\bShouldQueue\b", head):
            entries.append({"kind": "job", "name": i["decl"].group(2), "file": f})
        t = TABLE.search(i["text"])
        if t and re.search(r"\bextends\b", head):
            tables[t.group(1).rsplit(".", 1)[-1]] = f
    for f, i in files.items():
        if "/database/migrations/" not in "/" + f or "text" not in i:
            continue
        named = re.findall(r"'(?:\w+\.)?(\w+)'", i["text"])
        stem = Path(f).stem
        hit = next((tables[n] for n in named if n in tables), None) or next(
            (tables[t] for t in sorted(tables, key=len, reverse=True) if re.search(rf"(?:^|_){t}(?:_|$)", stem)), None)
        entries.append({"kind": "migration", "name": stem, "file": hit or f})
    print(json.dumps({"entries": entries, "layout": LAYOUT, "inputs": [".php"], "main_layer": "domain",
                      "tables": schema_tables(files), "env": env_reads(files), "calls": calls(files),
                      "fields": model_fields(files)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
