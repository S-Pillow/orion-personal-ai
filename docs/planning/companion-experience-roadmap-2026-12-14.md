# Companion experience implementation roadmap — 2026-12-14

Planning direction approved by owner; execution gates remain separate. See [candidate PRD delta](../prd/orion-master-prd-v2.10-companion-experience-delta.md) and [reference register](reference-project-register.md). This roadmap supplements the approved v2.9 PRD and current repository status; it does not overwrite historical acceptance records.

## Current execution order

| Workstream | Status / dependency | Next bounded action |
|---|---|---|
| Memory diagnostic [#85](https://github.com/S-Pillow/orion-personal-ai/pull/85) | ACTIVE, last daemon-only probe stopped/no response | Authenticated daemon readiness then exact documented RPC; no direct-store substitution |
| Startup [#83](https://github.com/S-Pillow/orion-personal-ai/pull/83) | Draft separate candidate | Qualify vendor startup/health contract, no implicit merge/deploy |
| Shared gateway [#84](https://github.com/S-Pillow/orion-personal-ai/pull/84) | Reported source verification passed; draft | Real Windows distinct-key routing, HUD, ambient recall, Orion-owned shared-host manual-off; no promotion until live gates |
| Phase 4 [#16](https://github.com/S-Pillow/orion-personal-ai/pull/16), issue #19 | Existing draft/live voice gate open | Reconcile candidate runtime impact, complete bounded native TTS/barge-in acceptance; VOICE-EXP is a test refinement, not a new speech stack |
| Phase 5 | P5-02 production mutation/restore/delete/cleanup accepted; P5-03C [#52](https://github.com/S-Pillow/orion-personal-ai/pull/52) merged | Preserve closure. HUD-RESILIENCE applies to new surface or demonstrated regression only |
| EXP-SIM | Planned, not started | After stabilization, inspect current fixture/demo capabilities; define isolated synthetic state contract, then implement only missing scope |
| EXP-COMPACT | Planned, not started; depends on accepted presentation contract and simulation/visual exploration | Discover window-host capabilities, explore designs, select explicit UX contract, then narrow implementation and live Windows smoke |
| Phase 6 [#59](https://github.com/S-Pillow/orion-personal-ai/pull/59) | Qualified reminder CRUD/HUD integration open; Hermes owns scheduler | Revalidate current head/dependencies, integrate under existing authorization; P6-06 live delivery/recovery separate |
| PROACTIVE-UX | Deferred workflow candidates; depends on Phase 6 delivery | Capability discovery for timers/focus/routines/briefings/calendar/alerts; opt-in and delivery/privacy rules |
| EXP-SCREEN | Deferred; depends on installed Hermes vision and privacy qualification | Explicit capture/transfer design, no continuous observation, then separately authorized bounded prototype |
| Persistent Goal Mode | Existing deferred requirement | Unchanged; no new autonomous runtime |

These labels are planning keys rather than claims that numbered tickets have been allocated. Preserve independent Phase 4/6 workstream authorization; do not artificially require all new UX work before existing reminder integration. EXP-SIM may be isolated from real services, but is not the current active task. Priority: finish memory/lifecycle diagnosis, resume existing accepted execution paths, then consider new UX. No code work authorized by this document.

## Qualification and completion pattern

For each new unit, first identify installed capability and existing source/test coverage; document the demonstrated gap and authority owner; select minimal implementation only after authorization. Keep source verification, runtime acceptance, and visual acceptance distinct. Use synthetic data for demo and regression fixtures; preserve previously accepted behavior; require evidence of visual quality from rendered inspection, not inference from source tests. Record scope, acceptance criteria, exact source head, outcomes, residual gaps, and rollback where applicable. No merge/deploy or dependency promotion is implied by roadmap entry.

## Reconciliation notes

Approved PRD v2.9 describes an earlier September checkpoint. The repository README also retains stale v0.22.5 pre-install language, but PR #81 was merged and reports production cutover on Nov 1. December evidence observes a newer candidate; reconcile current production/installed alignment separately and do not infer approval. PR #85 remains the canonical current memory diagnostic resume point. No existing P5-03C identifier is reused for demo mode; scheduler ownership is not reopened. Existing acceptance records remain intact.
