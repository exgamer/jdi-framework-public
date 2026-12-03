#!/usr/bin/env python3
"""Rule pack of a role for a model window (`approaches/process/models.md`, rules pack): the same files the role reads in
Step 1 of its SKILL — verbatim blocks, by priority, within a token budget. No retelling: each block is a piece of a
framework file or task artifact with a header «— from <file>#<anchor>» (or «, «Section»»).

  pack.py rules <role> --project P --task K --id T [--budget N] [--dry]
  pack.py task --project P --task K --id T [--budget N] [--around N] [--dry]
  pack.py orchestrator --project P [--budget N] [--dry]

Role — a recipe key of `tools/context/recipes.json` (code, review, qa, analyst, architect, security; qa-cases, qa-tests —
qa). Module files — by the `tools/modules/slots.py` table (the project's first table). Task layers — from the «files»
column of row T of `{TASKS}/K/plan.md` (short path, no plan.md — the line `Files: …` of `{TASKS}/K/state.md`) by the
project map (`tools/map/map.py`: a file's layer; a new file — the layer of the files of its dir); neither row nor line —
exit 2; no map or layers — layers unknown: all sections are taken («in doubt — read»). The row's
«context» column — `design.md` sections, topics of `sdk.topics`, `patterns`, `architecture`, measures `threats: Th…`.
Priority (recipe field p): 1 — the mandatory part, never cut: stops (`subagent.md` items and `principles.md` sections from
the recipe's `stops`), threats.md measures and **E** checklist items — of security sections and own layers
(`checklist_must`, layer words without generic `layer_generic`; layers unknown — all the role's sections); other **E**
items — `o_rest` (2); then by the recipe. Cutting — whole blocks from the bottom: the first block that does not fit and
everything below — «not included» (at the end of the pack: a line per file — blocks and tokens, and the total; the list's
room is in the budget). Tokens — characters / chars_per_token of the role's model card (`.jdi/models.json`,
`tools/models/models.py`), no config — 3.5. Budget — --budget, without it — the card's pack_budget.
Output — `.jdi/tmp/tasks/K/pack-T-<role>-rules.md` (`workdir.task_tmp`: generated, never committed; a key or row id with
other than letters, digits, `_`, `.`, `-` (`+` in an id) — exit 2; --dry — not written); stdout — path, size, «not
included» (up to 10 lines).
`task` — task context `.jdi/tmp/tasks/K/pack-T-context.md`: files of row T, «Layer contracts» of `design.md`, facts from
code (search over project files, Go and PHP): exported symbols of the task files and their calls outside the task files
(count, up to 5 places `file:line`, «do not change the signature»), test helpers of the own package (signatures), field
types of nearby entities (type → where); by the map — neighbours of the task module (types and signatures of files of
its own and adjacent layers, an interface — whole, no implementation) and fragments of the changed files (declarations
±N lines); no map — «map: none». Never cut: the header and the task files; cutting — fragments, then neighbours, then code
facts, then «Layer contracts». Budget — --budget, without it — `role_budget` of `tools/models/models.py` for the code
role's card: window − output − work reserve − the runtime's fixed part (slot `runtime.request`) − pack_budget.
`orchestrator` — the compact orchestrator pack `.jdi/pack-orchestrator.md` (`models.md`, «Compact orchestrator»): recipe
`orchestrator` of `recipes.json`, verbatim sections by priority; budget — --budget, without it — the window of the session
model card (config `default`) minus output, the work reserve and the runtime's fixed part (slot `runtime.request`).
Md tokens are matched in English and Russian (tools/lang/terms.py: pack.*, plan.col.*, mark.error, refs.*).
Exit: 0 — pack built; 2 — no role recipe, budget, project or task files (orchestrator — no session model card); 3 — p 1 does not fit the budget: the task does not fit
the window (pack not written, the old one removed); for `task` — the header and task files do not fit.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import re
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
RECIPES = DF / "tools" / "context" / "recipes.json"
sys.path.insert(0, str(DF / "tools" / "models"))
from models import CHARS_PER_TOKEN, Models, role_budget, runtime_fixed  # noqa: E402

sys.path.insert(0, str(DF / "tools" / "lang"))
from terms import TERMS, en, forms, rx, which  # noqa: E402

sys.path.insert(0, str(DF / "tools" / "modules"))
from workdir import TASKS_REL, task_dir, task_tmp  # noqa: E402 — the task folder; the run files folder: packs are generated, never committed

CONFIG_ROLE = {"qa": "qa-tests"}  # recipe role → models config role
ITEM_RE = re.compile(r"^(?:-|\d+[a-zа-я]?\.)\s")
O_RE = re.compile(r'^\s*(?:-|\d+[a-zа-я]?\.)\s+(?:<a id="[^"]+"></a>\s*)?\*\*' + rx("mark.error") + r'\*\*')
HEAD_RE = re.compile(r"^(#{1,6})\s+(.*)$")
ANCHOR_TAG = re.compile(r'\s*<a id="[^"]+"></a>\s*')
# reference to items/sections: «`conventions.md` item 6» / «п. 6», «items 3, 4» / «пп. 3, 4»; «, «Section»» / «, "Section"»
REF_RE = re.compile(r"`((?:\.\./|core/)?[\w./-]*(?:conventions|style)\.md)`(?:,?\s*" + rx("refs.items", "refs.item")
                    + r"\s*([\dа-яa-z,\s–-]+?)(?=[;)]|$| <| —)|,\s*(?:«([^»]+)»|\"([^\"]+)\"|“([^”]+)”))?")
PACK_KEYS = [k for k in TERMS if k.startswith("pack.")]


def variants(s: str) -> tuple:
    """All forms of a recipe name (section, item, heading word): English in the recipe, Russian in old md files."""
    k = next((k for k in PACK_KEYS if s.casefold() in (f.casefold() for f in forms(k))), None)
    return forms(k) if k else (s,)


def wordset(words) -> list[str]:
    """Lowercase heading words of a recipe list with all their forms."""
    return [f.lower() for w in words for f in variants(w)]
STDOUT_MAX = 10


class Block:
    def __init__(self, p: int, ref: str, lines: list[str]):
        self.p, self.ref, self.lines = p, ref, lines

    def text(self) -> str:
        return f"— from {self.ref}\n\n" + "\n".join(self.lines).strip("\n") + "\n\n"


def disp(path: Path, project: Path) -> str:
    """Path in a block header: a framework file — `{DF}/…`, a project file — from the project root."""
    try:
        return "{DF}/" + path.resolve().relative_to(DF).as_posix()
    except ValueError:
        return path.resolve().relative_to(project.resolve()).as_posix()


# ---------- cutting markdown ----------

def read(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").split("\n")
    except OSError:
        return []


def fenced(lines: list[str]) -> list[bool]:
    out, inside = [], False
    for ln in lines:
        if ln.lstrip().startswith("```"):
            out.append(True)
            inside = not inside
            continue
        out.append(inside)
    return out


def headings(lines: list[str]) -> list[tuple[int, int, str]]:
    """[(line, level, heading without anchors)] outside code blocks."""
    fz = fenced(lines)
    out = []
    for i, ln in enumerate(lines):
        m = HEAD_RE.match(ln)
        if m and not fz[i]:
            out.append((i, len(m.group(1)), ANCHOR_TAG.sub(" ", m.group(2)).strip()))
    return out


def section_at(lines: list[str], i: int) -> list[str]:
    hs = headings(lines)
    level = next(lv for j, lv, _ in hs if j == i)
    end = next((j for j, lv, _ in hs if j > i and lv <= level), len(lines))
    return trim(lines[i:end])


def trim(lines: list[str]) -> list[str]:
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    while lines and not lines[0].strip():
        lines = lines[1:]
    return lines


def by_title(lines: list[str], title: str) -> tuple[int, list[str]] | None:
    """First section whose heading starts with the title (any of its forms)."""
    alts = tuple(a.replace("`", "") for a in variants(title))  # code in a heading («Entrypoint `web`») — without backticks
    for i, _, t in headings(lines):
        if t.replace("`", "").startswith(alts):
            return i, section_at(lines, i)
    return None


def item_at(lines: list[str], i: int) -> list[str]:
    """Item or paragraph from line i: continuation — indented lines (code in the item) up to a blank line without indent."""
    out, j = [lines[i]], i + 1
    while j < len(lines) and (lines[j].startswith((" ", "\t")) or
                              (not lines[j].strip() and j + 1 < len(lines) and lines[j + 1].startswith((" ", "\t")))):
        out.append(lines[j])
        j += 1
    return trim(out)


def by_anchor(lines: list[str], anchor: str) -> list[str] | None:
    tag = f'<a id="{anchor}"></a>'
    i = next((k for k, ln in enumerate(lines) if tag in ln), None)
    if i is None:
        return None
    hs = {j for j, _, _ in headings(lines)}
    if i in hs:
        return section_at(lines, i)
    if lines[i].strip() == tag:
        nxt = next((k for k in range(i + 1, min(i + 3, len(lines))) if lines[k].strip()), None)
        if nxt in hs:
            return section_at(lines, nxt)
    return item_at(lines, i)


def numbered(lines: list[str], n: str) -> list[str] | None:
    fz = fenced(lines)
    i = next((k for k, ln in enumerate(lines) if not fz[k] and re.match(rf"^{re.escape(n)}\.\s", ln)), None)
    return item_at(lines, i) if i is not None else None


def sections(lines: list[str]) -> list[tuple[str, list[str]]]:
    """A file by level-2 sections: [(heading | '', lines)]; the intro — without the level-1 heading."""
    hs = [(i, t) for i, lv, t in headings(lines) if lv == 2]
    first = hs[0][0] if hs else len(lines)
    intro = [ln for ln in lines[:first] if not ln.startswith("# ")]
    out = [("", trim(intro))] if trim(intro) else []
    for k, (i, t) in enumerate(hs):
        end = hs[k + 1][0] if k + 1 < len(hs) else len(lines)
        out.append((t, trim(lines[i:end])))
    return out


# ---------- project: slot table, plan row, layers ----------

def slot_table(project: Path) -> tuple[str, dict[str, list[tuple[str | None, str]]]]:
    """(table title, {slot: [(map key | None, path{#anchor})]}) — the first `slots.py` table; commands are skipped."""
    r = subprocess.run([sys.executable, str(DF / "tools" / "modules" / "slots.py"), "--project", str(project)],
                       capture_output=True, text=True)
    title, table = "", {}
    for ln in r.stdout.split("\n"):
        if ln.startswith("## "):
            if title:
                break
            title = ln[3:]
            continue
        m = re.match(r"^\| `([\w.-]+)` \| (.*) \| [^|]* \|$", ln)
        if not m or not title or m.group(2).startswith("— "):
            continue
        vals = []
        for part in m.group(2).split(" + "):
            for e in part.split("; "):
                key, _, v = e.rpartition(" → ")
                v = v.strip()
                if v.startswith("{DF}/") and " " not in v:
                    vals.append((key or None, v))
        table[m.group(1)] = vals
    return title, table


def resolve(v: str) -> tuple[Path, str | None]:
    path, _, anchor = v.removeprefix("{DF}/").partition("#")
    return DF / path, anchor or None


PLAN_COLS = ("plan.col.id", "plan.col.task", "plan.col.files", "plan.col.context", "plan.col.deps", "plan.col.wave",
             "plan.col.status")


PATHS_FROM = re.compile(r"^\s*\**(?:Paths from|Пути от)\**\s*:\s*`?([^`\s]+?)/?`?\s*$", re.M | re.I)


def nested_repos(project: Path) -> list[str]:
    """Folders of git repositories inside a project folder that is not one itself (a multi-repo project), up to 3 levels."""
    if (project / ".git").exists():
        return []
    out = []
    for depth in ("*/.git", "*/*/.git", "*/*/*/.git"):
        out += [g.parent.relative_to(project).as_posix() for g in project.glob(depth) if ".jdi" not in g.parts]
    return sorted(set(out))


def plan_row(project: Path, task: str, tid: str) -> dict | None:
    """Row T of the plan.md task table: {English column name: cell}; Russian headers are read too. Key `_base` — the
    folder plan paths are written from (`Paths from: <dir>` in the plan header), when given. A group id `T3+T4`
    (`plan.py groups`, one agent) — the rows merged: the first row's cells, «files» and «context» of all, joined."""
    if "+" in tid:
        rows = [r for r in (plan_row(project, task, t) for t in tid.split("+")) if r]
        if not rows:
            return None
        out = dict(rows[0])
        for col, sep in ((en("plan.col.files"), ", "), (en("plan.col.context"), "; ")):
            vals = [r.get(col, "") for r in rows if r.get(col, "") not in ("", "—", "-")]
            if vals:
                out[col] = sep.join(vals)
        out[en("plan.col.id")] = tid
        return out
    lines = read(task_dir(project, task) / "plan.md")
    m = PATHS_FROM.search("\n".join(lines[:40]))
    cols = None
    for ln in lines:
        if not ln.startswith("|"):
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", ln.strip().strip("|"))]  # `\|` — inside a cell
        if cells and is_id(cells[0]):
            cols = [en(k) if (k := which(c, *PLAN_COLS)) else c for c in cells]
            continue
        if cols and cells and cells[0] == tid and len(cells) == len(cols):
            return dict(zip(cols, cells), **({"_base": m.group(1).strip("/") + "/"} if m else {}))
    return state_row(project, task)


def state_row(project: Path, task: str) -> dict | None:
    """Short path (no plan.md): the line `Files: a, b` of `{TASKS}/K/state.md` → {files: …} (`role-chain.md`, «Short
    path»)."""
    for ln in read(task_dir(project, task) / "state.md"):
        label, sep, rest = ln.partition(":")
        if sep and which(label, "plan.col.files") and rest.strip():
            return {en("plan.col.files"): rest.strip()}
    return None


def is_id(cell: str) -> bool:
    return which(cell, "plan.col.id") is not None


def context_of(row: dict | None) -> dict[str, list[str]]:
    """Column «context»: `design: A, B; sdk.topics: domain; threats: Th1` → {name: [values]}."""
    out = {}
    for part in (row or {}).get(en("plan.col.context"), "").split(";"):
        name, sep, vals = part.partition(":")
        if sep:
            out.setdefault(name.strip().strip("`"), []).extend(v.strip().strip("`") for v in vals.split(",") if v.strip())
    return out


def expand(p: str) -> list[str]:
    m = re.search(r"\{([^{}]*)\}", p)
    if not m:
        return [p]
    return [x for alt in m.group(1).split(",") for x in expand(p[:m.start()] + alt.strip() + p[m.end():])]


def task_layers(project: Path, row: dict | None) -> tuple[list[str] | None, str]:
    """(task layers | None — unknown, where from)."""
    if not row:
        return None, "no task row"
    pats = [x for f in file_cells(row)
            for x in expand(re.sub(r"\s*\(.*?\)\s*$", "", f.strip().strip("`")))]
    base = row_base(project, row)
    pats = [base + p.replace("...", "*") for p in pats if p and p not in ("—", "-")]
    sys.path.insert(0, str(DF / "tools" / "map"))
    import map as projmap  # noqa: E402 — tools/map/map.py
    with contextlib.redirect_stdout(io.StringIO()):
        data, code = projmap.fresh(project)
    if not data:
        return None, "no map — all sections"
    memo = projmap.store()  # inside a pass over many tasks (`map.batch()`) — the same patterns matched once
    if memo is None:
        return _layers(project, pats, base, data)
    layers = memo.setdefault("pack.task_layers", {})
    key = (Path(project).resolve(), tuple(pats))
    if key not in layers:
        layers[key] = _layers(project, pats, base, data)
    return layers[key]


def _layers(project: Path, pats: list[str], base: str, data: dict) -> tuple[list[str] | None, str]:
    layer_of = {f: layer for m in data["modules"].values() for layer, fs in m["layers"].items() for f in fs}
    rules = [(re.compile(r["match"]), r.get("layer", "")) for r in data.get("layout", []) if r.get("layer")]  # `join` — module only
    found = set()
    for p in pats:
        hit = [f for f in layer_of if fnmatchcase(f, p) or f.startswith(p.rstrip("/") + "/")]
        if not hit and not any(c in p for c in "*?[") and not (project / p).exists():  # a new file — the map's layout rules
            by_rule = next((layer for rx, layer in rules if rx.search(p)), None)
            if by_rule:
                found.add(by_rule)
                continue
        if not hit and not (project / p).exists():  # a new file — the layer of the files of its dir; an existing file
            d = re.split(r"[*?\[]", p)[0]                     # outside the map (a root config) has no layer
            d = d if d.endswith("/") or "." not in os.path.basename(d) else os.path.dirname(d)
            if d.rstrip("/") not in ("", base.rstrip("/")):  # a file at the project or service root — no layer
                hit = [f for f in layer_of if f.startswith(d.rstrip("/") + "/")]
        found |= {layer_of[f] for f in hit}
    found.discard("")
    return (sorted(found), "map") if found else (None, "file layer not found — all sections")


# ---------- building blocks ----------

class Packer:
    def __init__(self, project: Path, task: str, tid: str, recipes: dict):
        self.project, self.task, self.tid, self.rc = project, task, tid, recipes
        self.title, self.table = slot_table(project)
        self.row = plan_row(project, task, tid)
        self.ctx = context_of(self.row)
        self.layers, self.layers_from = task_layers(project, self.row)
        self.blocks: list[Block] = []
        self.taken: dict[Path, set[str]] = {}  # file → taken sections (for sections: "rest")
        self.items_text: list[tuple[Path, str]] = []  # lines of taken checklist items — for references (p 6)

    def words(self) -> list[str] | None:
        if self.layers is None:
            return None
        lw = self.rc.get("layer_words", {})
        if any(layer not in lw for layer in self.layers):
            return None  # a layer without words — all sections
        return wordset(w for layer in self.layers for w in lw[layer]) + [x.lower() for x in self.layers]

    def add(self, p: int, path: Path, lines: list[str] | None, suffix: str = ""):
        if lines and any(ln.strip() for ln in lines):
            self.blocks.append(Block(p, disp(path, self.project) + suffix, lines))

    def file_item(self, it: dict):
        path, anchor = resolve("{DF}/" + it["file"])
        lines = read(path)
        if anchor:
            self.add(it["p"], path, by_anchor(lines, anchor), f"#{anchor}")
            return
        secs = it.get("sections")
        taken = self.taken.setdefault(path, set())
        if "items" in it:
            self.list_items(it, path, lines, taken)
            return
        if secs is None:
            self.add(it["p"], path, trim(lines))
            return
        if secs == "rest":
            for t, body in sections(lines):
                if t and t not in taken:
                    self.add(it["p"], path, body, f", «{t}»")
                    taken.add(t)
            return
        for s in secs:
            hit = by_title(lines, s)
            if hit:
                _, body = hit
                t = next(t for i, _, t in headings(lines) if i == hit[0])
                if t not in taken:
                    self.add(it["p"], path, body, f", «{t}»")
                    taken.add(t)

    def list_items(self, it: dict, path: Path, lines: list[str], taken: set[str]):
        """List items of a file by the start of the text (`items`: [start, …]) or all not taken (`items: "rest"`)."""
        fz, got, k = fenced(lines), [], 0
        while k < len(lines):
            if fz[k] or not lines[k].startswith("- "):
                k += 1
                continue
            body = item_at(lines, k)
            key = lines[k][2:].lstrip("*`")
            want = it["items"] == "rest" or any(key.startswith(v.lstrip("*`")) for x in it["items"] for v in variants(x))
            if want and lines[k] not in taken:
                taken.add(lines[k])
                got += body
            k += len(body)
        self.add(it["p"], path, got, " (stops)" if it["items"] != "rest" else " (rest)")

    def slot_item(self, it: dict):
        keys = it.get("keys")
        if isinstance(keys, str):
            want = set()
            if "layers" in keys and self.layers:
                want |= set(self.layers)
            if "context" in keys:
                want |= set(self.ctx.get(it["slot"], []))
            if "layers" in keys and self.layers is None:
                want = None if keys != "context" else want
            if keys == "all":
                want = None
        else:
            want = set(keys) if keys else None
        for key, v in self.table.get(it["slot"], []):
            path, anchor = resolve(v)
            if key is not None and want is not None:
                topic = next((w for w in want if w == key or (key.endswith("/*") and w.startswith(key[:-1]))), None)
                if topic is None:
                    continue
                if key.endswith("/*"):  # a dir topic — the topic file from the «context» column
                    path = path / (topic[len(key) - 1:] + ".md")
                    if path.is_file():
                        self.add(it["p"], path, trim(read(path)))
                    continue
            if path.is_dir():
                continue  # a dir without a topic — not in the pack (reference, sample)
            lines = read(path)
            if it.get("by") == "layers":
                self.layer_subsections(it["p"], path, lines, anchor)
            elif anchor:
                self.add(it["p"], path, by_anchor(lines, anchor), f"#{anchor}")
            else:
                self.add(it["p"], path, trim(lines))

    def layer_subsections(self, p: int, path: Path, lines: list[str], anchor: str | None):
        body = by_anchor(lines, anchor) if anchor else trim(lines)
        words = self.words()
        if not body:
            return
        if words is None:
            self.add(p, path, body, f"#{anchor}" if anchor else "")
            return
        hs = [(i, t) for i, lv, t in headings(body) if lv >= 3]
        keep = body[:hs[0][0]] if hs else body
        for k, (i, t) in enumerate(hs):
            end = hs[k + 1][0] if k + 1 < len(hs) else len(body)
            if any(w in t.lower() for w in words):
                keep += body[i:end]
        self.add(p, path, trim(keep), (f"#{anchor}" if anchor else "") + " (task layers)")

    def checklist_item(self, it: dict):
        mode, words = it["checklists"], self.words()
        files = [DF / "core" / "checklist.md"] + [resolve(v)[0] for _, v in self.table.get("checklist", [])]
        always = wordset(self.rc.get("checklist_always", []))
        must_words = wordset(self.rc.get("checklist_must", []))
        generic = wordset(self.rc.get("layer_generic", []))
        own = [w for w in words if w not in generic] if words is not None else None
        for f in files:
            core = f == DF / "core" / "checklist.md"
            rest_p = it["core_rest"] if core else it["slot_rest"]
            for title, body in sections(read(f)):
                low = title.lower()
                if not title:
                    if core:
                        self.add(rest_p, f, body, " (intro)")
                    continue
                if isinstance(mode, list):
                    mine = any(low.startswith(v.lower()) for s in mode for v in variants(s))
                elif mode == "all" or (core and mode == "layers"):
                    mine = True
                else:
                    mine = any(w in low for w in always) or words is None or any(w in low for w in words)
                head, items, other = body[:1], [], []
                k = 1
                while k < len(body):  # items with continuation; the rest (paragraphs, blank lines) — to the remainder
                    if ITEM_RE.match(body[k]):
                        it_lines = item_at(body, k)
                        (items if O_RE.match(body[k]) else other).append(it_lines)
                        k += len(it_lines)
                    else:
                        if body[k].strip():
                            other.append([body[k]])
                        k += 1
                o_lines = [ln for x in items for ln in x]
                r_lines = [ln for x in other for ln in x]
                # p 1 — E items of security and own-layer sections; layers unknown — of all own sections
                must = mine and (own is None or isinstance(mode, list) or any(w in low for w in must_words + own))
                p_o, p_r = (it["p"] if must else it.get("o_rest", 2), rest_p) if mine else (it["other"], it["other"])
                self.add(p_o, f, head + [""] + o_lines if o_lines else None, f", «{title}» (E items)")
                self.add(p_r, f, head + [""] + r_lines if r_lines else None, f", «{title}»")
                if mine:
                    self.items_text += [(f, ln) for ln in o_lines + r_lines]

    def referenced(self, it: dict):
        """Conventions items and style sections referred to by the taken checklist items."""
        seen = set()
        for f, ln in self.items_text:
            for m in REF_RE.finditer(ln):
                rel, nums, title = m.group(1), m.group(2), m.group(3) or m.group(4) or m.group(5)
                path = (DF / rel) if rel.startswith("core/") else (f.parent / rel).resolve()
                if not path.is_file():
                    continue
                lines = read(path)
                if title:
                    hit = by_title(lines, title)
                    if hit and (path, title) not in seen:
                        seen.add((path, title))
                        self.add(it["p"], path, hit[1], f", «{title}»")
                for n in re.findall(r"\d+[a-zа-я]?", nums or ""):
                    if (path, n) not in seen:
                        seen.add((path, n))
                        self.add(it["p"], path, numbered(lines, n), f", item {n}")

    def design_item(self, it: dict):
        path = task_dir(self.project, self.task) / "design.md"
        lines = read(path)
        parts, i, titles = self.ctx.get("design", []), 0, []
        heads = {t.replace("`", "").strip().casefold() for _, _, t in headings(lines)}
        while i < len(parts):  # a heading with a comma was split by `design: A, B` — neighbours that make a heading — one
            j = next(j for j in range(len(parts), i, -1) if j == i + 1 or ", ".join(parts[i:j]).replace("`", "").casefold() in heads)  # exact, as plan.py
            titles.append(", ".join(parts[i:j]))
            i = j
        for title in dict.fromkeys(titles + it["design"]):
            hit = by_title(lines, title)
            if hit:
                self.add(it["p"], path, hit[1], f", «{title}»")

    def threats_item(self, it: dict):
        path = task_dir(self.project, self.task) / "threats.md"
        lines = read(path)
        for th in self.ctx.get("threats", []):
            rows = [ln for ln in lines if re.match(rf"^\|\s*{re.escape(th)}\s*\|", ln)]
            self.add(it["p"], path, rows, f", {th}")

    def collect(self, role: str) -> list[Block]:
        for it in self.rc["roles"][role]["items"]:
            if it.get("stops"):
                for st in self.rc["stops"]:
                    self.file_item(st)
            elif "threats" in it:
                self.threats_item(it)
            elif "checklists" in it:
                self.checklist_item(it)
            elif "file" in it:
                self.file_item(it)
            elif "slot" in it:
                self.slot_item(it)
            elif "design" in it:
                self.design_item(it)
            elif "referenced" in it:
                self.referenced(it)
        uniq, seen = [], set()
        for b in sorted(self.blocks, key=lambda b: b.p):  # stable sort: recipe order within a priority
            if b.ref not in seen:
                seen.add(b.ref)
                uniq.append(b)
        return uniq


def tokens(text: str, cpt: float) -> int:
    return math.ceil(len(text) / cpt)


def cut(blocks: list[Block], budget: int, cpt: float, head: str) -> tuple[list[Block], list[Block], int]:
    """(included, not included, tokens): whole blocks from the bottom — the first that does not fit and all below are out."""
    used = tokens(head, cpt)
    for k, b in enumerate(blocks):
        t = tokens(b.text(), cpt)
        if used + t > budget:
            return blocks[:k], blocks[k:], used
        used += t
    return blocks, [], used


def src_of(ref: str) -> str:
    """File of a block header: without anchor, section and the note in parentheses."""
    return re.split(r"#|, «| \(", ref, maxsplit=1)[0]


def left_tail(left: list[Block], cpt: float) -> str:
    """«Not included» at the end of the pack: a line per file (blocks, tokens) and the total."""
    if not left:
        return ""
    by: dict[str, list[int]] = {}
    for b in left:
        n = by.setdefault(src_of(b.ref), [0, 0])
        n[0] += 1
        n[1] += tokens(b.text(), cpt)
    rows = "".join(f"- {f} — {n} blocks, ~{t} tok.\n" for f, (n, t) in by.items())
    return (f"## Not included\n\n{len(left)} blocks, ~{sum(t for _, t in by.values())} tok.; "
            f"what you need — Read the file\n\n" + rows)


def fit(blocks: list[Block], budget: int, cpt: float, head: str) -> tuple[list[Block], list[Block], int, str]:
    """(included, not included, tokens with «not included», «not included»): the list's room is in the budget too."""
    reserve = 0
    while True:
        took, left, used = cut(blocks, budget - reserve, cpt, head)
        tail = left_tail(left, cpt)
        need = tokens(tail, cpt)
        if need <= reserve or not took:
            return took, left, used + need, tail
        reserve = need


def model_card(project: Path, role: str) -> dict | None:
    m = Models(project)
    return m.card(m.model_of(CONFIG_ROLE.get(role, role)) or "") if m.config else None


def write(out: Path, text: str | None, dry: bool):
    if dry:
        return
    if text is None:
        out.unlink(missing_ok=True)
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")


def report(out: Path, project: Path, dry: bool, used: int, budget: int, took, left, cpt: float, extra: list[str]):
    """stdout — up to STDOUT_MAX lines: path, size, «not included»."""
    shown = out.relative_to(project).as_posix() + (" (--dry, not written)" if dry else "")
    lines = [f"pack: {shown} — ~{used} tok. of {budget}, blocks {len(took)} of {len(took) + len(left)}"] + extra
    if left:
        lines.append(f"not included: {len(left)} blocks, ~{sum(tokens(b.text(), cpt) for b in left)} tok. — list at the end of the pack")
        room = STDOUT_MAX - len(lines) - 1
        lines += [f"  {b.ref}" for b in left[:room]]
        if len(left) > room:
            lines.append(f"  … {len(left) - room} more")
    print("\n".join(lines[:STDOUT_MAX]))


def build_rules(project: Path, task: str, tid: str, role: str, budget: int, cpt: float, rc: dict) -> dict:
    """Rule pack: {code 0|3, text, took, left, used, need, layers, layers_from}."""
    pk = Packer(project, task, tid, rc)
    blocks = pk.collect(role)
    layers = ", ".join(pk.layers) if pk.layers else "all"
    head = (f"# Rule pack: role {role}, task {tid} ({task})\n\n"
            f"Built by `pack.py rules` verbatim from framework and task files, by priority, within a budget of {budget} tok. "
            f"Read it instead of Step 1 of your SKILL (reviewer — Steps 1–2, QA — Step 0); other steps — as in the SKILL. "
            f"Slot table: {pk.title or 'none'}. Task layers: {layers} ({pk.layers_from}).\n\n")
    must = [b for b in blocks if b.p == 1]
    need = tokens(head, cpt) + sum(tokens(b.text(), cpt) for b in must) \
        + tokens(left_tail([b for b in blocks if b.p != 1], cpt), cpt)  # the worst-case «not included» — in the budget too
    res = {"need": need, "must": len(must), "layers": layers, "layers_from": pk.layers_from}
    if need > budget:
        return res | {"code": 3, "text": None, "took": [], "left": blocks, "used": need}
    took, left, used, tail = fit(blocks, budget, cpt, head)
    text = head + "".join(b.text() for b in took) + tail
    return res | {"code": 0, "text": text, "took": took, "left": left, "used": used}


# ---------- task context (pack.py task) ----------

DECL_KW = re.compile(r"^\s*(?:(?:public|protected|private|static|final|abstract|export|async|readonly)\s+)*"
                     r"(?:func|function|def|fn)\b")
AROUND = 5
IFACE_MAX = 40


def file_cells(row: dict | None) -> list[str]:
    """Entries of the «files» column, split by commas outside curly braces (`a/{x,y}.go` — one entry), as `plan.py`."""
    sys.path.insert(0, str(DF / "tools" / "plan"))
    from plan import split_files  # noqa: E402 — the same splitter as the plan check
    return split_files((row or {}).get(en("plan.col.files"), "").replace("<br>", ","))


def row_patterns(row: dict | None) -> list[str]:
    return [p for f in file_cells(row) for p in expand(re.sub(r"\s*\(.*?\)\s*$", "", f.strip().strip("`"))) if p and p not in ("—", "-")]


def row_base(project: Path, row: dict | None) -> str:
    """Prefix of the row's paths from the project root: `Paths from:` of the plan header; else — the project root when
    a path of the row exists there (a new file — its folder), otherwise the nested repository where one does
    (a multi-repo project: plan paths written from the service root); none — ''."""
    if row and row.get("_base"):
        return row["_base"]
    pats = [p.replace("...", "**") for p in row_patterns(row)]

    def there(base: Path) -> bool:
        for g in pats:
            if any(c in g for c in "*?[") and any(base.glob(g)):
                return True
            if (base / g).exists() or ("/" in g and (base / g).parent.is_dir() and (base / g).parent != base):
                return True
        return False
    if not pats or there(project):
        return ""
    return next((r + "/" for r in nested_repos(project) if there(project / r)), "")


def task_files(project: Path, row: dict | None) -> list[tuple[str, list[str]]]:
    """[(pattern from the «files» column, existing project files)]; patterns are read from `row_base`."""
    out = []
    base = row_base(project, row)
    for f in file_cells(row):
        for pat in expand(re.sub(r"\s*\(.*?\)\s*$", "", f.strip().strip("`"))):
            if not pat or pat in ("—", "-"):
                continue
            g = base + pat.replace("...", "**")
            hits = [x for x in project.glob(g) if x.is_file()] if any(c in g for c in "*?[") else (
                [project / g] if (project / g).is_file() else
                [x for x in (project / g).rglob("*") if x.is_file()] if (project / g).is_dir() else [])
            out.append((pat, sorted(x.relative_to(project).as_posix() for x in hits)))
    return out


def decl_lines(lines: list[str], names: list[str]) -> list[int]:
    """Declaration lines of functions and methods with these names (a declaration keyword and `name(` in the line)."""
    out = []
    for n in names:
        rx = re.compile(rf"\b{re.escape(n)}\s*\(")
        k = next((i for i, ln in enumerate(lines) if DECL_KW.match(ln) and rx.search(ln)), None)
        if k is not None:
            out.append(k)
    return out


def iface_block(lines: list[str], k: int) -> list[str]:
    """Interface declaration: from line k to the closing brace at its indent (at most IFACE_MAX lines)."""
    ind = len(lines[k]) - len(lines[k].lstrip())
    if "{" not in lines[k] or lines[k].rstrip().endswith("}"):
        return [lines[k]]
    for j in range(k + 1, min(len(lines), k + IFACE_MAX)):
        if lines[j].strip().startswith("}") and len(lines[j]) - len(lines[j].lstrip()) == ind:
            return lines[k:j + 1]
    return [lines[k]]


def signatures(project: Path, f: str, unit: dict) -> list[str]:
    """Types and signatures of a file without implementation: type declaration line (an interface — whole), methods, functions."""
    lines = read(project / f)
    out, seen = [], set()
    for t in unit.get("types", []):
        k = (t.get("line") or 0) - 1
        if 0 <= k < len(lines):
            body = iface_block(lines, k) if t.get("kind") == "interface" else [lines[k].rstrip().rstrip("{").rstrip()]
            out += body
            seen.add(k)
    names = [m for t in unit.get("types", []) if t.get("kind") != "interface" for m in t.get("methods", [])]
    for k in sorted(decl_lines(lines, names + unit.get("funcs", []))):
        if k not in seen:
            seen.add(k)
            out.append(lines[k].rstrip().rstrip("{").rstrip())
    return out


def fragments(project: Path, f: str, unit: dict | None, n: int) -> list[str]:
    """Declarations of a changed file ±n lines (ranges merged, a gap — line «…»)."""
    lines = read(project / f)
    if not unit:
        return []
    ks = [(t.get("line") or 0) - 1 for t in unit.get("types", [])]
    names = [m for t in unit.get("types", []) for m in t.get("methods", [])] + unit.get("funcs", [])
    ks = sorted({k for k in ks + decl_lines(lines, names) if 0 <= k < len(lines)})
    out, last = [], -1
    for k in ks:
        a, b = max(k - n, last + 1), min(len(lines), k + n + 1)
        if a >= b:
            continue
        if out and a > last + 1:
            out.append("…")
        out += [f"{i + 1}: {lines[i]}" for i in range(a, b)]
        last = b - 1
    return out


# ---------- code facts for the task context: calls, test helpers, field types ----------

LANG = {".go": "go", ".php": "php"}
TEST_RE = re.compile(r"_test\.|Test\.|\.test\.|(^|/)tests?/")
CALLS_SHOWN = 5
COMMENT = re.compile(r"^\s*(?://|/?\*|#)")
SYM = {"go": [(re.compile(r"^func\s+\([^)]*\)\s*([A-Z]\w*)\s*[\[(]"), "method"),
              (re.compile(r"^func\s+([A-Z]\w*)\s*[\[(]"), "name"),
              (re.compile(r"^(?:type|var|const)\s+([A-Z]\w*)\b"), "name")],
       "php": [(re.compile(r"^\s*(?:(?:final|abstract|readonly)\s+)*(?:class|interface|trait|enum)\s+(\w+)"), "name"),
               (re.compile(r"^\s*public\s+(?:static\s+)?function\s+(?!__)(\w+)"), "method")]}
GO_IN_BLOCK = re.compile(r"^\t([A-Z]\w*)\b")  # a declaration inside `var (`, `const (`, `type (`
GO_FIELD = re.compile(r"^\s+(\w+(?:\s*,\s*\w+)*)\s+([*\[\]]*\w+\.\w+)")
PHP_PROP = re.compile(r"^\s*(?:public|protected|private)\s+(?:readonly\s+)?(\??\\?[A-Z][\w\\]*)\s+\$(\w+)")
GO_HELPER = re.compile(r"^(?:func\s+(?!(?:Test|Benchmark|Example|Fuzz)[A-Z_]|TestMain\b)(\w+)\s*[\[(]|type\s+\w+\s)")
PHP_HELPER = re.compile(r"^(?: {4}|\t)(?:(?:public|protected|private|static)\s+)*function\s+(?!test|setUp\b|tearDown\b|__)(\w+)\s*\(")


def project_files(project: Path) -> list[str]:
    """Project files (git — tracked and new, not ignored; otherwise a walk without vendor, node_modules, .git)."""
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=project, capture_output=True, text=True)
    if r.returncode == 0:  # .jdi — framework copy, .claude — roles: not project files
        return [f for f in r.stdout.split("\n") if f and f.split("/", 1)[0] not in (".jdi", ".claude")]
    skip = {"vendor", "node_modules", ".git", ".claude", ".jdi"}
    return [p.relative_to(project).as_posix() for p in project.rglob("*")
            if p.is_file() and not skip & set(p.relative_to(project).parts)]


def code_lines(project: Path, f: str, cache: dict) -> list[str]:
    if f not in cache:
        cache[f] = read(project / f)
    return cache[f]


def exported(lines: list[str], lang: str) -> list[tuple[str, str]]:
    """[(name, name|method)] of a file's exported symbols: Go — capitalized; PHP — classes and public methods."""
    out, inside = [], False
    for ln in lines:
        rules = SYM[lang]
        if lang == "go":
            if re.match(r"^(?:var|const|type)\s*\($", ln):
                inside = True
            elif ln.startswith(")"):
                inside = False
            elif inside:
                rules = [(GO_IN_BLOCK, "name")]
        for rx, kind in rules:
            m = rx.match(ln)
            if m and (m.group(1), kind) not in out:
                out.append((m.group(1), kind))
    return out


def go_module(project: Path) -> str:
    m = re.search(r"^module\s+(\S+)", "\n".join(read(project / "go.mod")), re.M)
    return m.group(1) if m else ""


def calls_block(project: Path, own: set[str], all_files: list[str], cache: dict) -> list[str]:
    """Per symbol of the task files — calls outside the task files: count and up to CALLS_SHOWN places `file:line`.
    Go — files of its own dir (name) and those importing the package (`.Name`); PHP — class `Name`, method `->name(`/`::name(`."""
    out, quiet = [], []
    mod = None
    for f in sorted(own):
        lang = LANG.get(os.path.splitext(f)[1])
        if not lang or TEST_RE.search(f):
            continue
        syms = exported(code_lines(project, f, cache), lang)
        d = os.path.dirname(f)
        cands = [x for x in all_files if x not in own and x.endswith(os.path.splitext(f)[1])]
        if lang == "go":
            mod = go_module(project) if mod is None else mod
            imp = f'"{mod}/{d}"' if mod else None
            cands = [x for x in cands if os.path.dirname(x) == d
                     or imp and any(imp in ln for ln in code_lines(project, x, cache)[:80])]
        classes = [n for n, k in syms if k == "name"]
        for name, kind in syms:
            pool = cands
            if lang == "php" and kind == "method" and classes:  # a method — only in files that have its class
                cls = re.compile(r"\b(?:" + "|".join(map(re.escape, classes)) + r")\b")
                pool = [x for x in cands if any(cls.search(ln) for ln in code_lines(project, x, cache))]
            if lang == "go":
                same = re.compile(rf"\.{name}\b" if kind == "method" else rf"\b{name}\b")
                other = re.compile(rf"\.{name}\b")
            else:
                same = other = re.compile(rf"(?:->|::){name}\s*\(" if kind == "method" else rf"\b{name}\b")
            hits = []
            for x in pool:
                rx = same if os.path.dirname(x) == d else other
                hits += [(x, i + 1) for i, ln in enumerate(code_lines(project, x, cache))
                         if rx.search(ln) and not COMMENT.match(ln)]
            if hits:
                shown: dict[str, list[str]] = {}
                for x, n in hits[:CALLS_SHOWN]:  # a file of its own dir — by name; places in one file — comma-separated
                    shown.setdefault(os.path.basename(x) if os.path.dirname(x) == d else x, []).append(str(n))
                more = f"; … {len(hits) - CALLS_SHOWN} more" if len(hits) > CALLS_SHOWN else ""
                out.append(f"- `{name}` ({os.path.basename(f)}): do not change the signature — calls outside the task {len(hits)}: "
                           + "; ".join(f"{x}:{','.join(ns)}" for x, ns in shown.items()) + more)
            else:
                quiet.append(f"`{name}`")
    if not out and not quiet:
        return []
    head = ["Symbols of the task files and their calls in other project files (code search, tests too; a file of the task "
            "dir — by name). With calls — do not change the signature: a new variant next to it or escalation.", ""]
    return head + out + ([f"- no calls outside the task: {', '.join(quiet)}"] if quiet else [])


def helpers_block(project: Path, own: set[str], all_files: list[str], cache: dict) -> list[str]:
    """Test helpers of the own package (not Test*): Go — `*_test.go` of the task files' dir and the project test packages
    they import (path with test/fake/mock; their types and constructors, no methods); PHP — `tests/` files with the
    namespace of the task files."""
    out, dirs = [], {os.path.dirname(f) for f in own if not TEST_RE.search(f)}
    mod = go_module(project)
    for d in sorted(dirs):
        tests = [x for x in all_files if os.path.dirname(x) == d and x.endswith("_test.go") and x not in own]
        extra = set()
        for x in tests:
            for ln in code_lines(project, x, cache):
                m = re.search(rf'"{re.escape(mod)}/([\w/.-]*(?:test|fake|mock)[\w/.-]*)"', ln) if mod else None
                if m:
                    extra.add(m.group(1))
        tests += [x for x in all_files if os.path.dirname(x) in extra and x.endswith(".go") and not x.endswith("_test.go")]
        for x in tests:
            rx = GO_HELPER if os.path.dirname(x) == d else re.compile(r"^(?:func\s+[A-Z]|type\s+[A-Z])")  # a foreign one — no methods
            sig = [ln.rstrip().rstrip("{").rstrip() for ln in code_lines(project, x, cache) if rx.match(ln)]
            out += [f"{os.path.basename(x) if os.path.dirname(x) == d else x}: {s}" for s in sig]
    for f in sorted(own):
        if not f.endswith(".php") or TEST_RE.search(f):
            continue
        m = re.search(r"^namespace\s+([\w\\]+)\s*;", "\n".join(code_lines(project, f, cache)), re.M)
        if not m:
            continue
        tail = m.group(1).split("\\")[1:]  # without the root (App)
        for x in all_files:
            if x.endswith(".php") and x not in own and re.match(r"^(?:.*/)?tests?/", x):
                body = code_lines(project, x, cache)
                ns = next((n.group(1).split("\\") for n in (re.match(r"^namespace\s+([\w\\]+)\s*;", ln) for ln in body[:30]) if n), [])
                # the test namespace ends with the start of the task namespace (at least two parts): Tests\Unit\Domains\Billing\Tariff
                if any(len(ns) - k >= 2 and tail[:len(ns) - k] == ns[k:] for k in range(len(ns))):
                    out += [f"{x}: {ln.strip()}" for ln in body if PHP_HELPER.match(ln)]
    out = list(dict.fromkeys(out))
    return ["Test helpers of the own package — signatures (use them, do not write your own; a file of the task dir — by name):", ""] + [f"- {x}" for x in out] if out else []


def types_block(project: Path, own: set[str], data: dict | None, all_files: list[str], cache: dict) -> list[str]:
    """Field types of nearby entities: a package-qualified type or a class (Go `pkg.T`, `*pkg.T`; PHP — property class) → where.
    Search scope — files of the task dir, neighbour dirs and the task module by the map, no tests."""
    dirs = {os.path.dirname(f) for f in own}
    parents = {os.path.dirname(d) for d in dirs}
    scope = {x for x in all_files if os.path.dirname(x) in dirs or os.path.dirname(os.path.dirname(x)) in parents}
    if data:
        scope |= {x for m in data["modules"].values() for fs in m["layers"].values() if own & set(fs) for x in fs}
    found: dict[str, list[str]] = {}
    for x in sorted(scope):
        lang = LANG.get(os.path.splitext(x)[1])
        if not lang or TEST_RE.search(x):
            continue
        inside = False
        for ln in code_lines(project, x, cache):
            if lang == "go":
                if re.match(r"^type\s+\w+\s+struct\s*\{", ln):
                    inside = True
                    continue
                if ln.startswith("}"):
                    inside = False
                m = GO_FIELD.match(ln) if inside else None
            else:
                m = PHP_PROP.match(ln)
            if m:
                found.setdefault(m.group(2) if lang == "go" else m.group(1), []).append(f"{x} ({m.group(1) if lang == 'go' else m.group(2)})")
    if not found:
        return []
    lines = [f"- `{t}` → " + ", ".join(ws[:3]) + (f", … {len(ws) - 3} more" if len(ws) > 3 else "")
             for t, ws in sorted(found.items(), key=lambda kv: -len(kv[1]))[:20]]
    return ["Field types of nearby entities (field type → where it occurs): a new field of the same meaning — the same type.", ""] + lines


def build_task(project: Path, task: str, tid: str, budget: int, cpt: float, around: int = AROUND) -> dict:
    """Task context pack: {code 0|3, text, took, left, used, map}. Never cut: the header and task files;
    cutting from the bottom — fragments, then neighbours, then interfaces."""
    row = plan_row(project, task, tid)
    files = task_files(project, row)
    own = {f for _, fs in files for f in fs}
    sys.path.insert(0, str(DF / "tools" / "map"))
    import map as projmap  # noqa: E402 — tools/map/map.py
    with contextlib.redirect_stdout(io.StringIO()):
        data, _ = projmap.fresh(project)
    layers, _ = task_layers(project, row)
    flist = [f"- `{pat}`" + (" — new" if not fs else "" if fs == [pat] else ": " + ", ".join(f"`{x}`" for x in fs[:8]))
             for pat, fs in files]
    mapline = "map: none — neighbours and declarations: Grep/Read by lines" if not data else (
        f"map: yes, task layers: {', '.join(layers) if layers else 'not found'}")
    head = (f"# Task context {tid} ({task})\n\n"
            f"Built by `pack.py task` from `plan.md`, `design.md` and the project map: neighbours — types and signatures "
            f"without implementation, fragments — declarations of the changed files ±{around} lines (line number first). "
            f"Do not read the neighbours' implementation; if something is missing — Read by lines. {mapline}.\n\n"
            f"## Task files\n\n" + "\n".join(flist) + "\n\n")
    blocks: list[Block] = []
    design = task_dir(project, task) / "design.md"
    hit = by_title(read(design), en("pack.design.contracts"))
    if hit:
        blocks.append(Block(1, f"{disp(design, project)}, «{en('pack.design.contracts')}»", hit[1]))
    all_files, cache = project_files(project), {}
    for ref, body in (("calls of task file symbols outside the task", calls_block(project, own, all_files, cache)),
                      ("package test helpers", helpers_block(project, own, all_files, cache)),
                      ("field types of nearby entities", types_block(project, own, data, all_files, cache))):
        if body:
            blocks.append(Block(2, f"project code: {ref}", body))
    if data:
        mods = {mid for mid, m in data["modules"].items() for fs in m["layers"].values() if own & set(fs)}
        if not mods:  # new files — the module of the files of their dirs
            dirs = {os.path.dirname(f) for pat, fs in files if not fs for f in [pat]}
            mods = {mid for mid, m in data["modules"].items() for fs in m["layers"].values()
                    if any(os.path.dirname(x) in dirs for x in fs)}
        mine = set(layers or [])
        for mid in sorted(mods):  # own layer first: cutting from the bottom removes adjacent ones first
            ls = data["modules"][mid]["layers"]
            for layer, fs in sorted(ls.items(), key=lambda kv: kv[0] not in mine):
                for f in fs:
                    if f in own or re.search(r"_test\.|Test\.|\.test\.|/tests?/", f):
                        continue
                    sig = signatures(project, f, data["units"].get(f, {}))
                    if sig:
                        blocks.append(Block(3, f"{f} (neighbour, layer {layer or '—'}, module {mid})", sig))
        for f in sorted(own):
            fr = fragments(project, f, data["units"].get(f), around)
            if fr:
                blocks.append(Block(4, f"{f} (fragments ±{around})", fr))
    if tokens(head, cpt) > budget:
        return {"code": 3, "text": None, "took": [], "left": blocks, "used": tokens(head, cpt), "map": bool(data)}
    took, left, used, tail = fit(blocks, budget, cpt, head)
    text = head + "".join(b.text() for b in took) + tail
    return {"code": 0, "text": text, "took": took, "left": left, "used": used, "map": bool(data)}


class OrchestratorPacker(Packer):
    """Packer over framework files only: no slot table, plan row or task layers."""

    def __init__(self, recipes: dict):  # noqa: D107 — no project parts
        self.project, self.task, self.tid, self.rc = DF, "", "", recipes
        self.title, self.table, self.row, self.ctx = "", {}, None, {}
        self.layers, self.layers_from = None, ""
        self.blocks, self.taken, self.items_text = [], {}, []


def orchestrator_budget(project: Path, card: dict) -> int:
    """Session card window − output − work reserve − the runtime's fixed part (`runtime.request`)."""
    return role_budget(card, runtime_fixed(project, card), 0)


def build_orchestrator(project: Path, budget: int | None = None, rc: dict | None = None) -> dict:
    """Compact orchestrator pack: {code 0|2|3, text, took, left, used, budget, need}."""
    rc = rc or json.loads(RECIPES.read_text(encoding="utf-8"))
    m = Models(project)
    s = m.session_model() if m.config else None
    card = m.card(s) if s else None
    if not budget and not (card and card.get("context_tokens")):
        return {"code": 2, "text": None, "took": [], "left": [], "used": 0, "budget": 0, "need": 0}
    budget = budget or orchestrator_budget(project, card)
    cpt = float((card or {}).get("chars_per_token") or rc.get("chars_per_token") or CHARS_PER_TOKEN)
    pk = OrchestratorPacker({"roles": {"orchestrator": rc["orchestrator"]}, "stops": []})
    blocks = pk.collect("orchestrator")
    head = (f"# Orchestrator pack (compact mode)\n\nBuilt by `pack.py orchestrator` verbatim from framework files, by "
            f"priority, within a budget of {budget} tok. (session model {s or '—'}). Read it instead of the Phase 0 reads of "
            f"`/jdi` (`principles.md`, `role-chain.md`, the rest of the SKILL): compact mode — short path only "
            f"(`approaches/process/models.md`, «Compact orchestrator»). `{{DF}}` — `.jdi/framework`.\n\n")
    must = [b for b in blocks if b.p == 1]
    need = tokens(head, cpt) + sum(tokens(b.text(), cpt) for b in must) \
        + tokens(left_tail([b for b in blocks if b.p != 1], cpt), cpt)
    if need > budget:
        return {"code": 3, "text": None, "took": [], "left": blocks, "used": need, "budget": budget, "need": need}
    took, left, used, tail = fit(blocks, budget, cpt, head)
    return {"code": 0, "text": head + "".join(b.text() for b in took) + tail, "took": took, "left": left,
            "used": used, "budget": budget, "need": need, "cpt": cpt}


def context_budget(card: dict | None, project: Path) -> int | None:
    """Task context budget: `models.role_budget` with the project runtime's fixed part."""
    return role_budget(card, runtime_fixed(project, card)) if card else None


def no_files(task: str, tid: str) -> str:
    """The line «no task files»: where the row and the short path line were looked for."""
    return (f"no task files: row {tid} of {TASKS_REL}/{task}/plan.md or, on the short path, the line "
            f"`Files: …` of {TASKS_REL}/{task}/state.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("rules", "task", "orchestrator"))
    ap.add_argument("role", nargs="?")
    ap.add_argument("--project", required=True)
    ap.add_argument("--task")
    ap.add_argument("--id")
    ap.add_argument("--budget", type=int)
    ap.add_argument("--around", type=int, default=AROUND)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--recipes", default=str(RECIPES), help=argparse.SUPPRESS)
    a = ap.parse_args()
    project = Path(a.project).resolve()
    rc = json.loads(Path(a.recipes).read_text(encoding="utf-8"))
    if not project.is_dir():
        print(f"no project {project}")
        return 2
    if a.cmd == "orchestrator":
        r = build_orchestrator(project, a.budget, rc)
        out = project / ".jdi" / "pack-orchestrator.md"
        if r["code"] == 2:
            print("no budget: --budget N or a card of the session model (config `default` in .jdi/models.json)")
            return 2
        write(out, r["text"], a.dry)
        if r["code"] == 3:
            print(f"the orchestrator does not fit the window: mandatory (p 1) ~{r['need']} tok. > budget {r['budget']} — "
                  f"a model with a larger window, fewer MCP servers and skill lists (runtime.request), or work by hand")
            return 3
        report(out, project, a.dry, r["used"], r["budget"], r["took"], r["left"], r["cpt"], [])
        return 0
    if not (a.task and a.id):
        ap.error("--task and --id are required for rules and task")
    try:
        task_tmp(project, a.task)  # the key checked before any read or write
    except ValueError as error:
        print(error)
        return 2
    if not re.fullmatch(r"[\w.+-]+", a.id) or a.id in (".", ".."):  # the row id is in the pack's file name
        print(f"row id {a.id!r}: only letters, digits, `_`, `.`, `+`, `-`")
        return 2
    if a.cmd == "task":
        card = model_card(project, "code")
        cpt = float((card or {}).get("chars_per_token") or rc.get("chars_per_token") or CHARS_PER_TOKEN)
        budget = a.budget or context_budget(card, project)
        if not budget or budget <= 0:
            print("no budget: --budget N or a model card of the code role (.jdi/models.json) with a window larger than "
                  "output, reserve and rule pack")
            return 2
        if not plan_row(project, a.task, a.id):
            print(no_files(a.task, a.id))
            return 2
        r = build_task(project, a.task, a.id, budget, cpt, a.around)
        out = task_tmp(project, a.task) / f"pack-{a.id}-context.md"
        write(out, r["text"], a.dry)
        if r["code"] == 3:
            print(f"the task does not fit the window: header and task files ~{r['used']} tok. > budget {budget}")
            return 3
        report(out, project, a.dry, r["used"], budget, r["took"], r["left"], cpt, [] if r["map"] else ["map: none"])
        return 0
    sys.path.insert(0, str(DF / "tools" / "metrics"))
    from roles import AGENT_OF  # noqa: PLC0415 — the role table (tools/metrics/roles.py)
    role = AGENT_OF.get(a.role, a.role)
    if role not in rc["roles"]:
        print(f"no recipe for role {a.role} (available: {', '.join(rc['roles'])})")
        return 2
    card = model_card(project, role)
    cpt = float((card or {}).get("chars_per_token") or rc.get("chars_per_token") or CHARS_PER_TOKEN)
    budget = a.budget or (card or {}).get("pack_budget")
    if not budget:
        print("no budget: --budget N or pack_budget in the role's model card (.jdi/models.json)")
        return 2
    if not plan_row(project, a.task, a.id):
        print(no_files(a.task, a.id))
        return 2
    r = build_rules(project, a.task, a.id, role, budget, cpt, rc)
    out = task_tmp(project, a.task) / f"pack-{a.id}-{a.role}-rules.md"
    write(out, r["text"], a.dry)
    if r["code"] == 3:
        print(f"the task does not fit the window: mandatory (p 1, {r['must']} blocks) ~{r['need']} tok. > budget {budget} — "
              f"a smaller task or a model with a larger window (approaches/process/models.md)")
        return 3
    report(out, project, a.dry, r["used"], budget, r["took"], r["left"], cpt, [f"layers: {r['layers']} ({r['layers_from']})"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
