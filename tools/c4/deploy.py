"""Deployment descriptions of a repository read statically — a library of `c4.py deployment`.

Sources: docker-compose files (`docker-compose*.yml`, `compose*.yaml`), Kubernetes manifests (any YAML whose document has
`apiVersion` and a `kind` of KINDS; multi-document files split on `---`), Helm charts (a folder with `Chart.yaml`: its
`templates/*.yaml` with the template actions resolved from `values.yaml` — `.Values.a.b`, `.Chart.Name`, `.Release.Name`
(the chart's name), `default`, `quote`; `if` on a value read as false drops its block; an action not resolved — `?`; no
helm binary). YAML — a tolerant reader of the block subset these files use (maps, lists, scalars, flow `[…]` / `{…}`,
block scalars `|` / `>`, anchors dropped, aliases — empty): a line it cannot read is skipped, a document nested deeper than
MAX_NEST — skipped with a note, never an error — what is drawn is what was read. Only regular files inside the folder are
read (links — to a file outside the repository or a device — skipped), each up to MAX_BYTES, at most MAX_FILES (a larger
file, the cut — a note); template actions and comments are found by `find` (linear on an unclosed `{{`), a template line
longer than MAX_LINE — dropped.
Library: `scan(folder) -> {"groups": [...], "rels": [...]}`, `load_all(text) -> [document, …]`.
"""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "vendor", ".jdi", "dist", "build", "target"}
MAX_DEPTH = 6
MAX_BYTES = 1_000_000  # a file over it — not read
MAX_FILES = 5000  # files walked per folder
MAX_LINE = 4096  # a longer line — skipped
MAX_NEST = 100  # block or flow nesting; deeper — the document skipped
COMPOSE = re.compile(r"^(?:docker-)?compose(?:[.-][\w.-]+)?\.ya?ml$")
WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob", "Pod")
KINDS = WORKLOADS + ("Service", "Ingress")
PLAIN = r"(?:[^:\s]|\s+(?=[^\s:]))*"  # no overlapping quantifiers: linear on a long line
KEY = re.compile(r"""^("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^\s"'#\[\]{},&*!|>%@`:-]""" + PLAIN
                 + r"""|-[^\s:]""" + PLAIN + r""")\s*:(?:\s+(.*))?$""")
BLOCK = re.compile(r"(?:^|\s)[|>][-+0-9]*$")


# ---- a tolerant YAML reader

def _strip_comment(s: str) -> str:
    q = None
    for i, ch in enumerate(s):
        if q:
            if ch == q:
                q = None
        elif ch in "'\"" and (i == 0 or s[i - 1] in " \t:[{,-"):
            q = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def _tokens(text: str) -> tuple[list[list], dict]:
    """[[indent, content]] of the meaningful lines; a block scalar's lines folded into one value `\\0B<n>`."""
    raw = text.replace("\t", "  ").split("\n")
    toks, blocks, i = [], {}, 0
    while i < len(raw):
        line = raw[i]
        i += 1
        if len(line) > MAX_LINE:
            continue
        body = _strip_comment(line.strip())
        if not body:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if BLOCK.search(body):
            text_lines = []
            while i < len(raw) and (not raw[i].strip() or len(raw[i]) - len(raw[i].lstrip(" ")) > indent):
                text_lines.append(raw[i].strip())
                i += 1
            n = len(blocks)
            blocks[n] = "\n".join(text_lines).strip()
            body = BLOCK.sub(f" \0B{n}", body).strip()
        toks.append([indent, body])
    return toks, blocks


def _item(s: str) -> bool:
    return s == "-" or s.startswith("- ")


def _split_flow(s: str) -> list[str]:
    out, depth, q, cur = [], 0, None, ""
    for ch in s:
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def scalar(s: str, blocks: dict | None = None, depth: int = 0):
    if depth > MAX_NEST:
        raise ValueError(f"nested deeper than {MAX_NEST}")
    s = s.strip()
    while s[:1] in ("&", "!") and " " in s:  # an anchor or a tag before the value
        s = s.split(" ", 1)[1].strip()
    if s[:1] in ("&", "!"):
        return None
    if s.startswith("\0B"):
        return (blocks or {}).get(int(s[2:]) if s[2:].isdigit() else -1, "")
    if s.startswith("*"):
        return None
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
        return s[1:-1].replace("''", "'") if s[0] == "'" else s[1:-1].replace('\\"', '"')
    if s.startswith("[") and s.endswith("]"):
        return [scalar(x, blocks, depth + 1) for x in _split_flow(s[1:-1])]
    if s.startswith("{") and s.endswith("}"):
        out = {}
        for part in _split_flow(s[1:-1]):
            k, _, v = part.partition(":")
            out[str(scalar(k, blocks, depth + 1))] = scalar(v, blocks, depth + 1) if v.strip() else None
        return out
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    low = s.lower()
    if low in ("true", "false"):
        return low == "true"
    if low in ("null", "~", ""):
        return None
    return s


def _key(body: str):
    return KEY.match(body) if ":" in body else None


def _node(toks: list, i: int, indent: int, blocks: dict, depth: int = 0):
    if depth > MAX_NEST:
        raise ValueError(f"nested deeper than {MAX_NEST}")
    return (_seq if _item(toks[i][1]) else _map)(toks, i, indent, blocks, depth + 1)


def _child(toks: list, i: int, indent: int, blocks: dict, seq_ok: bool, depth: int):
    """The block under a key or an item at `i`: deeper lines, or a list at the same indent under a key."""
    if i < len(toks) and (toks[i][0] > indent or (seq_ok and toks[i][0] == indent and _item(toks[i][1]))):
        return _node(toks, i, toks[i][0], blocks, depth)
    return None, i


def _map(toks: list, i: int, indent: int, blocks: dict, depth: int):
    out: dict = {}
    while i < len(toks) and toks[i][0] >= indent:
        ind, body = toks[i]
        if ind > indent:  # a line deeper than its map that no key opened — skipped
            i += 1
            continue
        if _item(body):
            break
        m = _key(body)
        i += 1
        if not m:
            continue
        key, rest = str(scalar(m.group(1))), (m.group(2) or "").strip()
        if not rest or (rest[:1] in "&!" and " " not in rest):
            val, i = _child(toks, i, indent, blocks, True, depth)
        else:
            val = scalar(rest, blocks, depth)
        if key == "<<":
            if isinstance(val, dict):
                for k, v in val.items():
                    out.setdefault(k, v)
            continue
        out[key] = val
    return out, i


def _seq(toks: list, i: int, indent: int, blocks: dict, depth: int):
    out: list = []
    while i < len(toks) and toks[i][0] >= indent:
        ind, body = toks[i]
        if ind > indent:
            i += 1
            continue
        if not _item(body):
            break
        rest = body[1:].lstrip()
        if not rest:
            val, i = _child(toks, i + 1, indent, blocks, False, depth)
        elif _item(rest) or (_key(rest) and not rest.startswith(("{", "["))):
            toks[i] = [indent + len(body) - len(rest), rest]  # «- key: v» — a map (or a list) starting on the item line
            val, i = _node(toks, i, toks[i][0], blocks, depth)
        else:
            val, i = scalar(rest, blocks, depth), i + 1
        out.append(val)
    return out, i


def load_all(text: str, notes: list[str] | None = None, name: str = "") -> list:
    """The documents of a YAML text (`---` separated); one that does not read (nested deeper than MAX_NEST) — skipped,
    a line in `notes`."""
    docs = []
    for n, part in enumerate(re.split(r"(?m)^(?:---|\.\.\.)[^\n]*$", text), 1):
        toks, blocks = _tokens(part)
        i = 0
        try:
            while i < len(toks):
                start = i
                val, i = _node(toks, i, toks[i][0], blocks)
                if val not in (None, {}, []):
                    docs.append(val)
                if i == start:
                    i += 1
        except (ValueError, RecursionError) as e:
            if notes is not None:
                notes.append(f"{name or 'yaml'}: document {n} skipped — {str(e)[:80] or 'nested too deep'}")
    return docs


# ---- Helm templates

def _lookup(values, path: str):
    cur = values
    for k in path.split(".") if path else []:
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


def _expr(expr: str, values: dict, chart: str):
    """The value of a template action's expression (the part before `|`); not resolved — None. A `default` chain is
    read in a loop: the value, else the innermost fallback."""
    words = expr.split("|")[0].strip().split()
    fallbacks = []
    while words:
        if words[0] in ("quote", "squote", "toString", "trim", "lower", "upper") and len(words) > 1:
            words = words[1:]
        elif words[0] == "default" and len(words) >= 3:
            fallbacks.append(_one(words[1], values, chart) if words[1].startswith(".") else scalar(words[1]))
            words = words[2:]
        else:
            break
    v = _one(words[0], values, chart) if words else None
    for f in reversed(fallbacks):
        if v not in (None, "", False):
            break
        v = f
    return v


def _one(w: str, values: dict, chart: str):
    if w in ("include", "template"):
        return chart
    if w.startswith(".Values."):
        return _lookup(values, w[len(".Values."):])
    if w in (".Chart.Name", ".Release.Name"):
        return chart
    return None


def _actions(line: str) -> list[tuple[int, int, str]]:
    """(start, end, inner) of each `{{ … }}` of a line by `find` — linear; an unclosed `{{` ends the scan."""
    out, i = [], 0
    while True:
        a = line.find("{{", i)
        if a < 0:
            return out
        b = line.find("}}", a + 2)
        if b < 0:
            return out
        inner = line[a + 2:b]
        out.append((a, b + 2, inner[1:] if inner.startswith("-") else inner))
        i = b + 2


def _uncomment(text: str) -> str:
    """Template comments `{{/* … */}}` (with `-` trims) cut by `find`; an unclosed one — the rest dropped."""
    out, i = [], 0
    while True:
        a = text.find("{{", i)
        if a < 0:
            return "".join(out) + text[i:]
        j = a + 2 + (1 if text.startswith("-", a + 2) else 0)
        while j < len(text) and text[j] == " ":
            j += 1
        if not text.startswith("/*", j):
            out.append(text[i:a + 2])
            i = a + 2
            continue
        b = text.find("*/", j + 2)
        c = text.find("}}", b + 2) if b >= 0 else -1
        if c < 0:
            return "".join(out) + text[i:a]
        out.append(text[i:a])
        i = c + 2


def render(text: str, values: dict, chart: str) -> str:
    """A Helm template statically: control lines dropped (a false `if` — with its block), inline actions resolved;
    a line longer than MAX_LINE — dropped (Helm actions are one-line)."""
    out, stack = [], []  # stack of «keep» per open block
    for line in _uncomment(text).split("\n"):
        if len(line) > MAX_LINE:
            continue
        acts = _actions(line)
        rest, pos = [], 0
        for a, b, _ in acts:
            rest.append(line[pos:a])
            pos = b
        bare = acts and ("".join(rest) + line[pos:]).strip() == ""
        if bare:
            for _, _, inner in acts:
                w = inner.strip().rstrip("-").split()
                head = w[0] if w else ""
                if head in ("if", "with", "range"):
                    keep = True
                    if head == "if" and len(w) > 1:
                        cond = " ".join(w[1:])
                        neg = cond.startswith("not ")
                        path = cond[4:].strip() if neg else cond
                        if re.fullmatch(r"\.Values\.[\w.]+", path):  # one value: missing — false, as Helm reads it
                            v = _expr(path, values, chart)
                            keep = (not v) if neg else bool(v)
                    stack.append(keep)
                elif head.startswith("else") and stack:
                    stack[-1] = not stack[-1]
                elif head == "end" and stack:
                    stack.pop()
            continue
        if not all(stack):
            continue
        done, pos = [], 0
        for a, b, inner in acts:
            done += [line[pos:a], _str(_expr(inner.rstrip("-"), values, chart))]
            pos = b
        out.append("".join(done) + line[pos:])
    return "\n".join(out)


def _str(v) -> str:
    if v is None or isinstance(v, (dict, list)):
        return "?"
    return str(v).lower() if isinstance(v, bool) else str(v)


# ---- readers

def _d(v) -> dict:
    return v if isinstance(v, dict) else {}


def _regular(p: Path) -> bool:
    """A regular file that is not a link (a link may point outside the repository or at a device)."""
    try:
        return stat.S_ISREG(p.lstat().st_mode)
    except OSError:
        return False


def _files(folder: Path, notes: list[str]) -> list[Path]:
    """Regular files under `folder`, links skipped (files and folders — `os.walk` does not enter a linked folder), up
    to MAX_FILES (the cut — a note)."""
    out = []
    for cur, dirs, files in os.walk(folder):
        rel = Path(cur).relative_to(folder)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".") and len(rel.parts) < MAX_DEPTH
                         and not os.path.islink(os.path.join(cur, d)))
        out += [Path(cur) / f for f in sorted(files) if _regular(Path(cur) / f)]
        if len(out) >= MAX_FILES:
            notes.append(f"over {MAX_FILES} files — the rest not read")
            return out[:MAX_FILES]
    return out


def _read(p: Path, notes: list[str], name: str) -> str:
    """A regular file's text up to MAX_BYTES; a link, a device — empty; a larger file — empty and a note."""
    if not _regular(p):
        return ""
    try:
        with p.open("rb") as fh:
            data = fh.read(MAX_BYTES + 1)
    except OSError:
        return ""
    if len(data) > MAX_BYTES:
        notes.append(f"{name}: over {MAX_BYTES} bytes — not read")
        return ""
    return data.decode("utf-8", errors="replace")


def _as_list(v) -> list:
    return v if isinstance(v, list) else [] if v is None else [v]


def compose_group(doc: dict, name: str) -> dict | None:
    services = doc.get("services")
    if not isinstance(services, dict) or not services:
        return None
    items, rels = [], []
    for sname, s in services.items():
        s = _d(s)
        image = s.get("image")
        build = s.get("build")
        if not image and build:
            image = "build " + str(build.get("context", ".") if isinstance(build, dict) else build)
        ports = []
        for p in _as_list(s.get("ports")):
            if isinstance(p, dict):
                ports.append(f"{p.get('published', '')}:{p.get('target', '')}".lstrip(":"))
            elif p is not None:
                ports.append(str(p))
        deps = s.get("depends_on")
        for d in (list(deps) if isinstance(deps, dict) else _as_list(deps)):
            rels.append((str(sname), str(d), "depends on"))
        items.append({"id": str(sname), "name": str(sname), "kind": "service", "image": str(image or "?"),
                      "about": ("ports " + ", ".join(ports)) if ports else ""})
    return {"name": name, "type": "Docker Compose", "items": items, "rels": rels}


def _pod(doc: dict) -> tuple[dict, dict]:
    spec, kind = _d(doc.get("spec")), doc.get("kind")
    if kind == "Pod":
        return spec, _d(_d(doc.get("metadata")).get("labels"))
    tpl = spec.get("template")
    if kind == "CronJob":
        tpl = _d(_d(spec.get("jobTemplate")).get("spec")).get("template")
    tpl = _d(tpl)
    labels = _d(_d(tpl.get("metadata")).get("labels")) or _d(_d(spec.get("selector")).get("matchLabels"))
    return _d(tpl.get("spec")), labels


def _selects(selector: dict, labels: dict) -> bool:
    return bool(selector) and all(labels.get(k) == v for k, v in selector.items())


def k8s_group(docs: list[tuple[dict, str]], name: str, kind: str) -> dict | None:
    """One node: the workloads, services and ingresses of the documents; relations ingress → workload by the service."""
    work, svcs, ings = [], [], []
    for doc, _ in docs:
        k = doc.get("kind")
        nm = str(_d(doc.get("metadata")).get("name") or "?")
        spec = _d(doc.get("spec"))
        if k in WORKLOADS:
            pod, labels = _pod(doc)
            cons = [c for c in _as_list(pod.get("containers")) if isinstance(c, dict)]
            ports = [str(p.get("containerPort")) for c in cons for p in _as_list(c.get("ports"))
                     if isinstance(p, dict) and p.get("containerPort") is not None]
            replicas = spec.get("replicas")
            work.append({"id": f"{k}/{nm}", "name": nm, "kind": k + (f" ×{replicas}" if replicas not in (None, "?") else ""),
                         "image": ", ".join(str(c.get("image", "?")) for c in cons) or "?", "labels": labels,
                         "ports": ports, "services": []})
        elif k == "Service":
            ports = [str(p.get("port")) for p in _as_list(spec.get("ports")) if isinstance(p, dict)]
            svcs.append({"name": nm, "ports": ports, "selector": _d(spec.get("selector")),
                         "type": str(spec.get("type") or "ClusterIP")})
        elif k == "Ingress":
            routes = []
            for rule in _as_list(spec.get("rules")):
                if not isinstance(rule, dict):
                    continue
                host = str(rule.get("host") or "*")
                for p in _as_list(_d(rule.get("http")).get("paths")):
                    if not isinstance(p, dict):
                        continue
                    b = _d(p.get("backend"))
                    svc = _d(b.get("service"))
                    sname = svc.get("name") or b.get("serviceName")
                    port = _d(svc.get("port")).get("number") or b.get("servicePort")
                    routes.append((host, str(p.get("path") or "/"), str(sname or "?"), str(port or "")))
            ings.append({"name": nm, "routes": routes})
    if not (work or svcs or ings):
        return None
    for s in svcs:
        for w in work:
            if _selects(s["selector"], w["labels"]):
                w["services"].append(f"{s['name']}:{'/'.join(s['ports'])}" + (f" {s['type']}" if s["type"] != "ClusterIP" else ""))
    items = [{"id": w["id"], "name": w["name"], "kind": w["kind"], "image": w["image"],
              "about": "; ".join(x for x in (("ports " + ", ".join(w["ports"])) if w["ports"] else "",
                                             ("service " + ", ".join(w["services"])) if w["services"] else "") if x)}
             for w in work]
    rels = []
    for ing in ings:
        hosts = sorted({h for h, _, _, _ in ing["routes"]})
        items.append({"id": f"Ingress/{ing['name']}", "name": ing["name"], "kind": "Ingress", "image": "",
                      "about": ", ".join(hosts)})
        for host, path, sname, port in ing["routes"]:
            svc = next((s for s in svcs if s["name"] == sname), None)
            for w in [w for w in work if svc and _selects(svc["selector"], w["labels"])]:
                rels.append((f"Ingress/{ing['name']}", w["id"], f"{host}{path} → {sname}:{port}".rstrip(":")))
    return {"name": name, "type": kind, "items": items, "rels": rels}


def scan(folder: Path) -> dict:
    """{"groups": [{name, type, items: [{id, name, kind, image, about}], rels: [(from id, to id, label)]}], "files": [...],
    "notes": [...]} of a repository: compose files, Helm charts, plain Kubernetes manifests grouped by namespace; only
    regular files inside `folder` (links skipped), each up to MAX_BYTES; a document not read — a note."""
    folder = folder.resolve()
    notes: list[str] = []
    files = _files(folder, notes)
    charts = sorted({p.parent for p in files if p.name == "Chart.yaml"})
    groups, used = [], []
    for chart in charts:
        meta = _d((load_all(_read(chart / "Chart.yaml", notes, "Chart.yaml"), notes, "Chart.yaml") or [{}])[0])
        cname = str(meta.get("name") or chart.name)
        vals = _d((load_all(_read(chart / "values.yaml", notes, "values.yaml"), notes, "values.yaml") or [{}])[0])
        tdir = chart / "templates"
        docs = []
        if tdir.is_dir() and not tdir.is_symlink():
            tpls = sorted(x for x in tdir.glob("*.y*ml") if _regular(x))
            if len(tpls) > MAX_FILES:
                notes.append(f"{tdir.relative_to(folder)}: over {MAX_FILES} templates — the rest not read")
            for p in tpls[:MAX_FILES]:
                rel = str(p.relative_to(folder))
                try:
                    text = render(_read(p, notes, rel), vals, cname)
                except (ValueError, RecursionError) as e:
                    notes.append(f"{rel}: template not rendered — {str(e)[:80]}")
                    continue
                docs += [(d, rel) for d in load_all(text, notes, rel) if isinstance(d, dict) and d.get("kind") in KINDS]
        g = k8s_group(docs, f"chart {cname} ({chart.relative_to(folder) if chart != folder else '.'})", "Helm")
        if g:
            groups.append(g)
            used.append(str(chart.relative_to(folder)))
    plain: dict = {}
    for p in files:
        if p.suffix not in (".yml", ".yaml") or any(c == p or c in p.parents for c in charts):
            continue
        rel = str(p.relative_to(folder))
        text = _read(p, notes, rel)
        if COMPOSE.match(p.name):
            for d in load_all(text, notes, rel):
                g = compose_group(d, rel) if isinstance(d, dict) else None
                if g:
                    groups.append(g)
                    used.append(rel)
            continue
        if "apiVersion" not in text or "kind" not in text:
            continue
        hit = False
        for d in load_all(text, notes, rel):
            if isinstance(d, dict) and d.get("apiVersion") and d.get("kind") in KINDS:
                plain.setdefault(str(_d(d.get("metadata")).get("namespace") or "default"), []).append((d, rel))
                hit = True
        if hit:
            used.append(rel)
    for ns, docs in sorted(plain.items()):
        g = k8s_group(docs, f"namespace {ns}", "Kubernetes — " + ", ".join(sorted({f for _, f in docs}))[:120])
        if g:
            groups.append(g)
    return {"groups": groups, "files": sorted(set(used)), "notes": notes}
