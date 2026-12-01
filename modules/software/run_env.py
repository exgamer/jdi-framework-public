#!/usr/bin/env python3
"""The run environment: shared services of the machine in the compose project `jdi` (a PostgreSQL, a PHP or Node tool
container) and the spaces a run takes in them (a database, a work folder). The registry is `tools/data/jdi_machine.py`; every
space is written to its `created` list before it exists (`tools/machine/created.py` removes what a run leaves).

  run_env.py service <id> --kind postgres|php|node (--image IMG | --build DOCKERFILE) [--volume NAME:PATH]… [--project P]
  run_env.py space postgres|workdir --service <id> [--task K] [--run R] [--project P]
  run_env.py drop (--id <record> | --run <R>)      run_env.py volume <name>
  run_env.py docker-dir [<folder>]                  run_env.py prune <volume> [--yes]

One JSON line on stdout; a reason — one line on stderr; exit 2 — the environment is not ready (no docker, no folder chosen, a
service that is not ours, an image volume without a named one). A service of the user (`owner: user`) is never started, stopped
or given a database. `docker … prune` is never called: `prune` removes one named volume of ours.

Safety: a space is made or removed only in a running container with the labels of the compose project `jdi` and `jdi.run`,
through the id that check returned; a registry value goes into a call only after its pattern. The folder `jdi/` is written
only when it is absent or holds our compose file (key `x-jdi`), never through a link; a container of the project `jdi` without
`jdi.run` (someone else's project of that name) stops `up`. A database carries the comment `jdi.created=<record id>` and is
dropped only by its exact name when the comment is that record's; another or none — the record is taken off with a line."""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for _p in ("tools/data", "tools/machine"):
    sys.path.insert(0, str(ROOT / _p))
import containers  # noqa: E402
import created  # noqa: E402
import jdi_machine  # noqa: E402
import jdi_state  # noqa: E402

PROJECT = "jdi"  # the compose project of the shared services
NETWORK = "jdi_default"
PULL_S = 900  # pull, build and `up`: an image may be large
READY_S = 30  # a started service answers within this
SERVICE_CHECK_S = 3600  # a registry row checked longer ago is probed before use
ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
VOLUME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
TASK_MAX = 40  # the task part of a database name after normalization: the whole name stays under Postgres' 63 bytes
RUN = re.compile(r"^[0-9a-f]{6}$")
RUN_TRIES = 20  # random run keys tried before a refusal
WORK_ROOT = "/jdi/work"
RECORD = re.compile(r"^[0-9a-f]{8}$")  # `jdi_machine.add_created` ids
# «test» at the end: the example's test guard accepts only such a database
DB_NAME = re.compile(r"^jdi_[a-z0-9_]{1,%d}_[0-9a-f]{6}_test$" % TASK_MAX)
WORKDIR = re.compile(r"^/jdi/work/[a-z0-9_-]{1,80}$")
MARK = "x-jdi"  # the top-level key of our compose file: a `jdi/` folder without it is the user's
KINDS = ("postgres", "php", "node")
PG_PASSWORD = "postgres"
SELF = "modules/software/run_env.py"


class Refuse(Exception):
    """The environment is not ready for this: one line on stderr, exit 2."""


def _d(*args, timeout: float = containers.CALL_S):
    return containers._docker(*args, timeout=timeout)


def _need_docker() -> None:
    if not containers.docker_ok():
        raise Refuse("docker is not available")


def _tail(r) -> str:
    text = ((r.stderr or r.stdout or "") if r is not None else "no answer").strip().splitlines()
    return text[-1][:200] if text else "no output"


def _own(sid: str) -> dict | None:
    """The registry row of a service of ours; a row of the user's — a refusal."""
    row = jdi_machine.service(sid)
    if row is not None and row.get("owner") != "jdi":
        raise Refuse(f"service {sid} is not a service of jdi — nothing is started, stopped or created in it")
    return row


def _name_ok(container) -> bool:
    return isinstance(container, str) and bool(created.CONTAINER.match(container))


def _alive(row: dict) -> bool:
    if not _name_ok(row.get("container")):
        return False
    cmd = ["pg_isready", "-U", "postgres"] if row.get("kind") == "postgres" else ["true"]
    r = _d("exec", str(row.get("container")), *cmd, timeout=containers.TIMEOUT_S)
    return r is not None and r.returncode == 0


def _ours(sid: str, row: dict) -> str:
    """The id of the service's container when it runs with the labels of compose `jdi` and `jdi.run` — every `exec` of a
    space goes to this id (the checked one is the used one); otherwise a refusal before any `exec`."""
    c = row.get("container")
    if not _name_ok(c):
        raise Refuse(f"service {sid}: container {c!r} is not a container name — nothing is called")
    _need_docker()
    cid = created._labels_ok(c)
    if cid is None:
        raise Refuse(f"service {sid}: container {c!r} is not a running one of compose `{PROJECT}` with {containers.LABEL} — "
                     f"nothing is created or removed in it")
    return cid


def _foreign() -> list:
    """Containers of the compose project `jdi` without `jdi.run`: another project of that name, not to be taken over."""
    r = _d("ps", "-a", "--filter", f"label={containers.COMPOSE}={PROJECT}",
           "--format", '{{.Names}}\t{{.Label "' + containers.LABEL + '"}}')
    if r is None or r.returncode != 0:
        raise Refuse(f"the containers of compose `{PROJECT}` are not listed: {_tail(r)}")
    rows = [ln.split("\t") for ln in r.stdout.splitlines() if ln.strip()]
    return [row[0] for row in rows if len(row) < 2 or not row[1].strip()]


def _stamp(sid: str, container: str | None = None) -> None:
    def fn(d):
        row = d["services"].get(sid)
        if isinstance(row, dict):
            row["checked"] = row["last_used"] = time.time()
            if container:
                row["container"] = container
                if isinstance(row.get("connect"), dict):
                    row["connect"]["host"] = container
    jdi_machine.update(fn)


def _find(sid: str) -> str | None:
    """The running container of the service `sid` in the project `jdi` (by labels), or None."""
    rows = containers._lines("ps", "--filter", f"label={containers.LABEL}", "--filter", f"label={containers.COMPOSE}={PROJECT}",
                             "--format", '{{.Names}}\t{{.Label "com.docker.compose.service"}}')
    for row in rows:
        if len(row) >= 2 and row[1] == sid:
            return row[0]
    return None


def docker_dir(path: str | None = None) -> Path | None:
    if path:
        try:
            jdi_machine.set_docker_dir(path)
        except ValueError as e:
            raise Refuse(str(e)) from e
    return jdi_machine.docker_dir()


def _folder() -> Path:
    """The Docker folder: chosen, or asked once in a terminal; otherwise a refusal naming the command."""
    dd = jdi_machine.docker_dir()
    if dd is not None and dd.is_dir():
        return dd
    if sys.stdin.isatty() and sys.stdout.isatty():
        print("Folder for the shared services (a `jdi/` folder is created in it, nothing else is written): ", end="",
              file=sys.stderr, flush=True)
        dd = docker_dir(input().strip())
        if dd is not None:
            return dd
    raise Refuse(f"docker folder not chosen — run `python3 {ROOT / SELF} docker-dir <folder>`")


def _volumes(items) -> dict:
    """['name:/path', …] → {path: 'jdi_name'}."""
    out = {}
    for it in items or ():
        name, _, path = str(it).partition(":")
        if not VOLUME.match(name) or not path.startswith("/") or ".." in path.split("/") or path in out:
            raise Refuse(f"bad --volume {it!r}: NAME:/absolute/path, one volume per path")
        out[path] = f"jdi_{name}"
    return out


def _image(sid: str, image: str | None, build: str | None) -> tuple:
    """(image name, the paths it declares as VOLUME) — after a pull or a build, before any `up`."""
    if build:
        image = f"jdi-{sid}"
        dockerfile = Path(build).resolve()
        r = _d("build", "-t", image, "-f", str(dockerfile), str(dockerfile.parent), timeout=PULL_S)
        if r is None or r.returncode != 0:
            raise Refuse(f"build of {build} failed: {_tail(r)}")
    if not image:
        raise Refuse("an --image or a --build is needed")
    fmt = ("image", "inspect", "--format", "{{json .Config.Volumes}}", image)
    r = _d(*fmt)
    if r is None or r.returncode != 0:
        pulled = _d("pull", image, timeout=PULL_S)
        r = _d(*fmt) if pulled is not None and pulled.returncode == 0 else pulled
        if r is None or r.returncode != 0:
            raise Refuse(f"image {image} not available: {_tail(r)}")
    try:
        declared = json.loads(r.stdout.strip() or "null") or {}
    except ValueError as e:
        raise Refuse(f"image {image}: the volumes list is not readable") from e
    return image, sorted(declared)


def _spec(sid: str, kind: str, image: str, vols: dict) -> dict:
    spec = {"image": image, "container_name": f"jdi-{sid}", "labels": {containers.LABEL: sid}, "restart": "no",
            "volumes": [f"{name}:{path}" for path, name in sorted(vols.items())]}
    if kind == "postgres":
        spec["environment"] = {"POSTGRES_PASSWORD": PG_PASSWORD}
    else:
        spec.update({"command": ["sleep", "infinity"], "init": True})
    return spec


def _compose_data(folder: Path) -> dict:
    """The compose file of `<docker folder>/jdi` when it is ours (`x-jdi`), `{}` when the folder is absent; a `jdi` link, a
    folder or file without the mark — a refusal: the user's, nothing is written."""
    compose = folder / "docker-compose.yml"
    if folder.is_symlink() or compose.is_symlink():
        raise Refuse(f"{folder} is a link — not written through; choose another Docker folder (`docker-dir`)")
    if not folder.exists():
        return {}
    why = f"{folder} is not a folder of jdi (no {compose.name} with the key {MARK}) — nothing is written; choose another " \
          f"Docker folder (`docker-dir`)"
    if not folder.is_dir() or not compose.is_file():
        raise Refuse(why)
    try:
        data = json.loads(compose.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise Refuse(why) from e
    if not isinstance(data, dict) or not isinstance(data.get(MARK), dict):
        raise Refuse(why)
    return data


def _write_compose(folder: Path, sid: str, spec: dict, vols: dict) -> Path:
    """Add the service and its volumes to the compose file (JSON, which compose reads): a temporary file inside `jdi/`, then an
    atomic replace. Returns the file."""
    data = _compose_data(folder)
    data[MARK] = {"owner": "jdi", "written_by": SELF}
    data.setdefault("services", {})[sid] = spec
    for name in vols.values():
        data.setdefault("volumes", {})[name] = {"name": name, "labels": {containers.LABEL: name[4:], containers.LABEL_SHARED: "1"}}
    if not folder.exists():
        folder.mkdir()
    compose = folder / "docker-compose.yml"
    fd, tmp = tempfile.mkstemp(prefix=".docker-compose.", suffix=".part", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2) + "\n")
        os.chmod(tmp, 0o644)
        os.replace(tmp, compose)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return compose


def _row(sid: str, kind: str, image: str, compose: Path, container: str, project: str | None) -> dict:
    version = re.search(r":(\d+)", image)
    pg = kind == "postgres"
    now = time.time()
    return {"kind": kind, "version": version.group(1) if version else None, "owner": "jdi",
            "source": {"compose": str(compose), "service": sid}, "container": container,
            "connect": {"host": container, "port": 5432 if pg else None, "user": "postgres" if pg else None,
                        "password": PG_PASSWORD if pg else None},
            "project": project, "consent": None, "checked": now, "last_used": now}


def _info(sid: str, row: dict) -> dict:
    c = row.get("connect") or {}
    return {"id": sid, "container": row.get("container"), "host": c.get("host"), "port": c.get("port"),
            "user": c.get("user"), "password": c.get("password"), "network": NETWORK}


def ensure_service(sid: str, kind: str, image: str | None = None, build: str | None = None, volumes=None,
                   project: str | None = None) -> dict:
    """The service `sid`: a live registry row, else a running container found by labels, else the compose description
    written and `up -d` under `compose.lock`. Raises `Refuse`."""
    if not ID.match(sid) or kind not in KINDS:
        raise Refuse(f"bad service id or kind: {sid!r} {kind!r}")
    row = _own(sid)
    if row:
        try:
            fresh = time.time() - float(row.get("checked") or 0) < SERVICE_CHECK_S
        except (TypeError, ValueError):
            fresh = False
        if fresh and _name_ok(row.get("container")) and created._labels_ok(row["container"]):  # one `inspect`, no search
            jdi_machine.touch_service(sid)
            return _info(sid, jdi_machine.service(sid) or row)
        if not fresh and _alive(row):  # an old row: one connection probe, no search
            _stamp(sid)
            return _info(sid, jdi_machine.service(sid) or row)
    _need_docker()
    found = _find(sid)
    if found:
        if row is None:
            row = _row(sid, kind, image or "", Path(), found, project)
            row["source"] = {"container": found}
            jdi_machine.put_service(sid, row)
        _stamp(sid, found)
        return _info(sid, jdi_machine.service(sid) or row)
    vols = _volumes(volumes)
    folder = _folder() / PROJECT
    compose = folder / "docker-compose.yml"
    _compose_data(folder)  # the user's `jdi/` or a link — refused before any pull or build
    jdi_machine.home().mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(jdi_machine.home() / "compose.lock", "a+") as lk, jdi_state.locked(lk):
        found = _find(sid)  # another run may have started it while we waited
        if not found:
            alien = _foreign()
            if alien:
                raise Refuse(f"compose project `{PROJECT}` has containers without {containers.LABEL} ({', '.join(alien[:5])}) — "
                             f"another project of that name; nothing is started")
            image, declared = _image(sid, image, build)
            for path in declared:
                if path not in vols:
                    raise Refuse(f"image {image} declares VOLUME {path} without a named volume")
            compose = _write_compose(folder, sid, _spec(sid, kind, image, vols), vols)
            r = _d("compose", "-p", PROJECT, "-f", str(compose), "up", "-d", sid, timeout=PULL_S)
            if r is None or r.returncode != 0:
                raise Refuse(f"compose up of {sid} failed: {_tail(r)}")
            found = f"jdi-{sid}"
        row = _row(sid, kind, image or "", compose, found, project)
        deadline = time.time() + READY_S
        while not _alive(row):
            if time.time() > deadline:
                raise Refuse(f"service {sid} did not answer within {READY_S} s")
            time.sleep(1)
        jdi_machine.put_service(sid, row)
    return _info(sid, row)


def _slug(text: str | None) -> str:
    return re.sub(r"[^a-z0-9_]", "_", (text or "none").lower()) or "none"


def _space_name(kind: str, own: dict, run: str) -> str:
    """The database or work folder name of a run; a name off its form — a refusal, never shortened."""
    key = _slug(own["task"])
    if kind == "postgres":
        if len(key) > TASK_MAX:  # Postgres would cut a longer name silently: refused, never shortened
            raise Refuse(f"task key {own['task']!r} is {len(key)} characters after normalization, over {TASK_MAX} — "
                         f"no database is created")
        name = f"jdi_{key}_{run}_test"
        if not DB_NAME.match(name) or len(name.encode()) > 63:
            raise Refuse(f"database name {name!r} is not of the form jdi_<task>_<run>_test — not created")
        return name
    name = f"{WORK_ROOT}/{key.replace('_', '-')}-{run}"
    if not WORKDIR.match(name):
        raise Refuse(f"work folder {name!r} is not of the form /jdi/work/<task>-<run> — not created")
    return name


def make_space(kind: str, sid: str, task: str | None = None, run: str | None = None, project: str | None = None,
               pid: int | None = None) -> dict:
    """A database or a work folder for a run in the service `sid` of jdi; the `created` record goes first."""
    row = _own(sid)
    if row is None:
        raise Refuse(f"service {sid} is not in the registry — start it with `service`")
    if (kind == "postgres") != (row.get("kind") == "postgres"):
        raise Refuse(f"a {kind} space does not fit the {row.get('kind')} service {sid}")
    if run is not None and not RUN.match(run):
        raise Refuse(f"bad run key {run!r}: 6 hex digits")
    if not _name_ok(row.get("container")):
        raise Refuse(f"service {sid}: container {row.get('container')!r} is not a container name — nothing is called")
    _need_docker()
    c = _ours(sid, row)
    rid = None
    for _ in range(RUN_TRIES):  # the name's check and its record — one registry update; a taken random key — a new one
        key_run = run or secrets.token_hex(3)
        own = created.owner(project, task, key_run, pid=pid)
        name = _space_name(kind, own, key_run)

        def clash(r, name=name, key_run=key_run):  # the same resource; a random key — also no other run of that key
            return (r.get("service") == sid and r.get("what") == name) or \
                (run is None and (r.get("owner") or {}).get("run") == key_run)
        rid = jdi_machine.add_created({"kind": "space", "what": name, "service": sid, "owner": own, "cleanup": "run-end",
                                       "drop": None}, clash)
        if rid is not None:
            run = key_run
            break
        if run is not None:
            raise Refuse(f"{name} of service {sid} is already in the registry — run key {run} is taken; nothing is created")
    if rid is None:
        raise Refuse(f"no free run key for service {sid} in {RUN_TRIES} tries — nothing is created")

    def arm(d):
        for r in d["created"]:
            if r.get("id") == rid:
                r["drop"] = [SELF, "drop", "--id", rid]
    jdi_machine.update(arm)
    jdi_machine.touch_service(sid)
    if kind == "postgres":
        if not RECORD.match(rid):
            jdi_machine.remove_created([rid])
            raise Refuse(f"record id {rid!r} is not of the registry's form — no database is created")
        r = _d("exec", c, "psql", "-U", "postgres", "-c", f'CREATE DATABASE "{name}"')
        if r is not None and r.returncode == 0:  # the owner mark: only a database with it is ever dropped
            r = _d("exec", c, "psql", "-U", "postgres", "-c", f"COMMENT ON DATABASE \"{name}\" IS 'jdi.created={rid}'")
            if r is None or r.returncode != 0:  # made by this call a moment ago: removed by its exact name
                _d("exec", c, "psql", "-U", "postgres", "-c", f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    else:  # the last level without `-p`: a folder that already exists is a refusal, never taken over
        r = _d("exec", c, "mkdir", "-p", "--", WORK_ROOT)
        if r is not None and r.returncode == 0:
            r = _d("exec", c, "mkdir", "--", name)
    if r is None or r.returncode != 0:
        jdi_machine.remove_created([rid])
        raise Refuse(f"{kind} space {name} not created: {_tail(r)}")
    out = {"record": rid, "run": run}
    if kind == "postgres":
        conn = row.get("connect") or {}
        out.update({"name": name, "url": f"postgresql://{conn.get('user')}:{conn.get('password')}@{conn.get('host')}:"
                                          f"{conn.get('port')}/{name}"})
    else:
        out["dir"] = name
    return out


def _drop_space(rec: dict) -> None:
    """Remove the database or folder of a record; a service that is gone — nothing to remove; a user's — a refusal. A database
    goes only by its exact name and only when its owner comment is this record's; another or none — nothing is dropped (the
    caller takes the record off), one line."""
    sid, what, rid = str(rec.get("service")), str(rec.get("what")), str(rec.get("id"))
    row = _own(sid)
    if row is None:
        print(f"service {sid} is gone — nothing to remove for {what}", file=sys.stderr)
        return
    db = bool(DB_NAME.match(what)) and len(what.encode()) <= 63
    if not db and not WORKDIR.match(what):
        raise Refuse(f"{what!r} is not a name this tool creates")
    c = _ours(sid, row)
    if not db:
        r = _d("exec", c, "rm", "-rf", "--", what)
    else:
        q = f"SELECT 'c=' || coalesce(shobj_description(oid, 'pg_database'), '') FROM pg_database WHERE datname = '{what}'"
        r = _d("exec", c, "psql", "-U", "postgres", "-At", "-c", q)
        if r is None or r.returncode != 0:
            raise Refuse(f"{what}: the owner mark is not read: {_tail(r)}")
        marks = [ln.strip()[2:] for ln in r.stdout.splitlines() if ln.strip().startswith("c=")]
        if not marks:
            print(f"database {what} is not there — nothing to remove", file=sys.stderr)
            return
        if marks[0] != f"jdi.created={rid}":
            print(f"database {what} is not dropped — its owner mark {marks[0] or 'none'!r} is not record {rid}'s",
                  file=sys.stderr)
            return
        r = _d("exec", c, "psql", "-U", "postgres", "-c", f'DROP DATABASE IF EXISTS "{what}" WITH (FORCE)')
    if r is None or r.returncode != 0:
        raise Refuse(f"{what} not removed: {_tail(r)}")


def drop(rid: str | None = None, run: str | None = None) -> list:
    why = jdi_machine.trusted()
    if why:
        raise Refuse(why)
    recs = [r for r in jdi_machine.created(run=run) if r.get("kind") == "space"] if run else \
           [r for r in jdi_machine.created() if r.get("id") == rid]
    done = []
    for rec in recs:
        _drop_space(rec)
        jdi_machine.remove_created([rec["id"]])
        done.append(rec["id"])
    return done


def volume(name: str) -> str:
    """The volume `jdi_<name>` with the labels of the shared kind (created if absent)."""
    if not VOLUME.match(name):
        raise Refuse(f"bad volume name {name!r}")
    _need_docker()
    full = f"jdi_{name}"
    have = _d("volume", "inspect", full)
    if have is None or have.returncode != 0:
        cmd = ["docker", "volume", "create", "--label", f"{containers.LABEL}={name}", "--label",
               f"{containers.LABEL_SHARED}=1", full]
        r = _d(*cmd[1:])
        if r is None or r.returncode != 0:
            raise Refuse(f"volume {full} not created: {_tail(r)}")
    return full


def prune(name: str, yes: bool = False) -> str:
    """Remove one volume of ours by its exact name; a shared one (a database's data) only after a «yes»."""
    full = name if name.startswith("jdi_") else f"jdi_{name}"
    if not VOLUME.match(full[4:]):
        raise Refuse(f"bad volume name {name!r}")
    _need_docker()
    r = _d("volume", "inspect", "--format", "{{json .Labels}}", full)
    if r is None or r.returncode != 0:
        raise Refuse(f"volume {full} not found")
    try:
        labels = json.loads(r.stdout.strip() or "null") or {}
    except ValueError:
        labels = {}
    if containers.LABEL not in labels:
        raise Refuse(f"volume {full} has no {containers.LABEL} label — not ours, not removed")
    shared = labels.get(containers.LABEL_SHARED) == "1"
    print(f"volume {full} ({'shared data of a service: not restorable' if shared else 'cache'}, owner jdi) will be removed",
          file=sys.stderr)
    if shared and not yes:
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise Refuse(f"{full} holds data of a service — run again with --yes after the user's «yes»")
        print("remove it? it cannot be restored [y/N] ", end="", file=sys.stderr, flush=True)
        if input().strip().lower() not in ("y", "yes"):
            raise Refuse("not removed")
    r = _d("volume", "rm", full)
    if r is None or r.returncode != 0:
        raise Refuse(f"{full} not removed: {_tail(r)}")
    return full


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("service")
    s.add_argument("id")
    s.add_argument("--kind", required=True, choices=KINDS)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--image")
    g.add_argument("--build")
    s.add_argument("--volume", action="append", default=[])
    s.add_argument("--project")
    sp = sub.add_parser("space")
    sp.add_argument("kind", choices=("postgres", "workdir"))
    sp.add_argument("--service", required=True)
    sp.add_argument("--task")
    sp.add_argument("--run")
    sp.add_argument("--project")
    dr = sub.add_parser("drop")
    g = dr.add_mutually_exclusive_group(required=True)
    g.add_argument("--id")
    g.add_argument("--run")
    sub.add_parser("volume").add_argument("name")
    sub.add_parser("docker-dir").add_argument("path", nargs="?")
    pr = sub.add_parser("prune")
    pr.add_argument("name")
    pr.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "service":
            out = ensure_service(a.id, a.kind, a.image, a.build, a.volume, a.project)
        elif a.cmd == "space":  # the run is the CLI's parent: it outlives this call
            out = make_space(a.kind, a.service, a.task, a.run, a.project, pid=os.getppid())
        elif a.cmd == "drop":
            out = {"dropped": drop(a.id, a.run)}
        elif a.cmd == "volume":
            out = {"volume": volume(a.name)}
        elif a.cmd == "docker-dir":
            dd = docker_dir(a.path)
            out = {"docker_dir": str(dd) if dd else None}
        else:
            out = {"removed": prune(a.name, a.yes)}
    except Refuse as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"machine registry: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
