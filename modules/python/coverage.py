#!/usr/bin/env python3
"""Test coverage of a Python repository in Docker — slot `test.coverage.docker` of the python module (`/jdi-audit`,
phase `coverage --docker`: only a repository whose code the user let run in a container).

  coverage.py <repository> [--image IMAGE] [--platform PLATFORM] [--db URL] [--host-deps]
      Projects — the repository root and its subfolders (depth 2, not under `.venv/`, `node_modules/`, `.git/`, symlinked
      folders) with `pyproject.toml` and `uv.lock` (a project without the lock — «not measured»); per project:
      1. dependencies with network, the repository's code not run: in the container `uv sync --frozen
         --no-install-project --no-install-workspace --no-install-local` (the wheels of the lock), the build backend
         (`[build-system] requires`, with `editables` for the editable install) and pytest-cov (`PYTEST_COV`) fetched
         into the same cache: the repository mounted read-only and copied to `/tmp/app` inside, the environment — a temporary folder, the uv cache — the user
         cache folder (`$XDG_CACHE_HOME` or `~/.cache`, `jdi/uv`); `--host-deps` — by the host's uv into the same
         cache (`uv export --frozen` of the lock, `uv pip install --target` for the container's Linux platform and
         Python; its index credentials reach private indexes; only on the user's «yes» for this repository);
      2. in the container, no network: the project installed offline (`uv sync --frozen --offline` — its build
         backend runs here), pytest with coverage (`uv run --offline --no-sync --with pytest-cov`): unit tests
         only (`-m 'not integration'`, marker of `structure.md#tests`); `--db URL` — every test, `TEST_DATABASE_URL`
         passed and the default network (the database must be reachable from the container). The measured code —
         `src/` when the project has it and no coverage config of its own (`[tool.coverage`, `.coveragerc`), else
         pytest-cov's default; the JSON report into a temporary folder.
      Containers — `--init`, at most `DF_CPUS` CPUs (default a quarter of the cores); on Linux as the calling user.
      Image — `py_docker.py` (`python:<.python-version or requires-python>-slim` with uv, the same as the stand of a
      module above python); `--image` — another with Python and uv. A native image stopping with «Illegal
      instruction» (exit 132) — the project once more under linux/amd64 emulation (`--platform` or `DF_PY_PLATFORM` —
      from the start).
      The last stdout line — the total over the projects, statements-weighted (`totals` of the JSON report): «NN.N%»,
      with «; tests failed in: …» when a run failed but wrote its report, «; not measured: …».
      Exit: 0 — measured; 2 — no project with pyproject.toml; 3 — no project measured (stderr — the step and the cause).
"""
from __future__ import annotations

import argparse
import json
import os
import platform as host_platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import py_docker  # noqa: E402 — the image and the Python version, one source with the stand

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "machine"))
import containers  # noqa: E402 — the run label: one source with the cleanup

SKIP = {".venv", "venv", "node_modules", ".git"}
PYTEST_COV = "pytest-cov==7.0.0"
EXCLUDE = "--exclude=./.venv --exclude=./.git --exclude='*/__pycache__' --exclude=./.pytest_cache --exclude=./.mypy_cache"
ENV = {"UV_PROJECT_ENVIRONMENT": "/work/venv", "UV_CACHE_DIR": "/uv", "UV_LINK_MODE": "copy", "UV_PYTHON_DOWNLOADS": "0",
       "NO_COLOR": "1", "COVERAGE_FILE": "/out/.coverage"}


BUILD_REQUIRES = re.compile(r"^\[build-system\][^\[]*?^requires\s*=\s*\[((?:\s*(?:\"[^\"]*\"|'[^']*')\s*,?)*)\s*\]",
                            re.M | re.S)
EDITABLES = "editables"
NO_REPO_CODE = "--no-install-project --no-install-workspace --no-install-local"


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "jdi" / "uv"


def projects(root: Path) -> list[Path]:
    found = []
    for d in [root, *root.glob("*"), *root.glob("*/*")]:
        if d.is_dir() and not d.is_symlink() and d.resolve().is_relative_to(root) \
                and not SKIP & set(d.relative_to(root).parts) and (d / "pyproject.toml").is_file():
            found.append(d)
    return found


def cpus() -> str:
    return os.environ.get("DF_CPUS") or str(max(1, (os.cpu_count() or 4) // 4))


def docker(image: str, plat: str, mounts: dict[Path, str], cmd: str, env: dict, extra: tuple = ()) -> subprocess.CompletedProcess:
    args = ["docker", "run", "--rm", *containers.run_labels("py-coverage"), "--init", "--cpus", cpus(), *(["--platform", plat] if plat else []), *extra,
            "-w", "/tmp"]
    if sys.platform.startswith("linux"):
        args += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    for host, inside in mounts.items():
        args += ["-v", f"{host}:{inside}"]
    return subprocess.run([*args, image, "sh", "-c", cmd], capture_output=True, text=True, check=False)


def failed(step: str, p: subprocess.CompletedProcess) -> None:
    lines = [x.strip() for x in (p.stderr + p.stdout).splitlines() if x.strip()]
    print("\n".join(lines[-15:]), file=sys.stderr)
    print(f"{step}: exit {p.returncode}: {(lines[-1] if lines else '')[:300]}", file=sys.stderr)


def report(path: Path) -> tuple[int, int] | None:
    """(statements, covered) of a coverage.py JSON report; None — none."""
    try:
        t = json.loads(path.read_text(encoding="utf-8"))["totals"]
        return int(t["num_statements"]), int(t["covered_lines"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def own_config(app: Path) -> bool:
    if (app / ".coveragerc").is_file():
        return True
    return any("[tool.coverage" in (app / f).read_text(encoding="utf-8", errors="replace")
               for f in ("pyproject.toml", "setup.cfg") if (app / f).is_file())


def build_requires(app: Path) -> list[str]:
    """`[build-system] requires` of pyproject.toml (the build backend the offline project install needs)."""
    text = (app / "pyproject.toml").read_text(encoding="utf-8", errors="replace")
    try:
        import tomllib  # 3.11+; the framework runs on 3.9 too — then the pattern
        reqs = [r for r in tomllib.loads(text).get("build-system", {}).get("requires", []) if isinstance(r, str)]
    except ImportError:
        m = BUILD_REQUIRES.search(text)
        reqs = [x[1:-1] for x in re.findall(r"\"[^\"]*\"|'[^']*'", m.group(1))] if m else []
    except ValueError:
        reqs = []
    return [*reqs, EDITABLES] if reqs else []  # the editable install asks its backend for more (hatchling — editables)


def target(plat: str) -> str:
    """uv's `--python-platform` of the container (glibc of python:<py>-slim — Debian 13, 2.41)."""
    arch = (plat or f"linux/{host_platform.machine()}").split("/")[-1]
    return ("aarch64" if arch in ("arm64", "aarch64") else "x86_64") + "-manylinux_2_40"


def host_deps(app: Path, py: str, plat: str, cache: Path) -> subprocess.CompletedProcess:
    """The dependencies by the host's uv into the cache (`--host-deps`): the lock's packages (not the project, its
    workspace and path packages), the build backend, pytest-cov — wheels for the container's platform and Python."""
    env = {**os.environ, "UV_CACHE_DIR": str(cache), "NO_COLOR": "1"}
    if not shutil.which("uv"):
        return subprocess.CompletedProcess(["uv"], 127, "", "uv not found on the host (--host-deps uses the host's uv)")
    with tempfile.TemporaryDirectory(prefix="jdi-cov-host-") as tmp:
        req = Path(tmp) / "requirements.txt"
        p = subprocess.run(["uv", "export", "--frozen", "--quiet", "--no-emit-project", "--no-emit-workspace",
                            "--no-emit-local", "-o", str(req)], cwd=app, capture_output=True, text=True, env=env,
                           check=False)
        if p.returncode:
            return p
        pip = ["uv", "pip", "install", "--quiet", "--python-platform", target(plat), "--python-version", py]
        for args in (["--no-deps", "-r", str(req)], build_requires(app), [PYTEST_COV]):
            if not args:
                continue
            p = subprocess.run([*pip, "--target", tempfile.mkdtemp(dir=tmp), *args], cwd=tmp, capture_output=True,
                               text=True, env=env, check=False)
            if p.returncode:
                return p
    return p


def measure(root: Path, app: Path, image: str, plat: str, db: str | None, cache: Path, host: str | None = None
            ) -> tuple[tuple[int, int] | None, bool, str, int]:
    """((statements, covered) | None, tests failed, why not measured, the test run's exit); `host` — the Python
    version to fetch the dependencies for by the host's uv (`--host-deps`)."""
    work = shlex.quote("/tmp/app/" + app.relative_to(root).as_posix())
    copy = f"mkdir -p /tmp/app && tar -C /src {EXCLUDE} -cf - . | tar -C /tmp/app -xf - && cd {work}"
    cov = "--cov=src" if (app / "src").is_dir() and not own_config(app) else "--cov"
    with tempfile.TemporaryDirectory(prefix="jdi-cov-") as tmp:
        mounts = {root: "/src:ro", cache: "/uv", Path(tmp): "/work", Path(tmp) / "out": "/out"}
        (Path(tmp) / "out").mkdir()
        if host:
            p = host_deps(app, host, plat, cache)
        else:
            build = build_requires(app)
            backend = f" && uv pip install --quiet --target /tmp/build {' '.join(map(shlex.quote, build))}" if build else ""
            p = docker(image, plat, mounts, f"{copy} && uv sync --frozen --quiet {NO_REPO_CODE}{backend} "
                       f"&& uv run --frozen --no-sync --with {PYTEST_COV} python -c ''", ENV)
        if p.returncode:
            failed(f"{app.name}: uv sync" + (" (host)" if host else ""), p)
            return None, False, "uv sync failed", p.returncode
        marker = "" if db else " -m 'not integration'"
        env = {**ENV, "TEST_DATABASE_URL": db} if db else ENV
        p = docker(image, plat, mounts, f"{copy} && uv sync --frozen --offline --quiet "
                   f"&& uv run --frozen --offline --no-sync --with {PYTEST_COV} pytest -q "
                   f"-p no:cacheprovider{marker} {cov} --cov-report=json:/out/cov.json", env,
                   () if db else ("--network", "none"))
        got = report(Path(tmp) / "out" / "cov.json")
    if got is None:
        if p.returncode != py_docker.ILLEGAL or plat:  # a native image's crash — the caller repeats under emulation
            failed(f"{app.name}: pytest", p)
        return None, bool(p.returncode), "pytest wrote no coverage report", p.returncode
    return got, bool(p.returncode), "", p.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description="Test coverage of a Python repository in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--image", help="an image with Python and uv instead of python:<version>-slim with uv")
    ap.add_argument("--platform", default=py_docker.platform(), help="the container platform (default — the host's)")
    ap.add_argument("--db", help="TEST_DATABASE_URL reachable from the container: integration tests too")
    ap.add_argument("--host-deps", action="store_true", help="dependencies by the host's uv (its index credentials "
                    "reach private indexes) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    apps = projects(root)
    if not apps:
        print(f"no Python project with pyproject.toml in {root}", file=sys.stderr)
        return 2
    cache = cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    total = covered = 0
    red, missed = [], []
    for app in apps:
        name = str(app.relative_to(root)) if app != root else "."
        if not (app / "uv.lock").is_file():
            missed.append(f"{name}: no uv.lock")
            continue
        py = py_docker.version(app)
        if (not a.image or a.host_deps) and not py:
            missed.append(f"{name}: no Python version (.python-version, requires-python)")
            continue
        plat = a.platform
        print(f"coverage: {name} — uv sync, then pytest", file=sys.stderr, flush=True)
        while True:
            image, built = (a.image, None) if a.image else py_docker.image(py, plat)
            if built is not None:
                failed(f"{name}: docker build {image}", built)
                got, bad, why, code = None, False, "image build failed", built.returncode
                break
            got, bad, why, code = measure(root, app, image, plat, a.db, cache, py if a.host_deps else None)
            if code != py_docker.ILLEGAL or plat:
                break
            print(f"coverage: {name} — «Illegal instruction» in a native image, repeating under {py_docker.AMD64}",
                  file=sys.stderr, flush=True)
            plat = py_docker.AMD64
        if got is None:
            missed.append(f"{name}: {why}")
            continue
        total, covered = total + got[0], covered + got[1]
        red += [name] if bad else []
    if not total and missed:
        print("not measured: " + "; ".join(missed), file=sys.stderr)
        return 3
    line = f"{100.0 * covered / total if total else 0.0:.1f}%"
    line += f"; tests failed in: {', '.join(red)}" if red else ""
    line += f"; not measured: {'; '.join(missed)}" if missed else ""
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
