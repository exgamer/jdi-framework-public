#!/usr/bin/env python3
"""Module skeleton from the stack's own etalon: the stack module's sample module (slot `structure.sample`) is
copied into the project with its names replaced — the etalon is the template, one source: a change of the etalon is the next
skeleton, and the etalon's checks (build, tests, the stack analyzer) are the skeleton's checks. The core knows no stack: the
stack's conventions (package root, imports, migration stamps, sorted lines, generated files, formatter) are slot data.

  gen.py module <project> --to <domain>/<module> --name <TypeName> [--plural <TypeNames>] [--dir <service>] [--dry]
      — the sample's files (every file under a path with the sample's domain and then its module folder, a file named by the
        sample — `<snake>_…`, `…_<plural snake>_…`, `…<TypeName>…`) into the project, names replaced; lines of other project
        code files naming the sample (an import, a binding, a route file, a migration in a registry) — the new line after the
        project's last line of the same form (`NOT REGISTERED` — none: add by hand); the skeleton's imports of the etalon's
        code the project lacks — `MISSING` (adapt). A workspace (`.jdi` above the services) — the only service with the
        package file, or `--dir`. A file that exists — refused (nothing written). Output: the files.
  gen.py check [<module>] [--modules DIR]  — every stack module with `structure.sample`: the slot's sample exists and every file of it
        carries only the sample's name forms (the forms the replacement knows); exit 1 — findings (the framework repository)

Slot `structure.sample` (kind map), paths — from the stack module's folder:
  `root` — the etalon (`examples/<service>`); `module` — `<domain>/<module>` as the sample's folders are named (`billing/vatrate`,
  `Billing/VatRate`); `name` — the sample's TypeName; `format` (optional) — the formatter run over the written and edited files (`{DF}` — the framework folder);
  `package` — the package root: `{"file": "go.mod", "re": "<regex, group 1 — the package>"}` or `{"file": "pyproject.toml",
  "cmd": "<command; the folder appended; stdout — the package>"}` (the stack's own reader, one source with its analyzer;
  `{DF}` — the framework folder) (`"folder": "src/{package}/"` — the package's folder when it is not the root, e.g. a Python
  src layout) or `{"file": "composer.json",
  "json": "autoload.psr-4"}` (an object: a namespace prefix → its folder; the entry whose folder holds the sample's files),
  `"from": "<file>"` — the sample's package file when the etalon has none; the etalon's package and folder in the text and paths —
  the project's; `import` — `{"re": "<regex with {package}, group 1 — the rest>", "sep": "<separator>", "suffix": "<file suffix>"}`:
  an imported path of the project that is neither in it nor written — `MISSING`; `stamp` — the migration stamp's strftime format
  (default `%Y%m%d%H%M%S`): the sample's stamps — now (UTC), after the project's last one in a `migrations` folder;
  `chained` (optional, true) — a migration names its predecessor by its stamp: the revision id is the stamp (Alembic
  `revision`/`down_revision`, `file_template = %%(rev)s_%%(slug)s`); the etalon's stamp right before the sample's first —
  the project's last migration stamp; the project has no stamped migration — `None` (nothing to chain onto; another head
  — set it by hand);
  `sorted` — a regex of lines kept sorted (imports): such a line goes to its sorted place among them; `generated` — `{"<path>":
  "<how to update>"}`: files of the etalon built by a tool (no lines copied — the hint printed).
Name forms of a TypeName `VatRate` (plural `VatRates`, default — `+s`): `vatrate`, `VatRate`, `vatRate`, `vat_rate`, `vat_rates`,
`vat-rate`, `vat-rates`, `VAT_RATE`, `VAT_RATES`, `VatRates`, `vatRates`, `vatrates`; the domain — as a whole word or a word's start
(`billing`, `Billing`, `billingfakes`, `BillingServiceProvider`), `<domain>/<module>` and `<domain>\\<module>` — the target's. The module folder
is the package form (`vatrate`) — the target's is `--to`'s; another name form (`VatRate`, `VatRates`) — `--to` must be that form.
Exit: 0 — written (or --dry), 3 — written, with `NOT REGISTERED`, `NOT CHAINED` or `MISSING` left to do by hand, 1 — refused or check
findings, 2 — no project stack module with the slot.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

TEST_FILE = re.compile(r"(_test\.go|Test\.php|\.(spec|test)\.[jt]sx?)$|(^|/)tests?/", re.I)  # test code: never a registration

DF = Path(__file__).resolve().parents[2]
SLOT = "structure.sample"
STAMP_FORMAT = "%Y%m%d%H%M%S"
PACKAGE_FORMS = ("pkg", "pkgs")  # forms used only for a package folder: the target's — `--to`'s module


def stamp_rx(fmt: str) -> re.Pattern:
    """A migration stamp of the strftime format: `%Y%m%d%H%M%S` — 14 digits; `_` after it is a word char, so no \\b."""
    body = re.sub(r"%([YmdHMS])|([^%]+)", lambda m: (r"\d{4}" if m.group(1) == "Y" else r"\d{2}") if m.group(1)
                  else re.escape(m.group(2)), fmt)
    return re.compile(rf"(?<!\d)({body})(?!\d)")


def words(name: str) -> list[str]:
    return [w.lower() for w in re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|\b)|[A-Z]?[a-z]+|\d+", name)]


def default_plural(name: str) -> str:
    """English plural of the last word: `Category` — `Categories`, `Box` — `Boxes`, else `+s` (`--plural` for others)."""
    if re.search(r"[^aeiou]y$", name):
        return name[:-1] + "ies"
    return name + ("es" if re.search(r"(s|x|z|ch|sh)$", name) else "s")


def forms(name: str, plural: str | None = None) -> dict[str, str]:
    """Name forms of a TypeName, keyed by kind (the same kinds for the sample and the target)."""
    ws, ps = words(name), words(plural or default_plural(name))
    camel = lambda xs: "".join(x.capitalize() for x in xs)  # noqa: E731
    return {"Camel": camel(ws), "camel": ws[0] + camel(ws[1:]), "pkg": "".join(ws), "snake": "_".join(ws),
            "kebab": "-".join(ws), "UPPER": "_".join(ws).upper(), "Camels": camel(ps), "camels": ps[0] + camel(ps[1:]),
            "pkgs": "".join(ps), "snakes": "_".join(ps), "kebabs": "-".join(ps), "UPPERS": "_".join(ps).upper()}


def tree_files(root: Path) -> list[Path]:
    """Files of a tree: in a git work tree — tracked and new, not ignored (no environments, caches, builds: `.venv`,
    `node_modules`, `__pycache__`); else every file. `.jdi` — never."""
    r = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "."], cwd=root, capture_output=True, text=True)
    names = [root / n for n in r.stdout.split("\0") if n] if r.returncode == 0 else list(root.rglob("*"))
    return [p for p in names if p.is_file() and ".jdi" not in p.relative_to(root).parts]


def packages(file: Path, spec: dict) -> list[tuple[str, str]]:
    """(package, folder) entries of a package file by the slot's `package`: `re` — group 1 (folder — the root), `json` —
    a dotted key to an object `prefix → folder`; no file or no match — []."""
    if not file.is_file():
        return []
    text = file.read_text(encoding="utf-8")
    if spec.get("cmd"):
        try:
            r = subprocess.run(shlex.split(spec["cmd"].replace("{DF}", str(DF))) + [str(file.parent)], capture_output=True,
                               text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return []
        name = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else ""
        return [(name, str(spec.get("folder", "")).replace("{package}", name))] if name else []
    if spec.get("re"):
        m = re.search(spec["re"], text, re.M)
        return [(m.group(1), str(spec.get("folder", "")).replace("{package}", m.group(1)))] if m else []
    try:
        node = json.loads(text)
        for key in str(spec.get("json", "")).split("."):
            node = node[key]
    except (ValueError, KeyError, TypeError):
        return []
    sep = None
    out = []
    for k, v in (node.items() if isinstance(node, dict) else []):
        sep = sep or next((c for c in ("\\", "/", ".") if k.endswith(c)), "")
        folder = (v[0] if isinstance(v, list) and v else v) if isinstance(v, (str, list)) else ""
        out.append((k[:-len(sep)] if sep and k.endswith(sep) else k, str(folder).strip("/") + "/" if folder else ""))
    return out


def pick(entries: list[tuple[str, str]], fits) -> tuple[str, str] | None:
    """The entry `fits` accepts (the longest folder), else the only one; several and none fits — the first."""
    good = sorted((e for e in entries if fits(e)), key=lambda e: -len(e[1]))
    return good[0] if good else (entries[0] if entries else None)


def manifests(base: Path | None = None) -> dict[str, dict]:
    """{folder: manifest} of `modules/` under DF (or `base` — a `modules/` folder), through the one manifest reader."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    import manifest as mf  # noqa: PLC0415
    allm = mf.manifests(tolerant=True, root=(base or DF / "modules").parent)
    return {m["_dir"].name: m for m in allm.values() if "_read_error" not in m}


def sample_of(manifest: dict) -> dict | None:
    v = (manifest.get("slots") or {}).get(SLOT)
    return v if isinstance(v, dict) and {"root", "module", "name"} <= set(v) else None


def project_module(project: Path) -> tuple[str, dict] | None:
    """The project's stack module with the slot (`.jdi/modules.json`): the slot is «replace» — of several, the most
    specific (one that no other with the slot requires, directly or through its chain)."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from manifest import chain, list_rows  # noqa: PLC0415 — the module list's and the chain's owner
    all_ = manifests()
    names = [n if isinstance(n, str) else str((n or {}).get("name", "")) for n in list_rows(project)]
    have = [n for n in names if n in all_ and sample_of(all_[n])]
    for n in have:
        try:
            under = {m for o in have if o != n for m in chain(o, all_)[:-1]}
        except ValueError:
            under = set()
        if n not in under:
            return n, sample_of(all_[n])
    return None


class Renamer:
    def __init__(self, sample: dict, to_domain: str, to_module: str, name: str, plural: str | None, stamp: str):
        self.sd, self.sm = sample["module"].split("/", 1)
        self.f, self.t = forms(sample["name"]), forms(name, plural)
        self.td, self.tm = to_domain, to_module
        self.stamp = stamp
        self.fmt = sample.get("stamp") or STAMP_FORMAT
        self.stamp_re = stamp_rx(self.fmt)
        self.sample_stamps: list[str] = []
        self.src_pkg = self.dst_pkg = None  # (package, folder)
        self.sep = (sample.get("import") or {}).get("sep") or "/"
        self.refused = ""
        kind = next((k for k, v in self.f.items() if v == self.sm), None)
        if kind in PACKAGE_FORMS:  # the sample's package is its folder: the target's — the `--to` module, not the type
            self.t[kind] = self.tm
        elif kind and self.t[kind] != self.tm:
            self.refused = (f"the module folder is the {kind} form of the name ({self.sm} — {self.f['Camel']}): "
                            f"--to {to_domain}/{self.t[kind]}")
        if self.sd[:1].isupper() != to_domain[:1].isupper():
            self.refused = f"--to in the sample's form: {sample['module']} (the domain's case)"
        pairs = {(self.f[k], self.t[k]) for k in self.f}
        if not kind:
            pairs.add((self.sm, self.tm))
        pairs |= {(f"{self.sd}{s}{self.sm}", f"{self.td}{s}{self.tm}") for s in ("/", "\\")}
        self.pairs = sorted(pairs, key=lambda p: -len(p[0]))

    def path(self, rel: str) -> str:
        """The sample's path in the project: the etalon's package folder — the project's."""
        if self.src_pkg and self.dst_pkg and self.src_pkg[1] and rel.startswith(self.src_pkg[1]):
            rel = self.dst_pkg[1] + rel[len(self.src_pkg[1]):]
        return rel

    def text(self, s: str, stamps: dict[str, str]) -> str:
        if self.src_pkg and self.dst_pkg and self.src_pkg[0] != self.dst_pkg[0]:
            s = s.replace(self.src_pkg[0] + self.sep, self.dst_pkg[0] + self.sep)
        # one pass over every sample form, the domain (a whole word or a word's start) and the migration stamps:
        # a replaced text is never matched again (`VatRateHistories` does not turn into `…_history_histories`)
        table = {a: b for a, b in self.pairs}
        table.update(stamps)
        alts = sorted(table, key=len, reverse=True)
        low, cap = self.sd.lower(), self.sd[:1].upper() + self.sd[1:]
        dom = rf"\b(?:{re.escape(low)}|{re.escape(cap)})(?=[a-z]*\b|[A-Z])"  # `billingfakes`, `BillingServiceProvider`
        rx = re.compile("|".join([re.escape(a) for a in alts] + [dom]))
        td_low, td_cap = self.td.lower() if self.td[:1].isupper() else self.td, self.td[:1].upper() + self.td[1:]
        return rx.sub(lambda m: table.get(m.group(0)) or (td_low if m.group(0) == low else td_cap), s)

    def mine(self, rel: str) -> bool:
        """A file of the sample: under the sample's domain folder and then its module folder, or named by it
        (`vat_rate_…`, `…_vat_rates_…`, `…VatRate…`)."""
        parts = Path(rel).parts
        name = parts[-1]
        nested = self.sd in parts[:-1] and self.sm in parts[parts.index(self.sd) + 1:-1]
        return nested or name.startswith(self.f["snake"] + "_") or f"_{self.f['snakes']}_" in name or \
            f"_{self.f['snakes']}." in name or self.f["Camel"] in name

    def shape(self, line: str) -> re.Pattern:
        """The line's form with the sample's names, its domain, stamps and the package as wildcards: a project line of
        that form is where the new line goes (the last one — the end of the list)."""
        pkg = [self.src_pkg[0]] if self.src_pkg else []
        parts = re.split(r"(" + "|".join(re.escape(x) for x in sorted(
            {*self.f.values(), self.sm, self.sd, *self.sample_stamps, *pkg}, key=len, reverse=True)) + r")", line.strip())
        out = []
        for i, x in enumerate(parts):
            if i % 2 == 0:
                out.append(re.escape(x))
            elif self.stamp_re.fullmatch(x):
                out.append(self.stamp_re.pattern)
            elif pkg and x == pkg[0]:
                out.append(r"[^\"\s;]+")
            else:
                out.append(r"[\w-]+" if "-" in x else r"\w+")
        return re.compile(r"^\s*" + "".join(out) + r"\s*$")

    def names_it(self, line: str) -> bool:
        distinct = [v for k, v in self.f.items() if k not in PACKAGE_FORMS]
        return any(f"{self.sd}{s}{self.sm}" in line for s in ("/", "\\")) \
            or bool(re.search(rf"\b{re.escape(self.sm)}\.", line)) or any(v in line for v in distinct) \
            or bool(self.stamp_re.search(line) and self.f["snakes"] in line) or any(st in line for st in self.sample_stamps)


def formatted(fmt: str, f: Path) -> bool:
    """The file is as the formatter leaves it (a copy formatted and compared)."""
    import tempfile  # noqa: PLC0415
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / f.name
        c.write_bytes(f.read_bytes())
        try:
            subprocess.run(shlex.split(fmt) + [str(c)], capture_output=True, check=False)
        except OSError:
            return False
        return c.read_bytes() == f.read_bytes()


def service_dir(project: Path, root: Path, marker: str | None, given: str | None) -> Path | None:
    """Where the skeleton goes: `--dir`; else the project root when it has the etalon's package file, else the only
    subfolder that has it (a workspace of several services — several: name one with --dir)."""
    if given:
        return (project / given).resolve()
    if not marker or not (root / marker).is_file() or (project / marker).is_file():
        return project
    found = sorted({p.parent for p in project.glob(f"*/{marker}")} | {p.parent for p in project.glob(f"*/*/{marker}")})
    if len(found) == 1:
        return found[0]
    print(f"the project root has no {marker}; " + (f"several services: {', '.join(str(f.relative_to(project)) for f in found)} — "
          "name one with --dir" if found else f"no {marker} below it — name the service folder with --dir"))
    return None


def indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def blocks_of(src: list[str], hits: list[int], sorted_rx: re.Pattern | None) -> list[list[int]]:
    """The sample's lines in a file as blocks: adjacent lines naming it (a route over several lines, a list's entries) —
    one block, with the bracket-only line right above and below of a smaller indent (a list entry written over several
    lines: `[`, its lines, `],`); a line kept sorted — a block of its own."""
    out: list[list[int]] = []
    for i in hits:
        alone = bool(sorted_rx and sorted_rx.search(src[i]))
        if out and out[-1][-1] == i - 1 and not alone and not (sorted_rx and sorted_rx.search(src[i - 1])):
            out[-1].append(i)
        else:
            out.append([i])
    for b in out:
        if len(b) == 1 and sorted_rx and sorted_rx.search(src[b[0]]):
            continue
        up, down = b[0] - 1, b[-1] + 1
        if up >= 0 and re.fullmatch(r"\s*[\[{(]\s*", src[up]) and indent(src[up]) < indent(src[b[0]]) \
                and down < len(src) and re.fullmatch(r"\s*[\]})][,;]?\s*", src[down]) and indent(src[down]) == indent(src[up]):
            b.insert(0, up)
            b.append(down)
    return out


def statements(src: list[str], b: list[int]) -> list[list[int]]:
    """A block split into statements: a line of the block's first indent or less starts one, a deeper line (a chained
    call) and a bracket-only line (an entry's closer) continue it."""
    out: list[list[int]] = []
    for i in b:
        if out and (indent(src[i]) > indent(src[b[0]]) or re.fullmatch(r"\s*[\]})][,;]?\s*", src[i])):
            out[-1].append(i)
        else:
            out.append([i])
    return out


def register(rn: "Renamer", src: list[str], out: list[str], stamps: dict[str, str], sorted_rx: re.Pattern | None):
    """The sample's registration lines of a file duplicated into the project's file `out` (edited in place): a block after
    the project's last run of lines of its form; else statement by statement — the first after the last run of its form,
    the next right after it (the sample's order kept); a line of a sorted kind — to its sorted place; a statement with no
    place — by hand, whole. Returns (added lines, unplaced statements)."""
    added, unplaced = [], []
    hits = [i for i, ln in enumerate(src) if rn.names_it(ln)]

    def runs(idx: list[int]) -> list[int]:
        shapes = [rn.shape(src[i]) for i in idx]
        return [j for j in range(len(out) - len(idx) + 1) if all(s.match(out[j + k]) for k, s in enumerate(shapes))]

    def put(at: int, idx: list[int]) -> None:
        news = [rn.text(src[i], stamps) for i in idx]
        out[at:at] = news
        added.extend(n.strip() for n in news)

    for b in blocks_of(src, hits, sorted_rx):
        if all(rn.text(src[i], stamps) in out for i in b if i in hits):
            continue
        whole = runs(b)
        if whole:
            if len(b) == 1 and sorted_rx and sorted_rx.search(src[b[0]]):
                put(insert_at(out, whole, rn.text(src[b[0]], stamps), sorted_rx), b)
            else:
                put(whole[-1] + len(b), b)
            continue
        prev = None  # where the previous statement ended: the next goes right after it
        for st in statements(src, b):
            if all(rn.text(src[i], stamps) in out for i in st if i in hits):
                continue
            own = runs(st)
            if prev is None and not own:
                unplaced.append("\n".join(rn.text(src[i], stamps).strip() for i in st))
                continue
            at = prev if prev is not None else own[-1] + len(st)
            put(at, st)
            prev = at + len(st)
    return added, unplaced


def insert_at(out: list[str], at: list[int], new: str, sorted_rx: re.Pattern | None) -> int:
    """After the last line of the form; a line kept sorted (slot `sorted`) — before the first greater one of its kind
    near the form's lines (the block around them), else after the last of the form."""
    if sorted_rx and sorted_rx.search(new):
        lo, hi = at[0], at[-1]
        while lo > 0 and sorted_rx.search(out[lo - 1]):
            lo -= 1
        while hi + 1 < len(out) and sorted_rx.search(out[hi + 1]):
            hi += 1
        key = new.strip().lower()
        for i in range(lo, hi + 1):
            if sorted_rx.search(out[i]) and out[i].strip().lower() > key:
                return i
        return hi + 1
    return at[-1] + 1


def generate(project: Path, to: str, name: str, plural: str | None, dry: bool, given: str | None = None) -> int:
    found = project_module(project)
    if not found:
        print(f"no stack module of the project has slot {SLOT} (.jdi/modules.json) — no generator for it")
        return 2
    mod, sample = found
    mod_dir = DF / "modules" / mod
    root = mod_dir / sample["root"]
    if "/" not in to:
        print("--to <domain>/<module>")
        return 1
    td, tm = to.split("/", 1)
    spec = sample.get("package") or {}
    service = service_dir(project, root, spec.get("file"), given)
    if service is None:
        return 1
    project = service  # below: the service's own tree (the skeleton, the registration, the package file)
    stamp = time.strftime("%Y%m%d%H%M%S", time.gmtime())
    rn = Renamer(sample, td, tm, name, plural, stamp)
    if rn.refused:
        print(f"refused: {rn.refused}")
        return 1
    files = tree_files(root)
    own = [p for p in files if rn.mine(str(p.relative_to(root)))]
    if not own:
        print(f"the sample {sample['module']} has no files under {root} — the slot is stale")
        return 1
    rels = [str(p.relative_to(root)) for p in own]
    if spec.get("file"):
        src_file = mod_dir / spec["from"] if spec.get("from") else root / spec["file"]
        rn.src_pkg = pick(packages(src_file, spec), lambda e: bool(e[1]) and any(r.startswith(e[1]) for r in rels))
        under = {r[len(rn.src_pkg[1]):].split("/")[0] for r in rels if rn.src_pkg and rn.src_pkg[1] and r.startswith(rn.src_pkg[1])}
        rn.dst_pkg = pick(packages(project / spec["file"], spec), lambda e: any((project / e[1] / u).is_dir() for u in under))
    code = {p.suffix for p in own}  # the sample's code files: other etalon files of these suffixes carry its registration
    generated = sample.get("generated") or {}
    rn.sample_stamps = sorted({m for p in own for m in rn.stamp_re.findall(p.name)})
    taken = [datetime.strptime(m, rn.fmt) for p in tree_files(project) if "migrations" in p.parts
             for m in rn.stamp_re.findall(p.name)]
    # after the project's last migration (UTC now may be earlier); a few minutes apart (a valid time, no minute 60)
    start = max([datetime.strptime(stamp, "%Y%m%d%H%M%S")] + [t + timedelta(minutes=1) for t in taken])
    stamps = {st: (start + timedelta(minutes=i)).strftime(rn.fmt) for i, st in enumerate(rn.sample_stamps)}
    unchain, unchained = None, []  # the sample's predecessor stamp with nothing to chain onto; foreign-named migrations
    if sample.get("chained") and rn.sample_stamps:  # a migration names its predecessor (Alembic down_revision)
        before = sorted({m for p in files if "migrations" in p.relative_to(root).parts for m in rn.stamp_re.findall(p.name)
                         if m < rn.sample_stamps[0]})
        if before and taken:
            stamps[before[-1]] = max(taken).strftime(rn.fmt)
        elif before:
            unchain = before[-1]
            folders = {(project / rn.path(str(p.parent.relative_to(root))), p.suffix) for p in own if rn.stamp_re.search(p.name)}
            unchained = sorted(str(q.relative_to(project)) for d, sfx in folders if d.is_dir() for q in d.glob(f"*{sfx}")
                               if not q.name.startswith("_"))
    sorted_rx = re.compile(sample["sorted"]) if sample.get("sorted") else None
    plan, edits, unplaced = [], [], []
    for p in own:
        rel = str(p.relative_to(root))
        dst = project / rn.path(rn.text(rel, stamps))
        if dst.exists():
            print(f"refused: {dst.relative_to(project)} exists — nothing written")
            return 1
        body = rn.text(p.read_text(encoding="utf-8"), stamps)
        if unchain and rn.stamp_re.search(p.name):  # the first migration of the project: no predecessor
            body = re.sub(rf"([\"']){re.escape(unchain)}\1", "None", body)
        plan.append((dst, body))
    for p in files:  # the registration (the app, a provider, a route list, the migration registry): the sample's lines duplicated
        rel = str(p.relative_to(root))
        target = project / rn.path(rn.text(rel, {}))
        if p in own or p.suffix not in code or rel in generated or TEST_FILE.search(rel):
            continue  # a test is never a registration: a sample name in it is test data (a route, a fixture)
        src = p.read_text(encoding="utf-8").splitlines()
        if not any(rn.names_it(ln) for ln in src):
            continue
        if not target.is_file():  # a new domain: its provider, route or DI file does not exist yet
            unplaced.append((str(target.relative_to(project)), f"the file does not exist — create it by the sample {rel}"))
            continue
        out = target.read_text(encoding="utf-8").splitlines()
        added, missed = register(rn, src, out, stamps, sorted_rx)
        unplaced += [(str(target.relative_to(project)), x) for x in missed]
        if added:
            edits.append((target, "\n".join(out) + "\n", added))
    for dst, body in plan:
        print(("would write " if dry else "write ") + str(dst.relative_to(project)))
        if not dry:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(body, encoding="utf-8")
    fmt = (sample.get("format") or "").replace("{DF}", str(DF))  # the stack's formatter (slot data: the core knows no language)
    clean_before = {f: formatted(fmt, f) for f, _, _ in edits} if fmt and not dry else {}
    for f, body, added in edits:
        print(("would add to " if dry else "add to ") + f"{f.relative_to(project)}: " + "; ".join(added))
        if not dry:
            f.write_text(body, encoding="utf-8")
    if fmt and not dry:
        # the written files; an edited project file — only when it was formatted before (no foreign lines in the diff)
        targets = [str(d) for d, _ in plan] + [str(f) for f, _, _ in edits if clean_before.get(f)]
        try:
            subprocess.run(shlex.split(fmt) + targets, capture_output=True, text=True, check=False)
        except OSError as e:
            print(f"format not run ({fmt}): {e}")
    if unchained:  # migrations not named by stamps (Alembic hex ids): the head is not known from the names
        print(f"NOT CHAINED — {', '.join(unchained[:3])}: the project's migrations are not named by stamps; the new "
              "migration's predecessor is None — set it to the project's head by hand")
    for rel, line in unplaced:
        print(f"NOT REGISTERED — {rel}: no line of the sample's form there; add by hand: {line}")
    imp = sample.get("import") or {}
    lack = []
    if rn.dst_pkg and imp.get("re"):  # the project's code the skeleton imports that the project does not have (the etalon's own)
        rx = re.compile(imp["re"].replace("{package}", re.escape(rn.dst_pkg[0])), re.M)
        made = {str(d.relative_to(project)) for d, _ in plan}
        made |= {str(q) for d in made for q in Path(d).parents}
        need = sorted({m.group(1) for _, body in plan for m in rx.finditer(body)})
        for x in need:
            rel = rn.dst_pkg[1] + x.strip(rn.sep).replace(rn.sep, "/") + imp.get("suffix", "")
            if rel not in made and not (project / rel).exists():
                lack.append(rel)
    for x in lack:
        print(f"MISSING — the skeleton imports {x} (the etalon's code; not in the project): adapt the import "
              f"to the project's equivalent or remove its use")
    for p in files:  # other files of the etalon naming the sample (docs, linter config, generated files): by hand or by their tool
        rel = str(p.relative_to(root))
        if p in own or (p.suffix in code and rel not in generated) or not (project / rn.path(rel)).is_file():
            continue
        if any(rn.names_it(ln) or rn.f["pkg"] in ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()):
            how = generated.get(rel) or "a generated config — by its tool, e.g. the stack linter's render"
            print(f"also names the sample in the etalon: {rel} — update it for {td}/{tm} ({how})")
    print(f"skeleton of {td}/{tm} ({name}) from {mod}:{sample['module']} — the meaning (fields, rules, tests' cases) is yours; "
          f"then the stack's checks")
    return 3 if unplaced or lack or unchained else 0


def check(only: str | None, base: Path | None = None) -> int:
    findings = []
    base = base or DF / "modules"
    for mod, man in manifests(base).items():
        sample = sample_of(man)
        if not sample or (only and mod != only):
            continue
        root = base / mod / sample["root"]
        sd, sm = sample["module"].split("/", 1)
        rn = Renamer(sample, sd, sm, sample["name"], None, "0")
        files = tree_files(root)
        own = [p for p in files if rn.mine(str(p.relative_to(root)))]
        if not own:
            findings.append(f"{mod}: {SLOT} — no files of {sample['module']} under {sample['root']}")
            continue
        known = set(rn.f.values()) | {rn.sm}
        stem = rn.f["pkg"]
        for p in own:
            for i, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                for w in re.findall(r"[A-Za-z_][A-Za-z0-9_-]*", ln):
                    lw = w.lower().replace("_", "").replace("-", "")
                    if stem in lw and w not in known and not any(k in w for k in known):
                        findings.append(f"{p.relative_to(base.parent)}:{i}: «{w}» — a form of the sample name the replacement does not know")
    for f in findings:
        print(f)
    print(f"gen check: findings {len(findings)}")
    return 1 if findings else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Module skeleton from the stack's etalon")
    sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("module")
    m.add_argument("project")
    m.add_argument("--to", required=True)
    m.add_argument("--name", required=True)
    m.add_argument("--plural")
    m.add_argument("--dry", action="store_true")
    m.add_argument("--dir", help="the service folder in the project (a workspace of several services)")
    c = sp.add_parser("check")
    c.add_argument("module", nargs="?")
    c.add_argument("--modules", help="the modules folder (default — the framework's)")
    a = ap.parse_args()
    if a.cmd == "check":
        return check(a.module, Path(a.modules).resolve() if a.modules else None)
    return generate(Path(a.project).expanduser().resolve(), a.to, a.name, a.plural, a.dry, a.dir)


if __name__ == "__main__":
    sys.exit(main())
