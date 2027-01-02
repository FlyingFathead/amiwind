# HARVEST-PLANTS-IN-COLLISION-33: 51 placed harvest plants have their centre inside converted collision (terrain or a tree's convex root piece)

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 9 December 2026, in v0.0.72 |
| Last checked | 26 November 2026 16:00 UTC, in v0.0.69-dev5, a report |
| Status reason | Not seen or checked since v0.0.69-dev5 (10 releases); the last look: a sighting, 26 November 2026. |
| Filed | By someone not recorded, on 10 October 2026, time not recorded, in v0.0.34 |
| Closed | Not closed |
| Where | Converted terrain and flora/rock collision around harvest placements (Bitter Coast) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 10 October 2026, in v0.0.33 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33 (last seen) |
| Severity | low: No longer blocks picking (HARVEST-BITTERCOAST-29); the solids may still stop the player under tree roots and half-bury plants |
| Family | Harvestable plants (`harvest`) |
| Feature | Plants, ores and other harvested containers (`organic-containers`) |
| Playtest version | AmiWind-v0.0.33 |
| From commit | source 35720ae, engine 35720ae, CHIM world 35720ae |
| CHIM engine version | CHIM 0.1.0, engine 35720ae, world format 0.5 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-10 | v0.0.34 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-10 | v0.0.33 | noticed | AmiWind-v0.0.33 | - | - | - | audit | - |
| 2026-11-26 18:00 +0200 | v0.0.69-dev5 | seen again | - | - | - | - | - | Seen again in v0.0.69-dev5 in Seyda Neen: the bungler's bane and hypha facia mushrooms on a tree are drawn inside its trunk, out of sight. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-10: reported in v0.0.33
- 2026-10-10: HARVEST-BITTERCOAST-29 and HARVEST-PLANTS-IN-COLLISION-33: HARVEST-BITTERCOAST-29: seen again in v0.0.33 at the same Bitter Coast cluster.
- 2026-11-26 18:00 +0200: seen again in v0.0.69-dev5: Seen again in v0.0.69-dev5 in Seyda Neen: the bungler's bane and hypha facia mushrooms on a tree are drawn inside its trunk, out of sight.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.41-dev5 (16 October 2026)._

## Status: 10 October 2026

Open. Found by the harvest pick audit built for [HARVEST-BITTERCOAST-29](HARVEST-BITTERCOAST-29.md). Since
v0.0.34 these solids no longer stop picking; the collision shapes themselves are unchanged.

## Symptom

Plants that Morrowind places in the open sit, in the converted maps, with their centre inside a solid:
under a tree's roots inside the tree's convex collision piece, or partly below the converted terrain.
Before v0.0.34 they could not be picked; the solids may still stop the player where Morrowind lets them
walk (under tree roots) and half-bury plants.

## Where

Converted world maps (vf), terrain and flora/rock collision entities around harvest placements, mostly
the Bitter Coast. Of the 934 placed plants on the v0.0.33 maps, 51 could not be picked from anywhere:
32 have their centre inside world collision (terrain above the authored ground), 19 inside a tree or
rock collision entity. Counting every plant, 283 have their centre inside a solid.

## How it happened

Collision of converted scenery is built from convex pieces of the source collision; a piece spanning a
tree's arched roots fills the space under them. Converted terrain approximates the authored heights and
can lie above a plant's authored position.

## Why it was not caught

No check compared harvest placements with collision until the pick audit.

## Reproduction

`tools/harvest_pick_audit.py audit --id1 <image id1>` reports `centre_in_solid` and the enclosing solid
(`centre_solids`: "world" or the collision entity's reference) for every plant.

## Repair

Not decided: collision pieces that keep authored open space under roots (as the town converter's hollow
collision does for Hlaalu underpasses), or snapping plants to the converted ground.

## Verification

Pending.

## Prevention

The pick audit gates every image (no placed plant may be unpickable); a gate on enclosed plants follows
the repair.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Harvestable plants (`harvest`). Harvest catalogues are built by the builder for the shipped maps and counted by the entity tracker. See [families](README.md#families).

- [CHIM-HARVEST-SPECIALS-33](CHIM-HARVEST-SPECIALS-33.md): The intro docks on CHIM have no harvestable plants: their catalogue is named after the legacy map, which a pure CHIM image leaves out
- [CHIM-NATIVE-HARVEST-MISSING-36](CHIM-NATIVE-HARVEST-MISSING-36.md): Extra CHIM-native areas get no harvest catalogue: their plants cannot be picked
- [ENGINE-HARVEST-MESSAGE-BOUND-35](ENGINE-HARVEST-MESSAGE-BOUND-35.md): The harvest pickup message joined lines into a fixed buffer without a bound
- [ENTITY-TRACKER-HARVEST-32](ENTITY-TRACKER-HARVEST-32.md): The entity tracker did not count plants placed by harvest catalogues
- [FUNGI-FLOATING-62](FUNGI-FLOATING-62.md): Bracket fungi float in the air on the Bitter Coast with no tree under them
- [HARVEST-BITTERCOAST-29](HARVEST-BITTERCOAST-29.md): Only one of three nearby Bitter Coast mushrooms reportedly usable
- [HARVEST-CHIM-REGION-LOSS-41](HARVEST-CHIM-REGION-LOSS-41.md): Harvestable plants lost on CHIM region cells: six cells place fewer or different plants than the baseline
- [HARVEST-EXPANSION-FLORA-62](HARVEST-EXPANSION-FLORA-62.md): The plants placed by the Tribunal and Bloodmoon masters are not harvestable
- [HARVEST-EXTRA-TOWNS-32](HARVEST-EXTRA-TOWNS-32.md): Opt-in towns get no harvestable mushrooms
- [HARVEST-GEOMETRY-GATE-32](HARVEST-GEOMETRY-GATE-32.md): The harvest geometry gate was never re-run on the shipped Seyda Neen maps
- [HARVEST-HYPHA-FACIA-FLOATING-65](HARVEST-HYPHA-FACIA-FLOATING-65.md): In Seyda Neen a Hypha Facia mushroom that grows on a tree's side floats in the air
- [HARVEST-INTERIOR-PICK-47](HARVEST-INTERIOR-PICK-47.md): Mushrooms inside interiors cannot be picked
- [HARVEST-ORE-ROCKS-62](HARVEST-ORE-ROCKS-62.md): The ore and gem rocks in the mines cannot be mined
- [HARVEST-ORGANIC-PLANTS-47](HARVEST-ORGANIC-PLANTS-47.md): Only the small mushrooms can be picked; every other harvestable plant is scenery
- [HARVEST-PILOT-SHIPPING-32](HARVEST-PILOT-SHIPPING-32.md): 24 Seyda Neen maps still ship the six-plant pilot harvest catalogue
- [HARVEST-SEYDA-STALE-32](HARVEST-SEYDA-STALE-32.md): v0.0.31 ships Seyda Neen harvest catalogues made for older map versions
- [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md): Some mushrooms in the Seyda Neen region cannot be picked: a tree sprite blocks the pick
- [HARVEST-TREE-FUNGUS-62](HARVEST-TREE-FUNGUS-62.md): The bracket fungi growing from the tree trunks cannot be picked
- [HARVEST-WORLD-29](HARVEST-WORLD-29.md): Original mushroom placement, picking and persistent state worldwide
- [HOLLY-BUSH-HARVEST-TWO-WAYS-72](HOLLY-BUSH-HARVEST-TWO-WAYS-72.md): On Solstheim one holly bush is harvested at once while the one next to it opens a "Holly Bush" container window with "Take All"
- [OUTDOOR-PLANTS-NOT-DRAWN-69](OUTDOOR-PLANTS-NOT-DRAWN-69.md): Outdoor plants such as the Draggle-Tail, and Fargoth's hollow treestump, are not drawn, though the aim offers them and they can be picked or opened
- [PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69](PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69.md): A plant picked outdoors stays drawn until it refills, while a plant picked in a room disappears

Related bugs in other categories:

- [TREE-COLLISION-ON-PATHGRID-70](TREE-COLLISION-ON-PATHGRID-70.md): A large Bitter Coast tree's collision lies across path grid links the residents walk past it (Seyda Neen)

<!-- END GENERATED CATEGORY -->
