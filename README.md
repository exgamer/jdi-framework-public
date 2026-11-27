# JDI — Just Do It

**A framework for AI agents (Claude Code, opencode, Codex) that takes a task from request to a verified result — the way a disciplined team would: software development first, and also analysis, product requirements, documentation, data, research, marketing and legal work.**

You type `/jdi <task>` or `/jdi ABC-123` (a Jira key). JDI studies the project, asks all its questions in one list, writes requirements, design and a plan, does the work in small parallel tasks — code with tests, or documents with fact checks — has the result reviewed by a separate agent that did not write it, fixes, and hands you a report. Everything a script can check is checked by a script.

## Why

AI agents write plausible code fast — and then you spend the day fixing it. JDI targets the usual failures:

| Without JDI | With JDI |
|---|---|
| Questions one by one all day, or none and silent guesses | One question list up front, with options and a recommendation |
| Code "average for the internet", not like your team's | Stack checklists, reference examples, your conventions as modules |
| Invented library APIs | SDK references built from sources: not in the reference — not used |
| The model reviews its own work | Independent review by a fresh agent, up to 3 fix rounds |
| "Looks done" | Build, tests and analyzers must be green before a role may finish |
| Dangerous actions on autopilot | Commit, push, migrations, DB writes and mass reads, writes to Jira — only after your explicit "yes" |
| Secrets and personal data leaking | The agent does not read `.env` and keys; secrets in a change fail the checks and stop the commit (gitleaks + own patterns); personal data from live sources stays out of the context and the artifacts |
| Rules forgotten in long sessions | Each role is a fresh subagent with a small, targeted rule set; the orchestrator is restarted mechanically when its context grows |
| Tokens burned on noise | Long test and build logs come as a summary, repeated reads are refused, the model is picked by task size and cost |
| "Is it getting better?" — unknown | Every task writes a statistics line (working time, tokens, dollars, review rounds, retries); a report compares framework versions |

## How a task runs

```
/jdi <task>  →  requirements → design + plan → test cases → code + tests (parallel) → independent review → fixes → report
```

You are needed to **answer the questions** (permissions the plan needs — commit, DB, external — are items of the same list), **confirm the commit** and **decide which lessons become rules**; a long task may also ask you to restart the session, and a database action on real data waits for your "yes".
Small tasks take a short path; bugs go through `/jdi-fix` (failing test → cause → fix).

Not only code: directions for business analysis, product requirements, documentation, data analysis, research, marketing copy and legal review use their own role chains with fact-checking and an independent critic.

## Quick start

Requires `python3` ≥ 3.9, `git` and [Claude Code](https://claude.ai/code) or [opencode](https://opencode.ai) or [Codex](modules/codex/README.md).

```bash
git clone https://github.com/exgamer/jdi-framework-public.git ~/jdi-framework
cd ~/jdi-framework
./install.sh --ui                 # installer in the browser
# or: ./install.sh ~/my-project   # the same in the terminal
```

Open a new session in your project and run `/jdi-intro` (a tour) or `/jdi <task>`. In Codex, select `$jdi-intro` or `$jdi`.

The installer copies only what your project needs into `<project>/.jdi/framework` — no global install, nothing loaded into other projects.

## What's inside

| | |
|---|---|
| **Stacks** | Go, Go SDK, Laravel and SDK modules on it, FastAPI on Python — in full; PHP and Python without a framework — backend and language rules, no layout or reference example. Web client: Vue (rules and analyzer) and Nuxt (FSD reference example, analyzer, stand). Other languages work at a "no stack module" level: core rules + your project's build and test commands |
| **Directions** | Backend, Frontend (web client practices: layers, data, forms, lists, real time, accessibility, security), Mobile, DevOps (CI/CD, containers, Kubernetes and Helm, releases and rollback, observability, supply chain); Business analysis, Product, Docs, Data, Research, Marketing, Legal, Books; System audit (several repositories, `/jdi-audit`); tools — PDF documents and the base of reports |
| **Runtimes** | Claude Code, opencode, [Codex](modules/codex/README.md) |
| **Models** | Cloud — one model, by task size (sonnet → opus) or a model per role with your own escalation ladder; local (Ollama or any OpenAI-compatible server); hybrid — chosen roles local, the rest in the cloud |
| **Checks** | Go: golangci-lint + custom analyzer; PHP: phpstan, phpat; Python: ruff, mypy strict, import-linter layer contracts (FastAPI); UI tests; line rules; secrets and personal data (gitleaks + own patterns); impact of a diff; plan consistency; dependency freshness at review; fact and number checks for non-code work |
| **Integrations** | Jira (a task by key, API, board snapshots, team reports), GitLab MRs (review findings as threads, replies to reviewer comments), IntelliJ IDEA index (MCP), Playwright (UI autotests; visual check of screens — screenshots and mechanical findings) |

## Extend it

Everything specific is a module (`modules/<name>/module.json`): your organization's conventions, your SDK, a new stack or a new kind of work. Keep company modules in your own repository as a **module pack** and connect it per project: `./install.sh --pack <folder or git URL> <project>` — its modules are copied into the project like built-in ones.

## Documentation

- [USAGE.md](USAGE.md) — how to use: install, first task, commands, scenarios, update
- [INSTALL.md](INSTALL.md) — every install option, requirements, models, IDE
- [GUIDE.md](GUIDE.md) — how it works inside: roles, checks, rule layout, how rules evolve
- [TOOLS.md](TOOLS.md) — every script and its commands

## License

[MIT](LICENSE)
