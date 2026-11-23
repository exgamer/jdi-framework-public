# Structure

Headings, scanning, progressive disclosure, links. The rule — `checklist.md#headings`, `checklist.md#link-text`; tags — `docs-structure`, `docs-a11y`.

---

## <a id="headings"></a>Headings

- One `#` title per document. Levels go down one at a time: `##` → `###`, never `##` → `####` (by program). Why: screen readers and tables of contents build the outline from levels.
- A section has text under its heading before the next heading of the same or higher level (by program). An empty section — fill it or delete it.
- Task headings in how-to and tutorial: a verb — "Configure the proxy". Topic headings in reference and explanation: a noun — "Proxy settings".
- A heading is unique in the document: links and anchors depend on it. A heading other documents link to — keep its text or add `<a id>`.
- A section names its subject and does not lean on "as above": readers and AI tools land on one section from search (`checklist.md#self-contained`).
- Sentence case, no final period, no links or code-only headings.
- Depth: three levels are enough for most documents. A fourth level — split the document.

## <a id="scan"></a>Scanning

Readers scan first and read second. Write for the scan.

- The first paragraph says what the document gives and to whom (`checklist.md#reader`).
- The key fact first in a paragraph, a list item and a table cell.
- A list for 3+ parallel items; a table for items with the same attributes; a numbered list for an order.
- List items have the same grammar form: all start with a verb, or all are nouns.
- Bold — for UI labels and a rare key word. Not for whole sentences.
- A note or warning block — only for what changes the reader's action: data loss, security, irreversible steps. Why: frequent warnings get skipped.

## <a id="disclosure"></a>Progressive disclosure

- Common path first, edge cases later or on another page.
- Defaults in the main text, all options — in the reference with a link.
- Details the reader rarely needs — a later section or a linked page, not the first screen.
- Long document — a short summary or table of contents at the top. Over ~3 screens of steps — split it into documents by goal.

## <a id="links"></a>Links

- Link text says where it leads: `see [rollback steps](#rollback)`, not `[here](#rollback)` or `[link](…)` (by program). Why: screen-reader users list links out of context; scanners read link text only.
- Link a term or a source once, at its first use in a section, not every time.
- A link to a project file — relative; an external one — full `https://` URL (`checklist.md#links`, `checklist.md#url`).
- Link a stable target: a versioned page, a tag or a commit, not a moving branch line number.
- Do not copy a rule or a value from another document — link to it (`checklist.md#one-place`).

## <a id="page"></a>Page frame

- Title, then one paragraph: who reads it and what they get.
- Prerequisites before the first step: access, tools with versions, data.
- The body by type (slot `docs.guides` (`doc-types`)).
- At the end of a how-to or tutorial — "Next steps" with 1–3 links, or "Troubleshooting" for known failures: symptom → cause → fix.
- No "Introduction" section with history or marketing. Why: it pushes the answer below the first screen.
