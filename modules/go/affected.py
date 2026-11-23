#!/usr/bin/env python3
"""What a change affects in a Go project — slot `verify.affected` (tools/selfcheck/selfcheck.py).

  affected.py <project>   stdin — changed files (paths from the project root), stdout — JSON {"full", "reason", "commands"}

Affected packages — packages of changed .go files and of files a package reads (embed, testdata), and every package whose
tests or code import them directly or through other packages (`go list -deps -test`). A change of `go.mod`, `go.sum`,
`vendor/`, a file outside packages (except `*.md` and `docs/`) — full run: unknown input means everything, err only on
the side of extra. Changed packages whose changed .go files start goroutines or use `sync`/`atomic` — also `go test -race`
(`modules/go/checklist.md`, `#data-race`; needs cgo — without it the reason says so). Integration run (`DF_SELFCHECK_MODE=integration`) — the `verify.integration` slot commands with `./...`
replaced by the affected packages with integration tests (a `_test.go` file under the run's build tag; `go test` — only
them, other commands — every affected package); none — only the other commands (vet), «integration tests: none
affected — not required»; more than
`DF_INTEGRATION_FULL_OVER` (10) of them — a full run.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# concurrency in a file: a go statement, package sync or sync/atomic
CONCURRENT = re.compile(r"^\s*go\s+(func\b|[\w.]+\()|\b(sync|atomic)\.[A-Z]", re.M)
FULL_FILES = ("go.mod", "go.sum", "go.work", "go.work.sum")
FMT = "{{.ImportPath}}\t{{.Dir}}\t{{join .Deps \" \"}}\t{{join .EmbedFiles \" \"}} {{join .TestEmbedFiles \" \"}}"


def main():
    project = Path(sys.argv[1]).resolve()
    files = [f.strip() for f in sys.stdin if f.strip()]

    def full(reason):
        print(json.dumps({"full": True, "reason": reason}, ensure_ascii=False))

    if any(f in FULL_FILES or f.startswith("vendor/") for f in files):
        return full("dependencies changed (go.mod, go.sum, vendor)")
    tags = []  # integration run: imports of files with a build tag are visible only with the same tags
    if os.environ.get("DF_SELFCHECK_MODE") == "integration":
        for c in json.loads(os.environ.get("DF_VERIFY_COMMANDS") or "[]"):
            words = c.split()
            tags += [words[i + 1] for i, w in enumerate(words[:-1]) if w == "-tags"]
            tags += [w.split("=", 1)[1] for w in words if w.startswith("-tags=")]
    tag_args = ["-tags", ",".join(sorted(set(",".join(tags).split(","))))] if tags else []
    r = subprocess.run(["go", "list", "-e", "-test", *tag_args, "-f", FMT, "./..."], cwd=project,
                       capture_output=True, text=True)
    if r.returncode:
        return full(f"go list failed: {r.stderr.strip()[:200]}")
    pkgs = []  # (import path without the test suffix, dir from the root, deps, embed)
    for line in r.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        ip, d, deps, emb = parts
        # "p [p.test]" — test variant, "p_test [p.test]" — external test package, "p.test" — binary: all of it is package p
        ip = ip.split(" [", 1)[1].rstrip("]") if " [" in ip else ip
        pkgs.append((ip.removesuffix(".test"), os.path.relpath(d, project), set(deps.split()), emb.split()))
    by_dir = {}
    for ip, d, _, emb in pkgs:
        by_dir.setdefault(d, ip)
    hit, unknown = set(), []
    for f in files:
        if f.endswith(".md") or f.startswith("docs/"):
            continue
        d = os.path.dirname(f) or "."
        if f.endswith(".go") and d in by_dir:
            hit.add(by_dir[d])
            continue
        owner = next((by_dir[x] for x in sorted(by_dir, key=len, reverse=True)
                      if (f.startswith(x + "/testdata/") or (x == "." and f.startswith("testdata/")))), None)
        owner = owner or next((ip for ip, x, _, emb in pkgs if any(os.path.normpath(os.path.join(x, e)) == f for e in emb)), None)
        if owner:
            hit.add(owner)
        elif f.endswith(".go") and not (project / f).exists():
            return full(f"package deleted or file outside packages: {f}")  # go list no longer sees users of a deleted package
        else:
            unknown.append(f)
    if unknown:
        return full("check input unknown: " + ", ".join(unknown[:5]))
    if not hit:
        print(json.dumps({"full": False, "reason": "no changed packages", "commands": []}, ensure_ascii=False))
        return
    users = {ip for ip, _, deps, _ in pkgs if ip in hit or deps & hit}
    if not users:
        return full("affected packages not found in go list")  # a command without targets would check only the root
    targets = " ".join(sorted(users))
    if os.environ.get("DF_SELFCHECK_MODE") == "integration":
        verify = json.loads(os.environ.get("DF_VERIFY_COMMANDS") or "[]")
        if not verify or any("./..." not in c for c in verify):
            return full("verify.integration command without ./... — cannot substitute affected packages")
        over = int(os.environ.get("DF_INTEGRATION_FULL_OVER") or 10)
        dirs = {ip: d for ip, d, _, _ in pkgs}
        itg = sorted(ip for ip in users if tagged_tests(project / dirs[ip], tags))  # the time is theirs, not all importers'
        if not itg:  # nothing to test on the DB; the tagged build is still vetted
            print(json.dumps({"full": False, "commands": [c.replace("./...", targets) for c in verify if " test " not in f" {c} "],
                              "reason": f"integration tests: none affected — not required ({len(users)} affected packages "
                                        "without integration tests; only the tagged build vetted)"}, ensure_ascii=False))
            return
        if len(itg) > over:  # a shared file (entity, migration registry, test harness): one full run, counted as the full one
            return full(f"affected packages with integration tests N={len(itg)} > threshold {over} "
                        f"(selfcheck.integration_full_over; all affected {len(users)}) — one full integration run")
        print(json.dumps({"full": False, "reason": f"affected packages with integration tests N={len(itg)}, threshold {over} "
                                                   f"(all affected {len(users)}, changed {len(hit)})",
                          "commands": [c.replace("./...", " ".join(itg) if " test " in f" {c} " else targets)
                                       for c in verify]}, ensure_ascii=False))
        return
    go_files = " ".join(f for f in files if f.endswith(".go") and (project / f).exists())
    commands = [f"go build {targets}", f"go vet {targets}", f"go test -p ${{DF_CPUS:-2}} {targets}"]
    reason = f"affected packages: {len(users)} (changed {len(hit)})"
    race = sorted({by_dir[os.path.dirname(f) or "."] for f in go_files.split()
                   if (os.path.dirname(f) or ".") in by_dir and CONCURRENT.search((project / f).read_text(encoding="utf-8", errors="replace"))})
    if race and race_supported(project):
        commands.append(f"go test -race -p ${{DF_CPUS:-2}} {' '.join(race)}")
        reason += f"; -race: {len(race)}"
    elif race:
        reason += f"; -race not run — cgo unavailable (CGO_ENABLED=0 or no C compiler): {len(race)} packages with goroutines"
    if go_files:
        commands.append(f"gofmt -l {go_files} | sed 's/$/:1: not formatted (gofmt -l)/' | grep . && exit 1 || true")
    print(json.dumps({"full": False, "reason": reason, "commands": commands}, ensure_ascii=False))


def tagged_tests(folder: Path, tags: list[str]) -> bool:
    """The folder holds a `_test.go` file whose build expression names one of the run's tags positively
    (`//go:build integration`, not `//go:build !integration`)."""
    names = {t for x in tags for t in x.split(",") if t} or {"integration"}
    tag = re.compile(r"(?<![!\w.])(?:" + "|".join(map(re.escape, sorted(names))) + r")(?![\w.])")  # not `!integration`
    for f in folder.glob("*_test.go") if folder.is_dir() else []:
        try:
            head = f.read_text(encoding="utf-8", errors="replace")[:2000]
            if any(tag.search(m.group(1)) for m in re.finditer(r"^//go:build\s+(.*)$", head, re.M)):
                return True
        except OSError:
            continue
    return False


def race_supported(project: Path) -> bool:
    """`go test -race` needs cgo and a C compiler."""
    r = subprocess.run(["go", "env", "CGO_ENABLED", "CC"], cwd=project, capture_output=True, text=True)
    out = r.stdout.split()
    return r.returncode == 0 and len(out) == 2 and out[0] == "1" and shutil.which(out[1]) is not None


if __name__ == "__main__":
    main()
