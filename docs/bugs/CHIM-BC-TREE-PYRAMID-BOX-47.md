# CHIM-BC-TREE-PYRAMID-BOX-47: Bitter Coast trees look like a pyramid trunk with a flat box floating above it

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.62-dev1 at 2026-11-07 17:30 +0200: Seen in v0.0.62-dev1: a Bitter Coast tree with fungi on it (flora_bc_tree_08) is drawn as a dome-like stand-in from its collision-only model, and the fungus beside it floats in the air.
- Reported with v0.0.73-dev4 at 2026-12-11 17:33 +0200: Seen again in v0.0.73-dev4, next to the Seyda Neen office wall: the drawn trunk ends abruptly at one height and its crown hangs apart above, so it reads as floating. Every flat-drawn tree of the world shows this; a gradual fade there would look better than the hard edge.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 24 December 2026, in v0.0.76 |
| Last checked | 11 December 2026 15:33 UTC, in v0.0.73-dev4, a report |
| Status reason | Not seen or checked since v0.0.73-dev4 (6 releases); the last look: a sighting, 11 December 2026. |
| Filed | By the maintainer, on 21 October 2026, time not recorded, in v0.0.47-dev3 |
| Closed | Not closed |
| Where | Bitter Coast: f/flora_bc_tree_01, _04 (and the family), cells -6,-7, -7,-6, -6,-5 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 21 October 2026, in v0.0.47-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.47-dev1 (last seen) |
| Severity | medium: a whole tree family (up to about 3,000 placements across scale variants) is drawn broken across the Bitter Coast, a main look of the first region |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | Placed objects (`world-objects`) |
| CHIM | Rendering and visibility ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_21_v0.0.47-dev1_dev1-try2_4a2d42b9 |
| From commit | source 4a2d42b, engine 4a2d42b, CHIM world 4a2d42b |
| CHIM engine version | CHIM 0.2.1, engine 4a2d42b, world format 0.7 |
| Platform or emulator | maintainer's playtest, emulator |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-21 | v0.0.47-dev3 | filed | - | - | - | - | the maintainer | - |
| 2026-10-21 | v0.0.47-dev1 | noticed | 2026_10_21_v0.0.47-dev1_dev1-try2_4a2d42b9 | - | - | - | maintainer | - |
| 2026-11-07 17:30 +0200 | v0.0.62-dev1 | seen again | - | - | - | - | - | Seen in v0.0.62-dev1: a Bitter Coast tree with fungi on it (flora_bc_tree_08) is drawn as a dome-like stand-in from its collision-only model, and the fungus beside it floats in the air. |
| 2026-12-11 17:33 +0200 | v0.0.73-dev4 | seen again | 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7 | `seyda` (exterior, the base game; map file `maps/seyda-chim.chim`) | global -9712 -72535 157; local 387 -213 39; facing SW 229, tilt P:-1; cell -2,-9 Seyda Neen; Bitter Coast Region; from a picture's debug HUD | `unavailable`, flora_bc_tree_02, reference unavailable; entity CHIM placement 74022 / collision pick; model `f/flora_bc_tree_02.nif#collision_only@s1.37 (model 7483)` | maintainer | Seen again in v0.0.73-dev4, next to the Seyda Neen office wall: the drawn trunk ends abruptly at one height and its crown hangs apart above, so it reads as floating. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-21: reported in v0.0.47-dev1
- 2026-11-07 17:30 +0200: seen again in v0.0.62-dev1: Seen in v0.0.62-dev1: a Bitter Coast tree with fungi on it (flora_bc_tree_08) is drawn as a dome-like stand-in from its collision-only model, and the fungus beside it floats in the air.
- 2026-12-11 17:33 +0200: seen again in v0.0.73-dev4: Seen again in v0.0.73-dev4, next to the Seyda Neen office wall: the drawn trunk ends abruptly at one height and its crown hangs apart above, so it reads as floating.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.56 (30 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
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

## Status: 21 October 2026

Open. Cause unknown. Fix direction decided for the project, 21 October 2026: crossed vertical planes through the
trunk, each textured with the tree's own outline (below). Nothing is built yet; it is tested against the current
look and the original game at the same poses before it becomes a default.

## Symptom

The Bitter Coast trees of the `flora_bc_tree` family are drawn as broken flat slabs. The maintainer, playing
v0.0.47-dev1, described the family as tree types that look like a pyramid with a floating rectangular box on
top, called the trees a bit wonky (an earlier remark of his too), said one tree's figure is more or less broken, and
found all of them poor-looking because their polygon count is very low. He also thinks they would probably work
better as a sprite. Screenshots from the maintainer's playtest (private) show all
three spots below.

## Where

Three pinned spots, all in the Bitter Coast Region, build 2026_10_21_v0.0.47-dev1_dev1-try2_4a2d42b9 (commit
4a2d42b9, CHIM 0.2.1, world format 0.7):

| # | Mesh (CHIM model) | Source ref | Cell | CHIM placement | Placement local x y z, yaw | Player GLOBAL, time |
| --- | --- | ---: | --- | ---: | --- | --- |
| 1 | `f/flora_bc_tree_01@s2` (372) | 267841 | -6,-7 | 2908 | 141.3 829.7 220.8, -77.4 | -43908 -49736 187, 12:02 |
| 2 | `f/flora_bc_tree_04@s2` (196) | 256979 | -7,-6 | 4134 | 39.8 89.7 154.5, -83.1 | -53018 -44443 113, 12:52 |
| 3 | `f/flora_bc_tree_04@s2` (196) | 255166 | -6,-5 (Hla Oad) | 7593 | 276.3 -481.9 193.9, -256.9 | not recorded |

## How it happened

Unknown. What is measured so far: the CHIM stats of the v0.0.47-dev1 run give these triangle counts per stored
model of the family, against the original meshes' counts from
[CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md):

| Mesh | Original triangles | In the v0.0.47-dev1 run | Placements (all scale variants) |
| --- | ---: | ---: | ---: |
| `flora_bc_tree_01` | 1,743 | 542 | 399 |
| `flora_bc_tree_02` | 1,688 | 553 | 417 |
| `flora_bc_tree_03` | 1,316 | 180 to 252 | 591 |
| `flora_bc_tree_04` | 1,376 | 222 | 378 |
| `flora_bc_tree_05` | 1,461 | 352 to 434 | 285 |
| `flora_bc_tree_06` | 1,339 | 169 | 12 |
| `flora_bc_tree_07` | 1,453 | 365 | 10 |
| `flora_bc_tree_08` to `_13` | not listed here | 118 to 166 | 940 |

So `flora_bc_tree_04` keeps 16 % of its triangles and `_01` keeps 31 %. The flora visual profile reduces these
meshes and guards the height of the trunk; whether the reduced leaf crown (a flat box in the pictures) comes from
that reduction, from the shape guard, or from the original mesh's own card layout is not established. Bounding
boxes and a per-mesh look have not been read yet.

## Why it was not caught

The reduction checks measure triangle counts, trunk height and heap use, not how the reduced tree looks from the
side and from above. The earlier fix of [CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md) restored
trunk heights of 31 of 250 reduced flora meshes and was judged by height ratios, not by pictures of each tree.

## Reproduction

Always at the three spots above (the model is the same everywhere it is placed).

## Repair

None yet. Proposed direction (maintainer's idea, decided as the direction to evaluate): looking at a 3D tree from
above, cut it into slices, as some PlayStation rally games did, and do that for many trees, existing sprite trees
included.

- Crossed vertical planes through the trunk (two planes, four slices), each textured with the tree's own outline
  rendered from the original mesh, transparent pixels kept (the sprite shape rule: the outline survives).
- Quake's oriented sprites (a sprite drawn as a fixed plane in the world, transparent pixels skipped) draw this
  without new drawing code. The recipe side exists: `tools/visual_recipes.py`, `prepare_sprite_replacements`.
- Apply it to the `flora_bc_tree` family first, then evaluate it for the existing sprite trees.
- Alternative: angle impostors, each tree pre-rendered from the original mesh from 8 directions with the alpha
  outline kept, the engine picking the frame by the view angle relative to the placement's yaw; Quake sprite
  drawing does the rest, only the angle pick is new engine code. The project tried eight-view scenery impostors
  in A500 v0.0.7, which were parked as too slow on an A500 (see the optimisation history), and the distant-terrain
  notes mention angle impostors for vegetation.
- Before either becomes a default: A/B against the current mesh and the original game in headless OpenMW at the
  same poses (headlamp off, plus a clip), and a like-for-like cost comparison (what each variant loads and draws).

Island-wide check to do first (rule: think in scale): list every `flora_bc_tree_*` mesh and mark which come out as
a pyramid with a box; the table above gives the triangle counts, the models' bounding boxes are still to be read.

## Verification

None yet. Done means: the island-wide list, the three pinned spots checked in game with a headlamp-off still and a
clip each, an OpenMW reference at the same poses, and the frame cost measured against the current mesh.

## Prevention

A look check for every reduced flora mesh: render the reduced model from the side and from above beside the
original, and fail on a crown that collapses to a flat slab.

## Related

TREE-PILLAR-28 and TREE-VIEW-FLOAT-38 (sprite trees), HORIZON-FLORA-SPRITES-32 (the sprite shape rule),
[CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md),
[CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md).

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Object placement and in-game geometry (`placement-geometry`). Placed objects match the original (OpenMW A/B at the same pose). See [families](README.md#families).

- [ARK-PUZZLE-BOX-NO-FOCUS-74](ARK-PUZZLE-BOX-NO-FOCUS-74.md): The Dwemer puzzle box on a Dwemer bookshelf in Arkngthand cannot be focused: the line to it meets the shelf before it, although the box shows on the shelf's open lower board
- [AW-20260928-03](AW-20260928-03.md): Silt Strider landing geometry
- [AW-20260928-04](AW-20260928-04.md): Invisible barriers across plank
- [AW-20260928-06](AW-20260928-06.md): Player can leave pier and become stranded
- [AW-20260928-11](AW-20260928-11.md): Census missing floor and wall / falling into void
- [AW-20260928-20](AW-20260928-20.md): Census clipped outside room near captain wing
- [BALMORA-FLAMES-IN-SKY-51](BALMORA-FLAMES-IN-SKY-51.md): Four fire sprites in Balmora with no fire under them: two float in the air, two stand on the ground
- [BC-TREE-74609-FLOATING-67](BC-TREE-74609-FLOATING-67.md): A Bitter Coast tree near cell -2,-8 is drawn above the ground while its collision reaches the ground
- [CENSUS-BACK-TABLE-NOT-DRAWN-58](CENSUS-BACK-TABLE-NOT-DRAWN-58.md): The back-room table of the Census and Excise Office is not drawn
- [CENSUS-ENTITIES-30](CENSUS-ENTITIES-30.md): Census Office objects misplaced (upright rug, ceiling hole, tapestry)
- [CHIM-AZURA-DWEMER-RUIN-SHAPES-43](CHIM-AZURA-DWEMER-RUIN-SHAPES-43.md): A Dwemer ruin at Azura's Coast is drawn in the wrong shape
- [CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md): Plant or tree pieces hang in the air at Azura's Coast (cell 16,7)
- [CHIM-DAGOTH-UR-RUIN-CYLINDER-44](CHIM-DAGOTH-UR-RUIN-CYLINDER-44.md): Graphics translation glitch at Dagoth Ur: the blight cloud whirlwind (nested translucent cylinders) is drawn solid and still
- [CHIM-TERRAIN-ROCK-EXEMPT-38](CHIM-TERRAIN-ROCK-EXEMPT-38.md): Terrain-named placed rocks bypass experimental buried-surface clipping
- [CONVERTER-ROOT-ROTATION-30](CONVERTER-ROOT-ROTATION-30.md): Converter applied NIF root-node rotation to placed meshes
- [COURTYARD-ARRIVAL-STUCK-66](COURTYARD-ARRIVAL-STUCK-66.md): Arriving in the census courtyard from the back room, the player was once stuck in solid: twenty "player is stuck" lines and two moves out
- [CREATURE-FLOATING-62](CREATURE-FLOATING-62.md): A scrib in the wilderness floats above the terrain
- [DOOR-ARRIVAL-INSIDE-ACTOR-66](DOOR-ARRIVAL-INSIDE-ACTOR-66.md): Coming back out of the census office onto the Seyda Neen street after a kill, the player arrives inside the guard who has walked to the door and stays stuck
- [OIL-POOL-SURFACE-STATIC-72](OIL-POOL-SURFACE-STATIC-72.md): Sotha Sil's hot oil pools are drawn as one still baked texture with a ripple, without the original's two drifting layers
- [PIER-CENSUS-DOOR-PLAYER-STUCK-69](PIER-CENSUS-DOOR-PLAYER-STUCK-69.md): On the Seyda Neen pier the player can end up standing in a solid by the census office door: for a few seconds in some opening journeys, for good in one play session
- [PORT-ROCK-ROTATION-23](PORT-ROCK-ROTATION-23.md): A rock by the Seyda Neen port was converted with the wrong rotation
- [PRISON-SHIP-FLOOR-STUCK-67](PRISON-SHIP-FLOOR-STUCK-67.md): On the prison ship the player gets stuck on a floor tile that stands out of the hold floor
- [ROCK-FLORA-SURFACE-29](ROCK-FLORA-SURFACE-29.md): Angular rock-like surfaces newly appearing in Bitter Coast
- [ROOM-EMPTY-PERSON-STANDS-HIGH-67](ROOM-EMPTY-PERSON-STANDS-HIGH-67.md): A person in a room without scenery stays at his placed height, about 80 units above the floor
- [ROOM-GROUND-STEEP-ICE-66](ROOM-GROUND-STEEP-ICE-66.md): With Bloodmoon selected, the image stage stopped on one Hound of Hircine in the Mortrag Glacier Inner Ring: its feet stand on a steep part of the converted ice floor
- [ROOM-SHIFT-ACTOR-ANCHOR-72](ROOM-SHIFT-ACTOR-ANCHOR-72.md): In 267 rooms the placed items, the item aim and script positions are offset by the height a scripted actor or effect was moved to, and in Vivec, Redoran Temple Shrine by 4096 units
- [SHACK-VISIBILITY-29](SHACK-VISIBILITY-29.md): Indrele Rathryon shack front walls missing
- [SOL-SEA-INVISIBLE-BLOCKER-68](SOL-SEA-INVISIBLE-BLOCKER-68.md): An object in Solstheim's eastern waters is not drawn but still stops a player walking on the water
- [VIVEC-CITY-FRAME-EDGE-WALLS-69](VIVEC-CITY-FRAME-EDGE-WALLS-69.md): The Vivec city map is closed by invisible walls at its edge, so a player who arrives in Vivec or Ebonheart by travel cannot leave the city on foot, swimming or levitating
- [VODUNIUS-HOUSE-HOLES-23](VODUNIUS-HOUSE-HOLES-23.md): Visibility holes in Vodunius Nuccius' house in Seyda Neen
- [WEDGE-TRAP-24](WEDGE-TRAP-24.md): wedge1: the player is trapped at -225,348,131
- [WORLD-SHORE-OPEN-GEOMETRY-38](WORLD-SHORE-OPEN-GEOMETRY-38.md): Shoreline objects show large open sections and thin disconnected edges

Related bugs in other categories:

- [CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md): Two Bitter Coast CHIM frames over the heap zone after the trunk shape guard
- [HARVEST-HYPHA-FACIA-FLOATING-65](HARVEST-HYPHA-FACIA-FLOATING-65.md): In Seyda Neen a Hypha Facia mushroom that grows on a tree's side floats in the air
- [TREE-PILLAR-28](TREE-PILLAR-28.md): Sprite-tree roots extend into unintended striped pillars
- [TREE-VIEW-FLOAT-38](TREE-VIEW-FLOAT-38.md): Sprite tree appears detached from terrain from particular viewing directions

<!-- END GENERATED CATEGORY -->
