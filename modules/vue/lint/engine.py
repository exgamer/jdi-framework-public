#!/usr/bin/env python3
"""Vue engine for `tools/lint/lint.py vue <project> [--base REV]` (slot `lint.engine` of module `vue`): host only, standard
library. Parts, in order:
- own rules (`RULES`; `sfc-size` with a justification comment opening `<script>` — a candidate) and the profile's (`lint.load`, a module over vue — `nuxt`: its `RULES` and `check_file`) on `.vue`,
  `.ts`, `.js` files; finding — `file:line: message (tag) 🪪 vue:<id>` (a profile — `🪪 <profile>:<id>`), a candidate —
  `file:line: candidate — verify: …`, does not fail the run;
- line rules of the chain (`tools/lint/greps.py`, rows — `lint/greps.json`: frontend);
- eslint-plugin-vue rules (`ESLINT`) through the project's own eslint (`node_modules/.bin/eslint` of the project or a parent up
  to the git root) with the framework's options given by `--rule` over the project config: the project config gives the parser
  and plugins, the options are the framework's; only messages of these rules count. No eslint, no `vue` plugin or a config
  that does not load (`nuxi prepare` not run) — «eslint: not run — <reason>», the eslint rows go to the agent.
Scope: with a base — changed and new files (`greps.changed`), otherwise every file git does not ignore.
Summary — `vuecheck: files: N; findings: M; eslint: <ran|not run — reason>`. Rules — `RULES.md` next to this file; proof —
`maintain/tools/check/lint-proof/vue.py`.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools" / "lint"))
import greps  # noqa: E402  — file scope and line rules of the chain
import lint  # noqa: E402  — core dispatcher: profiles of the chain
sys.path.insert(0, str(HERE.parents[2] / "tools" / "modules"))
import workdir  # noqa: E402  — the task folder prefixes

STACK = "vue"
CODE = (".vue", ".ts", ".js", ".mjs", ".mts", ".tsx", ".jsx")
SKIP = ("node_modules/", ".nuxt/", ".output/", "dist/", "coverage/", ".jdi/", *workdir.task_prefixes())
SFC_MAX = 300  # `conventions.md` item 5: a `.vue` file over ~300 lines mixing markup and logic
RULES = {  # id: (tag, message)
    "sfc-size": ("class-too-long", f"a .vue file over {SFC_MAX} lines with markup and logic — split: logic to a composable, parts to child components"),
    "pinia-options": ("pinia-store-form", "a Pinia store in the options form — setup store `defineStore('id', () => { … })`"),
    "style-raw-color": ("design-token-bypassed", "a raw color in a component style — a design token `var(--color-…)`"),
}
CANDIDATES: set[str] = set()
# eslint-plugin-vue rule: (tag, options) — given by `--rule`, the project config only loads the parser and the plugin
ESLINT = {
    "vue/component-api-style": ("vue-sfc-form", ["error", ["script-setup"]]),
    "vue/block-lang": ("vue-sfc-form", ["error", {"script": {"lang": "ts"}}]),
    "vue/block-order": ("vue-sfc-form", ["error", {"order": ["script", "template", "style"]}]),
    "vue/define-macros-order": ("vue-sfc-form", ["error", {"order": ["defineOptions", "defineProps", "defineEmits", "defineModel"]}]),
    "vue/define-props-declaration": ("vue-sfc-form", ["error", "type-based"]),
    "vue/define-emits-declaration": ("vue-sfc-form", ["error", "type-based"]),
    "vue/custom-event-name-casing": ("vue-sfc-form", ["error", "camelCase"]),
    "vue/no-mutating-props": ("vue-prop-mutated", ["error"]),
    "vue/no-use-v-if-with-v-for": ("vue-if-with-for", ["error"]),
}

STYLE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S)
SETUP = re.compile(r"<script\b[^>]*\bsetup\b[^>]*>(.*?)</script>", re.S)
JUSTIFIED = re.compile(r"<script\b[^>]*>\s*(?://|/\*)\s*\S")  # the script opens with a comment: the size justification


def justified(text: str) -> bool:
    """A long `.vue` whose `<script>` opens with a comment — the 1–2 line justification of core `class-too-long`
    (`core/style.md`, «Code form»): a candidate for the reviewer, not a finding."""
    return bool(JUSTIFIED.search(text))
RAW_COLOR = re.compile(r":[^;{}]*?(?<![\w-])(#[0-9a-fA-F]{3,8}\b|(?:rgb|hsl)a?\((?!\s*var\())")
PINIA_OPTIONS = re.compile(r"\bdefineStore\s*\(\s*(?:(['\"`])[^'\"`]*\1\s*,\s*)?\{")


def block_lines(text: str, rx: re.Pattern) -> list[tuple[int, str]]:
    """(line number, line) of the first group of each `rx` match (an SFC block body)."""
    out = []
    for m in rx.finditer(text):
        first = text.count("\n", 0, m.start(1)) + 1
        out += [(first + i, ln) for i, ln in enumerate(m.group(1).split("\n"))]
    return out


def code_lines(text: str) -> int:
    """Lines of a file without blank and pure comment lines (`//`, `/* … */`, `<!-- … -->`)."""
    n, comment = 0, None
    for ln in text.split("\n"):
        s = ln.strip()
        if comment:
            if comment in s:
                comment = None
            continue
        if not s or s.startswith("//"):
            continue
        for start, end in (("/*", "*/"), ("<!--", "-->")):
            if s.startswith(start):
                comment = None if end in s[len(start):] else end
                break
        else:
            n += 1
    return n


def check_file(rel: str, text: str, ctx: dict) -> list[tuple[int, str]]:
    """(line, rule id) of the vue rules on one file."""
    out = []
    if rel.endswith(".vue"):
        if "<template" in text and "<script" in text and code_lines(text) > SFC_MAX:
            out.append((1, "sfc-size"))
        for no, ln in block_lines(text, STYLE):
            s = ln.strip()
            if s.startswith(("--", "/*", "*", "//")) or "{" in s:
                continue  # a token definition, a comment or a selector line
            if RAW_COLOR.search(re.sub(r"var\([^()]*\)", "var()", s)):  # a token fallback `var(--x, #fff)` — allowed
                out.append((no, "style-raw-color"))
    if rel.endswith(CODE):
        for m in PINIA_OPTIONS.finditer(text):
            out.append((text.count("\n", 0, m.start()) + 1, "pinia-options"))
    return out


def files(project: Path, base) -> list[str]:
    """Scope: with a base — changed and new files, otherwise every file git does not ignore; code files only."""
    names = greps.changed(project, ".", base) if base else greps._all(project)
    return [f for f in names if f.endswith(CODE) and not f.startswith(SKIP) and "/node_modules/" not in f
            and (project / f).is_file()]


def profiles(profile) -> list:
    """Python modules of the chain profiles over the engine (nuxt…): their `RULES`, `check_file`, `context`."""
    return [lint.load(name) for _, name, _ in lint.links(profile or STACK)[1:]]


def eslint_bin(project: Path) -> Path | None:
    """`node_modules/.bin/eslint` of the project or a parent folder up to the git root."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=project, capture_output=True, text=True).stdout.strip()
    for d in [project, *project.parents]:
        b = d / "node_modules" / ".bin" / "eslint"
        if b.is_file():
            return b
        if top and d == Path(top):
            break
    return None


def eslint_args(targets: list[str]) -> list[str]:
    """eslint arguments after the binary: JSON output, the framework rules over the project config, the targets."""
    args = ["--format", "json", "--no-warn-ignored"]
    for rule, (_, opts) in ESLINT.items():
        args += ["--rule", json.dumps({rule: opts})]
    return args + targets


def eslint_findings(report: str, root: Path) -> list[tuple[str, int, str, str]]:
    """(file from root, line, rule, message) of the `ESLINT` rules in eslint's JSON report."""
    out = []
    for f in json.loads(report or "[]"):
        try:
            rel = Path(f["filePath"]).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = f["filePath"]
        out += [(rel, m.get("line") or 1, m["ruleId"], m.get("message", "")) for m in f.get("messages", [])
                if m.get("ruleId") in ESLINT]
    return out


def run_eslint(project: Path, targets: list[str]) -> tuple[int, str]:
    """(findings, state) of the eslint part; state — «ran» or «not run — <reason>»."""
    sfc = [f for f in targets if f.endswith(".vue")]
    if not sfc:
        return 0, "ran (no .vue files)"
    b = eslint_bin(project)
    if b is None:
        return 0, "not run — no node_modules/.bin/eslint in the project (dependencies not installed)"
    try:
        r = subprocess.run([str(b), *eslint_args(sfc)], cwd=project, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 0, f"not run — {e}"
    try:
        found = eslint_findings(r.stdout, project)
    except ValueError:
        reason = (r.stderr.strip().splitlines() or ["no JSON report"])[-1][:200]
        return 0, f"not run — {reason}"
    for rel, line, rule, msg in found:
        print(f"{rel}:{line}: {msg} ({ESLINT[rule][0]}) 🪪 eslint:{rule}")
    return len(found), "ran"


def run(a, project: Path) -> int:
    scope = files(project, a.base)
    mods = profiles(a.profile)
    ctx: dict = {"project": project}
    for p in mods:
        ctx.update(p.context(project) if hasattr(p, "context") else {})
    found = 0
    for rel in scope:
        text = (project / rel).read_text(encoding="utf-8", errors="replace")
        hits = [(line, rid, STACK, RULES, CANDIDATES) for line, rid in check_file(rel, text, ctx)]
        for p in mods:
            hits += [(line, rid, p.NAME, p.RULES, getattr(p, "CANDIDATES", set())) for line, rid in p.check_file(rel, text, ctx)]
        for line, rid, owner, rules, cands in sorted(hits):
            tag, msg = rules[rid]
            if rid in cands or rid in ctx.get("candidates", set()) or rid == "sfc-size" and justified(text):
                print(f"{rel}:{line}: candidate — verify: {msg} ({tag}) 🪪 {owner}:{rid}")
                continue
            print(f"{rel}:{line}: {msg} ({tag}) 🪪 {owner}:{rid}")
            found += 1
    sys.stdout.flush()
    grep = greps.check(project, greps.rows(a.profile or STACK), greps.changed(project, ".", a.base) if a.base else None)
    n_es, state = run_eslint(project, scope)
    found += n_es
    print(f"vuecheck: files: {len(scope)}; findings: {found}; eslint: {state}", flush=True)
    return 1 if found or grep else 0


def finished(output: str) -> bool:
    """The run reached the end (with or without findings) rather than crashed."""
    return bool(re.search(r"^vuecheck: files: \d+; findings: \d+; eslint: ", output, re.M))


def remainder_notes(output: str) -> str:
    """eslint did not run — its rows (`eslint:*`) are checked by the agent in full."""
    m = re.search(r"^vuecheck: .*; eslint: not run — (.+)$", output, re.M)
    return (f"eslint did not run ({m.group(1)}): rows with rule `eslint:*` — check in full\n") if m else ""
