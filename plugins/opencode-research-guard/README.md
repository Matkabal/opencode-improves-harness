# OpenCode Research Guard

Local OpenCode v2 plugin: a researcher must persist or discard a retrieval before another guarded retrieval is allowed.

## Binding and usage

Before dispatching a research task, Planner writes `.opencode/work/research-active.json` in the project:

```json
{"demand":"TASK-20261127-example","researchId":"RES-02"}
```

The demand must exist. Its `tasks/RES-02.md` must contain `## Acceptance` (or `## Acceptance criteria`) followed by numbered checks, one per line, ending at the next heading or end of file. Missing binding/contract/criteria fail closed. Do not change binding while a child is active. After confirmed child termination and acceptance or recorded partial/blocked outcome, Planner writes `{}` to deactivate. Bind the exact same ID on a continuation. Numbered acceptance checks must describe substantive research evidence only; finalization, identity, artifact existence and absence of pending work are separate structural gates checked at acceptance, never criteria requiring a finding. Contracts with existing state must retain the same acceptance text; resolve intentional scope changes explicitly rather than silently resetting evidence.

Five tools:
- `research_status`: compact progress, pending result, missing criterion IDs. Use at start and recovery.
- `research_append`: finding/evidence/scope and satisfied criterion IDs, or justified discard (`reason`).
- `research_edit`: correction with history; explicitly pass the criterion IDs still satisfied by the revised finding. Omitted IDs invalidate its old coverage.
- `research_finalize`: structural finalization or justified partial/blocked result.
- `research_read`: list stored sources (`{}`), inspect one page (`{"source":"Q-001","page":2}`), or locate a literal term (`{"source":"Q-001","search":"term"}`). `section` is a literal heading/term search; `cursor` continues the search. `view:"original"` pages the exact stored output including its envelope.

The state is `research/<RES-ID>.json`, Markdown is `handoffs/<RES-ID>.md`, and raw outputs are `research/sources/<RES-ID>/Q-*.txt`, relative to the bound demand. JSON is the commit point; files are atomically replaced individually, and a later open repairs Markdown from committed JSON. Tools return summaries rather than full histories. A finalized result reopened by an edit or new retrieval becomes active again.

## Enforcement and limitations

Existing V2 hooks guard `websearch`, `webfetch`, `deepwiki_*`, `gitmcp_*` for researcher. State operations are serialized inside one plugin instance; a live retrieval cannot be recorded/discarded prematurely. A failed/interrupted retrieval can be discarded honestly. After a service interruption, only discard an inflight query once its former execution is confirmed stopped. Do not run concurrent OpenCode instances or Researcher sessions against the same project. Binding is project-level, not authenticated session identity. Planner's single-child protocol must be respected. Other agents' retrievals are unaffected. Researcher permissions must deny shell, normal file editing, Code Mode and unknown retrieval routes. Planner still verifies evidence and semantic correctness; criterion IDs are claims, not proof. Successful guarded tool results are saved before replacing the model-facing result with a bounded preview (6,000 UTF-8 bytes of text, including the header). Source pages are at most 4,400 bytes. Cleaning conservatively unwraps known text envelopes, normalizes line endings and removes NUL; it never deletes arbitrary HTML, code, links or tables. The original stored representation remains available. Headings and literal search are navigation aids, not proof. Direct reads of managed raw sources are prohibited by policy and a native-read path check; this is not an OS sandbox. Error outputs and non-research tools are not covered by the source preview ceiling. The hook must be tested on the installed runtime.

## Installation and tests

Install in `~/.config/opencode/plugins/opencode-research-guard/`. Run `bun test` there. Restart OpenCode when no active sessions remain; verify the actual tools and hooks in a small real integration test. Use a fresh demand for the corrected contract format. Old state and sources are not migrated or deleted. Existing stored sources can be paged with research_read; legacy contracts with circular structural criteria need explicit Planner reconciliation, not fabricated findings or silent state edits.

To remove/roll back, restore the dated configuration and plugin backups, then restart with no active sessions. No new services or dependencies are required.

## V9 progress and compaction
Researcher-only session hooks supply deterministic checkpoint summaries from the persisted JSON, with no summarizer generation for valid bindings. Failed binding/state falls back to native compaction; no fabricated checkpoint. Context hook counts primary model requests without a novel persisted finding-state fingerprint: warning at 6, restrict repeated reads at 9, persist partial/blocked at 12 and remove tools from the next model request. This is a structural heuristic, not semantic judgment or a guaranteed native session interrupt. Planner must still confirm termination. Counters and read history are stored in research/<RES-ID>.progress.json; a new authorized child starts a fresh consecutive count while retaining history. Session binding is project-scoped and assumes the established one-active-child rule. Exact duplicate tool/arguments with stored successful output are blocked; one deliberate refresh can be authorized via research_read(source, refresh_reason). No fuzzy URL equivalence or semantic dedup. Additional findings on recorded sources use research_append(source, finding, evidence, scope, criteria); pending retrieval must be resolved first. research_read(finding, page) pages full finding/evidence/scope; no raw read required. Planner preflights selected contract via research_status before dispatch. Background compaction disabled globally to avoid overlapping local model calls; other agents retain native summaries. No model or inference settings changed. Test actual hooks in OpenCode 2.4.2; tests simulate hook events, not full server.

Exact periodic tool cycles (width 1–4 repeated three times) are detected and included in checkpoint warnings. Successful finalization closes the current child to further tools; a new authorized continuation can reopen under Planner control.

# V10 managed team extension

See global AGENTS.md and updated skills. The existing research tools are preserved. New direct tools: team_control (online Planner), team_status/team_note/team_report (managed non-research children), research_evidence (Researcher). Planner must use direct subagent invocation. The execution ledger is per demand/task, with an active binding and archived attempts. It is not a security sandbox or a semantic proof engine. It observes exposed hooks, fingerprints only declared files, and does not terminate native sessions or resolve background processes automatically. If a dispatch identity cannot be recovered, stop for manual reconciliation. All output captures are bounded and best-effort redacted; avoid secrets in validation commands. No new dependencies. Tests use Bun.
