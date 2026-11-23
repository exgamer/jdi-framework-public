"""Agent roles of the metrics — one set for every reader (`status.py`, `metrics.py summary`, `health.py`): a
role is written as the runtime named it (`jdi-code`, an old `df-architect`, `general-purpose`), read through `role_key`.
The set — the enum of `tools/status/schema.json` (`status.py` `vocab_drift` keeps them equal)."""
from __future__ import annotations

import re

ROLES = ("analyst", "architect", "security", "qa", "code", "review", "orchestrator", "other")
ROLE_ALIASES = {"qa-cases": "qa", "qa-tests": "qa", "developer": "code"}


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
