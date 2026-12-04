// JDI in opencode: stops before an action, the developer role gate, an empty role or session answer, command resume, the
// post-compaction reminder and long bash output squeezed for a small-window model card (modules/opencode/ops.md).
// Installed as a re-export line in <project>/.opencode/plugins/jdi-guard.js (install.py): opencode calls every export
// of a plugin file, so the project re-exports only DfGuard.
// Before a `task` launch: machine resources (tools/machine/machine.py agent) — a refusal on low disk, a load note appended to the result.
// Stop parsing is shared, core tools/guard/guard.py; here — translating an opencode tool call into its input.
// A plugin or python3 failure does not get in the way: no decision — the action goes on (like a silent Claude Code hook).
// No import of tools/lang/terms.py from JS: the bilingual tokens below mirror its keys (prompt.task, guard.stop).
import { spawnSync } from "node:child_process"
import path from "node:path"
import { fileURLToPath } from "node:url"

export const DF = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "..")
const GUARD = path.join(DF, "tools", "guard", "guard.py")
const SELFCHECK = path.join(DF, "tools", "selfcheck", "selfcheck.py")
const RESUME = path.join(DF, "tools", "resume", "resume.py")
const SQUEEZE = path.join(DF, "tools", "guard", "squeeze.py")
const MODELS = path.join(DF, "tools", "models", "models.py")
const MACHINE = path.join(DF, "tools", "machine", "machine.py")
const SQUEEZE_MIN = 20 // this many lines or fewer — no python3 call (the least card `squeeze` line count, models.py)
export const ASK_MARK = "DF_ASK" // permission.bash "DF_ASK=*": "ask" — set by install.py
const MIN_CHARS = 20 // near-empty answer, as MIN_CHARS of tools/guard/result.py
// terms.py prompt.task: "Task:" / "Задача:" in the role assignment
const TASK_RE = /docs\/tasks\/([A-Za-z0-9._-]+)|(?:Task|Задача):\s*([A-Za-z0-9._-]+)/
// terms.py guard.stop: guard.py reason tag "[stop <id>, <where>]" (Russian "[стоп")
const STOP_TAG = /\[(?:stop|стоп) ([^,\]\s]+)/g
const PATCH_PATHS = /^(?:\*\*\* (?:Add|Update|Delete) File: |\*\*\* Move to: |(?:\+\+\+|---) (?:[ab]\/)?)(.+?)(?:\t.*)?\s*$/gm
const EDIT_MCP = /(^|_)(create_new_file|rename_refactoring|reformat_file|apply_quick_fix)$/
const PATH_KEYS = ["filePath", "file_path", "pathInProject", "path", "files"]
export const DENY_PREFIX = "JDI, stop:"
export const ASK_PREFIX = "JDI, user's \"yes\" needed:"
const COMPACT =
  'JDI: include in the summary verbatim — "Context compacted. If a framework command is running (/jdi, /jdi-fix, /jdi-mr, ' +
  "/jdi-review, /jdi-security, /jdi-parallel, /jdi-audit), the framework rules are now only a retelling: compact mode (.jdi/pack-orchestrator.md " +
  "exists) — first re-read .jdi/pack-orchestrator.md in full, then the restart steps; do not start new agents, wait for " +
  `the running ones, record their results and offer a restart by ${DF}/approaches/process/role-chain.md, «Session restart» ` +
  '(re-read the whole section; in opencode — /new, then \'continue\'). No framework command — do nothing."'

// agent role without the model suffix: jdi-code--qwen3-14b → jdi-code (stops with an agent field — by role name)
export function roleName(agent) {
  return typeof agent === "string" && agent ? agent.replace(/--.+$/, "") : null
}

// opencode tool call → guard.py decide input; null — the tool is not checked by stops; an MCP tool (`idea_*`) — also by name
export function request(tool, args) {
  if (!args || typeof args !== "object") return null
  const t = String(tool || "")
  const own = request1(t, args)
  return MCP_TOOL.test(t) ? { tool: t, ...(own || {}) } : own
}

const MCP_TOOL = /^idea_/ // stops `tool: Tool` (core/modules.md, «Stops file») — by MCP tool name

function request1(t, args) {
  if (t === "bash" || /(^|_)execute_terminal_command$/.test(t))
    return typeof args.command === "string" ? { bash: args.command } : null
  if (/(^|_)execute_sql_query$/.test(t)) return typeof args.queryText === "string" ? { sql: args.queryText } : null
  if (t === "apply_patch" || /(^|_)apply_patch$/.test(t)) {
    const p = args.patchText ?? args.input ?? args.patch
    return typeof p === "string" ? { patch: p } : null
  }
  if (t === "edit" || t === "write" || EDIT_MCP.test(t)) {
    const raw = []
    for (const k of PATH_KEYS) {
      const v = args[k]
      if (typeof v === "string" && v) raw.push(v)
      else if (Array.isArray(v)) raw.push(...v.filter((x) => typeof x === "string" && x))
    }
    if (!raw.length) return null
    // the text the edit writes — for a stop `check` (guard.py «text»): in stdin only, never logged
    const text = [args.newString, args.content].filter((x) => typeof x === "string" && x).join("\n")
    return text ? { edit: raw, text: Object.fromEntries(raw.map((p) => [p, text])) } : { edit: raw }
  }
  return null
}

function python(args, input) {
  const r = spawnSync("python3", args, { input: input ?? "", encoding: "utf8", timeout: 20000 })
  return { code: r.status, out: (r.stdout || "").trim() }
}

export function decide(project, agent, req) {
  try {
    const r = python([GUARD, "decide"], JSON.stringify({ project, agent: roleName(agent), ...req }))
    const v = JSON.parse(r.out || "{}")
    return v && typeof v === "object" ? v : {}
  } catch {
    return {}
  }
}

// stop decision → action: deny — an exception (the call does not run, the model gets the reason); ask for bash — a mark
// as the first command line, which triggers the opencode permission prompt; ask for another tool — the plugin cannot
// open the prompt: an exception asking to ask the user in text
export function apply(tool, args, verdict) {
  if (!verdict || !verdict.decision) return
  if (verdict.decision === "deny") throw new Error(`${DENY_PREFIX} ${verdict.reason}`)
  if (verdict.decision !== "ask") return
  if (tool === "bash" && typeof args.command === "string") {
    if (args.command.startsWith(`${ASK_MARK}=`)) return
    const ids = [...String(verdict.reason).matchAll(STOP_TAG)].map((m) => m[1]).join("+") || "stop"
    args.command = `${ASK_MARK}=${ids} :\n${args.command}`
    return
  }
  throw new Error(
    `${ASK_PREFIX} ${verdict.reason} The plugin cannot open the opencode permission prompt for this tool: ` +
      'ask the user in text; after "yes" the user performs the action.',
  )
}

// role-finish gate: null — let through, else the reason (tools/selfcheck/selfcheck.py gate: which roles are gated — there)
export function gate(project, key, files, agent) {
  const r = python([SELFCHECK, "gate", project, "--task", key, "--files", ...files, ...(agent ? ["--agent", agent] : [])])
  if (r.code === 0) return null
  return r.code === 1 ? r.out || "gate not passed" : null // no python3 or a failure — do not hold
}

// the subagent's final answer from a `task` result: the text inside <task_result>, else the whole output
export function taskAnswer(out) {
  const m = /<task_result>([\s\S]*?)(?:<\/task_result>|$)/.exec(String(out))
  return m ? m[1] : String(out)
}

// empty or near-empty answer of a role agent — an error, not a result (tools/guard/result.py, answer_problem)
export function emptyText(out, child) {
  const n = taskAnswer(out).replace(/\s/g, "").length
  if (n >= MIN_CHARS) return ""
  return (
    `\n\nJDI: EMPTY RESULT — the agent's final answer is ${n ? "near-empty" : "empty"}: an error, not a result. ` +
    `Send it back once with the same task_id (${child || "?"}), then the ladder (approaches/process/role-chain.md, ` +
    "«Accepting a role result»)."
  )
}

// a role result ends with «Not checked: …» (core/principles.md#not-checked); forms — terms.py `result.not-checked`, the last
// TAIL lines — as tools/guard/result.py cut_problem; not the heading or one-line form of the section «Unverified and
// inexact» (`claim.section`) and not a line led by a mark (`claim.*`) — as tools/guard/claims.py is_not_checked
const NOT_CHECKED = /^[\s>*_|#`-]*(?:Not checked|Не проверено)[*_`]*(?:\s*[:—–-]|\s+[^:\n]{0,30}:|\s*$)/iu
const SECTION = "(?:Unverified and inexact|Не проверено и неточно)"
const SECTION_LINE = new RegExp(
  `^\\s*#{1,6}\\s*[*_\`]*${SECTION}[*_\`]*\\s*:?\\s*$|^[\\s>*_|\`-]*${SECTION}[*_\`]*\\s*:`, "iu")
const MARK = /\[(?:unverified|не проверено|не подтверждено|estimate|оценка|assumption|предположение|depends on prod|зависит от прода)\]/iu
const isNotChecked = (l) => NOT_CHECKED.test(l) && !SECTION_LINE.test(l) && !MARK.test(l.slice(0, 40))
const TAIL = 10
export function cutText(out, child) {
  const lines = taskAnswer(out).split("\n").filter((l) => l.trim()).slice(-TAIL)
  if (!lines.length || lines.some(isNotChecked)) return ""
  return (
    "\n\nJDI: RESULT INCOMPLETE — the agent's answer does not end with \"Not checked: <what and the risk>\": cut off or " +
    `incomplete. Send it back once with the same task_id (${child || "?"}) to finish the summary by its template ` +
    "(approaches/process/subagent.md, «Summary to the orchestrator»), then accept as usual (approaches/process/role-chain.md, " +
    "«Accepting a role result»)."
  )
}

// text of the last assistant message of a session (`client.session.messages` data); null — none, or it ended on a tool
// call (not a final answer)
export function lastAnswer(messages) {
  const last = [...(Array.isArray(messages) ? messages : [])].reverse().find((m) => m?.info?.role === "assistant")
  if (!last || (last.parts || []).some((p) => p?.type === "tool")) return null
  return { id: last.info.id, text: (last.parts || []).filter((p) => p?.type === "text").map((p) => p.text || "").join("") }
}

// empty or near-empty final answer of a main session (the orchestrator, or `opencode run --agent`): not a result
export function emptyMainText(project, text) {
  const n = String(text).replace(/\s/g, "").length
  if (n >= MIN_CHARS) return ""
  return (
    `JDI: EMPTY ANSWER — the session's final answer is ${n ? "near-empty" : "empty"}: an error, not a result (the model ` +
    "stopped without text, or the server dropped its tool call). Next step — the escalation ladder: " +
    `\`python3 ${MODELS} next --task <key> --role <role> --project ${project}\` (approaches/process/role-chain.md, ` +
    "«Accepting a role result»); a probe of the model server — `models.py probe`."
  )
}

export function gateText(project, child, key, why) {
  return (
    `\n\nJDI: CHECK GATE NOT PASSED — ${why}. Do not accept the result: send the agent back to work with the same ` +
    `task_id (${child}) with the assignment — run the role's self-check \`python3 ${SELFCHECK} ${project} --task ${key} ` +
    `--base <base>\` (developer — --files <your files>, PHP — also --container, monorepo — --sub; a direction performer — --full), fix the new failures ` +
    "and hand in again; cannot fix — say so in the result (approaches/process/self-check.md). The plugin does not hold a second time."
  )
}

// long bash output → summary + full log (tools/guard/squeeze.py hook: the card gate is there); null — leave as is
export function squeeze(project, agent, command, out, exit) {
  if (typeof out !== "string" || out.split("\n").length <= SQUEEZE_MIN) return null
  try {
    const args = [SQUEEZE, "hook", "--project", project, ...(agent ? ["--agent", agent] : [])]
    const r = python(args, JSON.stringify({ command: String(command || ""), output: out, exit: exit ?? null }))
    const v = JSON.parse(r.out || "{}")
    return typeof v.output === "string" ? v.output : null
  } catch {
    return null
  }
}

// resources before a role launch (tools/machine/machine.py agent): {deny, note}; no python3 or a failure — no decision
export function agentRoom(project) {
  try {
    const r = python([MACHINE, "agent", "--project", project])
    const v = JSON.parse(r.out || "{}")
    return v && typeof v === "object" ? { deny: v.deny || null, note: v.note || null } : {}
  } catch {
    return {}
  }
}

function editedPaths(tool, args, project) {
  const req = request(tool, args)
  if (!req || req.bash || req.sql) return []
  const raw = req.edit || [...String(req.patch).matchAll(PATCH_PATHS)].map((m) => m[1])
  return raw.filter((p) => p && p !== "/dev/null").map((p) => path.resolve(project, p))
}

function resumeContext(project) {
  try {
    const r = python([RESUME, "hook"], JSON.stringify({ cwd: project }))
    const v = JSON.parse(r.out || "{}")
    return v?.hookSpecificOutput?.additionalContext || ""
  } catch {
    return ""
  }
}

export const DfGuard = async ({ directory, worktree, client }) => {
  const project = directory || worktree || process.cwd()
  const marked = new Set() // assistant messages already marked empty
  const agents = new Map() // session → agent (tool.execute.before does not know the agent: taken from chat.message/chat.params)
  const edits = new Map() // session → files edited with edit tools
  const gated = new Set() // subagent sessions already sent back by the gate
  const resumed = new Map() // session → resume context (once per session)
  const notes = new Map() // `task` callID → machine load note, appended to the result in tool.execute.after
  const note = (input) => {
    if (input?.sessionID && input?.agent) agents.set(input.sessionID, input.agent)
  }
  return {
    "chat.message": async (input) => note(input),
    "chat.params": async (input) => note(input),
    "tool.execute.before": async (input, output) => {
      if (input.tool === "task") {
        const room = agentRoom(project)
        if (room.deny) throw new Error(`${DENY_PREFIX} ${room.deny}`)
        if (room.note && input.callID) notes.set(input.callID, room.note)
      }
      const req = request(input.tool, output?.args)
      if (!req) return
      apply(input.tool, output.args, decide(project, agents.get(input.sessionID), req))
    },
    "tool.execute.after": async (input, output) => {
      try {
        const files = editedPaths(input.tool, input.args, project)
        if (files.length) {
          const set = edits.get(input.sessionID) || new Set()
          files.forEach((f) => set.add(f))
          edits.set(input.sessionID, set)
        }
        if (input.tool === "bash" && output && typeof output.output === "string") {
          const short = squeeze(project, agents.get(input.sessionID), input.args?.command, output.output, output.metadata?.exit)
          if (short !== null) output.output = short
          return
        }
        if (input.tool !== "task") return
        const note = notes.get(input.callID)
        notes.delete(input.callID)
        if (!output || typeof output.output !== "string") return
        if (note) output.output += `\n\nJDI: ${note}`
        const a = input.args || {}
        const child = output.metadata?.sessionId
        if (roleName(a.subagent_type || "").startsWith("jdi-") && !a.background) {
          const empty = emptyText(output.output, child)
          if (empty) {
            output.output += empty
            return
          }
          output.output += cutText(output.output, child) // the gate below still runs: both reasons in one result
        }
        const role = roleName(a.subagent_type) || ""
        if (!role.startsWith("jdi-") || a.background || !child || gated.has(child)) return
        const m = TASK_RE.exec(String(a.prompt || "").slice(0, 3000))
        const key = m && (m[1] || m[2])
        const mine = [...(edits.get(child) || [])]
        if (!key || !mine.length) return
        const why = gate(project, key, mine, role)
        if (why) {
          gated.add(child)
          output.output += gateText(project, child, key, why)
        }
      } catch {
        // the gate failed — the orchestrator checks it when accepting the result (role-chain.md, «Accepting a role result»)
      }
    },
    // a main session went idle: its empty final answer gets a visible mark (a subagent's — through its `task` result)
    event: async ({ event }) => {
      if (event?.type !== "session.idle" || !client?.session) return
      const id = event.properties?.sessionID
      try {
        const info = await client.session.get({ path: { id } })
        if (!id || info?.data?.parentID) return
        const last = lastAnswer((await client.session.messages({ path: { id } }))?.data)
        const text = last && !marked.has(last.id) ? emptyMainText(project, last.text) : ""
        if (!text) return
        marked.add(last.id)
        process.exitCode = 1 // `opencode run` — not a success
        console.error(text)
        await client.session.prompt({ path: { id }, body: { noReply: true, parts: [{ type: "text", text }] } })
        await client.tui?.showToast?.({ body: { message: text, variant: "error" } })
      } catch {
        // no client API — nothing to mark; the orchestrator's next call sees the empty turn (spend.py context: empty)
      }
    },
    "experimental.session.compacting": async (_input, output) => {
      if (Array.isArray(output?.context)) output.context.push(COMPACT)
    },
    "experimental.chat.system.transform": async (input, output) => {
      const id = input?.sessionID
      const agent = id && agents.get(id)
      if (!agent || roleName(agent).startsWith("jdi-") || !Array.isArray(output?.system)) return
      if (!resumed.has(id)) resumed.set(id, resumeContext(project))
      const text = resumed.get(id)
      if (text) output.system.push(text)
    },
  }
}
