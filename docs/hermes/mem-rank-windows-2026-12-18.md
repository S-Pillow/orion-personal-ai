# MEM-RANK investigation on Windows, December 18, 2026

**Two of four natural questions lost their target from the three-hit excerpt when reply instructions were included and six other records discussed similar instructions.** All four retained their targets when those six records were replaced with unrelated material. This is a small, deliberately constructed test. It shows a way relevance can fail before rendering. It cannot estimate production accuracy or identify the cause of a particular personal-store result.

## Evidence boundary

[MEM-RECALL](mem-recall-windows-2026-12-15.md#routed-evidence) established that the COMPANION hook delivered the block produced by iai. The live synthetic marker with instructions was at position 29 of 30 in a native comparison. The bare marker appeared at positions 1, 2, 3 and 37 of 41. Those were sequential observations on a changing store. This experiment uses new records and no private data. It does **not** reproduce the live identifier miss. The identifier stayed first even with instructions here.

In the installed iai-pme 3.3.0 source, `socket_server.py` delegates to `core.dispatch`. The `memory_recall` branch classifies the entire supplied cue and uses a token budget. It does not apply a three-row cap from `limit`. The vendor renderer takes the first three hits before line rendering and limits each surface to 400 characters. The [qualified hook](../../scripts/iai/stage_query_330.py) sends up to 512 characters of the current user message. All fixture cues fit. The probe measures the native result and the vendor block separately, without invoking the hook, gateway, daemon or model for a chat response.

## Results

Numbers are one-based positions among **12 returned hits**. Bold positions fell outside the rendered block. Short adds “Reply only OK.” Full adds the synthetic lookup wording, short instruction and restrictions on quotation, tools and actions from the [probe](../../scripts/iai/probe_mem_rank_windows.py). Reworded changes only “quote” to “share”.

| Synthetic question topic | Overlap alone | Short | Full | Reworded | Neutral alone | Short | Full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Stargazing equipment | 1 | 1 | 3 | 3 | 1 | 1 | 1 |
| Rye bread | 1 | 1 | 3 | 3 | 1 | 1 | 1 |
| Eclipse order | 1 | 3 | **9** | **9** | 1 | 1 | 3 |
| Fruit beside the gate | 1 | 1 | **7** | **7** | 1 | 1 | 1 |

- In the overlap fixture, full wording switched all four questions from `concept` to `verbatim`. The installed `cue_router.py` matches the word “quote” even in a negated instruction. “Share” restored `concept` but left all four full-cue ranks unchanged. The mode switch alone cannot explain these misses.
- The bare identifier, short, full, reworded and combined identifier plus topic with full instructions all ranked first. Instructions alone placed the identifier ninth. The descriptive topic ranked 1, 1 and 2 for plain, short and full. Omitting `limit` for bare and full identifier queries still returned 12 hits with the target first.
- All 27 overlap and 12 neutral measurements reported normal structural results, exact similarity used, no source override and no degraded marker. Token usage was 205 and 198 respectively. The target appeared in the rendered block exactly when it was among the first three. No target was lost to text clipping. The preliminary cold fixture reported `cold-structural-degrade` and is excluded from this table.

## Four new questions with a length control

A third fixture retained the same six competing records and used six new facts. Each expected answer was fixed before running the four new questions. Full, reworded and style suffixes each contain 102 characters. The style request asks for one plain-language sentence in a notebook. Token counts and meaning of the suffixes are not matched.

| Target | Question alone | Full | Reworded | Style |
| --- | ---: | ---: | ---: | ---: |
| Ferry pier | 1 | **7** | **7** | 1 |
| Maple's tablet | 1 | **7** | **7** | 1 |
| Bicycle pump | 1 | **7** | **7** | 1 |
| Choir room | 1 | **6** | **5** | 2 |

All 16 reads used exact similarity with normal structural results, 12 hits, 195 tokens used and no degraded marker. Again the rendered targets matched the first three positions. Full cues used `verbatim`. The other three variants used `concept`. The style and reworded cues thus had equal character counts and the same mode, with opposite visibility outcomes on all four questions. Character count and mode alone are insufficient explanations. This test does not isolate individual embedding dimensions or determine the contribution of each ranking stage.

## Method and replay

The [Windows probe](../../scripts/iai/probe_mem_rank_windows.py) pins SHA-256 digests for the installed dispatcher, cue router, retrieval module and renderer. Use the reviewed local installation and cached BAAI bge-small-en-v1.5 model. Each corpus starts with native capture of 12 synthetic records in a disposable home, stdlib storage and an ephemeral passphrase. The second corpus preserves the six common records and replaces the six instruction-related records. The native runtime graph cache is initialized once on each new fixture after the capture writer closes. Each measured cue runs in a separate process on its own copy of the closed fixture, after the same weather query. This limits carryover from recall reinforcement. The stores have independent timestamps and IDs.

```powershell
$c = Join-Path $env:LOCALAPPDATA 'hermes\profiles\companion'
python -I -B -m unittest discover -s tests/iai -p test_mem_rank.py
python -I -B scripts/iai/probe_mem_rank_windows.py $c overlap
python -I -B scripts/iai/probe_mem_rank_windows.py $c neutral
python -I -B scripts/iai/probe_mem_rank_windows.py $c held_out
```

Six [measurement tests](../../tests/iai/test_mem_rank.py) passed. The selectors were added as controls were introduced. The commands above use the final three-corpus interface. Tests check the original cue and target pairs after that refactor. The probe checks for unexpected IPC and lifecycle files and removes its temporary directory on exit. There is no installed change to roll back. Production memory, ranking, hooks, task configuration and cooldowns were untouched.

## Identifier stress test after #93

[#93](https://github.com/S-Pillow/orion-personal-ai/pull/93) merged at `350958e`. The additional test used two fresh 30-record fixtures with the same 29 competitors. Twenty-four intentionally share the entire instruction suffix across different topics. The target was either the bare identifier or the identifier at the end of a short observatory note. Both fit within the 400-character display limit.

| Target | Bare | Short | Full | Reworded | Style | Topic plus full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Compact | 1 | 1 | 25 | 25 | 1 | 25 |
| Embedded | 1 | 1 | 26 | 26 | 1 | 25 |

Run the same Windows probe with `compact` and `embedded` in place of `held_out`. All 12 reads returned 30 hits with normal structural quality, exact similarity used and no degraded block. The identifier appeared in the rendered block only at rank 1. This reproduces a large identifier rank drop under deliberately strong competition, without reproducing the exact live rank or short-suffix miss. The personal corpus was never inspected for similar records. No basis for tuning or automatically rewriting a request was established.

### Cross-session observation

During a later browser voice check, the transcribed request asked for a different synthetic sentence. The first two model answers in that new session repeated the earlier synthetic answer. A marker from the earlier test appeared in the first turn's appended data, outside any per-turn recall block. Neither added block on the next turn contained it. The earlier answer was already part of that conversation by then. The test harness blocked unexpected text from reaching Edge.

The same local Ollama model returned the requested sentence both alone and with a short synthetic prior answer inside a data fence (temperature zero, thinking disabled, 80-token cap). These simplified calls omitted Hermes history, system prompts, the full memory pack and gateway settings. They cannot attribute the original answer to ranking. Preserve separate measurements of transcript accuracy, context membership and model behavior. The seven focused measurement tests pass including stress-pair invariants.

## Caller boundary and resume point

On the qualified Hermes 1.0.4 workstation, `gateway/platforms/api_server.py` lines 2939–2980 parse the user message separately and pass `system_message` or `instructions` as an **ephemeral system prompt**. The live API test used that privileged channel for fixed test directions. It is unsuitable for automatically moving user-authored text. In `agent/turn_context.py` lines 981–992, `pre_llm_call` receives the original user message and no separate recall cue.

The [HUD chat handler](../../hud/orion_hud_bridge.py#L616-L630) accepts the user's input and the [bridge](../../hud/orion_hud_bridge.py#L671-L677) forwards only that input. No distinct user-level cue exists on this path. Preserve the request, current three-hit block and native retrieval. Do not promote user text or expose a system-prompt field to the browser.

Keep the four new questions as regression examples with both positive and negative controls. Revisit integration if a supported, user-level cue becomes available or a reproducible failure on representative ordinary requests warrants a specific proposal. No dependency promotion or memory repair follows from these results.
