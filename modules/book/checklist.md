# Checklist of the "book and course" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO].

- <a id="structure"></a>**E** Every written chapter of the plan is in its own file, heading and order as in the plan; not written yet — status `planned` (by program) — `book-structure`
- <a id="plan"></a>**W** The plan names kind, prerequisites, environment (OS, terminal, versions and variants), style; each chapter — a goal "after the chapter the reader can …" and topics (by program) — `book-no-goal`
- <a id="volume"></a>**E** Chapter volume — within the plan, «~N» — ±20 % (by program) — `book-volume`
- <a id="glossary"></a>**E** Glossary terms are spelled consistently; no forbidden spellings — `book-term-variant`
- <a id="continuity"></a>**W** A chapter relies only on what was introduced earlier; no concept used before it is explained — `book-continuity`
- <a id="transitions"></a>**W** Transitions between chapters: a chapter's end leads to the start of the next one and promises only its plan topics — `book-continuity`
- <a id="first-use"></a>**W** A glossary term on first use comes with a definition — `book-continuity`
- <a id="style"></a>**W** One style and one form of addressing the reader in all chapters — `book-style-drift`
- <a id="repeat"></a>**W** No repetition between chapters; a repeat — by a reference to the chapter — `book-repeat`
- <a id="goal"></a>**W** A chapter reaches its plan goal; in a course — an exercise with an expected result (by program) and a summary — `book-no-goal`
- <a id="run"></a>**W** A command in a technical chapter is run in the plan's environment; its output — as the tool prints it, in the tool's language; a step differing by OS — per variant — `book-unrun-command`
- <a id="facts"></a>**I** Facts and quotes — with a source — `book-fact-source`
- <a id="objectives"></a>**W** A chapter goal is checkable — an action verb («configure», «explain the difference»), not «understand» — `book-no-goal`
- <a id="sequence"></a>**W** A new idea: explanation → worked example → the reader's practice → summary; one new concept per section — `book-continuity`
