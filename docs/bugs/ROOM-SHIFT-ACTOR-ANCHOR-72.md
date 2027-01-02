# ROOM-SHIFT-ACTOR-ANCHOR-72: In 267 rooms the placed items, the item aim and script positions are offset by the height a scripted actor or effect was moved to, and in Vivec, Redoran Temple Shrine by 4096 units

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 December 2026, in v0.0.75 |
| Last checked | 7 December 2026, in v0.0.72-dev7, in play, the fault not seen (time not recorded) |
| Status reason | Not seen or checked since v0.0.72-dev7 (7 releases); the last look: a confirmation (confirmed in play), 7 December 2026. Its last fix step: shipped, v0.0.72-dev8 (8a34799a8, build 2026_12_08_v0.0.72-dev8_full-v0.0.72-dev8_8a34799), 8 December 2026. |
| Filed | By a worker, on 7 December 2026 at 14:29 UTC, in v0.0.72-dev7 |
| Closed | Not closed |
| Where | engine/aga/src/aw_mwhost.c attach_map (the room frame) and its users: drawn placed items, the focus box, GetPos, script placements, sound markers, the water level; seen on the Heart Ring (ref 425530) in Dagoth Ur, Facility Cavern, drawn and aimed at 1175 969 3518 instead of 1175.5 969.2 3533.2 |
| Map | `ri71c3339d8b` (interior, the base game; map file `maps/ri71c3339d8b.chim`) |
| Coordinates | local 1164 968 3550; facing E 085, tilt P:75; cell Dagoth Ur, Facility Cavern; from a session report |
| First noticed | 7 December 2026, in v0.0.72-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.72-dev7 (last seen) |
| Severity | high: Items in 267 rooms are drawn and aimed at up to 49 map units from their recorded places (below, above or beside them, by the image's files; in play seen only for the Heart Ring so far); in the Facility Cavern the Heart Ring lies 15 units under the floor, out of reach, so the main quest cannot end. |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | Interiors (`interiors`) |
| Playtest version | v0.0.72-dev7 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | fs-uae |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev8 (125d8a41c, branch v0.0.72-ringreach) | 2026-12-07 | tests/test_room_frame.py in gate 16943 (passed): the engine's own room attach run natively on five rooms of the v0.0.72-dev7 image | A room map's frame now comes from the room's row of the compiled cell table: Dagoth Ur, Facility Cavern, the Census and Excise Office and the Library of Vivec at 0, Vivec, Redoran Temple Shrine at -4096 and Vivec, Arena Waistworks at -4608 map units; the Heart Ring lies on the cavern's entrance floor within reach; the first scripted object is used only by a file without that table |
| confirmed in play | a scripted session | v0.0.72-dev7 image with the engine of 125d8a41c (gate 16943) | 2026-12-07 | a scripted emulator session at 32 MB Fast, the same eyes before (the v0.0.72-dev7 engine) and after (the change's engine), in Dagoth Ur, Facility Cavern, Vivec, Redoran Temple Shrine, the Balmora Temple, the Eight Plates, the Vivec Guild of Mages and the Library of Vivec, with stills and the aim readout | with the change's engine the Heart Ring lies on the cavern floor, is focused at 34 units and is taken by aim (the old engine left it 15 units short of the reach); in the shrine, offset by 4096 units before, the shelf items are drawn on the shelf and focused by aim; every room took its frame from the cell table |
| shipped | the v0.0.72-dev8 snapshot build | v0.0.72-dev8 (8a34799a8, build 2026_12_08_v0.0.72-dev8_full-v0.0.72-dev8_8a34799) | 2026-12-08 05:39 +0200 | the delivered build's commit 8a34799a8 holds the fix commit 125d8a41c (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-07: reported in v0.0.72-dev7
- 2026-12-07: fixed in source: a gated commit, v0.0.72-dev8 (125d8a41c, branch v0.0.72-ringreach); tests/test_room_frame.py in gate 16943 (passed): the engine's own room attach run natively on five rooms of the v0.0.72-dev7 image: A room map's frame now comes from the room's row of the compiled cell table: Dagoth Ur, Facility Cavern, the Census and Excise Office and the Library of Vivec at 0, Vivec, Redoran Temple Shrine at -4096 and Vivec, Arena Waistworks at -4608 ...
- 2026-12-07: confirmed in play: a scripted session, v0.0.72-dev7 image with the engine of 125d8a41c (gate 16943); a scripted emulator session at 32 MB Fast, the same eyes before (the v0.0.72-dev7 engine) and after (the change's engine), in Dagoth Ur, Facility Cavern, Vivec, Redoran Temple Shrine, the Balmora Temple, the Eight Plates, the Vivec Guild of Mages and the Library of Vivec, with stills and the aim readout: with the change's engine the Heart Ring lies on the cavern floor, is focused at 34 units and is taken by aim (the old engine left it 15 units short of the reach); in the shrine, offset by 4096 units before, the shelf items are drawn on the ...
- 2026-12-08 05:39 +0200: shipped: the v0.0.72-dev8 snapshot build, v0.0.72-dev8 (8a34799a8, build 2026_12_08_v0.0.72-dev8_full-v0.0.72-dev8_8a34799); the delivered build's commit 8a34799a8 holds the fix commit 125d8a41c (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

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
- [SHACK-VISIBILITY-29](SHACK-VISIBILITY-29.md): Indrele Rathryon shack front walls missing
- [SOL-SEA-INVISIBLE-BLOCKER-68](SOL-SEA-INVISIBLE-BLOCKER-68.md): An object in Solstheim's eastern waters is not drawn but still stops a player walking on the water
- [VIVEC-CITY-FRAME-EDGE-WALLS-69](VIVEC-CITY-FRAME-EDGE-WALLS-69.md): The Vivec city map is closed by invisible walls at its edge, so a player who arrives in Vivec or Ebonheart by travel cannot leave the city on foot, swimming or levitating
- [VODUNIUS-HOUSE-HOLES-23](VODUNIUS-HOUSE-HOLES-23.md): Visibility holes in Vodunius Nuccius' house in Seyda Neen
- [WEDGE-TRAP-24](WEDGE-TRAP-24.md): wedge1: the player is trapped at -225,348,131
- [WORLD-SHORE-OPEN-GEOMETRY-38](WORLD-SHORE-OPEN-GEOMETRY-38.md): Shoreline objects show large open sections and thin disconnected edges

Related bugs in other categories:

- [FOCUS-REACH-ITEM-ORIGIN-58](FOCUS-REACH-ITEM-ORIGIN-58.md): The focus box measures the reach to an item's origin, not to its nearer surface as the original does

<!-- END GENERATED CATEGORY -->
