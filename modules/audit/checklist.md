# Checklist of the "system audit" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO]. The coordinator checks the result against it before Phase 10 hands in (`modules/audit/skills/jdi-audit/SKILL.md`); a component's code — by its own chain's checklists.

- <a id="pinned"></a>**E** Every finding, map and diagram — of the pinned commit of its repository (`state.json`), the commits named in the report (`system-audit.md`, «Rules») — `audit-state-unpinned`
- <a id="evidence"></a>**E** Every number and claim of the main part is a value of the findings, the tables or a script output of the run; a cost — only with a basis (`assessment.md`, «The main part») — `audit-claim-unsupported`
- <a id="triage"></a>**W** Each finding's bucket — by the triage rule; a move — with a one-phrase reason in `summary.json` `triage` (`assessment.md#triage`) — `audit-triage-wrong`
- <a id="hotspots"></a>**W** A hot spot of the git history is named in the component's conclusion with the tests and the split it needs (`system-audit.md#hotspots`) — `code-hotspot`
