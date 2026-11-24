#!/usr/bin/env python3
"""Mechanical framework rules on a project — with the framework's config, no files in the project.

Dispatcher: the stack engine and module profiles come from the `lint.engine` slot of module manifests
(`core/modules.md`, "Slots"): the stack name (first argument) is the engine's slot key; in a module chain (`requires`)
the first module with the slot gives the engine, the next ones are profiles the engine loads by name (`load`). The
profile — by the project's modules (`manifest.lint_profile`: a module example folder — its owner module's chain; else the
nearest `.jdi/modules.json`, else detection): PHP — `laravel`, a package-set profile over it; Go — `gosdk-*`; none — the engine only. The engine
builds the analyzer config for the project and writes it outside the project — to `~/.cache/jdi-lint/<project>/`; the
project's own configs (`.golangci.yml`, `phpstan.neon`) are neither read nor changed. Rules are the same as in the module
example: the example config is built by the same engine (`--render` and the comparison — `maintain/tools/check/lint-rules.py`),
so the proof on the example proves the template too.

  lint.py go <project> [--base REV] — run; --base — only new code relative to the revision (task diff) plus silenced
                                       checks in added diff lines (tools/lint/diff_silence.py, markers — module silence profile)
  lint.py go <project> --render     — print the built config (for comparison and reading)
  lint.py php <project> --sub <subproject> [--container NAME] [--base REV]  (no container — found by mount or asked once and
                                     remembered) — PHP: the framework's phpstan in the project's PHP container
  Rules — of the engine (language, core layers) and of the profile chain (framework, SDK module). Two profiles of one stack
  not on one chain — exit 2 with the reason. What each stack and profile catches — the `RULES.md` table next to the
  module's `lint.engine` slot file.
After a run that reached the end — the remainder of the chain's rules from these tables (what the run cannot see).
"""

from __future__ import annotations
import argparse
import functools
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

sys.modules.setdefault("lint", sys.modules[__name__])  # engines do `import lint` — the same module, not a second copy
sys.path.insert(0, str(Path(__file__).resolve().parent))  # for engines — diff_silence
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lang"))
from manifest import chain, lint_engines, lint_profile, manifests  # noqa: E402
from terms import en  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guard"))
from untrusted import refused as untrusted  # noqa: E402

CACHE = Path.home() / ".cache" / "jdi-lint"

# Agents used `git add -N` so new files get checked: they are counted anyway (git ls-files --others)
NEW_FILES_NOTE = "new task files (not in git): {} — included, no `git add` needed"


def cpus() -> str:
    """Parallelism of heavy runs — `DF_CPUS`, a quarter of the cores by default: the machine stays usable, runs do not collide."""
    return os.environ.get("DF_CPUS") or str(max(1, (os.cpu_count() or 4) // 4))


@functools.lru_cache(maxsize=None)
def _entries():
    allm = manifests()
    return allm, lint_engines(allm)


def links(name: str) -> list[tuple[str, str, Path]]:
    """Analyzer chain for the stack or profile `name`: [(module, name, file)] from general to specific; the first is the engine."""
    allm, entries = _entries()
    if name not in entries:
        sys.exit(f"lint.py: no module with lint.engine slot '{name}' (available: {', '.join(sorted(entries)) or 'none'})")
    own = {m: (k, f) for k, (m, f) in entries.items()}
    return [(m, *own[m]) for m in chain(entries[name][0], allm) if m in own]


@functools.lru_cache(maxsize=None)
def load(name: str):
    """Python module of the `lint.engine` slot file with this name — a stack engine or an SDK module profile."""
    _, path = _entries()[1][name]
    spec = importlib.util.spec_from_file_location("df_lint_" + re.sub(r"\W", "_", name), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def names() -> tuple[list[str], dict[str, str]]:
    """(stacks, {profile: its stack})."""
    stacks, profiles = [], {}
    for name in sorted(_entries()[1]):
        chain_ = links(name)
        if len(chain_) == 1:
            stacks.append(name)
        else:
            profiles[name] = chain_[0][1]
    return stacks, profiles


def profile_of(project: Path, stack: str):
    """Analyzer profile of the project (`manifest.lint_profile`); ValueError — two profiles of the stack."""
    allm, _ = _entries()
    return lint_profile(project, stack, allm)


def remainder(chain_: list[tuple[str, str, Path]]) -> str:
    """Remainder of the chain's rules from the modules' `RULES.md` tables — what the run cannot see: the reviewer need not open the tables."""
    lines = []
    for _, _, path in chain_:
        table = path.parent / "RULES.md"
        if not table.is_file():
            continue
        rows = table.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(rows):
            # header row (`| Rule (source) | …`, any language) — the row right above the `|---` separator
            header = i + 1 < len(rows) and rows[i + 1].startswith("|---")
            if not line.startswith("| ") or header or line.startswith("|---"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
            if len(cells) == 7:
                lines.append(f"- {cells[0]} — {cells[1]}, rule `{cells[2]}`: {cells[4]}")  # source — which checklist item
    return (en("real.lint_rest") + " (what the run cannot see; a run finding takes the tag of its rule's row, the level — "
            "from the catalog; checklist items not in this list — in full):\n" + "\n".join(lines) + "\n")


def main():
    stacks, _ = names()
    p = argparse.ArgumentParser(description="Mechanical framework rules on a project, no files in the project")
    p.add_argument("stack", choices=stacks)
    p.add_argument("project")
    p.add_argument("--base", help="revision to diff against (task diff)")
    p.add_argument("--render", action="store_true", help="only print the built config (stacks with a config generator)")
    p.add_argument("--sub", help="php: subproject directory (psr-4 from the project composer.json), e.g. billing_app")
    p.add_argument("--no-install", action="store_true", help="php: do not install tools (review agent — no network): missing — 'did not run', exit 2")
    p.add_argument("--container", help="php: the project PHP container (default — found or asked, php_container.py of module php)")
    p.add_argument("--setup", action="store_true", help="project install (install.sh): what the stack engine needs once "
                   "(PHP — pick the container and remember it); engines without setup — nothing")
    a = p.parse_args()
    why = untrusted(a.project, Path(a.project) / a.sub if a.sub else None)
    if why:
        print(f"lint.py: run not performed — {why}", flush=True)
        return 2
    try:
        a.profile = profile_of(Path(a.project).expanduser().resolve(), a.stack)
    except ValueError as e:
        print(f"lint.py: {e} — run not performed", flush=True)
        return 2
    engine = load(a.stack)
    if a.setup:
        return engine.setup(Path(a.project).expanduser().resolve()) if hasattr(engine, "setup") else 0
    if a.render:
        if not hasattr(engine, "render"):
            p.error(f"--render — stack {a.stack} has no config generator")
        sys.stdout.write(engine.render(Path(a.project).expanduser().resolve(), a.profile))
        return 0
    tee = Tee(sys.stdout)
    sys.stdout = tee
    try:
        code = run(a, engine)
    finally:
        sys.stdout = tee.out
    if engine.finished(tee.text()):
        sys.stdout.write("\n" + remainder(links(a.profile or a.stack)))
        sys.stdout.write(getattr(engine, "remainder_notes", lambda _: "")(tee.text()))
    else:
        sys.stdout.write("\nthe run did not reach the end — no remainder: check checklist items in full\n")
    return code


class Tee:
    """Copy of the run output — to tell whether it reached the end."""

    def __init__(self, out):
        self.out, self.parts = out, []

    def write(self, s):
        self.parts.append(s)
        return self.out.write(s)

    def flush(self):
        self.out.flush()

    def text(self):
        return "".join(self.parts)


def check_base(project: Path, base):
    """--base must be an existing git revision of the project; otherwise the diff does not apply and the tool silently checks the wrong thing."""
    if base and subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"], cwd=project,
                               capture_output=True).returncode:
        print(f"--base {base}: no such revision in git of project {project} — run not performed", flush=True)
        sys.exit(2)


def run(a, engine):
    project = Path(a.project).expanduser().resolve()
    check_base(project, a.base)
    code = engine.run(a, project)
    if a.base:
        # silenced checks (`//nolint`, `@phpstan-ignore`, skipped test, weakened config) — only in added diff lines
        import diff_silence
        sys.stdout.flush()
        # markers — silence profiles (`SILENCE`) of the engine and chain profiles; the mechanism is in the core
        code = diff_silence.check(project, a.base, a.sub if getattr(engine, "SUB", False) else None,
                                  diff_silence.all_profiles(a.profile or a.stack)) or code
    return code


if __name__ == "__main__":
    sys.exit(main())
