#!/usr/bin/env python3
"""FastAPI part of the project map — `map.build` slot (schema — core `tools/map/README.md`), stdlib `ast` only, no imports
of the project.

  map.py <project>   stdout — part JSON:
    units   — every `.py` file (not `.venv`, caches, builds, task folders): module docstring, classes (`Protocol` —
              interface, `Enum` — enum, else class; public methods; bases), public functions, project imports (a file or
              a package folder, absolute and relative imports, `src/` layout);
    layout  — `structure.md#paths`: `domains/<context>/<module>/` (domain), `infrastructure/postgres/<context>/<module>/`,
              `entrypoints/<audience>/http/<context>/<module>/` (join), `workflows/<name>_workflow.py`;
    entries — FastAPI routes: `@<router>.<verb>(path)` / `api_route` on an `APIRouter(prefix=...)` or `FastAPI()` variable
              (module level or inside a function; not in test files); the full path — the prefixes of `include_router(child, prefix=...)`
              chains up to the app, a router imported from another file followed by the import; a router included
              nowhere — its own prefix and a note; `auth` — dependency names of the route, its routers and includes
              (`dependencies=[Depends(x)]` or a module-level `x = Depends(...)` listed by name, parameters `Depends(x)`/`Security(x)` and `Annotated[..., Depends(x)]`
              aliases of the project) and app middleware (`add_middleware(X)`) classified by `tools/map/auth.py`;
              `[]` only when the chain reaches the app and every name is known not to protect; else no field;
    tables  — ORM classes with `__tablename__`: columns — `Mapped[...]` attributes (the name of `mapped_column("col")`
              first), Alembic `op.create_table("t", sa.Column("c"))` for tables without a model;
    env     — `BaseSettings` fields (`env_prefix` of `model_config` or `class Config`, upper case), `os.environ["X"]`,
              `os.getenv("X")`, `os.environ.get("X")` with a literal name; names only;
    calls   — outbound HTTP in files importing `httpx`: `<client>.<verb>("/p" | f"/p/{x}")` on a receiver named
              client/http/api; the path — literal parts joined, a value `{}`; no `base`/`cred` (not determined);
    fields  — annotated attributes of classes (dataclass, Pydantic, ORM) with the line; aliases — `Field(alias=...)`,
              `mapped_column("col")`.
Not recognized (grep them): a loop over a list variable (a literal list or tuple in the `for` — recognized), routers returned by a factory of another file, `add_api_route`, paths from
variables, a prefix from settings.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "map"))
import auth as names  # noqa: E402  — protecting and credential names, one list for every stack
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "modules"))
from workdir import task_prefixes  # noqa: E402  — task folders, new and old layout

SKIP = {".venv", "venv", ".tox", ".nox", "node_modules", "build", "dist", "site-packages", "__pycache__", ".jdi", ".git",
        ".mypy_cache", ".ruff_cache", ".pytest_cache", ".claude", ".opencode"}
VERBS = ("get", "post", "put", "patch", "delete", "head", "options")
CLIENT = re.compile(r"(?i)client|http|api|session")
TEST = re.compile(r"(^|/)tests?/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$")  # routes built by a test are no entries
LAYOUT = [
    {"match": r"^(?:src/)?\w+/domains/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "domain"},
    {"match": r"^(?:src/)?\w+/(?P<domain>workflows)/(?P<module>\w+?)_workflow\.py$", "layer": "workflow"},
    {"match": r"^(?:src/)?\w+/infrastructure/postgres/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "infrastructure", "join": True},
    {"match": r"^(?:src/)?\w+/entrypoints/\w+/http/(?P<domain>\w+)/(?P<module>\w+)/", "layer": "entrypoint", "join": True},
]


def py_files(root: Path) -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=root, capture_output=True,
                             text=True, check=True).stdout.split("\0")
    except (OSError, subprocess.CalledProcessError):
        out = [p.relative_to(root).as_posix() for p in root.rglob("*.py")]
    return sorted(f for f in out if f.endswith(".py") and not SKIP & set(f.split("/")[:-1])
                  and not f.startswith(task_prefixes()) and (root / f).is_file())


def module_name(rel: str) -> str:
    parts = rel[:-3].split("/")
    if parts[0] == "src":
        parts = parts[1:]
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def name_of(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{name_of(node.value)}.{node.attr}"
    if isinstance(node, ast.Call):
        return name_of(node.func)
    if isinstance(node, ast.Subscript):
        return name_of(node.value)
    return ""


def literal(node: ast.AST | None) -> str | None:
    """A string literal, an f-string with values as `{}`; else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in node.values)
    return None


def kwarg(call: ast.Call, key: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == key), None)


def depends_names(node: ast.AST | None) -> list[str]:
    """Names inside `Depends(x)`/`Security(x)` calls of an expression (a list of dependencies, a default, `Annotated`)."""
    out = []
    for n in ast.walk(node) if node is not None else ():
        if isinstance(n, ast.Call) and name_of(n.func).split(".")[-1] in ("Depends", "Security") and n.args:
            inner = n.args[0]
            out.append(name_of(inner.func) if isinstance(inner, ast.Call) else name_of(inner))
    return [o for o in out if o]


class Module:
    """One parsed file: its imports, routers, includes, routes, aliases."""

    def __init__(self, rel: str, tree: ast.Module):
        self.rel, self.tree = rel, tree
        self.imports: dict[str, str] = {}  # local name → dotted target
        self.routers: dict[str, dict] = {}  # var → {"prefix", "deps", "app"}
        self.includes: list[tuple[str, str, str, list[str]]] = []  # (parent var, child expr, prefix, deps)
        self.routes: list[dict] = []
        self.aliases: dict[str, list[str]] = {}  # Annotated alias → dependency names
        self.middleware: list[str] = []
        self.loop_vars = {n.target.id for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.target, ast.Name)
                          and isinstance(n.iter, (ast.List, ast.Tuple))}
        pkg = module_name(rel).split(".")
        self.package = pkg if rel.endswith("__init__.py") else pkg[:-1]

    def absolute(self, node: ast.ImportFrom) -> str:
        if not node.level:
            return node.module or ""
        base = self.package[:len(self.package) - node.level + 1]
        return ".".join([*base, *([node.module] if node.module else [])])

    def scan(self) -> None:
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    self.imports[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
            elif isinstance(n, ast.ImportFrom):
                mod = self.absolute(n)
                for a in n.names:
                    self.imports[a.asname or a.name] = f"{mod}.{a.name}"
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                self.assign(n.targets[0].id, n.value)
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.value is not None:
                self.assign(n.target.id, n.value)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                if n.func.attr == "include_router" and n.args and name_of(n.args[0]) not in self.loop_vars:
                    prefix = literal(kwarg(n, "prefix")) or ""
                    self.includes.append((name_of(n.func.value), name_of(n.args[0]), prefix,
                                          depends_names(kwarg(n, "dependencies"))))
                elif n.func.attr == "add_middleware" and n.args:
                    self.middleware.append(name_of(n.args[0]).split(".")[-1])
            elif isinstance(n, ast.For) and isinstance(n.target, ast.Name) and isinstance(n.iter, (ast.List, ast.Tuple)):
                self.loop(n.target.id, [name_of(e) for e in n.iter.elts], n.body)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.route(n)

    def loop(self, var: str, items: list[str], body: list[ast.stmt]) -> None:
        """`for r in (a, b): api.include_router(r, ...)` — an include per listed router."""
        for st in body:
            for n in ast.walk(st):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "include_router" \
                        and n.args and name_of(n.args[0]) == var:
                    prefix = literal(kwarg(n, "prefix")) or ""
                    deps = depends_names(kwarg(n, "dependencies"))
                    self.includes += [(name_of(n.func.value), item, prefix, deps) for item in items if item]

    def assign(self, var: str, value: ast.AST) -> None:
        if isinstance(value, ast.Call) and name_of(value.func).split(".")[-1] in ("Depends", "Security"):
            found = depends_names(value)  # `view = Depends(require(...))`, used as `dependencies=[view]`
            if found:
                self.aliases[var] = found
        elif isinstance(value, ast.Call) and name_of(value.func).split(".")[-1] in ("APIRouter", "FastAPI"):
            self.routers[var] = {"prefix": literal(kwarg(value, "prefix")) or "",
                                 "deps": depends_names(kwarg(value, "dependencies")),
                                 "app": name_of(value.func).split(".")[-1] == "FastAPI"}
        elif isinstance(value, ast.Subscript) and name_of(value.value).split(".")[-1] == "Annotated":
            found = depends_names(value)
            if found:
                self.aliases[var] = found

    def route(self, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for d in fn.decorator_list:
            if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)):
                continue
            verb = d.func.attr
            if verb not in (*VERBS, "api_route"):
                continue
            path = literal(d.args[0]) if d.args else literal(kwarg(d, "path"))
            if path is None:
                continue
            methods = [verb.upper()]
            if verb == "api_route":
                got = kwarg(d, "methods")
                methods = [literal(e) or "" for e in got.elts] if isinstance(got, (ast.List, ast.Tuple)) else ["GET"]
            params = [*fn.args.args, *fn.args.kwonlyargs]
            defaults = [*fn.args.defaults, *[x for x in fn.args.kw_defaults if x is not None]]
            listed = kwarg(d, "dependencies")
            deps = depends_names(listed)
            if isinstance(listed, (ast.List, ast.Tuple)):  # a module-level `Depends(...)` by name — resolved later
                deps += [f"@{e.id}" for e in listed.elts if isinstance(e, ast.Name)]
            for p in params:
                deps += depends_names(p.annotation)
                ann = p.annotation
                if ann is not None and name_of(ann) and not isinstance(ann, ast.Subscript):
                    deps += [f"@{name_of(ann)}"]  # an alias — resolved later
            for x in defaults:
                deps += depends_names(x)
            self.routes.append({"router": name_of(d.func.value), "methods": methods, "path": path,
                                "target": fn.name, "deps": deps, "line": fn.lineno})


def unit_of(rel: str, tree: ast.Module, mods: set[str], files: dict[str, str]) -> dict:
    doc = (ast.get_docstring(tree) or "").strip().splitlines()
    types, funcs, imports = [], [], set()
    for n in tree.body:
        if isinstance(n, ast.ClassDef):
            bases = [name_of(b) for b in n.bases if name_of(b)]
            tails = {b.split(".")[-1] for b in bases}
            kind = "interface" if "Protocol" in tails else "enum" if tails & {"Enum", "StrEnum", "IntEnum"} else "class"
            methods = [m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                       and not m.name.startswith("_")]
            types.append({"name": n.name, "kind": kind, "line": n.lineno, "methods": methods,
                          "implements": [b for b in bases if b not in ("object", "Protocol")]})
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_"):
            funcs.append(n.name)
    pkg = module_name(rel).split(".")
    pkg = pkg if rel.endswith("__init__.py") else pkg[:-1]
    for n in ast.walk(tree):
        targets = []
        if isinstance(n, ast.Import):
            targets = [a.name for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            if n.level:
                base = ".".join([*pkg[:len(pkg) - n.level + 1], *([n.module] if n.module else [])])
            targets = [f"{base}.{a.name}" for a in n.names] + [base]
        for t in targets:
            while t and t not in mods:
                t = t.rpartition(".")[0]
            if t and files[t] != rel:
                imports.add(files[t])
    out: dict = {"file": rel}
    if doc:
        out["doc"] = doc[0][:200]
    if types:
        out["types"] = types
    if funcs:
        out["funcs"] = funcs
    if imports:
        out["imports"] = sorted(imports)
    return out


def routes(parsed: dict[str, Module], files: dict[str, str]) -> tuple[list[dict], list[str]]:
    """HTTP entries with full paths and `auth` marks."""
    by_rel = {m.rel: m for m in parsed.values()}

    def resolve(m: Module, expr: str) -> tuple[str, str] | None:
        """(file, router var) of a name or `mod.attr` in file `m`."""
        head, _, attr = expr.partition(".")
        if not attr and head in m.routers:
            return m.rel, head
        target = m.imports.get(head)
        if not target:
            return None
        dotted = f"{target}.{attr}" if attr else target
        mod, _, var = dotted.rpartition(".")
        for cand_mod, cand_var in ((mod, var), (dotted, "router")):
            f = files.get(cand_mod)
            if f and cand_var in by_rel[f].routers:
                return f, cand_var
        return None

    parents: dict[tuple[str, str], list[tuple[tuple[str, str], str, list[str]]]] = {}
    for m in parsed.values():
        for parent, child, prefix, deps in m.includes:
            p, c = resolve(m, parent), resolve(m, child)
            if p and c:
                parents.setdefault(c, []).append((p, prefix, deps))
    middleware = [x for m in parsed.values() for x in m.middleware]

    def chains(node: tuple[str, str], seen: frozenset) -> list[tuple[str, list[str], bool]]:
        """(prefix, deps, reaches the app) for every include path of a router."""
        r = by_rel[node[0]].routers[node[1]]
        if r["app"]:
            return [(r["prefix"], list(r["deps"]), True)]
        ups = [u for u in parents.get(node, []) if u[0] not in seen]
        if not ups:
            return [(r["prefix"], list(r["deps"]), False)]
        out = []
        for up, prefix, deps in ups:
            for p_prefix, p_deps, app in chains(up, seen | {node}):
                out.append((p_prefix + prefix + r["prefix"], p_deps + deps + r["deps"], app))
        return out

    entries, loose = [], []
    for m in parsed.values():
        for rt in [] if TEST.search(m.rel) else m.routes:
            node = (m.rel, rt["router"]) if rt["router"] in m.routers else None
            if node is None:
                continue
            for prefix, deps, app in chains(node, frozenset()):
                found = []
                for d in [*deps, *rt["deps"]]:
                    if d.startswith("@"):
                        found += m.aliases.get(d[1:], []) or alias_from(m, d[1:], parsed, files)
                    else:
                        found.append(d)
                found = [f.split(".")[-1] for f in found] + middleware
                kinds = [names.kind(f) for f in found]
                for method in rt["methods"]:
                    item = {"kind": "http", "name": f"{method} {prefix + rt['path'] or '/'}",
                            "target": rt["target"], "file": m.rel}
                    mark = names.verdict(found, kinds, app)
                    if mark is not None:
                        item["auth"] = mark
                    entries.append(item)
                if not app:
                    loose.append(f"{m.rel}:{rt['router']}")
    notes = []
    if loose:
        notes.append(f"routes: {len(set(loose))} router(s) not reached from the app by include_router — path without the "
                     f"outer prefix, auth not determined (e.g. {sorted(set(loose))[0]})")
    return entries, notes


def alias_from(m: Module, name: str, parsed: dict[str, Module], files: dict[str, str]) -> list[str]:
    target = m.imports.get(name)
    if not target:
        return []
    mod, _, var = target.rpartition(".")
    f = files.get(mod)
    return parsed[mod].aliases.get(var, []) if f and mod in parsed else []


def tables_env_fields(parsed: dict[str, Module]) -> tuple[list[dict], list[dict], list[dict]]:
    tables, env, fields, created = {}, {}, [], {}
    for m in parsed.values():
        for n in ast.walk(m.tree):
            if isinstance(n, ast.ClassDef):
                body_names = {}
                tablename, settings, prefix = None, False, ""
                settings = any(name_of(b).split(".")[-1] == "BaseSettings" for b in n.bases)
                for s in n.body:
                    if isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__tablename__" for t in s.targets):
                        tablename = literal(s.value)
                    if isinstance(s, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "model_config" for t in s.targets) \
                            and isinstance(s.value, ast.Call):
                        prefix = literal(kwarg(s.value, "env_prefix")) or prefix
                    if isinstance(s, ast.ClassDef) and s.name == "Config":
                        for c in s.body:
                            if isinstance(c, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "env_prefix" for t in c.targets):
                                prefix = literal(c.value) or prefix
                for s in n.body:
                    if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name) and not s.target.id.startswith("_"):
                        col, alias = s.target.id, []
                        if isinstance(s.value, ast.Call):
                            first = literal(s.value.args[0]) if s.value.args else None
                            if name_of(s.value.func).split(".")[-1] == "mapped_column" and first:
                                col, alias = first, [first]
                            got = literal(kwarg(s.value, "alias"))
                            if got:
                                alias = [got]
                        if not (isinstance(s.value, ast.Call) and name_of(s.value.func).split(".")[-1] == "relationship"):
                            body_names[s.target.id] = col
                        field = {"file": m.rel, "type": n.name, "name": s.target.id, "line": s.lineno}
                        if alias:
                            field["aliases"] = alias
                        fields.append(field)
                        if settings:
                            env_name = (prefix + s.target.id).upper()
                            env.setdefault(env_name, {"name": env_name, "file": m.rel})
                if tablename:
                    tables[tablename] = {"name": tablename, "columns": [c for c in body_names.values()], "file": m.rel}
            elif isinstance(n, ast.Call):
                fn = name_of(n.func)
                if fn.endswith("create_table") and n.args and literal(n.args[0]):
                    cols = [literal(a.args[0]) for a in n.args[1:] if isinstance(a, ast.Call)
                            and name_of(a.func).split(".")[-1] == "Column" and a.args and literal(a.args[0])]
                    created.setdefault(literal(n.args[0]), {"name": literal(n.args[0]), "columns": cols, "file": m.rel})
                elif fn in ("os.getenv", "os.environ.get", "getenv") and n.args and literal(n.args[0]):
                    env.setdefault(literal(n.args[0]), {"name": literal(n.args[0]), "file": m.rel})
            elif isinstance(n, ast.Subscript) and name_of(n.value) == "os.environ":
                key = literal(getattr(n.slice, "value", None) if type(n.slice).__name__ == "Index" else n.slice)  # Python 3.8 form too
                if key:
                    env.setdefault(key, {"name": key, "file": m.rel})
    for t, row in created.items():
        tables.setdefault(t, row)
    return sorted(tables.values(), key=lambda t: t["name"]), sorted(env.values(), key=lambda e: e["name"]), fields


def calls(parsed: dict[str, Module]) -> list[dict]:
    out = []
    for m in parsed.values():
        if "httpx" not in {t.split(".")[0] for t in m.imports.values()}:
            continue
        for n in ast.walk(m.tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in (*VERBS, "request"):
                recv = name_of(n.func.value).split(".")[-1]
                if not CLIENT.search(recv) or recv == "httpx":
                    continue
                args = n.args[1:] if n.func.attr == "request" else n.args
                method = (literal(n.args[0]) or "").upper() if n.func.attr == "request" and n.args else n.func.attr.upper()
                path = literal(args[0]) if args else literal(kwarg(n, "url"))
                if path is None or not method:
                    continue
                out.append({"method": method, "path": re.sub(r"^https?://[^/]+", "", path) or "/", "file": m.rel,
                            "line": n.lineno})
    return out


def build(root: Path) -> dict:
    files_list = py_files(root)
    files = {module_name(f): f for f in files_list}  # module → file
    mods = set(files)
    parsed: dict[str, Module] = {}
    units = []
    for rel in files_list:
        try:
            tree = ast.parse((root / rel).read_text(encoding="utf-8"), filename=rel)
        except (SyntaxError, UnicodeDecodeError, OSError) as e:
            units.append({"file": rel, "parse_error": f"{type(e).__name__}: {e}"[:200]})
            continue
        m = Module(rel, tree)
        m.scan()
        parsed[module_name(rel)] = m
        units.append(unit_of(rel, tree, mods, files))
    entries, notes = routes(parsed, files)
    tables, env, fields = tables_env_fields(parsed)
    part = {"units": units, "entries": entries, "layout": LAYOUT, "inputs": [".py", "pyproject.toml", "alembic.ini"],
            "rank": ["Service$", "kind:interface", "(Repository|Workflow|UnitOfWork)$", "*", "(Dto|Error|Read|Create|Update)$"],
            "main_layer": "domain", "tables": tables, "env": env, "calls": calls(parsed), "fields": fields}
    if not entries and any(m.routers for m in parsed.values()):
        notes.append("routes: routers found, no route decorators recognized — read the router files")
    if notes:
        part["notes"] = notes
    return part


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: map.py <project root>", file=sys.stderr)
        return 2
    print(json.dumps(build(Path(sys.argv[1]).resolve()), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
