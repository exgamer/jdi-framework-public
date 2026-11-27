"""FastAPI profile of the Python engine (`modules/python/lint/engine.py`, `tools/lint/lint.py python`; slot `lint.engine` of
module `fastapi`; picked by the project's modules — `fastapi` in the list or detected by `pyproject.toml`).

Over the engine (its profile hook): ruff rules `RUFF` (FastAPI `FAST`), banned APIs `BANNED` (a sync HTTP client,
python-jose), calls allowed in argument defaults `IMMUTABLE_CALLS` (`Depends`, `Query`… — bugbear B008 stays on for the
rest), mypy plugin `pydantic.mypy`, generated Alembic revisions out of the run (`EXCLUDE`); `check` — the layer contracts
of `structure.md#layers` by import-linter (`uvx --from import-linter==<pin> lint-imports`, static import graph: the
project environment is not needed). The config is rendered by the framework from the fixed layout (`render_contracts`,
written to `~/.cache/jdi-lint/<project>/importlinter.ini`; the project's own import-linter config is not read):
- package — `[tool.hatch.build.targets.wheel].packages` (`src/<pkg>`), else `[project].name` normalized (TOML — `tools/deps/pylock.py`),
  else the one package folder under `src/`; gen takes it by `profile.py package <dir>`;
- no `src/<pkg>/domains/` — «layout not recognized», contracts not run (another layout is not flagged wholesale);
- contracts (only layers that exist): layers `bootstrap` > `entrypoints | infrastructure` > `workflows` > `domains` >
  `common`; `domains`, `workflows`, `common` import no framework (`FRAMEWORKS`); infrastructure imports no workflow;
  contexts under `domains/` independent; modules of one context independent (its `common` — shared); workflows
  independent.
Finding — `file:line: message (tag) 🪪 importlinter:<contract>`, only for the run's files; `layers` — the same run on the
whole project for the slot `layers.check` (`lint.py python <project> --layers`). Line rules — `lint/greps.json`;
rules table — `RULES.md` next to this file; proof — `maintain/tools/check/lint-proof/python.py`.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools" / "deps"))
import pylock  # noqa: E402  — the one TOML reader of the Python tools (tomllib, older Python — its subset reader)

NAME = "fastapi"
IMPORT_LINTER_VERSION = "2.16"  # the one place of the pin
TIMEOUT = 600

# ruff code or prefix → (tag, candidate)
RUFF: dict[str, tuple[str, bool]] = {
    "FAST001": ("fastapi-route-form", False),  # response_model repeats the return annotation
    "FAST002": ("fastapi-route-form", False),  # a dependency without Annotated
    "FAST003": ("logic-error", False),  # a path parameter the function does not take
}
BANNED: dict[str, tuple] = {
    "requests": ("a sync HTTP client blocks the event loop — the shared `httpx.AsyncClient` of the composition root",
                 "blocking-call-in-async"),
    "jose": ("python-jose is unmaintained, with open CVEs — PyJWT with an `algorithms` allowlist", "jwt-validation-weak"),
}
IMMUTABLE_CALLS = ["fastapi.Depends", "fastapi.Security", "fastapi.Query", "fastapi.Path", "fastapi.Body", "fastapi.Header",
                   "fastapi.Cookie", "fastapi.Form", "fastapi.File", "fastapi.params.Depends", "fastapi.params.Security"]
MYPY_PLUGINS = ["pydantic.mypy"]
EXCLUDE = ["migrations/versions/*", "*/migrations/versions/*", "alembic/versions/*", "*/alembic/versions/*"]

# import-linter and what it imports at start: a project package of such a name would replace it on the import path
RESERVED = {"importlinter", "grimp", "click", "typing_extensions", "rich", "tomli", "tomllib", "_pytest", "pytest"}
FRAMEWORKS = ["fastapi", "starlette", "sqlalchemy", "httpx", "pydantic", "pydantic_settings", "alembic"]
# contract id → (tag, why); the config rule of `RULES.md` — `importlinter:<id>`
CONTRACTS = {
    "layers": ("layer-dependency-forbidden", "a lower layer imports a higher one or a sibling (structure.md#layers)"),
    "framework-free": ("layer-dependency-forbidden", "domain, workflow and glossary code imports no framework (structure.md#layers)"),
    "infrastructure": ("layer-dependency-forbidden", "an adapter implements a domain Protocol, it imports no workflow (structure.md#layers)"),
    "contexts": ("domain-cross-domain-access", "a context imports another context — the scenario goes to a workflow (structure.md#layers)"),
    "modules": ("domain-module-cross-import", "a module imports a sibling module — shared code goes to the context's `common` (structure.md#layers)"),
    "workflows": ("workflow-calls-workflow", "a workflow imports another workflow (structure.md#layers)"),
}
OWN_RULES = tuple(f"importlinter:{c}" for c in CONTRACTS)
LAYERS = [["bootstrap"], ["entrypoints", "infrastructure"], ["workflows"], ["domains"], ["common"]]


def _toml(project: Path) -> str:
    try:
        return (project / "pyproject.toml").read_text(encoding="utf-8")
    except OSError:
        return ""


def package(project: Path) -> tuple[str, Path] | None:
    """(import name, folder) of the project's package under `src/`, or None. The one source: gen (slot `structure.sample`,
    `package.cmd`) runs `profile.py package <dir>`."""
    src = project / "src"
    text = _toml(project)
    names = re.findall(r"""["']src/([A-Za-z_]\w*)["']""", text)  # hatch / setuptools packages = ["src/x"]
    try:
        name = (pylock.loads(text).get("project") or {}).get("name")
    except ValueError:
        name = None
    if isinstance(name, str):
        names.append(re.sub(r"[-.]+", "_", name).lower())
    for name in names:
        if (src / name / "__init__.py").is_file():
            return name, src / name
    found = sorted(p for p in src.glob("*/__init__.py")) if src.is_dir() else []
    return (found[0].parent.name, found[0].parent) if len(found) == 1 else None


def _subpackages(folder: Path, skip: tuple[str, ...] = ()) -> list[str]:
    return sorted(p.name for p in folder.iterdir()
                  if p.name not in skip and not p.name.startswith(("_", ".")) and
                  ((p.is_dir() and (p / "__init__.py").is_file()) or (p.suffix == ".py" and p.is_file()))) \
        if folder.is_dir() else []


def _mod(name: str) -> str:
    return name[:-3] if name.endswith(".py") else name


def render_contracts(project: Path) -> str | None:
    """import-linter config for the fixed layout (`structure.md#paths`); None — the layout is not recognized."""
    found = package(project)
    if not found or not (found[1] / "domains").is_dir():
        return None
    pkg, root = found
    have = [[layer for layer in row if (root / layer).is_dir()] for row in LAYERS]
    rows = [" | ".join(f"{pkg}.{layer}" for layer in row) for row in have if row]
    out = ["# Layer contracts of module fastapi (modules/fastapi/structure.md#layers); built by lint.py python (profile fastapi).",
           "[importlinter]", f"root_package = {pkg}", "include_external_packages = True", ""]

    def contract(cid: str, kind: str, **fields: list[str]) -> None:
        out.extend([f"[importlinter:contract:{cid}]", f"name = {cid}", f"type = {kind}"])
        for key, values in fields.items():
            out.append(f"{key} =" + "".join(f"\n    {v}" for v in values))
        out.append("")

    if len(rows) > 1:
        contract("layers", "layers", layers=rows)
    pure = [f"{pkg}.{layer}" for layer in ("domains", "workflows", "common") if (root / layer).is_dir()]
    contract("framework-free", "forbidden", source_modules=pure, forbidden_modules=FRAMEWORKS)
    if (root / "infrastructure").is_dir() and (root / "workflows").is_dir():
        contract("infrastructure", "forbidden", source_modules=[f"{pkg}.infrastructure"], forbidden_modules=[f"{pkg}.workflows"])
    contexts = [c for c in _subpackages(root / "domains", ("common",)) if (root / "domains" / c).is_dir()]
    if len(contexts) > 1:
        contract("contexts", "independence", modules=[f"{pkg}.domains.{c}" for c in contexts])
    for c in contexts:
        mods = [_mod(m) for m in _subpackages(root / "domains" / c, ("common",))]
        if len(mods) > 1:
            contract(f"modules-{c}", "independence", modules=[f"{pkg}.domains.{c}.{m}" for m in mods])
    flows = [_mod(m) for m in _subpackages(root / "workflows", ("common",))]
    if len(flows) > 1:
        contract("workflows", "independence", modules=[f"{pkg}.workflows.{m}" for m in flows])
    return "\n".join(out)


CHAIN = re.compile(r"^\s*-?\s*([\w.]+) -> ([\w.]+) \(l\.(\d+)")
HEADING = re.compile(r"^([a-z][\w-]*)\n-+$", re.M)


def _file_of(module: str, src: Path, project: Path) -> str | None:
    base = src.joinpath(*module.split("."))
    for p in (base.with_suffix(".py"), base / "__init__.py"):
        if p.is_file():
            return p.relative_to(project).as_posix()
    return None


def parse(output: str, src: Path, project: Path) -> list[tuple[str, int, str, str, str]]:
    """(file, line, message, tag, label) of the broken contracts: the first link of each import chain."""
    hits = []
    marks = list(HEADING.finditer(output))
    for i, m in enumerate(marks):
        cid = m.group(1)
        key = "modules" if cid.startswith("modules-") else cid
        if key not in CONTRACTS:
            continue
        tag, why = CONTRACTS[key]
        body = output[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(output)]
        first = True
        for line in body.splitlines():
            if not line.strip():
                first = True
                continue
            c = CHAIN.match(line)
            if c and (first or line.lstrip().startswith("-")):
                f = _file_of(c.group(1), src, project)
                if f:
                    hits.append((f, int(c.group(3)), f"`{c.group(1)}` imports `{c.group(2)}` — {why}", tag, f"importlinter:{key}"))
                first = False
            elif c:
                first = False
    return sorted(set(hits))


def contracts(project: Path, offline: bool = False, untrusted: bool = False) -> tuple[list | None, str]:
    """The layer contracts on the project's import graph — the one run of `check` (lint.py) and `layers` (slot
    `layers.check`): (hits of `parse`, the tool) or (None, the reason they did not run). Static: import-linter parses the
    files, the project's code is not imported; `offline` — uv without the network (a tool not in its cache — not run);
    `untrusted` — uv does not read the project's uv config (an index it names). The import path — a temporary folder with
    only a link to the package (no other file of `src/`, no user site, `PYTHONSAFEPATH`); a package named like a Python
    or import-linter module — not run."""
    cfg = render_contracts(project)
    if cfg is None:
        found = package(project)
        where = f"src/{found[0]}/domains/" if found else "a package under src/"
        return None, f"layout not recognized — no {where} (modules/fastapi/structure.md#paths)"
    if not shutil.which("uvx"):
        return None, "uv is not installed"
    pkg = package(project)
    if pkg[0] in RESERVED or pkg[0] in getattr(sys, "stdlib_module_names", ()):
        return None, f"package `{pkg[0]}` shadows a module of Python or import-linter — not run"
    import lint  # the core dispatcher: the cache folder outside the project
    import hashlib
    import tempfile
    cache = lint.CACHE / (project.name + "-" + hashlib.sha1(str(project).encode()).hexdigest()[:8])
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "importlinter.ini").write_text(cfg, encoding="utf-8")
    # the import path — a folder holding only a link to the package: nothing else of `src/` (a `sitecustomize.py`, a
    # `json.py`) is importable, no user site, no cwd on the path — the project's code never runs
    with tempfile.TemporaryDirectory(prefix="jdi-importlinter-") as only:
        (Path(only) / pkg[0]).symlink_to(pkg[1], target_is_directory=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env.update(PYTHONPATH=only, PYTHONNOUSERSITE="1", PYTHONSAFEPATH="1", NO_COLOR="1", COLUMNS="1000")  # no wrapped chains
        cmd = ["uvx", *(["--offline"] if offline else []), *(["--no-config"] if untrusted else []), "--from",
               f"import-linter=={IMPORT_LINTER_VERSION}", "lint-imports", "--config", str(cache / "importlinter.ini"),
               "--no-cache"]
        try:
            r = subprocess.run(cmd, cwd=only, env=env, capture_output=True, text=True, timeout=TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, f"{type(e).__name__}: {e}"
    out = r.stdout + r.stderr
    if r.returncode not in (0, 1) or not re.search(r"Contracts: \d+ kept, \d+ broken", out):
        tail = [ln for ln in out.strip().splitlines() if ln.strip()]
        return None, (tail[-1] if tail else f"exit {r.returncode}")[:300]
    return parse(out, project / "src", project), f"import-linter {IMPORT_LINTER_VERSION}"


def emit(hits: list) -> None:
    for rel, line, msg, tag, label in hits:
        print(f"{rel}:{line}: {msg} ({tag}) 🪪 {label}")


def check(project: Path, files: list[str], base) -> int:
    """Layer contracts on the project's import graph; findings of the run's files. Prints its state line."""
    hits, tool = contracts(project)
    if hits is None:
        print(f"fastapi: {tool}: layer contracts not run" if tool.startswith("layout")
              else f"fastapi: layer contracts not run — {tool}")
        return 0
    mine = set(files)
    found = [h for h in hits if h[0] in mine]
    emit(found)
    print(f"fastapi: layer contracts ran ({tool}); findings: {len(found)}")
    return len(found)


def layers(project: Path, offline: bool = False, untrusted: bool = False) -> tuple[int | None, str]:
    """Slot `layers.check` (`lint.py python <project> --layers`): every broken contract of the whole project."""
    hits, tool = contracts(project, offline, untrusted)
    if hits is None:
        return None, tool
    emit(hits)
    return len(hits), tool


if __name__ == "__main__":  # `profile.py package <dir>` — the package name (gen, slot `structure.sample`); none — exit 1
    if len(sys.argv) == 3 and sys.argv[1] == "package":
        found = package(Path(sys.argv[2]))
        print(found[0] if found else "")
        sys.exit(0 if found else 1)
    print("profile.py package <dir>")
    sys.exit(2)
