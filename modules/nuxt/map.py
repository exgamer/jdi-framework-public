#!/usr/bin/env python3
"""Nuxt part of the project map — `map.build` slot (schema — core `tools/map/README.md`); read after the `frontend`
part («layers» assembly), which gives the units, FSD slices, stores and calls; this part adds what Nuxt's own
conventions make of the files.

  map.py <project>   stdout — part JSON: entries — file routes of `<srcDir>/pages/` (`[id]` → `:id`, `[[id]]` → `:id?`,
                     `[...slug]` → `:slug(.*)*`, `(group)` and `index` dropped, a `definePageMeta` `path` wins; the
                     target — the FSD page slice the route file imports, the page's `middleware` and `layout`),
                     server routes `server/api/**` (prefix `/api`) and `server/routes/**` (Nuxt 3 — under srcDir) (`name.<method>.ts` →
                     METHOD, none — ANY; `[...x]` → `**`), route middleware `<srcDir>/middleware/` (`*.global` — with
                     its order by file name; the rest — named, by `definePageMeta`), server middleware, plugins
                     (`.client`/`.server`/both, `enforce: 'pre'`; Nitro plugins), layouts; layout — with FSD
                     (`lint/layers.py` finds a root) `<srcDir>/pages/` is one module of thin route files; without it —
                     a domain-folder app: `components/<domain>/` and `pages/<domain>/` are the module `<domain>` (layers
                     `components`, `pages`), no FSD layers; `server/api/`, `server/routes/` — a module each;
                     units — links Nuxt auto-imports make (no `import` in the code): a composable or util exported from
                     `<srcDir>/composables|utils/` (server code — `server/utils/`) called by name, a component of
                     `<srcDir>/components/` used as a tag (the Nuxt name: folder prefix with the repeated part dropped,
                     `Lazy` prefix; `pathPrefix: false` — the file name), `components: { dirs: [] }` — none; `~/`, `@/` imports — by srcDir
srcDir — `srcDir` of `nuxt.config.*`, else `app/` when it holds Nuxt folders (Nuxt 4), else the project root (Nuxt 3).
notes — Nuxt layers in `extends`: what they add is not read (a line in the index).
Parsing — regular expressions, read-only, no node; routes added by modules or `pages:extend` hooks are not seen.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("frontend_map", Path(__file__).resolve().parents[1] / "frontend" / "map.py")
fm = importlib.util.module_from_spec(_spec)  # files, scripts, import resolution — the frontend part's
_spec.loader.exec_module(fm)

METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
NUXT_DIRS = ("pages", "components", "layouts", "middleware", "plugins", "composables", "app.vue")
PAGE_META = re.compile(r"\bdefinePageMeta\(\s*\{")
TAG = re.compile(r"<([A-Z][\w]*|[a-z][\w]*(?:-[\w]+)+)[\s/>]")
CALLED = re.compile(r"(?<![\w.$])([A-Za-z_$][\w$]*)\s*(?:<[^()<>]*>)?\(")
EXPORT_DEFAULT_FN = re.compile(r"^export\s+default\s+(?:async\s+)?function\b", re.M)


def src_dir(root: Path) -> str:
    """srcDir as a path prefix: `srcDir` of nuxt.config, else `app/` with Nuxt folders in it, else the root."""
    for p in sorted(root.glob("nuxt.config.*")):
        try:
            m = re.search(r"\bsrcDir\s*:\s*['\"]\.?/?([\w./-]*?)/?['\"]", p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            m = None
        if m:
            return m.group(1) + "/" if m.group(1) else ""
    return "app/" if any((root / "app" / d).exists() for d in NUXT_DIRS) else ""


def segment(seg: str, server: bool) -> str:
    """A file route segment: `[[id]]` → `:id?`, `[...slug]` → `:slug(.*)*` (server — `**`), `[id]` → `:id`."""
    seg = re.sub(r"\[\[(\w+)\]\]", r":\1?", seg)
    seg = re.sub(r"\[\.\.\.(\w*)\]", "**" if server else r":\1(.*)*", seg)
    return re.sub(r"\[(\w+)\]", r":\1", seg)


def page_route(inner: str) -> str:
    """`tariffs/[id]/edit.vue` → `/tariffs/:id/edit`; `(group)` folders and a trailing `index` dropped."""
    parts = [p for p in inner.rsplit(".", 1)[0].split("/") if not re.fullmatch(r"\(.*\)", p)]
    if parts and parts[-1] == "index":
        parts.pop()
    return "/" + "/".join(segment(p, False) for p in parts)


def server_route(inner: str, prefix: str) -> str:
    """`session/login.post.ts` under `server/api` → `POST /api/session/login`; no method suffix — ANY."""
    stem = inner.rsplit(".", 1)[0]
    method = "ANY"
    if "." in stem.rsplit("/", 1)[-1] and stem.rsplit(".", 1)[1].lower() in METHODS:
        stem, method = stem.rsplit(".", 1)[0], stem.rsplit(".", 1)[1].upper()
    parts = stem.split("/")
    if parts[-1] == "index":
        parts.pop()
    return f"{method} /" + "/".join(([prefix] if prefix else []) + [segment(p, True) for p in parts])


def page_target(rel: str, code: str, resolve, fsd_pages: tuple) -> str:
    """The route file's FSD page slice (the name it imports from it), `middleware` and `layout` of `definePageMeta`."""
    bits = []
    for m in re.finditer(r"\bimport\s*\{([^}]*)\}\s*from\s*['\"]([^'\"]+)['\"]", code):
        f = resolve(m.group(2), rel)
        if f and fsd_pages and f.startswith(fsd_pages):
            bits.append(m.group(1).split(",")[0].split(" as ")[-1].strip())
            break
    meta = PAGE_META.search(code)
    body = fm.block(code, meta.end() - 1) if meta else ""
    mw = re.search(r"\bmiddleware\s*:\s*(\[[^\]]*\]|['\"][\w.-]+['\"]|[^,\n}]+)", body)
    if mw:
        names = re.findall(r"['\"]([\w.-]+)['\"]", mw.group(1))
        bits.append("middleware: " + (", ".join(names) if names else "inline"))
    lay = re.search(r"\blayout\s*:\s*(false|['\"][\w-]+['\"])", body)
    if lay:
        bits.append("layout: " + ("none" if lay.group(1) == "false" else lay.group(1).strip("'\"")))
    return "; ".join(bits)


def pascal(s: str) -> str:
    return "".join(w[:1].upper() + w[1:] for w in re.split(r"[-_.]", s) if w)


def component_names(inner: str, prefix: bool) -> str:
    """Nuxt component name of a file under `components/`: folder prefix + file name, the repeated part dropped
    (`base/foo/Button.vue` → `BaseFooButton`, `tariffs/TariffsForm.vue` → `TariffsForm`); `index` — the folder's name."""
    parts = [pascal(p) for p in inner.rsplit(".", 1)[0].split("/")]
    if len(parts) > 1 and parts[-1] == "Index":
        parts.pop()
    name, dirs = parts[-1], parts[:-1] if prefix else []
    for i in range(len(dirs) + 1):
        if name.lower().startswith("".join(dirs[i:]).lower()):
            return "".join(dirs[:i]) + name
    return "".join(dirs) + name


def auto_links(src: str, srv: str, code_files: list, config: str) -> dict:
    """file → files it uses through Nuxt auto-imports: composables/utils called by name, components used as tags."""
    exported, comps = {}, {}
    for rel, text, code in code_files:
        for d, scope in ((src + "composables/", "app"), (src + "utils/", "app"), (srv + "utils/", "server")):
            inner = rel[len(d):] if rel.startswith(d) else None
            if inner is None or inner.count("/") > (1 if inner.endswith(("/index.ts", "/index.js")) else 0):
                continue
            names = [m.group(1) for m in fm.EXPORT_FN.finditer(code)] + [m.group(1) for m in fm.EXPORT_CONST.finditer(code)]
            names += [m.group(1) for m in re.finditer(r"^export\s+const\s+(\w+)\s*=", code, re.M)]
            if EXPORT_DEFAULT_FN.search(code):
                stem = Path(rel).stem if Path(rel).stem != "index" else Path(rel).parent.name
                names.append(re.sub(r"[-_](\w)", lambda x: x.group(1).upper(), stem))
            for n in set(names):
                exported.setdefault(scope, {}).setdefault(n, set()).add(rel)
    if not re.search(r"\bcomponents\s*:\s*\{\s*dirs\s*:\s*\[\s*\]", config) and not re.search(r"\bcomponents\s*:\s*false", config):
        prefix = not re.search(r"\bpathPrefix\s*:\s*false", config)
        for rel, _, _ in code_files:
            if rel.startswith(src + "components/") and rel.endswith(".vue"):
                comps.setdefault(component_names(rel[len(src + "components/"):], prefix), set()).add(rel)
    out = {}
    for rel, text, code in code_files:
        scope = "server" if rel.startswith(srv) else "app"
        names = exported.get(scope, {})
        own = set(re.findall(r"\bfunction\s+(\w+)", code))  # a definition is no call
        used = {f for n in set(CALLED.findall(code)) - own if len(names.get(n, ())) == 1 for f in names[n]}
        if rel.endswith(".vue") and comps:
            for t in set(TAG.findall(text)):
                n = pascal(t) if "-" in t else t
                n = n[4:] if n.startswith("Lazy") and n[4:] in comps else n
                if len(comps.get(n, ())) == 1:
                    used |= comps[n]
        used.discard(rel)
        if used:
            out[rel] = sorted(used)
    return out


def main():
    root = Path(sys.argv[1]).resolve()
    src = src_dir(root)
    srv = "server/" if (root / "server").is_dir() or not src else src + "server/"  # Nuxt 4 — rootDir/server, Nuxt 3 — srcDir/server
    all_files = list(fm.files(root))
    code_files = [(r, t, fm.fsd.strip_comments(fm.script(r, t))) for r, t in fm.app_files(all_files)]
    resolve = fm.Resolver(root, {r for r, _, _ in code_files}, src.rstrip("/"))  # `~/`, `@/` — srcDir
    fsd_roots = [r.relative_to(root).as_posix() for r in resolve.fsd_roots]
    fsd_pages = tuple(("" if r == "." else r + "/") + "pages/" for r in fsd_roots)
    config = ""
    for p in sorted(root.glob("nuxt.config.*")):
        try:
            config += fm.fsd.strip_comments(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            pass
    entries, globals_ = [], sorted(r for r, _, _ in code_files
                                   if r.startswith(src + "middleware/") and ".global." in Path(r).name and "/" not in r[len(src + "middleware/"):])
    for rel, text, code in code_files:
        name, top = Path(rel).name, rel.count("/")
        if rel.startswith(src + "pages/"):
            meta = PAGE_META.search(code)
            own = re.search(r"\bpath\s*:\s*['\"]([^'\"]+)['\"]", fm.block(code, meta.end() - 1)) if meta else None
            target = page_target(rel, code, resolve, fsd_pages)
            entries.append({"kind": "page", "name": own.group(1) if own else page_route(rel[len(src + "pages/"):]),
                            **({"target": target} if target else {}), "file": rel})
        for d, prefix in ((srv + "api/", "api"), (srv + "routes/", "")):
            if rel.startswith(d):
                entries.append({"kind": "http", "name": server_route(rel[len(d):], prefix), "file": rel})
        if rel.startswith(src + "middleware/") and rel.count("/") == (src + "middleware/").count("/"):
            stem = name.rsplit(".", 1)[0]
            entries.append({"kind": "middleware", "name": stem, "file": rel, "target":
                            f"global, order {globals_.index(rel) + 1} of {len(globals_)}" if rel in globals_ else "named — definePageMeta"})
        if rel.startswith(srv + "middleware/") and top == srv.count("/") + 1:
            entries.append({"kind": "middleware", "name": name.rsplit(".", 1)[0], "target": "server, every request", "file": rel})
        if rel.startswith(src + "plugins/") and (rel.count("/") == (src + "plugins/").count("/") or name.startswith("index.")):
            mode = "client" if ".client." in name else "server" if ".server." in name else "client and server"
            pre = ", enforce pre" if re.search(r"\benforce\s*:\s*['\"]pre['\"]", code) else ""
            entries.append({"kind": "plugin", "name": name.rsplit(".", 1)[0], "target": mode + pre, "file": rel})
        if rel.startswith(srv + "plugins/") and top == srv.count("/") + 1:
            entries.append({"kind": "plugin", "name": name.rsplit(".", 1)[0], "target": "nitro", "file": rel})
        if rel.startswith(src + "layouts/") and rel.endswith(".vue"):
            entries.append({"kind": "layout", "name": Path(rel).stem, "file": rel})
    e = re.escape(src)
    layout = [{"match": rf"^(?P<domain>{re.escape(srv)}(?:api|routes))/", "layer": "routes"}]
    if fsd_roots:
        layout.append({"match": rf"^(?P<domain>{e}pages)/", "layer": "routes"})
    else:  # domain folders: components/<domain>/ and pages/<domain>/ — one module, no FSD layers
        layout += [{"match": rf"^{e}components/(?P<domain>[\w-]+)/", "layer": "components"},
                   {"match": rf"^{e}pages/(?P<domain>[\w-]+)/", "layer": "pages"}]
    links = auto_links(src, srv, code_files, config)
    for rel, _, code in code_files:  # `~/x`, `@/x` imports — by srcDir (the frontend part does not guess it)
        for m in fm.fsd.IMPORTS.finditer(code):
            f = resolve(m.group(1), rel) if re.match(r"^[~@]/", m.group(1)) else None
            if f and f != rel and f not in links.setdefault(rel, []):
                links[rel].append(f)
    units = [{"file": f, "imports": used} for f, used in links.items() if used]
    ext = re.search(r"\bextends\s*:\s*(\[[^\]]*\]|['\"][^'\"]+['\"])", config)
    layers = len(re.findall(r"['\"][^'\"]+['\"]", ext.group(1))) if ext else 0
    notes = [f"nuxt.config extends {layers} Nuxt layer(s): their pages, middleware, plugins, components are not in the map — "
             "read the layer"] if layers else []
    print(json.dumps({"units": units, "entries": entries, "layout": layout, "inputs": list(fm.EXT), "notes": notes},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
