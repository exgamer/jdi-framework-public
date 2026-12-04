# Report kind: assessment with findings

A report that assesses the state of a system for people who decide: a system or security audit, a due diligence. It builds on the base of any report (slot `report.base`) — the layers, the numbers, the traffic light, the language and the result are there; here — what this kind adds. The system audit fills it by script (`modules/audit/system-audit.md`, «Result»). Sources: OWASP WSTG «Reporting», PTES «Reporting», NIST SP 800-115 §8, public audit reports (Trail of Bits, X41).

---

## <a id="layers"></a>Layers

- **Main part** — 6–8 pages (base, «Layers», «Limits»).
- **Findings — three blocks by urgency** (`#triage`): «Urgent (N)», «Backlog (M)», «Optional (K)», in this order. Every block has the same direction sections in the same order (security, backend, frontend code, UX/UI, delivery, tests, personal data, between parts), the same table columns and full rows. An empty section — one line «none». Why: the reader finds the same place in every block; urgency is the first question of a decision.
- **«Unverified and inexact»** (`core/principles.md#checked-only`) — after the three blocks, before the appendices: the open [SECURITY] and [ERROR] findings without a proof (`security-audit.md#confirm-by-test`) as «Status · Problem · Where · Why unverified · How to verify». No level; they are not in the counters, buckets, tables, light, tasks. Nothing — «—». The main part says only «N more — in the section».
- **Appendices** — the conclusions by direction, then by reader — UX/UI (roles, scenarios, opinion, screenshots), tests (the fact, coverage), personal data (the map), architecture (diagrams, the project's decisions, the links between parts, each part's architecture — `#component-architecture`), the near tasks by owner; the last — evidence and the run (method, scales, tool output cleaned, what was checked).
- Bad: one long list of findings by component after a score table. Good: «State» on two pages, then «Urgent» with the security section first.

## <a id="main"></a>The main part, in order

The base items (card, about the subject, answer — here the verdict, scope and limits) and this kind's own:

1. **Card** — tiles about the subject (critical risks, exposed secrets, parts with blocking tests «N of M», open vulnerabilities) and the findings by urgency «Urgent: N · Backlog: M · Optional: K». Counters by level — the evidence appendix. After the commits — the block «How obtained» (base, «Card»): Sources — the count of pinned repositories and the date; Tools — up to three scanners that ran («and N more»), the map, the rule check; Coverage — per component from the coverage run, a longer list — «measured K of N» with a link to the evidence appendix, none — «not measured — <reason of the phase>». Each line — ≤20 words (base, «Card»); the full method — the evidence appendix, «About the run». The spec has `"report": true`.
2. **About the subject** — its parts «Part · Purpose · Role · Stack», the purpose ≤12 words; what it does — 3–5 key scenarios, ≤15 words each; its users and external systems. ≤1 page. Why: findings without the subject read as noise.
3. **Verdict** — the base «Answer».
4. **Components** — when several parts are assessed: «Component · Score · Strong · Weak», a phrase each; a score lowered by a rule, not by the points (an open vulnerability caps the letter) — the reason in its cell with the tasks. Why: a low letter with no critical risk and no reason reads as alarmist.
5. **Summary by direction** — «Direction · Light · Conclusion · Result · Main action · Details»: every direction with an appendix plus the cross-cutting ones (money, performance, between parts). Light (base, «Traffic light») — by the urgency of the direction's findings (`#triage`): red — an «Urgent» one or a broken business invariant, yellow — a «Backlog» one, green — «Optional» only or none; not by a count of levels — on a large subject every direction would pass any threshold, and the light would disagree with the buckets. Result — counted numbers. The conclusions appendix gives each direction's row and ≤3 sentences: the state, the root cause (a missing process, a pattern repeated across parts), what to do. One number for everything — not the headline, its scale — in the appendix.
6. **Strengths** — what is done well; a report of defects only is read as «everything is bad» and loses trust.
7. **System risks** — 5–12, grouped by cause, not by finding: «Risk · Where · Consequence · Tasks»; the risk and the consequence in business terms. Then **outside the subject** — findings its team cannot fix itself (the cause is in a shared platform or package, the fix is a choice for the product): «Whose · Task · Reason», kept in view, not in the score or the urgency blocks.
8. **Between parts** (several parts assessed) — the links with a verdict OK / RISK / BAD (the bad ones here, all — in the architecture appendix), the business invariants and their state.
9. **Plan by actions** — the base «What to do» as «Stage · Term · What · Closes · Where», the stage — a bucket of `#triage`, «Urgent» first; task numbers, effort and owner — only in the tasks appendix; «done» — a retest. No «likelihood × impact» matrix: the risks carry a level, the main part stays short.
10. **Cost of inaction** — only with a basis; none — «not assessed», not a guess.
11. **Scope and limits** — the full list of what was not checked — the evidence appendix. The method line is not here: it is in the evidence appendix.

<a id="numbers"></a>A risk (findings of one cause joined), a finding and a bucket are different units: the bucket rule under their tiles, the light rule and the «Result» unit under its table (base, «Numbers»). A vulnerable dependency — one per package, one file from several scanners — one; the rows — a count beside it. Why: 864 advisory rows of a few packages read as 864 problems.

## <a id="triage"></a>Triage: three buckets

Each open finding goes to one bucket. The first rule that matches wins:
1. The coordinator moved it — the bucket and a one-phrase reason (the audit: `summary.json` `triage`).
2. [INFO] — **Optional**; so is a vulnerable dependency used only in development or the build, which is not shipped (the audit: `dev` by the lock file).
3. **Urgent** (days): a broken business invariant; a finding of a task that closes a critical or high risk; a [SECURITY] confirmed by a test or on the stand; a [SECURITY] or [ERROR] of money or data loss (no idempotency, a lost update, a write across services without a transaction or outbox); a [SECURITY] or [ERROR] in a public zone (reached from the internet).
4. A [WARNING] of style or a nice-to-have (comments, naming, file place, a design token) — **Optional**.
5. The rest — **Backlog** (sprints): the other vulnerabilities, errors and warnings with a real consequence.

The lists — `score.json` `triage` of this module. A task's bucket — the most urgent of its findings'; the tracker file has the bucket of each task. The tasks appendix — «Urgent» and «Backlog»; «Optional» — counted, in the tracker file.

## <a id="findings"></a>Findings

- **Summary table** (main part or the appendix head): ID, title, level, business impact, status.
- **Full card** (its bucket's block, under its direction): ID, title, level, likelihood, status, where (service, file:line), description, impact on this system (its data, money, users — not a catalog phrase), the scenario step by step, the fix now and the prevention (an analyzer rule, a process change), references.
- One problem from several tools or services — one finding with its places, not N rows: one row «N places, e.g. file:line»; a vulnerable dependency — one row per package «package: N vulnerabilities (ids)»; a leaked secret — one row per repository (what, commits, action). In «Backlog» and «Optional» a [WARNING] or [INFO] — one row per kind in a part; every finding — in the tracker file. Why: a row per advisory or per warning grows the report past reading (255 pages on 6 repositories).
- Changes since the previous report — new, fixed, accepted risk.
- A finding's tag — by its name in the reader's language; the tag itself — only in the evidence files.

## <a id="component-architecture"></a>A part's architecture

In the architecture appendix, after the system's diagrams, the decisions and the links — a section per part, up to one page:
- **C3** — the part's component diagram; no stack map — «C3 not built — no stack map».
- **Layers** — name the check level. «By program» — the stack analyzer's layer contracts ran. «By checklist (by eye)» — the stack's or the direction's checklist. Not checked — the reason.
- **Project decisions** — links to the part's findings against them; none — «no mismatches»; not listed — «decisions: not listed».

Text is not repeated: the section links to the findings' rows. Why: a reader of one part sees its structure and its departures from the decisions in one place.

## <a id="limits"></a>Limits

The base limits and: «What is wrong» ≤20, one sentence; «Fix» ≤12; «Where» — one `file:line` or «N places»; a part's purpose ≤12, a scenario ≤15; a risk ≤20, its consequence ≤15; a direction's conclusion ≤20, its main action ≤12, its text ≤3 sentences; a task title ≤12. The tasks appendix — «Urgent» and «Backlog» only, the rest in the tracker file; the evidence appendix — 3–5 pages: sums, not rows, and the file with every finding. A part over its pages — fold the [INFO] and [WARNING] rows by kind, move detail to the appendices, cut the evidence to sums.

## <a id="look"></a>Look

The document's look — slot `pdf.render`, «Look»; this kind adds: the first page — the card as tiles (about the subject and the findings by urgency), then about the subject and the verdict in bold; a findings table gets column widths (level ~10 %, tag ~14 %, description ~35 %, where ~18 %, fix ~20 %); level pills — `badge: "level"`, the lights — `badges.light`.
