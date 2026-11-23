# Runbook and postmortem

Operations documents for the on-call engineer. The rules — `checklist.md#runbook`, `checklist.md#postmortem`; templates — `results/runbook.md`, `results/postmortem.md`.

---

## <a id="runbook"></a>Runbook

A how-to for one alert or one operation. The reader is under stress, at night, maybe new to the service.

- One runbook — one alert or one operation ("Disk almost full on DB", "Rotate the TLS certificate"). The alert links to its runbook.
- At the top: what the alert means, the user impact, the urgency, the service owner.
- **Diagnose**: commands or dashboard links in order, each with the normal and the bad result. Why: the reader decides the next step by comparing output.
- **Mitigate**: the fastest safe action first (roll back, scale, fail over, turn off a feature flag), then the fix.
- Every action that changes the system — a check of the result and a way to undo it (`checklist.md#rollback`).
- **Escalate**: when (a time limit or a condition) and whom — a rota or a channel, not a person's name only.
- Copy-ready commands with placeholders for the host, cluster, namespace (`<NAMESPACE>`). No secrets in the text — where to get them.
- Dangerous steps (data deletion, restart of a primary) — a warning before the step and a confirmation point.
- Last checked: the date and the version. A runbook nobody ran in a drill or a real incident for 6 months — mark it for review.

## <a id="postmortem"></a>Postmortem

A record of an incident: what happened, why, and what changes so it does not repeat.

- Blameless: describe actions and systems, not people's faults. "The deploy script did not check the version", not "Ivan deployed the wrong version". Why: people hide facts when they expect blame, and the causes stay.
- **Summary**: 2–3 sentences — what broke, for how long, for whom.
- **Impact**: numbers — duration, users or requests affected, data lost, money, SLO budget spent.
- **Timeline** in UTC: detection, key actions, mitigation, resolution. From logs and chat, not from memory.
- **Causes**: the trigger and the contributing factors. Ask "why" until you reach a process or system cause. Not "human error" as a cause.
- **What went well / what went badly / where we were lucky**.
- **Action items**: each has an owner, a due date, a priority and a tracker link. Kinds — prevent, detect faster, mitigate faster. Vague items ("be more careful") — not allowed.
- Written within a few days, while logs and memory are fresh. Reviewed with the team; published to everyone affected.
- Customer-facing incident report — a separate, shorter text without internal names and details.
