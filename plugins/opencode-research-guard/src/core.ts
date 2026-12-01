import { basename, join } from "node:path"
import { stat } from "node:fs/promises"
import { atomicWrite, load, newState, now, paths, repairMarkdown, save, type State } from "./state.js"

export type ResearchTarget = { taskDir: string; researchId: string; criteria: string[] }
export const PENDING_MESSAGE = "Research result pending. Use research_append to record a finding or justify discarding the previous result before performing another retrieval."
export const INFLIGHT_MESSAGE = "Research retrieval is still running. Wait for its result; do not append, discard or start another retrieval."

// Serialize state operations inside one plugin instance, without holding a lock during network I/O.
export function serialExecutor() {
  let tail: Promise<unknown> = Promise.resolve()
  return function serial<T>(operation: () => Promise<T>): Promise<T> {
    const next = tail.then(operation)
    tail = next.then(() => undefined, () => undefined)
    return next
  }
}

export async function openResearch(target: ResearchTarget) {
  const { taskDir, researchId, criteria } = target
  const taskId = basename(taskDir), p = paths(taskDir, researchId)
  let state = await load(p.json, taskId, researchId, criteria)
  if (!state) {
    // Do not overwrite legacy/manual evidence or an orphaned handoff silently.
    let handoffExists = false
    try { await stat(p.markdown); handoffExists = true } catch (error: any) { if (error?.code !== "ENOENT") throw error }
    if (handoffExists) throw new Error("Research handoff exists without its JSON state. Planner must preserve/reconcile it before initializing research.")
    state = newState(taskId, researchId, criteria); await save(p.json, p.markdown, state)
  }
  else await repairMarkdown(p.markdown, state)
  return { state, p }
}

function reopen(state: State) { state.status = "active"; delete state.finalization }
function nonempty(value: unknown): value is string { return typeof value === "string" && !!value.trim() }
function criterionIds(state: State, ids: string[] = []) {
  if (!Array.isArray(ids) || ids.some((id) => !state.criteria.some((c) => c.id === id))) throw new Error("Unknown criterion ID. Use research_status to inspect the task criteria.")
  return [...new Set(ids)]
}

export async function beginQuery(target: ResearchTarget, tool: string, input: unknown, callId: string) {
  const { state, p } = await openResearch(target)
  if (state.pendingQueryId) throw new Error(PENDING_MESSAGE)
  if (state.queries.some((q) => q.callId === callId)) throw new Error("Duplicate retrieval call ID.")
  reopen(state)
  const id = `Q-${String(state.queries.length + 1).padStart(3, "0")}`
  state.queries.push({ id, tool, input, callId, status: "inflight", createdAt: now() })
  state.pendingQueryId = id
  await save(p.json, p.markdown, state)
  return id
}

export async function completeQuery(target: ResearchTarget, callId: string, result: unknown, error?: string) {
  const { state, p } = await openResearch(target)
  const query = state.queries.find((q) => q.callId === callId && q.id === state.pendingQueryId)
  if (!query || query.status !== "inflight") throw new Error("Research retrieval completion does not match the inflight query.")
  const body = typeof result === "string" ? result : JSON.stringify(result, null, 2)
  if (body !== undefined) {
    const file = `${query.id}.txt`
    await atomicWrite(join(p.sourceDir, file), body)
    query.resultFile = join("research", "sources", target.researchId, file)
  }
  if (error) query.error = error
  query.status = "pending"
  await save(p.json, p.markdown, state)
  return { id: query.id, body }
}

export async function append(target: ResearchTarget, input: { finding?: string; evidence?: string; scope?: string; reason?: string; criteria?: string[]; source?: string }, allowInterruptedDiscard = false) {
  const { state, p } = await openResearch(target)
  if (state.pendingQueryId && input.source && input.source !== state.pendingQueryId) throw new Error(PENDING_MESSAGE)
  const reuse = !state.pendingQueryId && !!input.source
  const query = state.queries.find((q) => q.id === (state.pendingQueryId ?? input.source))
  if (!query) throw new Error("No research result is pending; supply source for an existing recorded source.")
  const discard = nonempty(input.reason) && !nonempty(input.finding)
  if (reuse && (query.status !== "recorded" || discard)) throw new Error("Additional findings require a recorded source and a nonempty finding.")
  if (query.status === "inflight") {
    if (!allowInterruptedDiscard || !discard) throw new Error("No completed result was persisted. After confirmed interruption, discard it with a reason before continuing.")
    query.error = "Interrupted retrieval; no completed result was persisted."
  } else if (query.status !== "pending" && !reuse) throw new Error("Invalid pending research query.")
  reopen(state)
  if (discard) { query.status = "discarded"; query.discardReason = input.reason!.trim() }
  else {
    if (!nonempty(input.finding) || !nonempty(input.evidence) || !nonempty(input.scope)) throw new Error("finding, evidence, and scope are required unless discarding with reason.")
    if (!query.resultFile) throw new Error("No source output was recorded for this retrieval. Discard it with a reason.")
    const criteria = criterionIds(state, input.criteria)
    if (state.findings.some(f=>f.queryId===query.id && f.finding.trim()===input.finding!.trim())) throw new Error("Finding already recorded; use research_edit to correct its evidence or coverage.")
    const id = `F-${String(state.findings.length + 1).padStart(3, "0")}`
    state.findings.push({ id, finding: input.finding.trim(), evidence: input.evidence.trim(), scope: input.scope.trim(), queryId: query.id, criteria, createdAt: now(), history: [] })
    for (const c of state.criteria) if (criteria.includes(c.id)) c.satisfiedBy.push(id)
    query.status = "recorded"
  }
  delete state.pendingQueryId
  await save(p.json, p.markdown, state)
  return state
}

export async function edit(target: ResearchTarget, input: { id: string; finding: string; reason: string; evidence?: string; scope?: string; criteria?: string[] }) {
  const { state, p } = await openResearch(target), finding = state.findings.find((f) => f.id === input.id)
  if (!finding) throw new Error("Finding not found in this task.")
  if (!nonempty(input.finding) || !nonempty(input.reason) || (input.evidence !== undefined && !nonempty(input.evidence)) || (input.scope !== undefined && !nonempty(input.scope))) throw new Error("A finding and correction reason must be nonempty.")
  const criteria = criterionIds(state, input.criteria)
  if(finding.finding===input.finding.trim() && (input.evidence===undefined||finding.evidence===input.evidence.trim()) && (input.scope===undefined||finding.scope===input.scope.trim()) && JSON.stringify([...finding.criteria].sort())===JSON.stringify([...criteria].sort())) throw new Error("No substantive change to finding.")
  reopen(state)
  finding.history.push({ finding: finding.finding, evidence: finding.evidence, scope: finding.scope, criteria: [...finding.criteria], reason: input.reason.trim(), changedAt: now() })
  finding.finding = input.finding.trim()
  if (input.evidence !== undefined) finding.evidence = input.evidence.trim()
  if (input.scope !== undefined) finding.scope = input.scope.trim()
  finding.criteria = criteria
  // Revised conclusions must explicitly re-establish criterion coverage.
  for (const c of state.criteria) { c.satisfiedBy = c.satisfiedBy.filter((id) => id !== finding.id); if (criteria.includes(c.id)) c.satisfiedBy.push(finding.id) }
  await save(p.json, p.markdown, state)
  return state
}

export function summary(state: State, live = false) {
  const q = state.queries.find((item) => item.id === state.pendingQueryId)
  return { task: state.taskId, researchId: state.researchId, state: state.status, pendingQuery: q ? { id: q.id, status: q.status, tool: q.tool, source: q.resultFile, error: q.error, live, interrupted: q.status === "inflight" && !live } : null, outstandingCriteria: state.criteria.filter((c) => !c.satisfiedBy.length).map((c) => ({ id: c.id, text: c.text })), contradictions: state.contradictions, sources: state.queries.slice(-20).map(q=>({id:q.id, status:q.status, stored:!!q.resultFile})), findingCount: state.findings.length, findings: state.findings.slice(-15).map((f) => ({ id: f.id, finding: f.finding.slice(0, 180), criteria: f.criteria })) }
}

export async function finalize(target: ResearchTarget, input: { status?: "finalized" | "partial" | "blocked"; reason?: string }) {
  const { state, p } = await openResearch(target), status = input.status ?? "finalized"
  if (!["finalized", "partial", "blocked"].includes(status)) throw new Error("Invalid finalization status.")
  if (status === "finalized") {
    if (state.pendingQueryId) throw new Error(PENDING_MESSAGE)
    if (!state.findings.length || !state.criteria.length || state.criteria.some((c) => !c.satisfiedBy.length)) throw new Error("Required research criteria remain unresolved.")
    if (state.contradictions.length) throw new Error("Material contradictions remain unresolved.")
  } else if (!nonempty(input.reason)) throw new Error("A reason is required for partial or blocked finalization.")
  state.status = status; state.finalization = { status, reason: input.reason, at: now() }
  await save(p.json, p.markdown, state)
  return state
}
