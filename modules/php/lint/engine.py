#!/usr/bin/env python3
"""PHP engine for `tools/lint/lint.py php` (slot `lint.engine` of module `php`): the framework's phpstan in the project's
PHP container (`phpstan.py`, `php_container.py`; tools cache — `<project>/.jdi/state/php-tools`, work — `<project>/.jdi/tmp/php-lint/<tag>`, both through the project mount; a project without the framework — under a `.gitignore` of the framework's own, `workdir.own_dir`, or not run) with layer, domain and shared rules (`php_rules.py`), then the profiles'
checks on the host (`check` of a profile: e.g. the framework profile's routes check) and line rules
(`tools/lint/greps.py`, rows — `lint/greps.json` of the chain).

Profile — by the project's modules (`tools/lint/lint.py`): none — shared PHP and core layers (plain PHP); a framework
profile — plus its rules; an SDK profile over it — plus the SDK's. Comparison with module examples — `maintain/tools/check/lint-rules.py`,
proof — `maintain/tools/check/lint-proof/php.py`.
"""

from __future__ import annotations
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools" / "lint"))
sys.path.insert(0, str(HERE))
import lint  # noqa: E402  — core dispatcher
import php_container  # noqa: E402
import greps  # noqa: E402  — line rules of the module chain (lint/greps.json), tools/lint/greps.py
import php_rules  # noqa: E402
import php_silence as SILENCE  # noqa: E402,N812  — silence profile for diffs (tools/lint/diff_silence.py)
sys.path.insert(0, str(HERE.parents[2] / "tools" / "lang"))
from terms import en, rx  # noqa: E402
from phpstan import PHP_TOOLS, PHP_TOOLS_COMPOSER, TOOLS_REL, WORK_REL, code_root, container_path, docker, own_phpstan, php_namespace, phpstan_report, phpstan_run, psr4_of, tools_and_work  # noqa: E402,F401

STACK = "php"  # stack name in the module's lint.engine slot
SUB = True  # subproject (--sub): silencing in the diff — only its files


def profile_label(profile) -> str:
    """Modules whose rules are in the run: the chain of the profile module (or the stack)."""
    allm, _ = lint._entries()
    return "modules " + ", ".join(lint.chain(lint.links(profile or STACK)[-1][0], allm))


def src_domains(project: Path, sub: str, root: str, domains: list[str]) -> tuple[set[str], list[str]]:
    """Domains with layout `Domains/{Domain}/src/Modules` and psr-4 `Domains/{Domain}/src` → `{root}\\Domains\\{Domain}` — their
    modules are in the same namespace as `Domains/{Domain}/Modules/*`; without such psr-4 the module namespace is unknown — no module rules."""
    psr4, ok, skipped = psr4_of(project), set(), []
    for d in domains:
        if not (project / sub / "Domains" / d / "src" / "Modules").is_dir():
            continue
        if psr4.get(f"{sub.strip('/')}/Domains/{d}/src") == f"{root}\\Domains\\{d}":
            ok.add(d)
        else:
            skipped.append(d)
    return ok, skipped


def layout(project: Path, sub: str):
    """(code dir, root namespace, Domains dir, domains, domains with `src/Modules` and their psr-4, ones without it) — the
    one discovery of the full run and of `--layers`."""
    sub = code_root(project, sub)
    root = php_namespace(project, sub)
    dom_dir = project / sub / "Domains"
    domains = sorted(p.name for p in dom_dir.iterdir() if p.is_dir()) if dom_dir.is_dir() else []
    src_ok, src_skipped = src_domains(project, sub, root, domains)
    return sub, root, dom_dir, domains, src_ok, src_skipped


def skipped_note(sub: str, root: str, src_skipped: list[str]) -> str:
    return (f"modules in Domains/{{Domain}}/src/Modules without psr-4 `{sub}/Domains/{{Domain}}/src` → `{root}\\Domains\\{{Domain}}` — "
            f"no module rules: {', '.join(src_skipped)}")


def run_php(project: Path, sub: str, container: str, base, no_install=False, profile=None):
    sub, root, dom_dir, domains, src_ok, src_skipped = layout(project, sub)
    cpath = container_path(container, project)
    tag = hashlib.sha1(str(project).encode()).hexdigest()[:8]
    try:  # mounted project — its own .jdi folders (made before any write); stand copy — shared PHP_TOOLS
        tools, work = tools_and_work(project, cpath, tag)
    except OSError as e:
        print(f"{e} — did not run", flush=True)
        return 2
    # The phpat rules class is needed already when phpstan builds its DI container — it is in the tools' autoload, not the project's
    ns = f"DevFrameworkLint\\P{tag}"
    have = docker(container, f"cat {tools}/composer.json 2>/dev/null").stdout
    if docker(container, f"test -x {tools}/vendor/bin/phpstan").returncode or have != PHP_TOOLS_COMPOSER:
        if no_install:
            print(f"framework tools are not installed in {container}:{tools} and --no-install is set — did not run", flush=True)
            return 2
        print(f"installing framework tools into {container}:{tools} (the project's .jdi/state, not the project code)", flush=True)
        docker(container, f"mkdir -p {tools} && cat > {tools}/composer.json", PHP_TOOLS_COMPOSER)
        r = docker(container, f"cd {tools} && rm -f composer.lock && COMPOSER_NO_INTERACTION=1 composer update --no-progress -q")
        if r.returncode:
            sys.stderr.write(r.stdout + r.stderr)
            return 2
    docker(container, f"mkdir -p {work}/cache")
    docker(container, f"mkdir -p {tools}/rules/P{tag}")
    arch = php_rules.render_arch(ns, root, domains, php_rules.domain_modules(dom_dir, src_ok, profile), profile)
    docker(container, f"rm -f {tools}/rules/P{tag}/*.php && cat > {tools}/rules/P{tag}/LayersArchitecture.php", arch)
    # own rules and the structure metric candidates (lint.py only — a project's own phpstan fails on any error)
    for name, code in {**php_rules.render_own_rules(ns, profile), **php_rules.render_metric_rules(ns)}.items():
        docker(container, f"cat > {tools}/rules/P{tag}/{name}.php", code)
    docker(container, f"cat > {work}/rules.neon", php_rules.render_neon(ns + "\\LayersArchitecture", profile, metrics=True, project=project))
    files = []
    if base:
        diff = subprocess.check_output(["git", "diff", "--name-only", "--diff-filter=ACMR", base, "--", sub, ":!.jdi"], cwd=project).decode().split()
        # new task files are not in git yet — git diff does not show them, but a violation in them is a violation too
        new = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", sub, ":!.jdi"], cwd=project).decode().split()
        print(lint.NEW_FILES_NOTE.format(len([f for f in new if f.endswith(".php")])), flush=True)
        diff += new
        files = [f"{cpath}/{f}" for f in sorted(set(diff)) if f.endswith(".php")]
        if not files:
            print(f"{en('lint.php.no_changed')} in {sub} relative to {base}")
            return 0
    includes = php_rules.includes(profile)  # profile phpstan extensions (deprecated SDK API)
    level0 = not own_phpstan(project)  # nothing else checks unknown classes and methods
    neon, cmd = phpstan_run(cpath, sub, work, files, tools=tools, includes=includes, level0=level0)
    docker(container, f"cat > {work}/phpstan.neon", neon)  # via stdin — the file list length is unlimited
    shared = "".join(f" ({sub}/Domains/{s} — shared module, not a domain)" for s in domains if s in php_rules.SHARED)
    print(f"domains (rules 'a domain does not know others'): {', '.join(d for d in domains if d not in php_rules.SHARED) or 'no ' + sub + '/Domains'}{shared}", flush=True)
    if src_skipped:
        print(skipped_note(sub, root, src_skipped), flush=True)
    print(f"rules: {container}:{work} (profile: {profile_label(profile)}"
          + ("; phpstan level 0 — the project has no own phpstan" if level0 else "") + f")\n$ {cmd}", flush=True)
    r = docker(container, cmd)
    report, code = phpstan_report(r.stdout, r.stderr, cpath)
    sys.stdout.write(report)
    # checks of the profiles after phpstan (Laravel — routes.php parsing on the host, no PHP); with --base — added lines
    routes = 0
    for p in php_rules.chain(profile):
        if hasattr(p, "check"):
            sys.stdout.flush()
            routes = p.check(project / sub, root, profile, base) or routes
    # line rules of the module chain (lint/greps.json: strict_types, secrets, mass assignment, storage outside a repository…) —
    # grep on the host; --base — changed files
    sys.stdout.flush()
    pre = sub.strip("/") + "/"
    grep = greps.check(project / sub, greps.rows(profile or STACK),
                       [f[len(pre):] for f in greps.changed(project, sub, base) if f.startswith(pre)] if base else None)
    return (r.returncode if code is None else code) or routes or grep


def run(a, project: Path) -> int:
    if not a.sub:
        sys.exit("php: --sub <subproject dir> is required")
    container = php_container.resolve(project, a.container)
    if not container:  # no container — did not run (exit 2), not red
        print(php_container.hint(project), flush=True)
        sys.exit(2)
    return run_php(project, a.sub, container, a.base, a.no_install, a.profile)


def layers(a, project: Path) -> tuple[int | None, str]:
    """`lint.py php <project> --layers` (slot `layers.check`): the phpat rules of `php_rules.render_arch` with the chain's
    profile — the layer and domain rules of the full run — by phpstan in a throwaway container of the PHP tools image
    (`modules/php/container/php_tools.py`; the project's container is not needed): the project mounted read-only, no
    network, its autoload not loaded (classes are found in the analysed folder; library classes — in `vendor/` when the
    project has it, read by `scanDirectories`, else «partial: library classes not resolved — no vendor/») — no
    project code runs; the framework
    tools — installed once into the user cache folder (`--no-install` — not installed: not run). Findings —
    `file:line: message (tag) 🪪 phpat:<rule>` (the tag — the rule's `RULES.md` row, `lint.rule_tag`); modules without
    psr-4, no `vendor/` — printed and «partial» in the summary."""
    import json
    import shutil
    import tempfile
    sys.path.insert(0, str(HERE.parent / "container"))
    import php_tools  # noqa: PLC0415 — the PHP tools image and docker run
    sub, root, dom_dir, domains, src_ok, src_skipped = layout(project, a.sub or ".")
    if not any((project / sub / layer).is_dir() for layer in php_rules.LAYERS):
        return None, f"layout not recognized — no {', '.join(php_rules.LAYERS)} under {sub.strip('/') or '.'}/"
    if not shutil.which("docker") or subprocess.run(["docker", "info"], capture_output=True).returncode:
        return None, "Docker is not running"
    offline = getattr(a, "no_install", False)
    tag = "jdi-php-tools:" + hashlib.sha256(php_tools.DOCKERFILE.read_bytes()).hexdigest()[:12]
    if offline and subprocess.run(["docker", "image", "inspect", tag], capture_output=True).returncode:
        return None, "the PHP tools image is not built and --no-install is set"
    image, failed = php_tools.image()
    if failed is not None:
        return None, f"docker build php-tools.Dockerfile: {(failed.stderr or failed.stdout).strip()[-200:]}"
    tools = php_tools.cache_dir("lint-tools") / hashlib.sha256(PHP_TOOLS_COMPOSER.encode()).hexdigest()[:10]
    if not (tools / "vendor/bin/phpstan").is_file():
        if offline:
            return None, "the framework PHP tools are not installed and --no-install is set"
        tools.mkdir(parents=True, exist_ok=True)
        (tools / "composer.json").write_text(PHP_TOOLS_COMPOSER, encoding="utf-8")
        cache = php_tools.cache_dir("php") / "composer"
        cache.mkdir(parents=True, exist_ok=True)
        r = php_tools.docker(image, {tools: PHP_TOOLS, cache: "/composer"}, PHP_TOOLS,
                             ["composer", "update", "--no-interaction", "--no-progress", "-q"])
        if r.returncode:
            return None, f"composer update of the framework tools: {(r.stderr or r.stdout).strip()[-200:]}"
    (tools / "rules").mkdir(exist_ok=True)  # the mount point of the run's rules folder
    ns = "DevFrameworkLint\\Layers"
    vendor = (project / "vendor").is_dir()
    partial = ([skipped_note(sub, root, src_skipped)] if src_skipped else []) + \
        ([] if vendor else ["library classes not resolved — no vendor/"])
    for note in partial:
        print(note)
    with tempfile.TemporaryDirectory(prefix="jdi-php-layers-") as tmp:
        rules, work = Path(tmp) / "rules", Path(tmp) / "work"
        (rules / "Layers").mkdir(parents=True)
        (work / "cache").mkdir(parents=True)
        arch = php_rules.render_arch(ns, root, domains, php_rules.domain_modules(dom_dir, src_ok, a.profile), a.profile)
        (rules / "Layers" / "LayersArchitecture.php").write_text(arch, encoding="utf-8")
        (work / "rules.neon").write_text(php_rules.render_layers_neon(ns + "\\LayersArchitecture"), encoding="utf-8")
        neon, _ = phpstan_run("/app", sub, "/work", [], bootstrap=False)
        if vendor:  # library classes resolved by static reflection of vendor/, its autoload not loaded
            neon = neon.replace("\n    paths:\n", "\n    scanDirectories:\n        - /app/vendor\n    paths:\n", 1)
        (work / "phpstan.neon").write_text(neon, encoding="utf-8")
        r = php_tools.docker(image, {project: "/app:ro", tools: f"{PHP_TOOLS}:ro", rules: f"{PHP_TOOLS}/rules:ro",
                                     work: "/work"}, "/work",  # cwd not the project: phpstan loads the cwd's vendor/autoload.php
                             ["php", "-d", "memory_limit=2G", f"{PHP_TOOLS}/vendor/bin/phpstan", "analyse", "-c",
                              "/work/phpstan.neon", "--no-progress", "--error-format=json"], ("--network", "none"))
    data = next((x for x in r.stdout.splitlines() if x.startswith('{"totals"')), None)
    try:
        res = json.loads(data) if data else None
    except ValueError:
        res = None
    if res is None:
        tail = [x for x in (r.stderr + r.stdout).splitlines() if x.strip()][-1:] or [f"exit {r.returncode}"]
        return None, f"phpstan: {tail[0][:300]}"
    files = res.get("files") or {}
    n = 0
    for path, f in sorted(files.items() if isinstance(files, dict) else []):
        rel = path.removeprefix("/app/")
        for x in sorted(f.get("messages", []), key=lambda x: x.get("line") or 0):
            ident = x.get("identifier") or ""
            if not ident.startswith("phpat."):
                continue  # an unknown library class and the like — not a layer rule (no autoload in this run)
            n += 1
            rule = ident.removeprefix("phpat.")
            tag = lint.rule_tag(a.profile or STACK, rule)
            msg = " ".join(x["message"].split())
            n -= tag is None
            print(f"{rel}:{x.get('line') or 0}: {msg} ({tag}) 🪪 phpat:{rule}" if tag else
                  f"{rel}:{x.get('line') or 0}: candidate — verify: {msg} — no RULES.md row for this rule 🪪 phpat:{rule}")
    lock = tools / "composer.lock"
    ver = next((p.get("version", "") for p in (json.loads(lock.read_text(encoding="utf-8")).get("packages") or [])
                if p.get("name") == "phpat/phpat"), "") if lock.is_file() else ""
    return n, f"phpat {ver or '?'}, phpstan in Docker" + (f"; partial: {'; '.join(partial)}" if partial else "")


def setup(project: Path) -> int:
    """Project install (`lint.py php <project> --setup`, called by install.sh): pick the PHP container and remember it for the developer."""
    container = php_container.resolve(project)
    if not container:
        print("lint    project PHP container not chosen — lint.py php will ask on the first run (or --container <name>)")
        return 2
    print(f"lint    project PHP container: {container} (remembered for the developer in {php_container.STORE.name} next to "
          f"php_container.py of module php; to change — PHP_CONTAINER or delete the line)")
    return 0


def finished(output: str) -> bool:
    """The run reached the end (with or without findings) rather than crashed."""
    if "Result is incomplete" in output:  # phpstan: syntax error in a file — rules did not run on it
        return False
    return bool(re.search(rf"\[OK\] No errors|Found [\d+]+ errors?|{rx('lint.php.no_changed')}", output))
