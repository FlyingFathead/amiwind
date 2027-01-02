# WORLD-SHORE-OPEN-GEOMETRY-38: Shoreline objects show large open sections and thin disconnected edges

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.41 (date not recorded) |
| Last checked | 12 October 2026, in v0.0.38-dev2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.38-dev2 (41 releases); the last look: first noticed, 12 October 2026. |
| Filed | By the maintainer, on 13 October 2026, time not recorded, in v0.0.38 |
| Closed | Not closed |
| Where | Shoreline cells 6,16 and 6,15; exact HUD poses in report |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 12 October 2026, in v0.0.38-dev2 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.38-dev2 (last seen) |
| Severity | high: Maintainer-visible world or movement defect requiring location-specific reproduction. |
| Family | Object placement and in-game geometry (`placement-geometry`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| Playtest version | v0.0.38-dev2 (visible screenshot label) |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | Version visible; exact installed binary and map hashes not supplied. |
| Platform or emulator | unknown (Emulator not identified.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-12: reported in v0.0.38-dev2
- 2026-10-12: BUILD-LAVA-CORE-BOUNDS-38: WORLD-SHORE-OPEN-GEOMETRY-38, 12 October 2026: preserved additional maintainer shoreline poses and repeated-model hypothesis.
- 2026-10-13: STAIRS-MOLAG-ACCESS-38: WORLD-SHORE-OPEN-GEOMETRY-38: 13 October 2026: reconciled 25 maintainer screenshot(s) with evidence IDs and original hashes.
- 2026-10-14: Renewed RC2 gameplay reports: 12 October 2026 — HORIZON-HOLES-31: added the cell 0,17 distant-terrain reproduction sequence and Land Fill Independence v1 candidate.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Maintainer evidence reconciliation, 13 October 2026](#maintainer-evidence-reconciliation-13-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom
Maintainer reports broken shoreline objects and missing textures. Two screenshots show broad open-looking sections, thin edges and background visible through the objects. Texture loss versus omitted faces, orientation or visibility is not yet isolated.

## Where
Cell 6,16: global 55749,131690,154, heading 64, pitch -5. Cell 6,15: global 56812,129390,697, heading 163, pitch -13. Both are dev2 maintainer screenshots.

An additional dev2 screenshot supplied on 12 October 2026 shows similar open
sections at cell 6,15: global 56635,125560,1862, heading 226, pitch -4.
The cause is not established by the additional view.

## How it happened
Unknown. Maintainer evidence is preserved; no independent reproduction or cause yet.

## Why it was not caught
No matched native acceptance receipt covers these exact poses. Build-time checks
and other converted cells do not establish correctness at this location.

## Reproduction
Identify original placed reference and model IDs at both poses. Capture matched OpenMW and native views, audit face winding, texture lookup, model bounds and visibility, then test collision separately. Read the existing AmiQuake surface and model drawing paths before designing a repair.

The maintainer reports repeated shapes and longstanding gaps since rocks were
separated from the topomap. A 153-model diagnostic found original material-rim
vertex loss in 129 production reductions; boundary locking retained every
measured rim vertex. This is a lead, not proof of an open seam or a repaired
view. Original openings, source transforms and the exact visible model still
need comparison. See [the rock investigation](../WHAT_ARE_ROCKS.md#v0038-investigation-repeated-shoreline-rock-gaps).

## Repair
Pending diagnosis. Preserve the reported scene and distinguish a proposed
repair from verified package behavior and maintainer acceptance.

## Verification
Maintainer-reported in v0.0.38-dev2 on 12 October 2026. No repaired package,
matched comparison or acceptance. Screenshot coordinates are copied from HUD.

On 12 October, an original OpenMW reference near global 46864,132139,155
(cell 5,16, heading 129, noon) showed continuous rock faces. The maintainer identified
the difference as further evidence of stitching problems. This supports the
conversion investigation, but the camera is not yet matched: measured eye height
was about 228.6 and the base pitch readback was zero despite requested extra tilt.
It does not establish the precise cause or a repaired result.

The dev2 terrain and partition manifests route all 17 additional reported poses
across cells 3,15; 4,16; 5,16; 6,15; 6,16; 7,15 and 7,16 to legacy BSP maps.
These receipts identify the intended build path; they do not identify the exact
bytes installed by the maintainer or the specific visible rock reference.

## Prevention
Additional maintainer evidence on 12 October in v0.0.38-dev2: thin bright openings
cross several dark rock silhouettes at global 4222,148957,1765, local
31,-648,57, cell 0,18, heading 309, pitch -20, time 08:41. This extends the
reproduction set; it does not identify the mesh or establish that the sampled
boundary-reduction mismatch is the cause of each visible opening. Preserve the
original image and obtain the matched original view and source reference IDs.

Add the confirmed reproduction to cell-level native and source-reference
coverage. Keep missing assets, collision and visibility findings separate.


## Maintainer evidence reconciliation, 13 October 2026

The following maintainer screenshot evidence was visually reviewed. Original images
remain in the private evidence archive; identifiers bind this report to those
originals. This records reported symptoms and comparison controls, not a repair
or runtime acceptance. Missing build or pose information remains unknown.

- `OWNER-20261012-171124`: SHA-256 `51418e4623116e8a04e437071bdf4176f4a328ce6ea6a5acf364de821ebd45c3`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-171206`: SHA-256 `495b5902b899057b84aaf7c1c7f5ee4f7c56e26e1ab729f4c7fe8275b4e58b98`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-171450`: SHA-256 `3ca6a21bb9ca3d35b7b228bb312d946de8fcda2d6f41a4842817e4fca315cda8`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172147`: SHA-256 `e2cef2f462e1cd276a01675b9a18aae310043247cfe72d8b5b26302702d9d9b8`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172443`: SHA-256 `53fc48619c1733445d27abc180bf04c51a82d2895a746afbbaf033e7da355ac1`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172533`: SHA-256 `272c64b20754ee12ab2320a443be951e8d3a59a8e47b4f63a3ff8ab22759dd83`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172606`: SHA-256 `59b18984e217c8b72300ceded822155ece6bf151df67f2179e8058e3e23ad2c3`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172630`: SHA-256 `ffa716b1f550311455fad81601356b443484cbf90e108a603046765b0787fbd8`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172723`: SHA-256 `284fbadd60d2fe567ac07089eeb089a7e96c68d566f8d69b8245342bb0e79518`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172801`: SHA-256 `17696a82bc0ceb5e9111ae48e691cc8b524521c1319a50f05cc6073767c943d1`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172929`: SHA-256 `b6d3eb64cc246dae63376462dc771c54e2be97b299c0956a16f45edd9005abb0`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-172949`: SHA-256 `52e06d9f6dea7de41537d90db0ee478f6fdb612484d0d61c74d6b3dd15087696`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173013`: SHA-256 `31855b85c3444d0d96b1fc6c9e355823a74f3da9579d812ebe5fa69db1204ce5`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173045`: SHA-256 `0ae573b9b3a9705bfa49e37adea10a6ab12fbbdf2fe3cdae200e52c3d035a7b5`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173403`: SHA-256 `263fddfe8dc1f3f08f8d9f61e1ebd8cea1ce1c3b6b84df4fbdaecd2f44fefd81`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173452`: SHA-256 `ab797f65dabfb50cb5aaa3d8f003bbe4b5984c080c1e0bd979232fee8852cf9d`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173506`: SHA-256 `cd493a299ad87638b8cea0a0848e298bb0001682963aae43a7ab9497332ba0df`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173518`: SHA-256 `f7e70c3aa32b17b3df5557784109f96960e3410e7143e7f1e265837c2267e484`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173658`: SHA-256 `99a47bcd57b3b08dfd4c90c4c2ad657949a01902d738b4dd3d4f409ecd3ac07b`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173739`: SHA-256 `636f29bb8f21a5d2112b8bf1cd85552c0ba0787b190fb4cab74338ae7ea4b231`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-173814`: SHA-256 `39b120edacfaa182a933f3621c93bfbba66c363504aa9a3f63e6544b5d62eebe`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-180435`: SHA-256 `4e202003d2e35002397cfe1cb8cb9025d70204bc1e130934a047c1fb3648fcfa`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-180628`: SHA-256 `dc9764e7668ad18483cb6eeab535470f7b0c822c977298505528ec60cb6c818e`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-181153`: SHA-256 `5a74e1549bc192cbf1055a03f77e0af103bfbb6d3ea0a67a0345a6c774d305d2`. Screenshot association checked; no repair or behavioral acceptance inferred.
- `OWNER-20261012-183402`: SHA-256 `3095dfb3b73f234d27937f93eb1bac92acd63d1031ec35cc291f1f5945299b33`. Screenshot association checked; no repair or behavioral acceptance inferred.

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
- [ROOM-SHIFT-ACTOR-ANCHOR-72](ROOM-SHIFT-ACTOR-ANCHOR-72.md): In 267 rooms the placed items, the item aim and script positions are offset by the height a scripted actor or effect was moved to, and in Vivec, Redoran Temple Shrine by 4096 units
- [SHACK-VISIBILITY-29](SHACK-VISIBILITY-29.md): Indrele Rathryon shack front walls missing
- [SOL-SEA-INVISIBLE-BLOCKER-68](SOL-SEA-INVISIBLE-BLOCKER-68.md): An object in Solstheim's eastern waters is not drawn but still stops a player walking on the water
- [VIVEC-CITY-FRAME-EDGE-WALLS-69](VIVEC-CITY-FRAME-EDGE-WALLS-69.md): The Vivec city map is closed by invisible walls at its edge, so a player who arrives in Vivec or Ebonheart by travel cannot leave the city on foot, swimming or levitating
- [VODUNIUS-HOUSE-HOLES-23](VODUNIUS-HOUSE-HOLES-23.md): Visibility holes in Vodunius Nuccius' house in Seyda Neen
- [WEDGE-TRAP-24](WEDGE-TRAP-24.md): wedge1: the player is trapped at -225,348,131

Related bugs in other categories:

- [INLAND-SHORE-29](INLAND-SHORE-29.md): v0.0.29-dev1: Angular/jagged inland shoreline

<!-- END GENERATED CATEGORY -->
