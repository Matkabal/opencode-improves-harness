import { mkdir, readFile, rename, unlink, writeFile } from "node:fs/promises"
import { dirname, join } from "node:path"

export type Query = { id: string; tool: string; input: unknown; callId: string; status: "inflight" | "pending" | "recorded" | "discarded"; resultFile?: string; error?: string; discardReason?: string; createdAt: string }
export type Finding = { id: string; finding: string; evidence: string; scope: string; queryId: string; criteria: string[]; createdAt: string; history: { finding: string; evidence: string; scope: string; criteria?: string[]; reason: string; changedAt: string }[] }
export type State = { version: 1; taskId: string; researchId: string; status: "active" | "finalized" | "partial" | "blocked"; queries: Query[]; pendingQueryId?: string; findings: Finding[]; criteria: { id: string; text: string; satisfiedBy: string[] }[]; contradictions: string[]; finalization?: { status: "finalized" | "partial" | "blocked"; reason?: string; at: string }; updatedAt: string }

export const validResearchId = (id: unknown): id is string => typeof id === "string" && /^RES-[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(id)
export const now = () => new Date().toISOString()

export function newState(taskId: string, researchId: string, criteria: string[]): State {
  if (!validResearchId(researchId)) throw new Error("Invalid research task ID.")
  if (!criteria.length || criteria.some((c) => typeof c !== "string" || !c.trim())) throw new Error("Research contract requires nonempty acceptance criteria.")
  return { version: 1, taskId, researchId, status: "active", queries: [], findings: [], criteria: criteria.map((text, i) => ({ id: `C-${String(i + 1).padStart(5, "0")}`, text, satisfiedBy: [] })), contradictions: [], updatedAt: now() }
}

export async function load(path: string, taskId: string, researchId: string, criteria: string[]): Promise<State | undefined> {
  let raw: string
  try { raw = await readFile(path, "utf8") } catch (error: any) { if (error?.code === "ENOENT") return; throw error }
  const state = JSON.parse(raw) as State
  if (!state || state.version !== 1 || state.taskId !== taskId || state.researchId !== researchId || !["active", "finalized", "partial", "blocked"].includes(state.status) || !Array.isArray(state.queries) || !Array.isArray(state.findings) || !Array.isArray(state.criteria) || !Array.isArray(state.contradictions)) throw new Error("Research state is invalid or belongs to another task.")
  if (!criteria.length || JSON.stringify(state.criteria.map((c) => c.text)) !== JSON.stringify(criteria)) throw new Error("Research acceptance criteria changed or are missing. Planner must resolve the contract before continuing.")
  const unresolved = state.queries.filter((q) => q.status === "inflight" || q.status === "pending")
  if (unresolved.length !== (state.pendingQueryId ? 1 : 0) || (unresolved.length && unresolved[0].id !== state.pendingQueryId)) throw new Error("Inconsistent pending research query.")
  // Never convert a live inflight query into pending during a read.
  return state
}

export async function atomicWrite(path: string, value: string) {
  await mkdir(dirname(path), { recursive: true })
  const temp = `${path}.tmp-${process.pid}-${crypto.randomUUID()}`
  try { await writeFile(temp, value, { encoding: "utf8", mode: 0o600, flag: "wx" }); await rename(temp, path) }
  finally { await unlink(temp).catch((error: any) => { if (error?.code !== "ENOENT") throw error }) }
}

export function render(state: State): string {
  const lines = [`# Research handoff: ${state.researchId}`, "", `- Task: ${state.taskId}`, `- State: ${state.status}`, `- Updated: ${state.updatedAt}`, "", "## Findings", ""]
  for (const f of state.findings) lines.push(`### ${f.id}`, "", f.finding, "", `- Evidence: ${f.evidence}`, `- Scope: ${f.scope}`, `- Query: ${f.queryId}`, `- Criteria: ${f.criteria.join(", ") || "None"}`, "")
  if (!state.findings.length) lines.push("No findings recorded.", "")
  lines.push("## Queries", "")
  for (const q of state.queries) lines.push(`- ${q.id}: ${q.status} via ${q.tool}${q.resultFile ? ` — ${q.resultFile}` : ""}${q.error ? ` — ${q.error}` : ""}${q.discardReason ? ` — Discard: ${q.discardReason}` : ""}`)
  lines.push("", "## Criteria", "")
  for (const c of state.criteria) lines.push(`- [${c.satisfiedBy.length ? "x" : " "}] ${c.id}: ${c.text}`)
  if (state.finalization) lines.push("", "## Finalization", "", `- ${state.finalization.status}: ${state.finalization.reason ?? ""}`)
  return `${lines.join("\n").trim()}\n`
}

export async function repairMarkdown(markdownPath: string, state: State) {
  const expected = render(state)
  let actual: string | undefined
  try { actual = await readFile(markdownPath, "utf8") } catch (error: any) { if (error?.code !== "ENOENT") throw error }
  if (actual !== expected) await atomicWrite(markdownPath, expected)
}

export async function save(jsonPath: string, markdownPath: string, state: State) {
  state.updatedAt = now()
  // JSON is the commit point. If Markdown fails, the previous JSON is unchanged.
  // If JSON fails after Markdown succeeds, the next open repairs Markdown from JSON.
  await atomicWrite(markdownPath, render(state))
  await atomicWrite(jsonPath, `${JSON.stringify(state, null, 2)}\n`)
}

export const paths = (taskDir: string, researchId: string) => {
  if (!validResearchId(researchId)) throw new Error("Invalid research task ID.")
  return { json: join(taskDir, "research", `${researchId}.json`), markdown: join(taskDir, "handoffs", `${researchId}.md`), sourceDir: join(taskDir, "research", "sources", researchId) }
}
