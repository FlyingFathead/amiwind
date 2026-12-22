# HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47: some mushrooms in the Seyda Neen region cannot be picked because a tree sprite blocks the pick

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.66 at 2026-11-17 (time not recorded): Seen again on the v0.0.66 release (Bitter Coast, Seyda Neen region): with the reduced tree model (the mesh flora_bc_tree_08 variants, drawn as a solid low trunk) the bracket fungi that grow from the side of the tree are not seen where the original places them: in cell -2,-9 (local 1 90 64) none shows at the trunk, and in cell -2,-8 (local -603 2489 151, a Hypha Facia aimed at, placement 74598) the fungus stands apart from the trunk. A tree drawn as sprites gives no trunk surface to hold a fungus or to pick it, and the radius of the tree blocks the pick of a fungus behind it. Two ways, both to leave the fungus pickable: (a) the fungi are drawn as sprites together with the tree, or (b) the trunk is drawn as polygons so the fungus sits on it (the flora support list, config/flora-support.json, holds the measured shifts).
- Reported with v0.0.70-dev7 at 2026-11-30 12:00 +0200: Seen again on the v0.0.70-dev7 image: luminous russulas growing right beside a sprite tree often cannot be picked, because the tree's flat picture takes the aim before the mushroom.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 13 December 2026, in v0.0.73 |
| Last checked | 30 November 2026 10:00 UTC, in v0.0.70-dev7, a report |
| Status reason | Not seen or checked since v0.0.70-dev7 (5 releases); the last look: a sighting, 30 November 2026. Its last fix step: shipped, v0.0.72-dev5 (ea483f8a5, build 2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8), 5 December 2026. |
| Filed | By the maintainer, on 21 October 2026, time not recorded, in v0.0.47-dev3 |
| Closed | Not closed |
| Where | Every sprite (billboard) tree with harvest plants beside it; first seen near Seyda Neen |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 21 October 2026, in v0.0.47-dev1 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.55 (last seen) |
| Severity | high: maintainer, 29 Oct: billboard trees are unacceptable here; mushrooms grow right next to trees and picking beside a flat tree is really bad |
| Family | Harvestable plants (`harvest`) |
| Feature | Plants, ores and other harvested containers (`organic-containers`) |
| CHIM | Rendering and visibility ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_21_v0.0.47-dev1_dev1-try2_4a2d42b9 |
| From commit | source 4a2d42b, engine 4a2d42b, CHIM world 4a2d42b |
| CHIM engine version | CHIM 0.2.1, engine 4a2d42b, world format 0.7 |
| Platform or emulator | maintainer's playtest, emulator |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev5 (b556dee9, after v0.0.72-dev4) | 2026-12-05 | gate 15762 | The aim for picking a plant passes through the collision of sprite trees (collision-only models with a flora name), so a plant beside or behind such a tree can be picked; walls, drawn models, doors and walking are unchanged. Checked in Seyda Neen: on the same spot and view line the old engine aims at nothing and the fixed one picks the luminous russula behind the tree. |
| shipped | the v0.0.72-dev5 snapshot build | v0.0.72-dev5 (ea483f8a5, build 2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8) | 2026-12-05 17:18 +0200 | the delivered build's commit ea483f8a5 holds the fix commit b556dee9 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-21 | v0.0.47-dev3 | filed | - | - | - | - | the maintainer | - |
| 2026-10-21 | v0.0.47-dev1 | noticed | 2026_10_21_v0.0.47-dev1_dev1-try2_4a2d42b9 | - | - | - | maintainer | - |
| 2026-11-17 | v0.0.66 | seen again | - | - | - | - | - | Seen again on the v0.0.66 release (Bitter Coast, Seyda Neen region): with the reduced tree model (the mesh flora_bc_tree_08 variants, drawn as a solid low trunk) the bracket fungi that grow from the side of the tree are not seen where the ... |
| 2026-11-30 12:00 +0200 | v0.0.70-dev7 | seen again | - | - | - | - | - | Seen again on the v0.0.70-dev7 image: luminous russulas growing right beside a sprite tree often cannot be picked, because the tree's flat picture takes the aim before the mushroom. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-21: reported in v0.0.47-dev1
- 2026-11-17: seen again in v0.0.66: Seen again on the v0.0.66 release (Bitter Coast, Seyda Neen region): with the reduced tree model (the mesh flora_bc_tree_08 variants, drawn as a solid low trunk) the bracket fungi that grow from the side of the tree are not seen where the ...
- 2026-11-30 12:00 +0200: seen again in v0.0.70-dev7: Seen again on the v0.0.70-dev7 image: luminous russulas growing right beside a sprite tree often cannot be picked, because the tree's flat picture takes the aim before the mushroom.
- 2026-12-05: fixed in source: a gated commit, v0.0.72-dev5 (b556dee9, after v0.0.72-dev4); gate 15762: The aim for picking a plant passes through the collision of sprite trees (collision-only models with a flora name), so a plant beside or behind such a tree can be picked; walls, drawn models, doors and walking are unchanged.
- 2026-12-05 17:18 +0200: shipped: the v0.0.72-dev5 snapshot build, v0.0.72-dev5 (ea483f8a5, build 2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8); the delivered build's commit ea483f8a5 holds the fix commit b556dee9 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.56 (30 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 29 October 2026](#status-29-october-2026)
- [Status: 21 October 2026](#status-21-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Related](#related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 29 October 2026

Open, persisting in v0.0.55, severity raised to high. The maintainer, on the camera-facing billboard trees: they are
unacceptable, since many mushrooms and other plants grow directly next to the trees and picking them up is awkward
when the tree is just a billboard. So this is not only a Seyda Neen spot: every sprite tree with a
harvest plant at its foot has it, because the flat panel turns with the player and stands between the eye and the
plant from most sides.

Fix direction: no flat camera-facing tree where plants grow beside it. The candidates are in
[the tree study](../WORLD_TREE_SPRITES.md#study-cheap-trees-with-some-depth-29-october-2026): crossed fixed
panels (they stay in place, so the plant stays reachable between them) or the tree's mesh within pick distance of a
harvest plant, measured like for like at 32 MB Fast; and in any case the pick trace must not stop on a sprite
tree's panel. Scheduled in the v0.0.56 TODO (TREES-DEPTH-56).

## Status: 21 October 2026

Open. Cause unknown. Registered from the maintainer's report; no pinned spot yet.

## Symptom

In the Seyda Neen region some mushrooms cannot be picked: the pick does not reach the plant because a tree sprite
stands in the way. The maintainer saw it while playing v0.0.47-dev1.

## Where

The Seyda Neen region, for mushrooms close to sprite trees. The harvest pick test meets the tree sprite's bounds
or collision before the plant. No cell, reference or position is recorded yet.

## How it happened

Unknown. Suggested check: whether the pick trace counts the tree sprite's box, or its collision, as a blocker.
Related earlier findings: the sprite-tree bounds are "too conservative" (TREE-SCALE-001), a
converted tree's convex root piece can swallow a placed plant
([HARVEST-PLANTS-IN-COLLISION-33](HARVEST-PLANTS-IN-COLLISION-33.md)), and sprite-tree roots extend into pillars
(TREE-PILLAR-28). None of these is shown to be the cause.

## Why it was not caught

The harvest geometry gate checks plant positions against converted collision, not the pick trace from the
player's eye to each plant with the tree sprites in the scene.

## Reproduction

Sometimes: near sprite trees only. To pin it, stand beside a mushroom that will not pick and record the global
position, the plant's reference and the tree's reference.

## Repair

None yet. First step: trace the pick from the player's eye to the plant and report what it hits first (the tree
sprite's bounds, its collision, or something else), then decide whether the sprite must be excluded from the pick
trace.

## Verification

None yet. Fix is verified with the pinned spot in game and a pick test over every harvest plant that has a sprite
tree within the pick distance.

## Prevention

A gate that runs the pick trace from the usual standing positions to each harvest plant and fails on a blocker
that is a sprite tree.

## Related

HARVEST-WORLD-29, [HARVEST-BITTERCOAST-29](HARVEST-BITTERCOAST-29.md),
[HARVEST-PLANTS-IN-COLLISION-33](HARVEST-PLANTS-IN-COLLISION-33.md), TREE-PILLAR-28,
TREE-SCALE-001.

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
- [HARVEST-PLANTS-IN-COLLISION-33](HARVEST-PLANTS-IN-COLLISION-33.md): 51 placed harvest plants have their centre inside converted collision (terrain or a tree's convex root piece)
- [HARVEST-SEYDA-STALE-32](HARVEST-SEYDA-STALE-32.md): v0.0.31 ships Seyda Neen harvest catalogues made for older map versions
- [HARVEST-TREE-FUNGUS-62](HARVEST-TREE-FUNGUS-62.md): The bracket fungi growing from the tree trunks cannot be picked
- [HARVEST-WORLD-29](HARVEST-WORLD-29.md): Original mushroom placement, picking and persistent state worldwide
- [HOLLY-BUSH-HARVEST-TWO-WAYS-72](HOLLY-BUSH-HARVEST-TWO-WAYS-72.md): On Solstheim one holly bush is harvested at once while the one next to it opens a "Holly Bush" container window with "Take All"
- [OUTDOOR-PLANTS-NOT-DRAWN-69](OUTDOOR-PLANTS-NOT-DRAWN-69.md): Outdoor plants such as the Draggle-Tail, and Fargoth's hollow treestump, are not drawn, though the aim offers them and they can be picked or opened
- [PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69](PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69.md): A plant picked outdoors stays drawn until it refills, while a plant picked in a room disappears

Related bugs in other categories:

- [CHIM-MODEL-FENCE-FACES-64](CHIM-MODEL-FENCE-FACES-64.md): CHIM model faces cannot be alpha-tested, so crossed tree panels cannot be drawn as model variants
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [TREE-SCALE-001](TREE-SCALE-001.md): Non-unit-scale tree sprites omitted; bounds too conservative

<!-- END GENERATED CATEGORY -->
