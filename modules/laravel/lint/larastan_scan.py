#!/usr/bin/env python3
"""Larastan over a Laravel application in Docker (the analysis — always in a container) — the `larastan` scanner of `../scanners.json`
(`tools/scan/scan.py` runs it only with the permission to run the repository's code and the network permission).

  larastan_scan.py <app dir> [--image IMAGE] [--host-composer]
      1. `composer install --no-scripts --no-plugins --no-interaction --ignore-platform-reqs` in the folder (writes
         `vendor/`, runs none of the repository's code) in the container: the composer cache — the user cache folder;
         `COMPOSER_AUTH` of the environment passed, the host's `auth.json` mounted read-only (neither printed);
         `--host-composer` — by the host's composer instead (its SSH keys reach private git packages; only on the
         user's «yes» for this repository: a repository's `composer.json`, `composer.lock` or committed `vendor/` can
         make composer write outside the clone);
      2. Larastan: the project's own (`vendor/larastan/larastan`, `vendor/nunomaduro/larastan`), else a tool copy
         installed once into the user cache folder (`$XDG_CACHE_HOME` or `~/.cache`, `jdi/larastan/tool-<major>-laravel<N>`),
         its major by `laravel/framework` of `composer.lock` (MAJORS), the framework pinned to the application's
         Laravel major (the tool's autoloader loads first);
      3. phpstan with a generated config (the Larastan extension, level 5, the folder `app/`, none — `src/`,
         `--error-format=json`) — the step that boots the application: no network, the tool copy and the config
         mounted read-only, the cache folder not mounted (the repository's code cannot change the shared copy).
      Prints phpstan's JSON with paths from the app folder. Exit: 0 — analysed (findings or not); 2 — bad arguments or
      no `app/`; 3 — a step failed or phpstan reported only general errors (the application did not boot — not run,
      never «0 findings»); stderr — the step, the cause and the last lines.
Image — `larastan.Dockerfile` next to this script (composer:2 plus the extensions a Laravel boot needs), built once and
tagged by the file's hash; `--image` — another. On Linux the container runs as the calling user (files in `vendor/`
stay theirs).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LEVEL = 5
# lowest Laravel (major, minor) of a Larastan major and its package; unknown — the first
MAJORS = ((11, 15, "larastan/larastan:^3"), (9, 0, "larastan/larastan:^2"), (0, 0, "nunomaduro/larastan:^1"))
OWN = ("vendor/larastan/larastan", "vendor/nunomaduro/larastan")
DOCKERFILE = Path(__file__).with_name("larastan.Dockerfile")


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "jdi" / "larastan"


def larastan_major(app: Path) -> tuple[str, int | None]:
    """(the Larastan package for the application's Laravel, the Laravel major — None when unknown)."""
    try:
        lock = json.loads((app / "composer.lock").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return MAJORS[0][2], None
    ver = next((p.get("version", "") for p in lock.get("packages") or [] if p.get("name") == "laravel/framework"), "")
    nums = [int(x) for x in ver.lstrip("v").split(".")[:2] if x.isdigit()]
    if len(nums) < 2:
        return MAJORS[0][2], None
    return next(m for lo_major, lo_minor, m in MAJORS if (nums[0], nums[1]) >= (lo_major, lo_minor)), nums[0]


def docker(image: str, mounts: dict[Path, str], workdir: str, cmd: list[str],
           extra: tuple = ()) -> subprocess.CompletedProcess:
    args = ["docker", "run", "--rm", *extra, "-e", "COMPOSER_CACHE_DIR=/composer", "-e", "COMPOSER_ALLOW_SUPERUSER=1",
            "-w", workdir]
    if sys.platform.startswith("linux"):
        args += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    for host, inside in mounts.items():
        args += ["-v", f"{host}:{inside}"]
    return subprocess.run([*args, image, *cmd], capture_output=True, text=True, check=False)


def image() -> tuple[str, subprocess.CompletedProcess | None]:
    """The image of `larastan.Dockerfile`, tagged by its hash: built when missing; (tag, the failed build or None)."""
    tag = "jdi-larastan:" + hashlib.sha256(DOCKERFILE.read_bytes()).hexdigest()[:12]
    if subprocess.run(["docker", "image", "inspect", tag], capture_output=True, check=False).returncode == 0:
        return tag, None
    p = subprocess.run(["docker", "build", "-q", "-t", tag, "-f", str(DOCKERFILE), str(DOCKERFILE.parent)],
                       capture_output=True, text=True, check=False)
    return tag, p if p.returncode else None


def composer_home() -> Path:
    if os.environ.get("COMPOSER_HOME"):
        return Path(os.environ["COMPOSER_HOME"])
    xdg = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "composer"
    return xdg if xdg.is_dir() else Path.home() / ".composer"



def failed(step: str, p: subprocess.CompletedProcess) -> int:
    lines = [x.strip() for x in (p.stderr + p.stdout).splitlines() if x.strip()]
    cause = next((x for x in reversed(lines) if any(w in x.lower() for w in ("error", "failed", "not found", "exception"))),
                 lines[-1] if lines else "")
    print(f"{step}: exit {p.returncode}: {cause[:300]}", file=sys.stderr)
    print("\n".join(lines[-15:]), file=sys.stderr)
    return 3


def main() -> int:
    ap = argparse.ArgumentParser(description="Larastan over a Laravel application in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--image", help="an image with PHP and composer instead of larastan.Dockerfile's")
    ap.add_argument("--host-composer", action="store_true", help="composer install by the host's composer (its keys "
                    "reach private packages) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    app = Path(a.dir).resolve()
    paths = [p for p in ("app", "src") if (app / p).is_dir()][:1]
    if not app.is_dir() or not paths:
        print(f"no app/ or src/ in {app}", file=sys.stderr)
        return 2
    cache = cache_dir()
    (cache / "composer").mkdir(parents=True, exist_ok=True)
    if not a.image:
        a.image, built = image()
        if built is not None:
            return failed("docker build larastan.Dockerfile", built)
    install = ["composer", "install", "--no-scripts", "--no-plugins", "--no-interaction", "--ignore-platform-reqs",
               "--no-progress", "--prefer-dist"]
    if a.host_composer and shutil.which("composer"):  # the host's keys reach private packages
        p = subprocess.run(install, cwd=app, capture_output=True, text=True, check=False)
    else:
        mounts = {app: "/app", cache / "composer": "/composer"}
        auth = composer_home() / "auth.json"
        if auth.is_file():
            mounts[auth] = "/composer/auth.json:ro"
        p = docker(a.image, mounts, "/app", install,
                   ("-e", "COMPOSER_AUTH") if os.environ.get("COMPOSER_AUTH") else ())
    if p.returncode:
        return failed("composer install", p)
    mounts: dict[Path, str] = {app: "/app"}
    own = next((o for o in OWN if (app / o / "extension.neon").is_file()), None)
    if own and (app / "vendor/bin/phpstan").is_file():
        ext, phpstan = f"/app/{own}/extension.neon", "/app/vendor/bin/phpstan"
    else:
        major, laravel = larastan_major(app)
        # the tool's autoloader loads first: its illuminate/* — the application's Laravel major, one copy per major
        tool = cache / f"tool-{major.rsplit('^', 1)[1]}-laravel{laravel if laravel is not None else 'x'}"
        tool.mkdir(exist_ok=True)
        if not (tool / "vendor/bin/phpstan").is_file():  # no repository code here: only the tool folder is mounted
            pin = [f"laravel/framework:^{laravel}.0"] if laravel is not None else []
            p = docker(a.image, {tool: "/tool", cache / "composer": "/composer"}, "/tool",
                       ["composer", "require", "--no-interaction", "--no-progress", "--ignore-platform-reqs", major, *pin])
            if p.returncode:
                return failed("composer require larastan", p)
        mounts[tool] = "/tool:ro"
        ext, phpstan = f"/tool/vendor/{major.split(':')[0]}/extension.neon", "/tool/vendor/bin/phpstan"
    with tempfile.TemporaryDirectory(prefix="jdi-larastan-") as tmp:
        (Path(tmp) / "phpstan.neon").write_text(f"includes:\n  - {ext}\nparameters:\n  level: {LEVEL}\n  paths:\n"
                                                + "".join(f"    - /app/{x}\n" for x in paths)
                                                + "  tmpDir: /tmp/phpstan\n", encoding="utf-8")
        mounts[Path(tmp)] = "/cfg:ro"
        p = docker(a.image, mounts, "/app", ["php", "-d", "memory_limit=2G", phpstan, "analyse", "-c",
                                             "/cfg/phpstan.neon", "--error-format=json", "--no-progress",
                                             "--no-interaction", "--autoload-file", "/app/vendor/autoload.php"],
                   ("--network", "none"))
    try:
        data = json.loads(p.stdout or "")
    except ValueError:
        return failed("phpstan", p)
    general = [str(e) for e in data.get("errors") or []]
    if general and not data.get("files"):  # the application did not boot: nothing analysed — not «0 findings»
        print(f"phpstan: general errors only — not analysed: {general[0][:300]}", file=sys.stderr)
        print("\n".join(general[1:15]), file=sys.stderr)
        return 3
    for e in general[:5]:
        print(f"phpstan general error: {e[:300]}", file=sys.stderr)
    data["files"] = {k.removeprefix("/app/"): v for k, v in (data.get("files") or {}).items()}
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
