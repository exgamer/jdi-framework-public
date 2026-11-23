#!/usr/bin/env python3
"""What a change affects in a web client — slot `verify.affected` of the frontend direction (tools/selfcheck/selfcheck.py;
a side direction next to a stack — its «side» checks).

  affected.py <project>   stdin — changed files (paths from the project root), env DF_VERIFY_COMMANDS — the commands to
                          pick from (JSON list); stdout — JSON {"full", "reason", "commands"}
  affected.py <project> --run-test <file> <name>  — one named test of the file (slot `verify.test`, `run_test`)

Each command is read by what it runs: a package script (`npm [--prefix D] run S`, `npm test`, `pnpm [--dir D] S`,
`yarn [--cwd D] S` — the body of S in D/package.json) or a runner called directly (`npx vitest run`, `npm exec -- eslint .`).
For the changed files under its folder D:
  - none — the command is dropped;
  - a shared config among them (`package.json`, a lock file, `tsconfig*`, `vite.config.*`, `vitest.config.*`,
    `jest.config.*`, eslint, babel, playwright config, `.env*`) — the command as is (all of it: unknown input means everything);
    for vitest and jest also the setup files the folder's config names (`setupFiles`, `setupFilesAfterEnv`, `globalSetup`,
    `globalTeardown` of `vite.config.*`, `vitest.config.*`, `jest.config.*`): every test runs them;
  - tests: vitest — `vitest related <files> --run --passWithNoTests`, jest — `jest --findRelatedTests <files>
    --passWithNoTests`, the runner's options kept (`--config`, `--project`…; coverage and sharding dropped — a point
    run does not cover the whole code); a positional argument, an unknown option with a value or anything before the
    runner (`TZ=UTC vitest`, `cross-env …`) — the command as is; a deleted file — the whole suite: the module graph no
    longer has it;
  - eslint — on the changed lintable files only (options of the script kept: `--max-warnings`, `--config`, `--ext`);
  - typecheck (`tsc`, `vue-tsc`) — as is: types cross files;
  - build (`vite build`, `next build`, a script named `build`…) — dropped: only with `selfcheck.py --full`;
  - anything else (playwright, a project wrapper) — as is;
  - a script of several commands (`&&`, `;`, `|`) or extra arguments after the script (`npm run test -- …`) — as is.
Output: a picked command — `{"from": <source command>, "cmd": <picked>}` (selfcheck names the part by the source: the
baseline row and the lazy base match by it), a command kept whole — the string.
The runner is called through the folder's package manager (pnpm-lock.yaml — `pnpm exec`, yarn.lock — `yarn`, otherwise
`npm exec --`) from that folder; selfcheck caps its workers (`DF_CPUS`).
"""
from __future__ import annotations
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

CONFIG = re.compile(r"^(?:package\.json|package-lock\.json|npm-shrinkwrap\.json|pnpm-lock\.yaml|pnpm-workspace\.yaml"
                    r"|yarn\.lock|tsconfig[\w.-]*\.json|(?:vite|vitest|jest|playwright|babel|eslint)\.config\.\w+"
                    r"|vitest\.workspace\.\w+|\.eslintrc(?:\.\w+)?|\.babelrc(?:\.\w+)?|\.env(?:\.[\w-]+)*)$")
SETUP_KEYS = re.compile(r"\b(?:setupFiles(?:AfterEnv)?|globalSetup|globalTeardown)\s*:\s*(\[[^\]]*\]|['\"`][^'\"`]+['\"`])")
QUOTED = re.compile(r"['\"`]([^'\"`]+)['\"`]")
LINTABLE = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte")
PKG_RUN = re.compile(r"^(npm|pnpm|yarn)((?:\s+(?:--prefix|--dir|-C|--cwd)\s+\S+)*)\s+(?:run(?:-script)?\s+)?([\w:.-]+)(\s.*)?$")
DIRECT = re.compile(r"^(?:npx\s+(?:--\s+)?|npm\s+exec\s+(?:--\s+)?|pnpm\s+(?:exec\s+)?|yarn\s+)?(?:\S*/)?"
                    r"(vitest|jest|eslint|tsc|vue-tsc|playwright|vite|next)\b")
BUILD = re.compile(r"(?<![\w-])(?:vite|next|nuxt|ng|react-scripts|astro|svelte-kit|remix)\s+build\b|(?<![\w-])(?:webpack|rollup|tsup)\b")
LAUNCHERS = {"npx", "npm", "exec", "--", "pnpm", "yarn", "bunx"}
DROP_VALUED = {"--shard", "--coverage.provider", "--coverageProvider", "--coverageDirectory", "--coverageReporters"}
CHAIN = re.compile(r"&&|\|\||[;|\n]")
RUNNER_OPTS = {"vitest": {"--config", "-c", "--project", "--environment", "--root", "-r", "--dir", "--mode"},
               "jest": {"--config", "-c", "--selectProjects", "--env", "--testEnvironment", "--rootDir"}}
ESLINT_OPTS = {"--max-warnings": True, "--config": True, "-c": True, "--ext": True, "--no-eslintrc": False,
               "--report-unused-disable-directives": False}


def kind(body: str, script: str | None) -> str:
    if BUILD.search(body) or script == "build":
        return "build"
    if re.search(r"(?<![\w-])playwright\s+test\b", body):
        return "e2e"
    if re.search(r"(?<![\w./-])vitest\b", body):
        return "vitest"
    if re.search(r"(?<![\w./-])jest\b", body):
        return "jest"
    if re.search(r"(?<![\w./-])eslint\b", body):
        return "eslint"
    if re.search(r"(?<![\w./-])(?:vue-)?tsc\b", body):
        return "typecheck"
    return "other"


def runner_options(body: str, name: str) -> list[str] | None:
    """Options of the test runner `name` in a command to carry into a related run; a positional argument (a filter, a
    folder) or an unknown option taking a value — None: the command as is."""
    try:
        words = shlex.split(body)
    except ValueError:
        return None
    at = next((i for i, w in enumerate(words) if Path(w).name == name), None)
    if at is None or any(w not in LAUNCHERS for w in words[:at]):  # an env, cross-env, dotenv before the runner
        return None
    rest = words[at + 1:]
    if name == "vitest" and rest[:1] in (["run"], ["related"]):
        rest = rest[1:]
    out, i = [], 0
    while i < len(rest):
        w = rest[i]
        flag = w.split("=", 1)[0]
        if not w.startswith("-"):
            return None
        if w in ("--run", "--passWithNoTests", "--watch=false", "--watchAll=false"):
            i += 1
            continue
        if flag.startswith(("--coverage", "--shard")):  # thresholds over all code, a slice of the suite — not for a point run
            if "=" not in w and flag in DROP_VALUED and i + 1 < len(rest) and not rest[i + 1].startswith("-"):
                i += 1
            i += 1
            continue
        out.append(w)
        if "=" not in w and i + 1 < len(rest) and not rest[i + 1].startswith("-"):
            if flag not in RUNNER_OPTS[name]:
                return None
            out.append(rest[i + 1])
            i += 1
        i += 1
    return out


def read_command(project: Path, cmd: str) -> tuple[str, str, str | None] | None:
    """(folder from the project root, what it runs, script name) of a package script or a direct runner; else None (also
    extra arguments after a script and a chain of commands: the command as is)."""
    m = PKG_RUN.match(cmd)
    if m and m.group(3) not in ("exec", "install", "ci", "i", "add", "dlx", "x"):
        if (m.group(4) or "").strip():
            return None
        words = m.group(2).split()
        d = (words[1] if len(words) > 1 else ".").rstrip("/") or "."
        try:
            body = json.loads((project / d / "package.json").read_text(encoding="utf-8")).get("scripts", {}).get(m.group(3))
        except (OSError, ValueError, AttributeError):
            return None
        return (d, body, m.group(3)) if isinstance(body, str) and not CHAIN.search(body) else None
    cd = re.match(r"^cd\s+(\S+)\s+&&\s+(.+)$", cmd)
    d, rest = (cd.group(1).strip("'\""), cd.group(2)) if cd else (".", cmd)
    return (d.rstrip("/") or ".", rest, None) if DIRECT.match(rest) and not CHAIN.search(rest) else None


def setup_files(project: Path, d: str) -> set[str]:
    """Setup files named by the test configs of folder `d` (paths from `d`): every test of the suite runs them."""
    out = set()
    for cfg in sorted((project / d).glob("*.config.*")):
        if not re.match(r"^(?:vite|vitest|jest)\.config\.\w+$", cfg.name):
            continue
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in SETUP_KEYS.finditer(text):
            for f in QUOTED.findall(m.group(1)):
                out.add(os.path.normpath(f.replace("<rootDir>/", "")).removeprefix("./"))
    return out


def runner(project: Path, d: str) -> str:
    """Package manager of the folder: its lock file, or the nearest one up to the project root (a workspace)."""
    root = project / d
    for at in [root, *root.parents]:
        if (at / "pnpm-lock.yaml").exists():
            return "pnpm exec"
        if (at / "yarn.lock").exists():
            return "yarn"
        if (at / "package-lock.json").exists() or at == project:
            break
    return "npm exec --"


def eslint_options(body: str) -> list[str]:
    words = shlex.split(body.split("&&")[0]) if "eslint" in body else []
    out, i = [], words.index("eslint") + 1 if "eslint" in words else len(words)
    while i < len(words):
        w = words[i]
        name = w.split("=", 1)[0]
        if name in ESLINT_OPTS:
            out.append(w)
            if ESLINT_OPTS[name] and "=" not in w and i + 1 < len(words):
                out.append(words[i + 1])
                i += 1
        i += 1
    return out


def run_test(project: Path, file: str, name: str) -> int:
    """`--run-test`: one named test of one file (slot `verify.test`, `selfcheck.py prefix`) — the runner of the nearest
    package.json above the file (vitest or jest: its dependencies or scripts), from `node_modules/.bin` of that folder or
    a workspace above (no download), the options of its test script kept, verbose (the test name in the output); no
    runner — exit 127 with the reason («not run»)."""
    at = (project / file).parent
    while not (at / "package.json").is_file() and at != project and project in at.parents:
        at = at.parent
    try:
        pkg = json.loads((at / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print(f"no package.json above {file}")
        return 127
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    scripts = pkg.get("scripts") or {}
    found = next((r for r in ("vitest", "jest") if r in deps or any(kind(b, None) == r for b in scripts.values()
                                                                    if isinstance(b, str))), None)
    binary = next((d / "node_modules" / ".bin" / found for d in [at, *at.parents]
                   if found and (d / "node_modules" / ".bin" / found).exists() and (d == project or project in d.parents)), None)
    if not binary:
        print(f"no vitest or jest installed for {at.relative_to(project).as_posix() or '.'}/package.json — not run")
        return 127
    body = next((b for b in scripts.values() if isinstance(b, str) and kind(b, None) == found), "")
    opts = runner_options(body, found) or []
    rel = os.path.relpath(project / file, at)
    argv = [str(binary), *(["run"] if found == "vitest" else []), rel, *opts, "-t", re.sub(r"([.*+?^${}()|\[\]\\])", r"\\\1", name),  # a JS regex: specials escaped
            "--reporter=verbose" if found == "vitest" else "--verbose"]
    print("$ " + shlex.join(argv), flush=True)
    return subprocess.run(argv, cwd=at).returncode


def main() -> int:
    if len(sys.argv) > 3 and sys.argv[2] == "--run-test":
        return run_test(Path(sys.argv[1]).resolve(), sys.argv[3], " ".join(sys.argv[4:]))
    project = Path(sys.argv[1]).resolve()
    files = [f.strip().removeprefix("./") for f in sys.stdin if f.strip()]
    commands = json.loads(os.environ.get("DF_VERIFY_COMMANDS") or "[]")
    out, notes = [], []
    for cmd in commands:
        read = read_command(project, cmd)
        if not read:
            out.append(cmd)  # not a package script or a known runner: as is
            continue
        d, body, script = read
        mine = [f[len(d) + 1:] if d != "." else f for f in files if d == "." or f.startswith(d + "/")]
        label = f"{script or body.split()[0]} ({d}/)"
        if not mine:
            notes.append(f"{label}: no changed files there — skipped")
            continue
        what = kind(body, script)
        if what == "build":
            notes.append(f"{label}: build — only with --full")
            continue
        if any(CONFIG.match(Path(f).name) for f in mine):
            out.append(cmd)
            notes.append(f"{label}: a shared config changed — all of it")
            continue
        if what in ("vitest", "jest") and set(mine) & setup_files(project, d):
            out.append(cmd)
            notes.append(f"{label}: a test setup file changed (setupFiles, globalSetup) — all of it")
            continue
        q = " ".join(shlex.quote(f) for f in mine if not f.endswith(".md") and (project / d / f).exists())
        lint = " ".join(shlex.quote(f) for f in mine if f.endswith(LINTABLE) and (project / d / f).is_file())
        gone = [f for f in mine if not (project / d / f).exists()]
        cd = f"cd {shlex.quote(d)} && " if d != "." else ""
        if what in ("vitest", "jest"):
            if gone:
                out.append(cmd)
                notes.append(f"{label}: a deleted file — the whole suite")
            elif not q:
                notes.append(f"{label}: no source files changed — skipped")
            elif (opts := runner_options(body, what)) is None:
                out.append(cmd)
                notes.append(f"{label}: arguments of the runner not carried over — the whole suite")
            else:
                o = "".join(" " + shlex.quote(x) for x in opts)
                picked = (f"vitest related {q} --run --passWithNoTests{o}" if what == "vitest"
                          else f"jest --findRelatedTests {q} --passWithNoTests{o}")
                out.append({"from": cmd, "cmd": f"{cd}{runner(project, d)} {picked}"})
        elif what == "eslint":
            if lint:
                opts = " ".join(shlex.quote(o) for o in eslint_options(body))
                out.append({"from": cmd, "cmd": f"{cd}{runner(project, d)} eslint {opts + ' ' if opts else ''}{lint}"})
            else:
                notes.append(f"{label}: no lintable files changed — skipped")
        else:
            out.append(cmd)  # typecheck, e2e, other — as is
    print(json.dumps({"full": False, "reason": "; ".join(notes), "commands": out}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
