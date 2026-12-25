# Orion reference-project register

Date: 2026-12-14. Purpose: record transferable behavior and implementation patterns without introducing dependency or authority duplication. Distinguish controlling runtime dependencies from selective donors. Evidence is source review unless stated; no donor runtime performance, visual acceptance or security certification is implied.

| Project | Role | Adoption disposition |
|---|---|---|
| Hermes | Runtime/orchestration/native voice/scheduling authority | Installed-version-supported capabilities first; exact-version qualification required |
| iai | Canonical persistent memory authority | Preserve native capture/retrieval/ranking/consolidation and independent lifecycle |
| Obsidian | Durable human-authored knowledge | Preserve vault containment, approvals and recovery architecture |
| S-Pillow/jarvis_ai | Existing selective reference/code donor | Keep accepted patterns; no competing runtime |
| Nanobot | Prior reference for projection/durability/recovery patterns | Historical donor evidence under PRD v2.9; exact source pins must be recovered before reuse |
| JOEL | New behavioral and UX reference | No dependency; adopt only approved capabilities after discovery |

## JOEL source evidence

Repository: https://github.com/joel2312-code/JOEL

Reviewed pin: [cc7437a77e29fadf7c3fc11e896927b1bafe1856](https://github.com/joel2312-code/JOEL/commit/cc7437a77e29fadf7c3fc11e896927b1bafe1856). MIT license (verified LICENSE). Initial review read default branch files; key symbols and feature descriptions rechecked at this exact pin. If code is copied later, preserve required license/copyright notices and pin the exact reused code.

| Pattern | Source | Orion mapping / disposition |
|---|---|---|
| Barge-in; recent microphone buffer; queued speech cancellation; bounded follow-up | [joel.py](https://github.com/joel2312-code/JOEL/blob/cc7437a77e29fadf7c3fc11e896927b1bafe1856/joel.py) | VOICE-EXP; Hermes-native acceptance reference, not donor audio worker |
| Loopback HUD, snapshots, SSE, batched microphone levels | [hud_web.py](https://github.com/joel2312-code/JOEL/blob/cc7437a77e29fadf7c3fc11e896927b1bafe1856/hud_web.py) | HUD-RESILIENCE; preserve already accepted P5-03C; no browser truth or second event bus |
| Browser app mode and miniature reactor | Same HUD file, README | EXP-COMPACT; Orion identity and existing session/control authority |
| Browser demo without microphone/API key | [README.md](https://github.com/joel2312-code/JOEL/blob/cc7437a77e29fadf7c3fc11e896927b1bafe1856/README.md) | EXP-SIM; synthetic isolation, no real endpoints or effects |
| Low-friction launch and reload grace | [run_joel.bat](https://github.com/joel2312-code/JOEL/blob/cc7437a77e29fadf7c3fc11e896927b1bafe1856/run_joel.bat), HUD file | LIFE-UX; no adoption of app-owned shutdown model for shared services |
| Active-window screenshot questions | [features.py](https://github.com/joel2312-code/JOEL/blob/cc7437a77e29fadf7c3fc11e896927b1bafe1856/features.py) | EXP-SCREEN; explicit scope, provider and retention consent; no monitoring |
| Reminders/routines/briefings/context alerts | README, features.py | PROACTIVE-UX; Hermes scheduler only |
| JSON fact store, recent-fact prompt, conversation log | features.py, joel.py | Reject as memory replacement; transparency/diagnostic simplicity only |

## Rejected or constrained patterns

JOEL's custom conversation loop, JSON memory and history, local reminder ownership, separate speech stack and direct app process lifecycle do not replace Orion's accepted architecture. Do not copy URL-token authentication, all-interface experimental phone server, or automatic external screenshot provider fallback. See [SECURITY.md](https://github.com/joel2312-code/JOEL/blob/cc7437a77e29fadf7c3fc11e896927b1bafe1856/SECURITY.md). Local files alone are not proof of encryption or privacy. Source review is not a security audit or live voice/HUD test.

Future additions to this register should record exact source ref, observed pattern, relevant requirement, authority owner, reuse restrictions, evidence level, and disposition. No donor dependency is authorized by registration.
