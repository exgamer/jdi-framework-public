---
name: jdi-mr
description: "JDI MR author: works through reviewer threads of your MR via the hosting module — sorts comments and checks them against the rules, agrees decisions with the user, fixes code, prepares thread replies and rules-log rows. Reviewing an MR yourself — /jdi-review --mr"
install-when: slot host.threads
trigger: /jdi-mr
---

# /jdi-mr

The MR author's side: reviewers left comments — go through each with the user, fix what is accepted, justify what is rejected, bring disputes to the rules. Our own code review — `/jdi-review` (incl. `--mr`).

`{DF}` — `.jdi/framework` in the project root; missing — the framework is not installed in the project: tell the user `install.sh <project>` and stop. `{TASKS}` — `.jdi/tasks` there, the task folders (`core/contract.md#task-folder`).

```
/jdi-mr <id-or-url>            # open reviewer threads
/jdi-mr <id-or-url> --all      # closed ones too
/jdi-mr <id-or-url> --no-post  # do not post thread replies
```

## Step 1 — Context

**Start check** — `{DF}/approaches/process/git.md#start-check`, before anything that gives conclusions.

Read `{DF}/approaches/process/mr-threads.md` — the whole procedure (MR and branch, thread export, prefixes, analysis, document, two discussion stops, execution, result); follow it step by step. Also: the file of slot `org.review` (prefixes, author duties, mapping to framework levels; no slot — `mr-threads.md`, "Prefix"), `{DF}/core/principles.md` ("Gaps and disputes", "Database actions"), `{DF}/core/decisions.md`, `{DF}/core/rules-evolution.md` ("Task deviation log"). The project rules («Project rules» of `AGENTS.md`) take precedence over the framework (except what is not overridable — `core/contract.md`, «Rule override»).

Resume mark — `python3 {DF}/tools/resume/resume.py set jdi-mr <number>` (flags — `--flags "--all --no-post"`; every `resume.py` call — with `--project <project root>`): after a session restart (`runtime.ops`, "restart with resume") "continue" is enough for the user. Resuming: `{TASKS}/<key>/mr-<number>.md` exists — continue from it, do not re-export or rewrite: it holds the user's decisions and statuses; a reply already posted to a thread is not posted again (check against the thread, slot `host.threads`).

IDE check at start and code search during analysis and changes — per `{DF}/approaches/process/code-navigation.md`.

## Step 2 — Stack rules

The stack and "slot X" — the stack slot table (`{DF}/core/contract.md`): from the `/jdi` brief, run directly — `python3 {DF}/tools/modules/slots.py --project <project root>`. To check comments against rules: `{DF}/core/checklist.md`, slot `checklist` and slot `security` («Signs in code») always — a comment may be a security finding in other words; tag catalogs (`{DF}/approaches/process/review-tags.md`, slot `review.tags`) and the security tag catalog (`{DF}/approaches/process/security.md`, "Security tag catalog"); the rest (slots `review.checks`, `conventions`, `style`, `sdk.topics`, slot `patterns`) — grep by the comment's topic, not in full. For changes — as the stack developer: `{DF}/skills/jdi-code/SKILL.md`, Steps "Rules", "What the SDK already has", "Sample", "Code".

## Stops

1. Document `{TASKS}/<key>/mr-<number>.md` with the comment table → discussion with the user: questions and options as text in one list, a recommendation per row; then — only per their decisions.
2. Change plan together with the thread reply texts (per "How to write a reply" of `mr-threads.md`: to the point, 1–3 sentences, no thanks or bureaucratese, no mention of the framework) → discussion → "yes". This "yes" allows posting the replies: rejections and answers to questions — right away, "fixed" with a hash — after the push. The text changed — show it and get a "yes" again.
3. The gate accepts fixes with `--accept`. A [SECURITY] or blocking fix is reviewed as a repeat round. `sync.py` runs before the push question (`mr-threads.md`, Step 6). Commit and push — each on a separate "yes". No Claude signatures or trailers in the commit and thread replies (`{DF}/core/principles.md`, "Git"). Do not resolve threads. Do not edit framework rules: rows go to `rules-log.md`, reviewed at the end of the task (`{DF}/core/rules-evolution.md`, "Review at the end of the task").

## Result

No longer than 15 lines: fixed / rejected / answered / to `/jdi`; replies posted and what remains a draft; tests and linter; rows in `rules-log.md` and a proposal to review them (`{DF}/core/rules-evolution.md`, "Review at the end of the task"); what awaits confirmation. After the result — clear the resume mark: `python3 {DF}/tools/resume/resume.py done jdi-mr <number> --note "<what was done>"`.
