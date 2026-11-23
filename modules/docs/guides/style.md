# Style

Plain language for any document. The rule — `checklist.md#style`; tag — `docs-style`.

---

## <a id="plain"></a>Sentences

- One idea per sentence. A sentence of more than ~25 words — split it. Why: readers scan; a long sentence hides its condition.
- Active voice, the actor first: "The service retries the request", not "The request is retried".
- Instructions — imperative, second person: "Run `make build`", "You need admin access". Not "the user should", "we will", "one must".
- The condition first, then the action: "If the build fails, run `make clean`".
- Present tense: "The command prints the version", not "will print".
- Concrete words: a number, a name, a command. Not "fast", "some", "a few", "etc.".
- No "simply", "just", "easy", "obviously". Why: the reader who fails feels blamed and stops trusting the text.
- Positive form: "Keep the file", not "Do not forget to not delete the file".
- Short paragraphs: 2–4 sentences.

## <a id="terms"></a>Terms and names

- One term for one thing in the whole document set. Picked "workspace" — never "project" or "space" for the same thing.
- A term the reader may not know — define it at first use or in the glossary, and link to it.
- A glossary for a document set with more than a few own terms: term, short definition, synonym not to use.
- Names of buttons, menus, fields, commands, flags, error texts — exactly as the system shows them (`checklist.md#terms`). UI labels in **bold**, code and paths in `backticks`.
- Abbreviations: spell out at first use — "service level objective (SLO)".
- Product and library names — as their owners write them: GitHub, PostgreSQL, macOS.

## <a id="steps"></a>Steps

- Numbered list for an order; bullets — when the order does not matter.
- One action per step. Several actions — several steps.
- The place first, then the action: "In **Settings › Access**, select **Add member**".
- After the action — the expected result: what the reader sees, prints or gets. Example: "The command prints `ready`."
- A warning goes before the step it is about, not after. Why: the reader acts on the step before reading the next line.
- A step the reader can skip — say when: "Skip this step if you use Docker".

## <a id="code"></a>Code samples

- A sample runs as written: complete, with imports and the command's directory. Check it before publishing (`checklist.md#run`).
- A code block has a language (`checklist.md#code-lang`). Command and output — separate blocks: the reader copies the command only.
- No shell prompt (`$`) inside a command block. Why: copying it breaks the command.
- One command per line. A long command — line continuation (`\`), one flag per line.
- Show the expected output, trimmed to what matters; a cut — `...`.
- Minimal sample: only what shows the point. A full project — a link to a repository or folder.
- A sample is copied into the reader's project — use safe defaults: TLS on, no `--insecure`, no `chmod 777`.

## <a id="placeholders"></a>Placeholders

- A value the reader replaces — in angle brackets with a meaningful name: `<PROJECT_ID>`, `<api-token>`. One style for the whole document set.
- Explain each placeholder once, right after the block: "`<PROJECT_ID>` — the ID from **Settings › General**".
- Never a real-looking secret, token, e-mail or phone (`checklist.md#secrets`). Reserved examples: domains `example.com`, `example.org`; IP addresses `192.0.2.0/24`, `2001:db8::/32`; e-mail `user@example.com`.
- A value the reader must not change — no brackets, written literally.

## <a id="numbers"></a>Numbers, dates, units

- Digits for numbers with units: `5 s`, `20 MB`, `3 retries`.
- Dates — ISO 8601 (`2026-03-01`); time with a time zone (`14:00 UTC`). Why: `03/01` reads two ways.
- Versions — exact: `Node.js 20.11` or `≥ 20`, not "recent".
