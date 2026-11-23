#!/usr/bin/env python3
"""A program stage's own test DB — slot `verify.test-db` of the backend direction (`tools/parallel/parallel.py setup`).

  testdb.py <main copy> <stage copy> <stage> [--create]

The integration run reads `TEST_DATABASE_URL` (slot `verify.integration-env` of the stack), a project keeps it in
`.env.test` (ignored, so a new worktree has none; a copied one would point two stages at one DB). From the main copy's
`.env.test`: the stage's DB name — `<main DB>_<stage>` (lower case, other characters `_`, at most 63 bytes — too long: the main
DB part cut, a short hash of the stage added — never the main DB itself); the stage copy's `.env.test` — the main one with that URL
(written when absent or still equal to the main one; a stage's own other value is kept; a committed `.env.test` — not
rewritten). Prints the name and the create
command (the password never printed). --create — creates it (a DB action: only on the user's «yes»; `postgres://` —
`createdb`, the password through `PGPASSWORD`; an existing DB — fine; another scheme — create it by hand).
No `.env.test` or no URL in it — said so, nothing written.
Exit: 0; 1 — the create failed.
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

FILE, VAR = ".env.test", "TEST_DATABASE_URL"
LINE = re.compile(rf"^([ \t]*(?:export[ \t]+)?{VAR}[ \t]*=[ \t]*)(['\"]?)([^'\"\s#]+)(['\"]?)(.*)$", re.M)  # one line: an empty value is not the next
MAX = 63  # PostgreSQL identifier length


def stage_name(db: str, stage: str) -> str:
    """`<db>_<stage>`, at most MAX bytes; too long — the main DB part is cut and a short hash of the stage keeps names of
    stages with a long common prefix apart; never equal to the main DB."""
    import hashlib  # noqa: PLC0415
    tail = re.sub(r"[^a-z0-9]+", "_", stage.lower()).strip("_") or "stage"
    name = f"{db}_{tail}"
    if len(name.encode()) > MAX:
        tail = f"{tail[:20]}_{hashlib.sha1(stage.encode()).hexdigest()[:8]}"
        room = MAX - len(tail.encode()) - 1
        head = db.encode()[:room].decode(errors="ignore").rstrip("_")
        name = f"{head}_{tail}"
    return name if name != db else f"{db[:MAX - 9]}_{hashlib.sha1(stage.encode()).hexdigest()[:8]}"


def no_query_password(query: str) -> str:
    """The query without `password=` (libpq accepts it there too)."""
    return "&".join(x for x in query.split("&") if x and not x.lower().startswith("password="))


def masked(url: str) -> str:
    p = urlsplit(url)
    host = p.netloc
    if "@" in host:
        user, _, hp = host.rpartition("@")
        host = user.split(":", 1)[0] + (":***" if ":" in user else "") + "@" + hp
    return urlunsplit((p.scheme, host, p.path, no_query_password(p.query), p.fragment))


def tracked(copy: Path, rel: str) -> bool:
    """The file is committed in the copy's git (then it is not rewritten: the stage's URL would land in Base)."""
    try:
        return subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=copy, capture_output=True).returncode == 0
    except OSError:
        return False


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--create"]
    if len(args) != 3:
        print(__doc__)
        return 2
    main_copy, copy, stage = Path(args[0]), Path(args[1]), args[2]
    src = main_copy / FILE
    text = src.read_text(encoding="utf-8") if src.is_file() else ""
    m = LINE.search(text)
    if not m:
        print(f"test DB: no {VAR} in {FILE} of the main copy — the stage sets its own")
        return 0
    url = m.group(3)
    p = urlsplit(url)
    db = unquote(p.path.lstrip("/"))
    if not db:
        print(f"test DB: {VAR} names no database — the stage sets its own")
        return 0
    name = stage_name(db, stage)
    new_url = urlunsplit((p.scheme, p.netloc, "/" + name, p.query, p.fragment))
    dst = copy / FILE
    if tracked(copy, FILE):
        print(f"test DB of {stage}: {FILE} is committed in the copy — not rewritten; set {VAR} to «{name}» in the "
              f"environment of the stage's checks")
        return 0
    have = dst.read_text(encoding="utf-8") if dst.is_file() else None
    own = LINE.search(have or "")
    if own and own.group(3) == new_url:
        print(f"test DB of {stage}: {name} — already in {dst}")
    elif have is None or have == text or (own and own.group(3) == url):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(LINE.sub(lambda x: f"{x.group(1)}{x.group(2)}{new_url}{x.group(4)}{x.group(5)}", have or text, count=1),
                       encoding="utf-8")
        print(f"test DB of {stage}: {name} — {VAR} in {dst}")
    else:
        print(f"test DB of {stage}: {dst} has its own {VAR} ({masked(own.group(3)) if own else 'none'}) — kept")
        return 0
    pg = p.scheme in ("postgres", "postgresql")
    userinfo, at, hostport = p.netloc.rpartition("@")
    query_pw = next((unquote(x.split("=", 1)[1]) for x in p.query.split("&") if x.lower().startswith("password=")), None)
    admin = urlunsplit((p.scheme, f"{userinfo.split(':', 1)[0]}@{hostport}" if at else p.netloc, p.path,
                        no_query_password(p.query), p.fragment))  # the main DB as the maintenance one; the password — PGPASSWORD
    cmd = ["createdb", f"--maintenance-db={admin}", name]
    print("create: " + (" ".join(shlex.quote(x) for x in cmd) if pg else f"by hand — a {p.scheme} DB «{name}»")
          + " (a DB action: on the user's «yes»)")
    if "--create" not in sys.argv[1:] or not pg:
        return 0
    password = unquote(p.password) if p.password else query_pw
    env = {**os.environ, **({"PGPASSWORD": password} if password else {})}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
        code, out = r.returncode, (r.stderr or r.stdout).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        code, out = 1, str(e)
    if code and "already exists" not in out:
        print(f"create failed (exit {code}): {out.replace(password or chr(0), '***')[-300:]}")
        return 1
    print(f"created {name}" if not code else f"{name} already exists")
    return 0


if __name__ == "__main__":
    sys.exit(main())
