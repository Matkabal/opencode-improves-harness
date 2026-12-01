import { mkdir, readFile, rename, writeFile } from "node:fs/promises"
import { dirname, join } from "node:path"

export type Query = { id: string; tool: string; input: unknown; callId: string; status: "inflight" | "pending" | "recorded" | "discarded"; resultFile?: string; error?: string; createdAt: string }
export type Finding = { id: string; finding: string; evidence: string; scope: string; queryId: string; criteria: string[]; createdAt: string; history: { finding: string; evidence: string; scope: string; reason: string; changedAt: string }[] }
export type State = { version: 1; taskId: string; researchId: "RES-01"; status: "active" | "finalized" | "partial" | "blocked"; queries: Query[]; pendingQueryId?: string; findings: Finding[]; criteria: { id: string; text: string; satisfiedBy: string[] }[]; contradictions: string[]; finalization?: { status: "finalized" | "partial" | "blocked"; reason?: string; at: string }; updatedAt: string }

const now = () => new Date().toISOString()

export function newState(taskId: string, criteria: string[] = []): State {
  return { version: 1, taskId, researchId: "RES-01", status: "active", queries: [], findings: [], criteria: criteria.map((text, i) => ({ id: `C-${String(i + 1).padStart(5, "0")}`, text, satisfiedBy: [] })), contradictions: [], updatedAt: now() }
}

export async function load(path: string, taskId: string, criteria: string[] = []): Promise<State> {
  try {
    const state = JSON.parse(await readFile(path, "utf8")) as State
    if (state.version !== 1 || state.taskId !== taskId || state.researchId !== "RES-01") throw new Error("Research state is invalid or belongs to another task.")
    if (state.pendingQueryId) {
      const q = state.queries.find((item) => item.id === state.pendingQueryId)
      if (q?.status === "inflight") q.status = "pending"
    }
    return state
  } catch (error: any) {
    if (error?.code === "ENOENT") return newState(taskId, criteria)
    throw error
  }
}

export async function atomicWrite(path: string, value: string) {
  await mkdir(dirname(path), { recursive: true })
  const temp = `${path}.tmp-${process.pid}-${Date.now()}-${crypto.randomUUID()}`
  await writeFile(temp, value, "utf8")
  await rename(temp, path)
}

export function render(state: State): string {
  const lines = [`# Research handoff: ${state.researchId}`, "", `- Task: ${state.taskId}`, `- State: ${state.status}`, `- Updated: ${state.updatedAt}`, "", "## Findings", ""]
  for (const f of state.findings) lines.push(`### ${f.id}`, "", f.finding, "", `- Evidence: ${f.evidence}`, `- Scope: ${f.scope}`, `- Query: ${f.queryId}`, "")
  if (!state.findings.length) lines.push("No findings recorded.", "")
  lines.push("## Queries", "")
  for (const q of state.queries) lines.push(`- ${q.id}: ${q.status} via ${q.tool}${q.error ? ` — ${q.error}` : ""}`)
  if (state.criteria.length) { lines.push("", "## Criteria", ""); for (const c of state.criteria) lines.push(`- [${c.satisfiedBy.length ? "x" : " "}] ${c.id}: ${c.text}`) }
  if (state.finalization) lines.push("", "## Finalization", "", `- ${state.finalization.status}: ${state.finalization.reason ?? ""}`)
  return `${lines.join("\n").trim()}\n`
}

export async function save(jsonPath: string, markdownPath: string, state: State) {
  state.updatedAt = now()
  await atomicWrite(jsonPath, `${JSON.stringify(state, null, 2)}\n`)
  await atomicWrite(markdownPath, render(state))
}

export const paths = (taskDir: string) => ({ json: join(taskDir, "research", "RES-01.json"), markdown: join(taskDir, "handoffs", "RES-01.md"), sourceDir: join(taskDir, "research", "sources") })
