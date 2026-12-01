---
name: agent-handoff
description: agent handoff
---

# Handoff
Use exact assigned `handoffs/<TASK_ID>.md` (legacy paths only when contract explicitly specifies). Record objective, task IDs, changes/inspected references, evidence, actual verification, limitations, blockers and remaining action. Keep concise; no full logs or source dumps. Update after meaningful progress, preserve accepted evidence. Researcher uses Research Guard exclusively for generated handoff, not file writes. Parent index/orchestration belongs to Planner. Final fields: STATUS, TASK_IDS, ARTIFACT, CHANGED_FILES, VALIDATION, BLOCKERS, PENDING_WORK, BACKGROUND_JOBS. COMPLETED requires all assigned criteria; otherwise PARTIAL/BLOCKED.

V10 managed non-research tasks: the guard owns the generated handoff. Use team_status and team_report with criterion-by-criterion evidence, notes and background state. COMPLETED requires current approved checks, declared outputs, no unresolved background operations, and a separate Planner review. Never overwrite generated handoffs. A partial checkpoint exists even if the child runs out of steps. For research keep research_finalize. Do not treat a tool success or generated handoff as proof of correctness.
