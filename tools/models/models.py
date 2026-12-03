#!/usr/bin/env python3
"""Role models of a project (`approaches/process/models.md`): cards, config «role → model», addresses — checked before a task.

  models.py check --project P [--ping] [--probe]
                                         — config, cards, addresses, the full request against the window; --ping — GET
                                           <address>/models; --probe — one tiny chat request to each server model (the
                                           card's `thinking` as `reasoning_effort`; thinking on — room for reasoning):
                                           an empty answer or a cut-off one — a finding; card `tools: native` — also a
                                           tool call with TAB-indented code: dropped (empty, no call) — a finding
  models.py show --project P             — role → model: window, rules, address (yes/no, where it is read from by the
                                           runtime; key never printed)
  models.py next <model> --project P     — next step of the escalation ladder (`ladder`): model name or human
  models.py pick --task K --role R [--id T] --project P
                                         — the model for plan row T of a role (`"pick": true` in a per-role config,
                                           default off): the first `ladder` model whose card takes the role and fits the
                                           row's `task_limit`; written as a `mode: next` row — `next` escalates from it;
                                           off or nothing fits — the config's model. One line: `<model> — <reason>`
  models.py delegate --role R (--tokens N | --file LOG) --project P
                                         — one line `self` | `delegate <model>` and the reason — hand reading N
                                           tokens of output to a helper agent on the first `ladder` model priced below
                                           the role's only when N × Pr > (runtime fixed part + brief + N) × Pc + brief
                                           × R × Pr + answer × (R × Pc + Pr) (card `price` — input; output × R =
                                           OUTPUT_RATIO, `usage.py`); no config nor runtime default, mode
                                           single/session, no price, nothing cheaper — `self`
  models.py next --task K --role R [--id T] --project P
                                         — after a role attempt (`approaches/process/models.md`, «Escalation»): one
                                           line `retry` | `split` | `escalate <model>` | `human` (or `accepted` — the
                                           last attempt passed) and the reason. Attempts — rows `mode: attempt` of
                                           `{TASKS}/<K>/checks.jsonl` (written by `result.py check`, `selfcheck.py
                                           gate --accept`; outcome `env` — not counted; no --id, no
                                           plan.md, a state.md — id = K): failures on the current model since its last pass over the card's
                                           `retries` (no card — 1); a red fix run with the content of the previous red
                                           run («same answer again») — no retry; then plan row T over the card's
                                           `task_limit` (`plan.py` `limit_problems`) — split; then the next `ladder`
                                           step (mode single, not in the ladder — human). An escalation is written as
                                           a row `mode: next`: the current model of the role is the last escalation,
                                           else the config's — state in files, a session restart loses nothing

Cards — slot `model.cards` of the project modules and their chains (map: name → JSON file, replaced by key: the more
specific module wins) and the config field `cards` (project's own models: name → path from the project root). Config —
`.jdi/models.json` (in git, no addresses or keys); address and key — env `JDI_MODEL_<NAME>_URL`, `JDI_MODEL_<NAME>_KEY`
(<NAME> — model name upper-cased, non-alphanumerics → `_`) or a local `.jdi/models.local.json`
`{"models": {"<name>": {"url": "…", "key": "…"}}}` — outside git: `check` adds it to `.git/info/exclude`.
Full request (`approaches/process/models.md`, «Compact orchestrator»): the runtime's fixed part (slot `runtime.request`:
base prompt, tool schemas, MCP, skill lists, role text the runtime loads once — `load`), the rules (session model — `default`: compact — the orchestrator pack of
`tools/context/pack.py`, else its full files; a role with `rules: pack` — `pack_budget`) and `output_tokens` — over
`context_tokens` — a finding; compact: the pack's mandatory blocks over its budget (`pack.py orchestrator` exit 3) —
a finding. A server model and a runtime that routes it only via a gateway — a finding.
No config — the runtime default: slot `model.default` of the runtime module (a config file in its data; Claude
Code — the ladder sonnet → opus → human with `pick` on, other roles on opus), used by `check`, `show`, `next` and `pick`
(and the attempt rows' model) when every project runtime fills the slot — `show` and `check` name it on their first line;
no default either — every role runs on the runtime model: `check` — exit 0 and a line saying so; `show` — also the
line `session (orchestrator): the runtime model — …` (no card: not compact). Config `{"mode": "session"}` — the same
explicitly, the runtime default not read (a gateway with one model, no opus access): launches name no model, `pick` off. Other readers of the config (`pack.py`,
`squeeze.py`, `opencode/install.py` …) see only a config file.
Output is bounded: up to 20 findings, the rest as a count.
`show` ends with the line `parallel developers: …` — the concurrent developer limit of `approaches/process/planning.md`
(«Team»: DEVELOPERS) capped by the card `parallel` of the code role's model.
Exit: 0 — clean; 1 — findings; 2 — model not in the ladder (`next <model>`), config does not parse.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DF = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DF / "tools" / "modules"))
from manifest import chain, chain_spec, manifests, project_modules, role_names  # noqa: E402
from workdir import TASKS_REL, check_key, env, task_dir, work_path  # noqa: E402

CONFIG = Path(".jdi") / "models.json"
LOCAL = Path(".jdi") / "models.local.json"
SLOT = "model.cards"
DEFAULT_SLOT = "model.default"  # runtime module: the config a project without its own runs on
HUMAN = "human"
MODES = ("single", "per-role")
SESSION = "session"  # `{"mode": "session"}` — the explicit opt-out: every role on the runtime's model, no runtime default
PROVIDERS = ("runtime", "openai-compatible")
TOOLS = ("native", "json", "none")
RULES = ("full", "pack")
LIMIT_KEYS = ("files", "layers", "steps", "lines")
FIELDS = {"name", "id", "provider", "context_tokens", "output_tokens", "tools", "task_limit", "like_limit", "rules",
          "pack_budget", "roles", "parallel", "retries", "chars_per_token", "web", "thinking", "squeeze", "about", "price"}
THINKING = ("off", "low", "medium", "high")  # card `thinking` → OpenAI-compatible `reasoning_effort` (off — "none")
CHARS_PER_TOKEN = 3.5
SQUEEZE_MIN = 20  # least card `squeeze` line count (`tools/guard/squeeze.py`; the opencode plugin skips shorter output)
COMPACT_WINDOW = 65536  # session model window under — compact orchestrator (`models.md`, «Compact orchestrator»)
ORCHESTRATOR_FILES = ("skills/jdi/SKILL.md", "core/principles.md", "approaches/process/role-chain.md")  # full mode
PROBE = "Reply with the single word OK."
PROBE_TOKENS, PROBE_THINKING, PROBE_TIMEOUT = 64, 2048, 300  # output for the probe: plain / a thinking model; seconds
# second probe step (card `tools: native`): a tool call whose argument is multi-line code with TAB indentation — a model
# writes raw tabs into the call JSON, a server that cannot parse them drops the call (an empty answer)
PROBE_CODE = "func f() {\n\tif true {\n\t\treturn\n\t}\n}\n"
PROBE_TOOL = {"type": "function", "function": {"name": "write", "description": "Write a file.", "parameters": {
    "type": "object", "properties": {"filePath": {"type": "string"}, "content": {"type": "string"}},
    "required": ["filePath", "content"]}}}
PROBE_TOOL_ASK = ("Call the write tool once: filePath probe.go, content — exactly this Go code, indented with TAB "
                  "characters:\n" + PROBE_CODE)
PROBE_TOOL_TOKENS = 256
WORK_TOKENS = 8000  # window reserve for the role's work: tool calls and results, reading code (`models.md`, task size)
WORK_SHARE = 8  # small window: reserve at most 1/8 of it, otherwise no room is left for the task context
BRIEF_TOKENS = 500  # helper agent brief (`delegate`): what to find, where, the answer form
ANSWER_TOKENS = 1000  # helper agent answer: up to ~30 lines of `file:line` + excerpt


def work_tokens(card: dict) -> int:
    """Window reserve for the role's work (`models.md`, task size): WORK_TOKENS, at most 1/WORK_SHARE of the window."""
    return min(WORK_TOKENS, card["context_tokens"] // WORK_SHARE)


def server_card(card: dict | None) -> bool:
    """A server model card: the runtime may load MCP tool schemas upfront for it (`runtime.request`, `mcp_upfront`)."""
    return (card or {}).get("provider") == "openai-compatible"


def runtime_fixed(project, card: dict | None = None) -> int:
    """The runtime's fixed request part (slot `runtime.request`) for the model of `card`: the largest over the project
    runtimes, 0 without it."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from runtime import fixed_tokens, request  # noqa: E402
    return max((fixed_tokens(r, server_card(card)) for r in request(project)), default=0)


def role_budget(card: dict | None, fixed: int, rules: int | None = None) -> int | None:
    """Task context budget of a role: window − output − work reserve − runtime fixed part − rules pack
    (`rules` — tokens taken; default — the card's pack_budget under `rules: pack`, else 0)."""
    if not card or not pos_int(card.get("context_tokens")):
        return None
    if rules is None:
        rules = card.get("pack_budget", 0) if card.get("rules") == "pack" else 0
    return card["context_tokens"] - card.get("output_tokens", 0) - work_tokens(card) - fixed - (rules or 0)
SHOW_MAX = 20
DEVELOPERS = {"feature": 3, "refactor": 5, "migrate": 5}  # concurrent developers by plan mode — planning.md, «Team»
def _roles():
    """`tools/metrics/roles.py` — the role table, by path (other `roles.py` may be on sys.path)."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("jdi_roles", Path(__file__).resolve().parents[1] / "metrics" / "roles.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# core role → agent (the role table); others — jdi-<role>, a module role — its agent
_ROLES = _roles()
ROLE_AGENT = {r: _ROLES.agent(r) for r in _ROLES.AGENT_OF}
ATTEMPT, DECISION = "attempt", "next"  # checks.jsonl row modes: a role attempt, an escalation written by `next`
ENV = "env"  # attempt outcome: the environment did not let the check run — not a role fail
SECRET_FIELD = re.compile(r'"(?:url|base_url|key|api_key|token)"\s*:', re.I)
ADDRESS = re.compile(r"https?://[^\s\"'/]+:\d+")


def pos_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def card_problems(name: str, card) -> list[str]:
    """Fields of a model card; shared with `tools/modules/check.py` (shape of slot `model.cards`)."""
    if not isinstance(card, dict):
        return [f"card {name}: a JSON object is required"]
    out = [f"card {name}: unknown field {k}" for k in sorted(set(card) - FIELDS)]
    w = f"card {name}"
    if card.get("name") != name:
        out.append(f"{w}: name {card.get('name')!r} — expected {name!r} (the name in the slot and config)")
    if card.get("provider") not in PROVIDERS:
        out.append(f"{w}: provider — {' or '.join(PROVIDERS)}")
    for k in ("context_tokens", "output_tokens"):
        if not pos_int(card.get(k)):
            out.append(f"{w}: {k} — integer > 0")
    if pos_int(card.get("context_tokens")) and pos_int(card.get("output_tokens")) \
            and card["output_tokens"] >= card["context_tokens"]:
        out.append(f"{w}: output_tokens >= context_tokens")
    if card.get("tools") not in TOOLS:
        out.append(f"{w}: tools — {', '.join(TOOLS)}")
    if card.get("rules") not in RULES:
        out.append(f"{w}: rules — full or pack")
    for f in ("task_limit", "like_limit"):
        lim = card.get(f)
        if lim is None:
            continue
        if not isinstance(lim, dict):
            out.append(f"{w}: {f} — object {{{', '.join(LIMIT_KEYS)}}}")
        else:
            out += [f"{w}: {f}.{k} — unknown field" for k in sorted(set(lim) - set(LIMIT_KEYS))]
            out += [f"{w}: {f}.{k} — integer > 0 or null" for k in LIMIT_KEYS
                    if lim.get(k) is not None and not pos_int(lim.get(k))]
    if card.get("like_limit") is not None and card.get("task_limit") is None:
        out.append(f"{w}: like_limit without task_limit — a row by a sample gets a larger limit than the usual one")
    p = card.get("price")
    if p is not None and (not isinstance(p, (int, float)) or isinstance(p, bool) or p < 0):
        out.append(f"{w}: price — number >= 0 (USD per 1M input tokens; output and cache — by the ratios of "
                   f"tools/usage/usage.py)")
    pb = card.get("pack_budget")
    if card.get("rules") == "pack" and not pos_int(pb):
        out.append(f"{w}: rules pack — pack_budget required (integer > 0)")
    if pb is not None and not pos_int(pb):
        out.append(f"{w}: pack_budget — integer > 0")
    if pos_int(pb) and pos_int(card.get("context_tokens")) and pb >= card["context_tokens"]:
        out.append(f"{w}: pack_budget >= window context_tokens")
    if "roles" in card and not (isinstance(card["roles"], list) and all(isinstance(r, str) for r in card["roles"])):
        out.append(f"{w}: roles — list of role names")
    if "parallel" in card and not (isinstance(card["parallel"], int) and not isinstance(card["parallel"], bool)
                                   and card["parallel"] >= 1):
        out.append(f"{w}: parallel — integer >= 1")
    r = card.get("retries", 1)
    if not isinstance(r, int) or isinstance(r, bool) or r < 0:
        out.append(f"{w}: retries — integer >= 0")
    if not isinstance(card.get("web", False), bool):
        out.append(f"{w}: web — true or false (no field — false: the model does not search for new sources)")
    if "thinking" in card and card["thinking"] not in THINKING:
        out.append(f"{w}: thinking — {', '.join(THINKING)} (no field — the server default)")
    sq = card.get("squeeze")
    if "squeeze" in card and sq not in ("on", "off") and not (pos_int(sq) and sq >= SQUEEZE_MIN):
        out.append(f"{w}: squeeze — on, off or a line count >= {SQUEEZE_MIN} (no field — on under the compact window)")
    c = card.get("chars_per_token", CHARS_PER_TOKEN)
    if not isinstance(c, (int, float)) or isinstance(c, bool) or c <= 0:
        out.append(f"{w}: chars_per_token — number > 0")
    return out


def compact(card: dict | None) -> bool:
    """The session model's card window is under COMPACT_WINDOW: the orchestrator reads its pack, short path only."""
    return bool(card) and pos_int(card.get("context_tokens")) and card["context_tokens"] < COMPACT_WINDOW


def env_name(model: str, what: str) -> str:
    return "JDI_MODEL_" + re.sub(r"[^A-Z0-9]", "_", model.upper()) + "_" + what


def project_chain(project: Path, allm: dict) -> list[str]:
    names, _ = project_modules(project, allm)
    mods = []
    for n in names:
        if n in allm:
            try:
                mods += [x for x in chain(n, allm) if x not in mods]
            except ValueError:
                mods.append(n)
    return mods


def card_knows_modules(card: dict, base: set) -> bool:
    """The card names module roles (not only base ones) — then its list is complete for module roles too."""
    return any(r not in base for r in card.get("roles", []))


def known_roles(mods: list[str], allm: dict) -> list[str]:
    roles = list(chain_spec()[0])
    for n in mods:
        roles += [r for r, _, _ in role_names(allm[n].get("slots", {}).get("roles", [])) if r and r not in roles]
    roles = list(dict.fromkeys(roles))  # a role named by its skill and its agent — once
    return roles


def load_json(path: Path):
    """(data, error)."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except OSError as e:
        return None, f"cannot read {path.name}: {e.strerror}"
    except ValueError as e:
        return None, f"{path.name}: JSON does not parse — {e}"


def runtime_default(runtimes: list[str], allm: dict, every: bool = True) -> tuple[dict | None, str, str | None]:
    """(config, where from, module) — slot `model.default` of the runtimes: with `every` only when each of them
    fills it (a runtime without one runs roles on its own session model — opencode; mixed — no default), else the first
    one that does; the first module's file wins. None — no default; a file that does not parse — ({}, error, module)."""
    have = [n for n in runtimes if isinstance(allm.get(n, {}).get("slots", {}).get(DEFAULT_SLOT), str)]
    if not have or (every and len(have) != len(runtimes)):
        return None, "", None
    n = have[0]
    rel = allm[n]["slots"][DEFAULT_SLOT]
    data, err = load_json(allm[n]["_dir"] / rel)
    if err or not isinstance(data, dict):
        return {}, f"{n}:{rel}: {err or 'an object is required'}", n
    return data, f"{n}:{rel}", n


def default_problems(cfg, cards) -> list[str]:
    """Shape of a runtime's `model.default` (`tools/modules/check.py`): the config fields, `mode`, models named in it — the
    module's own cards (`cards` — their names), the ladder ends with `human`; a project's own cards are not allowed there."""
    if not isinstance(cfg, dict):
        return ["an object in the .jdi/models.json form is required"]
    out = [f"unknown field {k}" for k in sorted(set(cfg) - {"mode", "default", "roles", "ladder", "pick"})]
    if cfg.get("mode") not in MODES:
        out.append(f"mode — {' or '.join(MODES)}")
    roles = cfg.get("roles") if isinstance(cfg.get("roles"), dict) else {}
    ladder = cfg.get("ladder") if isinstance(cfg.get("ladder"), list) else []
    named = [cfg.get("default")] + list(roles.values()) + [x for x in ladder if x != HUMAN]
    out += [f"model {x!r} — not a card of the module ({', '.join(sorted(cards)) or 'none'})" for x in dict.fromkeys(named)
            if x not in cards]
    if ladder and ladder[-1] != HUMAN:
        out.append(f"ladder — {HUMAN} last")
    if "pick" in cfg and not isinstance(cfg["pick"], bool):
        out.append("pick — true or false")
    return out


def project_default(project: Path, allm: dict) -> tuple[dict | None, str, str | None]:
    """The runtime default of the project's runtimes (`tools/modules/runtime.py` `project_runtimes`)."""
    sys.path.insert(0, str(DF / "tools" / "modules"))
    from runtime import project_runtimes  # noqa: PLC0415 — the project runtimes' owner
    return runtime_default(project_runtimes(project, allm), allm)


class Models:
    """Config, cards and addresses of the project models. `runtime_default` — without a config file, the runtime module's
    `model.default` (`self.default_from` — where from); off — as before: no file, no config."""

    def __init__(self, project: Path, runtime_default: bool = False):
        self.project = project
        self.problems: list[str] = []
        self.allm = manifests()
        self.mods = project_chain(project, self.allm)
        self.roles = known_roles(self.mods, self.allm)
        self.config = None
        self.session = False  # `{"mode": "session"}`: as without a config and without a runtime default
        self.default_from = ""
        self.cards: dict[str, tuple[dict | None, str]] = {}  # name → (card, where from)
        self.config_path = path = work_path(project, "models.json")
        self.local_path = work_path(project, "models.local.json")
        if path.is_file():
            self.config, err = load_json(path)
            if err:
                self.problems.append(err)
                self.config = None
                return
            if isinstance(self.config, dict) and self.config.get("mode") == SESSION:
                self.session, extra = True, sorted(set(self.config) - {"mode"})
                self.config = None
                if extra:
                    self.problems.append(f"{CONFIG}: mode {SESSION} — no other fields (every role on the runtime model): "
                                         f"{', '.join(extra)}")
                return
        elif runtime_default:
            cfg, where, mod = project_default(project, self.allm)
            if cfg is None:
                return
            if not cfg:
                self.problems.append(f"runtime default {where}")
                return
            self.config, self.default_from = cfg, where
            if mod not in self.mods:  # a listed project without its runtime: the default's cards come from that module
                self.mods = [mod] + self.mods
        else:
            return
        if not isinstance(self.config, dict):
            self.problems.append(f"{CONFIG}: an object is required")
            self.config = None
            return
        for n in self.mods:  # general to specific: a specific module replaces a card by key
            cards = self.allm[n].get("slots", {}).get(SLOT, {})
            for name, rel in (cards.items() if isinstance(cards, dict) else []):
                self.cards[name] = (self._card(self.allm[n]["_dir"] / rel, name), f"{n}:{rel}")
        own = self.config.get("cards", {})
        if not isinstance(own, dict):
            self.problems.append(f"{CONFIG}: cards — object «name → path from the project root»")
            own = {}
        for name, rel in own.items():
            path = project / str(rel)
            if not path.exists() and str(rel).startswith(".claude/models/"):  # transition: cards moved to .jdi/models/
                path = project / ".jdi" / str(rel)[len(".claude/"):]
            self.cards[name] = (self._card(path, name), f"project:{rel}")

    def _card(self, path: Path, name: str):
        data, err = load_json(path)
        if err:
            self.problems.append(f"card {name}: {err}")
        return data

    def model_of(self, role: str) -> str | None:
        c = self.config or {}
        roles = c.get("roles") if isinstance(c.get("roles"), dict) and c.get("mode") != "single" else {}
        return roles.get(role) or c.get("default")

    def card(self, model: str) -> dict | None:
        card = self.cards.get(model, (None, ""))[0]
        return card if isinstance(card, dict) else None

    def address(self, model: str) -> tuple[str | None, str | None, str]:
        """(address, key, where from): an env variable wins over the local file."""
        url, key = env(env_name(model, "URL")), env(env_name(model, "KEY"))
        where = "env variable" if url else ""
        local, _ = load_json(self.local_path) if self.local_path.is_file() else (None, None)
        entry = ((local or {}).get("models") or {}).get(model) if isinstance(local, dict) else None
        if isinstance(entry, dict):
            if not url and entry.get("url"):
                url, where = entry["url"], f"{LOCAL}"
            key = key or entry.get("key")
        return url, key, where

    def session_model(self) -> str | None:
        """The orchestrator's model: config `default` (`models.md`, «Compact orchestrator»)."""
        d = (self.config or {}).get("default")
        return d if isinstance(d, str) else None

    def request_findings(self, used: list[str]) -> list[str]:
        """The full request of each used model against its window; a server model behind a gateway-only runtime."""
        sys.path.insert(0, str(DF / "tools" / "modules"))
        from runtime import fixed_tokens, request  # noqa: E402
        rts = request(self.project)
        out = []
        session = self.session_model()
        for model in used:
            card = self.card(model)
            if not card or not pos_int(card.get("context_tokens")) or not pos_int(card.get("output_tokens")):
                continue
            cpt = card.get("chars_per_token", CHARS_PER_TOKEN)
            if model == session and compact(card):
                rules, what = orchestrator_pack_tokens(self.project), "orchestrator pack"
            elif model == session:
                rules = sum(math.ceil(len((DF / f).read_text(encoding="utf-8")) / cpt) for f in ORCHESTRATOR_FILES)
                what = "orchestrator rules in full"
            elif card.get("rules") == "pack":
                rules, what = card.get("pack_budget") or 0, "rules pack"
            else:
                rules, what = 0, "rules not counted"
            # agent-level tool switches are not trusted: the default agent with `-m` skips them
            own = max((fixed_tokens(r, server_card(card)) for r in rts), default=0)
            total = own + abs(rules or 0) + card["output_tokens"]
            role = model != session and card.get("rules") == "pack"  # a role also needs the reserve and a task context
            if total > card["context_tokens"]:
                out.append(f"warning model {model}: request ~{total} tok. > window {card['context_tokens']} — runtime "
                           f"{own} ({parts_line(rts, server_card(card))}), {what} {abs(rules or 0)}, output {card['output_tokens']}: "
                           f"the server cuts the prompt silently — {shrink_line(rts) or 'fewer MCP servers and skill lists (runtime.request)'}, "
                           f"or a model with a larger window")
            elif rules and rules < 0:  # mandatory pack blocks over its budget: pack.py orchestrator exits 3, the session stops
                out.append(f"warning model {model}: orchestrator pack does not fit — mandatory ~{-rules} tok. > window "
                           f"{card['context_tokens']} − output {card['output_tokens']} − reserve {work_tokens(card)} − "
                           f"runtime {own} ({parts_line(rts, server_card(card))}): "
                           f"{shrink_line(rts) or 'fewer MCP servers and skill lists (runtime.request)'}, "
                           f"or a model with a larger window")
            elif role and role_budget(card, own) <= 0:
                out.append(f"warning model {model}: no room for the task context — window {card['context_tokens']} − "
                           f"output {card['output_tokens']} − reserve {work_tokens(card)} − runtime {own} − rules pack "
                           f"{rules} ≤ 0: a smaller pack_budget, fewer MCP servers and skill lists (runtime.request), "
                           f"or a model with a larger window")
        server = [m for m in used if (self.card(m) or {}).get("provider") == "openai-compatible"]
        for r in rts:
            if r.get("server_models") == "gateway" and server:
                out.append(f"warning runtime {r['runtime']}: server model(s) {', '.join(server)} reach it only via a gateway "
                           f"(LiteLLM, claude-code-router; nothing is installed automatically) — approaches/process/models.md, "
                           f"«How a role gets to a model», «Gateway»; without it these roles run on the session model")
        return out

    def check(self, ping=False, probe_chat=False) -> list[str]:
        out = list(self.problems)
        c = self.config
        if c is None:
            return out
        p = f"runtime default {self.default_from}" if self.default_from else str(CONFIG)
        if c.get("mode") not in MODES:
            out.append(f"{p}: mode — single or per-role")
        if not isinstance(c.get("default"), str):
            out.append(f"{p}: default — model name (single — the model of all roles, per-role — of roles without a line in roles)")
        roles = c.get("roles", {})
        if not isinstance(roles, dict):
            out.append(f"{p}: roles — object «role → model»")
            roles = {}
        if c.get("mode") == "single" and roles:
            out.append(f"{p}: mode single with roles — single mode assigns no roles, remove roles or use mode per-role")
        out += [f"{p}: unknown field {k}" for k in sorted(set(c) - {"mode", "default", "roles", "ladder", "cards", "pick"})]
        if "pick" in c and not isinstance(c["pick"], bool):
            out.append(f"{p}: pick — true or false")
        for role, model in roles.items():
            if role not in self.roles:
                out.append(f"{p}: role {role} — unknown (roles: {', '.join(self.roles)})")
            if not isinstance(model, str):
                out.append(f"{p}: role {role} — model as a string")
        text = self.config_path.read_text(encoding="utf-8") if self.config_path.is_file() else ""
        if SECRET_FIELD.search(text) or ADDRESS.search(text):
            out.append(f"{p}: model address or key in a file tracked by git — move it to {LOCAL} or {env_name('<name>', 'URL')}")
        local = self.local_path
        rel = local.relative_to(self.project)
        if local.is_file() and tracked(self.project, rel):
            out.append(f"{rel}: tracked by git — addresses and keys are not committed: git rm --cached {rel}")
        ladder = c.get("ladder", [])
        if not isinstance(ladder, list) or not all(isinstance(x, str) for x in ladder):
            out.append(f"{p}: ladder — list of model names, {HUMAN} last")
            ladder = []
        used = [m for m in [c.get("default")] + list(roles.values()) + ladder if isinstance(m, str) and m != HUMAN]
        for model in dict.fromkeys(used):
            card = self.cards.get(model, (None, ""))[0]
            if model not in self.cards:
                out.append(f"model {model}: no card (slot {SLOT} of the project modules or cards in {p})")
                continue
            if card is None:
                continue
            out += card_problems(model, card)
            if not isinstance(card, dict):
                continue
            if card.get("provider") != "runtime":
                url, _, _ = self.address(model)
                if not url:
                    out.append(f"model {model}: no address — {env_name(model, 'URL')} or {LOCAL}")
                else:
                    if ping:
                        out.append(probe(model, url, self.address(model)[1]))
                    if probe_chat:
                        out.append(probe_answer(model, url, self.address(model)[1], card.get("thinking"), card.get("tools")))
        base = set(chain_spec()[0])
        for role in self.roles:
            model = self.model_of(role)
            card = self.card(model) if isinstance(model, str) else None
            # a card lists the base roles it takes; a module role it does not name — the card says nothing about it
            if card and isinstance(card.get("roles"), list) and role not in card["roles"] and (role in base or card_knows_modules(card, base)):
                out.append(f"role {role} on model {model}: the role is not in the card (roles: {', '.join(card['roles'])})")
        if ladder:
            seen = set()
            for m in ladder:
                if m in seen:
                    out.append(f"{p}: ladder — {m} twice (escalation loop)")
                seen.add(m)
            if ladder[-1] != HUMAN:
                out.append(f"{p}: ladder — {HUMAN} last: after the strongest model comes the user")
            if HUMAN in ladder[:-1]:
                out.append(f"{p}: ladder — {HUMAN} only last")
            wins = [(m, (self.card(m) or {}).get("context_tokens")) for m in ladder if m != HUMAN]
            for (a, wa), (b, wb) in zip(wins, wins[1:]):
                if pos_int(wa) and pos_int(wb) and wb < wa:
                    out.append(f"{p}: ladder — {b} (window {wb}) after {a} (window {wa}): steps go by growing window")
        elif c.get("mode") == "per-role":
            out.append(f"{p}: ladder — none: nowhere to escalate but the user (add [\"…\", \"{HUMAN}\"])")
        out += self.request_findings([m for m in dict.fromkeys(used) if m in self.cards])
        return [x for x in out if x]


def tracked(project: Path, rel: Path) -> bool:
    r = subprocess.run(["git", "-C", str(project), "ls-files", "--error-unmatch", str(rel)], capture_output=True)
    return r.returncode == 0


def exclude(project: Path, rel: Path):
    """The local address file goes to `.git/info/exclude`: it never reaches git (also `.jdi/.gitignore` of the install)."""
    r = subprocess.run(["git", "-C", str(project), "rev-parse", "--git-path", "info/exclude"], capture_output=True, text=True)
    if r.returncode:
        return
    ex = Path(r.stdout.strip())
    ex = ex if ex.is_absolute() else project / ex
    line = "/" + rel.as_posix()
    have = ex.read_text(encoding="utf-8").split("\n") if ex.is_file() else []
    if line not in have:
        ex.parent.mkdir(parents=True, exist_ok=True)
        with ex.open("a", encoding="utf-8") as f:
            f.write(line + "\n")


def probe(model: str, url: str, key: str | None) -> str:
    req = urllib.request.Request(url.rstrip("/") + "/models", headers={"Authorization": f"Bearer {key}"} if key else {})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return "" if r.status == 200 else f"model {model}: address answers {r.status}"
    except Exception as e:  # noqa: BLE001 — any network error is a probe finding
        return f"model {model}: address does not answer ({type(e).__name__})"


def reasoning_effort(thinking: str | None) -> str | None:
    """Card `thinking` → the OpenAI-compatible `reasoning_effort` value (Ollama: "none" turns thinking off); none — unset."""
    return {"off": "none"}.get(thinking, thinking) if thinking in THINKING else None


def probe_chat(url: str, key: str | None, body: dict) -> dict:
    """One non-streaming chat request; the first choice ({} — none). Network or parse error — raised."""
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})}
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=PROBE_TIMEOUT) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    return (data.get("choices") or [{}])[0] if isinstance(data, dict) else {}


def probe_answer(model: str, url: str, key: str | None, thinking: str | None = None, tools: str | None = None) -> str:
    """One tiny chat request: an empty answer or one cut by the length limit — a finding (`models.md`, «Before the task»).
    The card's `thinking` is sent as the runtime sends it; thinking on — PROBE_THINKING output tokens: reasoning comes first.
    Card `tools: native` — then `probe_tool`."""
    effort = reasoning_effort(thinking)
    body = {"model": model, "messages": [{"role": "user", "content": PROBE}],
            "max_tokens": PROBE_TOKENS if effort == "none" else PROBE_THINKING, "stream": False,
            **({"reasoning_effort": effort} if effort else {})}
    try:
        choice = probe_chat(url, key, body)
    except Exception as e:  # noqa: BLE001 — any network or parse error is a probe finding
        return f"warning model {model}: probe request failed ({type(e).__name__})"
    text = ((choice.get("message") or {}).get("content") or "").strip()
    if choice.get("finish_reason") == "length":
        if not text and (choice.get("message") or {}).get("reasoning"):
            return (f"warning model {model}: probe output spent on reasoning (finish_reason length, no answer) — "
                    f"card field thinking: off (approaches/process/models.md, «Configs»)")
        return f"warning model {model}: probe answer cut off (finish_reason length) — output limit or a truncated prompt"
    if not text:
        return f"warning model {model}: probe answer is empty — an empty answer is an error, not a result"
    return probe_tool(model, url, key, effort) if tools == "native" else ""


def probe_tool(model: str, url: str, key: str | None, effort: str | None) -> str:
    """A tool call with TAB-indented multi-line code: no call and no text — the server dropped the call (it cannot parse
    raw tabs in the model's tool-call JSON); text without a call — native tool calls unreliable."""
    body = {"model": model, "messages": [{"role": "user", "content": PROBE_TOOL_ASK}], "tools": [PROBE_TOOL],
            "max_tokens": PROBE_TOOL_TOKENS if effort == "none" else PROBE_THINKING, "stream": False,
            **({"reasoning_effort": effort} if effort else {})}
    try:
        choice = probe_chat(url, key, body)
    except Exception as e:  # noqa: BLE001
        return f"warning model {model}: tool-call probe request failed ({type(e).__name__})"
    msg = choice.get("message") or {}
    calls = msg.get("tool_calls") or []
    if calls:
        return ""
    if choice.get("finish_reason") == "length":
        return f"warning model {model}: tool-call probe cut off (finish_reason length) — output limit or thinking (card thinking: off)"
    if not (msg.get("content") or "").strip():
        return (f"warning model {model}: tool call with TAB-indented code dropped — empty answer, no tool call: the server "
                "cannot parse raw tabs in the model's tool-call JSON (seen: Ollama 0.40.13), every edit of tab-indented "
                "code (Go, Makefile) ends empty — options: another server or version (llama.cpp, vLLM), the code role on "
                "a cloud model (install.sh --hybrid), card tools: json")
    return (f"warning model {model}: tool-call probe answered with text, no tool call — native tool calls unreliable: "
            "card tools: json, or another model")


def parts_line(rts: list[dict], server: bool = False) -> str:
    """Parts of the first runtime's fixed request part (`runtime.request`), for a finding; `server` — `mcp_upfront` as mcp."""
    from runtime import FIXED_KEYS  # noqa: E402 — tools/modules is on the path (request_findings)
    if not rts:
        return "no runtime.request slot"
    r = dict(rts[0])
    if server and isinstance(r.get("mcp_upfront"), int):
        r["mcp"] = r["mcp_upfront"]
    return ", ".join(f"{k} {r.get(k, 0)}" for k in FIXED_KEYS)


def shrink_line(rts: list[dict]) -> str:
    return "; ".join(r["shrink"] for r in rts if isinstance(r.get("shrink"), str))


def orchestrator_pack_tokens(project: Path) -> int:
    """Tokens of the compact orchestrator pack (`tools/context/pack.py orchestrator --dry`); mandatory blocks over its
    budget (exit 3) — minus their tokens; not built — 0."""
    sys.path.insert(0, str(DF / "tools" / "context"))
    try:
        import pack  # noqa: E402
        r = pack.build_orchestrator(project)
    except Exception:  # noqa: BLE001 — the estimate is a hint: a pack failure shows up in pack.py itself
        return 0
    return -(r.get("need") or 0) if r.get("code") == 3 else r.get("used") or 0


def card_steps(card: dict | None) -> int | None:
    """Hard step limit of a server model agent: the card's `task_limit.steps`; a runtime card or none — no limit
    (opencode `steps`, Claude Code `maxTurns` — written by the runtime install)."""
    if not card or card.get("provider") == "runtime":
        return None
    n = (card.get("task_limit") or {}).get("steps")
    return n if pos_int(n) else None


def agent_steps(project: Path, agents) -> dict[str, int]:
    """{agent name: card steps} — agents of roles whose config model has `card_steps`; jdi-qa — the qa-cases model."""
    m = Models(project)
    if m.config is None or m.problems:
        return {}
    out = {}
    for role in m.roles:
        agent = ROLE_AGENT.get(role) or (f"jdi-{role}" if f"jdi-{role}" in agents else role)
        model = m.model_of(role)
        if agent in agents and agent not in out and isinstance(model, str):
            out[agent] = card_steps(m.card(model))
    return {a: n for a, n in out.items() if n}


def parallel_line(m: Models) -> str:
    """Concurrent developers: the planning.md limit capped by the card `parallel` of the code role's model."""
    model = m.model_of("code")
    cap = (m.card(model) or {}).get("parallel") if isinstance(model, str) else None
    cap = cap if pos_int(cap) else None
    n = {k: min(v, cap) if cap else v for k, v in DEVELOPERS.items()}
    why = f"code on {model}, card parallel {cap}" if cap else f"code on {model or 'the runtime model'}, card without parallel"
    return (f"parallel developers: {n['feature']}, refactor/migrate {n['refactor']} "
            f"(planning.md limit {DEVELOPERS['feature']}/{DEVELOPERS['refactor']}; {why})")


def config_path(project) -> Path:
    """The project's model config `.jdi/models.json` (an older install — its old place)."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    from workdir import work_path  # noqa: PLC0415
    return work_path(Path(project), CONFIG.name)


def checks():
    """The check journal's owner (`tools/journal/journal.py`): every write and read of `checks.jsonl` goes through it."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    import journal  # noqa: PLC0415
    return journal


def journal_rows(project: Path, task: str) -> list[dict]:
    """Rows of the task's check journals — the project's and nested repositories' (`selfcheck.py gate --accept` writes the
    developer's acceptance in the service repository): `tools/journal/journal.py` `check_rows`, by time."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "journal"))
    from journal import check_rows  # noqa: PLC0415
    return check_rows(task_dir(project, task))


def current_model(m: Models, rows: list[dict], role: str, tid: str | None) -> str | None:
    """The model a role works on now: the last escalation written by `next`, else the config's."""
    esc = [r for r in rows if r.get("mode") == DECISION and r.get("role") == role and r.get("id") == tid]
    return esc[-1].get("model") if esc else m.model_of(role)


def task_id(project: Path, task: str, tid: str | None) -> str | None:
    """The attempt's plan task id; none and no plan.md, but state.md (short path, chain without architect) — the key."""
    folder = task_dir(project, task)
    if tid or (folder / "plan.md").is_file() or not (folder / "state.md").is_file():
        return tid
    return task


def record_attempt(project: Path, task: str, role: str, ok: bool | str, reason: str, tid: str | None = None,
                   model: str | None = None, by: str = "", same: str | None = None) -> None:
    """A role attempt → a `mode: attempt` row of `{TASKS}/<task>/checks.jsonl`; no task folder (or a key no folder can
    have) — nothing. `ok` — True / False, or ENV (outcome `env`: not counted by `next`). Never fails the caller: the journal
    is a record. `same` — a hash of what was checked (answer + artifacts): the last attempt row with the same role, id,
    outcome, reason and hash is the same check repeated on the same result — no second row."""
    try:
        folder = task_dir(project, task)
    except ValueError:
        return
    if not folder.is_dir():
        return
    tid = task_id(project, task, tid)
    try:
        model = model or current_model(Models(project, runtime_default=True), journal_rows(project, task), role, tid)
    except Exception:  # noqa: BLE001 — modules or config unparsable: the attempt is still written, model unknown
        model = model or None
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": ATTEMPT, "role": role, "id": tid,
           "model": model, "outcome": ok if ok == ENV else "pass" if ok else "fail", "reason": reason, "by": by}
    if same:
        row["same"] = same
        last = next((r for r in reversed(journal_rows(project, task)) if r.get("mode") == ATTEMPT), None)
        written = checks().check_row(folder, row)  # paths replaced and the reason cut — as the journal holds it
        if last and all(last.get(k) == written[k] for k in ("role", "id", "outcome", "reason", "same")):
            return
    checks().append_check(folder, row)


def same_answer(rows: list[dict]) -> bool:
    """The last check run is red with the content of an earlier red run of the same scope (`selfcheck.py` «same answer
    again»): another round will not help."""
    runs = [r for r in rows if r.get("mode") not in (ATTEMPT, DECISION) and "hash" in r]
    if not runs or runs[-1].get("code") != 1:
        return False
    last = runs[-1]
    return any(r.get("code") == 1 and r.get("hash") == last.get("hash") and r.get("files") == last.get("files")
               and r.get("mode") == last.get("mode") for r in runs[:-1])


def over_limit(project: Path, task: str, tid: str | None, card: dict | None) -> list[str]:
    """Plan row `tid` over the card's `task_limit` (`plan.py` `limit_problems`); no row, card or limit — empty."""
    if not tid or not card or not card.get("task_limit"):
        return []
    sys.path.insert(0, str(DF / "tools" / "plan"))
    sys.path.insert(0, str(DF / "tools" / "context"))
    import pack  # noqa: E402
    from plan import limit_problems, row_limit  # noqa: E402
    row = pack.plan_row(project, task, tid)
    return limit_problems(project, row, row_limit(project, row, card)[0])[0] if row else []


def next_step(project: Path, task: str, role: str, tid: str | None = None) -> tuple[str, str]:
    """(decision, reason) after a role attempt — see the module docstring; an escalation is written to the journal."""
    m = Models(project, runtime_default=True)
    rows = journal_rows(project, task)
    tid = task_id(project, task, tid)
    model = current_model(m, rows, role, tid)
    card = m.card(model) if isinstance(model, str) else None
    retries = card.get("retries", 1) if card else 1
    since = 0  # rows after the last escalation of this role
    for i, r in enumerate(rows):
        if r.get("mode") == DECISION and r.get("role") == role and r.get("id") == tid:
            since = i + 1
    mine = [r for r in rows[since:] if r.get("mode") == ATTEMPT and r.get("role") == role and r.get("id") == tid
            and r.get("outcome") != ENV]  # the environment's fault — not the role's
    fails = 0
    for r in reversed(mine):
        if r.get("outcome") == "pass":
            break
        fails += 1
    on = model or "the runtime model"
    if not fails:
        return ("accepted", f"the last attempt on {on} passed") if mine else ("retry", f"no failed attempt on {on} yet")
    count = f"{fails} fail{'s' if fails > 1 else ''} on {on}, retries={retries}"
    same = same_answer(rows[since:])
    if fails <= retries and not same:
        return "retry", count
    if same:
        count += "; same answer again"
    over = over_limit(project, task, tid, card)
    if over:
        return "split", f"{count}; {tid} over task_limit: {over[0]}"
    ladder = [x for x in ((m.config or {}).get("ladder") or []) if isinstance(x, str)]
    if (m.config or {}).get("mode") == "single" or model not in ladder:
        why = "mode single" if (m.config or {}).get("mode") == "single" else f"{on} not in the ladder"
        return HUMAN, f"{count}; {why}"
    nxt = ladder[ladder.index(model) + 1] if ladder.index(model) + 1 < len(ladder) else HUMAN
    if nxt == HUMAN:
        return HUMAN, f"{count}; {on} is the last ladder step"
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": DECISION, "role": role, "id": tid,
           "decision": "escalate", "model": nxt, "from": model, "reason": count}
    checks().append_check(task_dir(project, task), row)
    return f"escalate {nxt}", count


def pick(project: Path, task: str, role: str, tid: str | None, record: bool = True) -> tuple[str | None, str]:
    """(model, reason) for plan row `tid` of a role (`approaches/process/models.md`, «Model per plan task»): with
    `"pick": true` in a per-role config — the first `ladder` model whose card takes the role (`roles`, none — any) and
    fits the row (`task_limit`; a row with a `like:` mark naming an existing file or folder — `like_limit` when the card
    has one, `plan.py` `row_limit`, `limit_problems`); written as a `mode: next` row, so `next` escalates from it;
    off, single mode, no ladder or nothing fits — the config's model of the role; a limit that cannot be checked (a
    file given as text, no file of the row found under the project or its nested repositories) — the config's model too,
    with the reason: «not checked» is not «fits» (written too: reason «not checked: …»). No config file — the runtime default. `record` off — only the
    answer, nothing written (`tools/health/health.py`, `model-not-picked`)."""
    m = Models(project, runtime_default=True)
    c = m.config or {}
    own = m.model_of(role)
    if m.session:
        return own, f"pick off (mode {SESSION}: every role on the runtime model)"
    if not c.get("pick") or c.get("mode") != "per-role":
        return own, "pick off (`\"pick\": true` in a per-role config)" if c.get("mode") == "per-role" else "pick off (not per-role)"
    tid = task_id(project, task, tid)
    sys.path.insert(0, str(DF / "tools" / "plan"))
    sys.path.insert(0, str(DF / "tools" / "context"))
    import pack  # noqa: E402
    from plan import limit_problems, row_limit  # noqa: E402
    row = pack.plan_row(project, task, tid) if tid else None
    if not row:
        return own, f"no plan row {tid or '—'} — the config's model"
    def written(model, reason):
        """The decision row (`mode: next`, `decision: pick`): `next` escalates from it, health compares with it — also
        when the limit is not checked (the row's files do not exist yet: new files; later its size differs)."""
        if record:
            checks().append_check(task_dir(project, task), {
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": DECISION, "role": role, "id": tid,
                "decision": "pick", "model": model, "from": own, "reason": reason})
    # a limit that cannot be checked is not «fits»: a file given as text, or no file of the row found anywhere
    vague = limit_problems(project, row, {"files": 10 ** 6})[1]
    if vague:
        written(own, "not checked: a file given as text")
        return own, f"{tid}: a file given as text, not a path ({vague[:60]}) — the limit is not checked, the config's model"
    found = pack.task_files(project, row)
    if found and not any(fs for _, fs in found) and not (pack.task_layers(project, row)[0] or []):
        written(own, "not checked: no file of the row found")
        return own, (f"{tid}: no file of the row found under the project or its nested repositories (paths from another "
                     "root? `Paths from: <dir>` in the plan header) — the limit is not checked, the config's model")
    for model in [x for x in (c.get("ladder") or []) if isinstance(x, str) and x != HUMAN]:
        card = m.card(model)
        if not card or (card.get("roles") and role not in card["roles"]):
            continue
        lim, like = row_limit(project, row, card)
        over = limit_problems(project, row, lim)[0] if lim else []
        if over:
            continue
        written(model, "first ladder model fitting the row" + (f" (like: {like})" if like else ""))
        why = f" (like: {like} — like_limit)" if like else (" (task_limit)" if lim else "")
        return model, f"first ladder model whose card fits {tid}{why}"
    return own, f"no ladder model fits {tid} — the config's model"


def output_ratio() -> float:
    """Output price / input price — the one place: `usage.py` `call_cost` (cards carry the input price only). Imported
    on call: `models.py` is loaded by checks and hooks that do not ship `tools/usage`."""
    sys.path.insert(0, str(DF / "tools" / "usage"))
    from usage import OUTPUT_RATIO
    return OUTPUT_RATIO


def delegate_cost(tokens: int, pr: float, pc: float, fixed: int, ratio: float | None = None) -> tuple[float, float]:
    """(cost of reading `tokens` yourself, cost of the helper) in input-price units. The helper: its request on the
    cheap model (runtime fixed part + brief + the output) as input, the brief written by the role and the answer written by
    the helper — output (× `ratio`, `tools/usage/usage.py` `cost`), the answer read by the role as input."""
    ratio = output_ratio() if ratio is None else ratio
    return tokens * pr, ((fixed + BRIEF_TOKENS + tokens) * pc + BRIEF_TOKENS * ratio * pr
                         + ANSWER_TOKENS * ratio * pc + ANSWER_TOKENS * pr)


def delegate_pays(tokens: int, pr: float, pc: float, fixed: int, ratio: float | None = None) -> bool:
    """The helper pays off — strictly cheaper than reading it yourself (the break-even itself — `self`)."""
    own, helper = delegate_cost(tokens, pr, pc, fixed, ratio)
    return helper < own


def delegate(project: Path, role: str, tokens: int) -> tuple[str, str]:
    """(`self` | `delegate <model>`, reason) for `tokens` of output a role would read (`approaches/process/models.md`,
    «Helper agent»): the models config — the project's or the runtime default; the cheap model — the first `ladder`
    model priced below the role's; neither config, mode single or session, no price, no cheaper model — `self`; otherwise
    `delegate_pays`."""
    m = Models(project, runtime_default=True)
    c = m.config or {}
    if m.session or not c or c.get("mode") == "single":
        return "self", "one model (no config nor runtime default, mode single or session) — nothing cheaper to hand it to"
    own = m.model_of(role)
    card = m.card(own) if own else None
    pr = card.get("price") if card else None
    if not isinstance(pr, (int, float)) or isinstance(pr, bool):
        return "self", f"no price on the card of {own or 'the role model'}"
    cheap = next((x for x in (c.get("ladder") or []) if isinstance(x, str) and x not in (HUMAN, own)
                  and isinstance(p := (m.card(x) or {}).get("price"), (int, float)) and not isinstance(p, bool)
                  and p < pr), None)
    if not cheap:
        return "self", f"no ladder model priced below {own} ({pr})"
    pc = m.card(cheap)["price"]
    fixed = runtime_fixed(project, m.card(cheap))
    r = output_ratio()
    even = ((fixed + BRIEF_TOKENS) * pc + BRIEF_TOKENS * r * pr + ANSWER_TOKENS * (r * pc + pr)) / (pr - pc)
    pays = delegate_pays(tokens, pr, pc, fixed)
    why = (f"{tokens} tok {'>' if pays else '≤'} break-even {math.ceil(even)} ({own} {pr} → {cheap} {pc}; runtime part "
           f"{fixed}, brief {BRIEF_TOKENS}, answer {ANSWER_TOKENS}, output × {r})")
    return (f"delegate {cheap}", why) if pays else ("self", why)


def assignments(m: Models) -> list[tuple[str, str | None, dict | None]]:
    """[(role, model, card)] — project roles by the config."""
    return [(r, m.model_of(r), m.card(m.model_of(r)) if m.model_of(r) else None) for r in m.roles]


def slots_block(project: Path) -> list[str]:
    """Block «Models» for `tools/modules/slots.py` — only with a config; without one — empty (output unchanged)."""
    if not work_path(project, "models.json").is_file():
        return []
    m = Models(project)
    if m.session:  # every role on the runtime model: nothing for the orchestrator to read
        return []
    c = m.config or {}
    out = ["", "## Models", "",
           f"Config `{CONFIG}` (mode {c.get('mode', '?')}): how a role works on a model from the config, the rules pack "
           "and escalation — `{DF}/approaches/process/models.md`; before a task — "
           "`python3 {DF}/tools/models/models.py check --project <project root>`.", "",
           "| role | model | window | rules |", "|---|---|---|---|"]
    for role, model, card in assignments(m):
        if not card:
            out.append(f"| `{role}` | {model or '—'} | — | no card — `models.py check` |")
            continue
        rules = "full" if card.get("rules") != "pack" else (
            f"rules pack: `pack.py rules {role} …`, rule — `approaches/process/models.md`")
        out.append(f"| `{role}` | {model} | {card.get('context_tokens')} | {rules} |")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("check", "show", "next", "pick", "delegate"))
    ap.add_argument("model", nargs="?")
    ap.add_argument("--project", default=".")
    ap.add_argument("--ping", action="store_true")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--task", help=f"next: task key ({TASKS_REL}/<key>/checks.jsonl)")
    ap.add_argument("--role", help="next: the role of the attempts")
    ap.add_argument("--id", help="next: plan.md task id")
    ap.add_argument("--tokens", type=int, help="delegate: tokens of the output the role would read")
    ap.add_argument("--file", help="delegate: the output's file (its log) — tokens by size / the role card's chars_per_token")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if a.cmd == "delegate":
        if not a.role or (a.tokens is None) == (a.file is None):
            ap.error("delegate needs --role and one of --tokens, --file")
        n = a.tokens
        if a.file:
            m = Models(project, runtime_default=True)
            card = m.card(m.model_of(a.role) or "") or {}
            try:
                cpt = card.get("chars_per_token")
                cpt = cpt if isinstance(cpt, (int, float)) and not isinstance(cpt, bool) and cpt > 0 else CHARS_PER_TOKEN
                n = math.ceil(Path(a.file).stat().st_size / float(cpt))
            except OSError as e:
                ap.error(f"--file: {e.strerror}")
        word, why = delegate(project, a.role, n)
        print(f"{word} — {why}")
        return 0
    if a.task:
        try:
            check_key(a.task)
        except ValueError as e:
            ap.error(f"--task: {e}")
    if a.cmd == "pick":
        if not (a.task and a.role):
            ap.error("pick needs --task and --role")
        model, why = pick(project, a.task, a.role, a.id)
        print(f"{model or 'the runtime model'} — {why}")
        return 0
    if a.cmd == "next" and a.task:
        if not a.role:
            ap.error("next --task needs --role")
        word, why = next_step(project, a.task, a.role, a.id)
        print(f"{word} — {why}")
        return 0
    m = Models(project, runtime_default=True)
    if m.default_from and a.cmd in ("check", "show"):
        print(f"no models config ({CONFIG}) — the runtime default {m.default_from}")
    if m.config is None and not m.problems:
        print(f"{CONFIG} mode {SESSION} — every role runs on the runtime model, launches name no model, pick off" if m.session
              else f"no models config ({CONFIG}) — every role runs on the runtime model")
        if a.cmd == "show":
            print("session (orchestrator): the runtime model — no card, window unknown: full (not compact)")
            print(parallel_line(m))
        return 0 if a.cmd != "next" else 2
    if a.cmd == "check":
        found = m.check(a.ping, a.probe)
        if (project / LOCAL).is_file() and not tracked(project, LOCAL):
            exclude(project, LOCAL)
        for line in found[:SHOW_MAX]:
            print(line)
        if len(found) > SHOW_MAX:
            print(f"… {len(found) - SHOW_MAX} more")
        print(f"models: {len(found)} finding(s)")
        return 1 if found else 0
    if m.config is None:
        print("\n".join(m.problems[:SHOW_MAX]))
        return 2
    if a.cmd == "show":
        sys.path.insert(0, str(DF / "tools" / "modules"))
        from runtime import request  # noqa: E402
        env_only = [r["runtime"] for r in request(project) if r.get("address") == "env"]
        session = m.session_model()
        if session:
            card = m.card(session)
            print(f"session (orchestrator): {session}" + (f" — window {card.get('context_tokens')}, "
                                                          f"{'compact: orchestrator pack, short path only' if compact(card) else 'full'}"
                                                          if card else " — no card"))
        for role, model, card in assignments(m):
            if not card:
                print(f"{role}: {model or '—'} — no card")
                continue
            url, key, where = m.address(model)
            addr = "runtime" if card.get("provider") == "runtime" else (
                f"address — {where}" + (", key set" if key else "") if url else "no address")
            if card.get("provider") != "runtime" and where != "env variable" and env_only:
                addr += f" (runtime {', '.join(env_only)} reads only {env_name(model, 'URL')} — not set)"
            web = "web" if card.get("web") is True else "no web"
            print(f"{role}: {model} — window {card.get('context_tokens')}, rules {card.get('rules')}, {web}, {addr}")
        c = m.config or {}
        if c.get("pick") and c.get("mode") == "per-role":
            print("plan rows: " + " → ".join(map(str, c.get("ladder") or [])) + " — `models.py pick --task K --role R --id T` "
                  "per row (the first that fits the row's size), the role's model above — the other launches")
        print(parallel_line(m))
        return 0
    ladder = (m.config or {}).get("ladder") or []
    if a.model not in ladder:
        print(f"{a.model}: not in ladder ({', '.join(map(str, ladder)) or 'empty'}) — escalate to the user")
        return 2
    i = ladder.index(a.model)
    print(ladder[i + 1] if i + 1 < len(ladder) else HUMAN)
    return 0


if __name__ == "__main__":
    sys.exit(main())
