import { describe, expect, test } from "bun:test"
import { mkdtemp, readFile, rm } from "node:fs/promises"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { beginQuery, completeQuery, append, openResearch, PENDING_MESSAGE } from "../src/core.js"
import { paths } from "../src/state.js"
import { parseCriteria } from "../src/binding.js"
import { bounded, cleanSource, pages, previewResult, readSource, renderSource, RESPONSE_BYTES } from "../src/source.js"
const bytes = (s: string) => Buffer.byteLength(s, "utf8")
const big = "# Introduction\n" + "lorem ipsum 文🙂 ".repeat(9000) + "\n\n## Generation V onward\nCritical multiplier = 1.5.\n| Type | Value |\n| Water | 2 |\n"

describe("bounded source navigation", () => {
  test("structural gates do not become evidence criteria", () => {
    expect(parseCriteria("# Contract\n## Acceptance\n1. Cite the applicable formula.\n## Structural gates\n1. Finalize the handoff.\n2. Verify task identity.")).toEqual(["Cite the applicable formula."])
  })
  test("preserves exact page contents, handles long lines and Unicode", () => {
    for (const source of [big, "🙂".repeat(5000), "a".repeat(157441), "", "short\nline"]) {
      const chunks = pages(source)
      expect(chunks.join("")).toBe(source)
      expect(chunks.every((x) => bytes(x) <= 4400)).toBe(true)
    }
  })
  test("conservative cleanup unwraps text only and preserves code, tables and formula", () => {
    const original = "# Heading\r\n```ts\r\nconst x = '<script>';\r\n```\r\n| A | B |\r\n⌊2×Level/5⌋\u0000"
    const raw = JSON.stringify({ content: [{ type: "text", text: original }], metadata: { large: "a".repeat(10000) } })
    expect(cleanSource(raw)).toBe(original.replace(/\r\n/g, "\n").replace(/\u0000/g, ""))
    const mixed = JSON.stringify({ content: [{type:"text",text:"x"},{type:"file",uri:"file:///tmp/example"}] })
    expect(cleanSource(mixed)).toBe(mixed)
  })
  test("preview and original/clean reads stay bounded; searches locate late text", () => {
    const raw = JSON.stringify({ content: big, metadata: { huge: "z".repeat(100000) } })
    const preview = previewResult(raw, "Q-001")
    expect(Object.keys(preview)).toEqual(["content"])
    expect(bytes(preview.content[0].text) <= RESPONSE_BYTES).toBe(true)
    expect(preview.content[0].text).not.toContain("z".repeat(100))
    const result = renderSource(raw, "Q-001", { search: "Critical multiplier" })
    expect(result).toContain("Critical multiplier = 1.5")
    expect(result).toContain("Page ")
    expect(bytes(result) <= RESPONSE_BYTES).toBe(true)
    expect(renderSource(raw,"Q-001", { section: "Generation V onward" })).toContain("Generation V onward")
    expect(bytes(renderSource(raw,"Q-001", {view:"original",page:1})) <= RESPONSE_BYTES).toBe(true)
    expect(bytes(bounded("🙂".repeat(8000))) <= RESPONSE_BYTES).toBe(true)
    expect(() => renderSource(raw,"Q-001", { page: 999999 })).toThrow("Page must be")
    expect(() => renderSource(raw,"Q-001", { page: 1, search: "x" })).toThrow("Choose one")
  })
  test("search cursor exposes further pages without returning unbounded hits", () => {
    const body = ("match " + "x".repeat(4400) + "\n").repeat(30)
    const first = renderSource(body, "Q-001", { search: "match" })
    expect(first).toContain("cursor=")
    const cursor = Number(first.match(/cursor=(\d+)/)?.[1])
    const second = renderSource(body, "Q-001", { search:"match",cursor })
    expect(second).not.toBe(first)
    expect(bytes(second) <= RESPONSE_BYTES).toBe(true)
  })
  test("retains original source, pages pending and recorded sources, preserves guard and isolation", async () => {
    const dir = await mkdtemp(join(tmpdir(), "guard-source-"))
    const a = { taskDir: dir, researchId: "RES-01", criteria: ["criterion"] }, b = {...a,researchId:"RES-02"}
    try {
      const result = { content: big, metadata: { large: "z".repeat(100000) } }
      await beginQuery(a,"webfetch",{},"call")
      const stored = await completeQuery(a,"call",result)
      expect(stored.id).toBe("Q-001")
      const raw = await readFile(join(paths(dir,"RES-01").sourceDir,"Q-001.txt"),"utf8")
      expect(raw).toBe(JSON.stringify(result,null,2))
      expect(stored.body).toBe(raw)
      expect(await readSource(a,{})).toContain("Q-001")
      expect(await readSource(a,{source:"Q-001",search:"Critical multiplier"})).toContain("1.5")
      expect((await openResearch(a)).state.pendingQueryId).toBe("Q-001")
      await expect(beginQuery(a,"webfetch",{},"second")).rejects.toThrow(PENDING_MESSAGE)
      await expect(readSource(b,{source:"Q-001"})).rejects.toThrow("Source not available")
      await expect(readSource(a,{source:"../Q-001"})).rejects.toThrow("Invalid source ID")
      await append(a,{finding:"critical=1.5",evidence:"Q-001",scope:"Gen IX",criteria:["C-00001"]})
      expect(await readSource(a,{source:"Q-001",search:"Critical multiplier"})).toContain("1.5")
      expect((await openResearch(a)).state.pendingQueryId).toBeUndefined()
    } finally { await rm(dir,{recursive:true,force:true}) }
  })
})
