#!/usr/bin/env python3
"""composer-unused over a PHP project in Docker — the `composer-unused` scanner of `../scanners.json` (`tools/scan/scan.py`
runs it per folder with `composer.json`, only with the network permission: the install downloads).

  composer_unused_scan.py <project dir> [--image IMAGE] [--host-composer]
      1. `composer install` without the repository's scripts and plugins (`modules/php/container/php_tools.py`
         `install`, as Larastan: in the container; `--host-composer` — by the host's composer, only on the user's «yes»
         for this repository) — composer-unused reads `vendor/composer/installed.json` and the packages' autoload;
      2. composer-unused (VERSION) — a tool copy installed once into the user cache folder (`$XDG_CACHE_HOME` or
         `~/.cache`, `jdi/composer-unused/tool-<version>`; no repository code there: only the tool folder is mounted);
      3. the analysis — no network, the project and the tool copy mounted read-only, `--output-format=json` into a
         temporary folder; static: the PHP files are parsed, not run — the repository's `composer-unused.php` (a PHP
         file composer-unused would `require`) is not read (`--configuration` names a missing file), so its ignore
         list does not apply.
      Prints composer-unused's JSON (`unused-packages` — the findings; `used-packages`, `ignored-packages`,
      `zombie-exclusions` — not findings) with `lines` — {package: its line in composer.json}. Exit: 0 — analysed
      (unused packages or not); 2 — bad arguments or no composer.json; 3 — a step failed (not run, never «0 findings»);
      stderr — the step, the cause and the last lines.
Image — `modules/php/container/php-tools.Dockerfile` (`php_tools.py` `image`); `--image` — another with PHP and composer.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "container"))
import php_tools  # noqa: E402 — the PHP tools image, docker run, composer install (modules/php/container/)

VERSION = "0.9.8"
PACKAGE = f"composer-unused/composer-unused:{VERSION}"
NO_CONFIG = "/nonexistent/composer-unused.php"  # the repository's composer-unused.php is PHP: never required


def lines(app: Path, names: list[str]) -> dict[str, int]:
    """{package: the line of its `"name":` key in composer.json} — the first occurrence; not found — absent."""
    try:
        text = (app / "composer.json").read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    out = {}
    for n in names:
        pat = re.compile(r'"' + re.escape(n).replace("/", r"\\?/") + r'"\s*:')
        hit = next((i for i, x in enumerate(text, 1) if pat.search(x)), 0)
        if hit:
            out[n] = hit
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="composer-unused over a PHP project in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--image", help="an image with PHP and composer instead of php-tools.Dockerfile's")
    ap.add_argument("--host-composer", action="store_true", help="composer install by the host's composer (its keys "
                    "reach private packages) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    app = Path(a.dir).resolve()
    if not (app / "composer.json").is_file():
        print(f"no composer.json in {app}", file=sys.stderr)
        return 2
    cache = php_tools.cache_dir("composer-unused")
    if not a.image:
        a.image, built = php_tools.image()
        if built is not None:
            return php_tools.failed("docker build php-tools.Dockerfile", built)
    p = php_tools.install(app, a.image, a.host_composer, cache)
    if p.returncode:
        return php_tools.failed("composer install", p)
    tool = cache / f"tool-{VERSION}"
    tool.mkdir(parents=True, exist_ok=True)
    if not (tool / "vendor/bin/composer-unused").is_file():
        p = php_tools.docker(a.image, {tool: "/tool", cache / "composer": "/composer"}, "/tool",
                             ["composer", "require", "--no-interaction", "--no-progress", "--ignore-platform-reqs", PACKAGE])
        if p.returncode:
            return php_tools.failed("composer require composer-unused", p)
    with tempfile.TemporaryDirectory(prefix="jdi-composer-unused-") as out:
        p = php_tools.docker(a.image, {app: "/app:ro", tool: "/tool:ro", Path(out): "/out"}, "/app",
                             ["php", "-d", "memory_limit=2G", "/tool/vendor/bin/composer-unused", "/app/composer.json",
                              "--output-format=json", "--output-file=/out/result.json", "--no-progress",
                              f"--configuration={NO_CONFIG}"], ("--network", "none"))
        try:
            data = json.loads((Path(out) / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
    if not isinstance(data, dict) or p.returncode not in (0, 1):  # 1 — unused packages or zombies; an error — no file
        return php_tools.failed("composer-unused", p)
    data["lines"] = lines(app, [str(x) for x in data.get("unused-packages") or []])
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
