# OpenCode Research Guard

Local OpenCode v2 plugin that makes the `researcher` persist every external retrieval before another retrieval can run.

## Architecture

`index.ts` registers four direct tools and watches V2 `execute.before` and `execute.after` hooks. The durable source of truth is `research/RES-01.json`; `handoffs/RES-01.md` is regenerated after each valid change. Writes use a temporary file followed by rename.

## Installation

Copy this directory to `~/.config/opencode/plugins/opencode-research-guard/`. OpenCode discovers global plugin directories automatically. Reload OpenCode (`opencode reload`) or restart the client if needed.

## Usage

- `research_append`: record the pending result or discard it with `reason`.
- `research_edit`: revise a finding while retaining its earlier revision.
- `research_status`: return a compact state summary.
- `research_finalize`: structurally close the handoff, or record a justified `partial`/`blocked` state.

State is stored per task under `.opencode/work/TASK-*/research/RES-01.json`; raw retrieval output is kept under `research/sources/` when available.

## Tests

Run `bun test` from this directory. Integration validation uses an isolated `opencode --standalone` session.

## Enforcement and limitations

The guard programmatically blocks further allowlisted retrieval tools (`websearch`, `webfetch`, `deepwiki_*`, and `gitmcp_*`) while a result is pending. The Researcher configuration must deny `shell`, `edit`, and `execute` so arbitrary commands, direct state edits, and Code Mode cannot bypass the guard. It does not assess scientific or technical truth; the Planner retains semantic acceptance. Only a project with exactly one active `TASK-*` directory is supported in this minimal version.

## Removal

Remove `~/.config/opencode/plugins/opencode-research-guard/`, restore the dated OpenCode configuration backup, then reload/restart OpenCode.

## Future evolution

Add explicit task selection only if concurrent task directories become normal. Add safe, tool-specific source preview only if long retrieval output proves to be a practical context problem.
