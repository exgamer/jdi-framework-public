# UX review — tariff admin panel

## UX

Mode: live — the local app on the user's «yes», accounts `admin@example.test` and `viewer@example.test` (test data).

Roles: the administrator (creates, edits and archives tariffs), the viewer (looks up a tariff for a support call). Key jobs: find a tariff by name, create a tariff, change a price, archive a tariff, answer «what does this parking cost».

Main problems:
1. A price change has no confirmation and no undo — a wrong price applies at once and costs the customers money.
2. After a failed save the form is cleared — the administrator retypes everything.
3. The viewer sees «Create» and gets an error only after filling the form.

## Context

Goals: fewer support calls about prices; the administrator's main job — changing prices. Known complaint: «I lost the form twice». No metrics given — weights by the user's answers. Scope: `/tariffs`, `/tariffs/new`, `/tariffs/{id}`.

## Scenarios

| Role | Job | Steps | Screens | Result | Screenshots |
|---|---|---|---|---|---|
| administrator | change a price | 4 | 2 | error without recovery | `look/edit-price-1280.png` |
| administrator | create a tariff | 6 | 2 | ok | `look/create-1280.png` |
| viewer | find a tariff | 3 | 1 | slow | `look/search-375.png` |

## Errors

| # | File | Line | Category | Description | Screen | Fix |
|---|------|------|----------|-------------|--------|-----|
| R1 | `src/pages/TariffEdit.vue` | 88 | `error-no-recovery` | A failed save clears the form, the administrator retypes every field | `look/edit-price-1280.png` | Keep the entered values and show the error next to the field |
| R2 | `src/pages/TariffEdit.vue` | 61 | `destructive-action-unconfirmed` | The price applies without a confirmation or an undo | `look/edit-price-1280.png` | Show the old and the new price and ask to confirm |

## Warnings

| # | File | Line | Category | Description | Screen | Fix |
|---|------|------|----------|-------------|--------|-----|
| R3 | `src/pages/TariffList.vue` | 14 | `heuristic-violation` | Error prevention: the viewer sees «Create» and learns about the missing right only after the form | `/tariffs` | Hide «Create» for a role without the right |
| R4 | | | `task-too-many-steps` | Finding a tariff on a phone takes three screens: no search on the list | `look/search-375.png` | Add the search field above the list |

## Opinion

The look is plain and consistent with the company site; the list is dense on a phone. Similar admin panels put the search first.

## Research plan

- Whom: 3–5 administrators. What: a moderated test of «change a price» and «create a tariff». Decision: whether a price change needs a draft state.

## Not checked

- Dark theme — the product has none.
- The archive scenario — no archived tariffs in the test data.
- «Answer what this parking costs» — the public price page is outside the scope given.
