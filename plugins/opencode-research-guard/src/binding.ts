import { existsSync } from "node:fs"
import { readFile, realpath, stat } from "node:fs/promises"
import { dirname, join, resolve } from "node:path"
import { validResearchId } from "./state.js"
import type { ResearchTarget } from "./core.js"

export function parseCriteria(contract: string): string[] {
  const lines = contract.split(/\r?\n/)
  let fenced = false
  const headings: number[] = []
  const heading = /^\s*(?:[-*]\s+)?`?(?:#{2,6}\s+)?Acceptance(?: criteria)?\s*:?`?\s*$/i
  for (let i=0;i<lines.length;i++) {
    if(/^\s*(```|~~~)/.test(lines[i])){fenced=!fenced;continue}
    if(!fenced && heading.test(lines[i]) && /[#:`]|^\s*[-*]/.test(lines[i])) headings.push(i)
  }
  if(headings.length!==1) throw new Error('Research contract requires exactly one unambiguous "## Acceptance" heading with numbered criteria.')
  const start=headings[0], criteria:string[]=[]
  const bullet=/^\s*[-*]/.test(lines[start])
  for (const line of lines.slice(start+1)) {
    if(/^\s*#{1,6}\s/.test(line)||/^\s*[-*]\s+`?#{1,6}\s/.test(line)||(bullet&&/^\s*[-*]\s+/.test(line)))break
    if(!line.trim())continue
    const item=line.match(/^\s*(\d+)\.\s+(.+?)\s*$/)
    if(!item||Number(item[1])!==criteria.length+1)throw new Error('Research acceptance criteria must be numbered sequentially, one check per line.')
    criteria.push(item[2])
  }
  if (!criteria.length) throw new Error("Research contract has no acceptance criteria.")
  return criteria
}

export async function readBinding(start: string): Promise<ResearchTarget> {
  let current = resolve(start)
  for (;;) {
    const work = join(current, ".opencode", "work")
    if (existsSync(work)) {
      let binding: any
      try { binding = JSON.parse(await readFile(join(work, "research-active.json"), "utf8")) }
      catch { throw new Error("Research Guard requires a valid .opencode/work/research-active.json set by Planner.") }
      if (!binding || typeof binding.demand !== "string" || !/^TASK-[A-Za-z0-9][A-Za-z0-9_-]{0,199}$/.test(binding.demand) || !validResearchId(binding.researchId)) throw new Error("No valid active research binding. Planner must select the exact demand and RES-* task.")
      const taskDir = await realpath(join(work, binding.demand)), workDir = await realpath(work)
      if (taskDir !== join(workDir, binding.demand) || !(await stat(taskDir)).isDirectory()) throw new Error("Research binding is outside the project work directory.")
      const contract = await readFile(join(taskDir, "tasks", `${binding.researchId}.md`), "utf8")
      return { taskDir, researchId: binding.researchId, criteria: parseCriteria(contract) }
    }
    const parent = dirname(current); if (parent === current) break; current = parent
  }
  throw new Error("Research Guard could not locate .opencode/work for this project.")
}
