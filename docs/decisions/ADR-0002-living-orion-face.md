# ADR-0002: Orion gets a living face

Status: **ACCEPTED** by Steven, 2027-01-01. **CURRENT.**

## Decision

Orion's Core changes from a glass ball with eyes to a sculpted 3D head in a hunter's helm, with an observatory night sky behind him. The design, source and movement rules are in [`docs/design/living-orion`](../design/living-orion/README.md).

## Why

Steven wants Orion to feel alive. The ball's eyes moved rarely and briefly, and he did not want "just a ball".

## What this changes

- The **glass ball** in `docs/design/astra-core-baseline.md` is now the fallback for when 3D drawing is not available. Its structure rules still protect that fallback.
- The **visual contract** in `docs/hud/orion-final-interface-visual-contract.md` still sets the calm, the colors and the truthfulness rules. Its "without becoming a literal human or robot face" line no longer applies.

## What this does not change

PRD v2.9 already allows this. It calls a 3D avatar optional, not banned, and asks for presence that reflects real state (OR-HUD-010, OR-HUD-012) with a path that works without it (OR-HUD-015). No new framework, library, runtime, camera or authority is added.
