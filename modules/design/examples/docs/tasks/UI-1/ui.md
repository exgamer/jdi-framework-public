# UI-1 — UI

## Direction

The admin panel's existing look extended: system font, gray neutrals, one accent; no new direction.

## Tokens

`design/tokens.json` (DTCG) and `design/tokens.css`: semantic colors text.primary/secondary/danger/on-accent, surface.base/muted, accent; spacing 8/16/24; radius md; font sizes body 16, h1 24.

## Components

| Component | Source | Variants | States | Accessible name |
|---|---|---|---|---|
| Button | kit | primary | default, hover, focus-visible, active, disabled, loading | its text |
| Search field | kit | — | default, focus-visible, filled | visible label |
| Table | kit | — | loading (skeleton), empty, filled | header cells |

## Contrast

| Foreground | Background | Ratio | Need | Use |
|---|---|---|---|---|
| color.text.primary | color.surface.base | 17.2 | 4.5 | body text |
| color.text.secondary | color.surface.base | 6.4 | 4.5 | hints |
| color.text.danger | color.surface.base | 6.6 | 4.5 | error text |
| color.text.on-accent | color.accent | 5.7 | 4.5 | primary button label |

## Breakpoints

Phone 375 px — the table becomes cards (name, price, status); desktop 1280 px — the table.

## Motion

Row highlight after create — 200 ms fade; reduced motion — no fade.

## Hand-off

New tokens: none beyond the file above. Components: kit only. Assets: none. Left to the developer: the skeleton row count.
