# Assessing a built product

How the UX designer assesses screens already built (`/jdi-ux assess code|live`, slot `design.assess`): in any project with a UI, alone or inside a system audit. Mode — `approaches/process/ui-view.md`. Result — `ux-review.md` (`results.md`). Sources: Nielsen's 10 usability heuristics, WCAG 2.2, ISO 9241-110 (interaction principles), the cognitive walkthrough.

## <a id="priorities"></a>What matters for the project — first

One question list at the start: the product's goals, the main roles, known complaints, the metrics if any (conversion, time on task, support tickets), the screens or sections in scope, and for `live` — the stand or the «yes» to start the app and a test account per role. The answers set the weights: a problem on the main role's main job ranks above the same problem on a rare screen. No answer — the assumption in «Context», not a guess left silent.

## <a id="jobs"></a>Roles and their jobs

From the routes, menus, permissions and screens: the roles and 5–10 key jobs each (what the role comes to do: «find a session by plate», «refund a payment»). The user confirms the list or corrects it — the assessment follows their list.

## <a id="scenarios"></a>Scenarios

Each key job — a scenario walked step by step (`live` — a `ui.look` scenario with a `shot` per step; `code` — the routes and handlers the steps go through): the number of steps and screens, where the user must remember or retype something, dead ends, what an error looks like and how the user recovers, what happens without permission. Findings — `flow-dead-end`, `task-too-many-steps`, `error-no-recovery`, `screen-state-missing`.

## <a id="heuristics"></a>Heuristics

Nielsen's 10 over the scenarios' screens (the list — `ux.md#walkthrough`): one finding per broken heuristic and screen, the heuristic named in the description — `heuristic-violation`; a case with its own tag (`screen-state-missing`, `unclear-copy`, `deceptive-pattern`) — that tag.

## <a id="checks"></a>Screens, accessibility, consistency

- The built-screen items of `checklist.md#built`.
- WCAG 2.2 AA: `live` — the mechanical findings of `ui.look` (contrast, names, alt, target size, `lang`; axe when the project has it) plus a keyboard pass of the main scenario (order, visible focus, traps); `code` — the markup only.
- Visual hierarchy — the primary action and the main information stand out, related things grouped (`visual-hierarchy-weak`).
- Consistency — the same thing looks and is named the same across screens, and across the products of one system (`ui-inconsistent`).

## <a id="opinion"></a>Opinion, not findings

Aesthetics, brand fit and a comparison with similar products — a separate «Opinion» section, marked as the assessor's view; no tags, no weight in a score. Why: taste is not a defect the team can close and verify.

## <a id="research"></a>Research with people — a plan, not done

What only real users can show (why they drop off, which words they use, which task is slow) — the assessment does not guess it: «Research plan» — whom to ask, what to ask or which test (an interview, a moderated usability test of the key jobs, an analytics funnel), what decision it informs.

## <a id="findings"></a>Findings

Tags of `review-tags.md` (and `ui.look`'s), the level from the catalog; the weight from «What matters» orders them within a level. Each — the screen, the step, the evidence (`live` — the screenshot file, `code` — `file:line`) and the fix in one sentence.
