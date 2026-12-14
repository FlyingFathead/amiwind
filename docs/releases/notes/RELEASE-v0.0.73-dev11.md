# AmiWind v0.0.73-dev11 (in development)

_Last updated with AmiWind v0.0.73-dev11 (13 December 2026)._

Development snapshot, 13 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release: [v0.0.72: On
The Roadmap Again](RELEASE-v0.0.72.md).

The eleventh development snapshot of v0.0.73, Enchant, Automate And Repair. It carries the changes of
[v0.0.73-dev1](RELEASE-v0.0.73-dev1.md) to [v0.0.73-dev10](RELEASE-v0.0.73-dev10.md), and adds the change below. Its
emulator presets, `AmiWind-v0.0.73-dev11-FS-UAE.fs-uae` and `AmiWind-v0.0.73-dev11-WinUAE.uae`, both start with 32 MB of
Fast RAM, which the game needs.

## New since v0.0.73-dev10

- **The dialogue topic under the pointer is lit.** The dialogue window's topic list now lights the topic under the
  pointer: unlit topics are drawn in a darker gold, the topic under the pointer in a lighter gold and a held press near
  white, all three in the same gold hue, as picked by the maintainer; before, unlit topics were drawn in the letters'
  own light colour, so the topic under the pointer came out darker and pinker than the others. The frame around the list
  keeps one colour. Made and tested (a test checks the three colours, their order and their hue, and fails on the old
  code); it has not been seen in play yet, and a test session on this snapshot follows.
  ([DIALOGUE-HOVER-COLOURS-MISSING-73](../../bugs/DIALOGUE-HOVER-COLOURS-MISSING-73.md))

### Work in progress

These are plans, not changes; they are not in this snapshot.

- **Rebaking one character at a time, the remaining sounds, more rooms in the stats gym, scripted play tests of the
  other game windows and of whole quests,** and **the character and creature models brought to the model shape check**,
  as in [v0.0.73-dev10](RELEASE-v0.0.73-dev10.md#work-in-progress).

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

- Talk to anyone and move the pointer over the topic list: unlit topics are a darker gold, the topic under the pointer a
  lighter gold, and a held press near white; the frame around the list stays one colour.

The checklists of [v0.0.73-dev10](RELEASE-v0.0.73-dev10.md#in-game-checklist-for-this-snapshot) and of the earlier
snapshots stand, and the [checklist of v0.0.72](RELEASE-v0.0.72.md#in-game-checklist-for-this-release) for everything
else.

## Known in this build

The Known list of [v0.0.73-dev10](RELEASE-v0.0.73-dev10.md#known-in-this-build) stands, carried whole. Among others:

- The character and creature models do not pass the model shape check and ship as an exception, by the maintainer's
  decision ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- Some characters' hair is not drawn: the top of the head shows bare skin where the original has hair
  ([NPC-HAIR-COLOUR-NOT-DRAWN-73](../../bugs/NPC-HAIR-COLOUR-NOT-DRAWN-73.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
