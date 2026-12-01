import { describe, expect, test } from "bun:test"
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { append, beginQuery, completeQuery, edit, finalize, openResearch, PENDING_MESSAGE, serialExecutor, summary, type ResearchTarget } from "../src/core.js"
import { parseCriteria, readBinding } from "../src/binding.js"
import { paths } from "../src/state.js"

async function fixture() {
  const root = await mkdtemp(join(tmpdir(), "research-guard-")), work = join(root, ".opencode", "work")
  const dir = join(work, "TASK-test"), a: ResearchTarget = { taskDir: dir, researchId: "RES-01", criteria: ["criterion"] }, b = { ...a, researchId: "RES-02" }
  await mkdir(join(dir, "tasks"), { recursive: true })
  return { root, work, dir, a, b, close: () => rm(root, { recursive: true, force: true }) }
}
const finding = (value: string) => ({ finding: value, evidence: "source", scope: "scope", criteria: ["C-00001"] })
async function record(t: ResearchTarget, id: string, value: string) { await beginQuery(t, "webfetch", {}, id); await completeQuery(t, id, value); await append(t, finding(value)) }

describe("Research Guard", () => {
  test("persists incrementally, edits with history, and revalidates criteria", async () => { const f = await fixture(); try {
    await record(f.a, "a", "first"); await record(f.a, "b", "second")
    await finalize(f.a, {}); await edit(f.a, { id: "F-001", finding: "first revised", reason: "correction" })
    let state = (await openResearch(f.a)).state
    expect(state.findings.length).toBe(2); expect(state.findings[0].history.length).toBe(1); expect(state.status).toBe("active")
    expect(await readFile(paths(f.dir, "RES-01").markdown, "utf8")).toContain("first revised")
    await edit(f.a, { id: "F-002", finding: "second revised", reason: "correction" })
    await expect(finalize(f.a, {})).rejects.toThrow("criteria")
    await edit(f.a, { id: "F-001", finding: "first revised again", reason: "verified", criteria: ["C-00001"] })
    expect((await finalize(f.a, {})).status).toBe("finalized")
  } finally { await f.close() } })
  test("blocks next retrieval and early append, then releases on persistence", async () => { const f = await fixture(); try {
    await beginQuery(f.a, "websearch", {}, "a")
    expect((await openResearch(f.a)).state.queries[0].status).toBe("inflight")
    await expect(append(f.a, finding("premature"))).rejects.toThrow("No completed result")
    await expect(beginQuery(f.a, "webfetch", {}, "b")).rejects.toThrow(PENDING_MESSAGE)
    await completeQuery(f.a, "a", "source one")
    await expect(beginQuery(f.a, "webfetch", {}, "b")).rejects.toThrow(PENDING_MESSAGE)
    await append(f.a, finding("first")); await beginQuery(f.a, "webfetch", {}, "b")
  } finally { await f.close() } })
  test("isolates two research IDs, including raw source files", async () => { const f = await fixture(); try {
    await record(f.a, "a", "source A"); await record(f.b, "b", "source B")
    expect((await openResearch(f.b)).state.researchId).toBe("RES-02")
    expect(await readFile(join(paths(f.dir, "RES-01").sourceDir, "Q-001.txt"), "utf8")).toBe("source A")
    expect(await readFile(join(paths(f.dir, "RES-02").sourceDir, "Q-001.txt"), "utf8")).toBe("source B")
    expect(await readFile(paths(f.dir, "RES-02").markdown, "utf8")).not.toContain("source A")
    await expect(openResearch({ ...f.a, criteria: ["changed"] })).rejects.toThrow("criteria changed")
  } finally { await f.close() } })
  test("serializes simultaneous admissions", async () => { const f = await fixture(); try {
    const serial = serialExecutor()
    const result = await Promise.allSettled([serial(() => beginQuery(f.a, "websearch", {}, "a")), serial(() => beginQuery(f.a, "webfetch", {}, "b"))])
    expect(result.filter((r) => r.status === "fulfilled").length).toBe(1)
    expect((await openResearch(f.a)).state.queries.length).toBe(1)
  } finally { await f.close() } })
  test("handles failed and interrupted retrievals without inventing evidence", async () => { const f = await fixture(); try {
    await beginQuery(f.a, "webfetch", {}, "a"); await completeQuery(f.a, "a", undefined, "HTTP 404")
    await expect(append(f.a, finding("invented"))).rejects.toThrow("No source output")
    await append(f.a, { reason: "unavailable" })
    await beginQuery(f.a, "webfetch", {}, "b")
    expect(summary((await openResearch(f.a)).state).pendingQuery?.interrupted).toBe(true)
    await expect(append(f.a, finding("invented"), true)).rejects.toThrow("No completed result")
    await append(f.a, { reason: "confirmed interrupted" }, true)
    const s = (await openResearch(f.a)).state
    expect(s.queries[0].error).toBe("HTTP 404"); expect(s.queries[0].discardReason).toBe("unavailable")
    await expect(finalize(f.a, {})).rejects.toThrow("criteria")
    expect((await finalize(f.a, { status: "blocked", reason: "source unavailable" })).status).toBe("blocked")
  } finally { await f.close() } })
  test("refuses missing/invalid binding and reads the selected contract with multiple demands", async () => { const f = await fixture(); try {
    await mkdir(join(f.work, "TASK-other")); await expect(readBinding(f.root)).rejects.toThrow("research-active.json")
    await writeFile(join(f.work, "research-active.json"), JSON.stringify({ demand: "../escape", researchId: "RES-02" })); await expect(readBinding(f.root)).rejects.toThrow("No valid active")
    await writeFile(join(f.work, "research-active.json"), JSON.stringify({ demand: "TASK-test", researchId: "RES-02" }))
    await writeFile(join(f.dir, "tasks", "RES-02.md"), "# Research\n## Acceptance\n1. criterion\n## Stop\nStop when done.\n")
    expect((await readBinding(f.root)).researchId).toBe("RES-02")
    expect((await readBinding(f.root)).criteria).toEqual(["criterion"])
    expect(() => parseCriteria("# Empty")).toThrow("Acceptance")
    await writeFile(join(f.work, "research-active.json"), "{}"); await expect(readBinding(f.root)).rejects.toThrow("No valid active")
  } finally { await f.close() } })
  test("repairs Markdown from JSON and never clears pending after Markdown failure", async () => { const f = await fixture(); try {
    await beginQuery(f.a, "webfetch", {}, "a"); await completeQuery(f.a, "a", "source")
    const p = paths(f.dir, "RES-01")
    await rm(p.markdown); await mkdir(p.markdown)
    let failed = false; try { await append(f.a, finding("first")) } catch { failed = true }
    expect(failed).toBe(true); expect(JSON.parse(await readFile(p.json, "utf8")).pendingQueryId).toBe("Q-001")
    await rm(p.markdown, { recursive: true }); expect((await openResearch(f.a)).state.pendingQueryId).toBe("Q-001")
    await append(f.a, finding("first")); await writeFile(p.markdown, "invalid")
    await openResearch(f.a); expect(await readFile(p.markdown, "utf8")).toContain("first")
  } finally { await f.close() } })
  test("rejects unknown criteria and reopens finalized state on new research", async () => { const f = await fixture(); try {
    await beginQuery(f.a, "webfetch", {}, "a"); await completeQuery(f.a, "a", "source")
    await expect(append(f.a, { ...finding("first"), criteria: ["unknown"] })).rejects.toThrow("Unknown criterion")
    await append(f.a, finding("first")); await finalize(f.a, {}); await beginQuery(f.a, "webfetch", {}, "b")
    const s = (await openResearch(f.a)).state; expect(s.status).toBe("active"); expect(s.finalization).toBeUndefined()
  } finally { await f.close() } })
})
