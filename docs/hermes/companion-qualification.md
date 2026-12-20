# COMPANION qualification on Hermes 1.0.4

Baseline [350958e](https://github.com/S-Pillow/orion-personal-ai/commit/350958e) includes #93. PRD v2.9 governs. The companion delta and roadmap in #86 remain proposals. Praxis dev/r02-delivery-reliability at f0ca888 (AIPF 8.11) guided the investigation and separate read-only review. Draft and installed evidence below are distinguished from merged behavior.

## Memory decision

Stop the bounded rank investigation here. Preserve the native policy, corpus and lifecycle. [#94](https://github.com/S-Pillow/orion-personal-ai/pull/94) at 8a9954b extends the earlier stress test. Its matched competing instructions displaced the target to positions 25 and 26. That is evidence about cue competition on a synthetic corpus. It does not establish that a normal conversational miss needs a ranking change.

Run [the Windows probe](../../scripts/iai/probe_conversation_windows.py) with `python -I -B scripts/iai/probe_conversation_windows.py <COMPANION-profile> --model`. It uses the qualified iai 3.3.0 environment and a separate disposable copy of 13 synthetic records per case. It pins the hook and native source, uses offline embeddings, runs the real dispatcher and renderer in process, and substitutes the IPC and CLI boundaries. Each later turn has a neutral warm-up. The optional local qwen3.5-hermes:9b control (digest prefix b7b9afeaf023) receives the hook output appended to a question with a fixed abstention instruction. No tools, real sessions, production memory or daemon operations are required. Inspect reported facts and answers independently of process success.

| Input | Native route and hook output | Direct model observation |
| --- | --- | --- |
| New session, Friday ferry, standard depth as observed in the workstation cache | Session start received only the session ID. The 1,145 characters included Monday's pier and omitted Friday's. | UNKNOWN |
| Same question, minimal depth control | Session start returned no context. | UNKNOWN |
| Friday ferry, Maple's tablet, spare pump, choir location | Each verbatim cue returned its target first within three. Each native block reached hook output. | 4/4 correct, including Friday despite Monday being present |
| Follow-up asking where it leaves on Friday, with Monday conversation history supplied to the model | Friday ranked first and both piers were supplied. Retrieval saw only the follow-up. | Pier seventeen |
| Dentist number absent | No supported number in the fixture | UNKNOWN |
| Monday alone, Friday alone, Monday plus Friday, Monday history plus native Friday output | Controlled model inputs | Abstained on Monday alone and chose Friday on all three supported inputs |

The later-turn fixture passes if all five targets occur within three, survive rendering and receive the correct answers, the absent control abstains and the stale controls do not substitute Monday. This run passed. First-turn query-specific coverage remains open. The hook takes the session-start route before any query-specific lookup. Friday was absent at that boundary. No rank or model failure was demonstrated there. This exercise does not reproduce full Hermes prompt assembly, voice, real cross-session traffic or the original echo.

### Session boundary

In a separate synthetic cache fixture, an explicit foreign session ID excluded the global next-turn pack. A session-specific pack took precedence. **Missing or malformed global ownership metadata allowed prior text through.** Those two observations fail strict isolation. This later-turn path is separate from session start. Its use during the earlier echo is unknown. Track ownership validation with the hook maintainer before claiming isolation. Require missing, malformed and foreign metadata to exclude foreign text while preserving valid owned packs.

Close first-turn coverage only when the approved route demonstrates the requested fact at the first model boundary and a correct answer with a competing prior session. For a later reproducible miss, check the native top three, rendered block, final model input and answer in that order. A native miss warrants retrieval investigation. A lost hit warrants delivery investigation. A wrong answer with sufficient supplied evidence warrants a model or prompt comparison. No new search path, production replay or reindex is indicated by these measurements.

## Voice

Use [#96](https://github.com/S-Pillow/orion-personal-ai/pull/96) for Hermes 1.0.4. Port the useful interruption and stream requirements from #80 while retaining the shared profile route, server-only credentials and current launcher. At aaedf3e the two synthetic Chromium probes, 13 voice tests and 20 session tests passed locally. The source checks on both GitHub runners flagged an exact assertion for the old assistant object shape. Preserve its lazy message creation contract. The existing installed combination still uses 97c1584 with #97. Physical input, playback, cancellation and follow-up understanding remain open under #19. Wake activation stays off.

## DC-02 natural questions

[#64](https://github.com/S-Pillow/orion-personal-ai/pull/64) introduced the explicit action. #68 and #69 added the pre-generation hook and direct source resolution. #70 covers separate maintenance. The COMPANION actions module matched main. The direct injector was absent and had no dedicated Hermes MCP grant. The existing actions grant does not cover it. The October pause in #63 predates these merges.

Run `python -I -B scripts/iai/probe_vault_conversation_windows.py <COMPANION-profile> --model`. The [probe](../../scripts/iai/probe_vault_conversation_windows.py) uses two temporary Markdown notes and native study with the vault-study identifier. It checks one verified record per note, then uses a separate clone and neutral warm-up per question. The registered injector invokes the native dispatcher through a simulated Hermes MCP envelope. It verifies source bytes, SHA-256 and relative name, then checks the fixture vault remained unchanged. The direct local model receives synthetic history and the unmodified hook context. The final questions contain no request for citations. Review the emitted gates and answers separately from execution success.

| Case | Hook observation | Local model |
| --- | --- | --- |
| Orchard meeting | Both notes supplied, Orchard.md first | Copper gate with Orchard.md |
| Same conversation, “And when does it start?” | Only Orchard.md, prior exchange included in cue | Seven on Saturday with Orchard.md |
| Same words in a fresh conversation | Both notes supplied without any previous question | Guessed the harvest and cited Orchard.md |
| Switch to choir | Rehearsal.md first, Orchard.md also supplied | Upstairs library with Rehearsal.md |
| Missing dentist number | Both unrelated notes marked relevant | UNKNOWN |
| Denied MCP control | Unavailable, no sources | No model call |

All 22 DC-02 unit tests passed, including ambiguous and stale source rejection. Three supported answers were correctly attributed. Strict relevance failed on both negative questions. The fresh answer is an unsupported topic assumption. No history leak was observed in the cue. Two notes cannot establish a replacement score threshold.

**Hold live acceptance.** Require an ambiguous new conversation to clarify or abstain, unsupported questions to withhold unrelated evidence, valid follow-ups to retain current provenance, and unavailable access to stay distinct from no match. Confirm those behaviors through the approved Hermes path before closure. The hook attempts recall on ordinary non-mutation turns. Account for overlap with ambient recall, lifecycle and reinforcement before any grant or deployment. Native recall can affect memory even with a read-only vault. No production ingestion, plugin activation or permission change was performed.
