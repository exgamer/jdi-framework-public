#!/usr/bin/env python3
"""Docker leftovers of the framework's own runs: only what a run created — by its label `jdi.run`.

  containers.py clean [--project P] [--task K] [--dry]   — remove the leftovers, one line «docker: removed …»
  containers.py clean --legacy [--dry]                   — by the user's command only: the exact resources of earlier
      framework versions (`LEGACY`; `LEGACY_IMAGES` — every tag of the exact repository), a line per resource with its owner
      before the removal, `rm`/`rmi` without `-f` (a running or used one stays); volumes named after a project folder (`LEGACY_PREFIXES`) — listed with a command, never removed
  containers.py room                                     — the space hint: what is reclaimable (nothing — no output)

A check run starts a container with `--label jdi.run=<kind>` (`run_labels`); a task's UI stand is the compose project
`jdi-<key>` whose override puts `jdi.run=<key>` on its services, volumes and builds. The label is the only sign of the
framework's resource: every list `clean` asks has the filter `label=jdi.run`; the prefix `jdi-` only narrows `--task`.
A container, image or volume without the label (the user's — a compose project `jdi-shop` too) stays always, and there
is no `prune` of any kind (the build cache is shared with the user — their decision).
Removed: stopped (`exited`/`created`/`dead`) containers with the label older than an hour (`--task K` — also any stopped
one labelled `jdi.run=K` or of the project `jdi-K`, no age, and the images labelled `jdi.run=K` no container uses);
dangling images with the label; dangling volumes with the label, except the shared ones (label `jdi.shared`: the services
`jdi/` keep their data there). One `docker` call per kind with all the names; a removal that fails (a parallel run removed
it first) is ignored — the count is what `docker` names on stdout.
Library: `maybe_clean(project)` — what `machine.before_heavy` calls: at most once in `MEASURE_S` the records of ended runs
and sessions (`created.idle`), then, with `docker` answering in `TIMEOUT_S`, `clean` and the stop of idle shared services
(`created.idle_services`); never raises. Proof: a fake `docker` first in `PATH`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Iterator

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lock  # noqa: E402 — the machine's state folder
import machine  # noqa: E402 — thresholds of time, the store writer

LABEL = "jdi.run"
LABEL_SHARED = "jdi.shared"  # a volume of a shared service `jdi/`: data kept between runs, never removed by `clean`
STAND_PREFIX = "jdi-"
LEGACY = {  # resources of earlier versions by exact name: kind → {name: owner}
    "container": {"df-py-check-pg": "the py-check stand database of an earlier framework version"},
    "network": {"df-py-check": "the py-check stand network of an earlier framework version"},
    "volume": {"df-py-check": "the py-check package cache of an earlier framework version",
               "df-nuxt-check": "the nuxt-check package cache of an earlier framework version"},
}
# images of earlier versions by exact repository name, every tag of it (`df-py-check:<py>-uv<uv>[-<platform>]`)
LEGACY_IMAGES = {"df-py-check": "the py-check stand image of an earlier framework version"}
LEGACY_PREFIXES = ("df-py-check-", "df-nuxt-check-")  # volumes named after the user's folder: listed, not removed
TIMEOUT_S = 5  # `docker info`: a hung daemon is not waited for
CALL_S = 30  # any other call
STOPPED = ("exited", "created", "dead")
COMPOSE = "com.docker.compose.project"
KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
CREATED = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ([+-]\d{4})")
SIZE = re.compile(r"^([\d.]+)\s*([kKMGT]?B)")
UNITS = {"B": 1 / 2**30, "KB": 1 / 2**20, "MB": 1 / 2**10, "GB": 1.0, "TB": 1024.0}
HINT = ("docker: {gb:g} GB reclaimable — `python3 {{DF}}/tools/machine/containers.py clean`; "
        "build cache — `docker builder prune` (your decision)")


def run_labels(kind: str) -> list[str]:
    """The `docker run` arguments that mark a container as this framework's run of that kind."""
    return ["--label", f"{LABEL}={kind}"]


def _docker(*args: str, timeout: float = CALL_S) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def _lines(*args: str) -> list[list[str]]:
    r = _docker(*args)
    if r is None or r.returncode != 0:
        return []
    return [ln.split("\t") for ln in r.stdout.splitlines() if ln.strip()]


def docker_ok() -> bool:
    """`docker` is in `PATH` and the daemon answers within `TIMEOUT_S`."""
    if not shutil.which("docker"):
        return False
    r = _docker("info", "--format", "{{.ServerVersion}}", timeout=TIMEOUT_S)
    return r is not None and r.returncode == 0


def _age_s(created: str) -> float:
    """Seconds since a `CreatedAt` of `docker ps`; unreadable — 0 (young, stays)."""
    m = CREATED.search(created)
    if not m:
        return 0.0
    try:
        return time.time() - datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M:%S %z").timestamp()
    except ValueError:
        return 0.0


def _pad(row: list[str], n: int) -> list[str]:
    return (row + [""] * n)[:n]


def _stopped() -> list[list[str]]:
    """Stopped containers with the label: [id, CreatedAt, compose project, the label's value]."""
    flt = [x for s in STOPPED for x in ("--filter", f"status={s}")] + ["--filter", f"label={LABEL}"]
    fmt = "{{.ID}}\t{{.CreatedAt}}\t{{.Label \"" + COMPOSE + "\"}}\t{{.Label \"" + LABEL + "\"}}"
    return [_pad(r, 4) for r in _lines("ps", "-a", *flt, "--format", fmt)]


def _names(cmd: tuple[str, ...], fmt: str, *filters: str) -> list[str]:
    """The names a list (`images`, `volume ls`) gives with these `--filter` values, each once, in order."""
    args = [x for f in filters for x in ("--filter", f)]
    return list(dict.fromkeys(r[0] for r in _lines(*cmd, *args, "--format", fmt) if r and r[0]))


def _remove(kind: tuple[str, ...], ids: list[str], dry: bool) -> int:
    """One `docker` call for all the names; the count — the names `docker` reports removed on stdout (`rm`, `volume rm`
    echo the name, `rmi` — «Deleted: sha256:<id>…», a tag — «Untagged: <tag>»), a failure of one name (stderr) does not stop
    the others."""
    if dry or not ids:
        return len(ids)
    r = _docker(*kind, *ids)
    if r is None:
        return 0
    out = {ln.strip() for ln in r.stdout.splitlines()}
    return sum(i in out or f"Untagged: {i}" in out or any(ln.startswith(f"Deleted: sha256:{i}") for ln in out) for i in ids)


def clean(project: Path, task: str | None = None, dry: bool = False) -> list[str]:
    """Remove the framework's Docker leftovers (see the module docstring); one line, or none when nothing went.
    `project` is the framework project asking — Docker state is machine-wide, so it only names the caller."""
    if task is not None and not KEY.match(task):
        return []
    stand = f"{STAND_PREFIX}{task}".lower() if task else None
    containers = [cid for cid, created, comp, mark in _stopped()
                  if _age_s(created) >= machine.LIVE_S or (task is not None and (mark == task or comp == stand))]
    n_box = _remove(("rm",), containers, dry)
    # images and volumes are listed after the containers went: what they held is free now
    images = _names(("images",), "{{.ID}}", "dangling=true", f"label={LABEL}")
    if task:  # the stand's built images: `rmi` without `-f` refuses one a container still uses
        images += [i for i in _names(("images",), "{{.ID}}", f"label={LABEL}={task}") if i not in images]
    n_img = _remove(("rmi",), images, dry)
    shared = set(_names(("volume", "ls"), "{{.Name}}", f"label={LABEL_SHARED}"))
    vols = [v for v in _names(("volume", "ls"), "{{.Name}}", "dangling=true", f"label={LABEL}") if v not in shared]
    n_vol = _remove(("volume", "rm"), vols, dry)  # a dry run lists only the volumes free now
    if not (n_box or n_img or n_vol):
        return []
    verb = "would remove" if dry else "removed"
    return [f"docker: {verb} {n_box} containers, {n_img} images, {n_vol} volumes"]


def _quoted(name: str) -> str:
    return "'" + name.replace("'", "'\\''") + "'"


def legacy(dry: bool = False) -> Iterator[str]:
    """The resources of earlier versions by exact name (`LEGACY`): a line per found one with its owner (yielded before the
    removal), then one removal call per kind without `-f`; volumes named after a folder — a line with the command for the
    user, no removal."""
    def exists(name: str) -> bool:
        r = _docker("container", "inspect", "--format", "{{.Name}}", name)
        return r is not None and r.returncode == 0
    found = {"container": [n for n in LEGACY["container"] if exists(n)]}
    networks = {r[0] for r in _lines("network", "ls", "--format", "{{.Name}}") if r}
    volumes = [r[0] for r in _lines("volume", "ls", "--format", "{{.Name}}") if r]
    found["network"] = [n for n in LEGACY["network"] if n in networks]
    found["volume"] = [n for n in LEGACY["volume"] if n in volumes]
    found["image"] = [r[0] for repo in LEGACY_IMAGES
                      for r in _lines("images", "--format", "{{.Repository}}:{{.Tag}}", repo)
                      if r and r[0].rpartition(":")[0] == repo and not r[0].endswith(":<none>")]
    for kind, names in found.items():
        for n in names:
            owner = LEGACY_IMAGES[n.rpartition(":")[0]] if kind == "image" else LEGACY[kind][n]
            yield f"legacy: {kind} {n} — {owner}"
    total = sum(len(v) for v in found.values())
    if total and dry:
        yield f"legacy: would remove {total}"
    elif total:
        gone = (_remove(("rm",), found["container"], False) + _remove(("network", "rm"), found["network"], False)
                + _remove(("volume", "rm"), found["volume"], False) + _remove(("rmi",), found["image"], False))
        yield f"legacy: removed {gone} of {total} (a running or used one stays)"
    for n in volumes:
        if n.startswith(LEGACY_PREFIXES):
            yield f"legacy: volume {n} — named after a project folder, not removed; to remove it: docker volume rm {_quoted(n)}"


def _store() -> Path:
    return lock.lock_dir() / "machine-docker.json"


def _safe(fn, *args, **kw) -> list[str]:
    try:
        return fn(*args, **kw)
    except Exception:  # noqa: BLE001 — fail-open: a run does not stop for a cleanup
        return []


def maybe_clean(project: Path) -> list[str]:
    """At most once in `machine.MEASURE_S` (the moment is stored before the work, so parallel runs skip it): the records of
    ended runs (`created.idle`), then with `docker` answering — `clean` and the idle shared services
    (`created.idle_services`). Never raises: a run does not stop for a cleanup."""
    try:
        try:
            data = json.loads(_store().read_text(encoding="utf-8"))
            last = float(data.get("last_clean", 0))
        except (OSError, ValueError, AttributeError, TypeError):
            last = 0.0
        if time.time() - last < machine.MEASURE_S:
            return []
        machine.save(_store(), {"last_clean": time.time()})
        import created  # noqa: PLC0415 — it imports this module
        lines = _safe(created.idle, project=project)
        if not shutil.which("docker") or not docker_ok():
            return lines
        return [*_safe(clean, project), *lines, *_safe(created.idle_services, project=project)]
    except Exception:  # noqa: BLE001 — fail-open
        return []


def _gb(text: str) -> float:
    m = SIZE.match(text.strip())
    return float(m.group(1)) * UNITS[m.group(2).upper()] if m else 0.0


def room_hint() -> str | None:
    """«docker: N GB reclaimable — …» from `docker system df`; no `docker`, no answer in `TIMEOUT_S`, nothing reclaimable
    — None. The daemon is asked first: a hung one does not hold the disk refusal for the long call."""
    if not docker_ok():
        return None
    try:
        rows = _lines("system", "df", "--format", "{{.Type}}\t{{.Reclaimable}}")
        gb = sum(_gb(r[1]) for r in rows if len(r) > 1)
    except (ValueError, KeyError):
        return None
    return HINT.format(gb=round(gb, 1)) if gb >= 0.1 else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clean", help="remove the framework's Docker leftovers")
    c.add_argument("--project", default=".")
    c.add_argument("--task", help="also the stand's stopped labelled containers (jdi.run=<task> or project "
                   "jdi-<task>) at any age and its labelled images")
    c.add_argument("--dry", action="store_true", help="name what would be removed, remove nothing")
    c.add_argument("--legacy", action="store_true", help="the exact resources of earlier framework versions (by command)")
    sub.add_parser("room", help="the reclaimable space hint")
    a = ap.parse_args()
    if a.cmd == "room":
        hint = room_hint()
        if hint:
            print(hint)
        return 0
    if a.task is not None and not KEY.match(a.task):
        ap.error("--task: letters, digits, `_`, `.`, `-`")
    if a.legacy and a.task is not None:
        ap.error("--legacy takes no --task")
    if not docker_ok():
        print("docker: not available")
        return 0
    if a.legacy:
        for ln in legacy(a.dry):
            print(ln, flush=True)  # each resource is named before the removal
        return 0
    project = Path(a.project).resolve()
    lines = clean(project, a.task, a.dry)
    if not a.dry:
        import created  # noqa: PLC0415 — it imports this module
        lines += created.idle(project=project) + created.idle_services(project=project)
    for ln in lines:
        print(ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
