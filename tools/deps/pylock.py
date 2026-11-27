"""The one reader of Python dependency files for the dependency tools (`licenses.py`, `outdated.py`): `uv.lock`,
`poetry.lock`, pinned `requirements*.txt`, the direct dependencies of `pyproject.toml`, the project's virtual environment.
TOML — `tomllib` (Python 3.11+), on older Python — `mini`: the subset lock files and `pyproject.toml` use (tables,
arrays of tables, strings, numbers, booleans, arrays, inline tables; no dates, no multi-line basic-string escapes).
No tool logic here — formats and findings live in the tools.
"""
from __future__ import annotations

import re
from pathlib import Path

BARE = re.compile(r"[A-Za-z0-9_-]+")
SCALAR = re.compile(r"[^\s,\]}#]+")
ESC = {"b": "\b", "t": "\t", "n": "\n", "f": "\f", "r": "\r", '"': '"', "\\": "\\"}


def loads(text: str) -> dict:
    try:
        import tomllib  # noqa: PLC0415 — 3.11+
    except ImportError:
        try:
            return mini(text)
        except (IndexError, KeyError) as e:  # cut off inside a value, an unknown escape
            raise ValueError(f"TOML not read: {e!r}") from e
    return tomllib.loads(text)


class _Mini:
    def __init__(self, t: str):
        self.t, self.i = t, 0

    def ws(self, nl: bool = False) -> None:
        while self.i < len(self.t):
            c = self.t[self.i]
            if c in " \t\r" or (nl and c == "\n"):
                self.i += 1
            elif c == "#":
                while self.i < len(self.t) and self.t[self.i] != "\n":
                    self.i += 1
            else:
                return

    def string(self) -> str:
        q = self.t[self.i]
        if self.t.startswith(q * 3, self.i):
            end = self.t.index(q * 3, self.i + 3)
            s, self.i = self.t[self.i + 3:end], end + 3
            return s[1:] if s.startswith("\n") else s
        self.i += 1
        out = []
        while self.t[self.i] != q:
            c = self.t[self.i]
            if c == "\\" and q == '"':
                n = self.t[self.i + 1]
                if n in "uU":
                    k = 4 if n == "u" else 8
                    out.append(chr(int(self.t[self.i + 2:self.i + 2 + k], 16)))
                    self.i += 2 + k
                    continue
                out.append(ESC[n])
                self.i += 2
                continue
            if c == "\n":
                raise ValueError("newline in a string")
            out.append(c)
            self.i += 1
        self.i += 1
        return "".join(out)

    def key(self) -> list[str]:
        parts = []
        while True:
            self.ws()
            if self.t[self.i] in "\"'":
                parts.append(self.string())
            else:
                m = BARE.match(self.t, self.i)
                if not m:
                    raise ValueError(f"bad key at {self.i}")
                parts.append(m.group())
                self.i = m.end()
            self.ws()
            if self.t.startswith(".", self.i):
                self.i += 1
                continue
            return parts

    def value(self):
        self.ws()
        c = self.t[self.i]
        if c in "\"'":
            return self.string()
        if c == "[":
            self.i += 1
            out = []
            while True:
                self.ws(True)
                if self.t[self.i] == "]":
                    self.i += 1
                    return out
                out.append(self.value())
                self.ws(True)
                if self.t[self.i] == ",":
                    self.i += 1
        if c == "{":
            self.i += 1
            d: dict = {}
            while True:
                self.ws()
                if self.t[self.i] == "}":
                    self.i += 1
                    return d
                k = self.key()
                self.expect("=")
                put(d, k, self.value())
                self.ws()
                if self.t[self.i] == ",":
                    self.i += 1
        m = SCALAR.match(self.t, self.i)
        if not m:
            raise ValueError(f"bad value at {self.i}")
        self.i = m.end()
        s = m.group()
        if s in ("true", "false"):
            return s == "true"
        try:
            return int(s.replace("_", ""), 0) if re.match(r"^[+-]?(0[xob])?[\d_a-fA-F]+$", s) else float(s.replace("_", ""))
        except ValueError:
            return s  # a date or time — kept as text

    def expect(self, s: str) -> None:
        self.ws()
        if not self.t.startswith(s, self.i):
            raise ValueError(f"expected {s!r} at {self.i}")
        self.i += len(s)


def put(d: dict, key: list[str], v) -> None:
    for k in key[:-1]:
        d = d.setdefault(k, {})
    d[key[-1]] = v


def walk(d: dict, key: list[str]) -> dict:
    for k in key:
        d = d.setdefault(k, {})
        if isinstance(d, list):
            d = d[-1]
    return d


def mini(text: str) -> dict:
    p, root = _Mini(text), {}
    cur = root
    while True:
        p.ws(True)
        if p.i >= len(text):
            return root
        if text.startswith("[[", p.i):
            p.i += 2
            k = p.key()
            p.expect("]]")
            lst = walk(root, k[:-1]).setdefault(k[-1], [])
            lst.append({})
            cur = lst[-1]
        elif text.startswith("[", p.i):
            p.i += 1
            k = p.key()
            p.expect("]")
            cur = walk(root, k)
        else:
            k = p.key()
            p.expect("=")
            put(cur, k, p.value())
        p.ws()
        if p.i < len(text) and text[p.i] != "\n":
            raise ValueError(f"expected a new line at {p.i}")


def norm(name: str) -> str:
    """PEP 503: case and runs of `-_.` do not matter."""
    return re.sub(r"[-_.]+", "-", name).lower()


def line_of(text: str, name: str) -> int:
    m = re.search(rf'^name = "{re.escape(name)}"$', text, re.M)
    return text.count("\n", 0, m.start()) + 1 if m else 1


def uv_lock(text: str) -> list[dict]:
    """[{name, version, dev, line}] of `uv.lock`: the project's own packages (source virtual or editable) left out; dev —
    reached only through a dependency group (`[package.dev-dependencies]`), not through dependencies or extras."""
    pkgs = loads(text).get("package") or []
    by = {norm(p.get("name", "")): p for p in pkgs}
    own = [p for p in pkgs if set(p.get("source") or {}) & {"virtual", "editable"}]

    def reach(start: list) -> set:
        seen, todo = set(), list(start)
        while todo:
            d = todo.pop()
            n = norm(d.get("name", ""))
            p = by.get(n, {})
            extra = [x for e in d.get("extra") or [] for x in (p.get("optional-dependencies") or {}).get(e, [])]
            if n in seen and not extra:
                continue
            seen.add(n)
            todo += (p.get("dependencies") or []) + extra
        return seen

    main = reach([d for p in own for d in (p.get("dependencies") or [])
                  + [x for v in (p.get("optional-dependencies") or {}).values() for x in v]])
    own_names = {norm(p.get("name", "")) for p in own}
    return [{"name": p.get("name", ""), "version": str(p.get("version", "")), "license": None,
             "dev": norm(p.get("name", "")) not in main if own else False, "line": line_of(text, p.get("name", ""))}
            for p in pkgs if norm(p.get("name", "")) not in own_names]


def poetry_lock(text: str) -> list[dict]:
    """[{name, version, dev, line}] of `poetry.lock`: dev — `category = "dev"` (Poetry < 1.5) or `groups` without
    `main` (Poetry 2); Poetry 1.5–1.8 keeps no group — all shipped."""
    out = []
    for p in loads(text).get("package") or []:
        groups = p.get("groups")
        dev = p.get("category") == "dev" or (isinstance(groups, list) and "main" not in groups)
        out.append({"name": p.get("name", ""), "version": str(p.get("version", "")), "license": None, "dev": dev,
                    "line": line_of(text, p.get("name", ""))})
    return out


PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*===?\s*([^\s;\\#,]+)")


def requirements(text: str) -> list[dict]:
    """[{name, version, dev, line}] of the pinned lines (`name==version`) of a requirements file; options, hashes,
    comments and ranges left out; dev unknown — False."""
    out = []
    for i, raw in enumerate(text.splitlines(), 1):
        m = PIN.match(raw.strip())
        if m:
            out.append({"name": m.group(1), "version": m.group(2), "license": None, "dev": False, "line": i})
    return out


REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def direct(root: Path) -> set[str]:
    """Normalized names of the direct dependencies in `pyproject.toml`: `[project]` dependencies and extras,
    `[dependency-groups]`, Poetry's `[tool.poetry.dependencies]` and groups (not `python`)."""
    data = loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    proj = data.get("project") or {}
    specs = list(proj.get("dependencies") or [])
    specs += [x for v in (proj.get("optional-dependencies") or {}).values() for x in v]
    specs += [x for v in (data.get("dependency-groups") or {}).values() for x in v if isinstance(x, str)]
    names = {norm(m.group(1)) for s in specs for m in [REQ_NAME.match(s)] if m}
    poetry = (data.get("tool") or {}).get("poetry") or {}
    tables = [poetry.get("dependencies") or {}, poetry.get("dev-dependencies") or {}]
    tables += [(g or {}).get("dependencies") or {} for g in (poetry.get("group") or {}).values()]
    names |= {norm(n) for t in tables for n in t if n.lower() != "python"}
    return names


def locked(root: Path) -> dict[str, str]:
    """{normalized name: version} of the folder's lock file: uv.lock, else poetry.lock; none — {}."""
    for name, reader in (("uv.lock", uv_lock), ("poetry.lock", poetry_lock)):
        if (root / name).is_file():
            return {norm(p["name"]): p["version"] for p in reader((root / name).read_text(encoding="utf-8"))}
    return {}


def site_packages(folder: Path) -> Path | None:
    """`site-packages` of the virtual environment `.venv` (else `venv`) in the folder; none — None."""
    for env in (".venv", "venv"):
        for sp in sorted((folder / env).glob("lib/python*/site-packages")) + [folder / env / "Lib" / "site-packages"]:
            if sp.is_dir():
                return sp
    return None


def dists(site: Path) -> dict[tuple[str, str], Path]:
    """{(normalized name, version): its `.dist-info` folder} of a site-packages folder."""
    out = {}
    for d in site.glob("*.dist-info"):
        name, _, ver = d.name[:-len(".dist-info")].rpartition("-")
        if name:
            out[(norm(name), ver)] = d
    return out


def metadata(dist: Path) -> tuple[str, str, list[str]]:
    """(License-Expression, a one-line License, license classifiers) of a `.dist-info` METADATA header."""
    try:
        head = dist.joinpath("METADATA").read_text(encoding="utf-8", errors="replace").split("\n\n", 1)[0]
    except OSError:
        return "", "", []
    expr = lic = ""
    cls, prev = [], ""
    for line in head.splitlines():
        if line[:1] in " \t":  # a continued header: a multi-line License is a license text, not an id
            if prev == "license":
                lic = ""
            continue
        k, _, v = line.partition(":")
        prev, v = k.strip().lower(), v.strip()
        if prev == "license-expression":
            expr = v
        elif prev == "license":
            lic = v if len(v) <= 80 else ""
        elif prev == "classifier" and v.startswith("License ::"):
            cls.append(v)
    return expr, lic, cls
