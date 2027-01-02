# COURTYARD-ARRIVAL-STUCK-66: Arriving in the census courtyard from the back room, the player was once stuck in solid: twenty "player is stuck" lines and two moves out

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 9 December 2026, in v0.0.72 |
| Last checked | 28 November 2026 16:52 UTC, in v0.0.69, a report |
| Status reason | Not seen or checked since v0.0.69 (10 releases); the last look: a sighting, 28 November 2026. Its last fix step: shipped, v0.0.72-dev5 (ea483f8a5, build 2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8), 5 December 2026. |
| Filed | By a build check, on 15 November 2026, time not recorded, in v0.0.66-dev4 |
| Closed | Not closed |
| Where | Seyda Neen, the census courtyard (maps/sncourt-chim.chim), the arrival from door 119665 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 15 November 2026, in v0.0.66-dev2 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.66-dev2 (last seen) |
| Severity | low: the player is moved out and can go on; it was seen once in two arrivals |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | Doors and load doors (`doors-travel`) |
| Playtest version | 2026_11_14_v0.0.66-dev2_full-v0.0.66-dev2_3988c6e |
| From commit | source and engine 3988c6e |
| CHIM engine version | none: legacy engine |
| Platform or emulator | FS-UAE 3.1.66, JIT, A1200 68040 preset, 32 MB Fast |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev5 (3dbf7902, after v0.0.72-dev4) | 2026-12-05 | gate 15741 | a special map's boundary walls hold the player alone: residents and creatures pass them and walk their own path grid routes, so no body is held in a wall; the stuck search names the body it checks (player or not) |
| shipped | the v0.0.72-dev5 snapshot build | v0.0.72-dev5 (ea483f8a5, build 2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8) | 2026-12-05 17:18 +0200 | the delivered build's commit ea483f8a5 holds the fix commit 3dbf7902 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-15 | v0.0.66-dev4 | filed | - | - | - | - | a build check | - |
| 2026-11-15 | v0.0.66-dev2 | noticed | 2026_11_14_v0.0.66-dev2_full-v0.0.66-dev2_3988c6e | - | - | - | test | - |
| 2026-11-28 18:52 +0200 | v0.0.69 | seen again | - | - | - | - | - | Seen again in the opening journeys of the delivered builds: in 10 of the 15 from v0.0.68-dev8 to v0.0.69 the console prints between 1 and 120 player-stuck lines while the census courtyard is loaded, on the way out to it and back; the ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-15: reported in v0.0.66-dev2
- 2026-11-28 18:52 +0200: seen again in v0.0.69: Seen again in the opening journeys of the delivered builds: in 10 of the 15 from v0.0.68-dev8 to v0.0.69 the console prints between 1 and 120 player-stuck lines while the census courtyard is loaded, on the way out to it and back; the ...
- 2026-12-05: fixed in source: a gated commit, v0.0.72-dev5 (3dbf7902, after v0.0.72-dev4); gate 15741: a special map's boundary walls hold the player alone: residents and creatures pass them and walk their own path grid routes, so no body is held in a wall; the stuck search names the body it checks (player or not)
- 2026-12-05 17:18 +0200: shipped: the v0.0.72-dev5 snapshot build, v0.0.72-dev5 (ea483f8a5, build 2026_12_05_v0.0.72-dev5_full-v0.0.72-dev5_ea483f8); the delivered build's commit ea483f8a5 holds the fix commit 3dbf7902 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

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

<!-- END GENERATED CATEGORY -->
