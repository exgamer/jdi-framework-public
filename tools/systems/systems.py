#!/usr/bin/env python3
"""Systems map of the project and the company infrastructure summary (`approaches/process/systems.md`).

  systems.py add <project> --system S --direction out|in|publish|consume|data --contract C --source SRC [--purpose P]
                                                                  — a link row; the same system, direction and contract — not
                                                                    added twice, its id printed
  systems.py set <project> <id> [--contract C] [--purpose P] [--source SRC]
  systems.py remove <project> <id>
  systems.py show <project> [--grep WORDS] [--limit N]           — rows (`--grep` — a row with any of the words), then the
                                                                    block «System context» of a project linked to an audit
                                                                    workspace (`tools/systems/context.py` `select`)
  systems.py link-audit <project> <ws> [--component ID]          — link the project to the system context of an audit
                                                                    workspace and its component there (by the `origin`
                                                                    address, else `--component`); kept per machine; its
                                                                    git hooks `post-commit`, `post-merge` record events
  systems.py unlink-audit <project>                              — the link and our hooks removed
  systems.py audit-event <project> [--task KEY] [--closed K,K] [--hook --via HOOK --commit SHA --branch NAME]
                                                                 — an event of HEAD into the context's `changes/`: the
                                                                    component's calls and routes now, the findings the
                                                                    task closed (audit task keys); prints the links changed
                                                                    since the audit; `--hook` — from a git hook (the commit
                                                                    and branch when it fired): silent, exit 0, a failure —
                                                                    one line `show` prints
  systems.py from-audit <project> [--apply]                      — rows from the context's calls of the linked component
                                                                    (`out`, `in`): the plan, `--apply` — written
  systems.py from-map <project> [--apply]                        — «we call» rows from the project map's outbound calls
                                                                    (`tools/map/map.py`): the plan, `--apply` — written
  systems.py scan <project> <file|folder>                        — the files of a source: new, changed, same since `seen`
  systems.py seen <project> <file|folder> [<file>…]              — the source (or those of its files) summarized: hashes
                                                                    kept, the next `scan` lists the rest
  systems.py infra-set <folder|file>                             — the company infrastructure source of this machine
  systems.py infra-scan | infra-seen                             — as scan / seen, for that source
  systems.py infra-write <file> [--check]                        — the summary written by a role → the machine summary (--check — the form only)
                                                                    (sections and the line limit checked)
  systems.py infra-show [<project>]                              — the summary roles read: the organization module's
                                                                    (slot `org.infra`) else this machine's
  systems.py local list | show [<system>] [--project P] | resolve <name>
  systems.py local create|drop <system>
  systems.py local attach <system> <component> <project> --role ROLE [--path DIR] | detach <system> <component>
  systems.py local link <system> <from> <to> --channel C [--contract REF] | unlink <system> <from> <to> [--channel C]
                                                                 — the machine-local map of systems over registered
                                                                    projects (`install.sh --systems`; `local_map.py`):
                                                                    list, show, resolve — JSON; the rest — one line

The map `docs/systems.md` and the machine files are written only by this module (one writer, one reader): the map — a
project doc, committed; columns `COLUMNS`, one row per link: `System` — the other side (a service, an external API, a
broker, a database); `Direction` — `out` we call it, `in` it calls us, `publish` we send events it reads, `consume` we
read its events, `data` shared tables, cache or files; `Contract` — what the link relies on (method and path, event or
queue, table) — names only: no hosts, addresses, credentials or personal data (`add`, `set` refuse `HOSTISH`); `Source` — `file:<path>`, `folder:<path>`,
`user`, `map`, `design:<task key>`, `audit:<run>`. Machine files — in the JDI local state folder (`JDI_HOME`), owned by `tools/data/jdi_machine.py`: `machine.json`
(`infra` — the source path), `infra.md` (the summary), `sources.json` (hashes of summarized sources); moved once from
`JDI_CONFIG_DIR` on the first run (the old files stay one release). A project's source
hashes — `.jdi/systems-sources.json` (not in git: paths of one machine).
Exit: 0 — done; 1 — no such row, no map, no summary, a summary not of the form; 2 — usage.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from repo_url import credential_note  # noqa: E402

COLUMNS = ("ID", "System", "Direction", "Contract", "Purpose", "Source", "Date")
KEYS = ("id", "system", "direction", "contract", "purpose", "source", "date")
DIRECTIONS = ("out", "in", "publish", "consume", "data")
HEADER = ("# Systems\n\nSystems around the project and the contracts between them. Written only by "
          "`.jdi/framework/tools/systems/systems.py` — do not edit the table by hand; names only, no hosts or secrets.\n\n")
EMPTY = "—"
LIMIT = 30          # rows `show` and files `scan` print by default
CONTRACT_CALLS = 6  # calls named in one `from-map` row's contract
INFRA_LINES = 80    # the infrastructure summary's limit
INFRA_SECTIONS = ("Environments", "CI/CD", "Registries", "Databases", "Brokers", "Network and access",
                  "Deploy standards", "Monitoring", "Constraints")
SKIP_DIRS = {".git", "node_modules", "vendor", ".idea", "__pycache__"}
CLIENT_PREFIX = re.compile(r"^(?:NUXT_PUBLIC|NUXT|VITE|NEXT_PUBLIC|REACT_APP|VUE_APP|EXPO_PUBLIC)_")
SUFFIX = re.compile(r"_(?:BASE_)?(?:URL|URI|HOST|ADDR|ADDRESS|ENDPOINT|API)(?:_.*)?$")
HOSTISH = re.compile(r"[a-z][a-z0-9+.-]*://|\b\d{1,3}(?:\.\d{1,3}){3}\b|\b[a-z][\w.-]*:\d{2,5}\b"
                     r"|\b[\w-]+\.(?:int|internal|local|corp|lan|intra)\b|\b(?:token|password|passwd|secret|api[_-]?key)\s*[=:]", re.I)


def path_of(project: Path) -> Path:
    return project / "docs" / "systems.md"


def machine():
    """`tools/data/jdi_machine.py` — the owner of the machine registry, `infra.md` and `sources.json`."""
    sys.path.insert(0, str(DF / "tools" / "data"))
    import jdi_machine  # noqa: PLC0415
    line = jdi_machine.migrate()  # the first run moves the old files; later calls return None at once
    if line:
        print(line, file=sys.stderr)
    return jdi_machine


def _json(p: Path) -> dict:
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return v if isinstance(v, dict) else {}


def _write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")  # a reader never sees a half-written file
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def _cell(v) -> str:
    return " ".join(str(v or "").split()).replace("|", "\\|") or EMPTY


def load(project: Path) -> list[dict]:
    p = path_of(project)
    if not p.is_file():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\|\s*S\d+\s*\|", ln):
            c = [x.strip().replace("\\|", "|") for x in re.split(r"(?<!\\)\|", ln.strip().strip("|"))] + [EMPTY] * len(KEYS)
            out.append({k: ("" if v == EMPTY else v) for k, v in zip(KEYS, c[:len(KEYS)])})
    return out


def save(project: Path, rows: list[dict]) -> None:
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    lines += ["| " + " | ".join(_cell(r.get(k)) for k in KEYS) + " |" for r in rows]
    _write(path_of(project), HEADER + "\n".join(lines) + "\n")


class Locked:
    """The map under an exclusive lock: parallel tasks add rows without losing any."""

    def __init__(self, project: Path):
        self.project = project

    def __enter__(self):
        lock = self.project / ".jdi" / "tmp" / "systems.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        self.fh = lock.open("w")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return load(self.project)

    def __exit__(self, *exc):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def _same(r: dict, system: str, direction: str, contract: str) -> bool:
    return (r["system"].casefold(), r["direction"], r["contract"].casefold()) == (system.casefold(), direction, contract.casefold())


def _check(r: dict) -> None:
    if r["direction"] not in DIRECTIONS:
        raise ValueError(f"direction {r['direction']}: one of {', '.join(DIRECTIONS)}")
    if not r["system"] or not r["contract"] or not r["source"]:
        raise ValueError("--system, --contract, --source: not empty")
    bad = [k for k in ("system", "contract", "purpose") if HOSTISH.search(r.get(k) or "")]
    if bad:
        raise ValueError(f"--{bad[0]}: a host, an address or a secret — names only (the file is committed)")


def add(project: Path, system: str, direction: str, contract: str, source: str, purpose: str = "") -> tuple[str, bool]:
    """(id, created); the same system, direction and contract — its id, not created."""
    system, contract, source, purpose = (" ".join(v.split()) for v in (system, contract, source, purpose))
    _check({"system": system, "direction": direction, "contract": contract, "source": source, "purpose": purpose})
    with Locked(project) as rows:
        same = next((r for r in rows if _same(r, system, direction, contract)), None)
        if same:
            return same["id"], False
        nid = f"S{max([int(r['id'][1:]) for r in rows] or [0]) + 1}"
        rows.append({"id": nid, "system": system, "direction": direction, "contract": contract, "purpose": purpose,
                     "source": source, "date": date.today().isoformat()})
        rows.sort(key=lambda r: (r["system"].casefold(), DIRECTIONS.index(r["direction"]) if r["direction"] in DIRECTIONS else 9))
        save(project, rows)
    return nid, True


def update(project: Path, rid: str, **fields) -> dict:
    with Locked(project) as rows:
        r = next((x for x in rows if x["id"] == rid), None)
        if r is None:
            raise LookupError(f"no row {rid}")
        new = {**r, **{k: " ".join(v.split()) for k, v in fields.items() if v is not None}}
        _check(new)
        if any(x is not r and _same(x, new["system"], new["direction"], new["contract"]) for x in rows):
            raise ValueError(f"the same link is already a row — remove {rid} instead")
        r.update(new)
        save(project, rows)
        return r


def remove(project: Path, rid: str) -> None:
    with Locked(project) as rows:
        if not any(r["id"] == rid for r in rows):
            raise LookupError(f"no row {rid}")
        save(project, [r for r in rows if r["id"] != rid])


def brief(r: dict) -> str:
    return f"{r['id']} {r['system']} {r['direction']}: {r['contract']}" + (f" — {r['purpose']}" if r["purpose"] else "") + \
        f" ({r['source']})"


def system_of(var: str) -> str:
    """The other side of a call by its address variable: `CITYPARKING_BASE_URL` → `cityparking`."""
    stem = SUFFIX.sub("", CLIENT_PREFIX.sub("", var))
    return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")


def map_rows(project: Path) -> list[dict] | None:
    """«we call» rows from the project map: one per system, its calls in the contract; no map — None."""
    sys.path.insert(0, str(DF / "tools" / "map"))
    import map as projmap  # noqa: PLC0415
    data = projmap.load(project)
    if data is None:
        return None
    by: dict[str, list[str]] = {}
    for c in data.get("calls") or []:
        name = system_of(c.get("base") or "") or "unresolved"
        call = f"{c.get('method', '?')} {c.get('path', '?')}"
        if call not in by.setdefault(name, []):
            by[name].append(call)
    return [{"system": name, "direction": "out", "calls": calls, "source": "map"} for name, calls in sorted(by.items())]


def contract_of(calls: list[str]) -> str:
    more = len(calls) - CONTRACT_CALLS
    return "HTTP: " + ", ".join(sorted(calls)[:CONTRACT_CALLS]) + (f" (+{more})" if more > 0 else "")


def localmod():
    """`tools/systems/local_map.py` — the machine-local map of systems."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import local_map  # noqa: PLC0415
    return local_map


def local_cmd(a) -> None:
    lm = localmod()
    if a.act in ("list", "show", "resolve"):
        systems = lm.read_systems()
        if a.act == "list":
            data = sorted(systems)
        elif a.act == "resolve":
            data = lm.resolve(a.name, systems, lm.list_projects())
        else:
            data = lm.project_systems(a.project, systems) if a.project else systems
            if a.system:
                if a.system not in data:
                    raise LookupError(f"unknown system for this selection: {a.system}")
                data = {a.system: data[a.system]}
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    keys = ("component", "project", "role", "path", "source", "target", "channel", "contract")
    print(lm.change(a.act, a.system, **{k: getattr(a, k) for k in keys if hasattr(a, k)}))


def slug(value: str) -> str:
    if not localmod().SLUG.fullmatch(value):
        raise argparse.ArgumentTypeError("use 1–64 lowercase letters, digits, dashes or underscores")
    return value


def ctxmod():
    """`tools/systems/context.py` — the system context of an audit workspace."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import context  # noqa: PLC0415
    return context


def files_of(src: Path) -> dict[str, str]:
    """{relative path: sha256} of a file or a folder (hidden and dependency folders skipped)."""
    if src.is_file():
        return {src.name: hashlib.sha256(src.read_bytes()).hexdigest()}
    out = {}
    for root, dirs, names in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for n in sorted(names):
            if n.startswith("."):
                continue
            f = Path(root) / n
            try:
                out[str(f.relative_to(src))] = hashlib.sha256(f.read_bytes()).hexdigest()
            except OSError:
                continue
    return out


def scan(state: Path, src: Path, limit: int = LIMIT) -> list[str]:
    if not src.exists():
        raise LookupError(f"no {src}")
    now, before = files_of(src), _json(state).get(str(src.resolve()), {})
    marks = {f: ("new" if f not in before else "changed" if before[f] != h else "same") for f, h in now.items()}
    gone = sorted(set(before) - set(now))
    todo = sorted(f for f, m in marks.items() if m != "same")
    lines = [f"{src}: {len(now)} file(s) — new {sum(m == 'new' for m in marks.values())}, changed "
             f"{sum(m == 'changed' for m in marks.values())}, same {sum(m == 'same' for m in marks.values())}, gone {len(gone)}"]
    lines += [f"  {marks[f]:<7} {src / f if src.is_dir() else src}" for f in todo[:limit]]
    lines += [f"  gone    {f}" for f in gone[:max(0, limit - len(todo))]]
    rest = len(todo) + len(gone) - limit
    if rest > 0:
        lines.append(f"  … {rest} more — read the folder in parts, `seen` after each part is summarized")
    if not todo and not gone:
        lines.append("  nothing new since the last summary")
    return lines


def seen(state: Path, src: Path, only=()) -> int:
    """Hashes of the source's files kept as summarized; `only` — just those files (paths as `scan` prints or relative)."""
    if not src.exists():
        raise LookupError(f"no {src}")
    now, data = files_of(src), _json(state)
    key = str(src.resolve())
    if only:
        base = src.resolve() if src.is_dir() else src.resolve().parent
        rel = set()
        for f in only:
            q = Path(f)
            q = q if q.is_absolute() else (Path.cwd() / q if (Path.cwd() / q).exists() else base / q)
            rel.add(str(q.resolve().relative_to(base)) if q.resolve().is_relative_to(base) else f)
        miss = sorted(rel - set(now))
        if miss:
            raise LookupError(f"not files of {src}: {', '.join(miss[:5])}")
        data[key] = {**{f: h for f, h in data.get(key, {}).items() if f in now}, **{f: now[f] for f in rel}}
    else:
        data[key] = now
    _write(state, json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return len(only) if only else len(now)


def infra_source() -> Path:
    v = machine().infra_source()
    if not v:
        raise LookupError("no infrastructure source on this machine — systems.py infra-set <folder|file>")
    return v


STUB = re.compile(r"^- <[^<>\n]* [^<>\n]*>\s*$", re.M)  # a template line «- <words>», not an autolink «- <https://…>»


def infra_check(text: str) -> list[str]:
    """Problems of a summary: its line limit, the fixed sections in order, an empty section, a template line left."""
    lines = text.strip().splitlines()
    heads = [ln[3:].strip() for ln in lines if ln.startswith("## ")]
    out = []
    if len(lines) > INFRA_LINES:
        out.append(f"{len(lines)} lines — at most {INFRA_LINES}")
    if heads != list(INFRA_SECTIONS):
        out.append("sections «## <name>» in this order: " + ", ".join(INFRA_SECTIONS))
    body = re.split(r"^## .*$", text, flags=re.M)[1:]
    out += [f"section «{h}» empty — a fact or «none»" for h, b in zip(heads, body) if not b.strip()]
    if STUB.search(text):
        out.append("a template line «- <…>» left — a fact or «none»")
    return out


def org_infra(project: Path) -> Path | None:
    """The organization module's summary — slot `org.infra` of the project's modules."""
    from manifest import chain, manifests, project_modules  # noqa: PLC0415
    allm = manifests()
    names, _ = project_modules(project, allm)
    for n in names:
        try:
            ch = chain(n, allm)
        except ValueError:
            continue
        for m in ch:
            v = allm[m].get("slots", {}).get("org.infra")
            f = Path(allm[m]["_dir"]) / v if v else None
            if f and f.is_file():
                if not STUB.search(f.read_text(encoding="utf-8")):
                    return f
                print(f"systems: {f} still holds template lines «- <…>» — skipped, the machine summary instead", file=sys.stderr)
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False, description="Systems map docs/systems.md and the infrastructure summary.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("add", allow_abbrev=False)
    a_.add_argument("project")
    a_.add_argument("--system", required=True)
    a_.add_argument("--direction", required=True, choices=DIRECTIONS)
    a_.add_argument("--contract", required=True)
    a_.add_argument("--source", required=True)
    a_.add_argument("--purpose", default="")
    st = sub.add_parser("set", allow_abbrev=False)
    st.add_argument("project")
    st.add_argument("id")
    st.add_argument("--contract")
    st.add_argument("--purpose")
    st.add_argument("--source")
    rm = sub.add_parser("remove", allow_abbrev=False)
    rm.add_argument("project")
    rm.add_argument("id")
    sh = sub.add_parser("show", allow_abbrev=False)
    sh.add_argument("project")
    sh.add_argument("--grep")
    sh.add_argument("--limit", type=int, default=LIMIT)
    la = sub.add_parser("link-audit", allow_abbrev=False)
    la.add_argument("project")
    la.add_argument("ws")
    la.add_argument("--component")
    ua = sub.add_parser("unlink-audit", allow_abbrev=False)
    ua.add_argument("project")
    ae = sub.add_parser("audit-event", allow_abbrev=False)
    ae.add_argument("project")
    ae.add_argument("--task", default="")
    ae.add_argument("--closed", default="")
    ae.add_argument("--hook", action="store_true")
    ae.add_argument("--commit", default="")
    ae.add_argument("--branch", default="")
    ae.add_argument("--via", default="")
    fa = sub.add_parser("from-audit", allow_abbrev=False)
    fa.add_argument("project")
    fa.add_argument("--apply", action="store_true")
    fm = sub.add_parser("from-map", allow_abbrev=False)
    fm.add_argument("project")
    fm.add_argument("--apply", action="store_true")
    for name in ("scan", "seen"):
        p = sub.add_parser(name, allow_abbrev=False)
        p.add_argument("project")
        p.add_argument("source")
    sub.choices["seen"].add_argument("files", nargs="*")
    iset = sub.add_parser("infra-set", allow_abbrev=False)
    iset.add_argument("source")
    sub.add_parser("infra-scan", allow_abbrev=False)
    sub.add_parser("infra-seen", allow_abbrev=False)
    iw = sub.add_parser("infra-write", allow_abbrev=False)
    iw.add_argument("file")
    iw.add_argument("--check", action="store_true", help="check the form only, write nothing")
    ish = sub.add_parser("infra-show", allow_abbrev=False)
    ish.add_argument("project", nargs="?")
    lo = sub.add_parser("local", allow_abbrev=False).add_subparsers(dest="act", required=True)
    lo.add_parser("list", allow_abbrev=False)
    lo.add_parser("resolve", allow_abbrev=False).add_argument("name", help="project or component name")
    p = lo.add_parser("show", allow_abbrev=False)
    p.add_argument("system", nargs="?", type=slug)
    p.add_argument("--project")
    for name in ("create", "drop"):
        lo.add_parser(name, allow_abbrev=False).add_argument("system", type=slug)
    for name in ("attach", "detach"):
        p = lo.add_parser(name, allow_abbrev=False)
        p.add_argument("system", type=slug)
        p.add_argument("component", type=slug)
    lo.choices["attach"].add_argument("project")
    lo.choices["attach"].add_argument("--role", type=slug, required=True, help="frontend, backend, worker…")
    lo.choices["attach"].add_argument("--path", default=".")
    for name in ("link", "unlink"):
        p = lo.add_parser(name, allow_abbrev=False)
        p.add_argument("system", type=slug)
        p.add_argument("source", type=slug)
        p.add_argument("target", type=slug)
        p.add_argument("--channel", required=name == "link", type=slug)
    lo.choices["link"].add_argument("--contract", help="relative path or name of the API, event or data contract")
    a = ap.parse_args(argv)
    if a.cmd == "local":
        try:
            local_cmd(a)
        except LookupError as e:
            print(f"systems: {e.args[0]}", file=sys.stderr)
            return 1
        except (OSError, ValueError) as e:
            print(f"systems: {e}", file=sys.stderr)
            return 2 if isinstance(e, ValueError) else 1
        return 0
    project = Path(getattr(a, "project", None) or ".").resolve()
    local = project / ".jdi" / "systems-sources.json"
    try:
        if a.cmd == "add":
            rid, made = add(project, a.system, a.direction, a.contract, a.source, a.purpose)
            print(f"{rid} {'added' if made else 'already in the map'}")
        elif a.cmd == "set":
            print(brief(update(project, a.id, contract=a.contract, purpose=a.purpose, source=a.source)))
        elif a.cmd == "remove":
            remove(project, a.id)
            print(f"{a.id} removed")
        elif a.cmd == "show":
            lm, words = localmod(), [w.casefold() for w in (a.grep or "").split()]
            rows = load(project)
            if a.grep:
                words = [w.casefold() for w in a.grep.split()]
                rows = [r for r in rows if any(w in f"{r['system']} {r['contract']} {r['purpose']}".casefold() for w in words)]
            for r in rows[:a.limit]:
                print(brief(r))
            if len(rows) > a.limit:
                print(f"… {len(rows) - a.limit} more (--limit)")
            if not rows:
                print("systems: no rows" + (" for this filter" if a.grep else ""))
            try:
                near = [lm.brief(r) for r in lm.rows(project)]
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:  # a broken machine map never blocks a role
                near = [f"(unreadable: {type(e).__name__} — systems.py local list)"]
            if a.grep:
                near = [x for x in near if any(w in x.casefold() for w in words)]
            if near:
                print("Local systems (this machine):")
                print("\n".join(f"  {x}" for x in near[:a.limit]))
                if len(near) > a.limit:
                    print(f"  … {len(near) - a.limit} more (--limit)")
            block = ctxmod().select(project, a.grep or "")
            if block:
                print("\n".join(block))
        elif a.cmd == "link-audit":
            mask = ctxmod().origin_of(project)[1]
            if mask:
                print(credential_note(project.name, mask))
            cid = ctxmod().link(project, Path(a.ws).expanduser(), a.component)
            print(f"linked: {project.name} → component {cid} of {Path(a.ws).expanduser().resolve()} (this machine, not in git)")
            print("\n".join(ctxmod().hooks(project)))
        elif a.cmd == "unlink-audit":
            print("unlinked" if ctxmod().unlink(project) else "not linked")
            print("\n".join(ctxmod().hooks(project, on=False)))
        elif a.cmd == "audit-event":
            cx = ctxmod()
            if a.hook:
                try:
                    cx.record(project, commit=a.commit, branch=a.branch, via=a.via)
                    for path in cx.workdir.state_paths(cx.home(project), cx.FAIL_NAME):
                        path.unlink(missing_ok=True)
                except Exception as e:  # noqa: BLE001 — a hook never blocks the commit; the reason goes to `show`
                    cx.fail(project, f"{type(e).__name__}: {e}")
                return 0
            print("\n".join(cx.record(project, a.task, a.closed.split(","))))
        elif a.cmd in ("from-map", "from-audit"):
            if a.cmd == "from-map":
                got, prefix = map_rows(project), "map"
                if got is None:
                    print("no project map — python3 .jdi/framework/tools/map/map.py build <project root>", file=sys.stderr)
                    return 1
            else:
                ln = ctxmod().linked(project)
                if not ln:
                    raise LookupError("the project is not linked to an audit workspace — systems.py link-audit <project> <ws>")
                got, prefix = ctxmod().link_rows(Path(ln["path"]), ln["component"]), "audit:"
            known = load(project)
            for r in got:
                r["contract"] = contract_of(r.pop("calls"))
                old = next((x for x in known if x["source"].startswith(prefix) and x["system"] == r["system"]
                            and x["direction"] == r["direction"]), None)
                if old and old["contract"] == r["contract"]:
                    print(f"same   {old['id']} {r['system']} {r['direction']}")
                elif not a.apply:
                    print(f"{'update ' + old['id'] if old else 'add'} {r['system']} {r['direction']}: {r['contract']}")
                elif old:
                    update(project, old["id"], contract=r["contract"], source=r["source"])
                    print(f"updated {old['id']} {r['system']} {r['direction']}")
                else:
                    rid, _ = add(project, r["system"], r["direction"], r["contract"], r["source"])
                    print(f"added  {rid} {r['system']} {r['direction']}")
            if not got:
                print("the map has no outbound calls" if a.cmd == "from-map" else "the context has no calls of this component")
            if not a.apply:
                print("plan only — nothing written; to write: the same command with --apply after the user's «yes»")
        elif a.cmd == "scan":
            print("\n".join(scan(local, Path(a.source))))
        elif a.cmd == "seen":
            print(f"{a.source}: {seen(local, Path(a.source), a.files)} file(s) kept as summarized")
        elif a.cmd == "infra-set":
            src = Path(a.source).expanduser().resolve()
            if not src.exists():
                raise LookupError(f"no {src}")
            machine().set_infra_source(src)
            print(f"infrastructure source: {src} (this machine) — next: infra-scan")
        elif a.cmd == "infra-scan":
            print("\n".join(scan(machine().infra_sources_path(), infra_source())))
        elif a.cmd == "infra-seen":
            print(f"{seen(machine().infra_sources_path(), infra_source())} file(s) kept as summarized")
        elif a.cmd == "infra-write":
            text = Path(a.file).read_text(encoding="utf-8")
            bad = infra_check(text)
            if bad:
                print("infra summary not written:\n" + "\n".join(f"  {b}" for b in bad), file=sys.stderr)
                return 1
            if a.check:
                print(f"infra summary of the form: {len(text.strip().splitlines())} lines")
                return 0
            _write(machine().infra_path(), text.strip() + "\n")
            print(f"infra summary: {len(text.strip().splitlines())} lines → {machine().infra_path()} — next: infra-seen")
        elif a.cmd == "infra-show":
            f = org_infra(project) if a.project else None
            f = f or machine().infra_path()
            if not f.is_file():
                print("no infrastructure summary (slot org.infra, systems.py infra-set) — roles go without it")
                return 1
            lines = f.read_text(encoding="utf-8").strip().splitlines()
            print("\n".join(lines[:INFRA_LINES]))
            if len(lines) > INFRA_LINES:
                print(f"… {len(lines) - INFRA_LINES} more — {f} is over the form's limit: infra-write --check checks it")
    except LookupError as e:
        print(f"systems: {e.args[0]}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"systems: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
