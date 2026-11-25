#!/usr/bin/env python3
"""Test coverage of a PHP repository in Docker — slot `test.coverage.docker` of the php module (`/jdi-audit`, phase
`coverage --docker`: only a repository whose code the user let run in a container).

  coverage.py <repository> [--image IMAGE] [--host-deps]
      Projects — the repository root and its subfolders (depth 2) with `composer.json` and `phpunit.xml`,
      `phpunit.xml.dist` or `phpunit.dist.xml`, or without one (it may be git-ignored) — `phpunit/phpunit` in
      `composer.json` and a `tests/` folder: a generated config (`tests/`, the source `app/` or `src/`, `APP_ENV=testing`),
      named in the result; per project:
      1. `composer install` without the repository's scripts and plugins (`php_tools.py` `install`: in the container;
         `--host-deps` — by the host's composer, only on the user's «yes» for this repository);
      2. phpunit with pcov in the container: no network, the repository mounted read-only and copied to `/tmp/app`
         inside the container (a framework writes its caches — Laravel `bootstrap/cache`, `storage/`; `/tmp` — writable
         by the calling user on Linux; composer `path` repositories `../pkg` resolve), the clover report — into a
         temporary folder, no result cache (`--do-not-cache-result`), throwaway boot secrets (`php_tools.py`
         `boot_env`).
      Symlinked folders are not projects (a link out of the clone would be mounted).
      The last stdout line — the total over the projects, statements-weighted: «NN.N%», with «; tests failed in: …»
      when a run failed but wrote its report (an integration test without its server — the coverage of what ran),
      «; generated phpunit config in: …».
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


def own_config(d: Path) -> bool:
    return any((d / c).is_file() for c in CONFIGS)


def testable(d: Path) -> bool:
    """A phpunit config, or none committed: phpunit in composer.json and a tests/ folder (a generated config)."""
    if own_config(d):
        return True
    try:
        return (d / "tests").is_dir() and "phpunit/phpunit" in (d / "composer.json").read_text(encoding="utf-8")
    except OSError:
        return False


def projects(root: Path) -> list[Path]:
    """The root and subfolders to depth 2 with composer.json and a phpunit config (or a generated one, `testable`)."""
    found = []
    for d in [root, *root.glob("*"), *root.glob("*/*")]:
        if d.is_dir() and not d.is_symlink() and d.resolve().is_relative_to(root) \
                and not SKIP & set(d.relative_to(root).parts) and (d / "composer.json").is_file() and testable(d):
            found.append(d)
    return found


def generated_config(app: Path, work: str) -> str:
    """A phpunit config for a project with none committed: `<source>` (PHPUnit 10+) and `<coverage>` (9) — the other
    version warns on the unknown element and runs."""
    src = next((x for x in ("app", "src") if (app / x).is_dir()), ".")
    return (f'<?xml version="1.0"?>\n<phpunit bootstrap="{work}/vendor/autoload.php" colors="false">\n'
            f'  <testsuites><testsuite name="all"><directory>{work}/tests</directory></testsuite></testsuites>\n'
            f'  <source><include><directory>{work}/{src}</directory></include></source>\n'
            f'  <coverage><include><directory suffix=".php">{work}/{src}</directory></include></coverage>\n'
            f'  <php><env name="APP_ENV" value="testing"/></php>\n</phpunit>\n')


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
        inside = "/tmp/app/" + app.relative_to(root).as_posix()
        work = shlex.quote(inside)  # a folder name is the repository's
        conf = ""
        if not own_config(app):
            (Path(tmp) / "phpunit.xml").write_text(generated_config(app, inside), encoding="utf-8")
            conf = " -c /out/phpunit.xml"
        run = (f"mkdir -p /tmp/app && cp -a /src/. /tmp/app/ && cd {work} && php -d memory_limit=2G -d pcov.enabled=1 "
               f"-d pcov.directory={work} vendor/bin/phpunit{conf} --do-not-cache-result --coverage-clover /out/clover.xml")
        p = php_tools.docker(img, {root: "/src:ro", Path(tmp): "/out"}, "/tmp", ["sh", "-c", run],
                             ("--network", "none", "-e", "XDEBUG_MODE=off", *php_tools.boot_env()))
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
    red, missed, gen = [], [], []
    for app in apps:
        name = str(app.relative_to(root)) if app != root else "."
        print(f"coverage: {name} — composer install, then phpunit", file=sys.stderr, flush=True)
        got, bad, why = measure(root, app, a.image, a.host_deps, cache)
        if got is None:
            missed.append(f"{name}: {why}")
            continue
        total, covered = total + got[0], covered + got[1]
        red += [name] if bad else []
        gen += [] if own_config(app) else [name]
    if not total and not covered and missed:
        print("not measured: " + "; ".join(missed), file=sys.stderr)
        return 3
    line = f"{100.0 * covered / total if total else 0.0:.1f}%"
    line += f"; tests failed in: {', '.join(red)}" if red else ""
    line += f"; not measured: {'; '.join(missed)}" if missed else ""
    line += f"; generated phpunit config in: {', '.join(gen)}" if gen else ""
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
