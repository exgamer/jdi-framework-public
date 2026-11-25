#!/usr/bin/env python3
"""C4 diagrams in Mermaid from the maps — a script, not a model: what is drawn is what the code has.

  c4.py c1 <system.json> [--manifest system.yaml] [--context context.json]
                                       — context (C1), a top-down flowchart: people (the context's actors; none — one per
                                         client component), each client component (role frontend or mobile: the
                                         manifest's confirmed role, else the detection in the node's folder; a client
                                         without a map too), the other repositories as one system box, external systems
                                         (the context's; calls with target `external` or not resolved — by the address
                                         variable, the context's `vars` name them); relations — calls and the context's
                                         links, grouped by the boxes they join; a client with no relation — a dotted line
  c4.py c2 <system.json> [--manifest system.yaml] [--context context.json]
                                       — containers (C2): every repository of the manifest and the system map
                                         (`tools/map/system.py build`) in the system boundary, its stack parts and routes;
                                         externals and people as in C1; relations — calls grouped by caller and target:
                                         the first call and «+N», unconfirmed (by the variable name) — «?»; over
                                         SPLIT_BOXES boxes — two blocks: the containers with their people and links,
                                         then the external systems with the containers that call them
  c4.py c3 <project>                   — components (C3) of one repository from its project map (`tools/map/map.py`):
                                         map modules with a main-layer (domain) file, up to 30 (the rest — a count in the
                                         title), relations — the modules' `uses` between them; no such module —
                                         nothing drawn, «not built: <reason>» on stderr, exit 3
  c4.py dynamic <system.json> <scenario.json> [--context context.json]
                                       — a scenario, a numbered sequence diagram (`autonumber`), from the JSON an audit
                                         agent writes: `{"title": str, "steps": [{"from": "<repository id | outside
                                         name>", "to": "<repository id | external name>", "what": str, "call": "METHOD
                                         /path" (optional), "note": "<a short finding on this step>" (optional)}]}`;
                                         `note` — «⚠ …» over the step; a step from a repository is checked against the
                                         edges of `system.json` (the same caller and target — a repository, or the
                                         address variable of an external or unresolved call; with `call` — the same
                                         method and path by segments): no such edge — a dashed arrow «not in the map»,
                                         named on stderr; a step from outside the map into a repository is not checked;
                                         from outside to outside — not confirmed; a step to an actor of the
                                         context — not checked; to an external of the context — by its id or its
                                         `vars`; from a repository to a target known nowhere (not in the map, the
                                         context or the manifest's repositories: a barrier, a camera, a partner's
                                         hardware) — an actor, a solid arrow «external device», not an error, named on
                                         stderr «external device (known nowhere): …» (a typo shows there)
  c4.py deployment <folder> [<folder> …]
                                       — deployment: docker-compose, Kubernetes manifests and Helm charts of the folders
                                         read statically (`deploy.py`): a node per compose file, chart and namespace,
                                         its workloads (kind, replicas, images, ports, services) and ingresses (hosts),
                                         relations — `depends_on`, ingress → workload by the service; up to 30 elements;
                                         links and non-regular files — not read; a document not read (nested too
                                         deep) — «not read: …» on stderr
Every level: `--title T` — the diagram title (default — by the level, in the language); `--lang ru|en` (default ru) —
the fixed words of the diagram (kinds, «routes», «no auth», titles); names and texts of the inputs — as written.

Context (`--context`, optional; the audit's Phase 7 writes it — names and texts in the report's language):
  {"actors": [{"id": str, "name": str, "about": str}],
   "externals": [{"id": str, "name": str, "kind": str (bank, hardware, API…), "about": str, "vars": [env variables
                  of its address in the map]}],
   "links": [{"from": id, "to": id, "what": str, "channel": str, "auth": str, "verdict": "ok" | "risk" | "bad"}]}
  ids — an actor, an external or a repository; a link's label — `what`, then «channel · auth»; it replaces the map's
  label of the same pair. Verdict «bad» — red, «risk» — amber; a map edge with an authorization finding (`system.py`) —
  red with «no auth» / «no credentials». Labels are wrapped short so they do not overlap.
stdout — a ```mermaid block (flowchart for C1 and C2, sequenceDiagram for a scenario, C4Component / C4Deployment), ready
for the report or a .md file. Exit: 0; 1 — no map, system, scenario or context file; 2 — bad arguments, a scenario
without steps; 3 — drawn with steps not confirmed by the map (dynamic), not drawn: no deployment description
(deployment) or no module with a main-layer file (c3) — the line on stderr.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import textwrap
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "map"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
MAX_COMPONENTS = 30
SPLIT_BOXES = 10  # C2 with more boxes — two diagrams: inside the system, and the external systems (readable on a page)
CLIENT_ROLES = ("frontend", "mobile")
UNCONFIRMED = "not confirmed by the map"  # stderr — for the caller, not the reader
WRAP, WRAP_STEP = 28, 44  # characters per label line: a box or a relation, a scenario message or note
BAD, RISK = "#c62828", "#b45309"
TEXT = {
    "ru": {"system": "Система", "container": "Контейнер", "person": "Пользователь", "external": "Внешняя система",
           "frontend": "веб-клиент", "mobile": "мобильное приложение", "outside": "вне карты системы",
           "routes": "маршрутов: {n}", "no_map": "нет карты", "users_of": "Пользователи {id}", "uses": "использует",
           "no_auth": "без авторизации", "no_cred": "без учётных данных", "auth_unknown": "авторизация ?",
           "query": "токен в запросе", "of": "\u00a0({n}\u00a0из\u00a0{m})", "header": "заголовок", "unconfirmed": "нет в карте", "device": "внешнее устройство",
           "not_mapped": "вызовы не прочитаны", "context": "{name} — контекст", "containers": "{name} — контейнеры", "ext_part": "внешние системы",
           "components": "{name} — компоненты", "deployment": "Развёртывание", "scenario": "Сценарий",
           "more_modules": " (+{n} модулей не показано)", "more_elements": " (+{n} элементов не показано)"},
    "en": {"system": "System", "container": "Container", "person": "Person", "external": "External system",
           "frontend": "web client", "mobile": "mobile app", "outside": "outside the system map",
           "routes": "routes {n}", "no_map": "no map", "users_of": "users of {id}", "uses": "uses",
           "no_auth": "no auth", "no_cred": "no credentials", "auth_unknown": "auth ?", "query": "token in query", "of": "\u00a0({n}\u00a0of\u00a0{m})",
           "header": "header", "unconfirmed": "not in the map", "device": "external device", "not_mapped": "calls not read",
           "context": "{name} — context", "containers": "{name} — containers", "ext_part": "external systems", "components": "{name} — components",
           "deployment": "Deployment", "scenario": "Scenario", "more_modules": " (+{n} modules not shown)",
           "more_elements": " (+{n} elements not shown)"},
}
STYLE = ["classDef person fill:#1f4e8c,stroke:#173c6b,color:#fff",
         "classDef system fill:#2a6cb8,stroke:#1f4e8c,color:#fff",
         "classDef client fill:#3f7fc4,stroke:#1f4e8c,color:#fff",
         "classDef ext fill:#8a8f99,stroke:#6b7079,color:#fff"]


class Ids:
    """Mermaid ids: a prefix by kind (`c_` container, `x_` external, `a_` actor, `m_` component — no clash with keywords
    and `system`), a counter suffix when two names collapse into one (`billing-api` and `billing_api`)."""

    def __init__(self):
        self.ids, self.used = {}, set()

    def __call__(self, kind: str, name: str) -> str:
        if (kind, name) not in self.ids:
            base = kind + "_" + (re.sub(r"\W", "_", name, flags=re.ASCII) or "_")
            out, n = base, 1
            while out in self.used:
                n += 1
                out = f"{base}_{n}"
            self.used.add(out)
            self.ids[(kind, name)] = out
        return self.ids[(kind, name)]


def quote(s) -> str:
    """A text for a quoted Mermaid label or a C4 argument: no quote, no HTML, one line."""
    return str(s).replace('"', "'").replace("<", "‹").replace(">", "›").replace("\n", " ")


def wrap(s, width: int = WRAP) -> str:
    """A quoted text cut into lines of `width` characters joined by `<br/>` (a long word — kept whole); «;» — «,»:
    a statement end in a sequence diagram."""
    text = quote(s).replace(";", ",")
    return "<br/>".join(textwrap.wrap(text, width, break_long_words=False, break_on_hyphens=False)) if s else ""


def frontmatter(title: str) -> list[str]:
    return ["---", "title: " + json.dumps(quote(title), ensure_ascii=False), "---"]


# ---------- context and roles ----------

def load_context(path: str | None) -> dict | None:
    """The context file → {actors, externals, links} with only well-formed items; no file given — empty; unreadable —
    None (said on stderr)."""
    out = {"actors": [], "externals": [], "links": []}
    if not path:
        return out
    data = load_json(path, "context")
    if data is None:
        return None
    for k in out:
        out[k] = [x for x in data.get(k) or [] if isinstance(x, dict) and (x.get("id") or k == "links")]
    out["links"] = [x for x in out["links"] if x.get("from") and x.get("to")]
    return out


def slot_file(slot: str) -> Path | None:
    """The file of a file slot of whichever module of this copy fills it (`core/modules.md`, «Core reference to a
    module» — by slot, not by path), or None."""
    root = Path(__file__).resolve().parents[2]
    for mj in sorted((root / "modules").glob("*/module.json")):
        try:
            v = (json.loads(mj.read_text(encoding="utf-8")).get("slots") or {}).get(slot)
        except (OSError, ValueError):
            continue
        if isinstance(v, str) and (mj.parent / v).is_file():
            return mj.parent / v
    return None


def roles_of(system: dict, manifest: str | None) -> tuple[str, dict, list]:
    """(the system name — the manifest's `system`, else None; {repository id: role}: the manifest's confirmed role
    (the audit direction's manifest reader), else the detection in the node's folder; every repository id — the
    manifest's, then the map's); no audit module in this copy — no roles, the ids of the map."""
    import importlib.util  # noqa: PLC0415
    reader = slot_file("audit.manifest")
    if reader is None:
        return None, {}, [n["id"] for n in system.get("nodes", [])]
    spec = importlib.util.spec_from_file_location("audit_manifest", reader)
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    conf, name, ids = {}, None, []
    if manifest:
        try:
            data, _ = mf.parse(Path(manifest).read_text(encoding="utf-8"))
            listed = mf.repos(data)
            conf = {r["id"]: r.get("role") for r in listed}
            ids = [r["id"] for r in listed]
            name = str(data.get("system") or "") or None
        except (OSError, mf.ManifestError, AttributeError, KeyError, TypeError):
            conf, ids = {}, []
    ids += [n["id"] for n in system.get("nodes", []) if n["id"] not in ids]
    out = {}
    for n in system.get("nodes", []):
        role = conf.get(n["id"])
        if not role and n.get("path") and Path(n["path"]).is_dir():
            role = mf.detect(Path(n["path"]))["role"]
        if role:
            out[n["id"]] = role
    out.update({k: v for k, v in conf.items() if v and k not in out})
    return name, out, ids


# ---------- relations ----------

def short_call(c: dict) -> str:
    """«POST check-debt»: the method and the last literal segment of the path."""
    segs = [s for s in str(c.get("path", "")).split("/") if s and not s.startswith("{") and not s.startswith(":")]
    return f'{c.get("method", "")} {segs[-1] if segs else "/"}'.strip()


def auth_of(calls: list[dict], t: dict) -> tuple[str, str]:
    """(the authorization words of the map's calls, the verdict: «bad» — an authorization finding on one of them, the
    words then — of those calls and their count; every call public or without credentials — those words, not red)."""
    found = [c for c in calls if c.get("finding")]
    states = {c.get("auth") for c in found or calls}
    word = {frozenset({"open"}): t["no_auth"], frozenset({"no-cred"}): t["no_cred"]}.get(frozenset(states), "")
    if found:
        word = word or t["no_auth"] if "open" in states else word or t["no_cred"]
        part = t["of"].format(n=len(found), m=len(calls)) if len(found) < len(calls) else ""
        return word + part, "bad"
    if word:
        return word, ""
    words = []
    for c in calls:
        for cr in c.get("cred") or []:
            w = {"bearer": "Bearer", "basic": "Basic", "query": t["query"]}.get(cr.get("kind")) or cr.get("header") \
                or t["header"]
            if w not in words:
                words.append(w)
    if not words:  # nothing read on the caller's side — the target route's protection
        words = list(dict.fromkeys(r for c in calls for r in c.get("requires") or []))
    if words:
        return " / ".join(words[:2]), ""
    return (t["auth_unknown"] if "unknown" in states else ""), ""


class Rels:
    """Relations of a flowchart keyed by the boxes they join: the map's calls and the context's links."""

    def __init__(self):
        self.calls: dict = {}
        self.links: dict = {}
        self.dotted: list = []

    def call(self, src: str, dst: str, c: dict):
        if src != dst:
            self.calls.setdefault((src, dst), []).append(c)

    def link(self, src: str, dst: str, x: dict):
        if src != dst:
            self.links.setdefault((src, dst), []).append(x)

    def lines(self, t: dict) -> list[str]:
        out, styles = [], []
        for pair in sorted({*self.calls, *self.links}):
            calls, links = self.calls.get(pair, []), self.links.get(pair, [])
            if links:
                whats = list(dict.fromkeys(str(x.get("what")) for x in links if x.get("what")))
                what = ", ".join(whats[:2]) + (f" +{len(whats) - 2}" if len(whats) > 2 else "")
                channels = dict.fromkeys(str(x["channel"]) for x in links if x.get("channel"))
                auths = list(dict.fromkeys(str(x["auth"]) for x in links if x.get("auth")))
                how = " · ".join([*channels, " / ".join(auths[:2])] if auths else [*channels])
                verdicts = {str(x.get("verdict") or "").lower() for x in links}
                verdict = "bad" if "bad" in verdicts else "risk" if "risk" in verdicts else ""
            else:
                more = f" +{len(calls) - 1}" if len(calls) > 1 else ""
                mark = "?" if any(c.get("how") in ("name", "routes", "unresolved") for c in calls) else ""
                what = short_call(calls[0]) + more + mark
                auth, verdict = auth_of(calls, t)
                how = "HTTP" + (f" · {auth}" if auth else "")
            label = "<br/>".join(x for x in (wrap(what), wrap(how)) if x)
            out.append(f'  {pair[0]} -->|"{label}"| {pair[1]}' if label else f"  {pair[0]} --> {pair[1]}")
            if verdict:
                color = BAD if verdict == "bad" else RISK
                styles.append(f"  linkStyle {len(out) - 1} stroke:{color},stroke-width:2.5px,color:{color}")
        for src, dst in self.dotted:
            out.append(f'  {src} -.->|"{wrap(t["not_mapped"])}"| {dst}')
        return out + styles


def box(nid: str, name: str, kind: str, about: str = "", cls: str = "system", shape: str = "rect") -> str:
    text = f"<b>{quote(name)}</b><br/><i>[{quote(kind)}]</i>" + (f"<br/>{wrap(about)}" if about else "")
    return f'  {nid}(["{text}"]):::{cls}' if shape == "person" else f'  {nid}["{text}"]:::{cls}'


def outside(system: dict, ctx: dict, ident: Ids, t: dict) -> tuple[list[str], dict, callable]:
    """(the lines of actors and externals, {context id: Mermaid id}, a function: an address variable → Mermaid id —
    the external that names it in `vars`, else a box of the variable added to the lines)."""
    lines, ids, by_var = [], {}, {}
    for a in ctx["actors"]:
        ids[str(a["id"])] = ident("a", str(a["id"]))
        lines.append(box(ids[str(a["id"])], a.get("name") or a["id"], t["person"], a.get("about", ""), "person", "person"))
    for x in ctx["externals"]:
        ids[str(x["id"])] = ident("x", str(x["id"]))
        kind = t["external"] + (f': {x["kind"]}' if x.get("kind") else "")
        lines.append(box(ids[str(x["id"])], x.get("name") or x["id"], kind, x.get("about", ""), "ext"))
        for v in x.get("vars") or []:
            by_var[str(v)] = ids[str(x["id"])]

    def var_box(var: str) -> str:
        if var not in by_var:
            by_var[var] = ident("x", var)
            lines.append(box(by_var[var], var, t["external"], t["outside"], "ext"))
        return by_var[var]
    return lines, ids, var_box


def map_calls(system: dict, rels: Rels, src_of, dst_of, var_box):
    """The map's edges and unresolved calls with a variable → `rels` by the boxes of their ends."""
    for e in system.get("edges", []):
        dst = var_box(e["base"]) if e["to"] == "external" else dst_of(e["to"])
        rels.call(src_of(e["from"]), dst, e)
    for u in system.get("unresolved", []):
        if u.get("base"):
            rels.call(src_of(u["from"]), var_box(u["base"]), {**u, "how": "unresolved"})


def defaults(system: dict, name, roles, ids, ctx, t) -> tuple:
    t = t or TEXT["ru"]
    return (name or t["system"], roles or {}, ids or [n["id"] for n in system.get("nodes", [])],
            ctx or {"actors": [], "externals": [], "links": []}, t)


def c1(system: dict, title: str, name: str | None = None, roles: dict | None = None, ids: list | None = None,
       ctx: dict | None = None, t: dict | None = None) -> list[str]:
    name, roles, ids, ctx, t = defaults(system, name, roles, ids, ctx, t)
    ident = Ids()
    clients = [rid for rid in ids if roles.get(rid) in CLIENT_ROLES]
    inner = [rid for rid in ids if rid not in clients]
    out_lines, ctx_ids, var_box = outside(system, ctx, ident, t)
    n_act = len(ctx["actors"])
    persons = [] if n_act else [ident("p", rid) for rid in clients]

    def elem(rid: str) -> str:
        if rid in clients:
            return ident("c", rid)
        if rid in ids:
            return "system"
        return ctx_ids.get(rid) or var_box(rid)
    rels = Rels()
    for p, rid in zip(persons, clients):
        rels.link(p, ident("c", rid), {"what": t["uses"]})
    map_calls(system, rels, elem, elem, var_box)
    for x in ctx["links"]:
        rels.link(elem(str(x["from"])), elem(str(x["to"])), x)
    rels.dotted = [(ident("c", rid), "system") for rid in clients
                   if inner and not any(src == ident("c", rid) for src, _ in [*rels.calls, *rels.links])]
    lines = [*frontmatter(title), "flowchart TB", *("  " + s for s in STYLE)]
    lines += [box(p, t["users_of"].format(id=rid), t["person"], "", "person", "person") for p, rid in zip(persons, clients)]
    lines += out_lines[:n_act]
    lines += [box(ident("c", rid), rid, f'{t["container"]}: {t[roles[rid]]}', "", "client") for rid in clients]
    if inner:
        lines.append(box("system", name, t["system"], ", ".join(inner)))
    return lines + out_lines[n_act:] + rels.lines(t)


def c2(system: dict, title: str, name: str | None = None, roles: dict | None = None, ids: list | None = None,
       ctx: dict | None = None, t: dict | None = None) -> list[str]:
    name, roles, ids, ctx, t = defaults(system, name, roles, ids, ctx, t)
    ident = Ids()
    nodes = {n["id"]: n for n in system.get("nodes", [])}
    out_lines, ctx_ids, var_box = outside(system, ctx, ident, t)

    def elem(rid: str) -> str:
        return ident("c", rid) if rid in ids else ctx_ids.get(rid) or var_box(rid)
    rels = Rels()
    map_calls(system, rels, elem, elem, var_box)
    for x in ctx["links"]:
        rels.link(elem(str(x["from"])), elem(str(x["to"])), x)
    cont = {}
    for rid in ids:
        n, role = nodes.get(rid), roles.get(rid)
        tech = ", ".join(n.get("parts", [])) if n else ""
        kind = t["container"] + (f": {tech}" if tech else f": {t[role]}" if role in CLIENT_ROLES else "")
        about = (t["routes"].format(n=n["routes"]) if n.get("routes") else "") if n else t["no_map"]
        cont[ident("c", rid)] = "  " + box(ident("c", rid), rid, kind, about, "client" if role in CLIENT_ROLES else "system")

    def diagram(head: str, flow: str, boxes: list[str], outer: list[str], r: Rels) -> list[str]:
        return [*frontmatter(head), f"flowchart {flow}", *("  " + s for s in STYLE), f'  subgraph system["{quote(name)}"]',
                *boxes, "  end", "  style system fill:#f5f8fc,stroke:#1f4e8c,stroke-dasharray:4 3,color:#1f4e8c",
                *outer, *r.lines(t)]
    if len(cont) + len(out_lines) <= SPLIT_BOXES:
        return diagram(title, "TB", list(cont.values()), out_lines, rels)
    # two diagrams: containers with their users and the links between them; the external systems with their links
    box_id = {re.match(r"\s*(\w+)", x).group(1): x for x in out_lines}
    inside = lambda n: n in cont or n.startswith("a_")  # noqa: E731
    r_in, r_out = Rels(), Rels()
    for attr in ("calls", "links"):
        for pair, v in getattr(rels, attr).items():
            getattr(r_in if all(map(inside, pair)) else r_out, attr)[pair] = v
    used_in = {n for pair in [*r_in.calls, *r_in.links] for n in pair}
    used_out = {n for pair in [*r_out.calls, *r_out.links] for n in pair}
    people = [x for n, x in box_id.items() if n.startswith("a_") and (n in used_in or n not in used_out)]
    return (diagram(title, "TB", list(cont.values()), people, r_in) + ["```", "", "```mermaid"]
            + diagram(f"{title}: {t['ext_part']}", "LR", [x for n, x in cont.items() if n in used_out],
                      [x for n, x in box_id.items() if n in used_out], r_out))


# ---------- scenario ----------

def step_edges(system: dict, step: dict, bases: set | None = None) -> list[dict]:
    """The map's calls a scenario step stands for: the same caller and target (a repository; an external or unresolved
    call — by its address variable; a step to an external with `call` — also a call whose address is not resolved),
    with `call` — the same method and path by segments (the call's path or the route
    it hits, a gateway prefix dropped); `bases` — more address variables of the target (a context external's `vars`)."""
    import system as sysmap  # noqa: PLC0415 — the path rules of the system map, one source
    frm, to = step.get("from"), step.get("to")
    by = {to, *(bases or ())}
    cands = [e for e in system.get("edges", []) if e["from"] == frm and (e["to"] == to or (e["to"] == "external"
                                                                                            and e.get("base") in by))]
    cands += [u for u in system.get("unresolved", []) if u["from"] == frm and u.get("base") and u["base"] in by]
    call = str(step.get("call") or "").split()
    if len(call) == 2 and to not in {n["id"] for n in system.get("nodes", [])}:  # an external: a call its address unknown
        cands += [u for u in system.get("unresolved", []) if u["from"] == frm and not u.get("base")]
    if len(call) == 2:
        method, path = call[0].upper(), sysmap.norm_path(call[1])
        cands = [e for e in cands if (str(e.get("method", "")).upper() in (method, "ANY") or method == "ANY")
                 and any(sysmap.same_path(sysmap.norm_path(x), path)  # the call's path, or the route it hits
                         for x in (e.get("path", ""), (e.get("hit") or {}).get("route", " ").split(" ", 1)[-1]) if x)]
    return cands


def dynamic(system: dict, scenario: dict, title: str, ctx: dict | None = None,
            t: dict | None = None, components: list | None = None,
            devices: list | None = None) -> tuple[list[str], list[str]]:
    """(the sequenceDiagram lines, the steps not confirmed by the map — «N. from → to: what»); `components` — every
    repository of the system (a repository without a map is not a node, yet never an external device); a target
    known nowhere — not in the map, the context or `components` — an external device, its step into `devices`
    (a typo shows there); a step to a context actor — not checked (the map has no edges to people)."""
    _, _, _, ctx, t = defaults(system, None, None, None, ctx, t)
    ident = Ids()
    ids = {n["id"] for n in system.get("nodes", [])}
    names = {str(x["id"]): x.get("name") or x["id"] for x in [*ctx["actors"], *ctx["externals"]]}
    actors = {str(x["id"]) for x in ctx["actors"]}
    steps = [s for s in scenario.get("steps") or [] if isinstance(s, dict) and s.get("from") and s.get("to")]
    known = {str(e["base"]) for e in [*system.get("edges", []), *system.get("unresolved", [])] if e.get("base")}
    var_of = {str(x["id"]): {str(v) for v in x.get("vars") or []} for x in ctx["externals"]}
    known |= {str(x["id"]) for x in ctx["externals"]}  # a context external without a call — a missing edge, not a device
    own = {str(x) for x in components or []}
    lines = [*frontmatter(title), "sequenceDiagram", "  autonumber"]
    seen, msgs, bad = set(), [], []
    for n, s in enumerate(steps, 1):
        frm, to = str(s["from"]), str(s["to"])
        checked = (frm in ids or to not in ids) and to not in actors  # from outside, to a person — no edge to check
        ok = not checked or (frm in ids and bool(step_edges(system, {**s, "from": frm, "to": to}, var_of.get(to))))
        device = not ok and frm in ids and to not in ids | known | own  # a target the map does not know: a C1 actor
        for nm, first_from in ((frm, True), (to, False)):
            if nm in seen:
                continue
            seen.add(nm)
            is_actor = nm in actors or (not ctx["actors"] and first_from and n == 1 and nm not in ids) \
                or (device and nm == to)
            lines.append(f'  {"actor" if is_actor else "participant"} {ident("p", nm)} as {wrap(names.get(nm, nm), 99)}')
        call = str(s.get("call") or "")
        if device and devices is not None:
            devices.append(f"{n}. {frm} → {to}")
        if not ok and not device:
            bad.append(f"{n}. {frm} → {to}: {s.get('what', '')}" + (f" ({call})" if call else ""))
        mark = t["device"] if device else "" if ok else t["unconfirmed"]
        ok = ok or device
        tail = " · ".join(x for x in (quote(call).replace(";", ","), mark) if x)
        text = "<br/>".join(x for x in (wrap(s.get("what", ""), WRAP_STEP), tail) if x)
        msgs.append(f'  {ident("p", frm)}{"->>" if ok else "-->>"}{ident("p", to)}: {text or " "}')
        if s.get("note"):
            over = ident("p", frm) + ("" if frm == to else f",{ident('p', to)}")
            msgs.append(f"  Note over {over}: ⚠ {wrap(s['note'], WRAP_STEP)}")
    return lines + msgs, bad


def deployment(folders: list[Path], title: str, notes: list[str] | None = None, t: dict | None = None) -> list[str]:
    """The C4Deployment lines of the folders' deployment descriptions; none — []; documents not read — into `notes`."""
    import deploy  # noqa: PLC0415
    t = t or TEXT["en"]
    ident = Ids()
    groups = []
    for f in folders:
        found = deploy.scan(f)
        groups += [(f, g) for g in found["groups"]]
        if notes is not None:
            notes += found["notes"]
    total = sum(len(g["items"]) for _, g in groups)
    if not total:
        return []
    shown, lines, keep = 0, [], set()
    for gi, (f, g) in enumerate(groups):
        body = []
        for it in g["items"]:
            if shown >= MAX_COMPONENTS:
                break
            shown += 1
            cid = ident("d", f"{gi}_{it['id']}")
            keep.add(cid)
            tech = it["kind"] + (f", {it['image']}" if it.get("image") else "")
            body.append(f'  Container({cid}, "{quote(it["name"])}", "{quote(tech)}", "{quote(it.get("about", ""))}")')
        if body:
            prefix = f"{f.name}: " if len(folders) > 1 else ""
            lines += [f'Deployment_Node({ident("n", str(gi))}, "{quote(prefix + g["name"])}", "{quote(g["type"])}") {{',
                      *body, "}"]
    rels = []
    for gi, (_, g) in enumerate(groups):
        for a, b, label in g["rels"]:
            src, dst = ident("d", f"{gi}_{a}"), ident("d", f"{gi}_{b}")
            if src in keep and dst in keep:
                rels.append(f'Rel({src}, {dst}, "{quote(label)}")')
    rest = total - shown
    return ["C4Deployment", f"title {quote(title)}" + (t["more_elements"].format(n=rest) if rest > 0 else ""),
            *lines, *rels]


def c3(data: dict, name: str, title: str, t: dict | None = None) -> list[str]:
    """No module with a main-layer file — [] (an empty boundary is not drawn)."""
    t = t or TEXT["en"]
    main = data.get("main_layer") or "domain"
    mods = {mid: m for mid, m in data.get("modules", {}).items() if main in (m.get("layers") or {})}
    if not mods:
        return []
    shown = sorted(mods)[:MAX_COMPONENTS]
    rest = len(mods) - len(shown)
    ident = Ids()
    lines = ["C4Component", f"title {quote(title)}" + (t["more_modules"].format(n=rest) if rest > 0 else ""),
             f'Container_Boundary({ident("c", name)}, "{quote(name)}") {{']
    for mid in shown:
        m = mods[mid]
        layers = ", ".join(k for k in (m.get("layers") or {}) if k)
        lines.append(f'  Component({ident("m", mid)}, "{quote(mid)}", "{quote(layers)}", "{quote((m.get("about") or "").split("  ")[0][:80])}")')
    lines.append("}")
    keep = set(shown)
    for mid in shown:
        for u in sorted(set(mods[mid].get("uses") or [])):
            if u in keep and u != mid:
                lines.append(f'Rel({ident("m", mid)}, {ident("m", u)}, "{t["uses"]}")')
    return lines


def load_json(path: str, what: str) -> dict | None:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{what} file: {e}", file=sys.stderr)
        return None
    if not isinstance(data, dict):
        print(f"{what} file: a JSON object expected", file=sys.stderr)
        return None
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("level", choices=("c1", "c2", "c3", "dynamic", "deployment"))
    ap.add_argument("source", help="c1, c2, dynamic — system.json; c3 — the project folder; deployment — a folder")
    ap.add_argument("more", nargs="*", help="dynamic — the scenario JSON; deployment — more folders")
    ap.add_argument("--title")
    ap.add_argument("--manifest", help="c1, c2 — system.yaml: the system name, every repository, the confirmed roles")
    ap.add_argument("--context", help="c1, c2, dynamic — context.json: actors, externals, links with verdicts")
    ap.add_argument("--lang", choices=tuple(TEXT), default="ru", help="the fixed words of the diagram (default ru)")
    a = ap.parse_args()
    t = TEXT[a.lang]
    if a.more and a.level not in ("dynamic", "deployment") or a.level == "dynamic" and len(a.more) != 1:
        print(f"{a.level}: wrong number of arguments", file=sys.stderr)
        return 2
    code = 0
    if a.level in ("c1", "c2", "dynamic"):
        system = load_json(a.source, "system")
        ctx = load_context(a.context)
        if system is None or ctx is None:
            return 1
        if a.level in ("c1", "c2"):
            name, roles, ids = roles_of(system, a.manifest)
            name = name or t["system"]
            draw = c1 if a.level == "c1" else c2
            lines = draw(system, a.title or t["context" if a.level == "c1" else "containers"].format(name=name), name,
                         roles, ids, ctx, t)
        else:
            scenario = load_json(a.more[0], "scenario")
            if scenario is None:
                return 1
            if not any(isinstance(s, dict) and s.get("from") and s.get("to") for s in scenario.get("steps") or []):
                print(f"scenario {a.more[0]}: no steps with from and to", file=sys.stderr)
                return 2
            devices: list[str] = []
            lines, bad = dynamic(system, scenario, a.title or str(scenario.get("title") or t["scenario"]), ctx, t,
                                 roles_of(system, a.manifest)[2], devices)
            if devices:  # not an error: a typo in a repository id shows here
                print("external device (known nowhere): " + "; ".join(devices[:MAX_COMPONENTS]), file=sys.stderr)
            if bad:
                print(f"{UNCONFIRMED}: " + "; ".join(bad[:MAX_COMPONENTS]), file=sys.stderr)
                code = 3
    elif a.level == "deployment":
        folders = [Path(x).expanduser().resolve() for x in [a.source, *a.more]]
        notes: list[str] = []
        lines = deployment(folders, a.title or t["deployment"], notes, t)
        if notes:
            print("not read: " + "; ".join(notes[:MAX_COMPONENTS]), file=sys.stderr)
        if not lines:
            print("not drawn: no deployment description (docker-compose, Kubernetes manifests, Helm charts) in "
                  + ", ".join(str(f) for f in folders), file=sys.stderr)
            return 3
    else:
        import map as project_map  # noqa: PLC0415
        project = Path(a.source).expanduser().resolve()
        with redirect_stdout(io.StringIO()):
            data, _ = project_map.fresh(project)
        if not data:
            print(f"no map: {project} — map.py build <project>", file=sys.stderr)
            return 1
        lines = c3(data, project.name, a.title or t["components"].format(name=project.name), t)
        if not lines:
            print(f"not built: no map module has a «{data.get('main_layer') or 'domain'}» layer file "
                  f"(modules in the map: {len(data.get('modules') or {})})", file=sys.stderr)
            return 3
    print("```mermaid\n" + "\n".join(lines) + "\n```")
    return code


if __name__ == "__main__":
    sys.exit(main())
