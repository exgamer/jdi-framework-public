#!/usr/bin/env python3
"""Python engine for `tools/lint/lint.py python <project> [--base REV]` (slot `lint.engine` of module `python`): only `uv`
on the host; every tool runs at a pinned version (`RUFF_VERSION`, `MYPY_VERSION` — the one place of the pins; the `format`
slot of `module.json` repeats the ruff pin, the proof checks they match). Parts, in order:
- ruff (`uvx ruff@<pin>`) with the framework's config (`render`: written to `~/.cache/jdi-lint/<project>/ruff.toml`, the
  project's ruff config is not read): rules `RUFF` (a ruff code or prefix → tag; `candidate` — a line «candidate — verify»
  that does not fail the run: structure metrics, noisy signs) and banned APIs `BANNED` (`TID251`, the tag — by the API);
- a file that does not parse — a finding «does not parse» (the file is not analysed, the other files are);
- the form: `ruff format --check` and `ruff check --select I` with the project's own config and its excludes
  (`--force-exclude`; the form the `format` slot writes) — tag `python-format`; a step that fails — its own line, the
  rule findings stay;
- mypy strict inside the project environment: an existing `.venv` is used as is (`uv run --frozen --no-sync --with
  mypy==<pin>`: uv does not sync it, nothing is written into it); no `.venv` — the environment is synced into the cache
  (`--frozen`, nothing is written into the project); the whole project is analysed, findings — of the run's files only;
  no `uv.lock` or no `uv` — «mypy: not run — <reason>», not a crash; mypy stopped early («Duplicate module named», a
  config error) — «not run» with its first error line;
- line rules of the chain (`tools/lint/greps.py`, rows — `lint/greps.json`);
- checks of the chain profiles (`check`).
Scope: with a base — changed and new `.py` files (`greps.changed`; findings of whole files, like gocheck), otherwise every
`.py` file git does not ignore; `.venv`, builds, caches and task folders `docs/tasks/` — never. Finding —
`file:line: message (tag) 🪪 <tool>:<rule>`; summary — `pycheck: files: N; findings: M; candidates: K; ruff: <ran|not
run — reason>; mypy: <ran|not run — reason>`. `--no-install` (review agent) — `uv` offline: a tool not in the uv cache —
«not run». Silenced checks in the diff — profile `python_silence.py` (`SILENCE`, rule `silence:python`).

Profile hook: a module over `python` (a framework: `fastapi`) fills its own slot `lint.engine` with a profile file
(`lint/profile.py`); `lint.py` picks it by the project's modules and the engine loads the chain (`lint.load`). A profile
may define (all optional): `NAME` — its label; `RUFF` — more {code or prefix: (tag, candidate)} (e.g. framework rules);
`BANNED` — more {api: (message, tag)}; `IMMUTABLE_CALLS` — calls allowed in argument defaults (bugbear B008);
`MYPY_PLUGINS` — mypy plugins (installed in the project); `EXCLUDE` — more path globs out of the run (generated
migrations); `check(project, files, base) -> int` — own checks (an import contract run), printing finding lines in the
same form and returning the number of findings; `layers(project, offline, untrusted) -> (findings | None, tool or reason)`
— its layer check on the whole project for `lint.py python <project> --layers` (slot `layers.check`). Its rules go to its own `lint/RULES.md`. Rules of this engine —
`RULES.md` next to this file; proof — `maintain/tools/check/lint-proof/python.py`.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools" / "lint"))
import greps  # noqa: E402  — file scope and line rules of the chain
import lint  # noqa: E402  — core dispatcher: cache, profiles of the chain
sys.path.insert(0, str(HERE))
import python_silence as SILENCE  # noqa: E402,N812  — silence profile for diffs (tools/lint/diff_silence.py)
sys.path.insert(0, str(HERE.parent))
import affected  # noqa: E402  — test-side files and pytest root folders (one rule for mypy and affected tests)

STACK = "python"
RUFF_VERSION = "0.17.6"  # the one place of the pins (the format slot runs `engine.py format`, which reads it)
MYPY_VERSION = "2.4.1"
SKIP = {".venv", "venv", ".tox", ".nox", "node_modules", "build", "dist", "site-packages", "__pycache__", ".jdi", ".git",
        ".mypy_cache", ".ruff_cache", ".pytest_cache"}
TESTS = affected.TESTS
SCRIPTS = ("scripts/**", "**/scripts/**")  # CLI scripts: print is their output
# typed where useful, not strict (conventions.md#typing): mypy does not demand annotations there, the other checks stay
RELAXED = (*TESTS, *SCRIPTS, "migrations/**", "**/migrations/**")
RELAXED_CODES = {"no-untyped-def", "no-untyped-call"}
TIMEOUT = 900

# ruff code or prefix → (tag, candidate); the longest matching key gives the tag
RUFF: dict[str, tuple[str, bool]] = {
    "S301": ("insecure-deserialization", False),  # pickle loads
    "S302": ("insecure-deserialization", False),  # marshal loads
    "S506": ("insecure-deserialization", False),  # yaml.load without a safe loader
    "S307": ("python-dynamic-code", False),  # eval
    "S102": ("python-dynamic-code", False),  # exec
    "S602": ("command-injection", False),  # subprocess with shell=True
    "S604": ("command-injection", False),  # a call with shell=True
    "S605": ("command-injection", False),  # os.system, os.popen
    "S608": ("sql-injection", True),  # SQL built from strings — a candidate: a constant identifier list or input
    "S324": ("weak-crypto", False),  # hashlib md5/sha1 for security
    "S303": ("weak-crypto", False),
    "S311": ("weak-crypto", True),  # `random` — a candidate: a token or not
    "S105": ("hardcoded-secret", True),
    "S106": ("hardcoded-secret", True),
    "S107": ("hardcoded-secret", True),
    "S306": ("insecure-temp-file", False),  # tempfile.mktemp
    "S101": ("assert-as-check", True),  # a candidate: an `assert` for type narrowing is allowed
    "S501": ("tls-client-insecure", False),  # verify=False
    "S323": ("tls-client-insecure", False),  # unverified SSL context
    "S113": ("external-call-without-timeout", False),
    "S202": ("path-traversal", False),  # tarfile.extractall without a filter
    "S701": ("xss", False),  # template autoescape off
    "S110": ("error-swallowed-silently", False),  # except: pass
    "S112": ("error-swallowed-silently", False),  # except: continue
    "E722": ("error-swallowed-silently", False),  # bare except
    "BLE001": ("error-swallowed-silently", False),  # except Exception without re-raise or logging.exception
    "B012": ("error-swallowed-silently", False),  # return in finally
    "ASYNC": ("blocking-call-in-async", False),
    "RUF006": ("async-task-unmanaged", False),  # create_task result not kept
    "RUF012": ("global-mutable-state", False),  # mutable class attribute
    "PLW0603": ("global-mutable-state", False),  # `global` statement
    "T10": ("debug-output-left", False),  # breakpoint, pdb
    "T20": ("debug-output-left", False),  # print, pprint
    "DTZ": ("naive-datetime", False),
    "B006": ("mutable-default-argument", False),
    "B008": ("mutable-default-argument", False),
    "B039": ("mutable-default-argument", False),
    "B904": ("exception-chain-lost", False),
    "B017": ("test-weak-assertion", False),  # assertRaises(Exception)
    "PT011": ("test-weak-assertion", False),  # pytest.raises too broad
    "B": ("logic-error", False),  # other bugbear patterns
    "F401": ("dead-code-left", False),
    "F811": ("dead-code-left", False),
    "F841": ("dead-code-left", False),
    "F": ("logic-error", False),  # undefined names, wrong format strings, comparisons
    "ERA001": ("dead-code-left", True),  # commented-out code — a candidate
    "TRY002": ("python-exception-generic", False),  # raise Exception(...)
    "ANN401": ("any-type-leak", True),  # a candidate: a JSON payload value or a leak
    "UP": ("python-legacy-syntax", False),
    "N8": ("python-naming", False),
    "RET505": ("else-after-return", False),
    "RET506": ("else-after-return", False),
    "RET507": ("else-after-return", False),
    "RET508": ("else-after-return", False),
    "C901": ("complexity-too-high", True),  # structure metrics — candidates (core/style.md, «Code form»)
    "PLR0913": ("too-many-params", True),
    "PLR0917": ("too-many-params", True),  # positional ones (a framework passes endpoint params by name — the agent decides)
    "PLR0911": ("too-many-returns", True),
    "PLR0915": ("function-too-long", True),  # statements, not lines: blank lines, comments, docstrings are not counted
}
METRICS = {"C901": ("max-complexity", 10), "PLR0913": ("max-args", 7), "PLR0917": ("max-positional-args", 4),
           "PLR0911": ("max-returns", 4), "PLR0915": ("max-statements", 40)}
# banned APIs (TID251): api → (message, tag) or (message, tag, candidate)
BANNED: dict[str, tuple] = {
    "pickle": ("pickle on data that crossed a process boundary is unsafe — JSON or a typed format", "insecure-deserialization",
               True),  # a candidate: a local cache of own objects — the agent decides
    "marshal": ("unsafe deserialization — JSON or a typed format", "insecure-deserialization"),
    "shelve": ("pickle underneath — unsafe deserialization", "insecure-deserialization"),
    "subprocess.getoutput": ("runs through a shell — subprocess.run with a list of arguments", "command-injection"),
    "subprocess.getstatusoutput": ("runs through a shell — subprocess.run with a list of arguments", "command-injection"),
}
# ignored in tests: assert, fake secrets, random data, metrics, Any in fixtures, mutable class fields of test doubles
TEST_IGNORE = ["S101", "S105", "S106", "S107", "S311", "C901", "PLR0913", "PLR0917", "PLR0911", "PLR0915", "ANN401",
               "RUF012"]
SCRIPT_IGNORE = ["T201", "T203"]  # print, pprint — the output of a CLI script
OWN_RULES = ("ruff:format", "ruff:I", "mypy:strict")  # config rules of `RULES.md` beyond `RUFF` and `BANNED`
FORM_TAG = "python-format"
MYPY_TAG = "mypy-errors"
MYPY_CODES = ["redundant-expr", "truthy-bool", "ignore-without-code", "possibly-undefined"]


def profiles(profile) -> list:
    """Python modules of the chain profiles over the engine (a framework): see the module docstring."""
    return [lint.load(name) for _, name, _ in lint.links(profile or STACK)[1:]]


def merged(profile) -> tuple[dict, dict, list, list, list]:
    """(RUFF, BANNED, IMMUTABLE_CALLS, MYPY_PLUGINS, EXCLUDE) of the engine and the chain profiles."""
    ruff, banned, calls, plugins, exclude = dict(RUFF), dict(BANNED), [], [], []
    for p in profiles(profile):
        ruff.update(getattr(p, "RUFF", {}))
        banned.update(getattr(p, "BANNED", {}))
        calls += getattr(p, "IMMUTABLE_CALLS", [])
        plugins += getattr(p, "MYPY_PLUGINS", [])
        exclude += getattr(p, "EXCLUDE", [])
    return ruff, banned, calls, plugins, exclude


def target_version(project: Path) -> str:
    """`py3X` from `requires-python` of `pyproject.toml` (the lowest version), else py312."""
    try:
        text = (project / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        return "py312"
    m = re.search(r"^requires-python\s*=\s*['\"][^'\"]*?3\.(\d+)", text, re.M)
    return f"py3{m.group(1)}" if m else "py312"


def toml_list(items) -> str:
    return "[" + ", ".join(json.dumps(i) for i in items) + "]"


def render_ruff(project: Path, profile=None) -> str:
    ruff, banned, calls, _, _ = merged(profile)
    root = project.as_posix()
    src = [root] + ([f"{root}/src"] if (project / "src").is_dir() else [])
    out = ["# Rules of module python (modules/python/lint/RULES.md); built by tools/lint/lint.py python <project> --render.",
           f'target-version = "{target_version(project)}"', f"src = {toml_list(src)}", "", "[lint]",
           f"select = {toml_list(sorted([*ruff, 'TID251']))}", 'ignore = ["N818"]  # an exception name without `Error` — the project decides',
           "", "[lint.per-file-ignores]"]
    out += [f'"{root}/{g}" = {toml_list(TEST_IGNORE)}' for g in TESTS]
    out += [f'"{root}/{g}" = {toml_list(SCRIPT_IGNORE)}' for g in SCRIPTS]
    out += [f'"{root}/**/__init__.py" = ["F401"]  # re-export']
    out += ["", "[lint.mccabe]", f"max-complexity = {METRICS['C901'][1]}", "", "[lint.pylint]",
            f"max-args = {METRICS['PLR0913'][1]}", f"max-positional-args = {METRICS['PLR0917'][1]}",
            f"max-returns = {METRICS['PLR0911'][1]}", f"max-statements = {METRICS['PLR0915'][1]}"]
    if calls:
        out += ["", "[lint.flake8-bugbear]", f"extend-immutable-calls = {toml_list(calls)}"]
    out += ["", "[lint.flake8-tidy-imports.banned-api]"]
    out += [f'"{api}".msg = {json.dumps(ban[0])}' for api, ban in sorted(banned.items())]
    return "\n".join(out) + "\n"


def test_roots(project: Path, files: list[str]) -> list[Path]:
    """Folders pytest puts on `sys.path` (rootdir imports, `from helpers import …`) — mypy sees them on `mypy_path`; two
    roots with the same module name are left out (`affected.pytest_roots`)."""
    return sorted({root for root, _ in affected.pytest_roots(project, files).values()})


def glob_re(glob: str) -> str:
    """A profile's `EXCLUDE` glob as a plain regex for mypy's `exclude` (`*` — inside one folder, `**` — any depth); not
    `fnmatch.translate`: its form changes between Python versions (atomic groups, `\\z`) and mypy's `re` may not read it."""
    return re.escape(glob).replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]")


def render_mypy(project: Path, profile=None, files: list[str] | None = None) -> str:
    _, _, _, plugins, exclude = merged(profile)
    files = py_files(project, None, exclude) if files is None else files
    paths = [p.as_posix() for p in (project / "src", *test_roots(project, files), project) if p.is_dir()]
    dirs = "|".join(re.escape(d) for d in sorted(SKIP | {"docs/tasks"}))
    out = ["# mypy strict of module python (modules/python/conventions.md, #typing); built by lint.py python --render.",
           "[mypy]", "strict = True", "warn_unreachable = True", f"enable_error_code = {', '.join(MYPY_CODES)}",
           "explicit_package_bases = True", f"mypy_path = {':'.join(paths)}",
           f"exclude = (^|/)({dirs}" + "".join("|" + glob_re(g) for g in exclude) + ")(/|$)"]
    if plugins:
        out.append(f"plugins = {', '.join(plugins)}")
    return "\n".join(out) + "\n"


def render(project: Path, profile=None) -> str:
    """The built configs (`lint.py python … --render`): ruff, then mypy."""
    return "# ruff.toml\n" + render_ruff(project, profile) + "\n# mypy.ini\n" + render_mypy(project, profile)


def cache_dir(project: Path) -> Path:
    d = lint.CACHE / (project.name + "-" + hashlib.sha1(str(project).encode()).hexdigest()[:8])
    d.mkdir(parents=True, exist_ok=True)
    return d


def skipped(rel: str, exclude: list[str]) -> bool:
    parts = rel.split("/")
    return bool(SKIP & set(parts[:-1])) or rel.startswith("docs/tasks/") or any(fnmatch.fnmatch(rel, g) for g in exclude)


def py_files(project: Path, base, exclude: list[str]) -> list[str]:
    """Scope: with a base — changed and new `.py` files, otherwise every `.py` file git does not ignore."""
    names = greps.changed(project, ".", base) if base else greps._all(project)
    return [f for f in names if f.endswith((".py", ".pyi")) and not skipped(f, exclude) and (project / f).is_file()]


def uv_env(project: Path) -> dict:
    """The project's `.venv` when it exists (used as is: `run_mypy` passes `--no-sync`), else an environment in the
    cache: nothing is written into the project."""
    env = dict(os.environ, NO_COLOR="1")
    if not (project / ".venv").is_dir():
        env["UV_PROJECT_ENVIRONMENT"] = str(cache_dir(project) / "venv")
    return env


def tag_of(code: str, rules: dict) -> tuple[str, bool] | None:
    keys = [k for k in rules if code.startswith(k)]
    return rules[max(keys, key=len)] if keys else None


def emit(rel: str, line: int, msg: str, tag: str, label: str, candidate: bool) -> None:
    print(f"{rel}:{line}: {'candidate — verify: ' if candidate else ''}{msg} ({tag}) 🪪 {label}")


def call(cmd: list[str], project: Path, env=None) -> subprocess.CompletedProcess | str:
    try:
        return subprocess.run(cmd, cwd=project, env=env, capture_output=True, text=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"{type(e).__name__}: {e}"


def last_line(r: subprocess.CompletedProcess) -> str:
    return ((r.stderr or r.stdout).strip().splitlines() or ["no output"])[-1][:300]


def failure(r: subprocess.CompletedProcess | str) -> str:
    """Why a tool step failed — from stderr only (stdout holds its findings)."""
    if isinstance(r, str):
        return r
    lines = [ln.strip() for ln in (r.stderr or "").splitlines() if ln.strip() and not ln.lstrip().startswith("|")]
    return (lines[-1] if lines else f"exit {r.returncode}, no stderr")[:300]


SYNTAX = (None, "invalid-syntax")  # ruff's code of a file that does not parse


def ban_of(api: str, msg: str, banned: dict) -> tuple:
    """The ban of a TID251 hit: the longest banned api that is the api or its prefix, else the ban whose message ruff
    repeats."""
    keys = [k for k in banned if api == k or api.startswith(k + ".")]
    if keys:
        return banned[max(keys, key=len)]
    return next((b for b in banned.values() if msg.endswith(b[0])), ("", "check-silenced"))


def form_hits(r: subprocess.CompletedProcess | str) -> list | None:
    """Entries of a form step (`ruff format --check`, `ruff check --select I`), without syntax errors (reported once by
    the rule step); None — the step failed (a broken project config). A syntax error makes ruff exit 2 with its JSON."""
    if isinstance(r, str):
        return None
    try:
        out = json.loads(r.stdout or "[]")
    except ValueError:
        return None
    if r.returncode not in (0, 1) and not any(x.get("code") in SYNTAX for x in out):
        return None
    return [x for x in out if x.get("code") not in SYNTAX]


def run_ruff(project: Path, files: list[str], profile, offline: bool) -> tuple[int, int, str]:
    """(findings, candidates, state) of the ruff rules and the form."""
    if not files:
        return 0, 0, "ran (no .py files)"
    if not shutil.which("uvx"):
        return 0, 0, "not run — uv is not installed"
    ruff, banned, *_ = merged(profile)
    cfg = cache_dir(project) / "ruff.toml"
    cfg.write_text(render_ruff(project, profile), encoding="utf-8")
    uvx = ["uvx", *(["--offline"] if offline else []), f"ruff@{RUFF_VERSION}"]
    found = cand = 0
    hits: list[tuple[str, int, str, str, str, bool]] = []
    broken: dict[str, int] = {}  # a file that does not parse → its first error line
    form_failed: list[str] = []
    for i in range(0, len(files), 200):  # in batches — command line length
        part = files[i:i + 200]
        r = call([*uvx, "check", "--no-cache", "--config", str(cfg), "--output-format", "json", *part], project)
        if isinstance(r, str) or r.returncode not in (0, 1):
            return 0, 0, f"not run — {failure(r)}"
        for x in json.loads(r.stdout or "[]"):
            rel = os.path.relpath(x["filename"], project)
            row, code, msg = x["location"]["row"], x.get("code"), x["message"]
            if code in SYNTAX:  # the file is not analysed: one finding with its first error
                if rel not in broken:
                    broken[rel] = row
                    print(f"{rel}:{row}: does not parse — {msg}")
                continue
            if code == "TID251":
                api = (re.match(r"`([^`]+)`", msg) or [None, ""])[1]
                ban = ban_of(api, msg, banned)
                hits.append((rel, row, msg, ban[1], "ruff:TID251", bool(ban[2:3] and ban[2])))
                continue
            tag = tag_of(code, ruff)
            if tag:
                hits.append((rel, row, msg, tag[0], f"ruff:{code}", tag[1]))
        steps = {"format": [*uvx, "format", "--check", "--no-cache", "--force-exclude", "--output-format", "json", *part],
                 "I": [*uvx, "check", "--no-cache", "--force-exclude", "--select", "I", "--output-format", "json", *part]}
        for step, cmd in steps.items():
            r = call(cmd, project)
            got = form_hits(r)
            if got is None:
                form_failed.append(f"ruff:{step}: {failure(r)}")
                continue
            for x in got:
                msg = "not in `ruff format` form — run the stack formatter" if step == "format" else x["message"]
                hits.append((os.path.relpath(x["filename"], project), x["location"]["row"], msg, FORM_TAG,
                             f"ruff:{x.get('code') if step == 'I' else 'format'}", False))
    for rel, row, msg, tag, label, candidate in sorted(hits):
        emit(rel, row, msg, tag, label, candidate)
        cand += candidate
        found += not candidate
    for line in dict.fromkeys(form_failed):
        print(f"the form not checked — {line} (the project's ruff config)")
    found += len(broken)
    return found, cand, "ran" + (f", the form not run — {form_failed[0]}" if form_failed else "")


MYPY_LINE = re.compile(r"^(?P<file>[^:\n]+\.pyi?):(?P<line>\d+)(?::\d+)?: error: (?P<msg>.*?)(?:\s+\[(?P<code>[\w-]+)\])?$")
MYPY_DONE = re.compile(r"^(Success: no issues found|Found \d+ errors? in \d+ files?)", re.M)


def run_mypy(project: Path, files: list[str], every: list[str], profile, offline: bool) -> tuple[int, str]:
    """(findings, state): mypy on the whole project in its environment, findings — of `files` only."""
    if not files:
        return 0, "ran (no .py files)"
    if not shutil.which("uv"):
        return 0, "not run — uv is not installed"
    if not (project / "uv.lock").is_file():
        return 0, "not run — no uv.lock: mypy runs in the project environment (`uv lock`)"
    cfg = cache_dir(project) / "mypy.ini"
    cfg.write_text(render_mypy(project, profile, every), encoding="utf-8")
    targets = sorted({f.split("/", 1)[0] for f in every})
    keep = ["--no-sync"] if (project / ".venv").is_dir() else []  # the project's environment as is: nothing written into it
    cmd = ["uv", "run", "--frozen", *keep, *(["--offline"] if offline else []), "--with",
           f"mypy=={MYPY_VERSION}", "mypy", "--config-file", str(cfg), "--cache-dir", str(cache_dir(project) / "mypy"),
           "--no-pretty", "--show-error-codes", *targets]
    r = call(cmd, project, uv_env(project))
    if isinstance(r, str):
        return 0, f"not run — {r}"
    stopped = "errors prevented further checking" in r.stdout
    if r.returncode not in (0, 1) or not MYPY_DONE.search(r.stdout) or stopped:
        first = next((ln for ln in r.stdout.splitlines() if ": error: " in ln), "")
        return 0, f"not run — {first[:300] if first else last_line(r)}"
    mine, found = set(files), 0
    for line in r.stdout.splitlines():
        m = MYPY_LINE.match(line)
        if m and m["file"] in mine:
            if m["code"] in RELAXED_CODES and any(fnmatch.fnmatch(m["file"], g) for g in RELAXED):
                continue
            found += 1
            emit(m["file"], int(m["line"]), m["msg"], MYPY_TAG, f"mypy:{m['code'] or 'error'}", False)
    return found, "ran"


def run_engine(a, project: Path) -> int:
    base, profile, offline = a.base, a.profile, getattr(a, "no_install", False)
    exclude = merged(profile)[4]
    files = py_files(project, base, exclude)
    every = files if not base else py_files(project, None, exclude)
    print(f"python: {len(files)} .py file(s){' changed' if base else ''}; ruff {RUFF_VERSION}, mypy {MYPY_VERSION}", flush=True)
    found, cand, ruff_state = run_ruff(project, files, profile, offline)
    n_mypy, mypy_state = run_mypy(project, files, every, profile, offline)
    found += n_mypy
    sys.stdout.flush()
    grep = greps.check(project, greps.rows(profile or STACK), greps.changed(project, ".", base) if base else None)
    for p in profiles(profile):
        if hasattr(p, "check"):
            found += p.check(project, files, base)
    print(f"pycheck: files: {len(files)}; findings: {found}; candidates: {cand}; ruff: {ruff_state}; mypy: {mypy_state}",
          flush=True)
    return 1 if found or grep else 0


def run(a, project: Path) -> int:
    return run_engine(a, project)


def layers(a, project: Path) -> tuple[int | None, str]:
    """`lint.py python <project> --layers` (slot `layers.check`): the layer check of the most specific chain profile that
    has one (`layers(project, offline, untrusted)` — its import contracts); none — not run."""
    for p in reversed(profiles(a.profile)):
        if hasattr(p, "layers"):
            return p.layers(project, getattr(a, "no_install", False), getattr(a, "untrusted", False))
    return None, "no layer rules for this project: the layer contracts belong to a framework profile over python"


def finished(output: str) -> bool:
    """The run reached the end (with or without findings) rather than crashed; a file that does not parse — not the end."""
    return bool(re.search(r"^pycheck: files: \d+; findings: \d+; candidates: \d+; ruff: .+; mypy: ", output, re.M)) \
        and not re.search(r"^\S+\.pyi?:\d+: does not parse — ", output, re.M)


def remainder_notes(output: str) -> str:
    """ruff or mypy did not run — their rows are checked by the agent in full."""
    out = ""
    if m := re.search(r"^pycheck: .*; ruff: not run — (.+?); mypy: ", output, re.M):
        out += f"ruff did not run ({m.group(1)}): rows with rule `ruff:*`, `ban:*` — check in full\n"
    if m := re.search(r"^pycheck: .*; ruff: ran, the form not run — (.+?); mypy: ", output, re.M):
        out += f"the form did not run ({m.group(1)}): rows with rule `ruff:format`, `ruff:I` — check in full\n"
    if m := re.search(r"^pycheck: .*; mypy: not run — (.+)$", output, re.M):
        out += f"mypy did not run ({m.group(1)}): the row `mypy:strict` — check typing in full\n"
    return out


def format_main(files: list[str]) -> int:
    """Slot `format`: `engine.py format <files>` — ruff format and import order (the project's ruff config) at the pinned
    version; exit of the first failing step."""
    uvx = ["uvx", f"ruff@{RUFF_VERSION}"]
    for step in (["format", "--no-cache"], ["check", "--no-cache", "--fix", "--select", "I"]):
        code = subprocess.run([*uvx, *step, *files]).returncode
        if code:
            return code
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "format":
        sys.exit(format_main(sys.argv[2:]))
    sys.exit("usage: engine.py format <files>  (the analyzer runs through tools/lint/lint.py python)")
