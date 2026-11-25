# Design results checklist

What the reviewer checks in `ux.md`, `ui.md` and `design/` of a task, and in built screens ([#built](#built)) (slot `design.checklist`; tags — `review-tags.md`, slot `design.tags`). The program part — `verify.py`, run first; here — what a program cannot judge.

1. <a id="jobs"></a>Every scenario of `requirements.md` (main, alternative, negative) has a flow; every flow ends somewhere — no dead ends (`ux.md#flows`).
2. <a id="states"></a>Every screen shows loading, empty, error and no-permission states where they can occur, with text that says what to do (`ux.md#states`).
3. <a id="primary"></a>One primary action per screen; destructive actions confirm or undo (`ux.md#goal`, `#flows`).
4. <a id="words"></a>Labels and texts use the task's terms, buttons are verbs, error texts say what to do (`ux.md#content`).
5. <a id="a11y"></a>WCAG 2.2 AA designed in: keyboard order, visible focus, target sizes, no meaning by color alone, reduced motion (`ux.md#a11y`, `ui.md#color`; target minimum — slot `design.surface`).
6. <a id="honest"></a>No deceptive patterns; personal data asked only with a reason (`ux.md#honest`).
7. <a id="system"></a>The project's system extended, not replaced without the task asking; kit components reused; new values are tokens (`ui.md#existing`, `#tokens`).
8. <a id="component-states"></a>Every interactive component has its states (hover, focus-visible, active, disabled, loading, error) (`ui.md#components`).
9. <a id="mockups"></a>Mockups: real copy and edge data (long names, empty and huge lists), the project's breakpoints, light and dark where both exist (`ui.md#mockups`).
10. <a id="handoff"></a>Hand-off complete: tokens, components, assets, contrast table, what is left to the developer (`ui.md#handoff`).
11. <a id="walkthrough"></a>The walkthrough is recorded and its findings resolved or in «Open questions» (`ux.md#walkthrough`).
12. <a id="requirements"></a>A departure from `requirements.md` (a scenario, rule, limit or text changed, dropped or added) — an «Open questions» row with a recommendation, not decided silently (`requirement-deviation-unasked`).

## <a id="built"></a>Built screens

An assessment of screens already built, with no `ux.md` or `ui.md` (`assess.md`, `ux-review.md`; a system audit — the same): items 2–8 apply to the screens, plus —
- the key jobs of each role walked as scenarios: no dead end, no avoidable steps, an error keeps what the user entered and says what to do (`flow-dead-end`, `task-too-many-steps`, `error-no-recovery`);
- Nielsen's 10 heuristics over those screens (`heuristic-violation` when no specific tag fits);
- the primary action and the main information stand out (`visual-hierarchy-weak`); the same thing is the same across screens and products of the system (`ui-inconsistent`).

Mode and evidence — `approaches/process/ui-view.md`: `live` — the screenshot file or a `ui.look` finding, `code` — `file:line` and «not visually verified» in the result.
