# COMPANION voice checkpoint — December 18–19, 2026

## Installed runtime

The shared gateway runs pinned Hermes 1.0.4 at `3158e0779add50282a6fa69e16e4eb2a26a9a623`. The COMPANION configuration selected Edge and local English Whisper base. The gateway advertised audio but the active PM generation lacked both packages. The unauthenticated audio request returned 401. No login trigger or wake-word setting changed.

The qualification environment used Hermes PM's isolated environment command with the declared `edge-tts` and `stt-whisper` extras. Direct Edge produced 21,600 bytes for the fixed compatibility phrase. The cached base model transcribed the four expected words. After backing up the PM selection, the live command was `hermes pm install --extra edge-tts --extra stt-whisper`. This preserved the all and discord selections. The new generation contains edge-tts 7.3.1, faster-whisper 1.2.1, av 18.1.1 and discord.py 2.7.1. The existing lock and patched sources matched. The idle host drained and the original task brought back default and COMPANION, API and Discord.

The [authenticated smoke](../../scripts/phase4/p4-04a-audio-smoke.py) now targets the shared host's `/p/companion` routes. With `--exercise-audio`, it passed capabilities, 21,600 bytes of MPEG speech and local keyword verification. It never needs a browser credential. Edge receives the fixed synthetic input. Running without that flag checks capabilities only. Real-time voice remains false.

## Optional HUD candidate

This branch adapts the four voice files from [#16 at 79e10ff](https://github.com/S-Pillow/orion-personal-ai/pull/16) to the current HUD. The old insertion point was no longer a direct child of the composer. The old fixed chat title was already held and creation returned HTTP 400. A timestamped title succeeded with HTTP 201. The optional wrapper serves a separate control row with opt-in spoken replies and no wake listener. Typed drafts, session changes and page exit invalidate pending capture. New capture cannot overlap transcription. Capture is capped at 20 seconds, 4 MiB decoded audio and 6 MiB JSON at bridge ingress. Edge can receive spoken reply text when enabled. Keep it off for private content.

The production HUD launcher was not replaced. The validation process ran a temporary loopback instance of the candidate on a fresh port. Chromium used synthetic WAV input through its fake capture device. All model calls used the local provider. Only fixed synthetic phrases were allowed through the test speech guard. No microphone recording or system volume change was needed.

| Check | Observation |
| --- | --- |
| Speak Replies OFF | PTT recorded, transcribed and streamed a visible response with no speech request. |
| Speak Replies ON | A later turn in that session received an HTTP 200 audio response and Chromium observed playback reach the end. |
| Interruption | The first check waited for a pause event that never arrived. A focused December 19 run measured nonzero playback before the end. PTT paused the player, cleared its source and entered listening. Typing cancelled that capture. The persisted test session contained one user and one assistant turn and zero tools. |
| Failure boundaries | Thirteen wrapper tests passed. The isolated browser fixture passed draft protection, stale transcription after a session change, OFF, playback and interruption. |

The handler works with the existing typed composer. Some model replies echoed earlier synthetic words despite accurate transcription. The test guard blocked unexpected text. A transport pass cannot establish answer accuracy. Synthetic sessions and normal capture may remain. No memory was deleted or reindexed.

## Installed launcher and deferred listening check

The installer includes the voice wrapper and its typed dependencies. Start Orion validates the exact P4 server product, title and module. The initial check rejected a comma added by Windows HTTP header parsing. The backed-up helper and app restored the typed HUD successfully. With the corrected separator handling the installed launcher started one P4 process and reused it on a second start. The shared gateway identity stayed unchanged. The local operator suite passed 35 tests and the HUD suite passed 219.

At 1366 × 768, Chromium confirmed authenticated voice readiness, both controls reachable and inactive, and typed chat available. Interruption during playback or generation adds a visible note to the next same-session input. Intercepted chat confirmed the note appeared once. Session changes discard it. This is transient page state. Live model response to the note remains unverified.

After Phase 6, use Start Orion or refresh the existing tab. Create a fresh session, click **Push to Talk**, say a short phrase and click again. Check the transcript with speech off. Enable **Speak Replies** only for non-sensitive text because Edge can receive it. Ask for a longer response, check clarity and delay, interrupt with **Push to Talk**, then finish a follow-up and verify the note, conversational response and typed fallback. Turn speech off. Keep [#19](https://github.com/S-Pillow/orion-personal-ai/issues/19) open until the physical test. Wake-word listening remains disabled.

The private `launcher-p4-20261219-r2` directory under the existing pre104 backup root contains both file manifests, the prior helper and app, and historical session metadata. To revert this HUD change, verify both manifests and idle ownership, stop only the matching HUD with the helper, restore the prior helper and app and use Start Orion to generate fresh state. Leave the inert new files unreferenced. Never restore a saved PID.

## Recheck and recovery

- Run `python -I -B -m unittest discover -s hud/tests -p test_phase4_voice.py`. Run `python -I -B hud/tests/probe_voice_controls.py <chromium.exe>` with Playwright 1.56.0 for the intercepted fixture. The fixture uses a tone, a synthetic microphone and a fake transcription response.
- The private directory `%LOCALAPPDATA%\Orion\backups\pre104-20261215\audio104-20261218` retains both PM selections, the PM log and `audio104-control.ps1`. Verify the control SHA-256 `D90EE10CD8AA5DF3C47919873734FCD25CA3DEA333CB9ED47DB290FCCFFEBF6B`. The original selection hash is `D7EAE5F169FAB6088C45272510869A85CB4FB1C12E54EB87D89997DC04FB6B05`. The audio selection is `27AE414032FD298551F32A6882584EDBF167DC3CF83CD42E1CEE6965111D54B7`.
- On this workstation use PowerShell 7 and the private control's `-Mode Check` with an idle verified host. For a proven regression only, `-Mode Restore` drains that host, reselects the preserved generation and starts the registered task. First exclude concurrent PM activity. Confirm the previous generation and both profiles before resuming. Checks passed. Restore was not exercised. Retain the [earlier recovery records](../hermes/hermes-v104-production-cutover-2026-12-15.md#local-rollback) for the underlying migration.

## Subsequent source qualification against #80

The installed snapshot above predates these changes. The original reachability check permitted automatic scrolling. At 1366 × 768, 1600 × 960 and 1920 × 1080, the centers of the voice controls were initially outside the viewport. The voice-specific workspace now reserves space for both composer rows. The optional wrapper keeps its P4 launcher identity and the shared authenticated COMPANION routes. #80's earlier direct client and identity are unsuitable for this installation.

Speech follows accepted voice submissions through stream deltas. Punctuation inside versions previously lost text. Chunks now consume a contiguous prefix at up to 1,000 UTF-16 units per request, retaining the existing 4,000-character server guard and shared response ceiling. Oversized responses can still fail visibly. No new credential, global network interception or response limit increase is needed. A PTT interruption before run identity is scoped to the submitted turn. A transcript that arrives while busy stays for review. Leaving the session clears an untouched deferred transcript and preserves a user edit.

Run the two Python probes in `hud/tests` with an explicit Chromium executable argument. `probe_voice_controls.py` passed synthetic capture, stale completion, session and draft guards, OFF, playback and interruption. `probe_voice_stream.py` passed unscrolled bounds and center hit tests, keyboard navigation, delayed STOP, failed-start isolation, one-shot note, silent typed replies, a split version number, long text and the final tail. The full-layout fixture intercepts transport and simulates terminal events. It cannot confirm server cancellation or audible quality. The 13 Python voice tests and 20 Node async session checks passed.

Before live acceptance, verify the reviewed build is installed alongside reminder support. Repeat the physical steps above once, including interruption while waiting for the reply to begin. Confirm only that turn stops, a deferred transcript can be reviewed, and the following reply addresses the correction. Do not enable wake listening.
