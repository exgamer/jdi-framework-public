# Checklist of the "business analysis" direction

Marks as in the core checklist: **E** — [ERROR], **W** — [WARNING]. Forms — slot `business.results`, sources — slot `business.sources` on top of core `approaches/process/sources.md`. "By program" — `verify.py` (slot `verify.commands`); the rest — core fact-checker and critic.

- <a id="recount"></a>**E** Calculations are reproduced by the program: totals, shares, growth rates, unit economics (subscription or physical point), scenarios, sensitivity, market sizing gaps match the `verify.py` recount by the columns from `results/README.md` — `business-recount-mismatch`
- <a id="unit-model"></a>**E** The unit economics model fits the business: subscription — LTV/CAC; a physical point (café, kiosk, shop) — capex, fixed and variable costs, break-even, capex payback with ramp-up (`results/unit-economics-point.md`, by program); never a renamed formula of the other model — `business-wrong-model`
- <a id="scenarios"></a>**E** No single-point answer: pessimistic, base, optimistic scenarios and sensitivity of payback to 2–3 key drivers (traffic, check, rent, CAC — by program); the conclusion holds in the pessimistic case or says when it does not — `business-single-point`
- <a id="sizing"></a>**E** Market size: TAM, SAM, SOM each top-down and bottom-up with the formulas, the gap named (by program); "market share" — only of a market total, an "others" row (by program) — `business-share-not-market`
- <a id="positioning"></a>**W** Competitors: positioning — format, price or check, points in the geography, channel (by program: the table); local data not found — "no data" with where searched — `business-thin-competitors`
- <a id="source"></a>**E** Every figure has a source from the task list and a data date (by program: `id` is in the list, URL, date format, not in the future) — `source-missing`
- <a id="fresh"></a>**W** Data is not older than the slot `business.sources` threshold (`#fresh`) or is marked `stale: <reason>` (by program, a `warning:` line) — `source-stale`
- <a id="assumptions"></a>**E** Assumptions — items `[assumption] A<n> …` of the report's section «Unverified and inexact» (`results/README.md#section`), each with the finding it flips and how to check; a table row based on an assumption references its `id`, a `calc` row computed from it — `calc, A<n>`; every `A<n>` is such an item (by program) — `assumption-hidden`
- <a id="conclusions"></a>**E** Each finding follows from the result data and carries a confidence (high, medium, low by `results/README.md`, `#confidence`; presence — by program); the report opens with the answer (go, no-go, conditions; the "Answer:" line — by program) and ends with key risks and what to validate in the field — `conclusion-unsupported`
- <a id="universal"></a>**E** No "universal" claims without a source ("the market always grows", "customers want") — `business-universal-claim`
- <a id="scope"></a>**E** Period and geography are named in the report (by program: lines "Period:", "Geography:") — `business-scope-unnamed`
- <a id="units"></a>**E** Currency and units are named: a "Currency:" line in the report; a numeric column has its unit in the header after a comma or a "unit" column (by program) — `business-unit-missing`
- <a id="interest"></a>**W** Source interest is recorded in the source list; a finding resting only on an interested source has confidence no higher than medium — `source-conflict-of-interest`
- <a id="alternatives"></a>**W** Main findings have alternative explanations of the data named — `alternative-ignored`
- <a id="decision-rule"></a>**E** Go/no-go criteria (payback, margin, share) — set in the requirements before the numbers, not fitted after them — `conclusion-unsupported`
- <a id="risks"></a>**W** Key risks (regulation, entry barriers, competitors' response, supply) — each with likelihood, impact and what reduces it — `result-incomplete`
