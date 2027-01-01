# Living Orion: the approved look and direction

Status: **APPROVED BY STEVEN** on 2027-01-01, after he watched the moving prototype on his PC ("he is amazing now", "he ran great").

This is the controlling design for Orion's face, background and main screen. If another design document disagrees with this one about how Orion looks, follow this one. The project's rules on truthfulness, approvals and authority are unchanged.

## What is saved here

| File | What it is |
|---|---|
| [`orion-face-study.html`](orion-face-study.html) | **The approved face, sky and movement, as working source.** One file. Open it in a browser. |
| [`screens/`](screens) | The five approved layouts as pages: at rest, working, needs your OK, My day, narrow window |
| [`screenshots/`](screenshots) | Pictures of every state and screen |

![Orion waiting for an answer](screenshots/face-waiting-for-you.webp)

The chats, notes and reminders shown are made up. In the screen layouts, the glass ball stands where the new face now goes.

## Who Orion is now

He is a sculpted head in a hunter's helm, because Orion is the hunter.

- **Helm:** dark glass with stars inside it, a center ridge, cheek guards, and a lit edge around the face that ends at the jaw.
- **Face:** brow, nose, mouth, cheeks and jaw in dark glass. It is lit by the rim light and by his own eyes.
- **Eyes:** the same eye shape, glow and bright slit as the earlier glass ball. Steven asked to keep them.
- **Finish:** "Glass" is the default. "Starlight" was offered as a second finish.
- **Background:** an observatory dome open to the night sky, with Orion's nine main stars placed from their real coordinates. Everything is drawn in code. No photo is used.

He is not a photograph, a real person or a copy of an existing character.

## How he moves

The glass ball moved its eyes 7 px for 1.2 seconds, and only when something happened. Steven found that too easy to miss. These rules replace it:

- The eyes jump first, in about 50 to 150 ms. The head follows about 70 ms later and turns part of the way. The eyes make up the rest.
- At rest he looks somewhere new about 20 times a minute and holds each look for 1 to 3 seconds. He mostly looks at the person.
- He blinks on his own, closing faster than he opens. Big looks often bring a blink, and a few blinks are doubled.
- Brows, lids, mouth corners, head tilt and breathing change with what he is doing.

| He is | What he does |
|---|---|
| At rest | Looks around, mostly at you. Follows the pointer and looks at what you type. |
| Listening | Tilts his head, raises his brows, leans in, nods |
| Thinking | Looks up and away, narrows his eyes, light pulses slowly |
| Working | Reads line by line toward the hologram, with a rare glance at you |
| Talking | Mouth moves, brows lift on words, looks away between phrases |
| Waiting for you | Looks between the question and you, brows raised |
| Asleep | Eyes closed, head lowered, slow breathing |

He follows the pointer on the screen. There is no camera, and nothing may suggest that he can see the room.

## The ring

One ring around him always means something:

- **At rest:** the day as a 24 hour dial, with reminders as dots and the rest of today lit.
- **Working:** one segment for each step as it happens, with a small hologram of the kind of action. Future steps are never drawn, because they are not known.
- **Needs an answer:** an amber arc on the side facing the question.

## The screen

- Graphite base, cyan light, white text. **Amber is only for things that need Steven.** Red is only for errors.
- Orion on the left and the conversation on the right. Both side columns, the slogans and the old space photo go. Their technical details move to System.
- Answers in larger type than questions, with the source note under them.
- Approvals show why, where, effect and the exact change. Stop and the voice status stay visible.
- **My day** is a new page: reminders, things waiting for an answer, changed notes and recent chats.
- Font in the designs: Atkinson Hyperlegible Next (SIL Open Font License). It has to ship with Orion, not load from the internet.

| Use | Color |
|---|---|
| Base / panel / line | `#101316` / `#1d2226` / `#39434a` |
| Text / quiet text | `#f3f6f7` / `#b3bec4` |
| Light and main action | `#8adff0` |
| Needs an answer | `#ffbe5c` |

## Rules that still hold

- **His state is real.** He works, waits, listens or sleeps only when Orion really is. Looking around and blinking at rest are character, not activity.
- The hologram shows the kind of action, never private content.
- With reduced motion he holds still, and each state still looks different.
- Drawing stops when the window is hidden.
- If 3D drawing is not available, the glass ball is used instead.
- He must not slow down Orion's AI model. Measure it on Steven's PC.

## Build order

1. **The face and the sky** in today's window, connected to Orion's real state.
2. **The new layout:** ring, steps, hologram, approval view. Side columns go.
3. **My day.**

Later: a small floating Orion, mouth matched to real speech, and the ideas taken from Bragnan (see the backlog).

Each step is its own pull request, and Steven tries it on his PC before the next one starts.

## How we got here

- **2026-09-11:** the visual contract set the calm observatory in graphite and cyan.
- **2026-12-28:** three first looks, Orbit, Star chart and Daylight. None chosen.
- **2026-12-31:** ideas from [Bragnan](https://github.com/ndnci/bragnan): hologram, plain steps, My day. Steven wants its ideas, not Bragnan itself, and "not just a ball".
- **2027-01-01:** redrawn with Praxis around the ring. Steven liked that direction and asked for a background and a face that is alive, keeping the eyes. The face was built and approved the same day.
- **Tried and dropped:** a bald head, a soft hood, and two finishes made of lines.
