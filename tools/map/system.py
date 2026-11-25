#!/usr/bin/env python3
"""System map — several repositories of one system joined by their outbound calls (the project map's `calls`, `README.md`).

  system.py build --repo ID=PATH [--repo ID=PATH …] [--targets FILE] [--out DIR]
      — each repository's map (`map.py`: rebuilt when stale), then: nodes (id, HEAD, stack parts, HTTP routes), edges (a call
        → the repository it addresses and the route it hits), what to confirm, what is not resolved. The addressed
        repository of a call's env variable — in order: the confirmed mapping (`--targets`), the host in the value of
        that variable in the repository's example env files (`.env.example`, `.env.dist`, `.env.sample`,
        `.env.template`: host = a docker / k8s service name = a repository id), else its name (`CITYPARKING_BASE_URL`
        → `cityparking`; a client build prefix `NUXT_PUBLIC_`, `VITE_`… dropped; a repository id inside the name —
        `BILLING_ORDER_SERVICE_URL` → `order-service`) — the last one goes to «confirm» (the user confirms, `confirm` stores it);
        none of them, or a call without an address variable (a host from runtime data — grouped by the caller's file,
        `--targets` key `<id>:<file>`) — by the routes the group's calls hit (`by_routes`: the one repository matching
        the most calls with ≥ 2 literal segments, at least half; nothing matches — the calls' common first segment
        dropped as a gateway prefix, kept in the edge's `prefix`) — to «confirm» too. An edge to a
        repository whose routes have no such method and path (parameters `{id}`, `:id`, `{id:[0-9]+}` → `{}`) — a
        finding `cross-service-contract-mismatch` (`tools/findings/findings.py`); only for a confirmed or host-resolved
        target whose map is complete and has HTTP routes (else «calls to it not checked», no finding). Paths match by
        segments: a route parameter takes any segment, a value in the call (`{}`) — any segment.
        Authorization of an edge whose route is found (`auth`): the route's `auth` mark against the call's `cred` — `ok`,
        `no-cred` (a protected route, no credentials sent — `cross-service-contract-mismatch`), `open` (a public route; the
        target's other routes protected — `cross-service-auth-missing` [SECURITY], once per route, the target's file),
        `unknown` (a mark not determined); findings — only for a confirmed or host-resolved target; the rest that is not ok
        — `auth_check` for the audit agent. One credential env variable sent to one target from ≥ 2 repositories —
        `shared_cred` (a hint for `shared-secret-reused`; values are not read, no finding). Writes `<DIR>/system.json` and
        `<DIR>/findings.jsonl` (default `.jdi/system/` of the current folder); stdout — a summary, up to 40 lines.
  system.py confirm --targets FILE ID:VAR=TARGET [ID:VAR=TARGET …]
      — stores confirmed targets (`TARGET` — a repository id or `external`) in the JSON file: `{"<id>:<VAR>": "<target>"}`;
        `VAR` — an env variable or the caller's file (a call without an address variable).
  system.py delta BEFORE.json AFTER.json --clients ID,ID [--prev NAME] [--append FILE]
      — old clients between two runs (`client_breaks`): a route a client component (web, mobile) called in BEFORE is gone
        in AFTER, or turned from public to protected while the call sent no credentials → `old-client-broken` on the
        route's side, the client named (the mobile direction checklist's `#api-compat`); appended to FILE. BEFORE without
        routes (a map built before route tracking) — exit 2, not checked. A node keeps its
        routes (`http`) and an edge its route (`hit`) for this; a client without a project map part (a mobile stack
        without one) — not seen.
`--lang ru|en` (build, delta) — the language of the findings' `what` and `fix` (`WHAT`), default en.
Values of env variables are read only from example files and only for the host; nothing is stored but the host match.
Exit: 0; 1 — a repository has no map (no stack part with `map.build`, or its build failed); 2 — bad arguments, or `delta` not checked (the earlier map keeps no routes).
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from contextlib import redirect_stdout
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "findings"))
import map as project_map  # noqa: E402
from findings import code_line, finding_id, make, write  # noqa: E402

WHAT = {  # the findings' texts by the run's language (`--lang`): the report quotes `what` and `fix` as they are
    "en": {"no_route": "{rid} calls {method} {path} of {to} ({var}): {to} has no such route",
           "no_cred": "{rid} calls {method} {path} of {to} ({base}) and sends no credentials, the route requires {auth}",
           "open": "route {name} of {to}, called by {rid}, accepts requests without authentication while other routes of "
                   "{to} require it; verify the handler does not authenticate the request itself; if it does — a "
                   "suppression with the reason",
           "gone": "is gone", "closed": "now requires {auth} and the call sent no credentials",
           "old": "route {name} of {to} {why}; {client} called it{prev} — its released versions still make this call",
           "in_prev": " in {prev}",
           "old_fix": "keep the route (or a compatible alias) until no supported client version calls it; retire a "
                      "version through the minimum-version mechanism, not by breakage"},
    "ru": {"no_route": "{rid} вызывает {method} {path} у {to} ({var}): у {to} нет такого маршрута",
           "no_cred": "{rid} вызывает {method} {path} у {to} ({base}) без учётных данных, а маршрут требует {auth}",
           "open": "маршрут {name} у {to}, который вызывает {rid}, принимает запросы без аутентификации, хотя другие "
                   "маршруты {to} её требуют; проверьте, не проверяет ли обработчик запрос сам; если проверяет — "
                   "исключение с причиной",
           "gone": "удалён", "closed": "теперь требует {auth}, а вызов шёл без учётных данных",
           "old": "маршрут {name} у {to} {why}; его вызывал {client}{prev} — выпущенные версии ещё делают этот вызов",
           "in_prev": " в {prev}",
           "old_fix": "оставить маршрут (или совместимый псевдоним), пока его вызывает поддерживаемая версия клиента; "
                      "версию выводить через минимальную версию, а не поломкой"},
}
LANG = ["en"]  # set by `--lang`


def tx(key: str, **kw) -> str:
    return WHAT.get(LANG[0], WHAT["en"])[key].format(**kw)


EXAMPLES = (".env.example", ".env.dist", ".env.sample", ".env.template")
CLIENT_PREFIX = re.compile(r"^(?:NUXT_PUBLIC|NUXT|VITE|NEXT_PUBLIC|REACT_APP|VUE_APP|EXPO_PUBLIC)_")  # a client build's env prefix
SUFFIX = re.compile(r"_(?:BASE_)?(?:URL|URI|HOST|ADDR|ADDRESS|ENDPOINT|API)(?:_.*)?$")
PARAM = re.compile(r"\{(?:[^{}]|\{[^}]*\})*\}|:[A-Za-z_]\w*|\*\w*")
TAG, LEVEL = "cross-service-contract-mismatch", "[ERROR]"
AUTH_TAG, AUTH_LEVEL = "cross-service-auth-missing", "[SECURITY]"
OLD_TAG, OLD_LEVEL = "old-client-broken", "[ERROR]"  # the level of the mobile direction's tag catalog
SUMMARY_LINES = 40
HOW = {"name": "by the variable name", "routes": "by the routes its calls hit"}


def norm_id(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def norm_path(path: str) -> str:
    p = "/" + PARAM.sub("{}", path.strip()).strip("/")
    return re.sub(r"/{2,}", "/", p)


def routes(data: dict) -> list[tuple[str, str]]:
    """(METHOD, normalized path) of the map's HTTP entries."""
    out = []
    for m in data.get("modules", {}).values():
        for e in m.get("entries", []):
            if e.get("kind") == "http" and " " in e.get("name", ""):
                verb, path = e["name"].split(" ", 1)
                out.append((verb.upper(), norm_path(path)))
    return out


def http_entries(data: dict) -> list[dict]:
    """HTTP entries of the map with the normalized path: {verb, path, name, file, auth (absent — not determined)}."""
    out = []
    for m in data.get("modules", {}).values():
        for e in m.get("entries", []):
            if e.get("kind") == "http" and " " in e.get("name", ""):
                verb, path = e["name"].split(" ", 1)
                out.append({"verb": verb.upper(), "path": norm_path(path), "name": e["name"], "file": e.get("file", ""),
                            **({"auth": e["auth"]} if "auth" in e else {})})
    return out


def route_of(method: str, path: str, entries: list[dict]) -> dict | None:
    """The target's route a call hits, as routers pick it: the same verb before ANY, then the most specific (more literal
    segments: `/users/me` before `/users/{}`); the call's value (`{}`) can hit several equally specific routes — when
    their `auth` differs, the route's `auth` is not determined."""
    p = norm_path(path)
    hits = [e for e in entries if same_path(p, e["path"]) and (method == e["verb"] or "ANY" in (method, e["verb"]))]
    if not hits:
        return None
    rank = {id(e): (e["verb"] == method, sum(x != "{}" and x == y for x, y in zip(e["path"].split("/"), p.split("/"))))
            for e in hits}
    best = max(rank.values())
    top = [e for e in hits if rank[id(e)] == best]
    if len({json.dumps(e.get("auth"), sort_keys=True) for e in top}) > 1:
        return {k: v for k, v in top[0].items() if k != "auth"}
    return top[0]


def auth_state(route: dict, cred) -> str:
    """ok — protected and credentials sent; no-cred — protected, the call sends none; open — the route is public;
    unknown — a mark is missing (the route's `auth` or, for a protected route, the call's `cred`)."""
    need = route.get("auth")
    if need is None:
        return "unknown"
    if not need:
        return "open"
    return "unknown" if cred is None else "ok" if cred else "no-cred"


def example_hosts(repo: Path) -> dict:
    """Env variable → host of its value in the repository's example env files (a URL or `host:port`)."""
    out = {}
    for name in EXAMPLES:
        try:
            lines = (repo / name).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            m = re.match(r"\s*(?:export\s+)?([A-Za-z_]\w*)\s*=\s*['\"]?([^'\"\s#]*)", line)
            if not m or not m.group(2):
                continue
            value = m.group(2) if "://" in m.group(2) else "//" + m.group(2)
            host = urlparse(value).hostname
            if host:
                out.setdefault(m.group(1), host)
    return out


def target_of(repo_id: str, var: str, hosts: dict, ids: list[str], targets: dict) -> tuple[str | None, str]:
    """(target id | "external" | None, how: targets | host | name | "")."""
    if f"{repo_id}:{var}" in targets:
        return targets[f"{repo_id}:{var}"], "targets"
    others = [i for i in ids if i != repo_id]
    host = hosts.get(var)
    if host:
        hit = [i for i in others if norm_id(i) == norm_id(host.split(".")[0])]
        if len(hit) == 1:
            return hit[0], "host"
    stem = norm_id(SUFFIX.sub("", CLIENT_PREFIX.sub("", var)))
    hit = [i for i in others if stem and norm_id(i) == stem] or [i for i in others if stem and stem in norm_id(i)] or \
        [i for i in others if len(norm_id(i)) > 3 and norm_id(i) in stem]  # `BILLING_ORDER_SERVICE_URL` → `order-service`
    return (hit[0], "name") if len(hit) == 1 else (None, "")


def same_path(call: str, route: str) -> bool:
    """By segments: a route parameter `{}` takes any segment of the call, a call's `{}` (a value in code) — any segment."""
    a, b = call.split("/"), route.split("/")
    return len(a) == len(b) and all(x == y or "{}" in (x, y) for x, y in zip(a, b))


def matches(method: str, path: str, table: list[tuple[str, str]]) -> bool:
    p = norm_path(path)
    return any(same_path(p, rp) and (method == verb or "ANY" in (method, verb)) for verb, rp in table)


def literal(path: str) -> int:
    return sum(1 for x in norm_path(path).split("/") if x and x != "{}")


def strip(path: str, prefix: str) -> str:
    return norm_path(path)[len(prefix):] if prefix and norm_path(path).startswith(prefix + "/") else path


def by_routes(calls: list[dict], rid: str, tables: dict, unchecked: dict) -> tuple[str, str] | None:
    """(target, gateway prefix) of a group of calls with one address (one env variable, or one file when the address is
    not resolved) by the routes they hit: the one repository whose routes match the most calls with ≥ 2 literal segments,
    at least half of them; none matches — the same with the calls' common first segment dropped (a gateway prefix:
    `/parking/lpm/x` → `/lpm/x`); a tie or no repository — None."""
    first = {norm_path(c["path"]).split("/")[1] for c in calls}
    prefixes = [""] + ([f"/{first.pop()}"] if len(first) == 1 and "{}" not in first and "" not in first else [])
    for prefix in prefixes:
        usable = [c for c in calls if literal(strip(c["path"], prefix)) >= 2 and (not prefix or strip(c["path"], prefix) != c["path"])]
        hits = {to: sum(matches(c["method"], strip(c["path"], prefix), t) for c in usable)
                for to, t in tables.items() if to != rid and to not in unchecked}
        best = max(hits.values(), default=0)
        top = [to for to, n in hits.items() if n == best]
        if best and len(top) == 1 and 2 * best >= len(usable):
            return top[0], prefix
    return None


def incomplete(data: dict) -> str:
    """Why the routes of a map cannot be checked: a part failed or no HTTP route recognized; "" — they can."""
    if data.get("failed"):
        return "map incomplete (failed: " + ", ".join(f.get("module", "?") for f in data["failed"]) + ")"
    return "" if routes(data) else "no HTTP routes recognized"


def build(repos: dict[str, Path], targets: dict) -> tuple[dict, list[dict]]:
    maps, missing = {}, []
    for rid, path in repos.items():
        with redirect_stdout(io.StringIO()):
            data, code = project_map.fresh(path)
        if not data:
            missing.append(f"{rid} — " + ("no stack part with map.build" if code == 2 else "the build failed (map.py build <path>)"))
        maps[rid] = data
    if missing:
        raise LookupError("; ".join(missing))
    ids = list(repos)
    nodes = [{"id": rid, "path": str(repos[rid]), "commit": maps[rid].get("head", ""), "parts": maps[rid].get("parts", []),
              "routes": len(routes(maps[rid])), **({"unchecked": incomplete(maps[rid])} if incomplete(maps[rid]) else {}),
              "http": served(maps[rid])} for rid in ids]
    unchecked = {n["id"]: n["unchecked"] for n in nodes if "unchecked" in n}
    tables = {rid: routes(maps[rid]) for rid in ids}
    https = {rid: http_entries(maps[rid]) for rid in ids}
    edges, confirm, unresolved, found, check, seen = [], {}, [], [], [], set()
    for rid in ids:
        hosts = example_hosts(repos[rid])
        groups = {}  # an address → its calls: the env variable, else the file (a host from runtime data)
        for c in maps[rid].get("calls") or []:
            groups.setdefault(c.get("base") or c["file"], []).append(c)
        for c in maps[rid].get("calls") or []:
            call = {"from": rid, "method": c["method"], "path": c["path"], "file": c["file"], "line": c.get("line", 0)}
            var = c.get("base")
            key = var or c["file"]
            to, how = target_of(rid, var, hosts, ids, targets) if var else (targets.get(f"{rid}:{key}"), "targets")
            prefix = ""
            if not to:
                got = by_routes(groups[key], rid, tables, unchecked)
                if not got:
                    why = "no repository for the address" if var else \
                        "one of " + ", ".join(c["bases"]) if c.get("bases") else "address not resolved"
                    unresolved.append({**call, **({"base": var} if var else {}), "why": why})
                    continue
                (to, prefix), how = got, "routes"
            elif to in tables:
                got = by_routes(groups[key], rid, {to: tables[to]}, unchecked)
                prefix = got[1] if got else ""
            if to != "external" and to not in tables:  # a confirmed target outside this build's --repo
                unresolved.append({**call, "base": var, "why": f"target {to} is not among --repo"})
                continue
            edge = {**call, "base": var, "to": to, "how": how, **({"cred": c["cred"]} if "cred" in c else {}),
                    **({"prefix": prefix} if prefix else {})}
            path = strip(c["path"], prefix)
            if to in unchecked:
                edge["route"] = None  # the target's routes are not known: no check, no finding
            elif to != "external":
                edge["route"] = matches(c["method"], path, tables[to])
                hit = route_of(c["method"], path, https[to]) if edge["route"] else None
                if hit:
                    edge["hit"] = {"route": f"{hit['verb']} {hit['path']}", "name": hit["name"], "file": hit["file"]}
            edges.append(edge)
            if how in ("name", "routes"):
                confirm.setdefault(f"{rid}:{key}", {"target": to, "how": how})
            if to != "external" and edge["route"] is False and how in ("targets", "host"):
                key = f"{to}:{c['method']} {norm_path(c['path'])}"
                item = make(TAG, LEVEL, "audit", tx("no_route", rid=rid, method=c["method"], path=c["path"], to=to,
                                                    var=var), file=c["file"], line=edge["line"], key=key, commit=maps[rid].get("head", ""),
                            project=repos[rid])
                item["file"] = f"{rid}/{c['file']}"  # one findings file for the system: the repository id in the path
                item["id"] = finding_id(TAG, item["file"], code_line(repos[rid], c["file"], edge["line"]), key)
                found.append(item)
            if to != "external" and edge["route"]:
                found += edge_auth(rid, {**c, "path": path}, edge, https[to], repos, maps, check, seen)
    shared = {}
    for e in edges:
        for cr in (e.get("cred") or []) if e["to"] != "external" else []:
            if cr.get("env"):
                shared.setdefault((e["to"], cr["env"]), set()).add(e["from"])
    system = {"nodes": nodes, "edges": edges, "confirm": [{"key": k, **v} for k, v in confirm.items()],
              "unresolved": unresolved, "auth_check": check,
              "shared_cred": [{"to": to, "env": env, "from": sorted(fr)} for (to, env), fr in sorted(shared.items())
                              if len(fr) > 1]}
    return system, found


def edge_auth(rid: str, c: dict, edge: dict, entries: list[dict], repos: dict, maps: dict, check: list,
              seen: set) -> list[dict]:
    """The authorization of an edge whose route is found: `auth` of the edge (`auth_state`), the call's `cred` and the
    route's `requires`; a protected route called without credentials — `cross-service-contract-mismatch`; a public route
    of a target whose other routes are protected — `cross-service-auth-missing` (once per route); both only for a
    confirmed or host-resolved target. The rest that is not ok — `check` (for the audit agent)."""
    to, route = edge["to"], route_of(c["method"], c["path"], entries)
    if route is None:
        return []
    if route.get("auth"):
        edge["requires"] = route["auth"]
    state = edge["auth"] = auth_state(route, c.get("cred"))
    guarded = any(e.get("auth") for e in entries)
    sure = edge["how"] in ("targets", "host")
    out = []
    if state == "no-cred" and sure:
        key = f"{to}:cred:{c['method']} {norm_path(c['path'])}"
        item = make(TAG, LEVEL, "audit", tx("no_cred", rid=rid, method=c["method"], path=c["path"], to=to,
                                            base=edge["base"], auth=", ".join(route["auth"])), file=c["file"], line=edge["line"], key=key,
                    commit=maps[rid].get("head", ""), project=repos[rid])
        item["file"] = f"{rid}/{c['file']}"
        item["id"] = finding_id(TAG, item["file"], code_line(repos[rid], c["file"], edge["line"]), key)
        out.append(item)
        edge["finding"] = TAG
    elif state == "open" and guarded and sure:
        key = f"{to}:auth:{route['verb']} {route['path']}"
        edge["finding"] = AUTH_TAG
        if key not in seen:
            seen.add(key)
            item = make(AUTH_TAG, AUTH_LEVEL, "audit", tx("open", name=route["name"], to=to, rid=rid), key=key,
                        commit=maps[to].get("head", ""))
            item["file"] = f"{to}/{route['file']}"  # the route's side: the fix is there
            item["id"] = finding_id(AUTH_TAG, item["file"], "", key)
            out.append(item)
    elif state != "ok":
        why = {"unknown": "a mark not determined — read the route's middleware and the client",
               "open": "public route, no protected routes in the target — a gateway or intentionally public?",
               "no-cred": "no credentials sent to a protected route — confirm the target"}[state]
        if state == "open" and guarded:
            why = "public route while other routes of the target are protected — confirm the target"
        check.append({"from": rid, "method": c["method"], "path": c["path"], "to": to, "file": c["file"],
                      "line": edge["line"], "auth": state, "why": why})
    return out


def served(data: dict) -> list[dict]:
    """The routes a repository serves, for the next run's delta: {route: "VERB /normalized", auth (absent — not
    determined)}."""
    out, seen = [], set()
    for e in http_entries(data):
        key = f"{e['verb']} {e['path']}"
        if key not in seen:
            seen.add(key)
            out.append({"route": key, **({"auth": e["auth"]} if "auth" in e else {})})
    return out


def client_breaks(before: dict, after: dict, clients: list[str], prev: str = "") -> list[dict]:
    """`old-client-broken` between two system maps: a route a client component (`clients` — web, mobile) called in
    `before` is gone from its repository in `after`, or it was public in `before` (auth determined, none), the call sent
    no credentials, and it now requires them — released client versions still make that call. One finding per route and client, on the route's
    side (`<to>/<route file>`); a target missing in `after`, with an incomplete map or without `http` — not checked."""
    now = {n["id"]: n for n in after.get("nodes", [])}
    was = {n["id"]: n for n in before.get("nodes", [])}
    out, seen = [], set()
    for e in before.get("edges", []):
        hit, to, client = e.get("hit"), e.get("to"), e.get("from")
        node = now.get(to)
        if client not in clients or not hit or not node or node.get("unchecked") or "http" not in node:
            continue
        cur = next((r for r in node["http"] if r["route"] == hit["route"]), None)
        old = next((r for r in was.get(to, {}).get("http", []) if r["route"] == hit["route"]), None)
        if cur is None:
            why = tx("gone")
        elif cur.get("auth") and e.get("cred") == [] and old is not None and old.get("auth") == []:
            why = tx("closed", auth=", ".join(cur["auth"]))
        else:
            continue
        key = f"{to}:{hit['route']}:{client}"
        if key in seen:
            continue
        seen.add(key)
        item = make(OLD_TAG, OLD_LEVEL, "audit", tx("old", name=hit["name"], to=to, why=why, client=client,
                                                    prev=tx("in_prev", prev=prev) if prev else ""),
                    key=key, commit=node.get("commit", ""), fix=tx("old_fix"))
        item["file"] = f"{to}/{hit['file']}"
        item["id"] = finding_id(OLD_TAG, item["file"], "", key)
        out.append(item)
    return out


def summary(system: dict, found: list[dict], out: Path) -> list[str]:
    lines = [f"system: {len(system['nodes'])} repositories, {len(system['edges'])} edges, {len(found)} findings, "
             f"{len(system['confirm'])} to confirm, {len(system['unresolved'])} unresolved — {out}"]
    lines += [f"- {n['id']}: {n['commit'][:8]}, routes {n['routes']}, parts {', '.join(n['parts'])}"
              + (f" — {n['unchecked']}: calls to it not checked" if n.get("unchecked") else "") for n in system["nodes"]]
    lines += [f"confirm: {c['key']} → {c['target']} ({HOW.get(c.get('how'), HOW['name'])}) — system.py confirm "
              f"--targets <file> {c['key']}=<id|external>" for c in system["confirm"]]
    lines += [f"{f['level']} {f['tag']}: {f['what']} ({f['file']}:{f['line']})" for f in found]
    counts = {}
    for a in system.get("auth_check", []):
        counts[a["auth"]] = counts.get(a["auth"], 0) + 1
    if counts.get("unknown"):
        lines.append(f"auth unknown: {counts['unknown']} — check by reading both sides ({out}/system.json auth_check)")
    if counts.get("open") or counts.get("no-cred"):
        lines.append(f"auth to check: {counts.get('open', 0) + counts.get('no-cred', 0)} — public routes or calls without "
                     f"credentials ({out}/system.json auth_check)")
    lines += [f"shared secret: {s['env']} → {s['to']} sent by {', '.join(s['from'])} — one secret for several callers? "
              "(shared-secret-reused; values not read)" for s in system.get("shared_cred", [])]
    lines += [f"unresolved: {u['from']} {u['method']} {u['path']} — {u['why']} ({u['file']}:{u['line']})"
              for u in system["unresolved"]]
    if len(lines) > SUMMARY_LINES:
        lines = lines[:SUMMARY_LINES - 1] + [f"… +{len(lines) - SUMMARY_LINES + 1} lines — {out}/system.json"]
    return lines


def load_targets(path: str | None) -> dict:
    if not path:
        return {}
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: not a JSON object")
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--repo", action="append", required=True, help="ID=PATH")
    b.add_argument("--targets")
    b.add_argument("--out", default=".jdi/system")
    c = sub.add_parser("confirm")
    c.add_argument("--targets", required=True)
    c.add_argument("pairs", nargs="+", help="ID:VAR=TARGET")
    d = sub.add_parser("delta")
    d.add_argument("before")
    d.add_argument("after")
    d.add_argument("--clients", default="", help="ID,ID — the client components (web, mobile)")
    d.add_argument("--prev", default="", help="the name of the earlier run, for the text")
    d.add_argument("--append", help="a findings file to append to")
    for x in (b, d):
        x.add_argument("--lang", choices=tuple(WHAT), default="en")
    a = ap.parse_args()
    LANG[0] = getattr(a, "lang", "en")
    if a.cmd == "delta":
        try:
            before, after = (json.loads(Path(x).read_text(encoding="utf-8")) for x in (a.before, a.after))
        except (OSError, ValueError) as e:
            print(f"delta: {e}", file=sys.stderr)
            return 2
        if not any("http" in n for n in before.get("nodes", [])):
            print("delta: the earlier map keeps no routes (built before route tracking) — old clients not checked",
                  file=sys.stderr)
            return 2
        found = client_breaks(before, after, [x for x in a.clients.split(",") if x], a.prev)
        if a.append:
            with Path(a.append).open("a", encoding="utf-8") as fh:
                write(found, fh)
        print(f"old clients: {len(found)} routes they called are gone or now closed"
              + "".join(f"\n{f['level']} {f['tag']}: {f['what']} ({f['file']})" for f in found[:SUMMARY_LINES - 1]))
        return 0
    try:
        targets = load_targets(a.targets)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    if a.cmd == "confirm":
        for p in a.pairs:
            m = re.fullmatch(r"([\w.-]+:(?:[A-Za-z_]\w*|[\w./-]+))=([\w.-]+)", p)
            if not m:
                print(f"«{p}» — expected ID:VAR=TARGET or ID:FILE=TARGET", file=sys.stderr)
                return 2
            targets[m.group(1)] = m.group(2)
        Path(a.targets).write_text(json.dumps(targets, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"targets: {len(targets)} — {a.targets}")
        return 0
    repos = {}
    for r in a.repo:
        rid, sep, path = r.partition("=")
        if not sep or not re.fullmatch(r"[\w.-]+", rid) or not Path(path).expanduser().is_dir():
            print(f"--repo «{r}» — expected ID=PATH of a folder", file=sys.stderr)
            return 2
        repos[rid] = Path(path).expanduser().resolve()
    try:
        system, found = build(repos, targets)
    except LookupError as e:
        print(f"no map: {e}", file=sys.stderr)
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "system.json").write_text(json.dumps(system, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with (out / "findings.jsonl").open("w", encoding="utf-8") as fh:
        write(found, fh)
    print("\n".join(summary(system, found, out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
