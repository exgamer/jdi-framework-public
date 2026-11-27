# Using JDI

## 1. Install into a project

Needs `python3` ≥ 3.9 and `git`; the installer checks the rest for the modules you pick (Go, Docker, glab…) and offers to install what is missing.

```bash
git clone https://github.com/exgamer/jdi-framework-public.git ~/jdi-framework
cd ~/jdi-framework
./install.sh --ui ~/my-project      # browser: pick settings, press Install
./install.sh ~/my-project           # terminal: the same steps as questions
```

`--ui` stops by itself a few minutes after you close the tab (never in the middle of an install).

The steps: language → environment (Claude Code / opencode / Codex) → directions → stack → hosting, IDE, organization → models → shared statistics folder. Project files are detected and preselected; a repeated run shows the current setup and changes only what you pick.

What lands in the project:

| Path | What | Commit? |
|---|---|---|
| `.jdi/modules.json`, `.jdi/settings.json`, `.jdi/models.json` | the project's setup | yes — the team shares it |
| `.jdi/framework/` | a copy of the framework parts this project uses | your choice |
| `.claude/skills/jdi*`, `.claude/agents/jdi-*` | the role commands; `jdi-critic` — only with a direction whose chain has a critic, `/jdi-mr` — only with hosting that has MR threads | your choice |
| `.jdi/*.local.json`, `.jdi/.gitignore` | local state, model addresses | no (ignored) |

Open a new session in the project afterwards. In Codex, select `$jdi` to start a task or `$jdi-intro` for the tour. See the [Codex module](modules/codex/README.md).

## 2. First task

```
/jdi-intro                      # 5-minute tour for your goal (changes nothing)
/jdi --step <small task>        # a task, pausing after each role so you see how it works
```

## 3. Commands

| Command | Use it for |
|---|---|
| `/jdi <task or tracker key>` | any task: picks the route itself — short (small change), full chain, document opinion, bug → `/jdi-fix` |
| `/jdi-fix <bug>` | a bug: failing test → cause → fix → review; `--hotfix` — hotfix branch |
| `/jdi-review [--mr <id>]` | review of your changes or of an MR; findings go into the MR as threads after your «yes» to the plan (`--no-post` — the report only) |
| `/jdi-parallel <name> <tasks>` | several tasks at once: a map of stages → each in its own copy (branch or repository) and session, shared decisions, status; merging — yours |
| `/jdi-mr <id or url>` | reviewer comments in your MR: sort, discuss, fix, draft replies (installed with hosting that has MR threads) |
| `/jdi-security audit` | deep security audit of a service |
| `/jdi-audit` | audit of a system of several repositories: run in a workspace folder with `system.yaml` (the first run asks for the repositories); the folder is installed with the direction `audit` — `install.sh --directions audit <workspace>` |
| `/jdi-config` | project rules, own modules, rule overrides, `show` — the current setup |
| `/jdi-intro` | the tour |

Flags of `/jdi`: `--step` (pause after each role), `--short` / `--full` (force the route). Roles can also be called alone (`/jdi-analyst`, `/jdi-architect`, `/jdi-code`, `/jdi-qa`, `/jdi-factcheck`; `/jdi-critic` — with a direction whose chain has a critic) — usually `/jdi` calls them for you.

## 4. Typical requests

```
/jdi add CSV export to the orders report
/jdi PROJ-1234                                   # a tracker key
/jdi refactor the billing module
/jdi migrate the archive module from php to go
/jdi look at docs/spec.md and give your opinion  # one opinion, edits nothing
/jdi-fix the total is wrong when a coupon is applied
/jdi compare three payment providers for us      # with the Research direction installed
```

## 5. During a task

- **Questions** come once, as a numbered list with a recommendation each. Answer briefly: `1 yes, 2 b, rest as recommended`.
- **Artifacts** are in `docs/tasks/<key>/`: requirements, design, plan, test cases, review, report.
- **Project doc** `AGENTS.md` (the agents.md standard: Codex, Cursor, Copilot, opencode and others read it by themselves; Claude Code — through `CLAUDE.md` with `@AGENTS.md`, created for you) — what any AI needs about the project beyond the code: overview, project rules, traps, build and test, structure, glossary, decisions; the first task drafts it, every task keeps it current, it goes into git for the team (`approaches/process/project-doc.md`).
- **Stops**: commit, push, migrations, DB changes, MR writes ask for your "yes" every time.
- **Session restarted or context compacted?** Type `continue` — the task resumes from the recorded step.
- **At the end** — a deviation log: what was disputable in this task; for each row you decide: framework / project rule / leave.

## 6. Update and remove

```bash
cd ~/jdi-framework && git pull
./install.sh --update ~/my-project    # shows what changes; local edits of the copy stop it (--force overwrites);
                                      # ends with new or tightened blocking analyzer rules and the command to count their debt
./install.sh --remove ~/my-project    # removes the copy, roles and hooks; your .jdi settings stay
```

In the browser installer: **Pull fresh version**, then **Update** on each project.

## 7. Your own modules

- One project only: `/jdi-config module new org|stack|direction <name>` — a module in `.jdi/modules/<name>`.
- Your own architecture on a language (e.g. over `php`): `/jdi-config module new stack <name>`, then fill `structure` and `structure.paths`, `structure.new-module` (tree, layer paths, new-module checklist; layers and their contents — `structure.layers`, `structure.layer-contents`), `example` (a model module from your code; `structure.sample` — for the skeleton generator), optionally `conventions`, `checklist`, `lint`. `tools/modules/ready.py` shows what is left, `tools/modules/check.py --project <project>` — the level. Roles then write by your layers and paths, the review flags deviations, the level grows to basic/full (GUIDE.md, «Stack level»).
- Several projects (your company's SDK, conventions): a **module pack** — a repository with `pack.json` and `modules/<name>/`. Connect it once per project:

```bash
./install.sh --pack https://git.example.com/team/jdi-pack.git ~/my-project
```

Its modules appear in the installer lists and are copied into the project; the source is saved in `.jdi/settings.json`, so `--update` fetches it again. A pack built for another framework version is refused with the reason.

## 8. If something goes wrong

| Symptom | Do |
|---|---|
| `JDI needs before installing: python3…` | install what it lists, rerun |
| A tool missing for your stack | `./install.sh --doctor ~/my-project` |
| `stop  local edits in the JDI copy` | the copy is edited in place; move your change into project rules (`/jdi-config rule`) and rerun with `--force` |
| A role stops on a red check | read its output: it names the failing build, test or rule |
| A rule does not fit your project | `/jdi-config rule "<text>"` — a project rule (security rules cannot be weakened) |

More: [INSTALL.md](INSTALL.md) (all options), [GUIDE.md](GUIDE.md) (how it works inside), [TOOLS.md](TOOLS.md) (scripts).
