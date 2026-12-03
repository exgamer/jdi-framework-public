# UI-1 — UX

## Users and jobs

- Admin: «when a client asks about a tariff, I want to find it by name in seconds, so I can answer on the call».
- Admin: «when sales launch an offer, I want to create a tariff, so it can be sold today».

## Flows

1. Find a tariff: Tariffs → type in search (results as typed, 300 ms debounce) → open the row. Branches: nothing found — «No tariffs match "<query>"» and «Clear search»; error — retry in place.
2. Create a tariff: Tariffs → «Create tariff» → form (separate task) → back to the list with the new row highlighted.
3. No permission: the page explains which permission is missing and whom to ask; no empty table.

## Screens

| Screen | File | Purpose | Primary action | States |
|---|---|---|---|---|
| Tariff list | tariffs.html | find and open a tariff | Create tariff | loading, empty, error, no permission, success |

## Content

| Place | Text |
|---|---|
| Primary button | Create tariff |
| Empty, first use | No tariffs yet. · Create the first tariff |
| Error | Tariffs did not load: the server did not answer. · Try again |
| No permission | You need the «tariffs» permission — ask your administrator. |

## Accessibility

Search has a visible label; the table has header cells; focus order: search → create → rows; buttons ≥ 44 px high; errors are text, not color only.

## Walkthrough

- Find a tariff: the search is the first control, its label says what it searches — passes. A long name wraps, the price keeps tabular figures — passes.
- Heuristics: status visibility — loading keeps the table height (skeleton); error recovery — retry in place; consistency — «tariff» everywhere, no «plan».

## Open questions

- Sorting by price — needed by admins? Recommendation: not in this slice; check with analytics of the old panel.
