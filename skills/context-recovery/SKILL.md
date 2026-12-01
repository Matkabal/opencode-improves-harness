---
name: context-recovery
description: context recovery
---

Read current task contract and persistent handoff; verify critical facts against artifacts. Researcher first uses research_status; correct disproven findings via research_edit, not summary or direct writes. Planner recovers index/orchestration, active child and attempt counts before any dispatch. Resume unfinished criteria only; never reset counters or treat summaries as verified evidence.

V10: team_status restores current managed state, prior-attempt failures and observations. Registered validation results are bound to declared file fingerprints; rerun checks after affected edits. Treat observations as model claims, observed tool results as evidence. A disproved hypothesis must not be revived without new evidence. Do not reconstruct a prior result from memory.
