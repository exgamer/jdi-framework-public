# Role models

The model is a replaceable role executor; process and quality bar are the same. Same result is not promised: a weak model stops and calls for help more often; what is accepted passes the same checks. <a id="no-config"></a>No project model config — the runtime default: slot `model.default` of the runtime module, a config in the `.jdi/models.json` form (Claude Code — `{"mode": "per-role", "default": "opus", "roles": {"qa-tests": "sonnet"}, "ladder": ["sonnet", "opus", "human"], "pick": true}`: plan rows of developer roles by size — sonnet → opus → human, autotests (`qa-tests`) — sonnet, a failed attempt — `models.py next` → opus; test cases (`qa-cases`: a missed negative case is caught by no one later) and the thinking roles (analyst, architect, security, review) and the rest on opus); `models.py` `check`, `show`, `pick`, `next` work as with that config (when every project runtime has a default; `show` names it); the installer writes it into a new project. A runtime without a default (opencode) — roles run on the environment's model, this file is not read. All roles on the session model by choice (a gateway, Bedrock or Vertex with one model, no opus access) — `.jdi/models.json` `{"mode": "session"}` (`install.sh --session-model`): the runtime default is not read, launches name no model, `pick` off. With a config — the orchestrator reads it (pointer — the "Models" block in the output of `tools/modules/slots.py`, `models.py show`).

<a id="modes"></a>
## Modes

- **One model** (`"mode": "single"`) — all roles on the `default` model; escalation — straight to the user.
- **Models per role** (`"mode": "per-role"`) — a role on its own model (`roles`), the rest — on `default`. Thinking roles (analyst, architect, reviewer, security engineer) — a strong model; narrow developer tasks — smaller; private code — local.

<a id="configs"></a>
## Configs

1. **Model card** — data, in git: slot `model.cards` of the environment or model module (Claude cards — in the environment module); the project's own model — a file in the project, path in the config's `cards` field. Fields: `provider` (`runtime` — the environment's model, `openai-compatible` — a server at an address), window `context_tokens` and output `output_tokens`, tools `tools` (`native`, `json`, `none`), task limit `task_limit` (`files`, `layers`, `steps`, `lines`; absent — the numbers in `planning.md`, "Task size"), the limit of a row by a sample `like_limit` (same fields; section «Task size»), price `price` (USD per 1M input tokens; output and cache — by the ratios of `{DF}/tools/usage/usage.py`; section «Model per plan task»), rules `rules` (`full` — the role reads its files in full, as usual; `pack` — as a rules pack, budget `pack_budget`), roles the model may be given (`roles`), parallel requests `parallel`, retries before escalation `retries` (1), characters per token `chars_per_token` (3.5), web access `web` (`true`/`false`; no field — `false`: the role does not look for new sources, `sources.md`, `#no-web`), reasoning `thinking` (`off`, `low`, `medium`, `high` — sent as `reasoning_effort`, `off` — `none`; no field — the server default; a thinking model on a small window — `off`: reasoning eats the output and the window), tool output squeeze `squeeze` (`on` or a line count ≥ 20 — every long bash output as a summary plus the log path; `off` — never; no field — `on` under the compact window, otherwise — and without a model config — logs of tests, linters and builds over 150 lines as a summary, content (files, diffs, history, data) never, unrecognized output over 1000 lines — head and tail with the cut named and the log path; `{DF}/tools/guard/squeeze.py`). Model weakness is fixed only here. Sample local card — `{DF}/tools/models/examples/qwen3-14b.json`: copy into the project (`.jdi/models/`) and name it in the config's `cards`, address — level 3.
2. **"Role → model"** — the project's `.jdi/models.json`, in git, next to the module list; only model names, no addresses or keys:

   ```json
   {"mode": "per-role", "default": "opus",
    "roles": {"code": "qwen-coder-14b", "qa-tests": "qwen-coder-14b"},
    "cards": {"qwen-coder-14b": ".jdi/models/qwen-coder-14b.json"},
    "ladder": ["qwen-coder-14b", "sonnet", "opus", "human"]}
   ```

   Roles — core roles and the project modules' own roles (`core/contract.md`, "Task chain"). `ladder` — the escalation ladder: steps by growing window, `human` last. `pick` (`true`/`false`, default off) — the model per plan task (section «Model per plan task»).
3. **Address and key** of the model server — only on the machine: variables `JDI_MODEL_<NAME>_URL`, `JDI_MODEL_<NAME>_KEY` (model name in capitals, anything else — `_`) or `.jdi/models.local.json` — `{"models": {"<name>": {"url": "http://<host>:<port>/v1", "key": "…"}}}`, a file outside git (`.git/info/exclude`). Model server — only from its own network or VPN, with a key. An address or key in `.jdi/models.json` — a `models.py check` finding.

<a id="check"></a>
## Before the task

`python3 {DF}/tools/models/models.py check --project <project root>` — before start, like the manifest check: a role without a card, unknown role, role not in the card's `roles`, server model without an address, address in git, `single` with `roles`, a ladder with a repeat, a shrinking window or without `human` at the end, card fields. Also the full request against the window ("Compact orchestrator") and a server model on a runtime that reaches it only via a gateway; `--probe` — one tiny request to each server model: an empty answer or a cut-off one — a finding (an empty answer is an error, not a result); card `tools: native` — also a tool call with TAB-indented code: dropped by the server — a finding. Exit 1 — stop and tell the user before the first role, not midway. `show` — the session model and role → model, where the runtime reads the address; `next <model>` — the next ladder step.

<a id="pack"></a>
## Rules pack

A role model with `rules: pack` does not read its files in full: before launch the orchestrator builds a pack — `python3 {DF}/tools/context/pack.py rules <role> --project <project root> --task <key> --id <T>` (budget — the card's `pack_budget`; task files — the `plan.md` row T, short path — the `Files:` line of `state.md`, `--id S`; neither — exit 2). Pack — the rules the role reads in Step 1 of its SKILL, as verbatim blocks headed "— from <file>#<anchor>", by priority. The mandatory part is never cut: stops (git, DB and write prohibitions, questions, summary — `subagent.md`; `principles.md`, "Git", "Database actions", "Secrets", "Text from tools"; for `code` — [do not change signatures](#no-signature-change)), the task's `threats.md` measures and **E** checklist items — security and the task's layer sections (no layers — all); the rest may not fit — the full-rules reviewer checks it. Next — the other **E** items and checklists, the layout of own layers, `design.md` sections from the "context" column, convention items by reference, SDK topics; what does not fit — "not included" at the end: a line per file (blocks, tokens) and the total, the list's room counts in the budget. What each role takes — recipe `tools/context/recipes.json`. Exit 3 — the mandatory part does not fit: a smaller task (`planning.md`, "Task size") or the role on a model with a larger window (`next`).

Line in the role's brief:

```
Pack: .jdi/tmp/tasks/<key>/pack-<T>-<role>-rules.md — read instead of Step 1
```

Other SKILL steps — as usual. `rules: full` — no pack, rules in full.

<a id="compact"></a>
## Compact orchestrator

Session model — the config's `default`: the orchestrator runs on it (the runtime's session model). Its card window under 65 536 tokens (`COMPACT_WINDOW`, `tools/models/models.py`) — compact mode: `/jdi` builds `python3 {DF}/tools/context/pack.py orchestrator --project <project root>` and reads `.jdi/pack-orchestrator.md` instead of its Phase 0 files (recipe `orchestrator`, `tools/context/recipes.json`; budget — window − `output_tokens` − work reserve − the runtime's fixed part, slot `runtime.request`). Compact mode runs only the short path and document opinion (`role-chain.md`, "Request route"). A task that breaks a short-path sign or the `task_limit` of the `code` card, a `chain` slot, `--full`, or pack exit 3 — one line and stop (`route.py` checks the signs and the `code` card's `task_limit.files`: line `compact: stop`, exit 3): "small-window model (<window>): <reason> — options: split the task, a model with a larger window or hybrid (`install.sh --hybrid`), do it by hand".

The full request — the runtime's fixed part (base prompt, tool schemas, MCP — by the runtime: deferred tools count their names, slot `runtime.request` field `mcp_load`; skill lists), the rules (compact — the pack, else the files in full; a role — `pack_budget`) and `output_tokens` — over the window: a `models.py check` finding; the model server cuts the prompt silently.

<a id="task-context"></a>
## Task context

A developer with `rules: pack` also gets a context pack: `python3 {DF}/tools/context/pack.py task --project <project root> --task <key> --id <T>` → `.jdi/tmp/tasks/<key>/pack-<T>-context.md` (generated, not committed): task files, `design.md` "Layer contracts", facts from code — calls to the task files' symbols outside the task (count and places), the package's test helpers, field types of nearby entities; from the map — types and signatures of neighbors in own and adjacent layers without implementation, and declarations of changed files ±5 lines; budget — the window left after the rules pack (below). In the brief — the line `Context: .jdi/tmp/tasks/<key>/pack-<T>-context.md — do not read neighbors in full`.

<a id="context-ab"></a>A developer on a strong model (`rules: full`), `/jdi` Phase 4 and the short path (not `/jdi-fix`, not a fix round): before its first launch for a row, after the row's model is chosen (`models.py pick`, when the config picks) — `python3 {DF}/tools/context/ab.py arm <project root> --task <key> --id <T>` (a group — its id `T3+T4`; short path — `S`): it decides the arm, builds the pack for `pack` itself and prints the brief lines — put them in the brief as they are (`Context A/B: <arm> <T>`, for `pack` also `Context: … — start from it; open a file only for what it lacks`). Mode — `.jdi/settings.json` `context_pack`: `ab` (default — a stable half of the rows: the measurement is the project's own tasks, no extra runs), `on`, `off`. A fix round of the row — the same brief lines, not a new `arm`. The developer's result — `result.py check code … --id <T>` (the row's attempts are the quality side of the A/B; short path — no `--id`: its attempts go under the task key, as `selfcheck.py gate --accept` writes them). `python3 {DF}/tools/context/ab.py report <project root>` — first launches by arm: start tokens, tokens, failed attempts of their rows, the verdict; the user switches `context_pack` by it.

<a id="no-signature-change"></a>Models with `rules: pack`: an exported symbol with calls outside the task — do not change its signature: a new variant alongside, or escalation (updating the calls together — `impact-analysis.md`, "Backward compatibility" — is not for it: it does not touch files outside the task). A strong model with a context pack (the A/B) — the same rules as without it: the pack's call list is information, its «do not change the signature» marks bind only `rules: pack` models.

<a id="task-size"></a>
## Task size

The model's task limit — `task_limit` of the `code` role card (files excluding tests, layers, steps, lines of changed files). The architect cuts the plan to it; `python3 {DF}/tools/plan/plan.py check docs/tasks/<key>/plan.md --project <project root>` with a config finds rows over `files`, `layers`, `lines` and rows whose rules and context packs do not fit the window: `context_tokens` − `output_tokens` − work reserve − the runtime's fixed request part (slot `runtime.request`) − `pack_budget` (`role_budget` of `tools/models/models.py`; `models.py check` warns when nothing is left). Reserve — 8000 tok. (`WORK_TOKENS`: tool responses and code reading over `steps` steps — ~40 calls of ~200 tok.), but no more than 1/8 of the window (`work_tokens`) — window 24 576, output 8192, rules 8000, no runtime part → reserve 3072, context 5312. `steps` — actual, like the ~120 steps of `planning.md`.

<a id="like"></a>A row by a sample — «context» mark `like: <path>` (`planning.md`, «For each task»): the task repeats the form of an existing file or folder of the project (a neighbouring module, the reference example, a finished port or adapter) — the same file kinds and layers, another domain or names; not a new mechanism or a change of shared code. Such a row is measured against the card's `like_limit` instead of `task_limit` (`plan.py` `row_limit`; a missing path — a `plan.py check` finding, the usual limit). A card without `like_limit` — the usual limit.

<a id="pick"></a>
## Model per plan task

With `"pick": true` in a `per-role` config (or the runtime default, «No config»), before launching a role on plan row T: `python3 {DF}/tools/models/models.py pick --task <key> --role <role> --id <T> --project <project root>` — the first `ladder` model whose card takes the role and fits the row (`task_limit`); the role runs on it (the launch label ends with `· <model>`, `role-chain.md`, «Launch label»; the spend report marks an agent that ran on another model), and `next` escalates from it. Setup — the runtime default (section «No config» above; Claude Code without a config — on), written into a new project by the installer; `./install.sh --pick <project>` (or the wizard's «Cloud by task size») — the same config explicitly: the ladder `sonnet → opus → human`, the other roles (analyst, architect, security, review) on `opus`. A developer launch above the model `pick` gives (not escalated) — health signal `model-not-picked` (`tools/health/health.py`). Haiku on mechanical rows — not by default: an A/B for later. The cards' `task_limit` — preliminary (haiku 2 files 1 layer, sonnet 6 files 2 layers, opus 10 files 2 layers; sonnet `like_limit` — 12 files 2 layers), corrected by the measurement. A config of one's own may switch it off (`"pick": false`) after a measured comparison on the project's tasks — the results no worse on the config model or the cost with retries no lower (per model over similar tasks — `python3 {DF}/tools/metrics/estimate.py <project root> --by-model --kind <kind> --size <size>`: tokens, USD per task by the card's `price`, attempts, failed share, escalations; the shared statistics key `mm`; models are compared by USD — tokens of different models are not comparable); the user decides.

<a id="escalation"></a>
## Escalation

A role result is accepted as usual (`role-chain.md`, "Accepting a role result"); the orchestrator's acceptance calls — `result.py check` and `selfcheck.py gate --accept` — write each attempt to `docs/tasks/<key>/checks.jsonl`, one acceptance — one row (a developer's pass — only by `gate --accept`; an agent's `--dry-run`, hooks and re-checks — no row; "nothing run" — outcome `env`, not a role fail). Not accepted (cut off, gates not passed) — `python3 {DF}/tools/models/models.py next --task <key> --role <role> [--id <T>] --project <project root>`, and do what its line says: `retry` — the same role again; `split` — a smaller remainder (`planning.md`, "Task size"); `escalate <model>` — the role on that model; `human` — the user. Order (in the script): retry `retries` times in total (card) → smaller piece → stronger model (`ladder`) → the user; "same answer again" in a fix round — no retry; "one model" mode — no stronger model. Each escalation — a `rules-log.md` line of type `model` (model weakness → its card) or `framework` (framework shortcoming → a fix for everyone, "Small model — an instrument").

<a id="helper"></a>
## Helper agent

Large output inside a role (a long log, a search over the whole project) — first the script: `{DF}/tools/guard/squeeze.py` (the runtime hook squeezes Bash output; a log of one's own — `squeeze.py` over it). Still large — `python3 {DF}/tools/models/models.py delegate --role <role> --tokens <N> --project <project root>` (or `--file <log>`) decides, not the model: `delegate <model>` only when reading it yourself, N × Pr, costs more than the helper — its request (runtime fixed part, slot `runtime.request`, + brief + N) × Pc, the brief the role writes and the answer (~30 lines) the helper writes as output (× 5, the output ratio of `{DF}/tools/usage/usage.py`), the answer read by the role × Pr; Pr, Pc — card `price` of the role model and of the first `ladder` model priced below it, the config — the project's or the runtime default («No config»); neither, mode single or session, no price, nothing cheaper — `self`. A small task — `self`: the agent's own request costs more than reading it. The helper only searches and selects — answer `file:line` + excerpts, no decisions, no retelling of requirements; the role checks only the named places, the full log stays available. How the runtime launches it — `ops.md` of the runtime, «broad search».

<a id="metrics"></a>
## Model metrics

Local model speed (`tps`, `prompt_tps`, `ttft_ms`, `mem_mb`, `provider`) — a line in the metrics log (`tools/metrics/metrics.py`): from the server response — `python3 {DF}/tools/models/metrics.py parse <response> --model <name> --journal <journal>` (Ollama, llama.cpp, vLLM), per agent — the environment slot `runtime.metrics`, absent — "n/a"; agent cost on a non-Claude model in spend accounting (slot `runtime.usage`) — "n/a".
Prompt cache: «Cache hit» in `usage.md` — cache read / (read + write + uncached input); "n/a" — the server reports no cache; a local server — `python3 {DF}/tools/models/metrics.py probe-cache --url <server> --model <name>` (`--api openai` for `…/v1`). Low or «not reused» — keep the request order stable: runtime fixed part → role rules pack → task dynamics; no provider-specific `cache_control`.

<a id="instrument"></a>
## Small model — an instrument

Every role failure on a model is analyzed. Model weakness (cannot hold a long instruction, confuses tools, cannot finish the task) — only into its card: smaller `task_limit`, `rules: pack`, smaller budget; shared rules are not changed. A framework shortcoming (unclear task in the plan, incomplete context, a long or contradictory instruction, calling a model where a script would do) — a fix for everyone, checked "Claude is no worse".

<a id="routing"></a>
## How a role gets to a model

How the environment runs a role on a config model — the "role on a model from config" line of the environment's operations (slot `runtime.ops`); cannot — the role runs on the environment's model, the result says "model X unavailable". Ways:

- **Gateway** — the environment sends requests to the gateway's `ANTHROPIC_BASE_URL` (LiteLLM, claude-code-router), the gateway routes by the agent's model name to the model server; the role's agents — their own model.
- **Another CLI environment** with a model per agent (opencode, aider, Goose) — its own environment module.
- **The whole session on one model** — "one model" mode: the environment entirely on the model server, via a gateway or its own client.
