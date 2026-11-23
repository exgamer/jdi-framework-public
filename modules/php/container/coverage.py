#!/usr/bin/env python3
"""Test coverage of a PHP repository in Docker — slot `test.coverage.docker` of the php module (`tools/audit/audit.py
coverage --docker`: only a repository whose code the user let run in a container).

  coverage.py <repository> [--image IMAGE] [--host-deps]
      Projects — the repository root and its subfolders (depth 2) with `composer.json` and `phpunit.xml`,
      `phpunit.xml.dist` or `phpunit.dist.xml`; per project:
      1. `composer install` without the repository's scripts and plugins (`php_tools.py` `install`: in the container;
         `--host-deps` — by the host's composer, only on the user's «yes» for this repository);
      2. phpunit with pcov in the container: no network, the repository mounted read-only and copied to `/tmp/app`
         inside the container (a framework writes its caches — Laravel `bootstrap/cache`, `storage/`; `/tmp` — writable
         by the calling user on Linux; composer `path` repositories `../pkg` resolve), the clover report — into a
         temporary folder, no result cache (`--do-not-cache-result`).
      Symlinked folders are not projects (a link out of the clone would be mounted).
      The last stdout line — the total over the projects, statements-weighted: «NN.N%», with «; tests failed in: …»
      when a run failed but wrote its report (an integration test without its server — the coverage of what ran).
      Exit: 0 — measured; 2 — no PHP project with phpunit; 3 — no project measured (stderr — the step and the cause).
Image — `php-tools.Dockerfile` (`php_tools.py` `image`); `--image` — another with PHP, composer and pcov.
"""
from __future__ import annotations

import argparse
import shlex
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import php_tools  # noqa: E402 — the image, docker run, composer install

CONFIGS = ("phpunit.xml", "phpunit.xml.dist", "phpunit.dist.xml")
SKIP = {"vendor", "node_modules", ".git"}


def projects(root: Path) -> list[Path]:
    """The root and subfolders to depth 2 with composer.json and a phpunit config."""
    found = []
    for d in [root, *root.glob("*"), *root.glob("*/*")]:
        if d.is_dir() and not d.is_symlink() and d.resolve().is_relative_to(root) \
                and not SKIP & set(d.relative_to(root).parts) and (d / "composer.json").is_file() \
                and any((d / c).is_file() for c in CONFIGS):
            found.append(d)
    return found


def clover(path: Path) -> tuple[int, int] | None:
    """(statements, covered) of the project metrics of a clover report; None — unreadable."""
    try:
        m = ET.parse(path).getroot().find("project/metrics")
    except (ET.ParseError, OSError):
        return None
    if m is None:
        return None
    return int(m.get("statements", 0)), int(m.get("coveredstatements", 0))


def measure(root: Path, app: Path, img: str, host: bool, cache: Path) -> tuple[tuple[int, int] | None, bool, str]:
    """((statements, covered) | None, tests failed, why not measured)."""
    p = php_tools.install(app, img, host, cache, root)
    if p.returncode:
        php_tools.failed(f"{app.name}: composer install", p)
        private = not host and any(w in p.stderr for w in ("Permission denied (publickey)", "could not read Username",
                                                             "Authentication required"))
        return None, False, "composer install failed" + (" — private packages: --host-deps" if private else "")
    if not (app / "vendor/bin/phpunit").is_file():
        return None, False, "no vendor/bin/phpunit"
    with tempfile.TemporaryDirectory(prefix="jdi-cov-") as tmp:
        # a framework writes its caches (Laravel — bootstrap/cache, storage/): the tests run on a copy inside the
        # container (/tmp — writable by the calling user), the repository stays read-only
        work = shlex.quote("/tmp/app/" + app.relative_to(root).as_posix())  # a folder name is the repository's
        run = (f"mkdir -p /tmp/app && cp -a /src/. /tmp/app/ && cd {work} && php -d memory_limit=2G -d pcov.enabled=1 "
               f"-d pcov.directory={work} vendor/bin/phpunit --do-not-cache-result --coverage-clover /out/clover.xml")
        p = php_tools.docker(img, {root: "/src:ro", Path(tmp): "/out"}, "/tmp", ["sh", "-c", run],
                             ("--network", "none", "-e", "XDEBUG_MODE=off"))
        got = clover(Path(tmp) / "clover.xml")
    if got is None:
        php_tools.failed(f"{app.name}: phpunit", p)
        return None, bool(p.returncode), "phpunit wrote no coverage report"
    return got, bool(p.returncode), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Test coverage of a PHP repository in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--image", help="an image with PHP, composer and pcov instead of php-tools.Dockerfile's")
    ap.add_argument("--host-deps", action="store_true", help="composer install by the host's composer (its keys "
                    "reach private packages) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    apps = projects(root)
    if not apps:
        print(f"no PHP project with composer.json and a phpunit config in {root}", file=sys.stderr)
        return 2
    if not a.image:
        a.image, built = php_tools.image()
        if built is not None:
            return php_tools.failed("docker build php-tools.Dockerfile", built)
    cache = php_tools.cache_dir("php")
    total = covered = 0
    red, missed = [], []
    for app in apps:
        name = str(app.relative_to(root)) if app != root else "."
        got, bad, why = measure(root, app, a.image, a.host_deps, cache)
        if got is None:
            missed.append(f"{name}: {why}")
            continue
        total, covered = total + got[0], covered + got[1]
        red += [name] if bad else []
    if not total and not covered and missed:
        print("not measured: " + "; ".join(missed), file=sys.stderr)
        return 3
    line = f"{100.0 * covered / total if total else 0.0:.1f}%"
    line += f"; tests failed in: {', '.join(red)}" if red else ""
    line += f"; not measured: {'; '.join(missed)}" if missed else ""
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
