# Form: copy per brief

File `docs/tasks/<key>/copy.md`: brief and texts. `verify.py` parses the sections and labels below: do not rename.

```markdown
# Copy: <task>

## Brief

| channel | limit, chars | CTA link |
|---|---|---|
| telegram | 1000 | https://<site>/<page>?utm_source=telegram&utm_campaign=<name> |

Key message: <one thought the reader keeps>
Benefit: <what the reader gets>
Reason to believe: <a fact from «Facts»>
CTA: <one action>
Ad marking: <jurisdiction>, <own | paid>, <label or "not required: reason">
Labels: <labels from «Ad marking», comma-separated, or none>
Audience: <who reads>

## Facts

| fact | value | source |
|---|---|---|
| <what> | <number> | <where from, date> |

## Text — telegram

<post text>

## Sources

Snapshots: `sources/S<n>.md` for every fact of «Facts», comma-separated.
```

- Text length — characters of the «Text — <channel>» section without blank lines at the edges; Telegram — UTF-16 code units (an emoji — 2); an empty limit — the channel default (telegram 4096, telegram caption 1024).
- `CTA link` — a URL with `utm_` parameters, it is in the channel text; no link — `none: <reason>`.
- `Labels:` — comma-separated or `none`; each one verbatim in every text; paid placement — not `none`.
- Every number in the text, in digits or words, is in the facts' «value» column (`1 000` = `1000`, `4,5` = `4.5`, "twenty" = `20`).
