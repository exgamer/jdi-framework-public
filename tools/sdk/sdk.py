#!/usr/bin/env python3
"""«Ask the SDK»: a symbol of a library — by the version the project actually uses, from the library source itself.

  sdk.py <project> find <Symbol> [--package P] [--all] [--sub DIR]
      signature, first doc line, package, version, file:line; forms: `Name`, `Type.Method` (Go), `Class::method` (PHP),
      `pkg.Name` (Go, last import segment); exact case first, then any case; up to 10, the rest — a count
  sdk.py <project> search "<words>" [--package P] [--all] [--sub DIR] [--limit N]
      symbols whose name and doc fit the words (name words weigh more), best first, up to N (10)
  sdk.py <project> packages [--all] [--sub DIR]
      the packages the commands read: name, version, where (no index read)

Source: Go — `go.mod` of the project (or `--sub`): requires (`// indirect` — on a miss those of the owner of a direct one,
`host/owner`: an SDK part the project gets through another; all — `--all`), `replace` (a local dir or
another module), sources from the module cache (`go env GOMODCACHE`; not there — «not in cache: go mod download»);
PHP — `composer.lock` and `vendor/<name>`: every installed package (a framework often comes through an SDK, not named in
`composer.json`), `packages-dev` — only those named in `composer.json` (all — `--all`).
`--package P` — only packages whose name starts with P (`github.com/exgamer/gosdk-`, `<vendor>/`). Any library: SDK, gin,
<vendor>/<package>, laravel/framework. The index of a package version — once, in `~/.cache/jdi/sdk/` (Go — `tools/sdk-ref/goref -json`,
PHP — `tools/sdk-ref/phpref.py --json`); a local replace dir — read each time.
Exit: 0 — found, 1 — not found (say so: a symbol in neither the source nor the reference does not exist), 2 — not run
(no go.mod/composer.lock, no `go`, nothing in the cache) — the reference of the stack module, as before.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
CACHE = Path.home() / ".cache" / "jdi" / "sdk"
GOREF = DF / "tools" / "sdk-ref" / "goref"
PHPREF = DF / "tools" / "sdk-ref" / "phpref.py"
LIMIT = 10


def fail(msg: str, code: int = 2):
    print(msg)
    sys.exit(code)


def tool_hash(*paths: Path) -> str:
    h = hashlib.sha1()
    for p in paths:
        for f in sorted(p.rglob("*") if p.is_dir() else [p]):
            if f.is_file() and f.suffix in (".go", ".py", ".mod"):
                h.update(f.read_bytes())
    return h.hexdigest()[:10]


# ---- Go

def go_env(key: str) -> str | None:
    if not shutil.which("go"):
        return None
    r = subprocess.run(["go", "env", key], capture_output=True, text=True)
    return r.stdout.strip() or None


def escape(path: str) -> str:
    """Module cache path form: an upper-case letter — `!` and the letter in lower case."""
    return re.sub(r"[A-Z]", lambda m: "!" + m.group(0).lower(), path)


def go_packages(root: Path, every: bool) -> list[dict]:
    text = (root / "go.mod").read_text(encoding="utf-8")
    req, rep = [], {}
    block = None
    for raw in text.splitlines():
        line = raw.split("//")[0].strip()
        indirect = "// indirect" in raw
        if block:
            if line == ")":
                block = None
                continue
            words = line.split()
        else:
            m = re.match(r"^(require|replace)\s*(\(?)\s*(.*)$", line)
            if not m:
                continue
            if m.group(2):
                block = m.group(1)
                continue
            line_kind, words = m.group(1), m.group(3).split()
        kind = block or line_kind
        if kind == "require" and len(words) >= 2:
            req.append((words[0], words[1], indirect))
        elif kind == "replace" and "=>" in words:
            i = words.index("=>")
            rep[words[0]] = words[i + 1:]
    cache = go_env("GOMODCACHE")
    out = []
    for mod, ver, indirect in req:
        target = rep.get(mod)
        if target and (target[0].startswith(".") or target[0].startswith("/")):
            out.append({"name": mod, "version": "local", "dir": (root / target[0]).resolve(), "lang": "go", "indirect": indirect})
            continue
        if target and len(target) >= 2:
            mod_src, ver = target[0], target[1]
        else:
            mod_src = mod
        d = Path(cache) / f"{escape(mod_src)}@{escape(ver)}" if cache else None
        out.append({"name": mod, "version": ver, "dir": d, "lang": "go", "indirect": indirect})
    return out if every else [p for p in out if not p["indirect"]] + [dict(p, later=True) for p in out if p["indirect"]]


def goref_bin() -> Path | None:
    if not shutil.which("go"):
        return None
    out = CACHE / "bin" / f"goref-{tool_hash(GOREF)}"
    if not out.is_file():
        out.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["go", "build", "-o", str(out), "."], cwd=GOREF, capture_output=True, text=True,
                           env=dict(os.environ, GOWORK="off", GOFLAGS=""))
        if r.returncode:
            return None
    return out


# ---- PHP

def php_packages(root: Path, every: bool) -> list[dict]:
    lock = json.loads((root / "composer.lock").read_text(encoding="utf-8"))
    named = set()
    if (root / "composer.json").is_file():
        meta = json.loads((root / "composer.json").read_text(encoding="utf-8"))
        named = set(meta.get("require", {})) | set(meta.get("require-dev", {}))
    out = []
    for p in lock.get("packages", []) + [p for p in lock.get("packages-dev", []) if every or p["name"] in named]:
        out.append({"name": p["name"], "version": p.get("version", ""), "dir": root / "vendor" / p["name"], "lang": "php"})
    return out


# ---- index

def index(pkg: dict) -> tuple[list[dict] | None, str]:
    """(records, why not) of one package version."""
    d = pkg["dir"]
    if d is None or not Path(d).is_dir():
        hint = "go mod download" if pkg["lang"] == "go" else "composer install"
        return None, f"not in cache: {pkg['name']}@{pkg['version']} ({hint})"
    local = pkg["version"] == "local"
    tool = tool_hash(GOREF) if pkg["lang"] == "go" else tool_hash(PHPREF)
    key = CACHE / pkg["lang"] / f"{escape(pkg['name']).replace('/', '%')}@{pkg['version']}-{tool}.jsonl"
    if not local and key.is_file():
        return [json.loads(l) for l in key.read_text(encoding="utf-8").splitlines() if l], ""
    if pkg["lang"] == "go":
        exe = goref_bin()
        if exe is None:
            return None, "no `go` to read Go sources"
        r = subprocess.run([str(exe), "-json", str(d)], capture_output=True, text=True)
    else:
        r = subprocess.run([sys.executable, "-I", str(PHPREF), "--json", str(d)], capture_output=True, text=True)
    if r.returncode:
        return None, f"{pkg['name']}: index not built: {r.stderr.strip()[:200]}"
    if not local:
        key.parent.mkdir(parents=True, exist_ok=True)
        key.write_text(r.stdout, encoding="utf-8")
    return [json.loads(l) for l in r.stdout.splitlines() if l], ""


def words(text: str) -> list[str]:
    parts = re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+|[^\W\dA-Za-z_]+", text)
    return [w.lower().removesuffix("s") if len(w) > 3 else w.lower() for w in parts]


def found_by_name(recs: list[tuple[dict, dict]], q: str) -> list[tuple[dict, dict]]:
    def fits(r, same):
        name = r["name"] if same else r["name"].lower()
        query = q if same else q.lower()
        last = name.split(".")[-1].split("::")[-1]
        if name == query or last == query:
            return True
        if "." in query and r.get("pkg"):  # pkg.Name: the last import segment
            seg, _, sym = query.rpartition(".")
            pkg = r["pkg"] if same else r["pkg"].lower()
            return pkg.rsplit("/", 1)[-1] == seg and (name == sym or name.startswith(sym + "."))
        return False
    exact = [x for x in recs if fits(x[1], True)]
    return exact or [x for x in recs if fits(x[1], False)]


def ranked(recs: list[tuple[dict, dict]], q: str) -> list[tuple[dict, dict]]:
    want = [w for w in words(q) if len(w) > 1]
    scored = []
    for pkg, r in recs:
        nw, dw = set(words(r["name"])), set(words(r.get("doc", "")))
        hit = [w for w in want if w in nw or w in dw]
        if want and len(hit) * 2 >= len(want):
            scored.append((len(hit), sum(3 if w in nw else 1 for w in hit) - (r["kind"] == "value"), pkg, r))
    top = max((n for n, *_ in scored), default=0)
    scored = [x for x in scored if x[0] == top]  # all words fit somewhere — only those; else the best partial fit
    scored.sort(key=lambda x: (-x[1], len(x[3]["name"])))
    return [(p, r) for _, _, p, r in scored]


def show(hits: list[tuple[dict, dict]], limit: int):
    for pkg, r in hits[:limit]:
        doc = f" — {r['doc']}" if r.get("doc") else ""
        print(f"{r['sig']}{doc}")
        where = f" · {r['pkg']}" if r.get("pkg") and r["pkg"] not in r["sig"] else ""
        print(f"  {pkg['name']}@{pkg['version']}{where} · {r['file']}:{r['line']}")
    if len(hits) > limit:
        print(f"… {len(hits) - limit} more — narrow: --package <prefix> or a fuller name")


def main(argv: list[str]) -> int:
    opts = {"--package": None, "--sub": None, "--limit": str(LIMIT)}
    flags, rest = set(), []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in opts and i + 1 < len(argv):
            opts[a] = argv[i + 1]
            i += 2
            continue
        if a == "--all":
            flags.add(a)
        else:
            rest.append(a)
        i += 1
    if len(rest) < 2 or rest[1] not in ("find", "search", "packages") or (rest[1] != "packages" and len(rest) != 3):
        fail(__doc__)
    root = Path(rest[0]).resolve() / (opts["--sub"] or ".")
    every = "--all" in flags
    if (root / "go.mod").is_file():
        pkgs = go_packages(root, every)
    elif (root / "composer.lock").is_file():
        pkgs = php_packages(root, every)
    else:
        fail(f"not run: no go.mod or composer.lock in {root} (--sub for a subproject) — check against the stack module reference")
    if opts["--package"]:
        pkgs = [p for p in pkgs if p["name"].startswith(opts["--package"])]
    later = [p for p in pkgs if p.get("later")]  # Go `// indirect`: read on a miss, those of a direct one's owner
    pkgs = [p for p in pkgs if not p.get("later")]
    if not pkgs and later:  # `--package` names only indirect ones — read them
        pkgs, later = [dict(p, later=False) for p in later], []
    if not pkgs:
        fail(f"not run: no packages{' starting with ' + opts['--package'] if opts['--package'] else ''} in {root}")
    if rest[1] == "packages":
        for p in pkgs:
            print(f"{p['name']} {p['version']} {p['dir'] if p['dir'] and Path(p['dir']).is_dir() else '— not in cache'}")
        return 0
    def read(group):
        recs, missing = [], []
        for p in group:
            got, why = index(p)
            if got is None:
                missing.append(why)
                continue
            recs += [(p, r) for r in got]
        return recs, missing

    recs, missing = read(pkgs)
    q = rest[2]
    hits = (found_by_name(recs, q) if rest[1] == "find" else ranked(recs, q)) if recs else []
    owners = {"/".join(p["name"].split("/")[:2]) for p in pkgs}  # host/owner: an SDK family pulls its own parts in
    kin = [p for p in later if "/".join(p["name"].split("/")[:2]) in owners]
    if not hits and kin:  # a type of an SDK part the project gets only through another (pagination of a DB core)
        more, miss2 = read(kin)
        recs, missing, pkgs = recs + more, missing + miss2, pkgs + kin
        hits = found_by_name(more, q) if rest[1] == "find" else ranked(more, q)
        if hits:
            print(f"found in an indirect dependency (`// indirect` in go.mod) of the same owner — the project gets it "
                  f"through {', '.join(sorted({p['name'] for p in pkgs if not p.get('later')})[:3])}")
    for m in missing[:5]:
        print(m)
    if len(missing) > 5:
        print(f"… {len(missing) - 5} more not read")
    if not recs:
        fail("not run: no package source read — check against the stack module reference")
    if not hits:
        n = len(pkgs) - len(missing)
        rest_ind = len(later) - len(kin)
        print(f"not found: «{q}» in {n} package(s) of the project versions — absent from the library source of that version: it does not exist (check the spelling, try `search`)"
              + (f"; {rest_ind} other indirect dependencies not read — `--all`" if rest_ind else ""))
        return 1
    show(hits, int(opts["--limit"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
