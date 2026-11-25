# Design tag catalog

Tags of the UI design step results (`ux.md`, `ui.md`, `design/`) and of the assessment of built screens (`ux-review.md`, `checklist.md#built`). Level rules and shared tags — core catalog (`approaches/process/review-tags.md`).

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `flow-dead-end` | [ERROR] | A scenario of the requirements without a flow, or a flow without an exit after success, cancel or error | `checklist.md#jobs` |
| `screen-state-missing` | [ERROR] | A screen without its loading, empty, error or no-permission state, or a state without what to do next | `checklist.md#states` |
| `deceptive-pattern` | [ERROR] | Confirmshaming, hidden costs, preselected paid options, cancel harder than subscribe | `checklist.md#honest` |
| `contrast-below-aa` | [ERROR] | A text or component pair below WCAG 2.2 AA, or used in a mockup and absent from the contrast table | `checklist.md#a11y` |
| `a11y-not-designed` | [ERROR] | No keyboard order or visible focus, targets below the surface minimum, meaning by color alone, motion without a reduced variant | `checklist.md#a11y` |
| `error-no-recovery` | [ERROR] | After an error the user loses what they entered or has no way to continue the job (no retry, no message what to do) | `checklist.md#built` |
| `destructive-action-unconfirmed` | [ERROR] | A destructive or money-changing action applies with no confirmation and no undo | `checklist.md#primary` |
| `requirement-deviation-unasked` | [WARNING] | A design result departs from `requirements.md` (a scenario, rule, limit or text changed, dropped or added) without an «Open questions» row with a recommendation | `checklist.md#requirements` |
| `raw-design-value` | [WARNING] | A color, size or spacing in a mockup that is not a token | `checklist.md#system` |
| `kit-bypassed` | [WARNING] | A component drawn anew when the kit has one, or a copy instead of a variant | `checklist.md#system` |
| `component-states-missing` | [WARNING] | An interactive component without hover, focus-visible, disabled, loading or error state | `checklist.md#component-states` |
| `unclear-copy` | [WARNING] | A label in internal words, a non-verb button, an error text without what to do | `checklist.md#words` |
| `mockup-unrealistic` | [WARNING] | Only ideal data: no long names, empty or huge lists, other breakpoints or theme | `checklist.md#mockups` |
| `handoff-incomplete` | [WARNING] | The developer would have to guess: tokens, components, assets or states not named | `checklist.md#handoff` |
| `task-too-many-steps` | [WARNING] | A key job takes avoidable steps or screens: retyping, remembering values between screens, no search or shortcut where the job needs one | `checklist.md#built` |
| `heuristic-violation` | [WARNING] | A usability heuristic (Nielsen's 10) broken on a screen of a key job, with no more specific tag | `checklist.md#built` |
| `ui-inconsistent` | [WARNING] | The same thing looks, behaves or is named differently across screens or across the products of one system | `checklist.md#built` |
| `visual-hierarchy-weak` | [WARNING] | The primary action or the main information does not stand out; related things not grouped | `checklist.md#built` |
| `second-primary-action` | [INFO] | Two equal primary actions on one screen | `checklist.md#primary` |
