#!/usr/bin/env python3
"""Test coverage of a Go repository in Docker — slot `test.coverage.docker` of the go module (`/jdi-audit`, phase
`coverage --docker`: only a repository whose code the user let run in a container).

  coverage.py <repository> [--image IMAGE] [--host-deps]
      Modules — every `go.mod` of the repository (not under `vendor/`, `node_modules/`, `.git/`); per module:
      1. dependencies: a `vendor/` folder — none; else `go mod download` into the user cache folder
         (`$XDG_CACHE_HOME` or `~/.cache`, `jdi/gomod`) in the container — no repository code runs; `--host-deps` — by
         the host's go into the same folder (its git credentials and `GOPRIVATE` reach private modules; only on the
         user's «yes» for this repository);
      2. `go test -coverprofile` in the container: no network (`GOPROXY=off`, `GOFLAGS=-mod=readonly`), the repository
         (not only the module: `replace => ../shared` resolves) and the module cache mounted read-only, the build cache
         and the profile — in a temporary folder.
      Containers — `--init` (a SIGTERM to the client — a caller's timeout — stops the container too), at most `DF_CPUS` CPUs (`selfcheck.py run` sets it; default a quarter of the cores), `go test -p` the
      same. Image — `golang:<go.mod version>` (the `toolchain` line, else `go`; `GOTOOLCHAIN=local`); `--image` — another.
      The last stdout line — the total over the modules, statements-weighted (the profile's own sums, as
      `go tool cover -func`): «NN.N%», with «; tests failed in: …» when a run failed but wrote its profile (an
      integration test without its server — the coverage of what ran).
      Exit: 0 — measured; 2 — no go.mod; 3 — no module measured (stderr — the step and the cause).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "machine"))
import containers  # noqa: E402 — the run label: one source with the cleanup

SKIP = {"vendor", "node_modules", ".git"}
VERSION = re.compile(r"^(?:toolchain\s+go|go\s+)(\d+\.\d+)(?:\.\d+)?\s*$", re.M)
PROFILE_LINE = re.compile(r"^(.+:\d+\.\d+,\d+\.\d+) (\d+) (\d+)$")


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "jdi" / "gomod"


def modules(root: Path) -> list[Path]:
    return sorted(p.parent for p in root.rglob("go.mod") if not SKIP & set(p.relative_to(root).parts))


def go_version(mod: Path) -> str | None:
    """The `toolchain` minor version, else the `go` one; None — not stated."""
    text = mod.joinpath("go.mod").read_text(encoding="utf-8", errors="replace")
    found = {m.group(0).split()[0]: m.group(1) for m in VERSION.finditer(text)}
    return found.get("toolchain") or found.get("go")


def profile(path: Path) -> tuple[int, int] | None:
    """(statements, covered) of a cover profile; a block listed twice (several packages' tests) counts once,
    covered if any run covered it; None — no profile."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    if not lines or not lines[0].startswith("mode:"):
        return None
    blocks: dict[str, tuple[int, bool]] = {}
    for line in lines[1:]:
        m = PROFILE_LINE.match(line.strip())
        if m:
            n, hit = int(m.group(2)), int(m.group(3)) > 0
            old = blocks.get(m.group(1))
            blocks[m.group(1)] = (n, hit or bool(old and old[1]))
    return sum(n for n, _ in blocks.values()), sum(n for n, hit in blocks.values() if hit)


def cpus() -> str:
    """Parallelism of the run — `DF_CPUS` (`selfcheck.py run` sets it), default a quarter of the cores."""
    return os.environ.get("DF_CPUS") or str(max(1, (os.cpu_count() or 4) // 4))


def docker(image: str, mounts: dict[Path, str], workdir: str, cmd: list[str], env: dict,
           extra: tuple = ()) -> subprocess.CompletedProcess:
    args = ["docker", "run", "--rm", *containers.run_labels("go-coverage"), "--init", "--cpus", cpus(), *extra, "-w", workdir]
    if sys.platform.startswith("linux"):
        args += ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
    for k, v in env.items():
        args += ["-e", f"{k}={v}"]
    for host, inside in mounts.items():
        args += ["-v", f"{host}:{inside}"]
    return subprocess.run([*args, image, *cmd], capture_output=True, text=True, check=False)


def failed(step: str, p: subprocess.CompletedProcess) -> None:
    lines = [x.strip() for x in (p.stderr + p.stdout).splitlines() if x.strip()]
    print(f"{step}: exit {p.returncode}: {(lines[-1] if lines else '')[:300]}", file=sys.stderr)
    print("\n".join(lines[-15:]), file=sys.stderr)


def measure(root: Path, mod: Path, image: str, host: bool, cache: Path) -> tuple[tuple[int, int] | None, bool, str]:
    """((statements, covered) | None, tests failed, why not measured)."""
    work = "/src/" + mod.relative_to(root).as_posix()
    base = {"GOTOOLCHAIN": "local", "GOWORK": "off", "GOMODCACHE": "/gomod", "GOCACHE": "/tmp/gocache", "GOFLAGS": "-mod=readonly"}
    if not (mod / "vendor").is_dir():
        if host:
            p = subprocess.run(["go", "mod", "download"], cwd=mod, capture_output=True, text=True, check=False,
                               env={**os.environ, "GOMODCACHE": str(cache), "GOFLAGS": "-mod=readonly"})
        else:
            p = docker(image, {root: "/src:ro", cache: "/gomod"}, work, ["go", "mod", "download"], base)
        if p.returncode:
            failed(f"{mod.name}: go mod download", p)
            private = not host and "terminal prompts disabled" in p.stderr
            return None, False, "go mod download failed" + (" — private modules: --host-deps" if private else "")
    else:
        base["GOFLAGS"] = "-mod=vendor"
    with tempfile.TemporaryDirectory(prefix="jdi-cov-") as tmp:
        p = docker(image, {root: "/src:ro", cache: "/gomod:ro", Path(tmp): "/out"}, work,
                   ["go", "test", f"-p={cpus()}", "-coverprofile=/out/cover.out", "./..."], {**base, "GOPROXY": "off"},
                   ("--network", "none"))
        got = profile(Path(tmp) / "cover.out")
    if got is None:
        failed(f"{mod.name}: go test", p)
        return None, bool(p.returncode), "go test wrote no profile"
    return got, bool(p.returncode), ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Test coverage of a Go repository in Docker.")
    ap.add_argument("dir")
    ap.add_argument("--image", help="an image with Go instead of golang:<go.mod version>")
    ap.add_argument("--host-deps", action="store_true", help="go mod download by the host's go (its credentials "
                    "reach private modules) — only on the user's «yes» for this repository")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    mods = modules(root)
    if not mods:
        print(f"no go.mod in {root}", file=sys.stderr)
        return 2
    cache = cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    total = covered = 0
    red, missed = [], []
    for mod in mods:
        name = str(mod.relative_to(root)) if mod != root else "."
        ver = go_version(mod)
        image = a.image or (f"golang:{ver}" if ver else None)
        if not image:
            missed.append(f"{name}: no go version in go.mod")
            continue
        got, bad, why = measure(root, mod, image, a.host_deps, cache)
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
