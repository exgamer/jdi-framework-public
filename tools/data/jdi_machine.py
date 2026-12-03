#!/usr/bin/env python3
"""The machine registry: one file `machine.json` in the JDI local state folder (`JDI_HOME`), shared by every session, task and project
of the machine. Sections: `docker_dir`, `infra`, `services`, `tools`, `created` (what a run made and left behind),
`runs` (live lock holders and waiters; the functions read raw records, `show` drops false ones by the lock module's check).
Next to it: `infra.md` and `sources.json` (the infrastructure summary and its source hashes, moved from `~/.config/jdi` once),
`machine.lock` (the lock). Reads take a shared `flock`, `update(fn)` — an exclusive one with an atomic replace, so parallel runs
lose no row. A broken file is kept as `machine.json.broken-<time>` and a new one starts. A password is never printed (`***`) and
not stored for a service of the user.

  jdi_machine.py show [services|tools|created|runs]  the registry as JSON, bounded, passwords masked
  jdi_machine.py migrate                         move the old machine files from JDI_CONFIG_DIR (once)
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import secrets
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jdi_state  # noqa: E402

T = TypeVar("T")
NAME = "machine.json"
LOCK = "machine.lock"
MOVED = ("infra.md", "sources.json")  # files copied beside machine.json from the old folder
SHOW_LIMIT = 50
_migrated: set = set()  # homes already checked by this process


def home() -> Path:
    return jdi_state.state_dir()


def _old_dir() -> Path:
    return Path(os.environ.get("JDI_CONFIG_DIR") or Path.home() / ".config" / "jdi")


def _defaults() -> dict:
    return {"version": 1, "docker_dir": None, "infra": None, "services": {}, "tools": {}, "created": [], "runs": []}


def _say(text: str) -> None:
    print(text, file=sys.stderr)


def _file() -> Path:
    return home() / NAME


def _prepare() -> None:
    home().mkdir(parents=True, exist_ok=True, mode=0o700)


def _open_lock():
    _prepare()
    return open(home() / LOCK, "a+")


def _fill(data: Any) -> Optional[dict]:
    """Sections by default over a parsed file; None — not a registry object."""
    if not isinstance(data, dict):
        return None
    out = _defaults()
    for k, v in data.items():
        out[k] = v
    for k in ("services", "tools"):
        if not isinstance(out[k], dict):
            return None
    for k in ("created", "runs"):
        if not isinstance(out[k], list):
            return None
    return out


def _read() -> tuple:
    """(data, broken): the file's content, or the defaults and True when it is not valid JSON of the registry."""
    f = _file()
    try:
        text = f.read_text(encoding="utf-8")
    except FileNotFoundError:
        return _defaults(), False
    try:
        data = _fill(json.loads(text))
    except ValueError:
        data = None
    return (data, False) if data is not None else (_defaults(), True)


def _write(data: dict) -> None:
    f = _file()
    tmp = f.with_name(f"{NAME}.tmp-{os.getpid()}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as h:
            h.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
            h.flush()
            os.fsync(h.fileno())
        os.replace(tmp, f)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def trusted() -> Optional[str]:
    """None — the file is ours and closed to others (POSIX); else one line why cleanup and launch must not follow it."""
    f = _file()
    if sys.platform == "win32" or not f.exists():
        return None
    st = f.stat()
    if st.st_uid != os.getuid():
        return f"machine registry: {f} is owned by another user — not trusted"
    if st.st_mode & 0o022:
        return f"machine registry: {f} is writable by others — not trusted (chmod 600)"
    return None


def migrate() -> Optional[str]:
    """Move the old machine files (`infra` of machine.json, infra.md, sources.json) from JDI_CONFIG_DIR once; the old files stay."""
    key = str(home())
    if key in _migrated:
        return None
    old = _old_dir()
    try:
        names = [n for n in (NAME, *MOVED) if (old / n).is_file()]
    except OSError:
        names = []
    if _file().exists() or not names:
        _migrated.add(key)
        return None
    with _open_lock() as lk, jdi_state.locked(lk):
        if _file().exists():
            _migrated.add(key)
            return None
        data = _defaults()
        if NAME in names:
            try:
                infra = json.loads((old / NAME).read_text(encoding="utf-8")).get("infra")
                if isinstance(infra, str) and infra:
                    data["infra"] = infra
            except (ValueError, AttributeError, OSError):
                pass
        for n in MOVED:
            if n in names and not (home() / n).exists():
                shutil.copyfile(old / n, home() / n)
                os.chmod(home() / n, 0o600)
        _write(data)
    _migrated.add(key)
    return f"machine registry: moved from {old}: {', '.join(names)} (the old files stay)"


def _ensure_migrated() -> None:
    line = migrate()
    if line:
        _say(line)


def load() -> dict:
    _ensure_migrated()
    if not _file().exists():
        return _defaults()
    with _open_lock() as lk, jdi_state.locked(lk, shared=True):
        data, broken = _read()
    if broken:
        _say(f"machine registry: {_file()} is broken — sections empty, the file is kept until the next update")
    return data


def update(fn: Callable[[dict], T]) -> T:
    """`fn` changes the dict under an exclusive lock; the file is replaced atomically. A broken file is renamed first."""
    _ensure_migrated()
    with _open_lock() as lk, jdi_state.locked(lk):
        data, broken = _read()
        if broken:
            keep = _file().with_name(f"{NAME}.broken-{int(time.time())}")
            os.replace(_file(), keep)
            _say(f"machine registry: {NAME} was broken — kept as {keep.name}, a new file started")
        result = fn(data)
        _write(data)
    return result


def service(sid: str) -> Optional[dict]:
    row = load()["services"].get(sid)
    return copy.deepcopy(row) if isinstance(row, dict) else None


def put_service(sid: str, row: dict) -> None:
    row = copy.deepcopy(row)
    if row.get("owner") != "jdi" and isinstance(row.get("connect"), dict):
        row["connect"].pop("password", None)  # a user's credentials are taken from their environment, never kept

    def fn(d):
        d["services"][sid] = row
    update(fn)


def touch_service(sid: str) -> None:
    def fn(d):
        if sid in d["services"]:
            d["services"][sid]["last_used"] = time.time()
    update(fn)


def find_services(kind: Optional[str] = None, owner: Optional[str] = None, project: Optional[str] = None) -> list:
    out = []
    for sid, row in sorted(load()["services"].items()):
        if not isinstance(row, dict):
            continue
        if (kind and row.get("kind") != kind) or (owner and row.get("owner") != owner):
            continue
        if project is not None and row.get("project") != project:
            continue
        out.append((sid, copy.deepcopy(row)))
    return out


def tool(name: str) -> Optional[dict]:
    row = load()["tools"].get(name)
    return dict(row) if isinstance(row, dict) else None


def put_tool(name: str, ok: bool, version: Optional[str] = None, path: Optional[str] = None) -> None:
    def fn(d):
        d["tools"][name] = {"ok": bool(ok), "version": version, "path": path, "checked": time.time()}
    update(fn)


def add_created(rec: dict, clash: Optional[Callable[[dict], bool]] = None) -> Optional[str]:
    """Append a record and return its id; `clash` — a test of an existing record (the same `service` and `what`): one matches —
    None, nothing written; the check and the write are one `update`, under one lock."""
    rec = dict(rec)

    def fn(d):
        if clash is not None and any(isinstance(r, dict) and clash(r) for r in d["created"]):
            return None
        have = {r.get("id") for r in d["created"] if isinstance(r, dict)}
        rid = secrets.token_hex(4)
        while rid in have:
            rid = secrets.token_hex(4)
        rec["id"] = rid
        rec["created"] = time.time()
        d["created"].append(rec)
        return rid
    return update(fn)


def remove_created(ids: list) -> None:
    gone = set(ids)

    def fn(d):
        d["created"] = [r for r in d["created"] if not (isinstance(r, dict) and r.get("id") in gone)]
    update(fn)


def created(task: Optional[str] = None, project: Optional[str] = None, service: Optional[str] = None,
            run: Optional[str] = None) -> list:
    out = []
    for r in load()["created"]:
        if not isinstance(r, dict):
            continue
        o = r.get("owner") or {}
        if (task is not None and o.get("task") != task) or (project is not None and o.get("project") != project):
            continue
        if (service is not None and r.get("service") != service) or (run is not None and o.get("run") != run):
            continue
        out.append(copy.deepcopy(r))
    return out


def put_run(rec: dict) -> str:
    """Add a run record or replace the one with the same `id` (one `update`); `since` is set when missing; returns the id."""
    rec = copy.deepcopy(rec)
    rid = rec["id"]
    rec.setdefault("since", time.time())

    def fn(d):
        d["runs"] = [r for r in d["runs"] if not (isinstance(r, dict) and r.get("id") == rid)]
        d["runs"].append(rec)
    update(fn)
    return rid


def drop_runs(ids: list) -> None:
    gone = set(ids)

    def fn(d):
        d["runs"] = [r for r in d["runs"] if not (isinstance(r, dict) and r.get("id") in gone)]
    update(fn)


def _real(path: Any) -> Optional[str]:
    try:
        return os.path.realpath(path) if isinstance(path, str) and path else None
    except OSError:
        return None


def runs(project: Optional[str] = None) -> list:
    """Raw run records; `project` — by its real path, matched against the record's `project` or `copy`. No reality check here."""
    want = _real(project) if project is not None else None
    out = []
    for r in load()["runs"]:
        if not isinstance(r, dict):
            continue
        if project is not None and want not in (_real(r.get("project")), _real(r.get("copy"))):
            continue
        out.append(copy.deepcopy(r))
    return out


def docker_dir() -> Optional[Path]:
    v = load().get("docker_dir")
    return Path(v) if isinstance(v, str) and v else None


def set_docker_dir(path) -> None:
    p = Path(path).expanduser()
    if not p.is_absolute() or not p.is_dir():
        raise ValueError(f"docker folder must be an existing absolute folder: {path}")
    p = p.resolve()  # the real path: a link redirected later does not move `jdi/` elsewhere

    def fn(d):
        d["docker_dir"] = str(p)
    update(fn)


def infra_source() -> Optional[Path]:
    v = load().get("infra")
    return Path(v).expanduser() if isinstance(v, str) and v else None


def set_infra_source(path) -> None:
    def fn(d):
        d["infra"] = str(path)
    update(fn)


def infra_path() -> Path:
    return home() / "infra.md"


def infra_sources_path() -> Path:
    return home() / "sources.json"


def summary() -> Optional[str]:
    d = load()
    ids = sorted(d["services"])
    folder = d.get("docker_dir")
    if not ids and not folder:
        return None
    return f"machine registry: services {', '.join(ids) or 'none'}; docker folder {folder or 'not chosen'}"


def _mask(d: Any) -> Any:
    """A copy for output: every `password` is `***`."""
    if isinstance(d, dict):
        return {k: ("***" if k == "password" else _mask(v)) for k, v in d.items()}
    if isinstance(d, list):
        return [_mask(v) for v in d]
    return d


def _bounded(d: dict) -> dict:
    out = _mask(d)
    for k in ("created", "runs"):
        rows = out.get(k)
        if isinstance(rows, list) and len(rows) > SHOW_LIMIT:
            out[k] = rows[-SHOW_LIMIT:]
            out[k + "_more"] = len(rows) - SHOW_LIMIT
    return out


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description="the machine registry (JDI_HOME/machine.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sh = sub.add_parser("show")
    sh.add_argument("section", nargs="?", choices=["services", "tools", "created", "runs"])
    sub.add_parser("migrate")
    a = ap.parse_args(argv)
    if a.cmd == "migrate":
        print(migrate() or "machine registry: nothing to move")
        return 0
    data = load()
    if a.section in (None, "runs"):
        data["runs"] = _verified_runs(data["runs"])
    data = _bounded(data)
    print(json.dumps(data[a.section] if a.section else data, ensure_ascii=False, indent=1))
    return 0


def _verified_runs(rows: list) -> list:
    """`runs` without false records, by the lock module's one check (dropped from the file, a line each to stderr).
    Only this command imports it: the module's own functions stay raw and `lock` imports this module, never back."""
    sys.modules.setdefault("jdi_machine", sys.modules[__name__])  # run as a script: `lock` shares this module
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "machine"))
    import lock  # noqa: E402 — the reality check of a run record: process, its start, the flock
    return lock.verified(rows, note=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
