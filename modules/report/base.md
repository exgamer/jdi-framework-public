# Report: the base

A report — a document for people who decide: what was examined, what was found, what to do. This file is the base of any report; a report kind adds its own parts on top of it and names them in its form: an assessment with findings (a system audit — module `audit`), an analysis that answers a question (slot `data.result`), a periodic report with metrics (team delivery — `agile-reports.md` of the data direction). The document is built by slot `pdf.render`. Sources: OWASP WSTG «Reporting», PTES «Reporting», NIST SP 800-115 §8, the Pyramid principle (Minto).

---

## <a id="layers"></a>Layers: the main part, the body, the appendices

- **Main part — for the reader who decides**, readable without technical background: the answer and the decision it supports come first, the evidence after. Why: an executive reads the first pages only; details in front hide the answer.
- **Body — by the reader's question**, not by how the work went: each part answers one question, the same parts in the same order in every report of its kind.
- **Appendices — what supports the main part**: definitions, the method, the data and its checks, tool output cleaned, what was not checked.
- Bad: «what we did, step by step», then the answer on the last page. Good: the answer on the first page, each claim of it linked to its part.

## <a id="main"></a>The main part, in order

1. **Card** — what was examined (system, data, period, version or commit — `core/principles.md#checked-state`), the date, the scope; the key numbers as tiles (slot `pdf.render`, «Look»).
2. **About the subject** — what it is and for whom, ≤60 words; skipped when the reader knows it (a team's own sprint report).
3. **Answer** — one or two sentences, ≤30 words: the answer to the question or the verdict; written last.
4. **Key results** — 3–7, each a sentence with its number and a link to its part.
5. **What to do** — actions in order, each with what it changes; «nothing» — said so.
6. **Scope and limits** — what was not examined and why, ≤5 lines; the method — one paragraph; «a snapshot at the date, not a guarantee» — once; then **open questions** — the question and why it matters.

A kind's form names the items it adds (findings by urgency, components, risks) and the ones it leaves out. An item the report has no data for — left out with a line in «Scope and limits», not filled by a guess.

## <a id="numbers"></a>Numbers

- Every number says what it counts — a caption under a tile, a unit in a column header: different units side by side (a risk, a finding, a row of a tool) read as a contradiction. Why: «4 critical risks» next to «864 findings» unexplained looks like an error.
- The numbers count things, not records: one problem from several sources — one, the records — a count beside it.
- A number in the main part — a value of the body or the appendices (a table, a script output), not a new one.
- One rounding per report; a share — with its base («12 of 40», not «30 %» alone); a comparison — with the same period and the same definition.

## <a id="light"></a>Traffic light

A report that rates parts by state uses one dictionary — the spec's `badges` (slot `pdf.render`), `light`: red — act now, yellow — plan it, green — fine, not checked — «not checked — <reason>», never empty or «—». The rule that colours a part — under its table, from the kind's form. Why: a light without a rule reads as an opinion.

## <a id="language"></a>Language

- The reader's language in every cell, the agents' tables included. Why: a mixed-language report is read as a draft.
- A table cell — one sentence, one thought; code and paths — in a «Where» column, not in the text.
- <a id="limits"></a>Limits, in words: the answer ≤30; a key result ≤25; an action ≤12; about the subject ≤60; a cell ≤20. The main part — from 2 to 8 pages, the kind's form gives its own range; the rest — in the appendices and the data files. Why: a long report is not read.
- Consequences in the reader's terms (money, time, users, the regulator), not in tool terms: «an attacker reads any client's records», not «12 critical findings»; numbers only where they make the point. Terms one per thing, abbreviations expanded once; level definitions — one for the whole report.
- Secrets and personal data masked in examples (`core/principles.md#results-masked`).

## <a id="result"></a>Result

- The report — a spec `<result>.json` for slot `pdf.render` and its build: the PDF, and the Markdown of the same spec (`--md`) — the text the next role and the critic read. One source — the PDF and the Markdown do not diverge; a kind whose program checks the Markdown (`verify.py` of the data direction) keeps the Markdown as the source and builds the spec from it.
- File names the role writes — by the kind (`data-analysis.md`, `assessment.md`), never `report*.md`, `summary*.md`, `findings*.md`: a runtime may refuse such a file to a subagent (slot `runtime.ops`); a script's own output files may be.
- No `pdf` module or no browser — the Markdown is the result, «PDF: not built — <reason>» — in it.
- Before handing in: `pdf.py check` — clean, the build's layout warnings — fixed (slot `pdf.render`, «Layout check»).
