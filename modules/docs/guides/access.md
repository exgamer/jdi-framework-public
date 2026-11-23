# Accessibility and localization

Documents every reader can use, in the reader's language. The rules — `checklist.md#alt-text`, `checklist.md#link-text`, `checklist.md#l10n`; tag — `docs-a11y`.

---

## <a id="a11y"></a>Accessibility

- An image has alt text that says what the image shows for the task (by program for an empty alt): `![Settings page with the Access tab open](access.png)`. A purely decorative image — no image.
- A screenshot does not carry text the reader needs to copy: commands, values, errors are in text too.
- A diagram has a text summary next to it: the main flow in one or two sentences (slot `docs.guides` (`doc-diagrams`)).
- Link text names the target (by program for "here", "link", "click here", «здесь», «тут», «ссылка»). Slot `docs.guides` (`doc-structure`), «Links».
- Headings in order, no skipped levels (by program) — screen readers jump by headings.
- Tables — for data only, with a header row; not for layout. A table cell holds one fact.
- Colour, position or shape is not the only signal: "the red button" → "the **Delete** button".
- Video — captions and a text transcript or the same steps in text.
- Plain language helps everyone: readers with cognitive disabilities, non-native readers, machine translation (slot `docs.guides` (`doc-style`)).

## <a id="l10n"></a>Localization

- Pick the source language. Translate from it, not from another translation.
- Write the source for translation: short sentences, no idioms, no jokes or wordplay, one term per meaning, full sentences around placeholders.
- Code, commands, file names, API fields, UI labels the system does not translate — stay as they are. UI labels the system translates — as the localized UI shows them in that language.
- Screenshots per language, or no text inside screenshots.
- Dates, numbers, units, currency in the reader's locale format, or ISO 8601 for technical documents.
- A translation states its source version. A translation behind the source shows a notice with a link to the source. Why: a stale translation with a wrong command is worse than an English page.
- A glossary per language pair for the project's terms; translators and tools use it. Keep a translation memory (in the localization platform) so a changed paragraph is retranslated, not the whole page.
- No text inside images and diagrams pictures; diagrams as code are translated like text.
- UI strings with numbers — ICU MessageFormat plurals (`{count, plural, one {# file} other {# files}}`), not string concatenation. Why: plural rules differ by language.
- A translated document follows the same links and anchors; a link to a page that is not translated — to the source language page, marked.
