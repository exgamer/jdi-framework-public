# UX design practices

What the UX designer (`jdi-ux`) works by and the reviewer checks: the user's goal and path come before the look. A finding's level — `review-tags.md`.

---

## <a id="goal"></a>Goal first

- Each flow starts from the user's job: «when <situation>, I want <motivation>, so I can <outcome>» (jobs to be done), taken from `requirements.md` scenarios — not from a screen idea.
- One primary action per screen; secondary actions are visibly secondary. A screen that serves two jobs — two screens or a clear split.
- Success is measurable: the task-level outcome (time to complete, steps, errors) is named, so a later change can be compared.

## <a id="flows"></a>Flows

- Every scenario of `requirements.md` (main, alternative, negative) is a flow: numbered steps, each a screen or a system response; branches named (no permission, invalid input, empty result, timeout, a concurrent change).
- The shortest path for the frequent case; rare options behind progressive disclosure, never in the way.
- Entry and exit of each flow: where the user comes from (link, notification, deep link) and where they land after success, cancel and error — no dead ends.
- Destructive and irreversible actions — confirmation that names the object and the consequence, or undo (undo preferred for frequent actions).

## <a id="states"></a>Screen states

Every screen and every data block has all its states designed, not only the happy one: **loading** (skeleton for content, spinner only for short actions), **empty** (first use — what to do next; filtered — how to reset), **error** (what happened in plain words, what the user can do, retry), **partial** (some data failed), **no permission**, **offline** (where it applies), **success** (feedback right where the action was). A state that cannot occur — `n/a: <reason>`.

## <a id="ia"></a>Information architecture and navigation

- Labels in the user's words (the analyst's «Terms»), not internal ones; one word for one thing across all screens.
- Navigation shows where the user is (current item, breadcrumbs for depth > 2) and keeps context on back (filters, scroll, form input).
- Lists: sorting and filters the user's job needs, the active filter visible, the result count; search tolerant to case and layout.
- Recognition over recall: options visible, recent and frequent items offered, no codes to remember.

## <a id="forms"></a>Forms

- Labels above fields, always visible (a placeholder is not a label); required or optional marked once by the rule of the form.
- Ask only what the job needs; defaults from what is known; the right input type (date picker, numeric keyboard, autocomplete).
- Validate on leaving the field and on submit, not on every key; once a field shows an error, recheck it as the user types so the error clears the moment it is fixed («reward early, punish late»); the error next to the field says how to fix it; the input is kept.
- Long forms — steps with progress; a draft survives leaving the page where losing input is costly.

## <a id="content"></a>Content and microcopy

- Buttons say the action as a verb («Save tariff», not «OK»); headings say what the screen is for.
- Error texts: what happened, why if known, what to do — no codes or blame; a technical id only as a secondary line for support.
- Plain language, short sentences; numbers with units and formats of the locale (`requirements.md`, terms).
- Text grows in translation by 30–40 %: layouts do not depend on the text length of one language; right-to-left — where the product supports it.

## <a id="a11y"></a>Accessibility from the start

WCAG 2.2 level AA is the floor, designed in, not added later:
- every action reachable and operable by keyboard in a logical order; focus always visible and never hidden under sticky elements (2.4.11);
- content reflows at 320 CSS px wide (1.4.10), text resizes to 200 % (1.4.4) and survives user text spacing (1.4.12) — no fixed text containers; usable in forced colors and high contrast;
- targets at least 24×24 px (2.5.8), 44×44 px for primary touch actions;
- dragging has a single-pointer alternative (2.5.7); help and contact are in the same place on every screen (3.2.6);
- authentication without a cognitive test — paste and password managers allowed (3.3.8); information already given is not asked again in the same flow (3.3.7);
- meaning never by color alone; motion — respects reduced motion, nothing flashes more than 3 times a second;
- screen-reader names for icons and controls are part of the design (`ui.md`, components).

## <a id="honest"></a>No deceptive patterns

No confirmshaming, hidden costs, preselected paid options, forced continuity, roach-motel cancellation, fake urgency or scarcity, disguised ads, nagging. Cancel is as easy as subscribe; consent is opt-in and as easy to withdraw. Personal data — asked only when the flow needs it, with the reason shown.

## <a id="perceived"></a>Perceived speed

- Feedback within 100 ms for every action (pressed state, inline progress); over 1 s — progress; over 10 s — background work with a notification.
- Optimistic update where failure is rare and reversible (the UI direction's rule, slot `patterns`, when it has one); skeletons keep the layout from jumping.

## <a id="walkthrough"></a>Check without users

Before handing over, the designer runs and records in `ux.md`:
- a **cognitive walkthrough** of each flow: at each step — will the user know what to do, see the control, understand the feedback;
- a **heuristic pass** (Nielsen's 10): status visibility, match with the real world, user control, consistency, error prevention, recognition, flexibility, minimalism, error recovery, help — a finding per broken heuristic with the screen;
- what needs research with real users (usability test, analytics event) — into «Open questions», not guessed.
