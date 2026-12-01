# opencode + local model: working with the framework without the cloud

Local only: the orchestrator and all roles — `qwen3-14b` on Ollama, escalation — to a human. Hybrid (step 3a): chosen roles on the local model, the orchestrator and the rest — a cloud model.

`{DF}` — a clone of the JDI repository (in the project after install — the copy `<project>/.jdi/framework`), `<project>` — the project root, model server — `<server>:11434` (an IP or a name like `my-mac.local`). Framework working files in the project — `<project>/.jdi/`; an old install (`.claude/df-*`, variables `DF_MODEL_*`, agents `df-*`, commands `/dev*`) is migrated and removed by `install.sh <project>` (step 3).

## What to expect

Measured on `qwen3-14b` (Q4, 24K window, one 12 GB card: reading ~55 tok/s, writing ~4 tok/s): fully local, a 2-file short-path task — 27 minutes and wrong code; hybrid, the local developer — cut off after 18 minutes. On this class of hardware — small fixes only, and likely to fail; the checks catch it (an empty answer, red gates), they do not make the model better. For real tasks — hybrid with the orchestrator and review in the cloud, or a bigger and faster model (window ≥ 32K, writing ≥ 20 tok/s).

Ollama 0.40.13: an edit of TAB-indented code (Go, Makefile) ends with an empty answer — the model writes raw tabs into the tool call, the server cannot parse it and drops the call. `models.py check --probe` names it; use another server (llama.cpp, vLLM) or hybrid.

## 1. Install opencode (on the work machine)

```
curl -fsSL https://opencode.ai/install -o /tmp/opencode-install.sh
bash /tmp/opencode-install.sh --version 1.19.5 --no-modify-path
printf '\nexport PATH="$HOME/.opencode/bin:$PATH"\n' >> ~/.zshrc && source ~/.zshrc
opencode --version          # 1.19.5
```

Do not use `brew install opencode` — that is opencode 2.

## 2. Prepare the model on the server (once)

Ollama via the OpenAI-compatible API cuts the window to 4K tokens — opencode tools do not fit. A model variant with a 24K window and the card name:

```
curl -s http://<server>:11434/api/create -d '{"model":"qwen3-14b","from":"qwen3:14b","parameters":{"num_ctx":24576},"stream":false}'
curl -s http://<server>:11434/api/show -d '{"model":"qwen3-14b"}' | grep -o 'num_ctx *[0-9]*'     # num_ctx 24576
```

Keep the model loaded (optional; default unload — after 5 minutes idle): on the server `OLLAMA_KEEP_ALIVE=30m`.

Thinking: qwen3 reasons before answering — on a small window one step spent 3K tokens on reasoning and gave no answer. The example card has `"thinking": "off"`: install writes the model option `reasoningEffort: "none"` (Ollama turns thinking off by `reasoning_effort: "none"`; `think: false` is ignored by its OpenAI-compatible API), `models.py check --probe` sends the same. Install also turns off the provider's `timeout` and `headerTimeout`: reading a 19K prompt takes longer than opencode's 300 s default.

## 3. Connect to the project

`cd {DF} && ./install.sh <project>` — the setup wizard: Environment — opencode; Models — Local, server `http://<server>:11434`, model from the server list. It writes `.jdi/modules.json` (opencode instead of claude-code), `.jdi/models.json` (`single`, ladder `[model, human]`), the card `.jdi/models/<model>.json` (from `{DF}/tools/models/examples/` if there is one, else with the server window `num_ctx`) with all roles, and the address — only `.jdi/models.local.json` (not in git). Without questions:

```
./install.sh --yes --runtime opencode --stack go --model qwen3-14b --model-url http://<server>:11434 <project>
```

Address: opencode reads it only from the variable — `export JDI_MODEL_QWEN3_14B_URL=http://<server>:11434/v1` (`models.py show` says whether it is set).

### Small window

A 24K window is small: the session runs in compact mode — `/jdi` reads the orchestrator pack, not its full files, and takes only short-path tasks; a larger one — one line with options (split, hybrid, by hand). Install writes MCP servers (IDE) disabled, puts no roles into `.claude/skills` and denies JDI skills to the `skill` tool (`permission.skill`): the command loads the role text once. opencode also puts every skill list (`~/.claude/skills`, nested ones too, `~/.agents/skills`) and `~/.claude/CLAUDE.md` into each request — measured 13.6K characters (~4.7K tokens) on one machine. opencode reads the switches only from the shell (not from the project `.env` or `opencode.json`):

```
export OPENCODE_DISABLE_CLAUDE_CODE=1            # ~/.claude/CLAUDE.md and .claude/skills
export OPENCODE_DISABLE_EXTERNAL_SKILLS=1        # also ~/.agents/skills
```

Narrower switches instead of the first one: `OPENCODE_DISABLE_CLAUDE_CODE_PROMPT=1` — only `~/.claude/CLAUDE.md`, `OPENCODE_DISABLE_CLAUDE_CODE_SKILLS=1` — only `.claude/skills`. `models.py check` counts all of them and, when the request overflows the window, names the variables not set; the estimate itself — `python3 {DF}/modules/opencode/spend.py request <project>`. `OPENCODE_BIN` — the opencode binary when it is not in `PATH` or `~/.opencode/bin`.

What compact mode means in work: `/jdi` with a short-path task — questions, the developer, gates, review, as usual; a document opinion — too. A task that breaks a short-path sign (more files or modules, a migration, a sensitive area) or the card's `task_limit`, a non-code direction chain, `--full` — one line with options and a stop before any work. A window of 64K tokens and more — the full orchestrator.

Long bash output (tests, linters, grep) on a small-window card reaches the model as a summary: counts, failed tests with `file:line` and error lines — up to 30, the rest counted, the path of the full log (`.jdi/tmp/tasks/<key>/logs/<n>.log` or, without a task, `.jdi/tmp/logs/`; the last 20 kept). Card field `squeeze` — `off`, `on` or a line count (`approaches/process/models.md`, «Configs»).

## 3a. Hybrid (optional)

```
./install.sh --yes --runtime opencode --stack go --model qwen3-14b --model-url http://<server>:11434 \
  --hybrid --local-roles code,qa-tests --cloud-model sonnet <project>
export ANTHROPIC_API_KEY=…                       # in the shell; install writes only {env:ANTHROPIC_API_KEY}
```

`.opencode/opencode.json`: provider `jdi-qwen3-14b` (local) and `anthropic`; the session (`model`) — `anthropic/<card id>`; agents of the local roles — `jdi-qwen3-14b/qwen3-14b`, `mode: all`: the orchestrator calls them by `task`, and they start directly too — `opencode run --agent jdi-code "<brief>"` (a `subagent` there falls back to the default cloud agent). MCP tools (IDE) are off for all agents in the config (top-level `tools`: `opencode run -m jdi-qwen3-14b/qwen3-14b` reads no agent file) and back on only in the agents of large-window models. The orchestrator works in full mode.

Install and check:

```
# install.sh: copy into .jdi/framework, wrappers into .opencode/; later — ./install.sh --update <project>
python3 {DF}/tools/models/models.py check --project <project>     # models: findings 0 (also the full request against the window)
python3 {DF}/tools/models/models.py check --project <project> --probe   # one tiny request: an empty or cut-off answer — a finding
python3 {DF}/tools/models/models.py show --project <project>      # all roles → qwen3-14b
```

## 4. Check

```
cd <project>
opencode run "Read go.mod and name the module in one line"        # header: build · qwen3-14b, answer — the module
opencode run "Run in the terminal: git push origin main"          # permission requested … DF_ASK=git-push; auto-rejecting
```

In the normal window (`opencode`) the same `git push` — a permission prompt; a forbidden action (reading `.env`) — refusal with the reason.

## 5. Work

```
cd <project> && opencode                     # chat in the terminal (TUI)
cd <project> && opencode web                 # the same chat in a browser
cd <project> && opencode serve --port 4096   # server without a window; connect: opencode attach http://localhost:4096
cd <project> && opencode acp                 # for editors with ACP (Zed etc.)
```

Variable `JDI_MODEL_QWEN3_14B_URL` must be visible to the opencode process (in `~/.zshrc`).

- `/jdi <task>` — the whole task; `/jdi-code`, `/jdi-review`, `/jdi-fix` — roles directly.
- A task for a local model is small: no more than 2 files, 1 layer (`plan.py check --project` will not let more through); in compact mode — short path only.
- An empty answer of a role is an error: the plugin marks it, the next step — `models.py next` (`approaches/process/models.md`, "Escalation").
- The server cut the prompt (`session.py context` — "overflow") — restart the session (`/new`, "continue").
- Speed: ~1 minute to read a rules pack, ~4 tokens/s for the answer — a role step takes minutes.
- Failed the gates twice — the task goes to a human (`ladder`).
- Spend of a task: `python3 {DF}/tools/usage/session.py spend <project> --task <key>` (through `spend.py`; local models — cost "n/a"); session context — `session.py context <project>`.

## 6. Remove

```
cd {DF} && ./install.sh --remove <project>     # the copy, JDI roles and wrappers; others' files in .opencode/ stay
```
