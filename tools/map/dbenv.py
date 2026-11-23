"""Tables and environment variables for the project map, any stack: tables — from SQL migrations (`*.sql` under a
`migrations`/`migration` folder, in version order: CREATE, ALTER, DROP, RENAME; rollback files and the down part of
goose, dbmate, sql-migrate files are skipped), variables — names
from example env files (`.env.example`, `.env.dist`, `.env.sample`, `.env.template`). The `.env` file itself is never read,
values are never kept — only names. A stack's own migrations (PHP Schema builder, ORM models) and variables read in code —
the `tables` and `env` fields of a module part (`tools/map/README.md`); this module merges them with its own.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ENV_FILES = (".env.example", ".env.dist", ".env.sample", ".env.template")
INPUTS = [".sql", *ENV_FILES]  # freshness: the map ages when they change
MAX_BYTES = 2_000_000
SKIP_DIRS = {"node_modules", "vendor", ".git", ".claude", ".jdi", ".opencode"}
ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", re.M)
NAME_ = r"(?:[`\"\[]?\w+[`\"\]]?\.)?[`\"\[]?\w+[`\"\]]?"
NAME = rf"({NAME_})"
STMT = [
    ("create", re.compile(rf"\bcreate\s+(?:(?:global\s+|local\s+)?(?:temporary|temp|unlogged)\s+)?table\s+(?:if\s+not\s+exists\s+)?{NAME}\s*\(", re.I)),
    ("drop", re.compile(rf"\bdrop\s+table\s+(?:if\s+exists\s+)?({NAME_}(?:\s*,\s*{NAME_})*)", re.I)),
    ("rename", re.compile(rf"\brename\s+table\s+({NAME_}\s+to\s+{NAME_}(?:\s*,\s*{NAME_}\s+to\s+{NAME_})*)", re.I)),
    ("alter", re.compile(rf"\balter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?{NAME}\s+([^;]*)", re.I)),
]
# the rollback part of an up/down file: goose, dbmate, sql-migrate — cut from the marker on
DOWN = re.compile(r"^\s*--\s*(?:\+goose\s+down|migrate:down|\+migrate\s+down)\b", re.I | re.M)
MIGRATION_DIR = {"migrations", "migration", "migrate"}  # migrations/, db/migrations/, database/migrations/, flyway db/migration/, db/migrate/
LEXEME = re.compile(r"(?P<lit>'(?:[^']|'')*'|\$(?P<tag>\w*)\$.*?\$(?P=tag)\$)|(?P<ident>\"[^\"]*\")|--[^\n]*|/\*.*?\*/", re.S)
NOT_MIGRATION = {"testdata", "fixtures", "seeds", "seeders", "vendor", "node_modules", "queries"}
VERSION = re.compile(r"^(?:V)?(\d+(?:[._]\d+)*)")  # Flyway V10__, 20261027100000_, 0002_
NOT_COLUMN = {"constraint", "primary", "unique", "foreign", "check", "index", "key", "exclude", "like", "fulltext", "spatial"}


def unquote(name: str) -> str:
    return re.sub(r"[`\"\[\]]", "", name)


def project_files(project: Path) -> list[str]:
    """Project files: git — tracked and new not ignored; no git — a walk without dependency and tool folders."""
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=project, capture_output=True)
    if r.returncode == 0:
        return sorted(x for x in r.stdout.decode("utf-8", "replace").split("\n")
                      if x and not any(d.startswith(".") for d in x.split("/")[:-1]))  # a hidden folder — tooling or a worktree copy
    out = []
    for top, dirs, files in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        out += [os.path.relpath(os.path.join(top, f), project) for f in files]
    return sorted(out)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace") if path.stat().st_size <= MAX_BYTES else ""
    except OSError:
        return ""


def body(text: str, start: int) -> str:
    """Text inside the parentheses opened at `start - 1`."""
    depth, i = 1, start
    while i < len(text) and depth:
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        i += 1
    return text[start:i - 1]


def columns(text: str) -> list[str]:
    """Column names of a CREATE TABLE body: the first word of each top-level item, not a constraint."""
    items, depth, cur = [], 0, ""
    for ch in text:
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    out = []
    for it in items:
        m = re.match(r"\s*(\"[^\"]*\"|`[^`]*`|\[[^\]]*\]|\w+)", it)
        if m and unquote(m.group(1)).lower() not in NOT_COLUMN:
            out.append(unquote(m.group(1)))
    return out


def alter(tables: dict, name: str, rest: str, file: str):
    """Apply ALTER TABLE actions: ADD [COLUMN], DROP COLUMN, RENAME COLUMN, RENAME TO."""
    t = tables.setdefault(name, {"name": name, "columns": [], "file": file})
    t["file"] = file  # the last migration that touched it
    m = re.match(rf"\s*rename\s+to\s+{NAME}", rest, re.I)
    if m:
        new = unquote(m.group(1))
        tables[new] = {**tables.pop(name), "name": new, "file": file}
        return
    for part in re.split(r",(?![^()]*\))", rest):
        if m := re.match(r"\s*add\s+(?:column\s+)?(?:if\s+not\s+exists\s+)?([`\"\[]?\w+[`\"\]]?)", part, re.I):
            col = unquote(m.group(1))
            if col.lower() not in NOT_COLUMN and col not in t["columns"]:
                t["columns"].append(col)
        elif m := re.match(r"\s*drop\s+(?:column\s+)?(?:if\s+exists\s+)?([`\"\[]?\w+[`\"\]]?)", part, re.I):
            col = unquote(m.group(1))
            if col in t["columns"]:
                t["columns"].remove(col)
        elif m := re.match(r"\s*rename\s+(?:column\s+)?([`\"\[]?\w+[`\"\]]?)\s+to\s+([`\"\[]?\w+[`\"\]]?)", part, re.I):
            old, new = unquote(m.group(1)), unquote(m.group(2))
            t["columns"] = [new if c == old else c for c in t["columns"]]


def migration_files(files: list[str]) -> list[str]:
    """SQL migrations: `*.sql` under a `migrations`/`migration` folder (not fixtures, seeds, sqlc queries, vendor,
    testdata), not a rollback file (`*.down.sql`, Flyway undo `U…__`); ordered by folder, then by the version number of
    the name (Flyway `V10__` after `V2__`, numeric and date prefixes), then by name."""
    out = []
    for f in files:
        parts = f.split("/")
        name = parts[-1]
        if (not name.endswith(".sql") or name.endswith(".down.sql") or re.match(r"U\d", name)
                or not MIGRATION_DIR & set(parts[:-1]) or NOT_MIGRATION & set(parts[:-1])):
            continue
        out.append(f)

    def key(f):
        d, _, name = f.rpartition("/")
        m = VERSION.match(name)
        return (d, 0 if m else 1, tuple(int(x) for x in re.split(r"[._]", m.group(1))) if m else (), name)
    return sorted(out, key=key)


def statements(text: str) -> str:
    """The forward part of a migration without comments: the rollback part cut (`DOWN`), `/* */` and `--` removed outside
    quotes, string literals (`'…'`, Postgres `$$…$$`) emptied."""
    m = DOWN.search(text)
    text = text[:m.start()] if m else text
    def one(m):  # a string literal → '' (its `--`, `,`, `(` are not SQL); a quoted identifier stays; a comment → space
        return "''" if m.group("lit") else m.group("ident") or " "
    return LEXEME.sub(one, text)


def sql_tables(project: Path, files: list[str]) -> list[dict]:
    """Tables after all SQL migrations in version order: {name, columns, file — the last migration that touched it}."""
    tables: dict = {}
    for f in migration_files(files):
        text = statements(read(project / f))
        found = []
        for kind, rx in STMT:
            found += [(m.start(), kind, m) for m in rx.finditer(text)]
        for _, kind, m in sorted(found, key=lambda x: x[0]):
            if kind == "drop":
                for name in re.split(r"\s*,\s*", m.group(1)):
                    tables.pop(unquote(name), None)
            elif kind == "rename":
                for pair in re.split(r"\s*,\s*", m.group(1)):
                    old, new = (unquote(x) for x in re.split(r"\s+to\s+", pair, flags=re.I))
                    if old in tables:
                        tables[new] = {**tables.pop(old), "name": new, "file": f}
            elif kind == "create":
                name = unquote(m.group(1))
                tables[name] = {"name": name, "columns": columns(body(text, m.end())), "file": f}
            else:
                alter(tables, unquote(m.group(1)), m.group(2), f)
    return list(tables.values())


def env_vars(project: Path, files: list[str]) -> list[dict]:
    """Variable names of the example env files (never `.env`), each once: {name, file}."""
    out: dict = {}
    for f in (x for x in files if os.path.basename(x) in ENV_FILES):
        for name in ENV_LINE.findall(read(project / f)):
            out.setdefault(name, {"name": name, "file": f})
    return list(out.values())


def collect(project: Path) -> dict:
    files = project_files(project)
    return {"tables": sql_tables(project, files), "env": env_vars(project, files)}


def merge(own: dict, parts: list[dict]) -> dict:
    """Own tables and variables, then the parts' (general to specific): by name, columns united, file — the latest."""
    out = {"tables": {}, "env": {}}
    for src in [own, *parts]:
        for t in src.get("tables", []) or []:
            if not isinstance(t, dict) or not t.get("name"):
                continue
            cur = out["tables"].setdefault(t["name"], {"name": t["name"], "columns": [], "file": ""})
            cur["columns"] += [c for c in t.get("columns", []) if c not in cur["columns"]]
            cur["file"] = t.get("file") or cur["file"]
        for e in src.get("env", []) or []:
            if isinstance(e, dict) and e.get("name"):
                out["env"].setdefault(e["name"], {"name": e["name"], "file": e.get("file", "")})
    return {k: sorted(v.values(), key=lambda x: x["name"]) for k, v in out.items()}
