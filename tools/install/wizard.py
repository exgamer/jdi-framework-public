#!/usr/bin/env python3
"""Install wizard — called by `install.sh` before the copy; the clone this script runs from is the source.

  wizard.py <project> [--yes] [--lang L] [--runtime a,b|all] [--directions a,b] [--stack x,y] [--extras a,b] [--org NAME]
                      [--model NAME --model-url URL] [--hybrid --local-roles a,b --cloud-model NAME] [--pick] [--cloud]
                      [--session-model]
                      [--role-models r=m,… --default-model NAME --ladder a,b] [--stats-dir DIR] [--warn-line on|off]
  wizard.py <project> --describe   — JSON for a front end (`tools/install/ui.py`): the steps' options from the manifests
                                     (modules of fetched packs — with `pack`), current values, detection, installed version;
                                     writes nothing

Steps: language, environment, directions, stack, organization/hosting/IDE, models, shared task statistics, summary →
confirm → write →
requirements: programs the planned modules need (`tools/install/doctor.py`); in a terminal — install per tool on «y»,
otherwise (`--yes`, piped input) — the commands only.
Writes `.jdi/modules.json` (other keys kept), `.jdi/settings.json` (`language`), `.jdi/models.json` and cards in
`.jdi/models/`; a model address — only in `.jdi/models.local.json`, the shared task statistics folder (`--stats-dir`,
`tools/metrics/stats.py`; empty — off) — only in `.jdi/settings.local.json` (both not in git; the folder is created).
Lists come from manifests: directions — `kind: direction` not required by another direction, label `title`,
preselect — `suggest` globs and chains of detected stacks; stacks — `kind: stack` with the direction in the chain;
extras — `host`/`nav`/`test`/`tracker`/`design`/`tool` (`default` ones — only with a code direction or stack; a direction with its own role
chain — not code even with a stack; a design module — preselected by its `suggest` globs; on a first setup — also the
`recommends` of the chains of the chosen directions and stacks; a repeat run with `design` listed without a surface
module — the recommended design surface module), organization — `org`.
Repeated run: current values are the defaults, the user picks what to change.
UI: arrows/space/enter in a terminal; numbered input when stdin or stdout is not a TTY, `TERM=dumb` or Windows;
end of input — defaults for the rest. `--yes` (or flags only) — no questions: flags, else current, else detect.
`--stack` keeps a listed stack that builds on a flagged one (`gosdk-github` on `go`): a flag replaces only what it names.
`--extras` — hosting / IDE / tests / tracker / design / tool modules (the whole list, `''` — none), `--org` — organization module (`none` — none),
`--cloud` — models: no model config (removed) — the runtime default (slot `model.default`; Claude Code — sonnet → opus by
plan row size), a runtime without one — the environment's model. A new project whose every runtime has a default gets it
written as `.jdi/models.json` (the preset «Cloud by task size»); a repeated run keeps what is there.
`--session-model` (interactive — «Session model») — `.jdi/models.json` `{"mode": "session"}`: every role on the environment's
model, no runtime default, launches name no model (a gateway with one model, no opus access).
`--warn-line on|off` — the red chat warning status line (`.jdi/settings.json` `warn_line`, default on — only `false` turns it
off; the runtime module installs it only when no status line of one's own is set). The warning at every session start — always (`resume.py hook`).
Cloud per role (`--role-models`, `--default-model`, `--ladder`; interactive — «Cloud per role»): the session and unlisted roles
on the default cloud card, each listed role on its own card, the escalation ladder cheap to strong (`human` added last);
with `--pick` — also the model per plan task. Names — cloud cards of slot `model.cards`.
Hybrid (`--hybrid` with `--model`/`--model-url`): `--local-roles` on the local model (default — its example card's roles),
the rest and the session — `--cloud-model` (a card of slot `model.cards` of any runtime module; not in the project's
chain — copied into `.jdi/models/`). A runtime that reaches a server model only via a gateway — a warning, nothing installed.
Exit code: 0 — written or nothing to change; 1 — cancelled; 2 — bad flag or value.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import urllib.request
from functools import cached_property
from pathlib import Path

SRC = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SRC / "tools" / "modules"))
sys.path.insert(0, str(SRC / "tools" / "models"))
sys.path.insert(0, str(SRC / "tools" / "install"))
from manifest import EXTRA_KINDS, always_modules, chain, detected, manifests, suggested  # noqa: E402
import doctor  # noqa: E402
from models import COMPACT_WINDOW, HUMAN, SLOT as CARDS_SLOT, card_problems, env_name, known_roles, runtime_default  # noqa: E402

WORK = ".jdi"
EXAMPLES = SRC / "tools" / "models" / "examples"
TIMEOUT = 4
LANGS = [("ru", "Русский"), ("en", "English")]
# step → one-line help shown above its menu (title prefix; the first match)
HELP = (
    ("Change", "Pick the steps to change; the rest keep their current answers."),
    ("Language", "The language roles talk in and write task artifacts in (requirements, plan, report)."),
    ("Environment", "Select one or more environments where the roles run."),
    ("Directions", "The kind of work: code (backend, frontend, mobile, devops) or an area with its own roles (analysis, "
                   "documents, research…; its roles and the critic are installed only with it). Several are fine; the "
                   "stack or data source — the next step."),
    ("Stack", "For code — the language, under it its framework and SDK: pick the deepest that fits, what it stands "
              "on comes with it. For analysis — the data source (a tracker board snapshot). None — the direction's "
              "general rules, data you bring yourself (CSV, exports)."),
    ("Hosting", "Extras: repository hosting (MR review with findings posted to the MR, reviewer threads — /jdi-mr "
                "comes only with it), IDE code navigation, UI autotests, screen design — for code work; a task "
                "tracker (tasks by key) — for any work. Analysis or documents without a tracker — leave empty."),
    ("Organization", "Company agreements: branches, commits, review, API format. None — the framework defaults."),
    ("Models", "Which models run the roles: the environment's model, a local model server, or a mix."),
    ("Shared task statistics", "A folder shared by your projects to pool task spend and timing; empty — off."),
)


def about(title: str) -> str:
    return next((h for k, h in HELP if title.startswith(k)), "")
DEFAULT_URL = "http://localhost:11434"
STATS_FILE, STATS_KEY = "settings.local.json", "stats_dir"  # tools/metrics/stats.py
SMALL_WINDOW = COMPACT_WINDOW  # below — rules as a pack, a small task limit and the compact orchestrator


class Abort(Exception):
    """The user cancelled."""


class NoInput(Exception):
    """End of numbered input — defaults for the rest."""


# ---------------------------------------------------------------- UI

def plain_terminal() -> bool:
    if os.name == "nt" or os.environ.get("TERM", "dumb") in ("", "dumb"):
        return True
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return True
    try:
        import termios, tty  # noqa: F401,E401
    except ImportError:
        return True
    return False


class NumberedUI:
    """Numbered input: works on any stdin; an empty line keeps the default."""

    def _ask(self, prompt: str) -> str:
        sys.stdout.write(prompt)
        sys.stdout.flush()
        line = sys.stdin.readline()
        if not line:
            print()
            raise NoInput
        if not sys.stdin.isatty():
            print(line.strip())  # piped answers — visible in the log
        return line.strip()

    def say(self, text: str = ""):
        print(text)

    def done(self, title: str, value: str):
        print(f"  = {title}: {value}")

    def help(self, title):
        for line in textwrap.wrap(about(title), 76):
            print(f"  {line}")

    def select(self, title, items, default=0):
        print(f"\n{title}")
        self.help(title)
        for i, (label, note) in enumerate(items, 1):
            print(f"  {i}) {label}" + (f"  — {note}" if note else ""))
        for _ in range(5):
            a = self._ask(f"Choice [{default + 1}]: ")
            if not a:
                return default
            if a.isdigit() and 1 <= int(a) <= len(items):
                return int(a) - 1
            print(f"  pick 1–{len(items)}")
        raise NoInput

    def multi(self, title, items, marked):
        print(f"\n{title} — numbers separated by spaces or commas; empty — keep [x]; 0 — none")
        self.help(title)
        for i, (label, note) in enumerate(items, 1):
            print(f"  {i}) [{'x' if i - 1 in marked else ' '}] {label}" + (f"  — {note}" if note else ""))
        keep = " ".join(str(i + 1) for i in sorted(marked)) or "none"
        for _ in range(5):
            a = self._ask(f"Choice [{keep}]: ")
            if not a:
                return set(marked)
            if a == "0":
                return set()
            parts = [p for p in re.split(r"[\s,]+", a) if p]
            if all(p.isdigit() and 1 <= int(p) <= len(items) for p in parts):
                return {int(p) - 1 for p in parts}
            print(f"  pick numbers 1–{len(items)}")
        raise NoInput

    def text(self, title, default=""):
        self.help(title)
        a = self._ask(f"{title}" + (f" [{default}]" if default else "") + ": ")
        return a or default

    def confirm(self, title, default=True):
        a = self._ask(f"{title} [{'Y/n' if default else 'y/N'}]: ").lower()
        return default if not a else a in ("y", "yes")


class ArrowUI(NumberedUI):
    """Arrow keys, space, enter; a framed menu redrawn in place."""

    def __init__(self):
        utf = (sys.stdout.encoding or "").lower().replace("-", "").startswith("utf")
        self.g = dict(tl="┌", tr="┐", bl="└", br="┘", h="─", v="│", ptr="❯", ok="✔") if utf else \
            dict(tl="+", tr="+", bl="+", br="+", h="-", v="|", ptr=">", ok="*")
        self.color = not os.environ.get("NO_COLOR")
        self.drawn = 0

    def c(self, code, s):
        return f"\x1b[{code}m{s}\x1b[0m" if self.color else s

    def _key(self) -> str:
        import select
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            b = os.read(fd, 1)
            if b == b"\x1b" and select.select([fd], [], [], 0.05)[0]:
                b += os.read(fd, 2)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        return {b"\x1b[A": "up", b"\x1bOA": "up", b"k": "up", b"\x1b[B": "down", b"\x1bOB": "down", b"j": "down",
                b" ": "space", b"\r": "enter", b"\n": "enter", b"\x03": "quit", b"\x04": "quit", b"q": "quit",
                b"\x1b": "quit"}.get(b, "")

    def _draw(self, lines):
        out = f"\x1b[{self.drawn}F\x1b[J" if self.drawn else ""
        sys.stdout.write(out + "\n".join(lines) + "\n")
        sys.stdout.flush()
        self.drawn = len(lines)

    def _clear(self):
        if self.drawn:
            sys.stdout.write(f"\x1b[{self.drawn}F\x1b[J")
            sys.stdout.flush()
        self.drawn = 0

    def _frame(self, title, rows, hint):
        g = self.g
        width = max(20, min(shutil.get_terminal_size((80, 24)).columns - 4, 76))
        vis = lambda s: len(re.sub(r"\x1b\[[\d;]*m", "", s))  # noqa: E731
        fit = lambda s: s if vis(s) <= width else re.sub(r"\x1b\[[\d;]*m", "", s)[:width - 1] + "…"  # noqa: E731
        top = f"{g['tl']}{g['h']} {self.c('1', title)} " + g["h"] * max(0, width - len(title) - 1) + g["tr"]
        out = [top]
        for r in rows:
            r = fit(r)
            out.append(f"{g['v']} {r}{' ' * (width - vis(r))} {g['v']}")
        out.append(f"{g['bl']}{g['h']} {self.c('2', hint)} " + g["h"] * max(0, width - len(hint) - 1) + g["br"])
        return out

    def _about(self, title):
        width = max(20, min(shutil.get_terminal_size((80, 24)).columns - 4, 76))
        lines = textwrap.wrap(about(title), width)
        return [self.c("2", x) for x in lines] + [""] if lines else []

    def _loop(self, title, items, cursor, marked, multi):
        hint = "↑↓ move · space toggle · enter ok · q quit" if multi else "↑↓ move · enter ok · q quit"
        sys.stdout.write("\x1b[?25l")
        try:
            while True:
                rows = []
                for i, (label, note) in enumerate(items):
                    ptr = self.c("36", self.g["ptr"]) if i == cursor else " "
                    box = (self.c("32", "[x]") if i in marked else "[ ]") + " " if multi else ""
                    text = self.c("1", label) if i == cursor else label
                    rows.append(f"{ptr} {box}{text}" + (f"  {self.c('2', note)}" if note else ""))
                self._draw(self._frame(title, self._about(title) + rows, hint))
                k = self._key()
                if k == "up":
                    cursor = (cursor - 1) % len(items)
                elif k == "down":
                    cursor = (cursor + 1) % len(items)
                elif k == "space" and multi:
                    marked ^= {cursor}
                elif k == "enter":
                    self._clear()
                    return cursor, marked
                elif k == "quit":
                    self._clear()
                    raise Abort
        finally:
            sys.stdout.write("\x1b[?25h")
            sys.stdout.flush()

    def say(self, text: str = ""):
        print(text)

    def done(self, title, value):
        print(f"{self.c('32', self.g['ok'])} {self.c('1', title)}: {value}")

    def select(self, title, items, default=0):
        i = self._loop(title, items, default, set(), False)[0]
        self.done(title, items[i][0])
        return i

    def multi(self, title, items, marked):
        got = self._loop(title, items, min(marked) if marked else 0, set(marked), True)[1]
        self.done(title, ", ".join(items[i][0] for i in sorted(got)) or "none")
        return got

    def _ask(self, prompt):
        try:
            return input(self.c("36", "? ") + prompt).strip()
        except EOFError:
            print()
            raise Abort
        except KeyboardInterrupt:
            print()
            raise Abort


# ---------------------------------------------------------------- files

def read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_json(p: Path, data, project: Path) -> str:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    rel = p.relative_to(project).as_posix()
    if p.is_file() and read_json(p) == data:  # same content in another format — the file is not rewritten
        return f"same    {rel}"
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    p.write_text(text, encoding="utf-8")
    return f"{'wrote' if new else 'updated'} {rel}"


def default_ladder(cloud, default) -> list[str]:
    """Escalation steps from the cloud cards: sonnet → opus where present, else the default; human last."""
    steps = [m for m in ("sonnet", "opus") if m in cloud] or [default]
    return steps + [HUMAN]


def file_name(model: str) -> str:
    return re.sub(r"[^\w.-]", "-", model) + ".json"


# ---------------------------------------------------------------- model server

def fetch(url: str, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"} if data is not None else {})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def short(name: str) -> str:
    return name[:-len(":latest")] if name.endswith(":latest") else name


def v1(address: str) -> str:
    base = address.rstrip("/")
    return base if re.search(r"/v\d+$", base) else base + "/v1"


def server_info(address: str):
    """(kind 'ollama'|'openai', OpenAI-compatible URL, {model: window | None}) or raise OSError/ValueError."""
    base = address.rstrip("/")
    errors = []
    if not base.endswith("/v1"):
        try:
            tags = fetch(base + "/api/tags")
            return "ollama", base + "/v1", {short(m["name"]): None for m in tags.get("models", []) if m.get("name")}
        except Exception as e:  # noqa: BLE001 — any failure: try the OpenAI-compatible form
            errors.append(f"/api/tags: {type(e).__name__}")
    url = base if base.endswith("/v1") else base + "/v1"
    try:
        data = fetch(url + "/models").get("data", [])
    except Exception as e:  # noqa: BLE001
        errors.append(f"{url}/models: {type(e).__name__}")
        raise OSError("; ".join(errors))
    win = lambda m: next((m[k] for k in ("context_length", "max_model_len", "context_window")  # noqa: E731
                          if isinstance(m.get(k), int)), None)
    return "openai", url, {m["id"]: win(m) for m in data if isinstance(m, dict) and m.get("id")}


def ollama_window(address: str, model: str):
    """(window, note): `num_ctx` of the model on the server, else `context_length` with a warning."""
    base = address.rstrip("/")
    try:
        show = fetch(base + "/api/show", {"model": model})
    except Exception:  # noqa: BLE001
        return None, "window unknown (/api/show failed)"
    m = re.search(r"num_ctx\s+(\d+)", show.get("parameters") or "")
    if m:
        return int(m.group(1)), "num_ctx"
    ctx = next((v for k, v in (show.get("model_info") or {}).items() if k.endswith(".context_length")
                and isinstance(v, int)), None)
    return ctx, ("context_length; num_ctx not set — Ollama may cut the window over the OpenAI API, set num_ctx on the server"
                 if ctx else "window unknown")


def stats_path(value):
    """Folder of the shared statistics: absolute; empty or «-» — off (None)."""
    v = (value or "").strip()
    return None if v in ("", "-") else os.path.abspath(os.path.expanduser(v))


def make_card(model: str, window, roles: list[str]) -> tuple[dict, str]:
    """Card from `tools/models/examples/<model>.json`, else from the template with the server window."""
    ex = EXAMPLES / file_name(model)
    card = read_json(ex) if ex.is_file() else None
    if isinstance(card, dict) and card.get("name") == model:
        src = f"example {ex.name}"
        if window and window != card.get("context_tokens"):
            card["context_tokens"] = window
            card["output_tokens"] = min(card.get("output_tokens", 8192), window // 4)
            if card.get("pack_budget", 0) >= window:
                card["pack_budget"] = window // 3
            src += f", window {window} from the server"
    else:
        w = window or 8192
        small = w < SMALL_WINDOW
        card = {"name": model, "provider": "openai-compatible", "context_tokens": w,
                "output_tokens": min(8192, w // 4), "tools": "native",
                "task_limit": {"files": 2, "layers": 1, "steps": 40, "lines": 300} if small
                else {"files": 5, "layers": 2, "steps": 80, "lines": None},
                "rules": "pack" if small else "full", "roles": [], "parallel": 1, "retries": 1,
                "chars_per_token": 3.5,
                "about": "created by the install wizard; window — " + ("from the server" if window else
                                                                        "unknown, 8192 assumed: check it")}
        if small:
            card["pack_budget"] = w // 3
        src = "template, window " + (str(window) if window else "unknown — 8192 assumed, check context_tokens")
    card["roles"] = list(roles)
    return card, src


# ---------------------------------------------------------------- wizard

class Wizard:
    def __init__(self, project: Path, a):
        self.project, self.a = project, a
        self.allm = manifests()
        self.auto = a.yes
        self.ui = NumberedUI() if plain_terminal() else ArrowUI()
        self.chains = {}
        for n in self.allm:
            try:
                self.chains[n] = chain(n, self.allm)
            except ValueError:
                self.chains[n] = [n]
        kind = lambda k: [n for n, m in self.allm.items() if m.get("kind") == k]  # noqa: E731
        dirs = kind("direction")
        self.hidden = {r for d in dirs for r in self.allm[d].get("requires", []) if r in dirs}
        self.stacks = kind("stack")
        # stack direction: stands in a stack chain, or stands on a direction that does; code direction — a stack
        # direction without its own role chain (slot `chain`: a non-code direction with a data source stack)
        in_stack = {d for s in self.stacks for d in self.chains[s] if d in dirs}
        self.stack_dirs = {d for d in dirs if d in in_stack or set(self.allm[d].get("requires", [])) & in_stack}
        self.code_dirs = {d for d in self.stack_dirs
                          if not any("chain" in self.allm.get(x, {}).get("slots", {}) for x in self.chains[d])}
        self.code_stacks = {s for s in self.stacks if set(self.chains[s]) & self.code_dirs}
        self.dirs = sorted((d for d in dirs if d not in self.hidden),
                           key=lambda d: (d not in self.code_dirs, self.title(d).lower()))
        self.runtimes = kind("runtime")
        self.always = set(always_modules(self.allm))  # installed with every project, never listed or asked
        self.extras = [n for k in EXTRA_KINDS for n in kind(k) if n not in self.always]
        self.orgs = kind("org")
        self.load_current()

    def title(self, n):
        return self.allm[n].get("title") or n

    def path(self, *p):
        return self.project.joinpath(WORK, *p)

    # ---- current state and detection

    def load_current(self):
        lst = read_json(self.path("modules.json"))
        self.list_doc = lst if isinstance(lst, dict) else None
        names = [m.get("name") for m in (lst or {}).get("modules", []) if isinstance(m, dict)] if self.list_doc else []
        self.cur = None
        if self.list_doc is not None:
            known = set(self.dirs) | set(self.stacks) | set(self.runtimes) | set(self.extras) | set(self.orgs) | self.always
            stacks = [n for n in names if n in self.stacks]
            self.cur = {
                "dirs": [d for d in self.dirs if d in names or any(d in self.chains[s] for s in stacks)],
                "stacks": stacks,
                "runtimes": [n for n in names if n in self.runtimes],
                "extras": [n for n in names if n in self.extras],
                "org": next((n for n in names if n in self.orgs), None),
                "other": [n for n in names if n not in known],
            }
        s = read_json(self.path("settings.json"))
        self.settings = s if isinstance(s, dict) else {}
        mc = read_json(self.path("models.json"))
        self.models_doc = mc if isinstance(mc, dict) else None
        loc = read_json(self.path("models.local.json"))
        self.local_doc = loc if isinstance(loc, dict) else {}
        sl = read_json(self.path(STATS_FILE))
        self.local_settings = sl if isinstance(sl, dict) else {}

    @cached_property
    def detection_roots(self):
        """Find component roots from manifest markers, skipping fixtures and generated trees."""
        markers = {Path(rule["file"]).name for name in self.stacks for rule in self.allm[name].get("detect", [])}
        markers |= {Path(rule["file"]).name for name in self.dirs for rule in self.allm[name].get("suggest", [])
                    if not any(char in rule["file"] for char in "*?[") and "/" not in rule["file"]}
        skip = {"node_modules", "vendor", "dist", "build", "examples", "fixtures", "tests", "testdata", "__pycache__"}
        roots = {self.project}
        candidates = []
        for folder, dirs, files in os.walk(self.project):
            root = Path(folder)
            depth = len(root.relative_to(self.project).parts)
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in skip) if depth < 3 else []
            if depth and markers.intersection(files):
                candidates.extend(str(root.relative_to(self.project) / file) for file in sorted(markers.intersection(files)))
        if candidates:
            result = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=self.project,
                                    input="\0".join(candidates) + "\0", text=True, capture_output=True)
            ignored = set(result.stdout.split("\0")) if result.returncode == 0 else set()
            roots.update((self.project / path).parent for path in candidates if path not in ignored)
        return sorted(roots)

    def detect(self):
        roots = self.detection_roots
        stacks = [s for s in self.stacks if any(detected(self.allm[s], p) for p in roots)]
        dirs = [d for d in self.dirs if any(d in self.chains[s] for s in stacks)
                or any(suggested(self.allm[d], p) for p in roots)]
        extras = [n for n in self.extras if self.allm[n].get("default") or self.found(n)]
        runtimes = [n for n in self.runtimes if self.allm[n].get("default")][:1] or self.runtimes[:1]
        return {"dirs": dirs, "stacks": stacks, "extras": extras, "runtimes": runtimes, "org": None, "other": []}

    def recommended(self, dirs, stacks):
        """Extras the chosen directions and stacks recommend: `recommends` of every module in their chains."""
        out = [r for n in [*dirs, *stacks] for m in self.chains.get(n, [n]) for r in self.allm[m].get("recommends", [])]
        return [r for r in dict.fromkeys(out) if r in self.extras]

    def found(self, n):
        """An extras module the project shows: its `detect`, or a design module's `suggest` (`design-mobile` by pubspec.yaml)."""
        m = self.allm[n]
        return detected(m, self.project) or m.get("kind") == "design" and suggested(m, self.project)

    def models_mode(self):
        c = self.models_doc
        if not c:
            return "cloud"
        if c.get("mode") == "session":
            return "session"
        cloud = self.cloud_cards(self.runtimes)
        local = set((c.get("cards") or {}).keys()) if isinstance(c.get("cards"), dict) else set()
        if c.get("mode") == "per-role" and not local and c.get("default") in cloud \
                and all(m in cloud for m in (c.get("roles") or {}).values()):
            # the preset «cloud by task size» is exactly sonnet → opus with pick and no per-role models; anything else — per role
            preset = c == self.preset(self.runtimes) or c.get("pick") and not c.get("roles") \
                and c.get("ladder") == ["sonnet", "opus", HUMAN] and c.get("default") == "opus"
            return "ladder" if preset else "roles"
        if c.get("pick") and c.get("mode") == "per-role" and not c.get("roles"):
            return "ladder"
        return "hybrid" if c.get("mode") == "per-role" else "local"

    # ---- flags

    def names(self, value, pool, what):
        out = [x.strip() for x in value.split(",") if x.strip()]
        bad = [x for x in out if x not in pool]
        if bad:
            flag = {"direction": "--directions", "stack": "--stack", "org": "--org", "runtime": "--runtime",
                    **{k: "--extras" for k in EXTRA_KINDS}}
            hint = [f"{x} is {self.allm[x].get('kind')} — {flag[self.allm[x].get('kind')]} {x}" for x in bad
                    if self.allm.get(x, {}).get("kind") in flag and flag[self.allm[x].get("kind")] != what]
            raise ValueError(f"{what}: unknown {', '.join(bad)} (known: {', '.join(pool)})"
                             + (f"; {'; '.join(hint)}" if hint else ""))
        return out

    # ---- asking with defaults

    def ask(self, fn, default, *args):
        if self.auto:
            return default
        try:
            return fn(*args)
        except NoInput:
            self.auto = True
            self.ui.say("(no more input — defaults for the rest)")
            return default

    # ---- steps

    def step_language(self, cur):
        items = [(label, "") for _, label in LANGS]
        codes = [c for c, _ in LANGS]
        if cur and cur not in codes:
            items.append((cur, "current"))
            codes.append(cur)
        items.append(("Other…", "type a language"))
        env = (os.environ.get("LANG") or "")[:2]
        default = codes.index(cur) if cur in codes else codes.index(env) if env in codes else codes.index("en")
        if cur in codes:
            items[default] = (items[default][0], "current")

        def run():
            i = self.ui.select("Language — talk and task artifacts", items, default)
            return codes[i] if i < len(codes) else (self.ui.text("Language (name or code)", cur or "") or cur)
        return self.ask(run, cur)

    def step_runtime(self, cur):
        opts = [[n] for n in self.runtimes]
        if len(self.runtimes) > 1:
            opts.append(list(self.runtimes))
        items = [(" + ".join(self.title(n) for n in o), "") for o in opts]
        default = next((i for i, o in enumerate(opts) if set(o) == set(cur)), 0)
        return self.ask(lambda: opts[self.ui.select("Environment — where roles run", items, default)], cur)

    def step_directions(self, cur):
        det = set(self.detect()["dirs"])
        items = [(self.title(d), ", ".join(x for x in ("detected" if d in det else "",
                                                        "stack next: " + ", ".join(self.stacks_of(d))
                                                        if self.stacks_of(d) else "") if x)) for d in self.dirs]
        marked = {i for i, d in enumerate(self.dirs) if d in cur}
        return self.ask(lambda: [self.dirs[i] for i in sorted(self.ui.multi("Directions", items, marked))], cur)

    def stacks_of(self, d):
        return [s for s in self.stacks if d in self.chains[s]]

    def step_stacks(self, dirs, cur):
        det = set(self.detect()["stacks"])
        out = [s for s in cur if any(d in self.chains[s] for d in dirs)]
        for d in [d for d in dirs if d in self.stack_dirs]:
            # a tree by chain: language, then its framework and SDK under it (php → laravel → <SDK>)
            mine = sorted(self.stacks_of(d), key=lambda s: self.chains[s][self.chains[s].index(d) + 1:])
            if not mine:
                self.ui.say(f"  {self.title(d)}: no stack module yet — general rules of the direction only")
                continue
            depth = lambda s: len(self.chains[s]) - self.chains[s].index(d) - 2  # noqa: E731
            items = [(("   " * (depth(s) - 1) + "└ " if depth(s) else "") + self.title(s),
                      ", ".join(x for x in ("on " + self.allm[s]["requires"][0] if depth(s) else "",
                                            "detected" if s in det else "") if x)) for s in mine]
            marked = {i for i, s in enumerate(mine) if s in out}
            got = self.ask(lambda: [mine[i] for i in sorted(self.ui.multi(f"Stack — {self.title(d)}", items, marked))],
                           [s for s in mine if s in out])
            out = [s for s in out if s not in mine] + got
        return out

    def step_extras(self, cur, org):
        if self.extras:
            items = [(self.title(n), self.allm[n].get("kind")) for n in self.extras]
            marked = {i for i, n in enumerate(self.extras) if n in cur}
            cur = self.ask(lambda: [self.extras[i] for i in sorted(
                self.ui.multi("Hosting / IDE / tests / tracker", items, marked))], cur)
        if self.orgs:
            items = [("None", "")] + [(self.title(n), "organization") for n in self.orgs]
            default = self.orgs.index(org) + 1 if org in self.orgs else 0
            i = self.ask(lambda: self.ui.select("Organization", items, default), default)
            org = self.orgs[i - 1] if i else None
        return cur, org

    def step_stats(self, cur):
        def run():
            v = self.ui.text("Shared task statistics — folder? (empty — " + ("keep, - — off)" if cur else "off)"), cur or "")
            return stats_path(v)
        return self.ask(run, cur)

    def cloud_cards(self, runtimes):
        out = {}
        for n in runtimes:
            cards = self.allm[n].get("slots", {}).get(CARDS_SLOT, {})
            for name, rel in (cards.items() if isinstance(cards, dict) else []):
                card = read_json(self.allm[n]["_dir"] / rel)
                if isinstance(card, dict) and card.get("provider") == "runtime":
                    out[name] = card
        return out

    def preset(self, runtimes, every=False):
        """The runtime default (`models.py` `runtime_default`, slot `model.default`): the «Cloud by task size» config; None."""
        cfg = runtime_default(list(runtimes), self.allm, every)[0]
        return cfg or None

    def step_models(self, runtimes, roles):
        """{'mode', 'model', 'url', 'window', 'note', 'cloud', 'local_roles'} or {'mode': 'cloud'}; None — keep current."""
        a = self.a
        cur_mode = self.models_mode()
        c = self.models_doc or {}
        cur_local = None
        if cur_mode == "local":
            cur_local = c.get("default")
        elif cur_mode == "hybrid":
            cur_local = next((m for m in (c.get("roles") or {}).values()), None)
        cur_url = ((self.local_doc.get("models") or {}).get(cur_local) or {}).get("url") if cur_local else None
        if a.model and a.hybrid:
            cloud = self.cloud_cards(self.runtimes)
            if a.cloud_model not in cloud:
                raise ValueError(f"--cloud-model: no cloud card {a.cloud_model} (known: {', '.join(sorted(cloud))})")
            plan = self.local_plan("hybrid", a.model, a.model_url or cur_url, roles, runtimes)
            if a.local_roles:
                plan["local_roles"] = self.names(a.local_roles, roles, "--local-roles")
            plan["cloud"] = a.cloud_model
            return plan
        if a.model:
            return self.local_plan("local", a.model, a.model_url or cur_url, roles, runtimes)
        if a.role_models or a.default_model or a.ladder:
            return self.roles_plan(self.cloud_cards(runtimes), roles, a.default_model, a.role_models, a.ladder, a.pick)
        if a.cloud:
            return {"mode": "cloud"}
        if a.session_model:
            return {"mode": "session"}
        cloud = self.cloud_cards(runtimes)
        if a.pick:
            return self.ladder_plan(cloud, runtimes)
        builtin = self.preset(runtimes, every=True)
        if self.auto and builtin and self.models_doc is None and self.cur is None:
            return self.ladder_plan(cloud, runtimes)  # a new project: the runtime default written down
        modes = [("cloud", "Cloud", "no config — the runtime default (sonnet → opus by plan task size)" if builtin
                  else "the environment's model")]
        if {"sonnet", "opus"} <= set(cloud):
            modes.append(("ladder", "Cloud by task size", "sonnet for small plan tasks, opus for large (models.md, «Model per plan task»)"))
        modes.append(("session", "Session model", "every role on the environment's model, no model per role "
                      "(a gateway with one model, no opus access)"))
        modes.append(("local", "Local", "one model for everything"))
        if cloud:
            modes.append(("roles", "Cloud per role", "a cloud model per role and your own escalation ladder"))
            modes.append(("hybrid", "Hybrid", "chosen roles on a local model"))
        want = "ladder" if builtin and self.models_doc is None and self.cur is None else cur_mode
        default = next((i for i, m in enumerate(modes) if m[0] == want), 0)
        if self.auto:
            return None
        try:
            i = self.ui.select("Models", [(t, n) for _, t, n in modes], default)
        except NoInput:
            self.auto = True
            return None
        mode = modes[i][0]
        if mode in ("cloud", "session"):
            return {"mode": mode}
        if mode == "ladder":
            return self.ladder_plan(cloud, runtimes)
        if mode == "roles":
            try:
                return self.ask_roles(cloud, roles, c)
            except NoInput:
                self.auto = True
                return None
        try:
            address = self.ui.text("Model server (Ollama or OpenAI-compatible)",
                                   re.sub(r"/v1/?$", "", cur_url or "") or DEFAULT_URL)
            try:
                kind, url, found = server_info(address)
                self.ui.say(f"  server: {kind}, {len(found)} models")
            except (OSError, ValueError) as e:
                self.ui.say(f"  server not reachable ({e}) — type the model name; the card gets a default window")
                kind, url, found = "", v1(address), {}
            if found:
                names = sorted(found)
                model = names[self.ui.select("Model", [(n, "current" if n == cur_local else "") for n in names],
                                             names.index(cur_local) if cur_local in names else 0)]
            else:
                model = self.ui.text("Model name", cur_local or "")
                if not model:
                    raise Abort
            plan = self.local_plan(mode, model, url, roles, runtimes, kind=kind, address=address, found=found)
            if mode == "hybrid":
                names = sorted(cloud)
                cur_cloud = c.get("default") if c.get("default") in cloud else names[0]
                plan["cloud"] = names[self.ui.select("Cloud model for the other roles", [(n, "") for n in names],
                                                     names.index(cur_cloud))]
                cur_roles = [r for r, m in (c.get("roles") or {}).items() if m == model] or plan["local_roles"]
                marked = {i for i, r in enumerate(roles) if r in cur_roles}
                plan["local_roles"] = [roles[i] for i in sorted(self.ui.multi(f"Roles on {model}",
                                                                              [(r, "") for r in roles], marked))]
            return plan
        except NoInput:
            self.auto = True
            return None

    def ask_roles(self, cloud, roles, c):
        """Interactive «cloud per role»: the default model, a model per role (Enter — the default), the ladder."""
        names = sorted(cloud)
        cur = c.get("roles") or {}
        cur_default = c.get("default") if c.get("default") in cloud else ("opus" if "opus" in cloud else names[0])
        default = names[self.ui.select("Model for the session and unlisted roles", [(n, "") for n in names],
                                       names.index(cur_default))]
        per = {}
        for r in roles:
            pick = cur.get(r) if cur.get(r) in cloud else default
            m = names[self.ui.select(f"Role {r}", [(n, "default" if n == default else "") for n in names], names.index(pick))]
            if m != default:
                per[r] = m
        cur_ladder = ",".join(c.get("ladder") or default_ladder(cloud, default))
        ladder = self.ui.text("Escalation ladder, cheap to strong, comma-separated («human» last)", cur_ladder)
        return self.roles_plan(cloud, roles, default, ",".join(f"{k}={v}" for k, v in per.items()), ladder, bool(c.get("pick")))

    def roles_plan(self, cloud, roles, default, role_models, ladder, pick):
        """«Cloud per role»: {'mode': 'roles', 'default', 'roles', 'ladder', 'pick'}; names checked against the cloud cards."""
        if not cloud:
            raise ValueError("cloud per role: no cloud model cards (slot model.cards of the runtime)")
        default = default or ("opus" if "opus" in cloud else sorted(cloud)[0])
        if default not in cloud:
            raise ValueError(f"--default-model: no cloud card {default} (known: {', '.join(sorted(cloud))})")
        per = {}
        for pair in (role_models or "").split(","):
            if not pair.strip():
                continue
            role, sep, model = (x.strip() for x in pair.partition("="))
            if not sep or role not in roles or model not in cloud:
                raise ValueError(f"--role-models: «{pair.strip()}» — need role=model (roles: {', '.join(roles)}; "
                                 f"models: {', '.join(sorted(cloud))})")
            if model != default:
                per[role] = model
        steps = [x.strip() for x in ladder.split(",") if x.strip()] if ladder else default_ladder(cloud, default)
        bad = [x for x in steps if x not in cloud and x != HUMAN]
        if bad:
            raise ValueError(f"--ladder: unknown {', '.join(bad)} (cloud cards: {', '.join(sorted(cloud))}, and {HUMAN})")
        steps = [x for x in steps if x != HUMAN] + [HUMAN]
        return {"mode": "roles", "default": default, "roles": per, "ladder": list(dict.fromkeys(steps)), "pick": bool(pick)}

    def ladder_plan(self, cloud, runtimes=()):
        """Cloud models by plan task size, `pick` on (the cards' `task_limit`): the runtime default (slot `model.default`
        of a runtime; Claude Code — sonnet → opus → human, other roles on opus), else that ladder from the cloud cards."""
        cfg = self.preset(runtimes or self.runtimes)
        if cfg:
            return {"mode": "ladder", "ladder": list(cfg.get("ladder") or []), "config": dict(cfg)}
        if not {"sonnet", "opus"} <= set(cloud):
            raise ValueError(f"--pick: needs cloud cards sonnet and opus (known: {', '.join(sorted(cloud)) or 'none'})")
        return {"mode": "ladder", "ladder": ["sonnet", "opus", HUMAN]}

    def local_plan(self, mode, model, url, roles, runtimes, kind=None, address=None, found=None):
        if not url:
            raise ValueError("--model needs --model-url (no address for it in .jdi/models.local.json)")
        model = short(model)
        window, note = None, ""
        if kind is None:  # flags: probe quietly
            try:
                kind, url2, found = server_info(url)
                address, url = url, url2
            except (OSError, ValueError) as e:
                kind, found, note = "", {}, f"server not reachable ({e})"
                url = v1(url)
        if kind == "ollama":
            window, note = ollama_window(address, model)
        elif found and found.get(model):
            window, note = found[model], "from /v1/models"
        ex = read_json(EXAMPLES / file_name(model)) or {}
        default_roles = [r for r in ex.get("roles", []) if r in roles] or \
            [r for r in ("code", "qa-cases", "qa-tests") if r in roles]
        return {"mode": mode, "model": model, "url": url, "window": window, "note": note,
                "local_roles": roles if mode == "local" else default_roles, "cloud": None}

    # ---- result

    def module_list(self, dirs, stacks, runtimes, extras, org, other):
        extras = [n for n in extras if n not in self.always]
        other = [n for n in other if n not in self.always]
        names = [d for d in dirs if not any(d in self.chains[s] for s in stacks)] + list(stacks) + list(runtimes) \
            + list(extras) + ([org] if org else []) + list(other)
        return list(dict.fromkeys(names))

    def run(self) -> int:
        a = self.a
        ui = self.ui
        try:
            flag_lang = a.lang.strip() if a.lang else None
            if a.runtime:
                flag_rt = list(self.runtimes) if a.runtime in ("both", "all") else \
                    self.names(a.runtime, self.runtimes, "--runtime")
            else:
                flag_rt = None
            flag_dirs = self.names(a.directions, self.dirs + sorted(self.hidden), "--directions") \
                if a.directions is not None else None
            flag_stacks = self.names(a.stack, self.stacks, "--stack") if a.stack is not None else None
            flag_extras = None
            if a.extras is not None:
                given = [x.strip() for x in a.extras.split(",") if x.strip()]
                for x in given:
                    if x in self.always:
                        print(f"wizard: --extras {x}: always installed — skipped")
                flag_extras = self.names(",".join(x for x in given if x not in self.always), self.extras, "--extras")
            flag_org = None if a.org is None else "" if a.org.strip() in ("", "none") else \
                self.names(a.org, self.orgs, "--org")[0]
        except ValueError as e:
            print(f"wizard: {e}", file=sys.stderr)
            return 2
        if a.model_url and not a.model:
            print("wizard: --model-url needs --model", file=sys.stderr)
            return 2
        if (a.hybrid or a.local_roles or a.cloud_model) and not (a.hybrid and a.model and a.cloud_model):
            print("wizard: hybrid needs --hybrid --model N --model-url U --cloud-model NAME [--local-roles a,b]",
                  file=sys.stderr)
            return 2
        per_role = bool(a.role_models or a.default_model or a.ladder)
        if a.session_model and (a.model or a.cloud or a.hybrid or a.pick or per_role):
            print("wizard: --session-model does not mix with other model flags", file=sys.stderr)
            return 2
        if per_role and (a.model or a.cloud or a.hybrid):
            print("wizard: cloud per role (--role-models, --default-model, --ladder) does not mix with --model, --hybrid "
                  "or --cloud", file=sys.stderr)
            return 2
        # flags only (no --yes) — no questions either
        if any(x is not None for x in (flag_lang, flag_rt, flag_dirs, flag_stacks, flag_extras, flag_org, a.model,
                                       a.stats_dir, a.warn_line)) or a.pick or a.cloud or a.session_model or per_role:
            self.auto = True
        detection = self.detect()
        base = self.cur or detection
        state = {"lang": flag_lang or self.settings.get("language"),
                 "runtimes": flag_rt or base["runtimes"] or detection["runtimes"],
                 "dirs": flag_dirs if flag_dirs is not None else base["dirs"],
                 "stacks": flag_stacks if flag_stacks is not None else base["stacks"],
                 "extras": flag_extras if flag_extras is not None else base["extras"],
                 "org": (flag_org or None) if flag_org is not None else base["org"], "other": base["other"],
                 "stats": stats_path(a.stats_dir) if a.stats_dir is not None else self.local_settings.get(STATS_KEY)}
        if flag_dirs is not None and flag_stacks is None:
            state["stacks"] = [s for s in state["stacks"] if any(d in self.chains[s] for d in flag_dirs)]
        if flag_stacks:  # a listed stack built on a flagged one stays instead of it (a flag does not drop the SDK module)
            keep = [s for s in base["stacks"] if s not in flag_stacks and any(f in self.chains[s] for f in flag_stacks)]
            state["stacks"] = [s for s in flag_stacks if not any(s in self.chains[k] for k in keep)] + keep
        if flag_stacks:  # a stack brings its direction
            state["dirs"] = list(dict.fromkeys(state["dirs"] + [d for s in flag_stacks for d in self.chains[s]
                                                                 if d in self.dirs]))
        steps = ["Language", "Environment", "Directions", "Stack", "Hosting / IDE / organization", "Models", "Statistics"]
        ask_steps = set(steps)
        ui.say(f"JDI setup — {self.project}")
        if self.cur is not None or self.settings or self.models_doc or self.local_settings:
            ui.say("Current:")
            for line in self.describe(state, None):
                ui.say("  " + line)
            if not self.auto:
                picked = self.ask(lambda: self.ui.multi("Change", [(s, "") for s in steps], set()), set())
                ask_steps = {steps[i] for i in picked} if isinstance(picked, set) else set()
        else:
            det = detection
            ui.say("Detected: " + (", ".join(self.title(n) for n in det["dirs"] + det["stacks"]) or "no code"))
            folders = [str(p.relative_to(self.project)) for p in self.detection_roots if p != self.project]
            if folders:
                ui.say("Component folders: " + ", ".join(folders[:8])
                       + (f" (+{len(folders) - 8} more)" if len(folders) > 8 else ""))
        try:
            if "Language" in ask_steps:
                state["lang"] = self.step_language(state["lang"])
            if "Environment" in ask_steps:
                state["runtimes"] = self.step_runtime(state["runtimes"])
            if "Directions" in ask_steps:
                state["dirs"] = self.step_directions(state["dirs"])
                state["stacks"] = [s for s in state["stacks"] if any(d in self.chains[s] for d in state["dirs"])]
            if "Stack" in ask_steps or "Directions" in ask_steps:
                state["stacks"] = self.step_stacks(state["dirs"], state["stacks"])
            if self.cur is None and flag_extras is None \
                    and not (set(state["stacks"]) & self.code_stacks or set(state["dirs"]) & self.code_dirs):
                # no code: IDE / UI-test modules only when detected, not by `default`
                state["extras"] = [n for n in state["extras"] if self.found(n)]
            if self.cur is None and flag_extras is None:  # first setup: what the chosen directions and stacks recommend
                state["extras"] = list(dict.fromkeys(state["extras"] + self.recommended(state["dirs"], state["stacks"])))
            elif flag_extras is None and "design" in state["extras"] and not any(
                    "design.surface" in self.allm[n].get("slots", {}) for n in state["extras"]):
                # a list from before the design split: `design` without a surface — the recommended surface comes back
                state["extras"] += [r for r in self.recommended(state["dirs"], state["stacks"])
                                    if self.allm[r].get("kind") == "design" and r not in state["extras"]]
            if "Hosting / IDE / organization" in ask_steps:
                state["extras"], state["org"] = self.step_extras(state["extras"], state["org"])
            names = self.module_list(state["dirs"], state["stacks"], state["runtimes"], state["extras"], state["org"],
                                     state["other"])
            mods = list(dict.fromkeys(x for n in names if n in self.chains for x in self.chains[n]))
            roles = known_roles(mods, self.allm)
            models = self.step_models(state["runtimes"], roles) if "Models" in ask_steps or a.model or a.pick or a.cloud \
                or per_role \
                else None
            if "Statistics" in ask_steps:
                state["stats"] = self.step_stats(state["stats"])
        except ValueError as e:
            print(f"wizard: {e}", file=sys.stderr)
            return 2
        except Abort:
            ui.say("cancelled — nothing written")
            return 1
        ui.say("")
        ui.say("Summary:")
        for line in self.describe(state, models, names):
            ui.say("  " + line)
        ui.say("  then: copy into .jdi/framework, install roles and runtime setup, run checks")
        if not self.auto:
            try:
                if not self.ui.confirm("Proceed?", True):
                    ui.say("cancelled — nothing written")
                    return 1
            except NoInput:
                pass
            except Abort:
                ui.say("cancelled — nothing written")
                return 1
        for line in self.write(state, names, models, roles):
            ui.say(line)
        self.requirements(names)
        return 0

    def requirements(self, names):
        """Step «Requirements»: doctor table for the planned modules; install per tool only in a terminal on «y»."""
        rs = doctor.rows(names, self.allm)
        self.ui.say("")
        self.ui.say("Requirements:")
        doctor.print_rows(rs, lambda s: self.ui.say("  " + s))
        if not self.auto and sys.stdin.isatty():  # otherwise the commands above are all: nothing installs unasked
            try:
                doctor.fix(rs, lambda q: self.ui.confirm(q, False), lambda s: self.ui.say("  " + s))
            except (Abort, NoInput):
                self.ui.say("  install skipped")
        bad = doctor.failing(rs)
        if bad:
            self.ui.say(f"  required missing: {', '.join(bad)} — later: install.sh --doctor {self.project}")

    def description(self) -> dict:
        """The steps for a front end: options from the manifests, current values (else detection), installed copy."""
        det = self.detect()
        base = self.cur or det
        info = lambda n: {"name": n, "title": self.title(n), "description": self.allm[n].get("description", ""),  # noqa: E731
                          **({"pack": self.allm[n]["_pack"]} if self.allm[n].get("_pack") else {})}
        names = self.module_list(base["dirs"], base["stacks"], base["runtimes"] or det["runtimes"], base["extras"],
                                 base["org"], base["other"])
        mods = list(dict.fromkeys(x for n in names if n in self.chains for x in self.chains[n]))
        version = read_json(self.path("framework", "VERSION"))
        version = {k: v for k, v in version.items() if k != "files"} if isinstance(version, dict) else None
        c = self.models_doc or {}
        local = c.get("default") if self.models_mode() == "local" else \
            next(iter((c.get("roles") or {}).values()), None) if self.models_mode() == "hybrid" else None
        return {
            "project": str(self.project),
            "installed": version,
            "first_run": self.cur is None and not self.settings,
            "detected": det,
            "current": {"lang": self.settings.get("language"), "runtimes": base["runtimes"] or det["runtimes"],
                        "dirs": base["dirs"], "stacks": base["stacks"], "extras": base["extras"], "org": base["org"],
                        "other": base["other"], "stats": self.local_settings.get(STATS_KEY),
                        "packs": self.settings.get("packs", {}),
                        "warn_line": self.settings.get("warn_line") is not False,
                        "kind": "link" if (self.project / ".jdi" / "framework").is_symlink() else "copy",
                        "models": {"mode": self.models_mode(), "model": local,
                                   "url": ((self.local_doc.get("models") or {}).get(local) or {}).get("url") if local else None,
                                   "cloud": c.get("default") if self.models_mode() == "hybrid" else None,
                                   "default": c.get("default") if self.models_mode() == "roles" else None,
                                   "roles": (c.get("roles") or {}) if self.models_mode() == "roles" else {},
                                   "ladder": c.get("ladder") if self.models_mode() == "roles" else None,
                                   "pick": bool(c.get("pick")) if self.models_mode() == "roles" else False,
                                   "local_roles": [r for r, m in (c.get("roles") or {}).items() if m == local]}},
            "options": {
                "languages": [{"code": k, "label": v} for k, v in LANGS],
                "runtimes": [info(n) for n in self.runtimes],
                "directions": [dict(info(d), code=d in self.code_dirs, stack_direction=d in self.stack_dirs,
                                    stacks=self.stacks_of(d)) for d in self.dirs],
                "stacks": [dict(info(s), requires=self.allm[s].get("requires", []), chain=self.chains[s])
                           for s in self.stacks],
                "extras": [dict(info(n), kind=self.allm[n].get("kind"), default=bool(self.allm[n].get("default")))
                           for n in self.extras],
                "orgs": [info(n) for n in self.orgs],
                "cloud_models": sorted(self.cloud_cards(self.runtimes)),
                "roles": known_roles(mods, self.allm),
                "model_url_default": DEFAULT_URL,
            },
        }

    def describe(self, state, models, names=None):
        names = names or self.module_list(state["dirs"], state["stacks"], state["runtimes"], state["extras"],
                                          state["org"], state["other"])
        lang = state["lang"]
        out = [f".jdi/settings.json     language: {lang}" if lang else
               ".jdi/settings.json     language: not set — the language of each request",
               f".jdi/modules.json      {', '.join(names) or 'none'}"]
        dirs = [self.title(d) for d in state["dirs"]]
        out.append(f"  directions: {', '.join(dirs) or 'none'}; stack: {', '.join(state['stacks']) or 'none'}")
        for d in state["dirs"]:
            if d in self.stack_dirs and not any(d in self.chains[s] for s in state["stacks"]):
                out.append(f"  {self.title(d)}: " + ("no stack module yet" if not self.stacks_of(d) else "no stack chosen")
                           + " — general rules of the direction only")
        if models is None:
            c = self.models_doc
            out.append(".jdi/models.json       " + (f"none — {self.no_config(state['runtimes'])}" if not c else
                                                   "mode session — every role on the environment's model (kept)"
                                                   if c.get("mode") == "session" else
                                                   f"mode {c.get('mode')}, default {c.get('default')} (kept)"))
        elif models["mode"] == "cloud":
            out.append(".jdi/models.json       " + ("removed — " if self.models_doc else "none — ")
                       + self.no_config(state["runtimes"]))
        elif models["mode"] == "session":
            out.append('.jdi/models.json       {"mode": "session"} — every role on the environment\'s model')
        elif models["mode"] == "roles":
            per = ", ".join(f"{r} — {m}" for r, m in models["roles"].items()) or "none"
            out.append(f".jdi/models.json       cloud per role: default {models['default']}; own: {per}; ladder "
                       + " → ".join(models["ladder"]) + ("; pick on" if models["pick"] else ""))
        elif models["mode"] == "ladder":
            out.append(".jdi/models.json       cloud by task size: plan tasks — " + " → ".join(models["ladder"])
                       + f" (models.py pick), other roles — {models['ladder'][-2]}")
        else:
            m = models
            what = "all roles" if m["mode"] == "local" else f"roles {', '.join(m['local_roles'])}; others — {m['cloud']}"
            out.append(f".jdi/models.json       {m['mode']}: {m['model']} — {what}")
            out.append(f".jdi/models/{file_name(m['model'])}  card"
                       + (f", window {m['window']} ({m['note']})" if m["window"] else f" ({m['note'] or 'window unknown'})"))
            out.append(f".jdi/models.local.json {m['model']} → {m['url']} (not in git)")
        out.append(f".jdi/{STATS_FILE} shared task statistics: " + (f"{state['stats']} (not in git)" if state.get("stats")
                                                                      else "off"))
        return out

    def no_config(self, runtimes) -> str:
        """What runs the roles without a model config: the runtime default, else the environment's model."""
        cfg = self.preset(runtimes, every=True)
        if not cfg:
            return "the environment's model"
        return ("the runtime default: plan tasks " + " → ".join(cfg.get("ladder") or []) + f" (models.py pick), other roles "
                f"{cfg.get('default')}" if cfg.get("pick") else f"the runtime default: {cfg.get('default')}")

    def row(self, name, old):
        """A project list line: a pack module — `{"name", "pack"}` (no path: copied into the project, the source — in
        `.jdi/settings.json`); otherwise the kept line or `{DF}/modules/<name>`."""
        pack = self.allm.get(name, {}).get("_pack")
        if pack:
            return {k: v for k, v in (old or {}).items() if k not in ("source", "pack")} | {"name": name, "pack": pack}
        if old and old.get("pack"):  # was a pack module, now the framework's own
            old = None
        return old or {"name": name, "source": f"{{DF}}/modules/{name}"}

    def write(self, state, names, models, roles):
        p = self.project
        out = []
        doc = dict(self.list_doc or {})
        old = {m.get("name"): m for m in doc.get("modules", []) if isinstance(m, dict)}
        names = [n for n in old if n in names] + [n for n in names if n not in old]  # kept modules keep their order
        doc["modules"] = [self.row(n, old.get(n)) for n in names]
        out.append(write_json(self.path("modules.json"), doc, p))
        if state["lang"] or self.a.warn_line:
            s = dict(self.settings)
            if state["lang"]:
                s["language"] = state["lang"]
            if self.a.warn_line:  # the red chat warning status line (modules' runtime install reads it)
                s["warn_line"] = self.a.warn_line == "on"
            out.append(write_json(self.path("settings.json"), s, p))
        if models and models["mode"] == "cloud" and self.models_doc:
            self.path("models.json").unlink()
            out.append(f"removed .jdi/models.json — {self.no_config(state['runtimes'])} (cards and addresses kept)")
        elif models and models["mode"] == "session":
            out.append(write_json(self.path("models.json"), {"mode": "session"}, p) + " (every role on the environment's model)")
        elif models and models["mode"] == "roles":
            cfg = {"mode": "per-role", "default": models["default"], "roles": models["roles"], "ladder": models["ladder"]}
            if models["pick"]:
                cfg["pick"] = True
            out.append(write_json(self.path("models.json"), cfg, p) + " (cloud per role)")
        elif models and models["mode"] == "ladder":
            cfg = models.get("config") or {"mode": "per-role", "default": models["ladder"][-2], "ladder": models["ladder"],
                                           "pick": True}
            out.append(write_json(self.path("models.json"), cfg, p) + " (cloud by task size: models.py pick before each plan task)")
        elif models and models["mode"] in ("local", "hybrid"):
            m = models
            local_roles = m["local_roles"] if m["mode"] == "hybrid" else roles
            card_path = self.path("models", file_name(m["model"]))
            have = read_json(card_path)
            if isinstance(have, dict) and have.get("name") == m["model"] and not card_problems(m["model"], have):
                card = dict(have)
                card["roles"] = list(dict.fromkeys(list(have.get("roles") or []) + local_roles))
                src = "kept, roles added"
            else:
                card, src = make_card(m["model"], m["window"], local_roles)
            line = write_json(card_path, card, p)
            out.append(f"{line} ({src})")
            rel = card_path.relative_to(p).as_posix()
            cfg = dict(self.models_doc or {})
            cards = dict(cfg.get("cards") or {}) if isinstance(cfg.get("cards"), dict) else {}
            cards[m["model"]] = rel
            if m["mode"] == "local":
                cfg = {"mode": "single", "default": m["model"], "cards": cards, "ladder": [m["model"], HUMAN]}
            else:
                cfg = {"mode": "per-role", "default": m["cloud"], "roles": {r: m["model"] for r in m["local_roles"]},
                       "cards": cards, "ladder": [m["model"], m["cloud"], HUMAN]}
            out.append(write_json(self.path("models.json"), cfg, p))
            loc = dict(self.local_doc)
            ms = dict(loc.get("models") or {}) if isinstance(loc.get("models"), dict) else {}
            entry = dict(ms.get(m["model"]) or {})
            entry["url"] = m["url"]
            ms[m["model"]] = entry
            loc["models"] = ms
            out.append(write_json(self.path("models.local.json"), loc, p) + " (address; not in git)")
            out.append(f"        or per machine: export {env_name(m['model'], 'URL')}={m['url']}")
            if m["mode"] == "hybrid":
                out += self.cloud_card(m["cloud"], state["runtimes"], cfg)
        out += self.write_stats(state.get("stats"))
        return out

    def write_stats(self, folder) -> list[str]:
        """`.jdi/settings.local.json` key `stats_dir`; the folder is created; off — the key removed."""
        if (folder or None) == (self.local_settings.get(STATS_KEY) or None):
            return []
        loc = dict(self.local_settings)
        out = []
        if folder:
            loc[STATS_KEY] = folder
            try:
                Path(folder).mkdir(parents=True, exist_ok=True)
            except OSError as e:
                out.append(f"warning shared statistics folder {folder}: {type(e).__name__} — no lines until it is writable")
        else:
            loc.pop(STATS_KEY, None)
        path = self.path(STATS_FILE)
        if loc:
            out.insert(0, write_json(path, loc, self.project) + " (shared task statistics; not in git)")
        elif path.is_file():
            path.unlink()
            out.insert(0, f"removed .jdi/{STATS_FILE} — shared task statistics off")
        return out

    def cloud_card(self, name, runtimes, cfg) -> list[str]:
        """Hybrid: the cloud card is reachable — from a project runtime's slot, else copied into `.jdi/models/`; warning
        for a runtime that reaches the local model only via a gateway (slot `runtime.request`)."""
        out = []
        mine = self.cloud_cards(runtimes)
        if name not in mine:
            card = self.cloud_cards(self.runtimes)[name]
            path = self.path("models", file_name(name))
            out.append(write_json(path, card, self.project) + " (cloud card: its runtime module is not in the project)")
            cfg.setdefault("cards", {})[name] = path.relative_to(self.project).as_posix()
            out.append(write_json(self.path("models.json"), cfg, self.project))
        from runtime import request  # noqa: E402 — the module list is written above
        for r in request(self.project):
            if r.get("server_models") == "gateway":
                out.append(f"warning {self.title(r['runtime'])}: local roles need a gateway (LiteLLM, claude-code-router) — "
                           f"approaches/process/models.md, «How a role gets to a model»; nothing is installed automatically")
        return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--yes", action="store_true", help="no questions: flags, else current, else detect")
    ap.add_argument("--lang")
    ap.add_argument("--runtime", help="runtime module names, comma-separated, or all")
    ap.add_argument("--directions", help="direction module names, comma-separated")
    ap.add_argument("--stack", help="stack module names, comma-separated")
    ap.add_argument("--model", help="local model name on the server (one model for all roles)")
    ap.add_argument("--model-url", help="model server: Ollama or OpenAI-compatible")
    ap.add_argument("--hybrid", action="store_true", help="hybrid: --local-roles on --model, the rest on --cloud-model")
    ap.add_argument("--pick", action="store_true", help="cloud by task size: ladder sonnet → opus → human, pick on")
    ap.add_argument("--local-roles", help="roles on the local model, comma-separated")
    ap.add_argument("--cloud-model", help="cloud model card name for the session and the other roles")
    ap.add_argument("--role-models", help="cloud per role: role=model pairs, comma-separated (e.g. code=sonnet,review=opus)")
    ap.add_argument("--default-model", help="cloud per role: the model of the session and unlisted roles")
    ap.add_argument("--ladder", help="cloud per role: escalation steps, cheap to strong, comma-separated (human added last)")
    ap.add_argument("--stats-dir", help="shared task statistics folder (tools/metrics/stats.py); empty — off")
    ap.add_argument("--warn-line", choices=["on", "off"],
                    help="the red status line «no personal data, passwords or corporate information in the chat» (default on; only when no status line of one's own is set)")
    ap.add_argument("--extras", help="hosting / IDE / tests / tracker module names, comma-separated (the whole list; empty — none)")
    ap.add_argument("--org", help="organization module name; none — no organization module")
    ap.add_argument("--cloud", action="store_true", help="models: no model config (removed) — the runtime default, else the environment's model")
    ap.add_argument("--session-model", action="store_true",
                    help='models: every role on the environment\'s model — .jdi/models.json {"mode": "session"}')
    ap.add_argument("--describe", action="store_true", help="JSON of the steps' options and current values; writes nothing")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if not project.is_dir():
        print(f"wizard: no folder {project}", file=sys.stderr)
        return 2
    w = Wizard(project, a)
    if a.describe:
        print(json.dumps(w.description(), ensure_ascii=False, indent=1))
        return 0
    return w.run()


if __name__ == "__main__":
    sys.exit(main())
