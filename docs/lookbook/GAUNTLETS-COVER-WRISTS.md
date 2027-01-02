# Look book page GAUNTLETS-COVER-WRISTS

_Generated from tests/lookbook/pages.json with AmiWind v0.0.79-dev3._

Worn gauntlets and gloves cover the wrist in first person.

## What the maintainer confirmed

With a pair of gauntlets or gloves on, no bare wrist is drawn in first person: the cuff is the gauntlet's own. With the pair off the wrists are skin again.

- 2027-01-01, on v0.0.79: the maintainer's look at pictures of six kinds of gauntlets and gloves with the repaired parts table, beside the same pictures before the repair; the repair goes out with v0.0.79 (FP-GAUNTLET-BARE-WRIST-79)

## How it is checked

A scripted session step of the look book (`tests/lookbook/gauntlets_cover_wrists.txt`), run with every other page in one emulator session on every development build before it is delivered. Its numbers are the check; its pictures are compared with their references where it has them.

- picture `iron-gauntlets-first`: iron gauntlets on both hands in first person, the axe drawn
- picture `cloth-gloves-first`: cloth gloves on both hands in first person, the axe drawn

- bare arms draw eight places with the wrists among them (aw_camera, "First-person arms")
- iron gauntlets, chitin gauntlets and cloth gloves each leave six places, without the wrists, and each pair is the one named in the hands' two worn places
- with the last pair off the eight places are back

Status: checked on every development build.

## The code it lives in

- `tools/prepare_player_fp_parts.py`: `fp_item_rows` (the worn items' places on the first-person arms: a place a piece takes without a model is covered)
- `engine/aga/src/aw_view.c`: `hand_parts_ready` (the first-person arms assembled from that table, and the line that lists their places)

## The code it guards

No code is marked yet: the marker goes on the code once the page passes.

## Feature pages

- [THIRD_PERSON.md](../THIRD_PERSON.md)

## Register entries

<!-- the register history below is rendered from docs/bugs/bugs.json when the page is rendered -->

### [FP-GAUNTLET-BARE-WRIST-79](../bugs/FP-GAUNTLET-BARE-WRIST-79.md)

In first person the bare wrist shows through the cuff of worn gauntlets. State: open; found in v0.0.79-dev2.

- 2027-01-01 fixed in source: session, v0.0.79 (commit 0c3119ac6c on the release line) (The first-person list keeps a wrist that a gauntlet takes without a model of its own as covered. The macro tests/macros/mechanics/player-body/gauntlets_cover_wrists.awdbg on the v0.0.79-dev3 image: as built it fails at the iron pair, with the repaired list all six pairs pass and the bare wrist is back when they are off.)
