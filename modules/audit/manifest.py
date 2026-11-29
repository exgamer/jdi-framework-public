#!/usr/bin/env python3
"""System audit manifest `system.yaml` of a workspace (`modules/audit/system-audit.md`, «Manifest»): the user gives only
the repositories (a link or a path and a branch); stack, role, trust zone, what stands in front, links and tracker are
detected and confirmed.

  manifest.py init <ws> [--system NAME] [--ref REF] [--repo URL|PATH …] [--local-dir DIR]
      — first run: a wizard of questions on a terminal; with flags or without a terminal — no questions; refuses an existing
        file (edits — `add-repo`, `edit`); `--local-dir` (the wizard asks it for links) — a folder with the user's local
        copies: a repository whose copy's `origin` is its link gets `local` (`audit.py pin` clones with `--reference`
        to it — fast, the server stays the source)
  manifest.py add-repo <ws> <url|path> [--ref REF] [--id ID]
  manifest.py edit <ws> KEY=VALUE … [--repo ID] [--remove-repo ID]
      — one command per edit: a top-level key, or a key of repository ID (`ref`, `role`, `stack`, `zone`, `front`, `local`,
        `decisions`); `KEY=` removes it; `front=ingress,waf` — a comma list, `front=none` — confirmed nothing in front;
        `decisions=docs/adr,docs/arch` — a comma list
  manifest.py show <ws>
      — the manifest and what is detected for each repository, marked «detected — confirm» (up to SHOW_LINES lines)
  manifest.py confirm <ws> (--all | ID.KEY=VALUE … | --link FROM:VAR=TO …)
      — stores confirmed values: `--all` — every detected value not set yet (links guessed by a variable name or by the routes the calls hit
        too), except `front` — it weakens findings: only `ID.front=…` from the user's answer
  manifest.py check <ws>
      — validation: `system.yaml:N: what` per problem; a local path — a warning (read as it is locally, not fresh;
        `audit.py pin` takes it only with `--allow-local`); decision paths (`check_decisions`): a repository's — relative,
        inside it, its existence checked by `pin` in the clone; a system-wide one — resolved, exists, a folder or a
        document, not the root, the home folder or above it, not the workspace, around it or inside it (a clone too); a
        secrets file name — an error; a folder without documents or over MAX_FILES of them — a warning

Format — a strict small subset of YAML (block mappings and lists, scalars: plain or quoted strings, numbers, true/false/null,
`[a, b]` lists of scalars, `#` comments); anything else is an error with its line, never a silent misread. Edits rewrite
the file in the same subset: comments are not kept. Minimal manifest:

    system: shop
    ref: main
    repos:
      - git@git.example.com:shop/api.git
      - ../web

Keys: `system` (required), `ref` (default branch or tag, `main`), `repos` (required: a string or {repo, ref, id, role,
stack, zone, front, local, decisions}; `local` — a local copy of the linked repository to clone from; `front` — the measures in
front of the component, FRONTS or `none`, `approaches/process/security.md#front`; `decisions` — paths in the repository of
the project's architecture decisions, ADR folders or documents), `decisions` (system-wide decision folders or documents
outside the repositories — a local path, absolute or from the workspace; `audit.py pin` copies their documents into the
run, read-only, `modules/audit/system-audit.md#decisions`), `links` ([{from, var, to}] — the confirmed target of an address variable, or of a caller's file when its address
is runtime data, `system.py --targets`), `stand`
(the URL of a test stand the user named — `core/principles.md#env-runs`), `invariants` ([{id, text}]), `tracker` (a tracker
module or `none`), `max_agents` (default MAX_AGENTS), `recipients` (who receives the report — names or roles, shown in its
header under the «confidential» stamp). Detected: stack — the repository's modules (`.jdi/modules.json`, else
detection, `tools/modules/manifest.py`) in its clone `<ws>/repos/<id>` or local path; role — the stack chain's direction,
else by files; zone — by role; front — by the clone's deploy files (Kubernetes and Helm YAML, Kong, Traefik,
nginx; `detect_front`); links — `map/system.json` of the latest run (`modules/audit/audit.py map`); tracker — the
workspace modules. Exit: 0; 1 — check findings, a bad manifest; 2 — bad arguments.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
FILE = "system.yaml"
LINK_VAR = r"[A-Za-z_]\w*|[\w.-]+(?:/[\w.-]+)+"  # an env variable, or the caller's file (an address from runtime data)
TOP = ("system", "ref", "repos", "links", "decisions", "stand", "invariants", "tracker", "max_agents", "recipients")
REPO_KEYS = ("repo", "ref", "id", "role", "stack", "zone", "front", "local", "decisions")
FRONTS = ("ingress", "gateway", "waf", "mesh", "network-policy", "rate-limit", "tls")  # `approaches/process/security.md#front`
ROLES = ("backend", "frontend", "mobile", "infra", "edge", "data", "library", "external", "unknown")
ZONES = ("client", "internal", "infra", "partner", "external")
ROLE_OF = {"backend": "backend", "frontend": "frontend", "mobile": "mobile", "devops": "infra", "data": "data"}
ZONE_OF = {"frontend": "client", "mobile": "client", "backend": "internal", "data": "internal", "library": "internal",
           "infra": "infra", "edge": "external", "external": "external"}
ROLE_AS = {"edge": "infra"}  # a role without its own direction reviewed by another role's: the edge — by delivery (`#edge`)
CLIENT_ROLES = ("frontend", "mobile")  # + the design modules and the screen check (slot `ui.look`): the `design` dimension
DEFAULT_REF, MAX_AGENTS, SHOW_LINES = "main", 24, 40
RUN_PREFIX = "system-audit-"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RESERVED = ("scan", "map", "c4", "cross", "design", "repos", "decisions")  # folders of a run: a component's reports go to `<run>/<id>/`


class ManifestError(ValueError):
    pass


# ---- the YAML subset

def _strip_comment(s: str) -> str:
    q = None
    for i, ch in enumerate(s):
        if q:
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def _scalar(s: str, n: int):
    s = s.strip()
    if s.startswith("[") or s.endswith("]"):
        inner = s[1:-1].strip()
        if not (s.startswith("[") and s.endswith("]")) or any(c in inner for c in "[]{}'\""):
            raise ManifestError(f"{FILE}:{n}: a list — [a, b] of plain values (no nesting, no quotes); else quote the value")
        items = inner.split(",") if inner else []
        if any(not x.strip() for x in items):
            raise ManifestError(f"{FILE}:{n}: a list with an empty item — [a, b], no stray comma")
        return [_scalar(x, n) for x in items]
    if s.startswith('"'):
        try:
            v = json.loads(s)
        except ValueError:
            raise ManifestError(f"{FILE}:{n}: bad double-quoted string")
        return v
    if s.startswith("'"):
        if len(s) < 2 or not s.endswith("'"):
            raise ManifestError(f"{FILE}:{n}: bad single-quoted string")
        if "'" in s[1:-1].replace("''", ""):
            raise ManifestError(f"{FILE}:{n}: a lone ' inside a single-quoted string — double it ('')")
        return s[1:-1].replace("''", "'")
    if s[:1] in ("{", "&", "*", "!", "|", ">", "%", "`") or s in ("|", ">"):
        raise ManifestError(f"{FILE}:{n}: unsupported YAML ({s[:1]!r}): use plain values, lists and mappings")
    if ": " in s or s.endswith(":"):
        raise ManifestError(f"{FILE}:{n}: a value with «: » — quote it")
    low = s.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    return s


KEY = re.compile(r"^([A-Za-z_][\w.-]*):(?:\s+(.*))?$")


def parse(text: str) -> tuple[object, dict]:
    """(data, lines): `lines` — path tuple → line number, for messages."""
    rows = []
    for n, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw[:len(raw) - len(raw.lstrip())]:
            raise ManifestError(f"{FILE}:{n}: a tab in the indentation — use spaces")
        body = _strip_comment(raw)
        if body.strip():
            rows.append([n, len(body) - len(body.lstrip()), body.strip()])
    lines: dict = {}
    if not rows:
        return {}, lines
    val, i = _block(rows, 0, rows[0][1], (), lines)
    if i < len(rows):
        raise ManifestError(f"{FILE}:{rows[i][0]}: unexpected indentation")
    return val, lines


def _block(rows, i, indent, path, lines):
    if rows[i][2] == "-" or rows[i][2].startswith("- "):
        return _list(rows, i, indent, path, lines)
    return _map(rows, i, indent, path, lines)


def _map(rows, i, indent, path, lines):
    out = {}
    while i < len(rows) and rows[i][1] == indent:
        n, _, t = rows[i]
        if t.startswith("- "):
            raise ManifestError(f"{FILE}:{n}: a list item where a key is expected")
        m = KEY.match(t)
        if not m:
            raise ManifestError(f"{FILE}:{n}: expected «key: value»")
        k, v = m.group(1), m.group(2)
        if k in out:
            raise ManifestError(f"{FILE}:{n}: key {k} repeated")
        lines[path + (k,)] = n
        i += 1
        if v not in (None, ""):
            out[k] = _scalar(v, n)
        elif i < len(rows) and (rows[i][1] > indent or (rows[i][1] == indent and rows[i][2].startswith("- "))):
            out[k], i = _block(rows, i, rows[i][1], path + (k,), lines)
        else:
            out[k] = None
    if i < len(rows) and rows[i][1] > indent:
        raise ManifestError(f"{FILE}:{rows[i][0]}: unexpected indentation")
    return out, i


def _list(rows, i, indent, path, lines):
    out = []
    while i < len(rows) and rows[i][1] == indent and (rows[i][2] == "-" or rows[i][2].startswith("- ")):
        n, _, t = rows[i]
        lines[path + (len(out),)] = n
        rest = t[1:].strip()
        if not rest:
            i += 1
            if i < len(rows) and rows[i][1] > indent:
                v, i = _block(rows, i, rows[i][1], path + (len(out),), lines)
            else:
                v = None
            out.append(v)
        elif KEY.match(rest):
            sub = indent + 2
            rows[i] = [n, sub, rest]  # the item's first key, then its keys at indent + 2
            v, i = _map(rows, i, sub, path + (len(out),), lines)
            out.append(v)
        else:
            out.append(_scalar(rest, n))
            i += 1
    return out, i


def _plain(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, list):
        return "[" + ", ".join(_plain(x) for x in v) + "]"
    s = str(v)
    risky = (not s or s != s.strip() or s.lower() in ("true", "false", "null", "~") or re.fullmatch(r"-?\d+", s)
             or ": " in s or " #" in s or s.endswith((":", "]")) or s[0] in "-?[]{},&*!|>'\"%@`#")
    return json.dumps(s, ensure_ascii=False) if risky else s


def dump(data, indent: int = 0) -> str:
    pad, out = " " * indent, []
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, dict) and v:
                out.append(f"{pad}{k}:")
                out.append(dump(v, indent + 2))
            elif isinstance(v, list) and any(isinstance(x, dict) for x in v):
                out.append(f"{pad}{k}:")
                out.append(dump(v, indent + 2))
            elif isinstance(v, list) and k not in ("stack", "front"):
                out.append(f"{pad}{k}:")
                out += [f"{pad}  - {_plain(x)}" for x in v]
            else:
                out.append(f"{pad}{k}: {_plain(v)}")
    elif isinstance(data, list):
        for x in data:
            if isinstance(x, dict) and x:
                first, *rest = dump(x, indent + 2).split("\n")
                out.append(f"{pad}- {first.lstrip()}")
                out += rest
            else:
                out.append(f"{pad}- {_plain(x)}")
    return "\n".join(out)


# ---- the manifest

def repo_id(repo: str) -> str:
    name = re.sub(r"\.git$", "", str(repo).rstrip("/").replace(":", "/").rsplit("/", 1)[-1])
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "repo"


def repos(data: dict) -> list[dict]:
    """Repositories with defaults: {repo, ref, id, …} each."""
    out = []
    for r in data.get("repos") or []:
        item = {"repo": r} if isinstance(r, str) else dict(r) if isinstance(r, dict) else {"repo": ""}
        item.setdefault("ref", data.get("ref") or DEFAULT_REF)
        item.setdefault("id", repo_id(item.get("repo") or ""))
        out.append(item)
    return out


def load(ws: Path) -> tuple[dict, dict]:
    p = ws / FILE
    if not p.is_file():
        raise ManifestError(f"{p}: no manifest — manifest.py init {ws}")
    data, lines = parse(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ManifestError(f"{FILE}:1: the manifest is a mapping of keys")
    return data, lines


def save(ws: Path, data: dict) -> None:
    order = {k: i for i, k in enumerate(TOP)}
    data = dict(sorted(data.items(), key=lambda kv: order.get(kv[0], len(TOP))))
    (ws / FILE).write_text(dump(data) + "\n", encoding="utf-8")


def local_path(ws: Path, repo: str) -> Path | None:
    """A repository given as a folder (not a URL): its path, else None."""
    if re.match(r"^[\w.+-]+://", repo) or re.match(r"^[\w.-]+@[\w.-]+:", repo):
        return None
    p = Path(repo).expanduser()
    return p if p.is_absolute() else (ws / p).resolve()


def norm_url(url: str) -> str:
    """A git URL to compare: no scheme, user, port, `.git` or case — `host/path`."""
    u = re.sub(r"^[\w.+-]+://", "", url.strip().lower())
    u = re.sub(r"^[^@/]+@", "", u)
    u = re.sub(r"^([^/:]+):(\d+/)?", r"\1/", u)
    return u.removesuffix("/").removesuffix(".git")


def local_copies(folder: Path, urls: list[str]) -> dict:
    """{url: a folder under `folder` (two levels deep) whose `origin` is that repository} — the local copies to clone
    from (`audit.py pin` — `--reference`, the server stays the source)."""
    want = {norm_url(u): u for u in urls if local_path(Path("."), u) is None}
    out: dict = {}
    for d in sorted([*folder.glob("*/.git"), *folder.glob("*/*/.git")]):
        r = subprocess.run(["git", "-C", str(d.parent), "config", "--get", "remote.origin.url"], capture_output=True,
                           text=True, check=False)
        u = want.get(norm_url(r.stdout)) if r.returncode == 0 else None
        if u and u not in out:
            out[u] = str(d.parent)
    return out


def module_names() -> dict:
    return _lib().manifests()


def check(ws: Path) -> tuple[list[str], list[str]]:
    """(errors, warnings) — `system.yaml:N: what`."""
    try:
        data, lines = load(ws)
    except ManifestError as e:
        return [str(e)], []
    errs, warns = [], []

    def at(*path) -> str:
        while path and path not in lines:
            path = path[:-1]
        return f"{FILE}:{lines.get(path, 1)}"

    for k in data:
        if k not in TOP:
            errs.append(f"{at(k)}: unknown key {k} (keys: {', '.join(TOP)})")
    if not isinstance(data.get("system"), str) or not data.get("system"):
        errs.append(f"{at('system')}: system — the system's name is required")
    if not isinstance(data.get("repos"), list) or not data.get("repos"):
        errs.append(f"{at('repos')}: repos — at least one repository is required")
    if "ref" in data and not isinstance(data["ref"], str):
        errs.append(f"{at('ref')}: ref — a branch or tag name")
    allm, ids = None, []
    for i, (raw, r) in enumerate(zip(data.get("repos") or [], repos(data))):
        if isinstance(raw, dict):
            for k in raw:
                if k not in REPO_KEYS:
                    errs.append(f"{at('repos', i, k)}: unknown repository key {k} (keys: {', '.join(REPO_KEYS)})")
        elif not isinstance(raw, str):
            errs.append(f"{at('repos', i)}: a repository — a link, a path or a mapping with repo")
            continue
        if not r.get("repo") or not isinstance(r["repo"], str):
            errs.append(f"{at('repos', i)}: repo — a link or a path is required")
            continue
        if not isinstance(r["id"], str) or not ID_RE.match(r["id"]):
            errs.append(f"{at('repos', i, 'id')}: id {r['id']!r} — lowercase letters, digits and hyphens")
        elif r["id"] in RESERVED:
            errs.append(f"{at('repos', i)}: id {r['id']} — a folder of the run ({', '.join(RESERVED)}): set another id")
        elif r["id"] in ids:
            errs.append(f"{at('repos', i)}: id {r['id']} repeated — set id for one of them")
        ids.append(r["id"])
        if not isinstance(r["ref"], str) or not r["ref"]:
            errs.append(f"{at('repos', i, 'ref')}: ref — a branch or tag name")
        if r.get("role") is not None and r["role"] not in ROLES:
            errs.append(f"{at('repos', i, 'role')}: role {r['role']!r} — one of {', '.join(ROLES)}")
        if r.get("zone") is not None and r["zone"] not in ZONES:
            errs.append(f"{at('repos', i, 'zone')}: zone {r['zone']!r} — one of {', '.join(ZONES)}")
        fr = r.get("front")
        if fr is not None and fr != "none" and (not isinstance(fr, (list, str)) or not fr
                                                or any(x not in FRONTS for x in (fr if isinstance(fr, list) else [fr]))):
            errs.append(f"{at('repos', i, 'front')}: front {fr!r} — a list of {', '.join(FRONTS)}, or none")
        if r.get("stack") is not None:
            allm = allm if allm is not None else module_names()
            st = r["stack"] if isinstance(r["stack"], list) else [r["stack"]]
            for s in st:
                if s != "none" and (s not in allm or allm[s].get("kind") != "stack"):
                    errs.append(f"{at('repos', i, 'stack')}: stack {s!r} — no such stack module (or none)")
        if r.get("local") is not None:
            lc = Path(str(r["local"])).expanduser()
            if not (lc / ".git").exists():
                errs.append(f"{at('repos', i, 'local')}: local {r['local']} — not a git repository")
        lp = local_path(ws, r["repo"])
        if lp is not None:
            if not (lp / ".git").exists():
                errs.append(f"{at('repos', i)}: {r['repo']} — not a git repository")
            else:
                warns.append(f"{at('repos', i)}: {r['id']} is a local path — read as its branch is locally, not fresh from "
                             "the server (core/principles.md#checked-state); give the link for a fresh ref")
    for i, ln in enumerate(data.get("links") or []):
        if not isinstance(ln, dict) or set(ln) != {"from", "var", "to"}:
            errs.append(f"{at('links', i)}: a link — {{from, var, to}}")
            continue
        if ln["from"] not in ids:
            errs.append(f"{at('links', i, 'from')}: from {ln['from']!r} — not a repository id")
        if ln["to"] not in ids and ln["to"] != "external":
            errs.append(f"{at('links', i, 'to')}: to {ln['to']!r} — a repository id or external")
        if not re.fullmatch(LINK_VAR, str(ln["var"])):
            errs.append(f"{at('links', i, 'var')}: var {ln['var']!r} — an env variable name or the caller's file path")
    if data.get("stand") is not None and not re.match(r"^https?://\S+$", str(data["stand"])):
        errs.append(f"{at('stand')}: stand — the URL of a test stand (http:// or https://)")
    inv = []
    for i, x in enumerate(data.get("invariants") or []):
        if not isinstance(x, dict) or set(x) != {"id", "text"} or not x.get("text"):
            errs.append(f"{at('invariants', i)}: an invariant — {{id, text}}")
        elif x["id"] in inv:
            errs.append(f"{at('invariants', i)}: invariant {x['id']} repeated")
        else:
            inv.append(x["id"])
    if "tracker" in data and not isinstance(data["tracker"], str):
        errs.append(f"{at('tracker')}: tracker — a tracker module name or none")
    if "max_agents" in data and (not isinstance(data["max_agents"], int) or isinstance(data["max_agents"], bool)
                                 or data["max_agents"] < 1):
        errs.append(f"{at('max_agents')}: max_agents — a positive number")
    rec = data.get("recipients")
    if rec is not None and (not isinstance(rec, list) or not all(isinstance(x, str) and x for x in rec)):
        errs.append(f"{at('recipients')}: recipients — a list of names or roles")
    e, w = check_decisions(ws, data, at)
    errs, warns = errs + e, warns + w
    warns += org_hint(ws, data)
    return errs, warns


def paths_of(v) -> list:
    """`decisions` — a path or a list of them."""
    return [v] if isinstance(v, str) else list(v) if isinstance(v, list) else []


def system_decisions(ws: Path, data: dict) -> list[Path]:
    """The system-wide decision paths, resolved (absolute, or from the workspace; symlinks followed)."""
    out = []
    for x in paths_of(data.get("decisions")):
        p = Path(str(x)).expanduser()
        out.append((p if p.is_absolute() else ws / p).resolve())
    return out


_DEC = None


def decisions_lib():
    """`modules/audit/decisions.py` under its own name."""
    global _DEC
    if _DEC is None:
        spec = importlib.util.spec_from_file_location("audit_decisions", Path(__file__).resolve().parent / "decisions.py")
        _DEC = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_DEC)
    return _DEC


def check_decisions(ws: Path, data: dict, at) -> tuple[list[str], list[str]]:
    """The decision paths (`system-audit.md#decisions`): read-only sources of the project's decisions; nothing else
    outside the workspace becomes readable."""
    dec = decisions_lib()
    DOC_EXT, SECRET_NAME = dec.DOC_EXT, dec.SECRET_NAME  # noqa: N806
    home, wsr = Path.home().resolve(), ws.resolve()
    errs, warns = [], []
    v = data.get("decisions")
    if v is not None and (not paths_of(v) or not all(isinstance(x, str) and x for x in paths_of(v))):
        errs.append(f"{at('decisions')}: decisions — a list of folders or documents")
    for i, (x, p) in enumerate(zip(paths_of(v), system_decisions(ws, data))):
        if not isinstance(x, str):
            continue
        if SECRET_NAME.search(p.name):
            errs.append(f"{at('decisions', i)}: decisions {x} — a secrets file name: never a decision source")
        elif not p.exists():
            errs.append(f"{at('decisions', i)}: decisions {x} — not found")
        elif p == Path(p.anchor) or p == home or p in home.parents:
            errs.append(f"{at('decisions', i)}: decisions {x} — the file system root or the home folder: list the "
                        "decision folder itself")
        elif wsr in (p, *p.parents) or p in wsr.parents:
            errs.append(f"{at('decisions', i)}: decisions {x} — the workspace, a folder around it or inside it (a clone "
                        "too): a folder outside it; a repository's decisions — its `decisions` key")
        else:
            files, whole = dec.doc_walk(p)
            if not files:
                warns.append(f"{at('decisions', i)}: decisions {x} — no document files ({', '.join(DOC_EXT)})")
            elif not whole:
                warns.append(f"{at('decisions', i)}: decisions {x} — over {dec.MAX_FILES} documents: only the first "
                             f"{dec.MAX_FILES} are read; list the decision folder itself")
    for i, raw in enumerate(data.get("repos") or []):
        rv = raw.get("decisions") if isinstance(raw, dict) else None
        if rv is None:
            continue
        if not paths_of(rv) or not all(isinstance(x, str) and x for x in paths_of(rv)):
            errs.append(f"{at('repos', i, 'decisions')}: decisions — a list of paths in the repository")
            continue
        for x in paths_of(rv):
            parts = Path(x).parts
            if Path(x).is_absolute() or x.startswith("~") or ".." in parts:
                errs.append(f"{at('repos', i, 'decisions')}: decisions {x} — a path inside the repository, from its root")
            elif SECRET_NAME.search(Path(x).name):
                errs.append(f"{at('repos', i, 'decisions')}: decisions {x} — a secrets file name: never a decision source")
    return errs, warns


def org_hint(ws: Path, data: dict) -> list[str]:
    """No organization module in the workspace while a component's stack chain checks tags no installed catalog has (an
    organization's tags: the stack cannot require that module, it comes only from the project list, `core/modules.md`) —
    a warning: ask the user to connect it (an organization module present in this copy — named)."""
    if org_of(ws):
        return []
    allm = module_names()
    stacks = {s for r in data.get("repos") or [] if isinstance(r, dict)
              for s in (r.get("stack") if isinstance(r.get("stack"), list) else [r.get("stack")]) if s in allm}
    chain, todo = set(), list(stacks)
    while todo:
        m = todo.pop()
        if m not in chain and m in allm:
            chain.add(m)
            todo += allm[m].get("requires") or []
    used = set()
    for m in chain:
        for f in (DF / "modules" / m / "lint").glob("*.json"):
            used |= set(re.findall(r'"tag":\s*"([\w-]+)"', f.read_text(encoding="utf-8", errors="replace")))
    orgs = {n for n, m in allm.items() if m.get("kind") == "org"}
    sys.path.insert(0, str(DF / "tools" / "findings"))
    from catalog import tag_levels  # noqa: PLC0415 — catalog tags of this copy
    known = set(tag_levels(DF))
    org_tags = {t for n in orgs for t in re.findall(r"^\| `([\w-]+)` \|", (DF / "modules" / n / "review-tags.md").read_text(
        encoding="utf-8"), re.M)} if orgs else set()
    missing = sorted(t for t in used if t not in known or t in org_tags)
    if not missing:
        return []
    have = ", ".join(sorted(orgs)) or "none in this copy — install.sh --org <name> <workspace>"
    return [f"organization module: none in the workspace, and the components' stacks check tags no installed catalog "
            f"has ({', '.join(missing)}) — ask the user to connect the organization module ({have}); in the list: "
            f"python3 {{DF}}/tools/modules/slots.py --project {ws} --write --org <name>"]


# ---- detection

_LIB = None


def _lib():
    """`tools/modules/manifest.py` under its own name (this file is also `manifest.py`)."""
    global _LIB
    if _LIB is None:
        sys.path.insert(0, str(DF / "tools" / "modules"))
        spec = importlib.util.spec_from_file_location("jdi_modules_manifest", DF / "tools" / "modules" / "manifest.py")
        _LIB = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LIB)
    return _LIB


def source_of(ws: Path, r: dict) -> Path | None:
    """Where to read a repository: the audit's clone, else its local path; None — not cloned yet."""
    clone = ws / "repos" / r["id"]
    if (clone / ".git").exists():
        return clone
    lp = local_path(ws, r["repo"])
    return lp if lp is not None and lp.is_dir() else None


def detect(path: Path | None) -> dict:
    """{stack: [most specific stack modules], chain: [stack modules, general first], role, zone, why}. By detection only:
    a component's committed module list (`.jdi/modules.json` or an old place) is untrusted input — never read here, so
    it neither replaces the stack or role nor adds the repository's own modules, and no «move it» hint is printed."""
    if path is None:
        return {"stack": [], "chain": [], "role": None, "zone": None, "why": "not cloned yet — audit.py pin",
                "front": [], "front_why": []}
    lib, allm = _lib(), module_names()
    names = [n for n, m in allm.items() if lib.detected(m, path) or m.get("default")]
    stacks = [n for n in names if allm.get(n, {}).get("kind") == "stack"]
    chains = {}
    for s in stacks:
        try:
            chains[s] = lib.chain(s, allm)
        except ValueError:
            chains[s] = [s]
    top = [s for s in stacks if not any(s in chains[o][:-1] for o in stacks if o != s)]
    role, why = None, ""
    for s in top:
        for m in chains[s]:
            if allm.get(m, {}).get("kind") == "direction" and m in ROLE_OF:
                role, why = ROLE_OF[m], f"stack {s} → {m}"
                break
        if role:
            break
    if not role:
        role, why = by_files(path)
    full = []
    for s in top:
        full += [m for m in chains[s] if allm.get(m, {}).get("kind") == "stack" and m not in full]
    front, front_why = detect_front(path)
    return {"stack": top, "chain": full, "role": role, "zone": ZONE_OF.get(role), "why": why, "front": front,
            "front_why": front_why}


FRONT_SIGNS = (  # (measure, a sign in a deploy file): Kubernetes and Helm YAML, Istio, Linkerd, Gateway API, Kong, Traefik, nginx
    ("ingress", re.compile(r"(?m)^\s*kind:\s*[\"']?(Ingress|IngressRoute)\b")),
    ("network-policy", re.compile(r"(?m)^\s*kind:\s*[\"']?(Cilium)?(Clusterwide)?NetworkPolicy\b")),
    ("mesh", re.compile(r"(?m)^\s*kind:\s*[\"']?(VirtualService|DestinationRule|PeerAuthentication|AuthorizationPolicy|"
                        r"ServerAuthorization|ServiceProfile)\b|linkerd\.io/inject|istio-injection|sidecar\.istio\.io")),
    ("gateway", re.compile(r"(?m)^\s*kind:\s*[\"']?(Gateway|HTTPRoute|GRPCRoute|KongPlugin|KongIngress|KongConsumer)\b"
                           r"|^_format_version:")),
    ("rate-limit", re.compile(r"nginx\.ingress\.kubernetes\.io/limit-(rps|rpm|connections)|\blimit_req(_zone)?\s"
                              r"|\blocal_ratelimit\b")),
    ("waf", re.compile(r"(?i)modsecurity|enable-owasp-core-rules|\bcoraza\b")),
    ("tls", re.compile(r"cert-manager\.io/(cluster-)?issuer|^\s*ssl_certificate\s", re.M)),
)
FRONT_GENERIC = (  # words an app config has too (a DB client's `tls:`, an in-app limiter): only in a manifest or proxy config
    ("rate-limit", re.compile(r"\brate-limiting\b|\brateLimit:")),
    ("waf", re.compile(r"\bwaf\b\s*:")),
    ("tls", re.compile(r"(?m)^\s+tls:\s*$")),
)
FRONT_K8S = (re.compile(r"(?m)^\s*apiVersion:"), re.compile(r"(?m)^\s*-?\s*kind:"))  # a Kubernetes/Helm manifest — both
FRONT_PROXY = re.compile(r"(?m)^_format_version:|^\s*(server|http|upstream)\s*\{|^\s*(frontend|backend|listen)\s+\S"
                         r"|^\s*entryPoints:|^\s*routers:")  # Kong, nginx, HAProxy, Traefik
FRONT_OFF = re.compile(r"(?im)^.*\b(waf|modsecurity|owasp)[\w-]*\b[\"']?[ \t]*[:= \t][ \t]*[\"']?(false|off|no|disabled)\b.*$"
                       r"|^([ \t]*)waf:[ \t]*\n\3[ \t]+enabled:[ \t]*[\"']?false\b.*$")  # a measure switched off — not a measure
FRONT_FILES = re.compile(r"(?i).*\.(ya?ml|conf|tpl)$|Caddyfile$|haproxy\.cfg$")
FRONT_SKIP = ("vendor", "node_modules", ".git", "test", "tests", "testdata", "fixtures", "docs")
FRONT_MAX_FILES, FRONT_MAX_BYTES = 400, 256_000


def detect_front(path: Path) -> tuple[list, list]:
    """(measures of FRONTS found, files they were found in) — a bounded walk of a clone's deploy files (`FRONT_FILES`, not
    `FRONT_SKIP`, up to FRONT_MAX_FILES files of up to FRONT_MAX_BYTES each; more — the last file entry says so);
    FRONT_GENERIC signs — only in a manifest or proxy config (`FRONT_K8S`, `FRONT_PROXY`), a switched-off measure (`FRONT_OFF`) —
    not counted; a guess for the user to confirm, never a fact."""
    found, files, seen = {}, [], 0
    for root, dirs, names in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d not in FRONT_SKIP and not d.startswith("."))
        for n in sorted(names):
            p = Path(root) / n
            if not FRONT_FILES.match(n) or p.is_symlink():
                continue
            seen += 1
            if seen > FRONT_MAX_FILES:
                break
            try:
                if p.stat().st_size > FRONT_MAX_BYTES:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            text = FRONT_OFF.sub("", text)
            infra = (n in ("Caddyfile", "haproxy.cfg") or all(rx.search(text) for rx in FRONT_K8S)
                     or bool(FRONT_PROXY.search(text)))
            hit = [m for m, rx in [*FRONT_SIGNS, *(FRONT_GENERIC if infra else ())] if rx.search(text)]
            if hit:
                files.append(p.relative_to(path).as_posix())
                for m in hit:
                    found.setdefault(m, True)
        if seen > FRONT_MAX_FILES:
            files.append(f"… not all read: {FRONT_MAX_FILES} files")
            break
    return [m for m in FRONTS if m in found], files


def by_files(path: Path) -> tuple[str, str]:
    def has(*names):
        return next((n for n in names if list(path.glob(n))), None)
    f = has("pubspec.yaml", "android/build.gradle*", "ios/*.xcodeproj", "*.xcodeproj")
    if f:
        return "mobile", f"files {f}"
    f = has("package.json")
    if f:
        return "frontend", "files package.json"
    f = has("nginx*.conf", "nginx/*.conf", "conf.d/*.conf", "Caddyfile", "traefik*.y*ml", "envoy*.y*ml", "kong*.y*ml",
            "haproxy.cfg")
    if f:
        return "edge", f"files {f}"
    f = has("Dockerfile", "docker-compose*.y*ml", "*.tf", "ansible.cfg", "playbook*.y*ml", "k8s", "helm", "Chart.yaml")
    if f:
        return "infra", f"files {f}"
    return "unknown", "no stack module and no known files"


def tracker_of(ws: Path) -> str:
    try:
        lib = _lib()
        allm = module_names()
        names, _ = lib.project_modules(ws, allm)
    except (OSError, ValueError):
        return "none"
    return next((n for n in names if allm.get(n, {}).get("kind") == "tracker"), "none")


def org_of(ws: Path) -> str | None:
    """The workspace's organization module (its `.jdi/modules.json`): the company rules apply to every component."""
    try:
        allm = module_names()
        names, _ = _lib().project_modules(ws, allm)
    except (OSError, ValueError):
        return None
    return next((n for n in names if allm.get(n, {}).get("kind") == "org"), None)


def added_modules(ws: Path, r: dict) -> list[str]:
    """Modules a component's slot table gets beyond detection: the direction of its role (confirmed in the manifest,
    else detected — a component without a stack module still gets its direction's checklist; `edge` — the delivery
    direction, ROLE_AS), for a client role (CLIENT_ROLES) — the design modules (kind `design`; a surface one (slot `design.surface`)
    — by `recommends` of the direction's chain (`design-web` by frontend) or by its `suggest` file in the component root
    (`design-mobile` by pubspec.yaml)) and the screen check (slot `ui.look`), and the
    workspace's organization module."""
    src = source_of(ws, r)
    role = r.get("role") or detect(src)["role"]
    direction = next((d for d, x in ROLE_OF.items() if x == ROLE_AS.get(role, role)), None)
    ui = []
    if role in CLIENT_ROLES:
        allm = module_names()
        rec = {r for d in ([direction] if direction in allm else []) for c in _lib().chain(d, allm)
               for r in allm[c].get("recommends", [])}
        ui = sorted(n for n, m in allm.items() if m.get("kind") == "design" and (
            "design.surface" not in (m.get("slots") or {}) or n in rec or src is not None and m.get("suggest")
            and _lib().suggested(m, src)) or "ui.look" in (m.get("slots") or {}))
    org = org_of(ws)
    return [m for m in (direction, *ui, org) if m]


def run_order(p: Path) -> tuple:
    """`system-audit-<date>[-N]` in run order: the date, then N (the first of the day — 1)."""
    m = re.fullmatch(re.escape(RUN_PREFIX) + r"(\d{4}-\d{2}-\d{2})(?:-(\d+))?", p.name)
    return (m.group(1), int(m.group(2) or 1)) if m else (p.name, 0)


def runs(ws: Path) -> list[Path]:
    """The runs `system-audit-<date>[-N]`; another folder of that prefix (a copy `…bak-…`) — not a run."""
    return sorted((p for p in (ws / "docs" / "tasks").glob(RUN_PREFIX + "*")
                   if p.is_dir() and run_order(p)[1]), key=run_order)


def latest_run(ws: Path) -> Path | None:
    found = runs(ws)
    return found[-1] if found else None


def system_map(ws: Path) -> dict | None:
    run = latest_run(ws)
    p = run / "map" / "system.json" if run else None
    if not p or not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None


# ---- commands

def ask(prompt: str, default: str = "") -> str:
    try:
        v = input(f"? {prompt}" + (f" [{default}]" if default else "") + ": ").strip()
    except EOFError:
        return default
    return v or default


def wizard(ws: Path, a) -> dict:
    print(f"System audit manifest: {ws / FILE}. Only the repositories are asked; the rest is detected and shown to confirm.")
    system = a.system or ask("System name", ws.resolve().name)
    ref = a.ref or ask("Default branch or tag to audit (what runs in production)", DEFAULT_REF)
    items = list(a.repo or [])
    if not items:
        print("Repositories — a git link or a local path, one per line; an empty line ends. «<link> <branch>» — another branch.")
        while True:
            v = ask(f"Repository {len(items) + 1}")
            if not v:
                break
            items.append(v)
    out = [repo_item(x, ref) for x in items]
    links = [(x if isinstance(x, str) else x["repo"]) for x in out]
    if any(local_path(ws, u) is None for u in links):
        folder = a.local_dir or ask("A folder with your local copies of these repositories — cloned from them, the "
                                    "server stays the source (empty — none)")
        if folder:
            return {"system": system, "ref": ref, "repos": with_local(out, Path(folder).expanduser())}
    return {"system": system, "ref": ref, "repos": out}


def with_local(items: list, folder: Path) -> list:
    """The repository items with `local` — a copy under `folder` whose origin is the link (`local_copies`)."""
    found = local_copies(folder, [x if isinstance(x, str) else x["repo"] for x in items])
    out = []
    for x in items:
        item = {"repo": x} if isinstance(x, str) else dict(x)
        if item["repo"] in found:
            item["local"] = found[item["repo"]]
        out.append(item["repo"] if set(item) == {"repo"} else item)
    print(f"local copies: {len(found)} of {len(items)} found in {folder}")
    return out


def repo_item(text: str, ref: str):
    parts = text.split()
    return {"repo": parts[0], "ref": parts[1]} if len(parts) > 1 and parts[1] != ref else parts[0]


def cmd_init(ws: Path, a) -> int:
    if (ws / FILE).exists():
        print(f"{ws / FILE} exists — edit it: manifest.py add-repo|edit {ws}", file=sys.stderr)
        return 1
    ws.mkdir(parents=True, exist_ok=True)
    interactive = not (a.system or a.repo) and sys.stdin.isatty()
    if interactive:
        data = wizard(ws, a)
    else:
        data = {"system": a.system or ws.resolve().name, "ref": a.ref or DEFAULT_REF,
                "repos": [repo_item(x, a.ref or DEFAULT_REF) for x in (a.repo or [])]}
        if a.local_dir:
            data["repos"] = with_local(data["repos"], Path(a.local_dir).expanduser())
    save(ws, data)
    errs, warns = check(ws)
    print(f"written {ws / FILE}: {len(data['repos'])} repositories")
    for m in errs + warns:
        print(m)
    print(f"next: python3 {DF}/modules/audit/audit.py pin {ws}, then manifest.py show {ws}")
    return 1 if errs else 0


def cmd_add(ws: Path, a) -> int:
    data, _ = load(ws)
    item = {"repo": a.target}
    if a.ref:
        item["ref"] = a.ref
    if a.id:
        item["id"] = a.id
    new_id = a.id or repo_id(a.target)
    if new_id in [r["id"] for r in repos(data)]:
        print(f"id {new_id} exists — give --id", file=sys.stderr)
        return 1
    data.setdefault("repos", []).append(item if len(item) > 1 else a.target)
    save(ws, data)
    print(f"added {new_id}")
    return report_check(ws)


def find_repo(data: dict, rid: str) -> int:
    for i, r in enumerate(repos(data)):
        if r["id"] == rid:
            return i
    raise ManifestError(f"no repository {rid} (ids: {', '.join(r['id'] for r in repos(data))})")


def set_repo_key(data: dict, i: int, key: str, value) -> None:
    raw = data["repos"][i]
    item = {"repo": raw} if isinstance(raw, str) else raw
    if value is None:
        item.pop(key, None)
    else:
        item[key] = value
    data["repos"][i] = item["repo"] if set(item) == {"repo"} else item


def value_of(text: str, key: str = ""):
    """A value of KEY=VALUE: `front` — a comma list (`ingress,waf`) or `none`; `decisions` — a comma list of paths."""
    if key == "decisions" and text and not text.startswith("["):
        return [x.strip() for x in text.split(",") if x.strip()]
    if key == "front" and text not in ("", "none") and not text.startswith("["):
        return [x.strip() for x in text.split(",") if x.strip()]
    return None if text == "" else _scalar(text, 0)


def cmd_edit(ws: Path, a) -> int:
    data, _ = load(ws)
    if a.remove_repo:
        data["repos"].pop(find_repo(data, a.remove_repo))
        links = [x for x in data.pop("links", None) or [] if a.remove_repo not in (x.get("from"), x.get("to"))]
        if links:
            data["links"] = links
    for pair in a.pairs:
        if "=" not in pair:
            print(f"bad {pair!r}: KEY=VALUE", file=sys.stderr)
            return 2
        k, v = pair.split("=", 1)
        if a.repo:
            if k not in REPO_KEYS:
                print(f"unknown repository key {k} (keys: {', '.join(REPO_KEYS)})", file=sys.stderr)
                return 2
            set_repo_key(data, find_repo(data, a.repo), k, value_of(v, k))
        else:
            if k not in TOP or k in ("repos", "links", "invariants"):
                print(f"{k}: a top-level scalar key ({', '.join(x for x in TOP if x not in ('repos', 'links', 'invariants'))});"
                      " repositories — add-repo / --repo / --remove-repo, links — confirm --link", file=sys.stderr)
                return 2
            if value_of(v, k) is None:
                data.pop(k, None)
            else:
                data[k] = value_of(v, k)
    save(ws, data)
    print("saved")
    return report_check(ws)


def report_check(ws: Path) -> int:
    errs, warns = check(ws)
    for m in errs + warns:
        print(m)
    return 1 if errs else 0


def detected_all(ws: Path, data: dict) -> list[tuple[dict, dict]]:
    return [(r, detect(source_of(ws, r))) for r in repos(data)]


def cmd_show(ws: Path, a) -> int:
    data, _ = load(ws)
    out = [f"system {data.get('system')} — {ws / FILE}"]
    for r, d in detected_all(ws, data):
        out.append(f"- {r['id']}: {r['repo']} @ {r['ref']}")
        for key, val in (("stack", d["stack"] or ["none"]), ("role", d["role"]), ("zone", d["zone"])):
            if r.get(key) is not None:
                shown = ", ".join(r[key]) if isinstance(r[key], list) else r[key]
                out.append(f"    {key}: {shown} (confirmed)")
            elif val:
                shown = ", ".join(val) if isinstance(val, list) else val
                out.append(f"    {key}: {shown} — detected ({d['why']}) — confirm")
            else:
                out.append(f"    {key}: ? — {d['why']}")
        out.append(front_line(r, d))
    links = {(x["from"], x["var"]): x["to"] for x in data.get("links") or [] if isinstance(x, dict)}
    sm = system_map(ws)
    if sm is None:
        out.append("links: not detected yet — audit.py map")
    else:
        out.append(f"links: {len(sm.get('edges', []))} edges, {len(sm.get('unresolved', []))} unresolved, "
                   f"{len(sm.get('auth_check', []))} auth to check (map/system.json)")
        for c in sm.get("confirm", []):
            fr, var = c["key"].split(":", 1)
            if (fr, var) not in links:
                out.append(f"    {fr} {var} → {c['target']} — detected (by the variable name) — confirm "
                           f"(confirm --link {fr}:{var}=<id|external>)")
        out += [f"    shared secret: {s['env']} → {s['to']} from {', '.join(s['from'])} — a hint for shared-secret-reused"
                for s in sm.get("shared_cred", [])]
    for (fr, var), to in links.items():
        out.append(f"    {fr} {var} → {to} (confirmed)")
    out.append(f"tracker: {data['tracker']} (confirmed)" if data.get("tracker") else
               f"tracker: {tracker_of(ws)} — detected (workspace modules) — confirm")
    dec = [str(x) for x in paths_of(data.get("decisions"))] + [f"{r['id']}:{x}" for r in repos(data)
                                                               for x in paths_of(r.get("decisions"))]
    out.append(f"decisions (read-only): {', '.join(dec)}" if dec else
               "decisions: not listed — the code is not checked against the project's decisions (ADR); add: "
               f"manifest.py edit {ws} decisions=<folder> or --repo <id> decisions=<path in it>")
    out.append(f"stand: {data.get('stand') or 'none — no runs against an environment'}; invariants: "
               f"{len(data.get('invariants') or [])}; max_agents: {data.get('max_agents', MAX_AGENTS)}")
    out.append(f"confirm all: manifest.py confirm {ws} --all; correct one: confirm {ws} <id>.<key>=<value>")
    if len(out) > SHOW_LINES:
        out = out[:SHOW_LINES - 1] + [f"… +{len(out) - SHOW_LINES + 1} lines — {ws / FILE}"]
    print("\n".join(out))
    return 0


def front_text(v) -> str:
    return ", ".join(v) if isinstance(v, list) else str(v)


def front_line(r: dict, d: dict) -> str:
    if r.get("front") is not None:
        return f"    front: {front_text(r['front'])} (confirmed)"
    if d.get("front"):
        files = d["front_why"]
        cut = [x for x in files if x.startswith("…")]
        named = [x for x in files if not x.startswith("…")]
        return (f"    front: {', '.join(d['front'])} — detected ({', '.join(named[:3])}{', …' if len(named) > 3 else ''}"
                f"{'; ' + cut[0] if cut else ''}) — ask the user, confirm <id>.front=<list>|none (not by --all: it "
                "weakens findings)")
    cut = next((x for x in d.get("front_why") or [] if x.startswith("…")), "")
    return (f"    front: ? — not in this repository's deploy files{' (' + cut + ')' if cut else ''}: ask the user "
            "(approaches/process/security.md#front); confirm <id>.front=<list>|none")


def cmd_confirm(ws: Path, a) -> int:
    data, _ = load(ws)
    if not (a.all or a.pairs or a.link):
        print("nothing to confirm: --all, ID.KEY=VALUE or --link FROM:VAR=TO", file=sys.stderr)
        return 2
    n = 0
    if a.all:
        for i, (r, d) in enumerate(detected_all(ws, data)):
            for key, val in (("stack", d["stack"] or (["none"] if d["role"] else [])), ("role", d["role"]),
                             ("zone", d["zone"])):
                if r.get(key) is None and val:
                    set_repo_key(data, i, key, val[0] if isinstance(val, list) and len(val) == 1 else val)
                    n += 1
        if not data.get("tracker"):
            data["tracker"] = tracker_of(ws)
            n += 1
        sm = system_map(ws) or {}
        have = {(x["from"], x["var"]) for x in data.get("links") or []}
        for c in sm.get("confirm", []):
            fr, var = c["key"].split(":", 1)
            if (fr, var) not in have:
                data.setdefault("links", []).append({"from": fr, "var": var, "to": c["target"]})
                n += 1
    for pair in a.pairs:
        m = re.fullmatch(r"([a-z0-9][a-z0-9-]*)\.(\w+)=(.*)", pair)
        if not m or m.group(2) not in REPO_KEYS:
            print(f"bad {pair!r}: ID.KEY=VALUE, KEY — {', '.join(REPO_KEYS)}", file=sys.stderr)
            return 2
        set_repo_key(data, find_repo(data, m.group(1)), m.group(2), value_of(m.group(3), m.group(2)))
        n += 1
    for pair in a.link:
        m = re.fullmatch(rf"([a-z0-9][a-z0-9-]*):({LINK_VAR})=([a-z0-9][a-z0-9-]*)", pair)
        if not m:
            print(f"bad {pair!r}: FROM:VAR=TO", file=sys.stderr)
            return 2
        links = [x for x in data.get("links") or [] if (x["from"], x["var"]) != (m.group(1), m.group(2))]
        data["links"] = links + [{"from": m.group(1), "var": m.group(2), "to": m.group(3)}]
        n += 1
    save(ws, data)
    print(f"confirmed: {n}")
    return report_check(ws)


def cmd_check(ws: Path, a) -> int:
    errs, warns = check(ws)
    for m in errs + warns:
        print(m)
    if not errs:
        print(f"ok: {ws / FILE}" + (f", {len(warns)} warnings" if warns else ""))
    return 1 if errs else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("ws")
    p.add_argument("--system")
    p.add_argument("--ref")
    p.add_argument("--repo", action="append")
    p.add_argument("--local-dir", help="a folder with local copies of the repositories: `local` of each found by origin")
    p = sub.add_parser("add-repo")
    p.add_argument("ws")
    p.add_argument("target")
    p.add_argument("--ref")
    p.add_argument("--id")
    p = sub.add_parser("edit")
    p.add_argument("ws")
    p.add_argument("pairs", nargs="*")
    p.add_argument("--repo")
    p.add_argument("--remove-repo")
    sub.add_parser("show").add_argument("ws")
    sub.add_parser("check").add_argument("ws")
    p = sub.add_parser("confirm")
    p.add_argument("ws")
    p.add_argument("pairs", nargs="*")
    p.add_argument("--all", action="store_true")
    p.add_argument("--link", action="append", default=[])
    a, rest = ap.parse_known_args()  # Python 3.9 stops `pairs` at an option: `edit ws --repo web ref=x`
    if rest and isinstance(getattr(a, "pairs", None), list) and all("=" in x and not x.startswith("-") for x in rest):
        a.pairs += rest
    elif rest:
        ap.error(f"unrecognized arguments: {' '.join(rest)}")
    ws = Path(a.ws)
    fn = {"init": cmd_init, "add-repo": cmd_add, "edit": cmd_edit, "show": cmd_show, "confirm": cmd_confirm,
          "check": cmd_check}[a.cmd]
    try:
        return fn(ws, a)
    except ManifestError as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
