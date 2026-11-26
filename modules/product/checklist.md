# Checklist of the "product" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING], **I** — [INFO].

- <a id="acceptance"></a>**E** Every story has acceptance criteria as a list; a criterion is testable: condition and expected result — `prd-no-acceptance`
- <a id="priority"></a>**E** Story priority — from the list Must, Should, Could, Won't — `prd-bad-priority`
- <a id="ids"></a>**E** Story (`US-<n>`) and goal (`G<n>`) IDs are unique — `prd-duplicate-id`
- <a id="goal"></a>**E** Every story has a goal from «Goals»; no goal — the story is out of scope or a goal is missing — `prd-no-goal`
- <a id="sections"></a>**E** PRD has Problem (evidence, why now), Guardrails, Out of scope, Analytics, UX (design link), Non-functional, Assumptions & risks, Open questions (by program) — `prd-incomplete`
- <a id="metric"></a>**W** Every goal has metric, baseline, target and window (by program); an analytics event measures each goal metric; a guardrail — what must not get worse — `prd-no-metric`
- <a id="ux"></a>**W** UX: each screen or step has empty, loading, error and success states; design — a link or "none: reason" — `prd-ux-gap`
- <a id="threshold"></a>**E** A threshold not from the requirements, answers or spec — `(proposed)` and a question in «Open questions» (by program), never silently invented — `prd-invented-threshold`
- <a id="vague"></a>**W** Criteria have no unmeasured words: "fast", "convenient", "correctly", "etc." — `prd-weak-criterion`
- <a id="negative"></a>**W** A story with data input or permissions has a negative criterion (error, no access, empty) — `prd-weak-criterion`
- <a id="scope"></a>**W** The «Out of scope» section is present; what will be asked first is in it or in the stories — `prd-scope-unclear`
- <a id="story-form"></a>**W** A story is "who wants what, to what end"; the role is an actor from the requirements, not a generic "user" — `prd-scope-unclear`
- <a id="must-share"></a>**W** Must — no more than half of the stories; everything Must — no prioritization — `prd-priority-inflation`
- <a id="task-ready"></a>**E** Story, technical task, bug report, epic header — all required sections of its form (`task.md`, `tech-task.md`, `bug-report.md`, `decomposition.md`); missing — "not ready" with the list (by program) — `product-task-not-ready`
- <a id="story-no-tech"></a>**W** A story holds no technical decisions (endpoints, tables, classes) — they go to technical tasks — `product-story-tech`
- <a id="task-dor"></a>**W** A technical task is ready for a sprint: its estimate fits one sprint; dependencies are known and do not block the start; a task a model created — checked by the performer or a lead before the sprint — `product-task-flow`
- <a id="task-dod"></a>**W** A technical task is done: review passed, QA checked the tester note, docs updated when touched — `product-task-flow`
- <a id="titles"></a>**W** Titles: story — «<role> can <action>»; technical task — «<verb> <what>» with a work-area prefix by the organization's rules (slot `org.tracker`); bug — «<what is wrong> when <condition>»; epic — «<area>: <function>» — `product-title`
- <a id="one-story"></a>**E** Story (`task.md`) — one story (INVEST), estimate ≤ `Max size`, research — a separate task in Dependencies, not in Scope (by program) — `product-task-scope`
- <a id="vertical"></a>**E** Decomposition: a task gives the user a result or is marked `tech`/`research`/`refactor` with a reason; research and refactor — separate tasks; size ≤ threshold — `product-decomposition`
- <a id="deps"></a>**E** Dependencies (decomposition, release, roadmap) exist, no cycles; a release — only done and no dependency on unfinished; a roadmap stage not earlier than its dependency — `product-dependency`
- <a id="estimate"></a>**W** Estimate — on the file's scale, the largest — split; the team estimates, the model proposes — `product-estimate`
- <a id="capacity"></a>**W** Must fits capacity; a technical task names the risk it removes (priority — `#priority`) — `product-capacity`
- <a id="owner"></a>**W** A blocker has an owner and a due date, a meeting question — an owner, a meeting task — ready / not ready and what is missing — `product-no-owner`
- <a id="outcome"></a>**W** A goal is an outcome (a change in user behavior or a business number), not a shipped feature; roadmap stages — by outcome — `prd-no-metric`
- <a id="evidence"></a>**W** The problem has evidence (data, interviews, tickets) with numbers; an idea without it — a hypothesis «we believe … will … measured by …» with the cheapest test first — `prd-scope-unclear`
- <a id="rank"></a>**W** Inside one priority — ordered by value against effort with the numbers shown (RICE or value/effort), not by opinion — `prd-priority-inflation`
