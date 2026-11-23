# Fact sources

For results without code (analysis, research, text). A direction tightens these rules with its sources slot (named by the direction's checklist, slot `checklist`), never loosens them. Facts are checked by the `factcheck` role (`skills/jdi-factcheck/SKILL.md`), conclusions — by the `critic` role (`skills/jdi-critic/SKILL.md`); tags — `review-tags.md`, "Sources and conclusions".

- <a id="what"></a>A source can be opened and re-checked: a document, page, dataset with an author or publisher and a date. Not a source: model memory, "common knowledge", another role's conclusion in this task — `source-missing`.
- <a id="primary"></a>A primary source outranks a retelling; news or a blog — only with a link to the primary source.
- <a id="cite"></a>A fact has a source (title, author or publisher, link or imprint) and a data date — the period the number refers to, not the publication date. A quote — verbatim, in quotes, with its location (page, section, table) — `source-missing`.
- <a id="fresh"></a>Default freshness: data no older than 36 months at the task date; older — marked "stale" with a reason. Data age from the task requirements or the direction slot takes precedence — `source-stale`.
- <a id="interest"></a>A source interested in the conclusion (a company about its own market, the research client) is marked; a conclusion resting only on it — with lowered confidence — `source-conflict-of-interest`.
- <a id="sift"></a>Check a source from outside, not by its own words (SIFT): who stands behind it and what they gain; what others say about it (lateral reading); trace the claim to the original. Rank: official statistics, regulators, filings, peer-reviewed work > reports with a stated method > media citing a primary source > company PR, blogs; Wikipedia, aggregators and machine-generated pages — pointers, not sources — `source-weak`.
- <a id="numbers"></a>Numbers are compared only like with like: unit, currency and year (nominal or real), the base of a share, the period type (calendar or fiscal), the same definition; percent and percentage points are different — `number-incomparable`. A survey — with who was asked, how many, the sponsor.
- <a id="context"></a>A quote keeps its qualifiers and context; a translation is marked as one.
- <a id="disagree"></a>Two sources disagree — one number with the reason for the choice, the disagreement in text next to it.
- <a id="none"></a>Not found — "no data"; an estimate without a source — only as an assumption, in a separate list — `assumption-hidden`.
- <a id="not-verified"></a>A source did not open during the check — "not verified": neither finding nor confirmation.

<a id="snapshots"></a>
## Source snapshots

- <a id="snapshot"></a>A task source is a snapshot `docs/tasks/<key>/sources/S<n>.md`: header `url:`, `accessed: YYYY-MM-DD` (access date), `data:` (data period), a `---` line, below — the source fragment verbatim (the numbers and quotes the result relies on). The user's input (a brief, a document under review) — `source: user (<file>)` instead of `url:`. Whoever found the source saves the snapshot.
- <a id="mark"></a>Source mark in a result — `S<n>` in the fact line (`[S<n>]`, `[S<n>, YYYY-MM]`, column "source"); a prose line repeating a number with its unit from an `S<n>` line of the same file (an ad over its facts table; not from `A<n>`, `calc`, «unverified») needs no mark of its own; an assumption — `A<n>` (`#none`), a total computed from other numbers — `calc`; a number a task script prints — `script: <path>` (from the task folder).
- <a id="only-snapshots"></a>The result is written only from snapshots: a number or quote marked `S<n>` is in that snapshot's fragment. A source without a snapshot — "not verified".
- <a id="final"></a>Final: a fact with "no" or "not verified" (`factcheck.md`) — delete it or mark "unverified" (`unverified`) in the same line.
- <a id="no-web"></a>A role model without web (`web: false` in the card, `models.md`) does not search for sources or open the network: only the user's data and `sources/`, the rest — "no data".
- <a id="facts-py"></a>Mechanics — `python3 {DF}/tools/facts/facts.py`: `scan <file|dir>` — facts without a mark (a repeat by `#mark` excepted; `--any` — any facts: whether a `factcheck` step is needed, `role-chain.md`, "Direction chain"); `check <project root> <key>` — snapshots, quotes and numbers in them, final marks, a quote cut mid-sentence without «…» — an error; data older than the data age without «stale» — a warning; `--changed` — also results in project files (git-changed `.md` outside `docs/tasks/`); `--online` — links are opened (no issuer certificate on this machine — a warning, not a finding).
