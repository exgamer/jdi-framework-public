"""One runner of `probe` slots of the dependency tools (`deps.outdated` — `outdated.py`, `deps.audit` — `audit.py`):
a slot command is `python3 {DF}/tools/deps/<tool>.py probe <format> -- <command>`; this module runs the project's slot
commands, parses each one's last JSON line, and runs a probe's own command with a timeout (the whole process group
killed past it) or a test output. No tool logic here — formats and parsers live in the tools.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
SKIP_DIRS = {"node_modules", "vendor", ".git", ".jdi"}


def run_cmd(cmd: list[str], cwd: Path, timeout: int):
    """(exit code, stdout, stderr); over the timeout the whole process group gets SIGTERM, then SIGKILL after a grace —
    children do not hang the read, and a `docker run --init` client forwards the SIGTERM to its container (a SIGKILL
    stops only the client: the container would go on)."""
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        for sig, grace in ((signal.SIGTERM, 15), (signal.SIGKILL, None)):
            try:
                os.killpg(p.pid, sig)
            except OSError:
                pass
            try:
                p.communicate(timeout=grace)
                break
            except subprocess.TimeoutExpired:
                continue
        raise
    return p.returncode, out, err


def modules_api():
    sys.path.insert(0, str(DF / "tools" / "modules"))
    sys.path.insert(0, str(DF / "tools" / "usage"))
    import manifest  # noqa: PLC0415
    import session  # noqa: PLC0415 — placeholder filling, as other slot runners
    return manifest, session


def deeper(folder: Path, name: str, depth: int = 3) -> list[str]:
    """Folders under `folder` (up to `depth` levels, not node_modules/vendor) holding the manifest `name`."""
    found = []
    for cur, dirs, files in os.walk(folder):
        rel = Path(cur).relative_to(folder)
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".") and len(rel.parts) < depth]
        if name in files and rel.parts:
            found.append(str(rel))
    return sorted(found)[:3]


JS_LOCKS = {"npm": "package-lock.json", "pnpm": "pnpm-lock.yaml", "yarn": "yarn.lock"}


def js_manager(root: Path) -> str:
    """The JS package manager of a folder by its lock file: pnpm, yarn, else npm."""
    return next((m for m in ("pnpm", "yarn") if (root / JS_LOCKS[m]).is_file()), "npm")


def js_skip(fmt: str, root: Path) -> dict | None:
    """A JS probe (npm, pnpm, yarn) of a package manager the folder does not use — a quiet skip (`slot_results` notes
    nothing: the folder's own manager's probe speaks); npm without package.json — its usual skip."""
    if fmt not in JS_LOCKS or (fmt == "npm" and not (root / "package.json").is_file()):
        return None
    if not (root / "package.json").is_file() or js_manager(root) != fmt:
        return {"status": "skip", "quiet": True, "reason": f"the folder's package manager — {js_manager(root)}"}
    return None


def slot_results(project: Path, sub: str, slot: str, manifests: dict, timeout: int,
                 add: tuple = ()) -> tuple[list[dict] | None, list[str]]:
    """The one runner of a `probe` slot (`deps.outdated`, `deps.audit`): each command in the project root or `sub`, its
    last JSON line parsed; (results not skipped — None when nothing ran, notes: «not run» for a failed command, a skip
    with the folder where the manifest was found deeper). `manifests` — format → manifest file name; `add` — modules
    beyond the project's (`manifest.project_slot`)."""
    manifest, session = modules_api()
    work = project / sub if sub else project
    try:
        cmds = [session.fill(c, project) for c in manifest.project_slot(project, slot, add)]
    except Exception as e:  # noqa: BLE001 — no module list or manifests: nothing to run
        return None, [f"not run — modules: {e}"]
    if not cmds:
        return None, [f"not run — no slot {slot} in the project modules"]
    results, notes = [], []
    for c in cmds:
        try:
            _, out, _ = run_cmd(shlex.split(c), work, timeout + 30)
            res = json.loads((out.strip().splitlines() or ["{}"])[-1])
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            notes.append(f"not run: {c.split()[0]} — {e}")
            continue
        fmt = res.get("format", "?")
        if res.get("status") == "skip" and res.get("quiet"):  # another package manager's probe (`js_skip`)
            continue
        if res.get("status") == "skip":
            name = manifests.get(fmt, "manifest")
            hint = deeper(work, name)
            notes.append(f"not run: {fmt} — no {name} in {sub or 'the project root'}"
                         + (f" (found in {', '.join(hint)}: --sub <dir>)" if hint else ""))
            continue
        results.append(res)
    return results, notes


def command_output(cmd: list[str], root: Path, ok_codes: tuple, fake_var: str, exit_var: str,
                   timeout: int) -> tuple[str | None, str]:
    """(the command's output, or None; the reason it did not run): a test output from `fake_var`/`exit_var`, else the
    command when its tool exists; an exit code outside `ok_codes` — not run with the first line of stderr."""
    fake = os.environ.get(fake_var)
    if fake is not None:
        out, code, err = Path(fake).read_text(encoding="utf-8"), int(os.environ.get(exit_var, "0")), ""
    else:
        if not cmd or not shutil.which(cmd[0]):
            return None, f"{cmd[0] if cmd else 'command'} not found"
        try:
            code, out, err = run_cmd(cmd, root, timeout)
        except subprocess.TimeoutExpired:
            return None, f"over {timeout} s"
    if code not in ok_codes:
        return None, f"exit {code}: {(err.strip().splitlines() or [f'exit {code}'])[0][:160]}"
    return out, ""
