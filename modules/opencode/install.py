#!/usr/bin/env python3
"""Install JDI into a project for opencode — slot `runtime.install` (core/modules.md, «Slots»; called by
`tools/modules/runtime.py` from `install.sh`). Writes only to `<project>/.opencode/`, not to `~/.config/opencode`.

  install.py install <project>     — agents, commands, the stops plugin and our part of `.opencode/opencode.json`
  install.py uninstall <project>   — remove ours (by `.opencode/jdi-install.json`), leave others' untouched
  install.py check <project>       — read-only: the install record, its placed files and the stops plugin exist (exit 1 — not)

What is installed (the module's ops.md — how this maps onto framework operations):
- `.opencode/agents/<agent>.md` — a wrapper per core agent (`agents/jdi-*.md`; a role on demand — core/modules.md#core-on-demand) and project module agents (slot `roles`):
  `mode: subagent` (on a server model — `all`: `opencode run --agent <agent>` runs it directly, else opencode falls back
  to the default agent), description from the source, the role model from `.jdi/models.json` (`provider/model`; MCP tools
  off for all agents — see the config — an agent on a large window gets `tools: {"<mcp server>_*": true}`), body —
  "read the agent's source file and follow it"; rule text is not copied. An agent on a model under COMPACT_WINDOW (none —
  the session model) — the agent text inline (`{DF}` → `.jdi/framework`) and, for a role with a pack recipe, «read the
  brief's `Pack:` file first» (or build it with `pack.py rules`); over the room for rules (`role_budget` without the pack)
  — the reference, a warning. With a model config — also hidden variants
  `<agent>--<model>` for the config's other models (escalation along the ladder: in opencode the agent model is set by file);
- `.opencode/commands/<skill>.md` — a command per core skill (`skills/*/`), project module and maintenance skill (if
  installed in `.claude/skills`): "follow `{DF}/skills/<skill>/SKILL.md`", arguments — `$ARGUMENTS`; the session model
  window under COMPACT_WINDOW — `/jdi` builds and reads the compact orchestrator pack instead of its SKILL, and
  `permission.skill` — `*` (built-ins such as `customize-opencode` too) and each of these skills `deny`: opencode hides a
  denied skill from its `skill` tool (a copy in `.claude/skills` or `~/.claude/skills` would load the role text a second
  time);
- `.opencode/plugins/jdi-guard.js` — a re-export line of the module plugin `plugin/guard.js` (stops, gate, resume);
- `.opencode/opencode.json` — only our keys: `permission.bash` (the plugin's `ask` stop mark and simple core stop
  patterns — a second line without the plugin), `permission.read` (secret files — deny), `provider.jdi-<model>` for server
  models (address and key — `{env:JDI_MODEL_<NAME>_URL}`/`_KEY`; when the file was created by install and is outside git —
  the address from `.jdi/models.local.json` as is; `timeout` and `headerTimeout` off — a local server reads a long prompt
  longer than the 300 s default; card `thinking` — model option `reasoningEffort`, sent as `reasoning_effort`),
  `mcp.<name>` — MCP servers of the project modules (slot `mcp.servers`; the session model window under COMPACT_WINDOW —
  written with `"enabled": false`; any config model under it — also top-level `tools: {"<server>_*": false}`: the
  default agent run with `-m <small model>` reads no agent file), hybrid (session model — a card with
  `provider: runtime`, roles on server models) — `provider.anthropic` with the key `{env:ANTHROPIC_API_KEY}` (never the
  key itself) and `model` — `anthropic/<card id>`. A key already set to another value is left alone, "skip" is printed;
  the address as is — only if the config is git-ignored. Our part is tracked in `.opencode/jdi-install.json`; the
  project's ignore is untouched (commit or ignore `.opencode/` — a human decides).
Paths to role and plugin sources — from the project root via `.jdi/framework` (copy or link, set by `install.sh`):
the files are the same for the whole team.
Migration from old names: the previous install record `.opencode/df-install.json` is read if there is no new one — old
`df-*` agents, `dev*` commands, the `df-guard.js` plugin and config keys are removed as "role no longer exists".
Exit code: 0; 1 — config `.opencode/opencode.json` cannot be parsed (JSONC with comments) or a listed module is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DF = HERE.parents[1]
sys.path.insert(0, str(DF / "tools" / "modules"))
sys.path.insert(0, str(DF / "tools" / "models"))
from manifest import chain, manifests, project_modules, role_names, role_needed  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("jdi_core_guard", DF / "tools" / "guard" / "guard.py")  # by path: «guard» is a common name
_core_guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_core_guard)
autonomy = _core_guard.autonomy
from models import (CHARS_PER_TOKEN, COMPACT_WINDOW, LOCAL, ROLE_AGENT, Models, card_steps, compact, env_name,  # noqa: E402
                    reasoning_effort, role_budget, runtime_fixed)

STATE = Path(".opencode") / "jdi-install.json"
PACK_ROLES = set(json.loads((DF / "tools" / "context" / "recipes.json").read_text(encoding="utf-8")).get("roles", {}))
OLD_STATE = Path(".opencode") / "df-install.json"  # previous install (df-* agents, dev* commands)
CONFIG = Path(".opencode") / "opencode.json"
PLUGIN = Path(".opencode") / "plugins" / "jdi-guard.js"
SCHEMA = "https://opencode.ai/config.json"
ASK_MARK = "DF_ASK"  # ask stop mark: the plugin puts `DF_ASK=<stop> :` as the first command line — opencode permission prompt
# Simple forms of core stops (core/guard.json) as opencode patterns: a second line if the plugin did not load. Only what
# the core stop asks anyway (proof — lint-proof/opencode.py); the rest — plugin only.
NATIVE_BASH = {
    "git-commit": ["git commit *"],
    "git-push": ["git push *"],
    "git-discard": ["git reset --hard*", "git clean -f*", "git clean --force*", "git checkout -- *", "git restore *",
                    "git branch -D *"],
    "git-merge-rebase": ["git cherry-pick *"],
    "db-schema": ["dropdb *", "pg_restore *"],
    "db-volume": ["docker compose down -v*", "docker volume rm *", "docker volume prune*"],
}
# reading secret files with the built-in read tool — the same files as the secret-files stop (core/guard.json)
READ_DENY = ["*.env", "*.env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*id_rsa*", "*id_ed25519*", "*.netrc", "*.pgpass",
             "*.git-credentials", "auth.json", "*/auth.json", "credentials*.json", "*/credentials*.json"]
READ_ALLOW = ["*.env.example", "*.env.dist", "*.env.sample"]


def via_project(project: Path, src: Path) -> Path:
    """Source path from the project root via `.jdi/framework` (install copy or link); none — as is."""
    rel = Path(".jdi") / "framework"
    try:
        shown = rel / Path(src).resolve().relative_to(DF.resolve())
    except ValueError:
        return src
    return shown if (project / shown).exists() else src


def plugin_ref(project: Path) -> str:
    """Import of the module plugin from `.opencode/plugins/`: relative via `.jdi/framework`, without an install — absolute."""
    src = via_project(project, HERE / "plugin" / "guard.js")
    return str(src) if src.is_absolute() else "../../" + src.as_posix()


def frontmatter(path: Path) -> dict:
    """Markdown frontmatter fields ("key: value" lines; a quoted value — as a JSON string)."""
    lines = path.read_text(encoding="utf-8").split("\n")
    out = {}
    if not lines or lines[0].strip() != "---":
        return out
    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = re.match(r"^([\w-]+):\s*(.*)$", line)
        if m:
            v = m.group(2).strip()
            if v.startswith('"') and v.endswith('"'):
                try:
                    v = json.loads(v)
                except ValueError:
                    v = v[1:-1]
            out[m.group(1)] = v
    return out


def q(text: str) -> str:
    """A double-quoted YAML string (a JSON string is a YAML subset)."""
    return json.dumps(text, ensure_ascii=False)


def project_mods(project: Path):
    allm = manifests()
    names, _ = project_modules(project, allm)
    mods = []
    for n in names:
        if n not in allm:
            raise SystemExit(f"no module {n} (in the project list)")
        mods += [x for x in chain(n, allm) if x not in mods]
    return allm, mods


def roles(project: Path):
    """([(agent, source file)], [(skill, source dir)]) — core (on demand — when the modules ask, `role_needed`),
    project modules, maintenance (if installed)."""
    allm, mods = project_mods(project)
    skills = [(p.parent.name, p.parent) for p in sorted((DF / "skills").glob("*/SKILL.md")) if role_needed(p, allm, mods)]
    off = {p.parent.name for p in (DF / "skills").glob("*/SKILL.md")} - {n for n, _ in skills}
    agents = [(p.stem, p) for p in sorted((DF / "agents").glob("jdi-*.md")) if p.stem not in off]
    for p in sorted((DF / "maintain" / "skills").glob("*/SKILL.md")):
        link = project / ".claude" / "skills" / p.parent.name
        if link.is_symlink() and link.resolve() == p.parent.resolve():
            skills.append((p.parent.name, p.parent))
    for n in mods:
        for role, path, is_agent in role_names(allm[n].get("slots", {}).get("roles", [])):
            if role is None:
                continue
            src = allm[n]["_dir"] / path
            if is_agent and role not in dict(agents):
                agents.append((role, src))
            elif not is_agent and role not in dict(skills):
                skills.append((role, src))
    return agents, skills


def opencode_model(name: str, card: dict | None):
    """opencode model of a card: (`provider/model` string or None — the session model, provider id)."""
    if not card or card.get("provider") == "runtime":
        return None, None
    pid = "jdi-" + re.sub(r"[^a-z0-9-]", "-", name.lower())
    return f"{pid}/{name}", pid


def model_plan(project: Path, agent_names):
    """({agent: config model}, [config models], Models) — empty without a model config."""
    m = Models(project)
    if m.config is None:
        return {}, [], m
    want = {}
    for role in m.roles:
        agent = ROLE_AGENT.get(role) or (f"jdi-{role}" if f"jdi-{role}" in agent_names else role)
        model = m.model_of(role)
        if agent in agent_names and isinstance(model, str):
            want.setdefault(agent, model)  # jdi-qa: the qa-cases model; qa-tests on another — variant jdi-qa--<model>
    c = m.config
    used = [x for x in [c.get("default")] + list((c.get("roles") or {}).values()) + list(c.get("ladder") or [])
            if isinstance(x, str) and x != "human"]
    return want, list(dict.fromkeys(used)), m


def allowed(agent: str, card: dict) -> bool:
    """The card model may run the agent: the agent role is in the card's `roles` (no list — any)."""
    roles = card.get("roles")
    if not isinstance(roles, list):
        return True
    mine = [r for r, a in ROLE_AGENT.items() if a == agent] or [agent[4:] if agent.startswith("jdi-") else agent, agent]
    return any(r in roles for r in mine)


def agent_file(name: str, src: Path, model: str | None, hidden: bool, project: Path, mcp_on=(), steps=None,
               card: dict | None = None, fixed=None) -> str:
    fm = frontmatter(src)
    desc = fm.get("description") or f"JDI agent {name}"
    # a server model agent — `all`: also `opencode run --agent <name>` (hybrid: a local role started from outside)
    head = ["---", f"description: {q(desc)}", f"mode: {'all' if model and not hidden else 'subagent'}"]
    if model:
        head.append(f"model: {q(model)}")
    if hidden:
        head.append("hidden: true")
    if steps:  # the loop stops at the card's task_limit.steps instead of burning the window
        head.append(f"steps: {steps}")
    if mcp_on:  # MCP tools are off for all agents (a small-window model in the config) — back on for a large window
        head += ["tools:"] + [f"  {q(s + '_*')}: true" for s in mcp_on]
    head.append("---")
    role = name.split("--")[0]
    body = inline_body(role, src, project, card, fixed) if compact(card) else None
    body = body or (f"You are the JDI agent `{role}` (opencode). First read `{via_project(project, src)}` in full and follow "
                    f"it as your instructions; its frontmatter (`tools`, `model`) is for another runtime and does not apply here.")
    return "\n".join(head) + "\n" + body + "\n"


def inline_body(role: str, src: Path, project: Path, card: dict, fixed) -> str | None:
    """Compact mode (role model window under COMPACT_WINDOW): the agent text inline — a weak model skips «first read
    <file>» — and, for a role with a pack recipe, its rules pack first (as `/jdi` reads the orchestrator pack). Over the
    room for rules (`role_budget` without the pack) — None: the reference stays, a warning line."""
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S).strip()
    text = text.replace("{DF}", str(via_project(project, DF)))
    key = role[4:] if role.startswith("jdi-") else role
    if key in PACK_ROLES:
        pack = via_project(project, DF / "tools" / "context" / "pack.py")
        text = (f"Rules pack first: the brief line `Pack: <file>` — read that file now, it replaces Step 1 of your SKILL; no "
                f"such line — run `python3 {pack} rules {key} --project . --task <key> --id <T>` (key and T from the brief) "
                f"and read the file it prints. Exit 2 or 3 — return the printed line as your result and stop.\n\n") + text
    # it takes the room the file read would take: window − output − work reserve − runtime fixed part (no pack counted)
    budget = role_budget(card, fixed() if callable(fixed) else (fixed or 0), 0)
    tokens = len(text) / (card.get("chars_per_token") or CHARS_PER_TOKEN)
    if budget is None or tokens > budget:
        print(f"warning agent {role}: inline text {round(tokens)} tok over the room for rules {budget} — reference kept")
        return None
    return f"You are the JDI agent `{role}` (opencode). Your instructions follow (the source file's frontmatter is for " \
           f"another runtime and does not apply).\n\n{text}"


COMPACT_COMMAND = "jdi"  # the command with a compact orchestrator pack (approaches/process/models.md, «Compact orchestrator»)


def command_file(name: str, src: Path, project: Path, small: bool = False) -> str:
    desc = frontmatter(src / "SKILL.md").get("description") or f"JDI: {name}"
    if len(desc) > 300:
        desc = desc[:297].rstrip() + "…"
    if small and name == COMPACT_COMMAND:  # the SKILL alone takes a third of a small window — the pack replaces it
        pack = via_project(project, DF / "tools" / "context" / "pack.py")
        body = (f"Run the JDI command `/{name}` in compact mode (session model window under {COMPACT_WINDOW}): run "
                f"`python3 {pack} orchestrator --project .`, then read `.jdi/pack-orchestrator.md` and act by it instead of "
                f"`{via_project(project, src) / 'SKILL.md'}` (do not read that file). Exit 2 or 3 — tell the user the printed "
                f"line and stop. Command arguments: $ARGUMENTS\n")
    else:
        body = (f"Run the JDI command `/{name}`: read `{via_project(project, src) / 'SKILL.md'}` in full and act by it. "
                f"Command arguments: $ARGUMENTS\n")
    return "---\n" f"description: {q(desc)}\n" "---\n" + body


def load_state(project: Path) -> dict:
    path = project / STATE if (project / STATE).is_file() else project / OLD_STATE
    try:
        s = json.loads(path.read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def mcp_servers(project: Path) -> dict:
    """MCP servers of the project modules (slot `mcp.servers`, JSON «name → {url} | {command}») in opencode form."""
    allm, mods = project_mods(project)
    out = {}
    for n in mods:
        rel = allm[n].get("slots", {}).get("mcp.servers")
        try:
            servers = json.loads((allm[n]["_dir"] / rel).read_text(encoding="utf-8")) if isinstance(rel, str) else {}
        except (OSError, ValueError):
            print(f"skip    module {n}: {rel} — cannot read MCP servers")
            continue
        for name, srv in (servers.items() if isinstance(servers, dict) else []):
            if isinstance(srv, dict) and isinstance(srv.get("url"), str):
                out[name] = {"type": "remote", "url": srv["url"], "enabled": True}
            elif isinstance(srv, dict) and isinstance(srv.get("command"), list):
                out[name] = {"type": "local", "command": srv["command"], "enabled": True}
    return out


def session_card(models: Models) -> dict | None:
    """Card of the session model (config `default`); none — the opencode session model is not ours to judge."""
    s = models.session_model() if models.config else None
    return models.card(s) if s else None


def small_models(models: Models) -> bool:
    """A config model with a window under COMPACT_WINDOW: its MCP tool schemas would overflow it."""
    c = models.config or {}
    used = [c.get("default")] + list((c.get("roles") or {}).values()) + list(c.get("ladder") or [])
    return any(compact(models.card(m)) for m in used if isinstance(m, str))


def config_entries(providers: dict, models: Models, literal: bool, mcp: dict | None = None,
                   skills=()) -> list[tuple[list[str], object]]:
    """[(key path, value)] — our part of the opencode config (`skills` — names that get a command)."""
    small = compact(session_card(models))
    if small:  # small window: MCP tool schemas alone overflow it — servers off
        mcp = {n: {**s, "enabled": False} for n, s in (mcp or {}).items()}
    out = [(["permission", "bash", f"{ASK_MARK}=*"], "ask")]
    if small:  # the command loads the role text once; the `skill` tool would load it again (and lists it in every request);
        # `*` — built-in skills too (`customize-opencode`: listed in every request, loaded on any config-like task)
        out += [(["permission", "skill", name], "deny") for name in ["*", *skills]]
    out += [(["mcp", name], srv) for name, srv in (mcp or {}).items()]
    if mcp and small_models(models):  # off for every agent — also the default one with `-m <small model>`
        out += [(["tools", f"{name}_*"], False) for name in mcp]
    auto = autonomy(models.project)  # permissions full — opencode's own prompts only for the stops still asked
    out += [(["permission", "bash", p], "ask") for sid, pats in NATIVE_BASH.items() for p in pats
            if auto["permissions"] != "full" or sid in auto["ask"]]
    out += [(["permission", "read", p], "deny") for p in READ_DENY]
    out += [(["permission", "read", p], "allow") for p in READ_ALLOW]
    for name, (pid, card) in providers.items():
        url, key, where = models.address(name)
        use_url = url if literal and where == str(LOCAL) else f"{{env:{env_ref(name, 'URL')}}}"
        use_key = key if literal and key and where == str(LOCAL) else f"{{env:{env_ref(name, 'KEY')}}}"
        model = {"name": name, "limit": {"context": card.get("context_tokens"), "output": card.get("output_tokens")}}
        model["limit"] = {k: v for k, v in model["limit"].items() if isinstance(v, int)}
        if card.get("tools") in ("native", "json", "none"):
            model["tool_call"] = card["tools"] == "native"
        if reasoning_effort(card.get("thinking")):  # sent as `reasoning_effort` (Ollama: "none" — thinking off)
            model["options"] = {"reasoningEffort": reasoning_effort(card["thinking"])}
        # no timeouts: a local server reads a long prompt for minutes before the first byte (default 300 s)
        out.append((["provider", pid], {"npm": "@ai-sdk/openai-compatible", "name": f"JDI: {name}",
                                        "options": {"baseURL": use_url, "apiKey": use_key, "timeout": False,
                                                    "headerTimeout": False},
                                        "models": {name: model}}))
    cfg = models.config or {}
    if cfg.get("mode") == "single" and cfg.get("default") in providers:  # the whole session on one server model — the orchestrator too
        name = cfg["default"]
        out.append((["model"], f"{providers[name][0]}/{name}"))
    card = session_card(models)
    if providers and card and card.get("provider") == "runtime":  # hybrid: the session and other roles — the cloud model
        out.append((["provider", "anthropic"], {"options": {"apiKey": "{env:ANTHROPIC_API_KEY}"}}))
        out.append((["model"], f"anthropic/{card.get('id') or card.get('name')}"))
    return out


def env_ref(name: str, what: str) -> str:
    """Address variable for opencode: `JDI_MODEL_*`; only the old `DF_MODEL_*` is set — that one (transition period)."""
    new = env_name(name, what)
    old = "DF_" + new[len("JDI_"):]
    return old if not os.environ.get(new) and os.environ.get(old) else new


def set_key(cfg: dict, keys: list[str], value) -> str:
    """'added' | 'same' (already so, not ours) | 'foreign' (another value — left alone)."""
    node = cfg
    for i, k in enumerate(keys[:-1]):
        nxt = node.get(k)
        if isinstance(nxt, str) and keys[0] == "permission":  # "permission": "allow" / "bash": "ask" → {"*": …}
            nxt = node[k] = {"*": nxt}
        elif nxt is None:
            nxt = node[k] = {}
        if not isinstance(nxt, dict):
            return "foreign"
        node = nxt
    k = keys[-1]
    if k in node:
        return "same" if node[k] == value else "foreign"
    node[k] = value
    return "added"


def del_key(cfg: dict, keys: list[str], value) -> bool:
    nodes = [cfg]
    for k in keys[:-1]:
        nxt = nodes[-1].get(k)
        if not isinstance(nxt, dict):
            return False
        nodes.append(nxt)
    if nodes[-1].get(keys[-1]) != value:
        return False
    del nodes[-1][keys[-1]]
    for i in range(len(keys) - 1, 0, -1):  # objects we created that became empty
        if not nodes[i]:
            del nodes[i - 1][keys[i - 1]]
    return True


def tracked(project: Path, rel: Path) -> bool:
    return subprocess.run(["git", "-C", str(project), "ls-files", "--error-unmatch", str(rel)],
                          capture_output=True).returncode == 0


def ignored(project: Path, rel: Path) -> bool:
    """In the project's git ignore (not a git project — no): only then the model address goes into the config as is."""
    return subprocess.run(["git", "-C", str(project), "check-ignore", "-q", str(rel)], capture_output=True).returncode == 0


def uninstall(project: Path, quiet=False) -> int:
    state = load_state(project)
    gone = 0
    for rel in state.get("files", []):
        p = project / rel
        if p.is_file() and not p.is_symlink():
            p.unlink()
            gone += 1
    if gone and not quiet:
        print(f"removed {gone} opencode install files — {project / '.opencode'}")
    cfg_path = project / CONFIG
    if state.get("config") and cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except ValueError:
            cfg = None
        if isinstance(cfg, dict):
            for keys, value in state["config"]:
                del_key(cfg, keys, value)
            if state.get("config_created") and set(cfg) <= {"$schema"}:
                cfg_path.unlink()
                if not quiet:
                    print(f"removed {cfg_path}")
            else:
                cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                if not quiet:
                    print(f"removed our keys — {cfg_path}")
    for s in (STATE, OLD_STATE):
        if (project / s).is_file():
            (project / s).unlink()
    for d in ("agents", "commands", "plugins", ""):
        p = project / ".opencode" / d
        if p.is_dir() and not any(p.iterdir()):
            p.rmdir()
    return 0


def install(project: Path) -> int:
    prev = load_state(project)
    agents, skills = roles(project)
    names = [a for a, _ in agents]
    want_model, used, models = model_plan(project, names)
    files: dict[Path, str] = {}
    providers = {}
    servers = list(mcp_servers(project)) if small_models(models) else []
    session = session_card(models)

    def back_on(model):  # MCP off for all agents — back on for an agent on a large window (none — the session model)
        return servers if not compact(models.card(model) if model else session) else ()

    fixed_memo = []

    def fixed():  # the runtime's fixed request part — once, only when an agent goes inline
        if not fixed_memo:
            fixed_memo.append(runtime_fixed(project))
        return fixed_memo[0]

    for name, src in agents:
        card_model = want_model.get(name)
        oc, pid = opencode_model(card_model, models.card(card_model)) if card_model else (None, None)
        if pid:
            providers[card_model] = (pid, models.card(card_model))
        files[Path(".opencode") / "agents" / f"{name}.md"] = agent_file(name, src, oc, False, project, back_on(card_model),
                                                                       card_steps(models.card(card_model) if card_model else None),
                                                                       models.card(card_model) if card_model else session, fixed)
        for other in used:  # variants for escalation and for roles of one agent on different models
            if other == card_model or not models.card(other) or not allowed(name, models.card(other)):
                continue
            oc2, pid2 = opencode_model(other, models.card(other))
            if pid2:
                providers[other] = (pid2, models.card(other))
            files[Path(".opencode") / "agents" / f"{name}--{other}.md"] = agent_file(f"{name}--{other}", src, oc2, True,
                                                                                  project, back_on(other),
                                                                                  card_steps(models.card(other)),
                                                                                  models.card(other), fixed)
    small = compact(session_card(models))
    for name, src in skills:
        files[Path(".opencode") / "commands" / f"{name}.md"] = command_file(name, src, project, small)
    files[PLUGIN] = (f"// JDI: opencode runtime module plugin (stops, developer gate, resume) — "
                     f"installed by install.py\nexport {{ DfGuard }} from {json.dumps(plugin_ref(project))}\n")

    ours = set(prev.get("files", []))
    for rel in ours - {str(p) for p in files}:  # role removed from the framework or module
        p = project / rel
        if p.is_file():
            p.unlink()
            print(f"removed {p} — role no longer exists")
    placed = []
    for rel, text in files.items():
        p = project / rel
        if p.exists() and str(rel) not in ours:
            print(f"skip    {p} — exists and is not a JDI install file")
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.is_file() or p.read_text(encoding="utf-8") != text:
            p.write_text(text, encoding="utf-8")
        placed.append(str(rel))

    cfg_path = project / CONFIG
    created = prev.get("config_created", False) or not cfg_path.exists()
    cfg = {"$schema": SCHEMA} if not cfg_path.exists() else None
    if cfg is None:
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except ValueError:
            print(f"{cfg_path}: cannot parse as JSON (JSONC comments?) — permissions and providers not added, "
                  f"agents and plugin installed")
            cfg = None
    config_ours = []
    if isinstance(cfg, dict):
        for keys, value in prev.get("config", []):  # our previous keys — remove and set again (the value may have changed)
            del_key(cfg, keys, value)
        literal = created and not tracked(project, CONFIG) and ignored(project, CONFIG)
        foreign = []
        for keys, value in config_entries(providers, models, literal, mcp_servers(project), [n for n, _ in skills]):
            r = set_key(cfg, keys, value)
            if r == "added":
                config_ours.append([keys, value])
            elif r == "foreign":
                foreign.append(".".join(keys))
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if foreign:
            print(f"skip    {cfg_path}: keys already set differently, left alone — {', '.join(foreign[:5])}"
                  + (f" and {len(foreign) - 5} more" if len(foreign) > 5 else ""))
        if compact(session_card(models)) and mcp_servers(project):
            print(f"mcp     servers {', '.join(mcp_servers(project))} written disabled: the session model window is under "
                  f"{COMPACT_WINDOW} (their tool schemas alone overflow it); enable — \"enabled\": true in {cfg_path}")
        for name in providers:
            url, _, where = models.address(name)
            # address not from an env variable (none or from the local file) and not written literally
            if where in ("", str(LOCAL)) and not (literal and where == str(LOCAL)):
                print(f"model   {name}: opencode takes the address from variable {env_name(name, 'URL')} "
                      f"(and the key from {env_name(name, 'KEY')}) — set it in the shell before starting opencode")
    elif cfg_path.exists():
        created = False
    state = {"files": placed, "config": config_ours, "config_created": bool(created and isinstance(cfg, dict))}
    (project / STATE).parent.mkdir(parents=True, exist_ok=True)
    (project / STATE).write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (project / OLD_STATE).unlink(missing_ok=True)  # previous record: what was removed above by it — role no longer exists
    print(f"opencode agents {sum(1 for p in placed if '/agents/' in p)}, commands {sum(1 for p in placed if '/commands/' in p)}, "
          f"stops and gate plugin, permissions, model providers and MCP servers — {project / '.opencode'}")
    return 0


def check(project: Path) -> int:
    """Read-only: the install record and every file it placed exist, the plugin and our config keys are in place."""
    try:
        state = json.loads((project / STATE).read_text(encoding="utf-8"))
        assert isinstance(state, dict)
    except (OSError, ValueError, AssertionError):
        print(f"FAIL    opencode: no install record {STATE} — install.sh --update")
        return 1
    missing = [f for f in state.get("files", []) if not (project / f).exists()]
    rows = [("FAIL", f"opencode: placed files missing: {', '.join(missing[:4])}{' …' if len(missing) > 4 else ''} — "
             "install.sh --update") if missing else ("ok", f"opencode: {len(state.get('files', []))} placed files")]
    plugin = project / PLUGIN
    rows.append(("ok", "opencode: stops plugin") if plugin.is_file() else ("FAIL", "opencode: stops plugin missing — install.sh --update"))
    for s, text in rows:
        print(f"{s:<7} {text}")
    return 1 if any(s == "FAIL" for s, _ in rows) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=("install", "uninstall", "check"))
    ap.add_argument("project")
    a = ap.parse_args()
    project = Path(a.project).resolve()
    if project == Path.home():
        print("the project folder cannot be the home folder")
        return 2
    return install(project) if a.action == "install" else check(project) if a.action == "check" else uninstall(project)


if __name__ == "__main__":
    sys.exit(main())
