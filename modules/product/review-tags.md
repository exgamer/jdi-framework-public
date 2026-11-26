# Tag catalog of the "product" direction

| Tag | Level | Essence | Rule source |
|---|---|---|---|
| `prd-no-acceptance` | [ERROR] | Every story has acceptance criteria as a list | `checklist.md`, «acceptance» |
| `prd-bad-priority` | [ERROR] | Story priority — from the list Must, Should, Could, Won't | `checklist.md`, «priority» |
| `prd-duplicate-id` | [ERROR] | Story (`US-<n>`) and goal (`G<n>`) IDs are unique | `checklist.md`, «ids» |
| `prd-no-goal` | [ERROR] | Every story has a goal from the «Goals» section | `checklist.md`, «goal» |
| `prd-incomplete` | [ERROR] | A required PRD section or its line is missing | `checklist.md`, «sections» |
| `prd-no-metric` | [WARNING] | A goal without metric, baseline, target, window or a measuring event; no guardrail | `checklist.md`, «metric» |
| `prd-ux-gap` | [WARNING] | UX states (empty, loading, error, success) or the design link missing | `checklist.md`, «ux» |
| `prd-invented-threshold` | [ERROR] | A threshold not from requirements, answers or spec without `(proposed)` | `checklist.md`, «threshold» |
| `prd-weak-criterion` | [WARNING] | A criterion without a measure or without a negative case | `checklist.md`, «vague», «negative» |
| `prd-scope-unclear` | [WARNING] | Scope or story actor is vague | `checklist.md`, «scope», «story-form» |
| `prd-priority-inflation` | [WARNING] | Must — no more than half of the stories | `checklist.md`, «must-share» |
| `product-task-not-ready` | [ERROR] | A story, technical task, bug report or epic header without a required section of its form | `checklist.md`, «task-ready» |
| `product-story-tech` | [WARNING] | A story holds a technical decision | `checklist.md`, «story-no-tech» |
| `product-task-flow` | [WARNING] | A technical task not ready for a sprint or closed without its done conditions | `checklist.md`, «task-dor», «task-dod» |
| `product-title` | [WARNING] | A title off its pattern | `checklist.md`, «titles» |
| `product-task-scope` | [ERROR] | A story (`task.md`) with several stories, above `Max size`, or with research inside Scope | `checklist.md`, «one-story» |
| `product-decomposition` | [ERROR] | A task without a result, without a `tech` reason, above the threshold, or with research inside | `checklist.md`, «vertical» |
| `product-dependency` | [ERROR] | Dependency missing, a cycle, unfinished in a release, a stage before its dependency | `checklist.md`, «deps» |
| `product-estimate` | [WARNING] | Estimate off the scale or the largest without splitting | `checklist.md`, «estimate» |
| `product-capacity` | [WARNING] | Must above capacity or a technical task without a removed risk | `checklist.md`, «capacity» |
| `product-no-owner` | [WARNING] | A blocker, question or not-ready task without an owner, due date or what is missing | `checklist.md`, «owner» |
