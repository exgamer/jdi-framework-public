# Diagrams

When a diagram helps, which kind, how to keep it current. The rule — `checklist.md#diagram`; tag — `docs-format`.

---

## <a id="when"></a>When

- Draw when the text describes relations: who calls whom, in what order, what runs where, what state follows what.
- Do not draw what one sentence or a list says. Why: a diagram costs more to keep current than text.
- One diagram — one question ("How does a payment flow through services?"). Name the question in the caption.

## <a id="kinds"></a>Which kind

| Question | Diagram |
|---|---|
| What is the system and who uses it | C4 level 1 — system context |
| What deployable parts it has and how they talk | C4 level 2 — containers |
| What is inside one container | C4 level 3 — components (only when it helps) |
| In what order do the parts act in one scenario | sequence diagram |
| What states does an object pass | state diagram |
| What are the steps and branches of a process | flowchart or activity diagram |
| How are the data entities related | ER diagram |
| What runs on which host, region, cluster | deployment diagram |

- C4 level 4 (code) — no: the code and the generated reference show it.
- A sequence diagram — for one scenario, including errors and retries when they matter.

## <a id="source"></a>Diagrams as code

- Keep the source as text in the repository next to the document: Mermaid (renders in GitHub and GitLab), PlantUML, Structurizr DSL, D2. Why: a text source is reviewed in a diff and edited by anyone; a picture from a drawing tool goes stale.
- A rendered image (`.svg`, `.png`) without its source — not allowed. An exported picture from a tool without text — keep the editable source file next to it.
- A diagram embedded in Markdown as a `mermaid` code block counts as its source.

## <a id="readable"></a>Readable

- A title and, if symbols are not obvious, a legend: what boxes, arrows, colours and dashed lines mean.
- Arrows have labels: the action or the protocol ("HTTPS, JSON", "publishes OrderCreated").
- Names as in the code and the docs (`checklist.md#terms`).
- Up to ~15 boxes. More — split by level or by area.
- The text around the diagram says the key point. The diagram does not replace the text (`checklist.md#alt-text`).
- Colour is never the only carrier of meaning: add a label or a line style.
