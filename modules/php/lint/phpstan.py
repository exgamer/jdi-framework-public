#!/usr/bin/env python3
"""The framework's phpstan in the project's PHP container — shared PHP for the `lint.py php` engine (the engine belongs
to a framework module, slot `lint.engine`): tools in the project's `.jdi/state/php-tools` through the container mount (`/tmp/df-lint` — only inside the php-tools image; nothing new in the container's `/tmp`), project path in
the container, project psr-4, phpstan config and command, output parsing. The project container — `php_container.py` next to it.

Framework tools (phpstan, phpat, phpstan-disallowed-calls, phpstan-deprecation-rules — no Laravel dependencies) are installed into the container
at `<project>/.jdi/state/php-tools` (framework state, not project code); code autoload — the project's `vendor/autoload.php`; phpstan level checks are
not enabled (`customRulesetUsed`) — framework rules only, the project's own phpstan errors are not mixed in; a project
without its own phpstan (`own_phpstan`) — level 0 too (unknown class or method, wrong argument count): nothing else checks it.
"""

from __future__ import annotations
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lint"))
import lint  # noqa: E402  — core dispatcher: parallelism
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "modules"))
import workdir  # noqa: E402  — the framework's own place in the project (own_dir)

PHP_TOOLS = "/tmp/df-lint"  # inside the throwaway php-tools image (`docker run --rm`), not a user container
TOOLS_REL = ".jdi/state/php-tools"  # project container: tools cache, relative to the project (mounted)
WORK_REL = ".jdi/tmp/php-lint"  # project container: per-run work folders, relative to the project
PHP_TOOLS_COMPOSER = """{
    "require": {
        "phpstan/phpstan": "^2.1",
        "phpat/phpat": "^0.11",
        "phpstan/phpstan-deprecation-rules": "^2.0",
        "spaze/phpstan-disallowed-calls": "^4.0"
    },
    "autoload": {
        "psr-4": {
            "DevFrameworkLint\\\\": "rules/"
        }
    }
}
"""


def not_run(why: str):
    """Nothing ran (environment, not the code) — exit 2, not 1 and not a traceback: the gate reads it as «not run»."""
    print(f"not run: {why}", flush=True)
    sys.exit(2)


def docker(container, cmd, stdin=None):
    return subprocess.run(["docker", "exec", "-i", container, "sh", "-c", cmd], input=stdin, capture_output=True, text=True)


def container_path(container: str, host: Path) -> str:
    """Project path inside the container — from the container mounts."""
    import json
    try:
        mounts = json.loads(subprocess.check_output(["docker", "inspect", container, "--format", "{{json .Mounts}}"],
                                                    stderr=subprocess.DEVNULL))
    except (OSError, subprocess.CalledProcessError, ValueError):
        not_run(f"container {container} not found (docker inspect)")
    try:  # a project not mounted, copied onto the stand by selfcheck.py (slot verify.stand): host dir → dir in the container
        stand = json.loads(os.environ.get("DF_STAND_DIRS") or "{}")
    except ValueError:
        stand = {}
    mounts += [{"Source": h, "Destination": c} for h, c in stand.items()]
    for m in sorted(mounts, key=lambda m: -len(m["Source"])):
        src = Path(m["Source"]).resolve()
        if host == src or src in host.parents:
            return m["Destination"].rstrip("/") + ("/" + str(host.relative_to(src)) if host != src else "")
    not_run(f"project {host} is not mounted into container {container} — mount it (`lint.py php <project> --setup` picks the container) or run the "
            "project's checks by hand")


def is_stand_copy(project: Path) -> bool:
    """The project is a stand copy (selfcheck.py `DF_STAND_DIRS`): a fresh throwaway dir in the container — tools and work
    stay in the shared `PHP_TOOLS` (reused between runs, not copied with the project)."""
    import json
    try:
        stand = json.loads(os.environ.get("DF_STAND_DIRS") or "{}")
    except ValueError:
        return False
    return any(Path(h).resolve() == project.resolve() for h in stand)


def tools_and_work(project: Path, cpath: str, tag: str) -> tuple[str, str]:
    """Tools dir and work dir in the container: a real mounted project — its own `.jdi/state/php-tools` and
    `.jdi/tmp/php-lint/<tag>`, made on the host by `workdir.own_dir` before any write in the container (a project without
    the framework — under a `.gitignore` of its own, its git status unchanged); a stand copy — the shared `PHP_TOOLS` and
    `PHP_TOOLS/<name>-<tag>`, nothing made in the project. No own place — OSError from `own_dir` (the engine: did not run)."""
    if is_stand_copy(project):
        return PHP_TOOLS, f"{PHP_TOOLS}/{project.name}-{tag}"
    workdir.own_dir(project, TOOLS_REL)
    workdir.own_dir(project, f"{WORK_REL}/{tag}")
    return f"{cpath}/{TOOLS_REL}", f"{cpath}/{WORK_REL}/{tag}"


def stand_composer(project: Path) -> str | None:
    """composer.json of the project's stand copy (selfcheck.py `DF_STAND_DIRS`, container `DF_CONTAINER`): a project
    without its own takes the stand's set there (slot verify.stand); not a stand copy or unreadable — None."""
    import json
    try:
        stand = json.loads(os.environ.get("DF_STAND_DIRS") or "{}")
    except ValueError:
        return None
    copy = next((c for h, c in stand.items() if Path(h).resolve() == project.resolve()), None)
    container = os.environ.get("DF_CONTAINER")
    if not copy or not container:
        return None
    r = docker(container, f"cat {copy}/composer.json")
    return r.stdout if r.returncode == 0 and r.stdout.strip() else None


def psr4_of(project: Path) -> dict[str, str]:
    """Project psr-4: directory (no `/` at the ends) → namespace (no trailing `\\`); no composer.json in the project —
    the one of its stand copy (`stand_composer`)."""
    import json
    own = project / "composer.json"
    text = own.read_text(encoding="utf-8") if own.is_file() else stand_composer(project)
    if text is None:
        not_run(f"no composer.json in {project} — not a PHP project root (--sub for a subproject)")
    try:
        psr4 = json.loads(text).get("autoload", {}).get("psr-4", {})
    except ValueError:
        not_run(f"composer.json of {project} is not valid JSON")
    return {p.strip("/"): ns.rstrip("\\") for ns, path in psr4.items() for p in (path if isinstance(path, list) else [path])}


def code_root(project: Path, sub: str) -> str:
    """`--sub .` (no subproject: the slot placeholder default) — the code dir of the only top-level psr-4 namespace
    (`App\\` → `app/`); several or none — `sub` as given."""
    if sub.strip("/") not in ("", "."):
        return sub
    tops = [p for p, ns in psr4_of(project).items() if ns and "\\" not in ns and p and (project / p).is_dir()]
    return tops[0] if len(tops) == 1 else sub


def php_namespace(project: Path, sub: str) -> str:
    ns = psr4_of(project).get(sub.strip("/"))
    return ns if ns is not None else not_run(f"no psr-4 for {sub} in the project composer.json")



PHPSTAN_CONFIGS = ("phpstan.neon", "phpstan.neon.dist", "phpstan.dist.neon")


def own_phpstan(project: Path) -> bool:
    """The project runs its own phpstan: the tool in its vendor or a config at its root."""
    return (project / "vendor/bin/phpstan").exists() or any((project / c).is_file() for c in PHPSTAN_CONFIGS)


def phpstan_run(cpath: str, sub: str, work: str, files: list[str], tools: str = PHP_TOOLS, includes=(),
                level0: bool = False, bootstrap: bool = True) -> tuple[str, str]:
    """phpstan config and command: changed files (--base) go to parameters.paths of the config, not command-line args
    (thousands of paths through `docker exec` — "argument list too long"); no files — the whole subproject. `tools` — tools
    dir in the container (the proof substitutes the stand); `includes` — profile extensions, paths under `vendor/`;
    `level0` — also phpstan level 0 (a project without its own phpstan); `bootstrap` False — the project's autoload is not
    loaded (the layer check of the slot `layers.check`: classes are found in the analysed folder, no project code runs)."""
    paths = "".join("        - '" + f.replace("'", "''") + "'\n" for f in files) if files else f"        - {cpath}/{sub}\n"
    boot = f"    bootstrapFiles:\n        - {cpath}/vendor/autoload.php\n" if bootstrap else ""
    extra = "".join(f"    - {tools}/vendor/{i}\n" for i in includes)
    neon = f"""includes:
    - {tools}/vendor/phpat/phpat/extension.neon
    - {tools}/vendor/spaze/phpstan-disallowed-calls/extension.neon
{extra}    - rules.neon

parameters:
{"    level: 0" if level0 else "    customRulesetUsed: true"}
    # the project's `@phpstan-ignore` for its level checks is unmatched here (no level) — not a framework rule finding
    reportUnmatchedIgnoredErrors: false
    # `--sub .` analyses the project root: not the framework's own folder (tools cache, generated rules) in it
    excludePaths:
        analyse:
            - {cpath}/.jdi (?)
    paths:
{paths}{boot}    tmpDir: {work}/cache
    parallel:
        maximumNumberOfProcesses: {lint.cpus()}
"""
    # json: all errors (the default table format cuts the output at 1000 — «Result is limited to the first 1000 errors»)
    cmd = f"cd {cpath} && $(command -v nice >/dev/null && echo nice -n 10) php -d memory_limit=2G {tools}/vendor/bin/phpstan analyse -c {work}/phpstan.neon --no-progress --error-format=json"
    return neon, cmd


CANDIDATE_ID = "devFramework.candidate."  # rule identifiers of candidates (structure metrics, `php_rules.METRICS`)
CANDIDATE = "candidate — verify"  # the same marker as line rules (`tools/lint/greps.py`): not a failure
PHPSTAN_CLASS = re.compile(r"^Class ([\w\\]+) is forbidden")
PHPSTAN_NAMESPACE = re.compile(r"^Namespace ([\w\\]+) is forbidden")


def phpstan_report(stdout: str, stderr: str, cpath: str) -> tuple[str, int | None]:
    """phpstan output (`--error-format=json`) as lines `file:line: message 🪪 identifier` and a phpstan-style summary
    (`[OK] No errors` / `[ERROR] Found N errors`); code — 1 with findings, None — json not parsed (output as is).
    `use` of a forbidden class (disallowed.namespace) together with its call in the file (disallowed.class) — one violation: not printed.
    An identifier `devFramework.candidate.*` — a line «candidate — verify», not counted in errors or the code."""
    import json
    noise = lambda l: "Deprecated: PHP Startup" in l or not l.strip()  # noqa: E731
    data = next((l for l in stdout.splitlines() if l.startswith('{"totals"')), None)
    try:
        res = json.loads(data) if data else None
    except ValueError:
        res = None
    if res is None:
        return "\n".join(l for l in (stdout + stderr).splitlines() if "Deprecated: PHP Startup" not in l) + "\n", None
    out, n, merged, cand = [], 0, 0, 0
    files = res.get("files") or {}  # empty — `{}` (stdClass), `[]` just in case
    for path, f in sorted(files.items() if isinstance(files, dict) else []):
        msgs = f.get("messages", [])
        called = {m.group(1) for x in msgs if x.get("identifier") == "disallowed.class" and (m := PHPSTAN_CLASS.match(x["message"]))}
        rel = path[len(cpath) + 1:] if path.startswith(cpath + "/") else path
        for x in sorted(msgs, key=lambda x: x.get("line") or 0):
            m = PHPSTAN_NAMESPACE.match(x["message"]) if x.get("identifier") == "disallowed.namespace" else None
            if m and m.group(1) in called:
                merged += 1
                continue
            ident = f" 🪪 {x['identifier']}" if x.get("identifier") else ""
            if (x.get("identifier") or "").startswith(CANDIDATE_ID):  # structure metric: the reviewer decides, not counted
                cand += 1
                out.append(f"{rel}:{x.get('line') or 0}: {CANDIDATE}: {' '.join(x['message'].split())}{ident}")
                continue
            n += 1
            out.append(f"{rel}:{x.get('line') or 0}: {' '.join(x['message'].split())}{ident}")
            if x.get("tip"):
                out.append(f"    💡 {' '.join(x['tip'].split())}")
    for e in res.get("errors", []):
        n += 1
        out.append(f"phpstan: {' '.join(str(e).split())}")
    out += [l for l in stderr.splitlines() if not noise(l)]
    if merged:
        out.append(f"phpstan: use of a forbidden class with its call in the same file — one finding (disallowed.class), "
                   f"disallowed.namespace not printed: {merged}")
    if cand:
        out.append(f"phpstan: candidates: {cand}")
    out.append(f" [ERROR] Found {n} error{'s' if n != 1 else ''}" if n else " [OK] No errors")
    return "\n".join(out) + "\n", 1 if n else 0
