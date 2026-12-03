#!/usr/bin/env python3
"""Short-path signs of a `/jdi` request (`approaches/process/role-chain.md`, «Request route», «Short path») — by files and text.

  route.py <project> [--files F ...] [--base REV] [--text TEXT | --text -]   (`-` — the request from stdin)

Files — those the orchestrator found by name (`grep`, no reading) and, with `--base`, the diff since REV (changed and new,
without task folders of either layout, `.jdi/`). Tests (`_test.go`, `*Test.php`, `test_*.py`, `*.spec.*`, `*.test.*`, `tests/`), texts
(`.md`, `.txt`) and dependency manifests do not count as code. Signs — a line each, `ok` or `BROKEN`; `(hard)` — a hard stop: `--short` does not
override it (migration, sensitive area, approval before code):
- files: more than 3 code files; none found — broken («search by names first»);
- module: code files in more than one module — a module of the project map (`tools/map/map.py`, the saved
  `.jdi/map/map.json`; missing in an installed project — built here once, not rebuilt when present: a domain module owning the file, or one owning a file of its directory, or the
  map's `layout` rules — stack module / domain, e.g. `Billing/Tariffs`); no map or no match — the nearest directory not
  named after a layer (`services`, `http`, …); migration files do not count (the migration sign);
- migration (hard): a `migration(s)/` path or `.sql`, or the request names a migration, table or column;
- api/event: a routes, controller, handler, consumer or event file, or the request asks for a new or changed contract: a new
  or added endpoint, route, API method or event (`новый метод API`, «добавить эндпоинт»), a removed, renamed or required
  field or parameter, a changed contract or format; a mere mention of an endpoint or path is not one (an optional response
  field — `role-chain.md`, «Short path»);
- dependency: a dependency manifest (`go.mod`, `composer.json`, `package.json`, `requirements*.txt`, `pyproject.toml`) or
  the request names a library or dependency;
- sensitive (hard): a path or the request touches an area of `approaches/process/security.md`, «Sensitive areas»
  (authorization, money, incoming integrations, secrets, personal data, files, CI and deploy) — words in English and Russian,
  owned data too («право», «своей парковки», «чужой»);
- approval (hard): the request names a new service or a new external system;
- route (hard; only with slot `route` of a project module, `core/modules.md`): a file under its `full` globs. Its `code`
  globs — files that count as code for `files` (texts too). Glob: `*` crosses `/`; a trailing `/` — everything under.
Not seen by the script (judgment of `/jdi`): a contract change, an owner-scoped access change hidden in a code file, the
developer's «small change» limit. A word match errs on the side of excess: in doubt — the larger route.
Review depth (`--review --base REV --task KEY [--fix-base FILE --findings F …]`; `core/principles.md#review-depth`): the
same signs over the task's own diff (since `git merge-base REV HEAD`; tests and texts alone — not a broken `files`) and
over the task's words — `{TASKS}/KEY/` `requirements.md`, `bug.md`, `state.md` and `--text` (a sensitive area named
there is a sign, as on the route); `threats.md` of the task — a sign; after a fix — `--fix-base` (the reviewed state: a file
written by `--save-state FILE` before the fix — hashes of the task's changed and new files) and `--findings` (the
findings' files): a code file whose content changed since then outside them — a sign
(`fix-scope`). Then `review: light — …` (no broken sign: [ERROR] fixes are accepted by the gates without a repeat
round) or `review: full — <signs>` (a round on the delta); exit 0 — light, 1 — full, 2 — bad arguments (no `--base`,
no `--task`, a bad revision, no state file; `--task`/`--fix-base`/`--findings` without `--review`).
`--save-state FILE` (with `--base REV`): write that state and exit 0.
Output: the signs, then `route: short` or `route: full — <broken signs>`, and `--short: allowed` or `--short: impossible:
<hard signs>`. Compact session (`approaches/process/models.md`, «Compact orchestrator»: the card of the config's `default`
in the model config has a window under `COMPACT_WINDOW`) — also `compact: ok` or, when a short-path sign is broken or the
code files exceed the `task_limit.files` of the `code` role's card, `compact: stop — small-window model (<window>): <reason>
— options: …` (exit 3). Exit: 0 — short, 1 — full, 2 — bad arguments, 3 — compact stop.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from fnmatch import fnmatchcase
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import workdir  # noqa: E402 — the task folder

TEST =re.compile(r"(_test\.go|Test\.php|(^|/)test_[^/]*\.py|_test\.py|\.(spec|test)\.[jt]sx?)$|(^|/)tests?/", re.I)
TEXT = re.compile(r"\.(md|txt|rst)$", re.I)
SKIP = re.compile("^(" + "|".join(map(re.escape, (*workdir.task_prefixes(), ".jdi/", ".claude/", ".opencode/"))) + ")")
LAYER_DIRS = {"services", "service", "repositories", "repository", "dto", "dtos", "enums", "controllers", "requests", "http",
              "models", "jobs", "events", "listeners", "resources", "entities", "exceptions", "contracts", "interfaces", "src",
              "admin", "api", "v1", "v2", "postgres", "mysql", "rabbit", "consumer", "commands", "queries", "mapper", "mappers", "migrations", "migration",
              "domain", "domains", "workflows", "infrastructure", "entrypoints", "internal", "app", "modules", "providers"}
MIGRATION_PATH = re.compile(r"(^|/)(migrations?|database/migrations)/|\.sql$", re.I)
MIGRATION_TEXT = re.compile(r"migrat|миграц|alter table|new (table|column)|нов\w* (таблиц|колонк|пол[еяю] в (таблиц|бд))", re.I)
API_PATH = re.compile(r"(^|/)routes?(\.\w+|/)|Controller\.php$|(^|/)handler\.go$|consumer|(^|/)events?/|Event\.php$", re.I)
ADJ = r"(?:\w+(?:ый|ий|ой|ая|яя|ую|юю|ое|ее) ){0,2}"  # Russian adjectives between a verb and the noun: «новый админский»
API_TEXT = re.compile(
    r"\bnew (?:\w+ )?(?:endpoint|route|api|event|webhook)|\b(?:add|create|expose)\w* (?:an? |the )?(?:new )?(?:\w+ )?(?:endpoint|route|api method|event)\b|"
    r"\b(?:remove|delete|drop|rename)\w* (?:\w+ ){0,3}(?:endpoint|route|field|parameter)s?\b|\b(?:required|mandatory) (?:field|parameter)|"
    r"\bchang\w* (?:\w+ ){0,2}(?:contract|response format|request format)|\bbreaking\b|"
    rf"нов\w* {ADJ}(?:эндпоинт|ручк|роут|маршрут|api|событ|вебхук)|(?:добав|созда|завест|завод)\w* {ADJ}(?:эндпоинт|ручк|роут|маршрут|событ)|"
    r"(?:нов|добав|созда)\w* (?:\w+ )?метод\w* (?:\w+ ){0,2}api\b|(?:удал|переимен)\w* (?:\w+ ){0,3}(?:эндпоинт|ручк|роут|маршрут|пол[еяюь]|пар[аы]метр)|"
    r"обязательн\w* (?:пол[еяю]|пар[аы]метр)|измен\w* (?:\w+ ){0,2}(?:контракт|формат\w* (?:ответа|запроса))|несовместим", re.I)
DEP_PATH = re.compile(r"(^|/)(go\.mod|composer\.json|package\.json|requirements[^/]*\.txt|pyproject\.toml|Gemfile|Cargo\.toml)$")
DEP_TEXT = re.compile(r"\b(librar(y|ies)|dependenc(y|ies)|package)\b|библиотек|зависимост|пакет", re.I)
SENSITIVE_PATH = re.compile(r"auth|login|passw|token|secret|jwt|session|otp|permission|(^|/|_)roles?(/|_|\.)|middleware|payment|"
                            r"refund|charge|balance|fiscal|webhook|callback|upload|download|personal|(^|/)\.env|Dockerfile|"
                            r"\.gitlab-ci|(^|/)\.github/|deploy|signature|crypt", re.I)
SENSITIVE_TEXT = re.compile(r"\b(auth\w*|login|password|token|secret|jwt|session|otp|permissions?|roles?|access rights|owner\w*|tenant|"
                            r"someone else's|money|"
                            r"payment|refund|charge|balance|fiscal\w*|webhook|callback|partner api|signature|personal data|"
                            r"phone|iin|license plate|biometric\w*|bank card|upload|download|file path|ci|deploy)\b|авториз|"
                            r"аутентиф|парол|токен|секрет|прав\w* доступ|\bправ(о|а|ом|ами)?\b|\bдоступ(а|у|ом|е)?\b|\bрол[ьияе]|владел|"
                            r"тенант|\bсво(ей|его|их|ему|ими) (парковк|организац|компани|тариф)|\bчуж(ой|ая|ое|ие|их|ого|ую)\b|"
                            r"\bден(ьг|ег|еж)|оплат|плат[её]ж|возврат|"
                            r"списан|баланс|фискал|вебхук|колб[эе]к|подпис|персональн|телефон|иин|госномер|биометр|"
                            r"банковск\w* карт|загрузк\w* файл|выгрузк|деплой", re.I)
APPROVAL_TEXT = re.compile(r"new (service|external system|integration|protocol)|нов\w* (сервис|внешн\w* систем|интеграц|протокол)", re.I)


def module_of(path: str) -> str:
    """The nearest directory not named after a layer, lower case without a trailing `s` (`Tariffs` ≈ `tariff`)."""
    for part in reversed(Path(path).parts[:-1]):
        name = part.lower()
        if name not in LAYER_DIRS:
            return name.rstrip("s")
    return "."


MODELS_DIR = Path(__file__).resolve().parents[1] / "models"


def compact_stop(project: Path, res: list[tuple[str, bool, bool, str]], code: int) -> str | None:
    """None — not a compact session; else the `compact:` line (`models.md`, «Compact orchestrator»)."""
    sys.path.insert(0, str(MODELS_DIR))
    import models  # noqa: E402 — the model config's owner
    if not models.config_path(project).is_file():
        return None
    m = models.Models(project)
    session = m.session_model()
    card = m.card(session) if session else None
    if not models.compact(card):
        return None
    reasons = [n for n, b, _, _ in res if b]
    limit = ((m.card(m.model_of("code") or "") or {}).get("task_limit") or {}).get("files")
    if models.pos_int(limit) and code > limit:
        reasons.append(f"{code} code files over task_limit {limit}")
    if not reasons:
        return f"compact: ok — small-window model ({card['context_tokens']}): short path"
    return (f"compact: stop — small-window model ({card['context_tokens']}): {', '.join(reasons)} — options: split the task, "
            "a model with a larger window or hybrid (`install.sh --hybrid`), do it by hand")


MAP_TOOL = Path(__file__).resolve().parents[1] / "map" / "map.py"


def ensure_map(project: Path | None):
    """No saved map in an installed project (`.jdi/` exists) — build it once (`map.py build`; no slot — nothing)."""
    if not project or (project / ".jdi" / "map" / "map.json").is_file() or not (project / ".jdi").is_dir():
        return
    try:
        subprocess.run([sys.executable, str(MAP_TOOL), "build", str(project)], capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        pass


class ModuleMap:
    """File → module label by the saved project map: domain modules' files, their directories, `layout` rules."""

    def __init__(self, project: Path | None):
        self.owner, self.dirs, self.rules = {}, {}, []
        ensure_map(project)
        self.found = bool(project) and (project / ".jdi" / "map" / "map.json").is_file()
        try:
            data = json.loads((project / ".jdi" / "map" / "map.json").read_text(encoding="utf-8")) if project else {}
        except (OSError, ValueError):
            data = {}
        for mid, m in (data.get("modules") or {}).items():
            if not isinstance(m, dict) or not m.get("domain"):
                continue  # a directory module of the map — the folder heuristic is as good
            for files in (m.get("layers") or {}).values():
                for f in files:
                    self.owner[f] = mid
                    self.dirs.setdefault(str(Path(f).parent), set()).add(mid)
        for r in data.get("layout") or []:
            try:
                self.rules.append(re.compile(r["match"]))
            except (re.error, KeyError, TypeError):
                pass

    def label(self, path: str) -> str:
        if path in self.owner:
            return self.owner[path]
        near = self.dirs.get(str(Path(path).parent), set())
        if len(near) == 1:
            return next(iter(near))
        for rx in self.rules:
            m = rx.search(path)
            g = m.groupdict() if m else {}
            if g.get("module"):
                return "/".join(x for x in (g.get("root"), g.get("domain"), g.get("module")) if x)
        return module_of(path)


class BadBase(Exception):
    """`--base` is not a revision of the project's git."""


def state(project: Path, files: list[str]) -> dict[str, str]:
    """{file: content hash} of the files (a deleted one — "-"): what the fix check compares."""
    out = {}
    for f in sorted(set(files)):
        path = project / f
        out[f] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "-"
    return out


def diff_files(project: Path, base: str, merge_base: bool = False) -> list[str]:
    """Changed and new files since `base`; `merge_base` — since `git merge-base base HEAD` (the task's own diff)."""
    if merge_base:
        mb = subprocess.run(["git", "merge-base", base, "HEAD"], cwd=project, capture_output=True, text=True)
        if mb.returncode == 0 and mb.stdout.strip():
            base = mb.stdout.strip()
    out = subprocess.run(["git", "diff", "--name-only", base], cwd=project, capture_output=True, text=True)
    if out.returncode:
        raise BadBase(f"route.py: --base {base}: {out.stderr.strip()}")
    new = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=project, capture_output=True, text=True)
    return out.stdout.split() + new.stdout.split()


MODULES_TOOLS = Path(__file__).resolve().parents[1] / "modules"


def slot_files(project: Path, slot: str) -> list[Path]:
    """Files of a file slot over the project modules and their chains, each once; a broken chain — that module skipped."""
    sys.path.insert(0, str(MODULES_TOOLS))
    from manifest import project_slot_files  # noqa: PLC0415 — the module list's owner
    return project_slot_files(project, slot)


@lru_cache(maxsize=None)
def route_slot(project: Path | None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(`full`, `code`) globs of slot `route` over the project modules; no slot — empty. ValueError — a broken file
    (not skipped: a lost list would let a protected path through the short route)."""
    if project is None or not (project / ".jdi").is_dir():
        return (), ()
    full, code = [], []
    for f in slot_files(project, "route"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not all(isinstance(data.get(k, []), list) for k in ("full", "code")):
                raise ValueError('expected {"full": [glob], "code": [glob]}')
        except (OSError, ValueError) as e:
            raise ValueError(f"route.py: slot route {f}: {e}") from None
        full += [g for g in data.get("full", []) if isinstance(g, str) and g not in full]
        code += [g for g in data.get("code", []) if isinstance(g, str) and g not in code]
    return tuple(full), tuple(code)


def under(path: str, globs) -> bool:
    """`path` matches a glob (`*` crosses `/`) or lies under a `dir/` one."""
    return any(path.startswith(g) if g.endswith("/") else fnmatchcase(path, g) for g in globs)


def code_files(files: list[str], project: Path | None = None) -> list[str]:
    """Files that count as code: not skipped; not tests, texts or dependency manifests — unless slot `route` `code` names them."""
    code = route_slot(project)[1]
    return sorted({f for f in files if not SKIP.match(f) and (under(f, code) or (
        not TEST.search(f) and not TEXT.search(f) and not DEP_PATH.search(f)))})


def signs(files: list[str], text: str, project: Path | None = None) -> list[tuple[str, bool, bool, str]]:
    """[(sign, broken, hard, detail)]."""
    files = sorted({f for f in files if not SKIP.match(f)})
    code = code_files(files, project)
    full = route_slot(project)[0]
    mm = ModuleMap(project)
    mods = sorted({mm.label(f) for f in code if not MIGRATION_PATH.search(f)})  # a migration — its own (hard) sign
    hits = lambda rx: [f for f in files if rx.search(f)]  # noqa: E731
    words = lambda rx: sorted({m.group(0).strip() for m in rx.finditer(text)})  # noqa: E731
    mig, api, dep, sens = hits(MIGRATION_PATH), hits(API_PATH), hits(DEP_PATH), hits(SENSITIVE_PATH)
    tw = {k: words(rx) for k, rx in (("mig", MIGRATION_TEXT), ("api", API_TEXT), ("dep", DEP_TEXT), ("sens", SENSITIVE_TEXT),
                                      ("appr", APPROVAL_TEXT))}
    detail = lambda fs, ws: "; ".join(x for x in (", ".join(fs[:5]), ", ".join(f"«{w}»" for w in ws[:5])) if x)  # noqa: E731
    routed = [f for f in files if under(f, full)]
    return [
        ("files", not code or len(code) > 3, False,
         f"{len(code)} code" + (f" (+{len(files) - len(code)} tests/texts)" if len(files) > len(code) else "")
         + (": " + ", ".join(code[:6]) if code else " — none found: search by names first")),
        ("module", len(mods) > 1, False, (", ".join(mods) or "—") + ("" if mm.found or not code else " (folder names: no project map)")),
        ("migration", bool(mig or tw["mig"]), True, detail(mig, tw["mig"])),
        ("api/event", bool(api or tw["api"]), False, detail(api, tw["api"])),
        ("dependency", bool(dep or tw["dep"]), False, detail(dep, tw["dep"])),
        ("sensitive", bool(sens or tw["sens"]), True, detail(sens, tw["sens"])),
        ("approval", bool(tw["appr"]), True, detail([], tw["appr"])),
    ] + ([("route", bool(routed), True, detail(routed, []))] if full else [])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Short-path signs of a /jdi request")
    ap.add_argument("project")
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--base")
    ap.add_argument("--text", default="")
    ap.add_argument("--review", action="store_true", help="review depth of the --base diff instead of the route")
    ap.add_argument("--task", help="with --review: the task key (its threats.md and texts — risk)")
    ap.add_argument("--fix-base", help="with --review: the reviewed state before the fix (a --save-state file)")
    ap.add_argument("--save-state", help="with --base: write the state of the task diff to this file and exit")
    ap.add_argument("--findings", nargs="*", default=None, help="with --fix-base: the findings' files")
    a = ap.parse_args(argv)
    project = Path(a.project).resolve()
    if not project.is_dir():
        print(f"route.py: no directory {project}")
        return 2
    try:
        route_slot(project)
    except ValueError as e:
        print(e)
        return 2
    text = sys.stdin.read() if a.text == "-" else a.text
    files = [Path(f).resolve().relative_to(project).as_posix() if Path(f).is_absolute() else f for f in a.files]
    if a.save_state:
        if not a.base:
            print("route.py: --save-state needs --base (the task diff)")
            return 2
        try:
            changed = diff_files(project, a.base, merge_base=True)
        except BadBase as e:
            print(e)
            return 2
        Path(a.save_state).write_text(json.dumps(state(project, changed), indent=1), encoding="utf-8")
        print(f"state: {len(changed)} files → {a.save_state}")
        return 0
    if a.review and (not a.base or not a.task):
        print("route.py: --review needs --base (the task diff) and --task (its key)")
        return 2
    if not a.review and (a.task or a.fix_base or a.findings is not None):
        print("route.py: --task, --fix-base, --findings — only with --review")
        return 2
    if (a.fix_base is None) != (a.findings is None):
        print("route.py: --fix-base and --findings go together")
        return 2
    if a.review:
        try:
            task_dir = workdir.task_dir(project, a.task.strip("/"))
        except ValueError as e:
            print(f"route.py: --task: {e}")
            return 2
    try:
        if a.base:
            files += diff_files(project, a.base, merge_base=a.review)
    except BadBase as e:
        print(e)
        return 2
    fixed = []
    if a.fix_base is not None:
        try:
            before = json.loads(Path(a.fix_base).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"route.py: --fix-base {a.fix_base!r}: no state file (write it before the fix: --save-state)")
            return 2
        now = state(project, list(before) + files)
        fixed = code_files([f for f in set(before) | set(now) if before.get(f, "-") != now.get(f, "-")], project)
    if a.review:
        for name in ("requirements.md", "bug.md", "state.md"):
            if (task_dir / name).is_file():
                text += "\n" + (task_dir / name).read_text(encoding="utf-8", errors="replace")
    res = signs(files, text, project)
    if a.review:
        if not code_files(files, project):  # tests or texts alone — the review is still short
            res = [(n, False if n == "files" else b, h, d) for n, b, h, d in res]
        threats = (task_dir / "threats.md").is_file()
        res.append(("threats", threats, True, (task_dir / "threats.md").relative_to(project).as_posix() if threats else ""))
        if a.fix_base is not None:
            allowed = {f.strip("/") for f in a.findings}
            outside = [f for f in fixed if f not in allowed]
            res.append(("fix-scope", bool(outside), True, ("outside the findings' files: " + ", ".join(outside[:5])) if outside else ""))
    for name, broken, hard, info in res:
        print(f"- {name}: {'BROKEN' + (' (hard)' if hard else '') if broken else 'ok'}" + (f" — {info}" if info else ""))
    broken = [n for n, b, _, _ in res if b]
    if a.review:
        print("review: light — one round: [ERROR] fixes in the findings' files are accepted by the gates, no repeat round"
              if not broken else f"review: full — {', '.join(broken)}")
        return 1 if broken else 0
    hard = [n for n, b, h, _ in res if b and h]
    print("route: short" if not broken else f"route: full — {', '.join(broken)}")
    print("--short: allowed" if not hard else f"--short: impossible: {', '.join(hard)}")
    stop = compact_stop(project, res, len(code_files(files, project)))
    if stop:
        print(stop)
        if stop.startswith("compact: stop"):
            return 3
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
