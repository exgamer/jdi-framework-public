"""Roles of the chain — one table for every reader: metrics (`status.py`, `metrics.py summary`, `health.py`), the agent of
a role (`models.py`, `ROLE_AGENT`), the stage of a «Now» role (`status.py`), the phase of a «Now: step <role>»
(`parallel.py`). A role is written as the runtime named it (`jdi-code`, an old `df-architect`, `general-purpose`), read
through `role_key`. The set — the enum of `tools/status/schema.json` (`status.py` `vocab_drift` keeps them equal); the core
roles themselves — the chain line of `core/contract.md` (`manifest.chain_spec`), a module's own role — its manifest."""
from __future__ import annotations

import re

ROLES = ("analyst", "architect", "security", "qa", "code", "review", "orchestrator", "other")
AGENT_OF = {"qa-cases": "qa", "qa-tests": "qa"}  # a core role run by another role's agent; others — jdi-<role>
ROLE_ALIASES = {**AGENT_OF, "developer": "code"}
STAGE = {"analyst": "requirements", "architect": "design", "security": "threats", "qa": "qa", "code": "code",
         "review": "review"}  # the task stage while a role works (`status.py`)
# phase of the /jdi task (`skills/jdi`, 8 phases) a core role works in; a module's design role (slot `design.roles`) — phase 1
PHASE = {"analyst": 1, "architect": 1, "security": 1, "qa-cases": 1, "code": 4, "developer": 4, "qa-tests": 5,
         "factcheck": 5, "critic": 5, "review": 6}
DESIGN_PHASE = 1


def agent(role: str) -> str:
    """The agent running a core role: `qa-cases` → `jdi-qa`, `analyst` → `jdi-analyst`."""
    return "jdi-" + AGENT_OF.get(role, role)


def role_name(name) -> str:
    """A plain role name (`checks.jsonl` attempt rows: `code`, `qa-tests`…) → one of ROLES; a module's own role — other."""
    n = ROLE_ALIASES.get(str(name or ""), str(name or ""))
    return n if n in ROLES else "other"


def role_key(role) -> str:
    """Metrics `role` → one of ROLES: `jdi-<role>` and the old `df-<role>`; the old stack developer `df-go`, `df-php`… — code;
    `orchestrator` as is; anything else (`general-purpose`, a module's own role) — other."""
    r = str(role or "")
    if r == "orchestrator":
        return r
    m = re.fullmatch(r"(jdi|df)-([\w-]+)", r)
    if not m:
        return "other"
    n = role_name(m.group(2))
    return "code" if n == "other" and m.group(1) == "df" and m.group(2) not in ROLE_ALIASES else n
