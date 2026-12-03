#!/usr/bin/env python3
"""Go engine for `tools/lint/lint.py go` (slot `lint.engine` of module `go`): golangci config for the project and the
framework analyzer gocheck (`gocheck/`, rules without a golangci linter).

The config is built for the project (module from `go.mod`, domains from `internal/domains/*`) and written outside the
project — to `lint.cache_dir(<project>)` (`~/.cache/jdi-lint/<name>-<hash8>/`). Without a profile — rules of the language module `go` (core layers, ctx,
errors, imports, names); a profile (by the project's modules: `gosdk-github`, `gosdk`) — plus SDK module rules: its profile (the SDK module's `lint.engine` slot file,
`lint.load`) gives config parts (`PARTS`), domain bans (`DOMAIN_DENY`) and gocheck rule sources (`GOCHECK` — built
together with `gocheck/` into one binary; rules register in gocheck `profiles` and are enabled by the `-sdk` flag).
The module example (`examples/tariff/.golangci.yml`) is the output of `render` (comparison —
`maintain/tools/check/lint-rules.py`), proof — `maintain/tools/check/lint-proof/go.py`.
"""

from __future__ import annotations
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lint"))
import lint  # noqa: E402  — core dispatcher: cache, parallelism, SDK module profiles
import greps  # noqa: E402  — line rules of the module chain (lint/greps.json)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import go_silence as SILENCE  # noqa: E402,N812  — silence profile for diffs (tools/lint/diff_silence.py)
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "lang"))
from terms import en, rx  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "modules"))
import workdir  # noqa: E402  — the task folder prefixes

CACHE = lint.CACHE

def build_tags() -> list[str]:
    """Build tags of the module's integration run (slot `verify.integration`, `-tags x,y`): golangci analyzes files under
    them too — otherwise integration tests and their helpers pass the gates unanalyzed."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "modules"))
    from manifest import read  # noqa: PLC0415 — the one manifest reader
    slots = read(Path(__file__).resolve().parents[1]).get("slots", {})
    tags = [w for c in slots.get("verify.integration", []) for m in re.finditer(r"-tags[= ](\S+)", c) for w in m.group(1).split(",")]
    return list(dict.fromkeys(tags))


HEADER = """# Mechanical rules of the example: each rule below mirrors a checklist rule,
# enabled only after checking that it catches a known violation and is quiet on the example.
# Built by the framework's tools/lint/lint.py (lint.py go <project> --render); edit the generator, not this file.
version: "2"

run:
  tests: true
  relative-path-mode: gomod
  build-tags: [{BUILD_TAGS}]

linters:
  default: none
  enable:
    - containedctx # ctx is not stored in a struct
    - depguard # layers and domain boundaries
    - errcheck # an error is not ignored, including via _
    - errorlint # sentinel errors — errors.Is/As, wrap — %w
    - exhaustive # a switch on an enum covers every value
    - forbidigo # forbidden calls
    - goconst # a string literal repeated in an entry point package — a constant in enum.go
    - gosec # secrets in code, SQL and command injection, path from input
    - nestif # block depth
{nlreturn}    - revive # ctx first, no else after return, ID in names
    - staticcheck # deprecated API, ctx key of a built-in type
  settings:
    depguard:
      rules:
"""

FOOTER = """    errcheck:
      check-blank: true # `_ =` and `v, _ :=` for an error are a loss too (checklist.md #error-not-dropped)
{errcheck_sdk}    errorlint:
      errorf: true # %w, not %v, for an error (checklist.md #error-wrap)
      comparison: true # errors.Is, not == (checklist.md #sentinel-errors)
      asserts: true # errors.As, not a type assertion
    exhaustive:
      default-signifies-exhaustive: true # a new enum value reaches every switch (review-checks.md #beyond-diff)
    forbidigo:
      forbid:
        - pattern: '^context\\.(Background|TODO)$'
          msg: "in business code ctx comes as a parameter; Background — only in main/console/tests"
        # debug output — in all code, including tests and entry points (debug-output-left, checklist.md #no-print)
        - pattern: '^(fmt\\.Print(f|ln)?|print|println)$'
          msg: "{debug_msg}"
      analyze-types: false
    goconst:
      min-len: 2 # a 422 field key (`id`) counts too
      min-occurrences: 2
    gosec:
      includes: [G110, G112, G114, G201, G202, G204, G304, G402, G701, G702, G703] # unpacking without a limit, server without read timeouts, SQL, command, file path from input, TLS checks off or below 1.2 (security.md); secrets — gocheck
    nestif:
      min-complexity: 3 # block depth at most two: `if` in `if` in `if` — 3 (core/style.md, «Code form»)
{nlreturn_settings}    revive:
      rules:
        - name: context-as-argument
        - name: indent-error-flow # no else after a branch with return (checklist.md #no-else)
        - name: superfluous-else # no else after continue/break/panic (checklist.md #no-else)
        - name: unused-parameter # a repository parameter outside the query reads or writes every row (repository-param-unused)
        - name: var-naming
    staticcheck:
      checks: [SA1019, SA1029] # no deprecated API (core/checklist.md #reuse-sdk), a ctx value key — own type (checklist.md #ctx-value-key)
  exclusions:
    # std-error-handling: errcheck does not check Close/Flush/os.Remove/print errors — deferred close after reading
    # (modules/go/conventions.md, #error-not-dropped); close after writing (file, buffered writer) — checked by the reviewer
    presets: [std-error-handling]
    rules:
      # {entry_comment} — entry points: the root ctx is created here (conventions.md item 1)
      - path: '(^|/)(main\\.go|cmd/{entry_sdk})'
        linters: [forbidigo]
        text: 'context\\.(Background|TODO)'
      # a Prometheus collector: Collect has no incoming ctx — its root ctx (with a timeout) is created there (structure.md, path table)
      - path: '(^|/)internal/entrypoints/system/prometheus/'
        linters: [forbidigo]
        text: 'context\\.(Background|TODO)'
      # tests create their own ctx — the rule is about business code (conventions.md item 1)
      - path: '_test\\.go$'
        linters: [forbidigo]
        text: 'context\\.(Background|TODO)'
      # ctx is a business-code rule (conventions.md item 1): pkg/ and migrations are not business code
      - path: '(^|/)(pkg/|internal/migrations/)'
        linters: [forbidigo]
        text: 'context\\.(Background|TODO)'
      # test code outside _test.go (structure.md): e2e harness tests/ and shared fakes internal/testsupport/
      - path: '(^|/)(tests/|internal/testsupport/)'
        linters: [forbidigo]
        text: 'context\\.(Background|TODO)'
      # gosec, containedctx — package code: test data holds fake tokens, queries and paths, a test case table — ctx
      - path: '(_test\\.go$|(^|/)(tests/|internal/testsupport/))'
        linters: [gosec, containedctx]
      # goconst — entry point package code only (422 keys, error texts — enum.go, checklist.md #literal-repeated), not tests
      - path-except: '(^|/)internal/entrypoints/'
        linters: [goconst]
      # goconst — tests repeat literals by design (case tables, expected values)
      - path: '_test\\.go$'
        linters: [goconst]
      # a dictionary entry key = value (sort whitelist `"created_at": "created_at"`) — not a repeat to name
      - source: '^\\s*"[A-Za-z0-9_.]+":\\s*"[A-Za-z0-9_.]+",?\\s*$'
        linters: [goconst]
      # unused-parameter — infrastructure package code only (repositories, adapters: a parameter outside the query —
      # a missing condition, backend architecture/layers.md); elsewhere an unused parameter is not the rule
      - path-except: '(^|/)internal/infrastructure/'
        linters: [revive]
        text: 'unused-parameter'
      # unused-parameter in tests — a fake or stub implements the interface and ignores arguments by design
      - path: '_test\\.go$'
        linters: [revive]
        text: 'unused-parameter'
      # var-naming — abbreviations only (checklist.md #naming); the framework does not forbid ALL_CAPS and underscores
      - linters: [revive]
        text: "(don't use ALL_CAPS|don't use an underscore|don't use underscores|should not use underscores)"

formatters:
  enable:
    - gci # imports in three groups: std / external / own (checklist.md #gofmt-imports)
  settings:
    gci:
      sections: [standard, default, localmodule]
# findings are not truncated (default — 3 identical, 50 per linter): the project's own golangci run sees them all
issues:
  max-issues-per-linter: 0
  max-same-issues: 0
"""

# Config parts without a profile — rules of the language module go; an SDK module profile sets its own (`PARTS` of the profile)
BASE_PARTS = {"nlreturn": "    - nlreturn # blank line before return/continue/break (core/style.md, «Code form»)\n", "errcheck_sdk": "", "debug_msg": "debug output — use a logger (log/slog), in tests — t.Log",
              "nlreturn_settings": "    nlreturn:\n      block-size: 1\n", "entry_comment": "main, cmd/", "entry_sdk": ""}


def profile(sdk):
    """SDK module profile (by the project's modules, `tools/lint/lint.py`) — its `lint.engine` slot file; None — no profile."""
    return lint.load(sdk) if sdk else None


def fill(template: str, sdk) -> str:
    for k, v in (profile(sdk).PARTS if sdk else BASE_PARTS).items():
        template = template.replace("{" + k + "}", v)
    return template.replace("{BUILD_TAGS}", ", ".join(build_tags()))



COMMON_DESC = "internal/common — shared vocabulary without layer dependencies"


def deny(pkg, desc):
    return f'            - pkg: "{pkg}"\n              desc: "{desc}"\n'


def module_of(project: Path) -> str:
    m = re.search(r"^module\s+(\S+)", (project / "go.mod").read_text(encoding="utf-8"), re.M)
    if not m:
        sys.exit(f"no module in {project / 'go.mod'}")
    return m.group(1)


GO_SHARED = ("common", "shared")
# DB and cache clients (depguard prefix match): only infrastructure, bootstrap and migrations import them
STORAGE_CLIENTS = ("gorm.io", "database/sql", "github.com/jackc/pgx", "github.com/jmoiron/sqlx", "github.com/redis/go-redis",
                   "github.com/go-redis/redis")


def domains_of(project: Path):
    root = project / "internal" / "domains"
    return sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []


# internal/ dirs the layer rules know; a mandatory layer dir missing while unknown dirs exist — the rules of that layer are
# silent. Workflow is optional: its note — only when an unknown dir looks like one (internal/workflow, internal/usecases)
LAYER_DIRS = {"domains": "domain", "workflows": "workflow", "entrypoints": "entry point", "infrastructure": "infrastructure"}
KNOWN_INTERNAL = set(LAYER_DIRS) | {"app", "common", "console", "migrations", "testsupport", "pkg"}
WORKFLOW_LIKE = re.compile(r"workflow|usecase|scenario|orchestr", re.I)


def layer_notes(project: Path) -> list[str]:
    """Lines «no internal/<layer> — <layer> rules not applied» when internal/ holds dirs the rules do not know."""
    root = project / "internal"
    dirs = {p.name for p in root.iterdir() if p.is_dir()} if root.is_dir() else set()
    unknown = sorted(dirs - KNOWN_INTERNAL)
    if not unknown:
        return []
    other = ", ".join(f"internal/{d}" for d in unknown)
    return [f"layers: no internal/{d} — {name} rules not applied (dirs outside the layout: {other})"
            for d, name in LAYER_DIRS.items()
            if d not in dirs and (d != "workflows" or any(WORKFLOW_LIKE.search(u) for u in unknown))]


def render_go(project: Path, sdk=None) -> str:
    mod, domains = module_of(project), domains_of(project)
    # internal/domains/common, internal/domains/shared — the project's shared module inside domains (not a domain): every
    # domain knows it, it knows none
    shared = [d for d in domains if d in GO_SHARED]
    domains = [d for d in domains if d not in GO_SHARED]
    out = [fill(HEADER, sdk)]
    out.append('        domain-no-infra:\n          files:\n            - "**/internal/domains/**"\n'
               '            - "!$test" # the rule is about package code, the checklist does not restrict tests\n          deny:\n')
    for sub, desc in [("infrastructure", "the domain does not know infrastructure — port in the domain, adapter in infrastructure"),
                      ("entrypoints", "the domain does not know entry points"), ("workflows", "the domain does not call workflows"),
                      ("app", "the domain does not know the assembly")]:
        out.append(deny(f"{mod}/internal/{sub}", desc))
    for pkg in STORAGE_CLIENTS:
        out.append(deny(pkg, "domain without storage clients — queries in infrastructure"))
    for pkg, desc in getattr(profile(sdk), "STORAGE_DENY", ()) if sdk else ():  # the SDK's storage packages
        out.append(deny(pkg, desc))
    for pkg, desc in profile(sdk).DOMAIN_DENY if sdk else ():  # domain bans of the SDK profile (SDK transport)
        out.append(deny(pkg, desc))
    out.append(deny("net/http", "domain without HTTP"))
    if len(domains) > 1:
        out.append("        # Project domains do not import each other — a rule per domain (domain list — internal/domains/*)\n")
        for d in domains:
            out.append(f'        {d}-no-other-domains:\n          files:\n            - "**/internal/domains/{d}/**"\n'
                       '            - "!$test"\n          deny:\n')
            for other in domains:
                if other != d:
                    out.append(deny(f"{mod}/internal/domains/{other}", "another domain — via a workflow or internal/common"))
    # A domain module does not import a sibling module of the same domain; shared code of modules — internal/domains/<domain>/common
    # (it knows no modules). Exact path match ($) and subpackages (/) — so tariff does not hit tariff_rule;
    # in the rule name a module's "_" becomes "-" (rule names — [a-z0-9-])
    for d in domains:
        modules = sorted(p.name for p in (project / "internal" / "domains" / d).iterdir() if p.is_dir())
        siblings = [m for m in modules if m != "common"]
        for m in modules:
            others = siblings if m == "common" else [o for o in siblings if o != m]
            if not others:
                continue
            desc = ("shared code of the domain does not know its modules" if m == "common"
                    else f"sibling module of domain {d} — link via the consumer module's interface (modules.go), shared code — internal/domains/{d}/common")
            out.append(f'        {d}-{m.replace("_", "-")}-no-other-modules:\n          files:\n            - "**/internal/domains/{d}/{m}/**"\n'
                       '            - "!$test"\n          deny:\n')
            for o in others:
                out.append(deny(f"{mod}/internal/domains/{d}/{o}$", desc))
                out.append(deny(f"{mod}/internal/domains/{d}/{o}/", desc))
    for s in shared if domains else []:
        out.append(f'        domains-{s}-no-domains:\n          files:\n            - "**/internal/domains/{s}/**"\n'
                   '            - "!$test"\n          deny:\n')
        for other in domains:
            out.append(deny(f"{mod}/internal/domains/{other}", "the shared module does not know domains — same rule as internal/common (common-with-logic)"))
    out.append('        workflow-no-workflow:\n          files:\n            - "**/internal/workflows/**"\n'
               '            - "!$test" # an external workflow test imports the workflow itself\n          deny:\n')
    out.append(deny(f"{mod}/internal/workflows", "a workflow does not call another workflow"))
    out.append(deny(f"{mod}/internal/infrastructure", "a workflow takes domain interfaces, not infrastructure"))
    out.append(deny(f"{mod}/internal/entrypoints", "a workflow does not know entry points"))
    out.append('        entrypoint-no-infra:\n          files:\n            - "**/internal/entrypoints/**"\n'
               '            - "!$test"\n          deny:\n')
    out.append(deny(f"{mod}/internal/infrastructure", "entry point — via a service/workflow, infrastructure is assembled in bootstrap"))
    out.append(deny(f"{mod}/internal/app", "an entry point does not know the assembly"))
    out.append('        infrastructure-no-outer:\n          files:\n            - "**/internal/infrastructure/**"\n'
               '            - "!$test"\n          deny:\n')
    out.append(deny(f"{mod}/internal/entrypoints", "infrastructure does not know entry points"))
    out.append(deny(f"{mod}/internal/workflows", "infrastructure does not know workflows — a workflow port is implemented implicitly"))
    # storage queries — only in infrastructure (bootstrap and migrations create clients): workflow and entry point without clients
    out.append('        no-storage-client:\n          files:\n            - "**/internal/workflows/**"\n'
               '            - "**/internal/entrypoints/**"\n            - "!$test"\n          deny:\n')
    for pkg in STORAGE_CLIENTS:
        out.append(deny(pkg, "storage query outside infrastructure — a repository method behind a domain interface"))
    for pkg, desc in getattr(profile(sdk), "STORAGE_DENY", ()) if sdk else ():  # the SDK's storage packages
        out.append(deny(pkg, desc))
    out.append('        common-no-internal:\n          files:\n            - "**/internal/common/**"\n'
               '            - "!$test" # an external test package imports common itself\n          deny:\n')
    for sub in ("domains", "infrastructure", "entrypoints", "workflows", "app"):
        out.append(deny(f"{mod}/internal/{sub}", COMMON_DESC))
    for pkg in ("context", "net/http", *STORAGE_CLIENTS):  # the glossary is pure: values and functions, no I/O
        out.append(deny(pkg, "internal/common — values and pure functions, no I/O (modules/backend/architecture/layers.md, Common)"))
    # pkg/ — code without a domain: may depend on transport (gin) and the SDK response, not on internal/** (structure.md, "pkg/")
    # internal/pkg/ — the project's shared code inside internal: imports its siblings in internal/pkg, not the layers
    out.append('        pkg-no-internal:\n          files:\n            - "**/pkg/**"\n            - "!**/internal/pkg/**"\n          deny:\n')
    out.append(deny(f"{mod}/internal", "pkg/ — code without a domain: does not import internal/** (incl. internal/common); need a domain type — put the code in the domain layer"))
    # lax: everything outside internal/** is allowed; inside — only internal/pkg/ (the longer allow match wins over the deny;
    # the trailing slash keeps internal/pkgutil out)
    out.append('        internal-pkg-no-layers:\n          files:\n            - "**/internal/pkg/**"\n          list-mode: lax\n'
               f'          allow:\n            - "{mod}/internal/pkg/"\n          deny:\n')
    out.append(deny(f"{mod}/internal", "internal/pkg/ — code without a domain: imports only its siblings in internal/pkg, nothing else of internal/"))
    out.append(fill(FOOTER, sdk))
    return "".join(out)



GOCHECK_SRC = Path(__file__).resolve().parent / "gocheck"


def gocheck_sources(sdk=None, tests=False) -> list[Path]:
    """gocheck sources: the module's `gocheck/` and, with a profile, its `GOCHECK` (paths from the profile file); `tests` — plus `*_test.go`."""
    files = [GOCHECK_SRC / "go.mod"] + sorted(GOCHECK_SRC.glob("*.go"))
    if sdk:
        prof = profile(sdk)
        files += [Path(prof.__file__).parent / f for f in prof.GOCHECK]
    return [f for f in files if tests or not f.name.endswith("_test.go")]


def gocheck_tree(sdk=None, tests=False) -> Path:
    """gocheck build dir with the profile's rules — sources as one package in a temp dir of the cache; profile tests —
    `go test` in a dir built with tests=True (the caller removes the dir)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="gocheck-src-", dir=CACHE))
    for f in gocheck_sources(sdk, tests):
        shutil.copyfile(f, work / f.name)
    return work


def gocheck_binary(sdk=None) -> Path:
    """The framework analyzer (gocheck, stdlib only) with the profile's rules — built into the cache once per source version."""
    digest = hashlib.sha1()
    for f in gocheck_sources(sdk):
        digest.update(f.name.encode() + b"\0" + f.read_bytes())
    binary = CACHE / f"gocheck-{digest.hexdigest()[:10]}"
    try:
        os.utime(binary)  # in use: `lint.trim_cache` keeps what was touched within the last hour
    except FileNotFoundError:
        pass
    if not binary.exists():
        work = gocheck_tree(sdk)
        env = dict(os.environ, GOFLAGS="-mod=mod", GOPROXY="off", GOWORK="off")
        try:
            r = subprocess.run(["go", "build", "-o", str(binary), "."], cwd=work, env=env, capture_output=True, text=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        if r.returncode:
            sys.exit("gocheck failed to build:\n" + r.stderr)
    return binary


def changed_go_files(project: Path, base) -> list[str]:
    """Changed and new .go files; a bad revision or not git — an error (exit 2), not "nothing changed"."""
    d = subprocess.run(["git", "diff", "--name-only", "--diff-filter=ACMR", base, "--", "*.go", ":!.jdi"], cwd=project,
                       capture_output=True, text=True)
    if d.returncode:
        print(f"gocheck: git diff {base} failed — {d.stderr.strip()}", flush=True)
        sys.exit(2)
    diff = d.stdout.split()
    new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", "--", "*.go", ":!.jdi"], cwd=project,
                         capture_output=True, text=True).stdout.split()
    prefix = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=project, capture_output=True, text=True).stdout.strip()
    print(lint.NEW_FILES_NOTE.format(len(new)), flush=True)
    return sorted({f.removeprefix(prefix) for f in diff} | set(new))


def run_gocheck(project: Path, base, sdk=None) -> int:
    cmd, stdin = [str(gocheck_binary(sdk)), *(["-sdk", sdk] if sdk else []), str(project)], None
    if base:
        files = changed_go_files(project, base)
        if not files:
            print(f"gocheck: {en('lint.go.no_changed')}", flush=True)
            return 0
        cmd.append("-")  # the list goes via stdin: a big diff does not hit the command line length limit
        stdin = "\n".join(files) + "\n"
    print(f"$ gocheck {project}{' (' + str(len(files)) + ' changed files)' if base else ''}", flush=True)
    r = subprocess.run(cmd, input=stdin, capture_output=True, text=True)
    sys.stdout.write(r.stdout + r.stderr)
    return r.returncode


def run_go(project: Path, base, sdk=None):
    cfg_dir = lint.cache_dir(project)
    cfg = cfg_dir / "golangci.yml"
    cfg.write_text(render_go(project, sdk), encoding="utf-8")
    # findings are not truncated (default — 3 identical, 50 per linter): a red baseline and the reviewer see them all
    # --allow-serial-runners: another golangci (a reviewer's lint.py, a base copy) — wait for it, not fail as a whole
    cmd = ["golangci-lint", "run", "--config", str(cfg), "--concurrency", lint.cpus(), "--max-same-issues", "0",
           "--max-issues-per-linter", "0", "--allow-serial-runners"]
    if base:
        cmd += ["--new-from-rev", base]
    found = domains_of(project)
    shared = "".join(f" (internal/domains/{s} — shared module, not a domain)" for s in found if s in GO_SHARED)
    print(f"domains (rules 'a domain does not import another'): {', '.join(d for d in found if d not in GO_SHARED) or 'no internal/domains'}{shared}", flush=True)
    for note in layer_notes(project):
        print(note, flush=True)
    print(f"config: {cfg}\n$ {' '.join(cmd + ['./...'])}", flush=True)
    env = dict(os.environ, PWD=str(project))  # $PWD — a symlink alias of the project gives a false "0 issues"
    res = subprocess.run(cmd + ["./..."], cwd=project, env=env, capture_output=True, text=True)
    out = res.stdout + res.stderr
    # Project tests do not compile (typecheck error in *_test.go) — it hides the package analysis: rerun without tests
    if res.returncode and re.search(r"_test\.go:\d+:\d+: .*\(typecheck\)", out):
        print(f"project tests do not compile — analysis without tests (--tests=false); the test error is a {en('lint.go.project_problem')}:", flush=True)
        print("\n".join(l for l in out.splitlines() if "_test.go" in l and "(typecheck)" in l), flush=True)
        cmd = cmd + ["--tests=false"]
        res = subprocess.run(cmd + ["./..."], cwd=project, env=env, capture_output=True, text=True)
        out = res.stdout + res.stderr
    # Project code (not tests) does not compile — golangci reports only typecheck and silently turns off the other rules even
    # for packages that build: the reason as a line, rerun without broken packages (and packages that fail to build because of them)
    broken: set[str] = set()
    for _ in range(3):
        # on a typecheck error golangci reports only typecheck — every line with a position belongs to it; a message
        # can be multiline (`could not import …` for a package depending on a broken one)
        errs = [l for l in out.splitlines() if re.match(r"\S+?\.go:\d+:\d+: ", l) and "_test.go:" not in l.split(": ")[0]] \
            if "(typecheck)" in out else []
        new = {os.path.dirname(l.split(":")[0]) or "." for l in errs}
        if not new - broken:
            break
        broken |= new
        print(f"{en('lint.go.broken')}: {', '.join(sorted(broken))} — {en('lint.go.project_problem')}; analysis — without them and "
              "packages importing them:", flush=True)
        print("\n".join("  " + l.removesuffix(" (typecheck)") for l in errs), flush=True)
        fmt = "{{.Dir}}\t{{.ImportPath}}\t{{join .Deps \" \"}}\t{{join .TestImports \" \"}} {{join .XTestImports \" \"}}"
        listed = subprocess.run(["go", "list", "-e", "-f", fmt, "./..."], cwd=project, env=env, capture_output=True, text=True).stdout
        pkgs = [(os.path.relpath(d, project), ip, set(deps.split()), set(tests.split())) for d, ip, deps, tests in
                (l.split("\t") for l in listed.splitlines() if l.count("\t") == 3)]
        bad = {ip for rel, ip, _, _ in pkgs if rel in broken}
        bad |= {ip for _, ip, deps, _ in pkgs if deps & bad}  # imports a broken one (also through other packages)
        rest = sorted("./" + rel for rel, ip, _, tests in pkgs if ip not in bad and not tests & bad)  # tests too
        if not rest:
            print("no packages build — golangci rules were not checked", flush=True)
            out = ""
            break
        res = subprocess.run(cmd + rest, cwd=project, env=env, capture_output=True, text=True)
        out = res.stdout + res.stderr
    sys.stdout.write(out)
    fmt_code = run_formatters_whole(project, base, cfg, env, out) if base else 0
    # rules without a golangci linter (file names, validate tags, paginator SetTimeout) — own AST analyzer
    own = run_gocheck(project, base, sdk)  # also with golangci findings — otherwise gocheck findings would hide behind them
    # line rules of the module chain (`lint/greps.json`: format copies, enum copies, state fields) — tools/lint/greps.py
    sys.stdout.flush()
    grep = greps.check(project, greps.rows(sdk or "go"), greps.changed(project, ".", base) if base else None)
    swag = swag_fresh(project, base)
    run_metrics(project, base, cfg_dir, env, out)  # candidates only: never fails the run
    return res.returncode or fmt_code or own or grep or swag


# Structure metrics — candidates for the reviewer, not findings: golangci has no non-failing level and the project's
# own golangci runs the example config, so they are a separate config of the lint.py run only. Thresholds — defaults
# of the reviewer analyzer; not counted (core/style.md, «Code form»): tests; for parameters — constructors
# `New*`/`new*` and `SetRoutes`; for length — assembly, migrations and repository files (a query is not split).
# Config rule → (tag, threshold); RULES.md rows `metric:<rule>`.
METRICS = {"gocyclo": ("complexity-too-high", 10), "funlen": ("function-too-long", 40), "argument-limit": ("too-many-params", 4)}
METRICS_CFG = """version: "2"
run:
  tests: false
  relative-path-mode: gomod
  build-tags: [{BUILD_TAGS}]
linters:
  default: none
  enable: [funlen, gocyclo, revive]
  settings:
    funlen:
      lines: {funlen}
      statements: -1
      ignore-comments: true
    gocyclo:
      min-complexity: {gocyclo}
    revive:
      rules:
        - name: argument-limit
          arguments: [{argument-limit}]
  exclusions:
    rules:
      - linters: [revive]
        source: '^func (\\([^)]*\\) )?([Nn]ew\\w*|SetRoutes)[\\[(]'
      - linters: [funlen]
        path: '(^|/)internal/(app|migrations)/|(^|/)internal/infrastructure/.*repositor[^/]*\\.go$'
issues:
  max-issues-per-linter: 0
  max-same-issues: 0
  uniq-by-line: false # all three report on the func line: one per line would hide two of them
"""
METRIC_LINE = re.compile(r"^(\S+?\.go):(\d+):\d+: (.+) \((gocyclo|funlen|revive)\)$")


def metrics_config() -> str:
    cfg = METRICS_CFG.replace("{BUILD_TAGS}", ", ".join(build_tags()))
    for rule, (_, limit) in METRICS.items():
        cfg = cfg.replace("{" + rule + "}", str(limit))
    return cfg


def run_metrics(project: Path, base, cfg_dir: Path, env, seen: str = "") -> int:
    """Structure metric candidates: lines `file:line: candidate — verify: … (tag) 🪪 golangci:<rule>` and the summary
    `metrics: candidates: N`; the same line the main golangci run printed (`seen`) — not repeated; another finding on the declaration line does not hide a candidate. Returns the count; a crash —
    «metrics: not run: …», not a failure."""
    cfg = cfg_dir / "metrics.yml"
    cfg.write_text(metrics_config(), encoding="utf-8")
    cmd = ["golangci-lint", "run", "--config", str(cfg), "--concurrency", lint.cpus(), "--allow-serial-runners",
           "--output.text.print-issued-lines=false", "--show-stats=false"] + (["--new-from-rev", base] if base else [])
    res = subprocess.run(cmd + ["./..."], cwd=project, env=env, capture_output=True, text=True)
    if res.returncode not in (0, 1):
        print(f"metrics: not run: golangci-lint exit {res.returncode} — {(res.stderr or res.stdout).strip()[-300:]}", flush=True)
        return 0
    n, printed = 0, {x.strip() for x in seen.splitlines()}
    for line in (res.stdout + res.stderr).splitlines():
        m = METRIC_LINE.match(line.strip())
        if not m or line.strip() in printed:  # the same finding of the main run (its own gocyclo/funlen) — once
            continue
        file, num, msg, linter = m.groups()
        rule = msg.split(":", 1)[0] if linter == "revive" else linter
        if rule not in METRICS:
            continue
        n += 1
        print(f"{file}:{num}: candidate — verify: {msg} ({METRICS[rule][0]}) 🪪 golangci:{rule}", flush=True)
    print(f"metrics: candidates: {n}", flush=True)
    return n


SWAG_CMD = re.compile(r"swag init[^\n`]*")


def swag_fresh(project: Path, base) -> int:
    """The committed `swagger.json` equals a fresh `swag init` (`swagger-status-mismatch`): the command — a `swag init …` line of
    the project's README/Makefile (`-o` replaced by a temp dir), else `swag init -g <file with @title or @BasePath> --parseInternal`.
    Runs when `swag` is installed, a `swagger.json` is in git (none tracked — the one on disk, generated and ignored) and
    (with `--base`) a `.go` file changed; otherwise «not run: …»."""
    import json

    def found(*extra):
        out = subprocess.run(["git", "ls-files", *extra, "*swagger.json"], cwd=project, capture_output=True, text=True).stdout
        return [f for f in out.split() if not any(x in "/" + f for x in ("/vendor/", "testdata", "/node_modules/"))
                and not f.startswith((".jdi/", *workdir.task_prefixes()))]  # the framework copy's examples, task artifacts
    docs = found() or found("--others")
    why = ("swag is not installed" if not shutil.which("swag") else "no swagger.json in git or on disk" if not docs
           else "no changed .go files" if base and not changed_go_files(project, base) else "")
    if why:
        print(f"swag: not run: {why}", flush=True)
        return 0
    cmd = next((m.group(0).strip() for f in sorted(project.glob("README*")) + [project / "Makefile"] if f.is_file()
                for m in SWAG_CMD.finditer(f.read_text(encoding="utf-8", errors="replace"))), None)
    if cmd is None:
        main = next((f for f in subprocess.run(["git", "grep", "-l", "-E", "@(title|BasePath) ", "--", "*.go"], cwd=project,
                                                capture_output=True, text=True).stdout.split()), None)
        if not main:
            print("swag: not run: no swag init command in README/Makefile and no file with @title/@BasePath", flush=True)
            return 0
        cmd = f"swag init -g {main} --parseInternal"
    with tempfile.TemporaryDirectory() as tmp:
        words, args = cmd.split()[2:], []
        while words:  # output dir and types — ours: the project's files stay untouched
            w = words.pop(0)
            if w in ("-o", "--output", "--ot", "--outputTypes"):
                words = words[1:]
            elif not w.startswith(("--output=", "--outputTypes=", "--ot=", "-o=")):
                args.append(w)
        r = subprocess.run(["swag", "init", *args, "-o", tmp, "--outputTypes", "json"], cwd=project, capture_output=True, text=True)
        fresh = Path(tmp) / "swagger.json"
        if r.returncode or not fresh.is_file():
            print(f"swag: not run: `{cmd}` failed — {(r.stderr or r.stdout).strip()[-300:]}", flush=True)
            return 0
        new = json.loads(fresh.read_text(encoding="utf-8"))
        stale = [d for d in docs if json.loads((project / d).read_text(encoding="utf-8")) != new]
        if len(stale) == len(docs):
            for d in stale:
                print(f"{d}:1:1: swagger is stale — regenerate: {cmd} (swagger-status-mismatch)", flush=True)
            return 1
    print(f"swag: fresh ({cmd})", flush=True)
    return 0


def run_formatters_whole(project: Path, base, cfg: Path, env, seen: str) -> int:
    """Formatters (gci) — on whole changed files (`golangci-lint fmt --diff`): `--new-from-rev` takes a finding by the block's
    first line, and a new import inserted into an old group does not change it — only a run without a base sees it."""
    files = [f for f in changed_go_files(project, base) if (project / f).is_file()]
    hits = []
    for i in range(0, len(files), 200):  # in batches — command line length
        res = subprocess.run(["golangci-lint", "fmt", "--diff", "--config", str(cfg), *files[i:i + 200]], cwd=project,
                             env=env, capture_output=True, text=True)
        for m in re.finditer(r"^diff (\S+)\.orig ", res.stdout, re.M):
            if f"{m.group(1)}:" not in seen:
                hits.append(f"{m.group(1)}:1:1: File is not properly formatted (gci)")
    if hits:
        print("formatting of whole changed files (golangci-lint fmt --diff, without --base):\n" + "\n".join(hits), flush=True)
    return 1 if hits else 0



def render(project: Path, sdk=None) -> str:
    """The built golangci config (`lint.py go … --render`)."""
    return render_go(project, sdk)


def run(a, project: Path) -> int:
    return run_go(project, a.base, a.profile)


DEPGUARD = re.compile(r"^(\S+?\.go):(\d+):\d+: (import '([^']+)' is not allowed from list '([\w-]+)'.*?) \(depguard\)$")


def layers(a, project: Path) -> tuple[int | None, str]:
    """`lint.py go <project> --layers` (slot `layers.check`): only depguard of the config `render_go` builds — the layer and
    domain rules of the full run (`--enable-only depguard`); static (packages are type-checked, nothing of the project
    runs: no cgo for a folder of `untrusted_code`, the local Go toolchain, no go.work), nothing written into the project;
    `--no-install` — the module cache only (`GOPROXY=off`). Findings — `file:line: message (tag) 🪪 depguard:<rule>`, the
    tag — the rule's `RULES.md` row (`lint.rule_tag`); a layer folder the rules do not know (`layer_notes`), only `pkg/` —
    printed and «partial» in the summary."""
    if not (project / "go.mod").is_file():
        return None, "layout not recognized — no go.mod at the root"
    inner = {p.name for p in (project / "internal").iterdir() if p.is_dir()} if (project / "internal").is_dir() else set()
    known = inner & (set(LAYER_DIRS) | {"common", "pkg"})
    if not known and not (project / "pkg").is_dir():
        return None, f"layout not recognized — no internal/{{{','.join(LAYER_DIRS)}}} (modules/go/structure.md)"
    if not shutil.which("golangci-lint"):
        return None, "golangci-lint is not installed"
    partial = layer_notes(project) + ([] if known else ["no internal/ layers — only the pkg/ rules applied"])
    for note in partial:
        print(note)
    cfg_dir = lint.cache_dir(project)
    cfg = cfg_dir / "golangci-layers.yml"
    cfg.write_text(render_go(project, a.profile), encoding="utf-8")
    offline = getattr(a, "no_install", False)
    env = dict(os.environ, PWD=str(project), GOTOOLCHAIN="local", GOWORK="off",
               **({"GOPROXY": "off"} if offline else {}),
               **({"CGO_ENABLED": "0"} if getattr(a, "untrusted", False) else {}))
    cmd = ["golangci-lint", "run", "--config", str(cfg), "--enable-only", "depguard", "--concurrency", lint.cpus(),
           "--max-same-issues", "0", "--max-issues-per-linter", "0", "--allow-serial-runners", "./..."]
    try:
        res = subprocess.run(cmd, cwd=project, env=env, capture_output=True, text=True, timeout=1800)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, f"golangci-lint: {type(e).__name__}"
    out = res.stdout + res.stderr
    broken = [x for x in out.splitlines() if "(typecheck)" in x or "level=error" in x]
    if broken or res.returncode not in (0, 1) or not re.search(r"^\d+ issues?[.:]", out, re.M):
        tail = broken[:1] or [x for x in out.splitlines() if x.strip()][-1:] or [f"exit {res.returncode}"]
        if broken and offline and re.search(r"GOPROXY=off|module lookup disabled|cannot find module|missing go\.sum", out):
            return None, f"dependencies not downloaded (no network permission) — {tail[0][:200]}"
        return None, f"packages did not load — {tail[0][:300]}" if broken else f"golangci-lint: {tail[0][:300]}"
    n = 0
    mod = module_of(project)
    for line in out.splitlines():
        m = DEPGUARD.match(line)
        if not m:
            continue
        rule, pkg = m.group(5), m.group(4)
        hint = "/".join(pkg.removeprefix(mod + "/").split("/")[:2])  # internal/workflows — the row naming it
        tag = lint.rule_tag(a.profile or "go", rule, hint)
        n += tag is not None
        print(f"{m.group(1)}:{m.group(2)}: {m.group(3)} ({tag}) 🪪 depguard:{rule}" if tag else
              f"{m.group(1)}:{m.group(2)}: candidate — verify: {m.group(3)} — no RULES.md row for this rule 🪪 depguard:{rule}")
    version = re.search(r"version (\S+)", subprocess.run(["golangci-lint", "--version"], capture_output=True, text=True).stdout)
    tool = f"depguard, golangci-lint {version.group(1) if version else '?'}"
    return n, tool + (f"; partial: {'; '.join(partial)}" if partial else "")


def finished(output: str) -> bool:
    """The run reached the end (with or without findings) rather than crashed."""
    # typecheck outside tests — code not parsed, other linters skipped the package; tests — rerun with --tests=false
    broken = [l for l in output.splitlines() if "(typecheck)" in l and "_test.go:" not in l]
    diff_failed = "Can't process results by diff processor" in output  # --new-from-rev did not apply
    # gocheck — the summary line is required: crashed (no permission, failed to build) — the analysis is incomplete
    own = re.search(rf"^gocheck: ({rx('lint.files')}: \d+; {rx('real.findings')}: \d+(?:; candidates: \d+)?|{rx('lint.go.no_changed')})$", output, re.M)
    return bool(re.search(r"^\d+ issues?[.:]", output, re.M)) and "level=error" not in output and not broken \
        and not diff_failed and bool(own)


def remainder_notes(output: str) -> str:
    """Lines after the remainder: what the run did not check fully."""
    out = ""
    if "--tests=false" in output:
        out += "project tests do not compile — the run went without tests: task tests against the listed rules — by eye in full\n"
    if m := re.findall(rf"^{rx('lint.go.broken')}: (.+?) — {rx('lint.go.project_problem')}", output, re.M):
        out += (f"packages {m[-1]} do not compile — golangci did not check them and packages importing them: task code in them "
                "against the listed rules — by eye in full\n")
    return out
