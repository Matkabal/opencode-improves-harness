import { readFile, writeFile } from "node:fs/promises"

const configPath = process.argv[2]
if (!configPath) throw new Error("Usage: bun scripts/integrate.mjs /path/to/opencode.json")
const config = JSON.parse(await readFile(configPath, "utf8"))
const researcher = config.agents?.researcher
const planner = config.agents?.planner
if (!researcher || !planner) throw new Error("Expected researcher and planner agents were not found.")

const marker = "<!-- RESEARCH-GUARD-BEGIN -->"
if (!researcher.system.includes(marker)) {
  researcher.system += `\n\n${marker}\n# Research Guard\n\nUse research_append immediately after every external retrieval, either to persist a finding or to discard it with a reason. Do not start another retrieval while a result is pending. Use research_edit for corrections, research_status after recovery, and research_finalize before reporting completion. Persisted evidence is authoritative; compaction summaries are not. Interpret evidence yourself.\n<!-- RESEARCH-GUARD-END -->\n`
}
if (!planner.system.includes(marker)) {
  planner.system += `\n\n${marker}\n# Research acceptance\n\nDo not accept RES-01 solely from a textual STATUS line. Require the task's research/RES-01.json and handoffs/RES-01.md, verify that the persisted state is finalized or an explicitly accepted partial/blocked result, and keep semantic evaluation independent.\n<!-- RESEARCH-GUARD-END -->\n`
}
const rules = [
  { action: "*", resource: "*", effect: "deny" },
  { action: "read", resource: "*", effect: "allow" },
  { action: "glob", resource: "*", effect: "allow" },
  { action: "grep", resource: "*", effect: "allow" },
  { action: "websearch", resource: "*", effect: "allow" },
  { action: "webfetch", resource: "*", effect: "allow" },
  { action: "deepwiki_*", resource: "*", effect: "allow" },
  { action: "gitmcp_*", resource: "*", effect: "allow" },
]
if (!researcher.permissions.some((rule) => rule.action === "*" && rule.resource === "*" && rule.effect === "deny")) {
  researcher.permissions = (researcher.permissions ?? []).concat(rules)
}
await writeFile(configPath, `${JSON.stringify(config, null, 2)}\n`, "utf8")
