# CHIM-DAGOTH-UR-RUIN-CYLINDER-44: the Dagoth Ur blight cloud whirlwind is drawn solid and still

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## Reported 4 times before the fix

- Reported with v0.0.44-dev1 at 2026-10-19 15:17 +0300: third screenshot, global 20178 71745 17371: curved swept sheets around the crater; maintainer suspects animated graphics layers
- Reported with v0.0.44-dev1 at 2026-10-19 15:18 +0300: the inspect pick cannot select the sheets: no collision, which fits an effect layer rather than a ruin piece
- Reported with v0.0.44-dev1 at 2026-10-19 15:20 +0300: maintainer, from modding and playing the original through: a graphics layer meant to be something else, like a whirlwind (animated ash swirl)
- Reported with v0.0.62-dev1 at 2026-11-07 19:20 +0200: Seen again in v0.0.62-dev1: the blight-cloud whirlwind at Dagoth Ur is drawn as a big solid brown shape.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 10 November 2026, in v0.0.63 |
| Last checked | 7 November 2026 17:20 UTC, in v0.0.62-dev1, a report |
| Status reason | Fixed in v0.0.63; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, in `docs/bugs/bugs.json`. |
| Filed | By the maintainer, on 20 October 2026, time not recorded, in v0.0.45 |
| Closed | By someone not recorded, on 10 November 2026, time not recorded, in v0.0.63; the maintainer's approval not recorded; fixed |
| Where | Dagoth Ur, cell 2,8: CHIM placement 174155, x/ex_dwrv_ruin20 tilted copy, ref 210906 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 19 October 2026, in v0.0.44-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.63 |
| Severity | medium: a large wrong shape at a key place of the main quest |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | Placed objects (`world-objects`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_19_v0.0.44-dev1_full-batch5-try6_793d7c14 |
| From commit | source 793d7c1, engine 793d7c1, CHIM world 793d7c1 |
| CHIM engine version | CHIM 0.2.1, engine 793d7c1, world format 0.7 |
| Platform or emulator | FS-UAE |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-19 | v0.0.44-dev1 | noticed | 2026_10_19_v0.0.44-dev1_full-batch5-try6_793d7c14 | - | - | - | maintainer | - |
| 2026-10-19 15:17 +0300 | v0.0.44-dev1 | seen again | - | - | - | - | - | third screenshot, global 20178 71745 17371: curved swept sheets around the crater; maintainer suspects animated graphics layers |
| 2026-10-19 15:18 +0300 | v0.0.44-dev1 | seen again | - | - | - | - | - | the inspect pick cannot select the sheets: no collision, which fits an effect layer rather than a ruin piece |
| 2026-10-19 15:20 +0300 | v0.0.44-dev1 | seen again | - | - | - | - | - | maintainer, from modding and playing the original through: a graphics layer meant to be something else, like a whirlwind (animated ash swirl) |
| 2026-10-20 | v0.0.45 | filed | - | - | - | - | the maintainer | - |
| 2026-11-07 19:20 +0200 | v0.0.62-dev1 | seen again | - | - | - | - | - | Seen again in v0.0.62-dev1: the blight-cloud whirlwind at Dagoth Ur is drawn as a big solid brown shape. |
| 2026-11-10 | v0.0.63 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-19: reported in v0.0.44-dev1
- 2026-10-19 15:17 +0300: seen again in v0.0.44-dev1: third screenshot, global 20178 71745 17371: curved swept sheets around the crater; maintainer suspects animated graphics layers
- 2026-10-19 15:18 +0300: seen again in v0.0.44-dev1: the inspect pick cannot select the sheets: no collision, which fits an effect layer rather than a ruin piece
- 2026-10-19 15:20 +0300: seen again in v0.0.44-dev1: maintainer, from modding and playing the original through: a graphics layer meant to be something else, like a whirlwind (animated ash swirl)
- 2026-11-07 19:20 +0200: seen again in v0.0.62-dev1: Seen again in v0.0.62-dev1: the blight-cloud whirlwind at Dagoth Ur is drawn as a big solid brown shape.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.62 (8 November 2026)._

<!-- contents start -->
## Contents

- [Reported 4 times before the fix](#reported-4-times-before-the-fix)
- [Timeline](#timeline)
- [Status: 8 November 2026](#status-8-november-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 8 November 2026

Cause found on 19 October 2026 (below). Seen again in v0.0.62-dev1. First step on the v0.0.63 line: the cloud is
left out of the CHIM world (Repair); not yet in a build, not yet checked in game.

## Symptom

At Dagoth Ur, a black-brown cylinder wall surrounds an area that is open in the original game.

## Where

Red Mountain region, Dagoth Ur, cell 2,8 (global 20610 70041 15553). The inspect pin names CHIM placement 174155,
mesh `x/ex_dwrv_ruin20`, a tilted copy (the model name carries a tilt), CHIM model 15864, source reference 210906.

## How it happened

Found 19 October 2026: the sheets are the activator "blight cloud" (`f/active_blight_large.nif`) that the original
places in cell 2,8: about a dozen nested cylinders textured `Tx_Dagoth_cloud02`, each with a material alpha of 0.0
to 0.4, together about 6,400 by 5,600 by 6,700 units around Dagoth Ur, with no collision. In the original they are
transparent and animated, a whirlwind; the converter draws them solid and still. The pinned ruin piece only sat
behind them. Earlier guess, kept for the record: The piece is a tilted copy: CHIM stores a copy of a mesh for each tilt it is placed with. The West Gash
rock the player gets stuck on ([TERRAIN-TRAP-29](TERRAIN-TRAP-29.md)) is also a tilted copy, and the rocks that do
not close up ([CHIM-ROCKS-OPEN-SHELLS-43](CHIM-ROCKS-OPEN-SHELLS-43.md)) may share a cause: a wrong rotation or
scale for some tilted copies would turn a ruin piece into a large wrong shape.

## Why it was not caught

No check compares the orientation and bounds of every tilted copy with its source placement.

## Reproduction

Always: noclip to the reported position.

## Repair

First step (v0.0.63 line, 8 November 2026): the blight cloud's placements are left out of the CHIM world. The
builder reads the effect layer list `config/chim-effect-layers.json` (the model, its record, this bug and the
reason) and drops those placements from the frames that hold them, recording them in the frame's parity record
as `effect_layers_removed`; no other frame changes. The original disables the cloud with its EndGame script after
the Heart is destroyed, so leaving it out loses nothing a script needs. Step 2: a turbulence effect (a few warped,
translucent shells turning slowly) in its place, measured on the Pi 4B.

Earlier plan, kept for the record: compare this copy's rotation and bounds with the source placement and with OpenMW at the same pose; if the
tilt is wrong, fix it in the shared converter, then audit every tilted copy on the island.

## Verification

To do: OpenMW and AmiWind stills at the same pose, and the island-wide audit with no tilted copy off.

## Prevention

To do: the tilted-copy audit kept as a check in the CHIM stage.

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
- [CHIM-BC-TREE-PYRAMID-BOX-47](CHIM-BC-TREE-PYRAMID-BOX-47.md): Bitter Coast trees (flora_bc_tree family) look like a pyramid trunk with a flat box floating above it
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

- [CHIM-ROCKS-OPEN-SHELLS-43](CHIM-ROCKS-OPEN-SHELLS-43.md): Several rock meshes on CHIM do not close up: open faces where the rock should be solid
- [TERRAIN-TRAP-29](TERRAIN-TRAP-29.md): v0.0.29-dev1: Player reportedly stuck on rocks beside structures

<!-- END GENERATED CATEGORY -->
