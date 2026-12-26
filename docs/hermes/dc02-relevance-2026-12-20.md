# DC-02 note relevance, 2026-12-20

Addresses the two open DC-02 findings in `docs/hermes/companion-qualification.md` (#98): a vague question in a fresh conversation pulled notes for a guessed topic, and an unsupported question received unrelated notes.

## Measurement

`scripts/iai/measure_vault_relevance.py` studies fixture notes into a disposable native iai 3.3.0 store (vault-study session, bge-small-en-v1.5, offline) and runs the injector's `pre_llm_call` hook on each question. The five pinned iai files match the Windows COMPANION pins byte for byte after line-ending normalization. Fixtures: `scripts/iai/vault_relevance_fixtures.json`.

Near misses (topic present, fact absent) pass only with no note or the named on-topic note.

- **design**: 30 notes, 45 questions (direct, paraphrased, unsupported, near miss, fresh vague, follow-up). Used to choose the rules.
- **held_out**: 20 different notes, 32 questions, written after the rules were fixed and not tuned afterwards.

| Set | Injector | Exact | Extra notes | Notes when none due | Missed |
|---|---|---|---|---|---|
| design | 0.2.0 (main) | 0 | 30 | 14 | 1 |
| design | 0.3.0 | 43 | 0 | 2 | 0 |
| held_out | 0.2.0 (main) | 0 | 23 | 9 | 0 |
| held_out | 0.3.0 | 31 | 1 | 0 | 0 |

The original two-note probe cases on 0.3.0: first, follow-up, and switch each get only the correct note; the fresh vague question gets `needs_context` and no search; the dentist question gets `no_relevant`.

## Findings that shaped the change

- 0.2.0 attached three notes to almost every question. The correct note led (0.79 to 1.10), unrelated notes followed at 0.50 to 0.82.
- Unsupported questions topped out at 0.68 to 0.82 and fresh vague questions at 0.64 to 0.77, overlapping the weakest correct matches. No single score threshold separates them.
- Near misses (topic present, fact absent) score like real matches. Supplying that single on-topic note is correct; saying the note does not cover the fact is the model's job.
- "What about the book club, where do we meet?" after a choir question returned the choir note: follow-up wording added history that outranked the new topic.

## Change (injector 0.3.0)

1. **Unresolved references.** Without history, a message is not searched when it has a pronoun-like reference (it, that, this, one, again…) and at most one content word, or a continuation marker (and…, what about…, remind me…, other) and no content word. "What about the fence?" names its topic and is searched. The hook returns `status="needs_context"`, telling the model to ask which topic is meant if the user is asking about notes or a past decision, and otherwise to answer normally.
2. **History only when needed.** History is added to the search cue only when the message has at most one content word. Self-contained messages are searched alone.
3. **Single-topic evidence.** Sources more than `SOURCE_SCORE_MARGIN` (0.06) below the best eligible score are dropped. The smallest observed lead of a correct note was 0.074.
4. **Word support for weaker matches.** Below `STRONG_RECALL_SCORE` (0.85), a source is supplied only if it shares a content word (stopwords removed, simple suffix stemming) with the user's message or, for follow-ups, the prior messages. The search wrapper and role labels do not count. Words match only when identical or when one text contains a regular -s/-es/-ies/-ed/-ing inflection, generated forward, of a real word of four or more letters in the other; no guessed stem is ever compared.

`MIN_RECALL_SCORE` (0.50), source resolution, wrappers and statuses are unchanged.

## Known limits

- Word matching covers regular inflections of bases with four or more letters (leave/leaves, stop/stopped, battery/batteries, bake/baking). Shorter bases (run/running, use/used, pie/pies) and irregular forms (tooth/teeth, buy/bought) do not match; the trade favours never pairing unrelated words (new/news, car/care). A real word that is literally another word plus a suffix still pairs with it (morn/morning); the common case, even/evening, is removed by making even a stopword.
- Two inflections of the same word without the base itself do not pair (baking/baked).
- The y-to-ies rule does not check for a preceding vowel, so alley pairs with allies.
- Word overlap cannot tell senses apart: "bank password" matched a food bank note, "medications I'm allergic to" matched the dog's allergy note. The model receives one weak note and must say it does not answer.
- A close runner-up sharing a word is still supplied (held-out `h_boat`).
- A paraphrase sharing no word with its note and scoring below 0.85 would be withheld. None occurred in either set.
- Synthetic notes are short single-topic files. Long multi-topic notes, a real vault and the local model's answers remain unmeasured.

## Before live acceptance

Run `probe_vault_conversation_windows.py --model` (#98) with injector 0.3.0 on Windows and check the model answers, then run this measurement against a copy of the real vault questions you care about. The plugin is still not deployed and still lacks a dedicated Hermes MCP grant.

## 0.4.0 (2026-12-24): parked iai and the vault root

- **Memory asleep.** When iai's daemon is unreachable, its MCP wrapper answers `memory_recall` from `iai-mcp bank-recall` (`_source: "bank-fallback"`, hits without `session_id`). The injector used to report `no_scored_vault_hits` ("no matching notes") for every question while iai hibernated. It now reports `status="asleep"` and tells the model to say memory is waking, not that the notes lack the answer.
- **Supported wake, narrowly.** Only when iai's own `lifecycle_state.json` says `HIBERNATION` and no `.daemon.port` exists, the injector writes `wake.signal` and starts the vendor `iai-mcp-daemon` task. That is the same order iai's doctor uses (`_wake_parked_engine`). It applies to Windows only, with one request per 5 minutes. Timeouts, error envelopes and other states never trigger a start, matching the December rule against starting iai on generic status failures. iai's wrapper has its own recovery (`doctor --auto`, about 10 seconds after the wrapper starts, at most once per 6 hours), so a fresh Orion start can wake iai by itself. A wrapper that is already running does not try again, so a long-lived gateway otherwise stays without memory after iai parks. (Corrected 2026-12-24: this note first said the wrapper never runs the task.)
- **Vault root** defaults to `C:\Personal`, the same root as the DC-02 import since 2026-12-24. Hidden folders (`.obsidian`, `.trash`) are never used as evidence.

## 0.5.0 (2026-12-24): notes asked for by title

- **Cause.** iai studies a note's text, not its file name. A note that never repeats its own title scored low on questions that only name it, and the shared-word check, which read only note text, then dropped it. An unrelated note containing one title word could be supplied instead. Reproduced on native iai 3.3.0 with synthetic notes.
- **Title lookup.** Before the search, the injector compares current Markdown file names with the question. A title that appears word for word supplies that note directly, even when iai is parked or fails, plus iai's passages from the same note. Other notes are left out. The longest title wins, a leading article is optional, and a one-word title counts only when the question asks about notes or knowledge.
- **Shared-word check** also reads the note's title.
- **No silent failures for "what do you know about…"**, "do you remember… about…" and "tell me about…". The model is told to say that no matching note was found, or that notes could not be checked, before it uses the web or general knowledge.
- **Measurement.** Exact counts are unchanged from 0.4.0: design 43 of 45, held-out 31 of 32. Neither set tests title-only questions; `test_dc02_note_titles.py` covers those.

Limits: a misspelled or partial title still depends on iai. A multi-word title made of everyday words matches whenever that phrase is typed, and then other notes are not searched for that message.

## 0.5.1 (2026-12-26): evidence supplied, then ignored

On the live PC a "search my vault" request received relevant evidence, yet the answer said the vault could not be accessed. The transcript shows why: the model took "search" as an instruction to search again, passed the evidence's relative path to `search_files`, which looks from a different folder, found nothing, and reported no access.

The evidence now says that the vault is accessible, that it has already been searched for this turn, and which excerpts are partial. It gives each note's full path for `read_file`. This makes the instruction clear; a small model can still ignore it.
