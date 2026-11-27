#!/usr/bin/env python3
"""Layer and slice boundaries of a Feature-Sliced Design web client (`architecture/layers.md`) — nothing is written into
the project.

    python3 {DF}/modules/frontend/lint/layers.py <project root> [--base REV]
    python3 {DF}/modules/frontend/lint/layers.py <project root> --static [--no-install]   — slot `layers.check`

- FSD roots: folders (not `node_modules`, `dist`, `build`, `vendor`, hidden) with at least two FSD layer folders
  (`app`, `pages`, `widgets`, `features`, `entities`, `shared`), one of them sliced (`widgets`, `features`, `entities`);
  a Nuxt folder (`nuxt.config.*`) with `src/` — its `app/` and `shared/` are framework folders, the layers are in `src/`;
  none — «no FSD layout — skipped», exit 0.
- Imports — the framework's own check (no Node; any slice form, with or without segment folders): every `import`,
  `export … from`, `import()`, `require()` of `.ts .tsx .js .jsx .mjs .vue .svelte` files, resolved by relative path,
  `compilerOptions.paths` (the longest prefix first) and `baseUrl` of `tsconfig*.json` next to `package.json` and of the
  files they reach by relative `extends` and `references` (Nuxt — `.nuxt/tsconfig.app.json`), or the
  alias forms `@/<layer>`, `~/<layer>`, `@<layer>`, `~<layer>`; comments skipped. Test files are checked too: a test
  imports what its slice may import. A finding (tag `domain-module-cross-import`, fails the run):
  `layers:direction` — an import from a higher layer; `layers:cross-slice` — slices of one layer import each other (not
  via an `@x` facet); `layers:public-api` — another slice imported past its `index`; `layers:x-type-only` — a value
  through an `@x` facet (not `import type`, not every name `type X`) or a value export in a facet file. Not findings:
  `shared` segments by a direct path (no barrels), a type import via an `@x` facet, a lower slice's
  `<slice>/test-factories.*` from a test file or an upper layer's `test-factories.*`; a candidate «verify»: a direct path to another slice's `…/ui/…` component.
  The summary counts resolved imports — 0 resolved on a client with imports means the aliases were not understood
  (stated, not a green zero).
- Structure advice — Steiger (https://github.com/feature-sliced/steiger): the project's own `node_modules/.bin/steiger`
  or the framework's pinned `npx --yes steiger@PINNED` (npm cache, not the project); candidates that do not fail, minus
  what contradicts `layers.md` (a `shared` segment index, a `types` segment) and its import and «unused slice» rules
  (blind to slices without segment folders — replaced by the check above). A project config (`steiger.config.*`) —
  every Steiger error fails (the team chose its rules). No Node — advice skipped, imports still checked.
- `--base`: only findings on changed and new files (a folder finding — when a changed file is inside it); the rest —
  a count «outside the task». No changed file under a root — the root is not run.
- `--static` (slot `layers.check`, `core/modules.md`; a system audit): the import check alone on the whole project —
  no Steiger (it runs the project's own binary or config, or downloads); nothing of the project runs; then the slot's
  last line `layers: ran (FSD imports); findings: M` (a root where no import resolved — `ran (FSD imports; partial: …)`)
  or `layers: not run — <reason>` (no FSD layout; no import resolved in any root — the aliases not understood), exit 2 when not run; `--no-install` — accepted (nothing is downloaded anyway); `--all` —
  every finding line, not the first 40 (a system audit reads the whole list).
Output — `path:line: message (tag) 🪪 <rule>`, at most 40 lines, summary `layers: roots: N; imports: R resolved;
findings: M; candidates: K`. Exit: 0 — no findings, 1 — findings.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PINNED = "0.8.1"
LAYERS = {"app", "pages", "widgets", "features", "entities", "shared"}
ORDER = ["shared", "entities", "features", "widgets", "pages", "app"]
UNSLICED = {"shared", "app"}
SLICED = {"widgets", "features", "entities"}
SKIP_DIRS = {"node_modules", "dist", "build", "vendor", "coverage", ".git", ".jdi", ".claude", "docs"}
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte"}
STEIGER_IMPORT_RULES = {"fsd/forbidden-imports", "fsd/no-cross-imports", "fsd/no-public-api-sidestep",
                        "fsd/no-layer-public-api", "fsd/no-higher-level-imports", "fsd/import-locality",
                        "fsd/insignificant-slice"}
TAG = "domain-module-cross-import"
LIMIT = 40
IMPORTS = re.compile(r"""(?:\b(?:import|export)\s+(?:type\s+)?[^'";]*?\bfrom\s*|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)['"]([^'"\n]+)['"]""")
SHARED = re.compile(r"(?:^|/)shared/")


def roots(project: Path) -> list[Path]:
    out = []

    def walk(d: Path, depth: int):
        try:
            subs = [p for p in d.iterdir() if p.is_dir() and not p.name.startswith(".") and p.name not in SKIP_DIRS]
        except OSError:
            return
        names = {p.name for p in subs}
        if "src" in names and any(d.glob("nuxt.config.*")):
            names -= {"app", "shared"}  # Nuxt 4: `app/` (srcDir) and `shared/` are framework folders, the layers — in `src/`
        if len(names & LAYERS) >= 2 and names & SLICED:  # `app` + `shared` alone — Nuxt 4, Go `internal/` — not FSD
            out.append(d)
            return
        if depth < 4:
            for p in sorted(subs):
                walk(p, depth + 1)

    walk(project, 0)
    return out


def package_root(root: Path, project: Path) -> Path:
    d = root
    while True:
        if (d / "package.json").is_file():
            return d
        if d == project or d.parent == d:
            return root.parent if root != project else project
        d = d.parent


def jsonc(text: str):
    """JSON with comments and trailing commas (tsconfig): comments outside strings removed."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        else:
            out.append(c)
        i += 1
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))


def tsconfigs(pkg: Path) -> list[Path]:
    """The package's `tsconfig*.json` and the files they reach by `extends` and `references` (Nuxt writes the aliases into
    `.nuxt/tsconfig.*.json`); package names in `extends` — not followed."""
    out, todo = [], sorted(pkg.glob("tsconfig*.json"))
    while todo:
        f = todo.pop(0).resolve()
        if f in out or not f.is_file():
            continue
        out.append(f)
        try:
            data = jsonc(f.read_text(encoding="utf-8")) or {}
        except (OSError, ValueError):
            continue
        ext = data.get("extends") if isinstance(data, dict) else None
        refs = [r.get("path") for r in data.get("references") or [] if isinstance(r, dict)] if isinstance(data, dict) else []
        for t in ([ext] if isinstance(ext, str) else ext if isinstance(ext, list) else []) + refs:
            if isinstance(t, str) and t.startswith("."):
                q = f.parent / t
                todo.append(q / "tsconfig.json" if q.is_dir() else q if q.suffix == ".json" else q.with_name(q.name + ".json"))
    return out


def aliases(pkg: Path) -> list[tuple[str, bool, list[str]]]:
    """[(prefix, wildcard, [target dirs or files])] from `compilerOptions.paths` of the package's tsconfig files (with
    `extends` and `references`), the longest prefix first (as TypeScript); a `baseUrl` — a wildcard entry with an empty
    prefix, last."""
    out, bases = [], []
    for f in tsconfigs(pkg):
        try:
            opts = (jsonc(f.read_text(encoding="utf-8")) or {}).get("compilerOptions") or {}
        except (OSError, ValueError, AttributeError):
            continue
        base = (f.parent / opts.get("baseUrl", ".")).resolve()
        if opts.get("baseUrl"):
            bases.append(("", True, [str(base) + "/"]))
        for key, targets in (opts.get("paths") or {}).items():
            wild = key.endswith("*")
            out.append((key[:-1] if wild else key, wild,
                        [os.path.join(str(base), t[:-1] if wild and t.endswith("*") else t) for t in targets
                         if isinstance(t, str)]))
    return sorted(out, key=lambda x: -len(x[0])) + bases


def resolve(spec: str, importer: Path, root: Path, paths) -> Path | None:
    if spec.startswith("."):
        return Path(os.path.normpath(importer.parent / spec))
    for prefix, wild, targets in paths:
        if (wild and spec.startswith(prefix)) or (not wild and spec == prefix):
            rest = spec[len(prefix):] if wild else ""
            for t in targets:
                p = Path(os.path.normpath(t + rest))
                if exists_module(p):
                    return p
    m = re.match(r"^(?:[@~]/?)(app|pages|widgets|features|entities|shared)(/.*)?$", spec)
    if m and (root / m.group(1)).is_dir():
        return Path(os.path.normpath(str(root / m.group(1)) + (m.group(2) or "")))
    return None


def exists_module(p: Path) -> bool:
    """A file, a file without its extension, or a folder (its index)."""
    return p.exists() or any(p.with_name(p.name + e).exists() for e in CODE_EXT)


def strip_comments(text: str) -> str:
    """JS/TS comments blanked (newlines kept — line numbers stay); strings and template literals left as they are."""
    out, i, n, quote = list(text), 0, len(text), None
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out[i:j] = " " * (j - i)
            i = j
            continue
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out[i:j] = [x if x == "\n" else " " for x in text[i:j]]
            i = j
            continue
        i += 1
    return "".join(out)


def place(path: Path, root: Path):
    """(layer, slice, rest parts without the extension and a trailing index) or None outside the layers."""
    try:
        parts = list(path.relative_to(root).parts)
    except ValueError:
        return None
    if not parts or parts[0] not in LAYERS:
        return None
    if parts and Path(parts[-1]).suffix in CODE_EXT | {".css", ".scss", ".json", ".svg"}:
        parts[-1] = Path(parts[-1]).stem
    if parts and parts[-1] == "index":
        parts = parts[:-1]
    layer = parts[0]
    if layer in UNSLICED:
        return layer, None, parts[1:]
    return layer, (parts[1] if len(parts) > 1 else None), parts[2:]


TYPE_ONLY = re.compile(r"^(?:import|export)\s+type\b")
EXPORT = re.compile(r"^[ \t]*export\s+(?!type\b)(?:\{[^}]*\}|\*|default\b|(?:const|let|var|function|class|enum|async)\b)", re.M)


def type_only(stmt: str) -> bool:
    """`import type …` / `export type …`, or braces where every name is `type X`; `import()`, `require()` — values."""
    stmt = stmt.strip()
    if TYPE_ONLY.match(stmt):
        return True
    names = re.match(r"^(?:import|export)\s*\{([^}]*)\}", stmt)
    return bool(names) and all(n.strip().startswith("type ") for n in names.group(1).split(",") if n.strip())


def facet_values(text: str) -> list[tuple[int, str]]:
    """Value exports of an `@x` facet file: (line, statement head)."""
    out = []
    for m in EXPORT.finditer(text):
        head = m.group(0).strip()
        if head.startswith("export {") and type_only(head):
            continue
        out.append((text.count("\n", 0, m.start()) + 1, head[:60]))
    return out


def import_findings(root: Path, pkg: Path):
    """([(path, line, message, rule, hard)], resolved imports count)."""
    paths, out, resolved = aliases(pkg), [], 0
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        for name in files:
            f = Path(dirpath) / name
            if f.suffix not in CODE_EXT or name.endswith(".d.ts"):
                continue
            me = place(f, root)
            if not me:
                continue
            try:
                text = strip_comments(f.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                continue
            if "@x" in f.relative_to(root).parts:
                for line, head in facet_values(text):
                    out.append((f, line, f'an @x facet exports a value — only types (`export type`): {head}',
                                "layers:x-type-only", True))
            for m in IMPORTS.finditer(text):
                target = resolve(m.group(1), f, root, paths)
                dep = place(target, root) if target else None
                if not dep:
                    continue
                resolved += 1
                line = text.count("\n", 0, m.start(1)) + 1
                (il, isl, _), (dl, dsl, rest) = me, dep
                spec = m.group(1)
                if ORDER.index(il) < ORDER.index(dl):
                    out.append((f, line, f'import from a higher layer «{dl}»: "{spec}"', "layers:direction", True))
                elif dl in UNSLICED or (dl == il and dsl == isl):
                    continue
                elif rest[:1] == ["@x"]:  # a cross-import facet (`layers.md#cross-entity`): types only
                    if not type_only(m.group(0)):
                        out.append((f, line, f'a value through the @x facet of «{dl}/{dsl}» — only `import type` (a runtime '
                                    f'dependency between entities — a feature or widget): "{spec}"', "layers:x-type-only", True))
                elif dl == il:
                    out.append((f, line, f'slices of one layer import each other «{isl}» → «{dsl}» (the layer above composes '
                                f'them; types — an @x facet): "{spec}"', "layers:cross-slice", True))
                elif rest == ["test-factories"] and test_code(f):
                    continue  # shared test builders of a lower slice (`layers.md#public-api`): test code only
                elif rest and "ui" in rest:
                    out.append((f, line, f'a direct path to a component of «{dl}/{dsl}» — allowed for a heavy component '
                                f'only: "{spec}"', "layers:public-api", False))
                elif rest:
                    out.append((f, line, f'past the public API of «{dl}/{dsl}» — import via its index: "{spec}"',
                                "layers:public-api", True))
    return out, resolved


def test_code(f: Path) -> bool:
    """A test file (`*.test.*`, `*.spec.*`, under `__tests__/`) or a slice's `test-factories.*`."""
    return bool(re.search(r"\.(test|spec)\.", f.name)) or "__tests__" in f.parts or f.stem == "test-factories"


def has_config(pkg: Path) -> bool:
    return any(pkg.glob("steiger.config.*")) or any(pkg.glob(".steiger*"))


def changed(project: Path, base: str) -> set[str] | None:
    try:
        diff = subprocess.run(["git", "diff", "--relative", "--name-only", base], cwd=project, capture_output=True, text=True, timeout=60)
        new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=project, capture_output=True,
                             text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if diff.returncode != 0:
        return None
    return {x for x in (diff.stdout + new.stdout).splitlines() if x}


def run_steiger(pkg: Path, root: Path) -> tuple[list[dict] | None, str]:
    local = pkg / "node_modules" / ".bin" / "steiger"
    if local.is_file():
        cmd, how = [str(local)], "project Steiger"
    elif shutil.which("npx"):
        cmd, how = ["npx", "--yes", f"steiger@{PINNED}"], f"Steiger {PINNED}"
    else:
        return None, "Node (npx) not installed"
    try:
        r = subprocess.run(cmd + [str(root.relative_to(pkg)) if root != pkg else ".", "--reporter", "json"], cwd=pkg,
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, f"{type(e).__name__}"
    text = r.stdout.strip()
    try:
        data = json.loads(text[text.index("["):]) if "[" in text else []
    except ValueError:
        data = None
    if data is None or (r.returncode not in (0, 1) and not data):
        tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["no output"]
        return None, f"{how}: {tail[0][:200]}"
    return data, how


def steiger_findings(pkg: Path, root: Path, project: Path, own_config: bool):
    data, how = run_steiger(pkg, root)
    if data is None:
        return [], f"structure advice not run — {how}"
    out = []
    for d in data:
        loc = d.get("location") or {}
        path = Path(loc.get("path", "")).resolve()
        rule = d.get("ruleName", "?")
        rel = path.relative_to(project).as_posix() if path.is_relative_to(project) else str(path)
        if not own_config and (rule in STEIGER_IMPORT_RULES
                               or (rule == "fsd/public-api" and SHARED.search("/" + rel))
                               or (rule == "fsd/segments-by-purpose" and re.search(r"/types(?:\.\w+)?$", rel))):
            continue  # replaced by the import check or contradicts `layers.md`
        hard = own_config and d.get("severity") == "error"
        msg = " ".join(str(d.get("message", "")).split())
        out.append((path, (loc.get("start") or {}).get("line"), msg, f"steiger:{rule}", hard))
    return out, how + (", project config" if own_config else "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--base")
    ap.add_argument("--static", action="store_true", help="slot layers.check: the import check alone, the slot summary")
    ap.add_argument("--no-install", action="store_true", help="slot layers.check: nothing is downloaded anyway")
    ap.add_argument("--all", action="store_true", help="every finding line (default — the first LIMIT)")
    a = ap.parse_args()
    if a.static and a.base:
        ap.error("--static — the whole project, without --base")
    project = Path(a.project).resolve()
    found = roots(project)
    if not found:
        print("layers: no FSD layout — skipped")
        if a.static:
            print("layers: not run — layout not recognized: no FSD layout (modules/frontend/architecture/layers.md)")
            return 2
        return 0
    scope = changed(project, a.base) if a.base else None
    if a.base and scope is None:
        print(f"layers: base {a.base} not found in git — whole roots checked")
    lines, findings, candidates, outside, ran, resolved_all = [], 0, 0, 0, 0, 0
    unresolved = []  # roots with code but no import resolved: their layer imports not checked
    for root in found:
        rel_root = root.relative_to(project).as_posix() if root != project else ""
        if scope is not None and rel_root and not any(f.startswith(rel_root + "/") for f in scope):
            continue
        pkg = package_root(root, project)
        own_config = has_config(pkg)
        imp, resolved = import_findings(root, pkg)
        adv, how = ([], "structure advice not run — --static") if a.static else steiger_findings(pkg, root, project, own_config)
        ran += 1
        resolved_all += resolved
        note = " — no import resolved: aliases not understood, layer imports NOT checked" if resolved == 0 else ""
        if resolved == 0:
            unresolved.append(rel_root or ".")
        print(f"layers: {rel_root or '.'} — imports resolved: {resolved}{note}; {how}")
        for path, line, msg, rule, hard in imp + adv:
            rel = path.relative_to(project).as_posix() if path.is_relative_to(project) else str(path)
            if scope is not None and not any(f == rel or f.startswith(rel + "/") for f in scope):
                outside += 1
                continue
            where = f"{rel}:{line}" if line else rel
            if hard:
                findings += 1
                lines.append(f"{where}: {msg} ({TAG}) 🪪 {rule}")
            else:
                candidates += 1
                lines.append(f"{where}: {msg} — candidate — verify 🪪 {rule}")
    shown = lines if a.all else lines[:LIMIT]
    for x in shown:
        print(x)
    if len(lines) > len(shown):
        print(f"… and {len(lines) - len(shown)} more — `--all` prints every one")
    extra = f"; outside the task: {outside}" if scope is not None else ""
    print(f"layers: roots: {ran}; imports: {resolved_all} resolved; findings: {findings}; candidates: {candidates}{extra}")
    if a.static:  # the slot's summary — the form of `tools/lint/lint.py` `layers_summary`
        if not resolved_all:
            print("layers: not run — no import resolved: the aliases not understood")
            return 2
        part = f"; partial: no import resolved in {', '.join(unresolved)} — aliases not understood" if unresolved else ""
        print(f"layers: ran (FSD imports{part}); findings: {findings}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
