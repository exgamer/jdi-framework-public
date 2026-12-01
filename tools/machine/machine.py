#!/usr/bin/env python3
"""The machine's room for a heavy step: disk, load, memory, the project's `.jdi/tmp` and the stacks' build caches.

  machine.py check [--project P] [--kind run|agent] [--no-wait]   — print the lines, exit 0 (go) or 2 (refused)

Also a library: `before_heavy(project, kind)` — what `selfcheck.py`, the other heavy runs and the agent hook call before a heavy step.
Order: `.jdi/tmp` trim, the analyzers' cache and stale copy locks trim (`cache_trim`, once in ten minutes, over
`machine.lint_cache_gb` and `machine.tmp_days`), build cache check, the framework's Docker leftovers and what ended runs left (`containers.maybe_clean`,
once in ten minutes; kind `run`), disk (under `machine.disk_stop_gb` free — refuse, code 2, the line names `containers.py clean` with the
reclaimable size), room (load above cores × `machine.load_wait_x`, memory pressure — wait up to `machine.wait_min`, then
go with a line).
Kind `agent` (the agent start hook) skips the trim, the caches and Docker; with `wait=False` it only names the reason.

Thresholds — section `machine` of `.jdi/settings.json` (`DEFAULTS` below), then the old `parallel_watch` keys.
Test overrides: `DF_MACHINE=cores,mem_gb,load` (the memory field is read by `mem_gb`), `DF_DISK_GB=<free GB of every path>`,
`DF_MEMORY=normal|warn|critical|none` (`none` — a platform without a measurement).
Exit: 0 — go; 2 — refused (disk).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows: no file locks, a file in use is not told from a free one
    fcntl = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "modules"))
sys.path.insert(0, str(ROOT / "tools" / "usage"))
sys.path.insert(0, str(HERE))
import lock  # noqa: E402 — the machine queue's owner: the lock and state folder

DEFAULTS = {"disk_stop_gb": 10, "disk_warn_gb": 15, "load_wait_x": 1.0, "load_warn_x": 2, "memory_wait": "warn",
            "mem_wait_pct": 10, "wait_min": 30, "cache_gb": 30, "tmp_gb": 2, "tmp_days": 14, "narrow_min": 5,
            "service_idle_h": 24, "lint_cache_gb": 5}
OLD_KEYS = {"disk_gb": "disk_warn_gb", "load_x": "load_warn_x", "cache_gb": "cache_gb"}  # `parallel_watch` → `machine`
POLL_S = 30  # the wait loop's step (a proof sets it small)
LIVE_S = 3600  # a file younger than this is a live run's
MEASURE_S = 600  # a cache size is measured again after this
LEVELS = {"normal": 0, "warn": 1, "critical": 2}
MACOS_LEVELS = {1: "normal", 2: "warn", 4: "critical"}


def mem_gb() -> float | None:
    """Available memory in GB (`DF_MACHINE=cores,GB,load` second field overrides), None if unknown: what a new stage's room
    needs (`facts` gives pressure, not GB)."""
    fake = os.environ.get("DF_MACHINE")
    if fake:
        try:
            return float(fake.split(",")[1])
        except (IndexError, ValueError):
            pass
    try:
        info = Path("/proc/meminfo").read_text()
        return int(re.search(r"^MemAvailable:\s+(\d+)", info, re.M).group(1)) / 2**20
    except (OSError, AttributeError):
        pass
    try:  # macOS: free, inactive, speculative and purgeable pages are available to a new process
        out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout
        page = int(re.search(r"page size of (\d+)", out).group(1))
        pages = sum(int(re.search(rf"^Pages {k}:\s+(\d+)", out, re.M).group(1))
                    for k in ("free", "inactive", "speculative", "purgeable"))
        return pages * page / 2**30
    except (OSError, AttributeError, ValueError, subprocess.SubprocessError):
        return None


def thresholds(project: Path) -> dict:
    """`machine` of the settings, then the old `parallel_watch` keys, then `DEFAULTS`; a value of a wrong type — the default."""
    import settings  # noqa: PLC0415
    out = dict(DEFAULTS)
    old = settings.section(project, "parallel_watch")
    new = settings.section(project, "machine")
    for src in ({OLD_KEYS[k]: v for k, v in old.items() if k in OLD_KEYS}, new):
        for k, v in src.items():
            if k not in DEFAULTS:
                continue
            if k == "memory_wait":
                if v in LEVELS:
                    out[k] = v
            elif isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
                out[k] = v
    return out


def _existing(p: Path) -> Path | None:
    p = Path(p)
    while not p.exists():
        if p.parent == p:
            return None
        p = p.parent
    return p


def _memory() -> dict:
    fake = os.environ.get("DF_MEMORY")
    if fake:
        return {"level": fake if fake in LEVELS else None, "pct": None, "how": "DF_MEMORY" if fake in LEVELS else "none"}
    try:
        info = Path("/proc/meminfo").read_text()
        avail = int(re.search(r"^MemAvailable:\s+(\d+)", info, re.M).group(1))
        total = int(re.search(r"^MemTotal:\s+(\d+)", info, re.M).group(1))
        return {"level": None, "pct": 100.0 * avail / total, "how": "MemAvailable"}
    except (OSError, AttributeError, ValueError, ZeroDivisionError):
        pass
    try:  # macOS: one short process
        out = subprocess.run(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], capture_output=True, text=True,
                             timeout=2).stdout.strip()
        if int(out) in MACOS_LEVELS:
            return {"level": MACOS_LEVELS[int(out)], "pct": None, "how": "kern.memorystatus_vm_pressure_level"}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return {"level": None, "pct": None, "how": "none"}


def facts(paths: list[Path]) -> dict:
    """{"cores", "load", "memory": {"level", "pct", "how"}, "disk": {path: free GB}}."""
    cores, load = os.cpu_count() or 4, None
    try:
        load = os.getloadavg()[0]
    except (OSError, AttributeError):
        pass
    fake = os.environ.get("DF_MACHINE")
    if fake:
        c, _, ld = fake.split(",")
        cores, load = int(c), float(ld)
    disk = {}
    fake_disk = os.environ.get("DF_DISK_GB")
    for p in paths:
        if fake_disk:
            disk[str(p)] = float(fake_disk)
            continue
        e = _existing(p)
        try:
            disk[str(p)] = shutil.disk_usage(e).free / 2**30 if e else None
        except OSError:
            disk[str(p)] = None
    return {"cores": cores, "load": load, "memory": _memory(), "disk": {k: v for k, v in disk.items() if v is not None}}


def room(project: Path, f: dict | None = None) -> str | None:
    """The reason to wait, or None."""
    t = thresholds(project)
    f = f or facts([])
    if f["load"] is not None and f["load"] > f["cores"] * float(t["load_wait_x"]):
        return f"load {f['load']:.1f} on {f['cores']} cores (machine.load_wait_x {float(t['load_wait_x']):g})"
    m = f["memory"]
    if m["level"] is not None and LEVELS[m["level"]] >= max(1, LEVELS[t["memory_wait"]]):
        return f"memory pressure {m['level']}"
    if m["pct"] is not None and m["pct"] < float(t["mem_wait_pct"]):
        return f"memory available {m['pct']:.0f}% (machine.mem_wait_pct {t['mem_wait_pct']:g})"
    return None


def _flocked(p: Path) -> bool:
    if fcntl is None:
        return False
    try:
        with open(p, "rb") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(fh, fcntl.LOCK_UN)
    except OSError:
        return True
    return False


def tmp_trim(project: Path) -> list[str]:
    """The whole `.jdi/tmp` root: files older than `tmp_days` go, then the oldest until it is within `tmp_gb`; a file
    younger than an hour or held by a lock stays. State lives in `.jdi/state/` and is never trimmed."""
    from workdir import WORK  # noqa: PLC0415
    top = Path(project) / WORK / "tmp"
    roots = [top] if top.is_dir() else []
    if not roots:
        return []
    t = thresholds(project)
    now = time.time()
    files = []
    young_dirs = set()  # folders younger than LIVE_S before any removal: a fresh run folder of another run stays
    for root in roots:
        for d, _, names in os.walk(root):
            try:
                if now - Path(d).stat().st_mtime < LIVE_S:
                    young_dirs.add(d)
            except OSError:
                pass
            for n in names:
                p = Path(d) / n
                try:
                    st = p.lstat()
                except OSError:
                    continue
                files.append((st.st_mtime, st.st_size, p))
    total = sum(s for _, s, _ in files)
    limit = float(t["tmp_gb"]) * 2**30
    cutoff = now - float(t["tmp_days"]) * 86400
    removed, freed = 0, 0
    for mtime, size, p in sorted(files, key=lambda x: x[0]):
        if now - mtime < LIVE_S or (mtime >= cutoff and total <= limit):
            continue
        if not p.is_symlink() and _flocked(p):
            continue
        try:
            p.unlink()
        except OSError:
            continue
        total -= size
        freed += size
        removed += 1
    for root in roots:
        for d, _, _ in os.walk(root, topdown=False):
            if Path(d) != root and d not in young_dirs:
                try:
                    os.rmdir(d)  # only an empty folder older than LIVE_S goes
                except OSError:
                    pass
    return [f"tmp: removed {removed} old files ({freed / 2**30:.1f} GB) from .jdi/tmp "
            f"(machine.tmp_gb {t['tmp_gb']:g}, machine.tmp_days {t['tmp_days']:g})"] if removed else []


def _slot(project: Path) -> list[dict]:
    """Rows of slot `machine.cache` of the project's modules: {"path", "clean"[, "limit_gb", "trim"]}."""
    try:
        from manifest import project_slot  # noqa: PLC0415
        import session  # noqa: PLC0415
        cmds = [session.fill(c, project) for c in project_slot(project, "machine.cache")]
    except Exception:  # noqa: BLE001 — no module list or manifests: no slot
        return []
    rows = []
    for c in cmds:
        try:
            r = subprocess.run(c, shell=True, cwd=project, capture_output=True, text=True, timeout=30)
            d = json.loads(r.stdout.strip().splitlines()[-1])
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            continue
        if isinstance(d, dict) and d.get("path") and d.get("clean"):
            rows.append(d)
    return rows


def size_gb(path: str) -> float | None:
    """The cache size from `machine-cache.json`, measured again when older than ten minutes (`du`, 5 s at most)."""
    store = lock.lock_dir() / "machine-cache.json"
    try:
        data = json.loads(store.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    e = data.get(path) if isinstance(data.get(path), dict) else {}
    if e and time.time() - float(e.get("at", 0)) < MEASURE_S:
        return float(e["gb"])
    try:
        out = subprocess.run(["du", "-sk", path], capture_output=True, text=True, timeout=5).stdout
        gb = int(out.split()[0]) / 2**20
    except subprocess.TimeoutExpired:
        return float(e["gb"]) if e else None
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None
    data[path] = {"gb": gb, "at": time.time()}
    save(store, data)
    return gb


def save(store: Path, data: dict) -> None:
    try:
        store.parent.mkdir(parents=True, exist_ok=True)
        tmp = store.with_name(f"{store.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, store)
    except OSError:
        pass


def cache_check(project: Path) -> list[str]:
    """A stack cache over its `limit_gb` with a `trim` command — the trim runs (60 s at most) and a line says so; without
    `trim` or `limit_gb` — nothing (the watch reports the size)."""
    out = []
    for d in _slot(project):
        if not d.get("trim") or not d.get("limit_gb") or not Path(d["path"]).is_dir():
            continue
        gb = size_gb(d["path"])
        if gb is None or gb <= float(d["limit_gb"]):
            continue
        try:
            import session  # noqa: PLC0415
            r = subprocess.run(session.fill(d["trim"], project), shell=True, cwd=project, capture_output=True, text=True,
                               timeout=60)
            note = "trimmed" if r.returncode == 0 else f"trim failed (exit {r.returncode})"
        except (OSError, subprocess.SubprocessError):
            note = "trim did not finish in 60 s"
        store = lock.lock_dir() / "machine-cache.json"
        try:
            data = json.loads(store.read_text(encoding="utf-8"))
            data.pop(d["path"], None)  # measured again next time
            save(store, data)
        except (OSError, ValueError, AttributeError):
            pass
        out.append(f"cache: {d['path']} {gb:.1f} GB > {float(d['limit_gb']):g} GB — {note} (`{d['trim']}`)")
    return out


def cache_trim(project: Path, now: float | None = None) -> list[str]:
    """The analyzers' cache (`lint.trim_cache`, `machine.lint_cache_gb`) and the stale copy locks (`lock.trim_stale`),
    at most once in `MEASURE_S` (the mtime of `~/.cache/jdi-lint/.trimmed`). Fail-open: any error — no line.
    One line `cache: …` or nothing."""
    try:
        sys.path.insert(0, str(ROOT / "tools" / "lint"))
        import lint  # noqa: PLC0415 — heavy import, only here
        now = time.time() if now is None else now
        marker = lint.CACHE / ".trimmed"
        try:
            if now - marker.stat().st_mtime < MEASURE_S:
                return []
        except OSError:
            pass
        if not lint.CACHE.is_symlink():
            lint.CACHE.mkdir(parents=True, exist_ok=True)
            marker.touch()
            os.utime(marker, (now, now))
        t = thresholds(project)
        parts = lint.trim_cache(float(t["lint_cache_gb"]), float(t["tmp_days"]), now)
        gone = lock.trim_stale(float(t["tmp_days"]), now)
        if gone:
            parts.append(f"locks: removed {len(gone)}")
        return [f"cache: {'; '.join(parts)}"] if parts else []
    except Exception:  # noqa: BLE001 — a trim never stops a run
        return []


def _paths(project: Path, paths: list[Path] | None) -> list[Path]:
    return list(paths) if paths else [Path(project), Path(tempfile.gettempdir()), lock.lock_dir()]


def before_heavy(project: Path, kind: str, paths: list[Path] | None = None, wait: bool = True) -> tuple[int, list[str]]:
    """(0 go | 2 refused, lines). Kind `run` — a check run, `agent` — an agent start (no trim, no caches). Under a held
    machine slot of a live ancestor the run does not wait for room again (the parent waits for the child); disk still counts."""
    import containers  # noqa: PLC0415 — it imports this module's constants: not at the top
    project = Path(project)
    t = thresholds(project)
    lines = []
    if kind != "agent":
        lines += tmp_trim(project)
        lines += cache_trim(project)
        lines += cache_check(project)
        lines += containers.maybe_clean(project)
    f = facts(_paths(project, paths))
    stop = float(t["disk_stop_gb"])
    low = [(p, gb) for p, gb in f["disk"].items() if gb < stop]
    if low:
        p, gb = min(low, key=lambda x: x[1])
        clean = [d["clean"] for d in _slot(project)] + ["`.jdi/tmp`"]
        hint = containers.room_hint() if kind != "agent" else None  # the agent hook makes no Docker call
        if hint:
            clean.append(hint)
        return 2, [f"disk: {p} — {gb:.1f} GB free, under {stop:g} (machine.disk_stop_gb); free space: {', '.join(clean)}"]
    if f["memory"]["how"] == "none":
        lines.append(f"memory not measured: {sys.platform}")
    why = room(project, f)
    if not why:
        return 0, lines
    if not wait or lock.nested():
        return 0, [*lines, f"machine busy: {why}"]
    limit = float(t["wait_min"]) * 60
    start = time.time()
    print(f"machine busy: {why} — waiting up to {float(t['wait_min']):g} min", file=sys.stderr, flush=True)
    while time.time() - start < limit:
        time.sleep(min(POLL_S, max(0.0, limit - (time.time() - start))))
        f = facts(_paths(project, paths))
        now = room(project, f)
        if not now:
            return 0, [*lines, f"waited {(time.time() - start) / 60:.1f} min: {why}"]
        why = now
    return 0, [*lines, f"still busy after machine.wait_min — running anyway: {why}"]


def agent_room(project: Path) -> tuple[str | None, str | None]:
    """The check before a role launch in any environment: (refusal text | None, note | None). No trim, no caches, no
    waiting. The disk under the threshold — the refusal line; load or memory over it — a note for the model."""
    code, lines = before_heavy(Path(project), "agent", wait=False)
    text = "; ".join(lines)
    if code == 2:
        return text, None
    if any(x.startswith("machine busy:") for x in lines):
        return None, f"{text} — do not start more agents in parallel until it drops"
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("agent", help="the room for a role launch: one JSON line {deny, note}")
    g.add_argument("--project", default=".")
    c = sub.add_parser("check", help="the room for a heavy step")
    c.add_argument("--project", default=".")
    c.add_argument("--kind", choices=("run", "agent"), default="run")
    c.add_argument("--no-wait", action="store_true")
    a = ap.parse_args()
    if a.cmd == "agent":
        try:
            deny, note = agent_room(Path(a.project).resolve())
            out = {"deny": deny, "note": note}
        except Exception:  # noqa: BLE001 — a failed check must not stop a launch
            out = {}
        print(json.dumps(out, ensure_ascii=False))
        return 0
    code, lines = before_heavy(Path(a.project).resolve(), a.kind, wait=not a.no_wait)
    for ln in lines:
        print(ln)
    return code


if __name__ == "__main__":
    sys.exit(main())
