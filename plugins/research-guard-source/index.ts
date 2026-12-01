import { existsSync } from "node:fs"
import { readdir, readFile } from "node:fs/promises"
import { dirname, join, resolve } from "node:path"
import { Plugin } from "@opencode/plugin"
import { append, beginQuery, completeQuery, edit, finalize, openResearch, PENDING_MESSAGE, summary } from "./src/core.js"

const retrieval = (name: string) => name === "websearch" || name === "webfetch" || name.startsWith("deepwiki_") || name.startsWith("gitmcp_")

async function taskDirectory(start: string): Promise<string> {
  let current = resolve(start)
  for (;;) {
    const work = join(current, ".opencode", "work")
    if (existsSync(work)) {
      const tasks = (await readdir(work, { withFileTypes: true })).filter((entry) => entry.isDirectory() && entry.name.startsWith("TASK-"))
      if (tasks.length === 1) return join(work, tasks[0].name)
      throw new Error("Research Guard requires exactly one TASK-* directory in the active project.")
    }
    const parent = dirname(current); if (parent === current) break; current = parent
  }
  throw new Error("Research Guard could not locate .opencode/work/TASK-* for this session.")
}

async function criteria(dir: string): Promise<string[]> {
  try {
    const text = await readFile(join(dir, "tasks", "RES-01.md"), "utf8")
    const section = text.match(/- Acceptance:\s*\n([\s\S]*?)(?=\n- [A-Z][A-Za-z ]+:|$)/)?.[1] ?? ""
    return [...section.matchAll(/^\s*\d+\.\s+(.+)$/gm)].map((m) => m[1].trim())
  } catch { return [] }
}
function deny(message: string): never { throw new Error(message) }
function guardAgent(agent: string, write = true) { if (write && agent !== "researcher") deny("Research Guard mutations are restricted to the researcher agent.") }
function text(value: unknown) { return { content: typeof value === "string" ? value : JSON.stringify(value, null, 2) } }

export default Plugin.define({
  id: "opencode-research-guard",
  async setup(ctx) {
    const lockedTasks = new Set<string>()
    await ctx.tool.transform((editor) => {
      editor.add({ name: "research_append", description: "Persist the pending research result as a finding, or discard it with reason. Required before another retrieval.", input: { type: "object", properties: { finding: { type: "string" }, evidence: { type: "string" }, scope: { type: "string" }, reason: { type: "string" }, criteria: { type: "array", items: { type: "string" } } }, additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => { guardAgent(call.agent); const dir = await taskDirectory(ctx.location.project?.directory ?? ctx.location.directory); const result = await append(dir, input); lockedTasks.delete(dir); return text(result) } })
      editor.add({ name: "research_edit", description: "Correct an existing finding while preserving its prior revision.", input: { type: "object", properties: { id: { type: "string" }, finding: { type: "string" }, reason: { type: "string" }, evidence: { type: "string" }, scope: { type: "string" } }, required: ["id", "finding", "reason"], additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => { guardAgent(call.agent); const dir = await taskDirectory(ctx.location.project?.directory ?? ctx.location.directory); return text(await edit(dir, input)) } })
      editor.add({ name: "research_status", description: "Return a compact persisted research progress summary.", input: { type: "object", properties: {}, additionalProperties: false }, options: { codemode: false }, execute: async (_input: any, call) => { if (call.agent !== "researcher" && call.agent !== "planner") deny("Research status is limited to researcher and planner."); const dir = await taskDirectory(ctx.location.project?.directory ?? ctx.location.directory); const state = await openResearch(dir, await criteria(dir)); return text(summary(state.state)) } })
      editor.add({ name: "research_finalize", description: "Structurally validate and finalize, partially close, or block this persisted research handoff.", input: { type: "object", properties: { status: { type: "string", enum: ["finalized", "partial", "blocked"] }, reason: { type: "string" } }, additionalProperties: false }, options: { codemode: false }, execute: async (input: any, call) => { guardAgent(call.agent); const dir = await taskDirectory(ctx.location.project?.directory ?? ctx.location.directory); return text(summary(await finalize(dir, input))) } })
    })
    await ctx.tool.hook("execute.before", async (event) => {
      if (event.agent !== "researcher" || !retrieval(event.tool)) return
      const dir = await taskDirectory(ctx.location.project?.directory ?? ctx.location.directory)
      if (lockedTasks.has(dir)) deny(PENDING_MESSAGE)
      lockedTasks.add(dir)
      try { await beginQuery(dir, event.tool, event.input, event.id, await criteria(dir)) }
      catch (error: any) { lockedTasks.delete(dir); deny(error?.message === PENDING_MESSAGE ? PENDING_MESSAGE : error?.message ?? "Research Guard failed to create persistent query state.") }
    })
    await ctx.tool.hook("execute.after", async (event) => {
      if (event.agent !== "researcher" || !retrieval(event.tool)) return
      const dir = await taskDirectory(ctx.location.project?.directory ?? ctx.location.directory)
      if (event.status === "completed") await completeQuery(dir, event.id, event.result)
      else await completeQuery(dir, event.id, undefined, event.error.message)
    })
  },
})
