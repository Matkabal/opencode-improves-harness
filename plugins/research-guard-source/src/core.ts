import { mkdir, writeFile } from "node:fs/promises"
import { basename, join } from "node:path"
import { load, paths, save, type State } from "./state.js"

export const PENDING_MESSAGE = "Research result pending. Use research_append to record a finding or justify discarding the previous result before performing another retrieval."

export async function openResearch(taskDir: string, criteria: string[] = []) {
  const taskId = basename(taskDir)
  const p = paths(taskDir)
  return { state: await load(p.json, taskId, criteria), p }
}
export async function beginQuery(taskDir: string, tool: string, input: unknown, callId: string, criteria: string[] = []) {
  const { state, p } = await openResearch(taskDir, criteria)
  if (state.pendingQueryId || state.queries.some((q) => q.status === "inflight")) throw new Error(PENDING_MESSAGE)
  const id = `Q-${String(state.queries.length + 1).padStart(3, "0")}`
  state.queries.push({ id, tool, input, callId, status: "inflight", createdAt: new Date().toISOString() })
  state.pendingQueryId = id
  await save(p.json, p.markdown, state)
  return { state, p, id }
}
export async function completeQuery(taskDir: string, callId: string, result: unknown, error?: string) {
  const { state, p } = await openResearch(taskDir)
  const query = state.queries.find((q) => q.callId === callId)
  if (!query) return
  query.status = "pending"
  if (error) query.error = error
  const body = typeof result === "string" ? result : JSON.stringify(result, null, 2)
  if (body) { await mkdir(p.sourceDir, { recursive: true }); query.resultFile = join("research", "sources", `${query.id}.txt`); await writeFile(join(taskDir, query.resultFile), body, "utf8") }
  await save(p.json, p.markdown, state)
}
export async function append(taskDir: string, input: { finding?: string; evidence?: string; scope?: string; reason?: string; criteria?: string[] }) {
  const { state, p } = await openResearch(taskDir)
  const query = state.queries.find((q) => q.id === state.pendingQueryId)
  if (!query) throw new Error("No research result is pending.")
  if (input.reason && !input.finding) { query.status = "discarded"; query.error = input.reason }
  else {
    if (!input.finding || !input.evidence || !input.scope) throw new Error("finding, evidence, and scope are required unless discarding with reason.")
    const id = `F-${String(state.findings.length + 1).padStart(3, "0")}`
    const criteria = (input.criteria ?? []).filter((id) => state.criteria.some((c) => c.id === id))
    state.findings.push({ id, finding: input.finding, evidence: input.evidence, scope: input.scope, queryId: query.id, criteria, createdAt: new Date().toISOString(), history: [] })
    for (const criterionId of criteria) state.criteria.find((c) => c.id === criterionId)!.satisfiedBy.push(id)
    query.status = "recorded"
  }
  state.pendingQueryId = undefined
  await save(p.json, p.markdown, state)
  return state
}
export async function edit(taskDir: string, input: { id: string; finding: string; reason: string; evidence?: string; scope?: string }) {
  const { state, p } = await openResearch(taskDir); const finding = state.findings.find((f) => f.id === input.id)
  if (!finding) throw new Error("Finding not found in this task.")
  finding.history.push({ finding: finding.finding, evidence: finding.evidence, scope: finding.scope, reason: input.reason, changedAt: new Date().toISOString() })
  finding.finding = input.finding; if (input.evidence) finding.evidence = input.evidence; if (input.scope) finding.scope = input.scope
  await save(p.json, p.markdown, state); return state
}
export function summary(state: State) { return { task: state.taskId, state: state.status, findings: state.findings.map((f) => ({ id: f.id, finding: f.finding.slice(0, 180) })), pendingQuery: state.pendingQueryId, outstandingCriteria: state.criteria.filter((c) => !c.satisfiedBy.length).map((c) => ({ id: c.id, text: c.text })), contradictions: state.contradictions } }
export async function finalize(taskDir: string, input: { status?: "finalized" | "partial" | "blocked"; reason?: string }) {
  const { state, p } = await openResearch(taskDir)
  const target = input.status ?? "finalized"
  if (target === "finalized") {
    if (state.pendingQueryId) throw new Error(PENDING_MESSAGE)
    if (state.criteria.some((c) => !c.satisfiedBy.length)) throw new Error("Required research criteria remain unresolved.")
    if (state.contradictions.length) throw new Error("Material contradictions remain unresolved.")
  }
  if (target !== "finalized" && !input.reason) throw new Error("A reason is required for partial or blocked finalization.")
  state.status = target; state.finalization = { status: target, reason: input.reason, at: new Date().toISOString() }; await save(p.json, p.markdown, state); return state
}
