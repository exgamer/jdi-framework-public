# Assessment report

A report that assesses the state of something for people who decide: a system or security audit, a review, a team delivery report, a due diligence. Renderer — `tools/report/README.md`; the system audit's form — `approaches/process/system-audit.md`, «Result». Sources: OWASP WSTG «Reporting», PTES «Reporting», NIST SP 800-115 §8, public audit reports (Trail of Bits, X41).

---

## <a id="layers"></a>Layers: the main part, the findings by urgency, the appendices

- **Main part — for management and business**, 6–8 pages, readable without technical background: the decision it supports comes first. Why: an executive reads the first pages only; details in front hide the verdict.
- **Findings — three blocks by urgency** (`#triage`; a report with findings): «Urgent (N)», «Backlog (M)», «Optional (K)», in this order. Every block has the same direction sections in the same order (security, backend, frontend code, UX/UI, delivery, tests, personal data, between parts), the same table columns and full rows. An empty section — one line «none». Why: the reader finds the same place in every block; urgency is the first question of a decision.
- **Appendices — what is not findings**: the conclusions by direction, then by reader — UX/UI (roles, scenarios, opinion, screenshots), tests (the fact, coverage), personal data (the map), architecture (diagrams, the links between parts), the near tasks by owner; the last — evidence and the run (method, scales, tool output cleaned, what was checked).
- Bad: one long list of findings by component after a score table. Good: «State» on two pages, then «Urgent» with the security section first.

## <a id="main"></a>The main part, in order

1. **Card** — what was assessed (systems, versions or commits), the date, the scope; tiles about the subject (critical risks, exposed secrets, parts with blocking tests «N of M», open vulnerabilities) and the findings by urgency «Urgent: N · Backlog: M · Optional: K». Counters by level — the evidence appendix.
2. **About the subject** — what it is and for whom (≤60 words); its parts «Part · Purpose · Role · Stack», the purpose ≤12 words; what it does — 3–5 key scenarios, ≤15 words each; its users and external systems. ≤1 page. Why: a reader outside the team does not know what the report is about; findings without the subject read as noise.
3. **Verdict** — one sentence, ≤30 words; written last.
4. **Components** — when several parts are assessed: «Component · Score · Strong · Weak», a phrase each; a score lowered by a rule, not by the points (an open vulnerability caps the letter) — the reason in its cell with the tasks. Why: a low letter with no critical risk and no reason reads as alarmist.
5. **Summary by direction** — «Direction · Light · Conclusion · Result · Main action · Details»: every direction with an appendix plus the cross-cutting ones (money, performance, between parts). Light — by the urgency of the direction's findings (`#triage`): red — an «Urgent» one or a broken business invariant, yellow — a «Backlog» one, green — «Optional» only or none; not by a count of levels — on a large subject every direction would pass any threshold, and the light would disagree with the buckets. Result — counted numbers. Not checked — «not checked — <reason>», never empty or «—». The conclusions appendix gives each direction's row and ≤3 sentences: the state, the root cause (a missing process, a pattern repeated across parts), what to do. One number for everything — not the headline, its scale — in the appendix.
6. **Strengths** — what is done well; a report of defects only is read as «everything is bad» and loses trust.
7. **System risks** — 5–12, grouped by cause, not by finding: «Risk · Where · Consequence · Tasks»; the risk and the consequence in business terms (money, downtime, the regulator, users). Then **outside the subject** — findings its team cannot fix itself (the cause is in a shared platform or package, the fix is a choice for the product): «Whose · Task · Reason», kept in view, not in the score or the urgency blocks.
8. **Between parts** (several parts assessed) — the links with a verdict OK / RISK / BAD (the bad ones here, all — in the architecture appendix), the business invariants and their state.
9. **Plan by actions** — «Stage · Term · What · Closes · Where», the stage — a bucket of `#triage`, «Urgent» first: the action and the risks it closes; task numbers, effort and owner — only in the tasks appendix; «done» — a retest. No «likelihood × impact» matrix: the risks carry a level, the main part stays short.
10. **Cost of inaction** — only with a basis; none — «not assessed», not a guess.
11. **Scope and limits** — what was not checked, by kind, ≤5 lines (the full list — the evidence appendix); «a snapshot at the date, not a guarantee» — once; the method in one paragraph. Then **open questions to the team** — the question and why it matters.

<a id="numbers"></a>Every number of the main part says what it counts — a caption under each tile, the bucket rule under their tiles, the light rule and the «Result» unit under its table: a risk (findings of one cause joined), a finding and a bucket are different units, and a reader comparing them unexplained sees a contradiction («4 critical risks», every direction red). The numbers count problems, not tool rows: a vulnerable dependency — one per package, one file from several scanners — one; the rows — a count beside it. Why: 864 advisory rows of a few packages read as 864 problems.

An item or a card field the assessment has no data for (a cost without loss data, the owner without the team's roles) — left out with a line in «Scope and limits», not filled by a guess; the form of a specific report says which items it fills.

## <a id="triage"></a>Triage: three buckets

For a report with findings: each open finding goes to one bucket. The first rule that matches wins (the criteria of item 3 — the software audit's; another subject names its own in its form):
1. The coordinator moved it — the bucket and a one-phrase reason (the audit: `summary.json` `triage`).
2. [INFO] — **Optional**; so is a vulnerable dependency used only in development or the build, which is not shipped (the audit: `dev` by the lock file).
3. **Urgent** (days): a broken business invariant; a finding of a task that closes a critical or high risk; a [SECURITY] confirmed by a test or on the stand; a [SECURITY] or [ERROR] of money or data loss (no idempotency, a lost update, a write across services without a transaction or outbox); a [SECURITY] or [ERROR] in a public zone (reached from the internet).
4. A [WARNING] of style or a nice-to-have (comments, naming, file place, a design token) — **Optional**.
5. The rest — **Backlog** (sprints): the other vulnerabilities, errors and warnings with a real consequence.

The lists — the form of the report (the audit: `tools/audit/score.json` `triage`). A task's bucket — the most urgent of its findings'; the tracker file has the bucket of each task. The tasks appendix — «Urgent» and «Backlog»; «Optional» — counted, in the tracker file.

## <a id="findings"></a>Findings

- **Summary table** (main part or the appendix head): ID, title, level, business impact, status.
- **Full card** (its bucket's block, under its direction): ID, title, level, likelihood, status, where (service, file:line), description, impact on this system (its data, money, users — not a catalog phrase), the scenario step by step, the fix now and the prevention (an analyzer rule, a process change), references.
- One problem from several tools or services — one finding with its places, not N rows: one row «N places, e.g. file:line»; a vulnerable dependency — one row per package «package: N vulnerabilities (ids)»; a leaked secret — one row per repository (what, commits, action). In «Backlog» and «Optional» a [WARNING] or [INFO] — one row per kind in a part; every finding — in the tracker file. Why: a row per advisory or per warning grows the report past reading (255 pages on 6 repositories).
- Changes since the previous report — new, fixed, accepted risk.

## <a id="language"></a>Language

- The reader's language (the report's language) in every cell, the agents' tables included — Why: a mixed-language report is read as a draft.
- A table cell — one sentence, one thought; code and paths — in the «Where» column, not in the description.
- <a id="limits"></a>Limits, in words: «What is wrong» ≤20, one sentence; «Fix» ≤12; «Where» — one `file:line` or «N places»; about the subject ≤60, a part's purpose ≤12, a scenario ≤15; the verdict ≤30; a risk ≤20, its consequence ≤15; a direction's conclusion ≤20, its main action ≤12, its text ≤3 sentences; a task title ≤12. The main part — 6–8 pages; the tasks appendix — «Urgent» and «Backlog» only, the rest in the tracker file; the evidence appendix — 3–5 pages: sums, not rows, and the file with every finding. Why: a 100-page report is not read.
- A finding's tag — by its name in the reader's language; the tag itself — only in the evidence files.
- Risk → consequence: «an attacker reads any client's records», not «12 critical findings»; numbers only where they make the point.
- Terms one per thing, abbreviations expanded once, level definitions one for the whole report.
- Secrets and personal data masked in examples.

## <a id="look"></a>Look

- **Cover and contents** — the cover page: the stamp, the title, the subject, the date, the checked state, the recipients; then the contents of the sections and the main part's headings. Why: the reader sees what it is and jumps to their part.
- **Each part from a new page** under a strong heading; the running header — the stamp and the title, the footer — «N / M».
- **One accent colour** for headings and links; colour otherwise only carries meaning: level pills (`[SECURITY]` dark red, `[ERROR]` orange, `[WARNING]` amber, `[INFO]` grey), the traffic light (a dot and the word — readable in grey print), tiles of the card. Bad: coloured headings, tables and text at once — nothing stands out.
- **The first page** — the card as big number tiles (about the subject and the findings by urgency, «The main part» item 1), then about the subject (item 2) and the verdict in bold; numbers in tiles, not in a sentence.
- **Tables** — a light header, hairlines, zebra rows, compact padding; a findings table gets column widths (level ~10 %, tag ~14 %, description ~35 %, where ~18 %, fix ~20 %) so long text wraps inside the page; paths break at `/` and `.`, not inside a word.
- **Type** — a sans-serif body 9.5–10 pt, line height ~1.5, a serif for the title and part headings; system fonts only (the report loads nothing); code — monospace, smaller.
- Renderer — `tools/report/README.md`: `stats`, column `width` and `badge`, the cover and the contents.
