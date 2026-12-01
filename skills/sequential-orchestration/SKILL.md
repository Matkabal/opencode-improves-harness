---
name: sequential-orchestration
description: Coordinate specialists one at a time using persistent execution state and native completion reports.
---

Online Planner only. Follow the mandatory sequential protocol in the Planner prompt: recover persistent state and counters, dispatch one READY task, persist child sessionID, wait for native final report, verify termination, accept evidence, release dependents. Do not poll, override models, reset counters or dispatch while uncertain. One initial execution plus two continuations per stable task; two corrections per defect within that budget. If blocked, preserve evidence and stop. For research check actual task-specific finalized JSON and generated handoff, then semantic acceptance.

V10: use team_control prepare, native subagent, confirmed native termination, then team_control close. The ledger is authoritative for managed attempts (maximum three). No polling. Each accepted dependency needs managed acceptance; explicit semantic review is mandatory even if all automated checks pass. Clear research-active.json only after closure. Do not dispatch on ambiguous identity. Fresh sessions only; no model override. Manual tasks outside managed orchestration still follow role restrictions.
