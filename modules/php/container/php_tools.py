"""PHP tools in Docker — one place for the framework's container runs over a PHP repository (Larastan of a framework
module above php, composer-unused — `../lint/composer_unused_scan.py`, test coverage — `coverage.py` here): the image, `docker run`, the
dependency install and a failed step's report.

- `image()` — `php-tools.Dockerfile` next to this file (composer:2, the extensions a boot needs, pcov), built when
  missing and tagged by the file's hash;
- `docker(image, mounts, workdir, cmd, extra)` — `docker run --rm --init` labelled `jdi.run=php-tools` (`tools/machine/containers.py`), at most `DF_CPUS` CPUs (default a quarter of
  the cores); on Linux as the calling user (files in `vendor/` stay theirs); `--init` — a SIGTERM to the client (a
  caller's timeout, `tools/deps/slot.py` `run_cmd`) stops the container too, not only the client; the image's
  entrypoint cleared (`--entrypoint ""`): composer:2's does not reroute the command (`php …` read as an abbreviation of a
  repository's composer script `phpstan`, `-d` — as composer's working folder);
- `boot_env()` — throwaway values of the secrets a Laravel boot reads (`APP_KEY`, `JWT_SECRET`), generated per run: the
  boot needs them, the repository's real ones never reach the container;
- `install(app, image, host, cache, root)` — `composer install --no-scripts --no-plugins --no-interaction
  --ignore-platform-reqs` (writes `vendor/` into the project folder, runs none of the repository's code) in the
  container, the repository `root` mounted (composer `path` repositories `../pkg` resolve): the composer cache — the user cache folder,
  `COMPOSER_AUTH` of the environment passed, the host's `auth.json` mounted read-only (neither printed); `host` — by the
  host's composer instead (its SSH keys reach private git packages; only on the user's «yes» for this repository: a
  repository's `composer.json`, `composer.lock` or committed `vendor/` can make composer write outside the clone); a
  dist download refused (404, 403 — a private source serves no archives) — once more with `--prefer-source` (a git
  clone of the package: the host's keys or `COMPOSER_AUTH` reach it);
- `failed(step, proc)` — stderr: the last lines, then the step and the cause (the last line — `tools/scan/scan.py`
  writes it as the «not run» reason); returns 3.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "machine"))
import containers  # noqa: E402 — the run label: one source with the cleanup

DOCKERFILE = Path(__file__).with_name("php-tools.Dockerfile")
INSTALL = ["composer", "install", "--no-scripts", "--no-plugins", "--no-interaction", "--ignore-platform-reqs",
           "--no-progress", "--prefer-dist"]
DIST_REFUSED = re.compile(r"HTTP/[\d.]+ 40[34]|could not be (?:downloaded|accessed)|Failed to download", re.I)


def boot_env() -> tuple[str, ...]:
    """`-e` pairs of throwaway boot secrets (module docstring)."""
    key = "base64:" + base64.b64encode(secrets.token_bytes(32)).decode()
    return ("-e", f"APP_KEY={key}", "-e", f"JWT_SECRET={secrets.token_hex(32)}")


def cache_dir(name: str) -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "jdi" / name


def cpus() -> str:
    """Parallelism of the run — `DF_CPUS` (`selfcheck.py run` sets it), default a quarter of the cores."""
    return os.environ.get("DF_CPUS") or str(max(1, (os.cpu_count() or 4) // 4))


def docker(image: str, mounts: dict[Path, str], workdir: str, cmd: list[str],
           extra: tuple = ()) -> subprocess.CompletedProcess:
    args = ["docker", "run", "--rm", *containers.run_labels("php-tools"), "--init", "--cpus", cpus(), *extra, "-e", "COMPOSER_CACHE_DIR=/composer", "-e", "COMPOSER_ALLOW_SUPERUSER=1",
            "-w", workdir, "--entrypoint", ""]
    if sys.platform.startswith("linux"):
        args += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    for host, inside in mounts.items():
        args += ["-v", f"{host}:{inside}"]
    return subprocess.run([*args, image, *cmd], capture_output=True, text=True, check=False)


def image() -> tuple[str, subprocess.CompletedProcess | None]:
    """The image of `php-tools.Dockerfile`, tagged by its hash: built when missing; (tag, the failed build or None)."""
    tag = "jdi-php-tools:" + hashlib.sha256(DOCKERFILE.read_bytes()).hexdigest()[:12]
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


def install(app: Path, img: str, host: bool, cache: Path, root: Path | None = None) -> subprocess.CompletedProcess:
    """`composer install` without the repository's scripts and plugins into `app/vendor/` (module docstring); `root` —
    the repository folder holding `app` (default `app`)."""
    p = _install(app, img, host, cache, root, INSTALL)
    if p.returncode and DIST_REFUSED.search(p.stderr + p.stdout):  # a private source serves no archives
        q = _install(app, img, host, cache, root, [x for x in INSTALL if x != "--prefer-dist"] + ["--prefer-source"])
        if q.returncode:  # both failed: the dist refusal stays in the report
            q.stderr = f"{p.stderr.strip()}\n--prefer-source:\n{q.stderr}"
        return q
    return p


def _install(app: Path, img: str, host: bool, cache: Path, root: Path | None, cmd: list[str]) -> subprocess.CompletedProcess:
    (cache / "composer").mkdir(parents=True, exist_ok=True)
    if host and shutil.which("composer"):  # the host's keys reach private packages
        return subprocess.run(cmd, cwd=app, capture_output=True, text=True, check=False)
    root = root or app
    mounts = {root: "/repo", cache / "composer": "/composer"}
    auth = composer_home() / "auth.json"
    if auth.is_file():
        mounts[auth] = "/composer/auth.json:ro"
    return docker(img, mounts, "/repo/" + app.relative_to(root).as_posix(), cmd,
                  ("-e", "COMPOSER_AUTH") if os.environ.get("COMPOSER_AUTH") else ())


def failed(step: str, p: subprocess.CompletedProcess) -> int:
    lines = [x.strip() for x in (p.stderr + p.stdout).splitlines() if x.strip()]
    cause = next((x for x in reversed(lines) if any(w in x.lower() for w in ("error", "failed", "not found", "exception"))),
                 lines[-1] if lines else "")
    print("\n".join(lines[-15:]), file=sys.stderr)
    print(f"{step}: exit {p.returncode}: {cause[:300]}", file=sys.stderr)  # last: a caller's «not run» reads the last line
    return 3
