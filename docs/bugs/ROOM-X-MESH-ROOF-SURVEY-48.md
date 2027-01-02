# ROOM-X-MESH-ROOF-SURVEY-48

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026, in v0.0.76-dev3, a test, the fault not seen (time not recorded) |
| Status reason | Not seen or checked since v0.0.76-dev3 (3 releases); the last look: a confirmation (confirmed by a test), 24 December 2026. Its last fix step: shipped, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee), 25 December 2026. |
| Filed | By the developer, on 24 October 2026, time not recorded, in v0.0.48 |
| Closed | Not closed |
| Where | room collision of 57 meshes/x models (config/collision-room-roof.json) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 23 October 2026, in v0.0.48-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.48-dev2 (last seen) |
| Severity | medium: a player or resident in such a room stands on an invented slope over the floor |
| Family | Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`) |
| Feature | Interiors (`interiors`) |
| Playtest version | 2026_10_23_v0.0.48-dev2_dev2-try10_96f4928a |
| From commit | source 96f4928, engine 96f4928, CHIM world 96f4928 |
| CHIM engine version | CHIM 0.2.1, engine 96f4928, world format 0.12 |
| Platform or emulator | not in game (measured on the converter's collision pieces) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a worker's commit on branch v0.0.76-roofrule | v0.0.76-roofrule (b8e782474) | 2026-12-23 | tests/test_room_roof.py RoomRoofListing and SurveyedRoofMeshes: fail on c24607da1's table for all nine meshes, pass with the rows | Nine surveyed meshes are listed for the room roof rule (fort05, bridge00, molagbal, mehrunesdagon, pillar_03, azura, redwall_b_01, terrain_volcano, vivec_h_15): closed floor points 18,169 -> 439 over 61 placements in 36 rooms, +2,924,776 bytes over 45 room models, the least 32 MB headroom left 11,740,156 bytes. Not listed, no measured walk change: fort05_half (walked in its 5 rooms), ruin60, redwall_b_02, redwall_corner_01, vivec_h_05. Every room batch unit re-keys, so it goes into dev4. Not yet seen in play. |
| confirmed by a test | developer | v0.0.76-dev3 (the try3 build, source 31a9c924a3) | 2026-12-24 | b8e782474 is an ancestor of 0caa78b496. tests.test_room_roof: 18 OK, 4 skipped without a room run; with AW_LOCALROUTE_ROOM set to the try3 run: SurveyedRoofMeshes.test_the_listing_takes_the_pieces_off_their_floors OK. The local-route test was not run (it drives the route planner, a walk). Seen in play is still to come. | Status stays fixed in source until seen in play. |
| shipped | the v0.0.76 release build | v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee) | 2026-12-25 06:03 +0200 | the delivered build's commit 5f696ee31 holds the fix commit b8e782474 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-23 | v0.0.48-dev2 | noticed | 2026_10_23_v0.0.48-dev2_dev2-try10_96f4928a | - | - | - | developer | - |
| 2026-10-24 | v0.0.48 | filed | - | - | - | - | the developer | - |
| 2026-12-23 15:18 +0200 | v0.0.76-dev2 | seen again | 2026_12_23_v0.0.76-dev2_full-v0.0.76-dev2-try2_84e7854 | `ri0affe0bf72` (interior, the base game; map file `Morrowind.esm`) | global -872 2624 1424; local -218 656 356; facing NE 024, tilt P:0; cell Arkngthand, Hall of Centrifuge; from a session report | - | developer | Hall of Centrifuge, Arkngthand: the Dwemer bridge blocked the way out, with five of its convex parts rising above the walkway higher than a player can step. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-23: reported in v0.0.48-dev2
- 2026-12-23: fixed in source: a worker's commit on branch v0.0.76-roofrule, v0.0.76-roofrule (b8e782474); tests/test_room_roof.py RoomRoofListing and SurveyedRoofMeshes: fail on c24607da1's table for all nine meshes, pass with the rows: Nine surveyed meshes are listed for the room roof rule (fort05, bridge00, molagbal, mehrunesdagon, pillar_03, azura, redwall_b_01, terrain_volcano, vivec_h_15): closed floor points 18,169 -> 439 over 61 placements in 36 rooms, +2,924,776 ...
- 2026-12-23 15:18 +0200: seen again in v0.0.76-dev2: Hall of Centrifuge, Arkngthand: the Dwemer bridge blocked the way out, with five of its convex parts rising above the walkway higher than a player can step.
- 2026-12-24: confirmed by a test: developer, v0.0.76-dev3 (the try3 build, source 31a9c924a3); b8e782474 is an ancestor of 0caa78b496. tests.test_room_roof: 18 OK, 4 skipped without a room run; with AW_LOCALROUTE_ROOM set to the try3 run: SurveyedRoofMeshes.test_the_listing_takes_the_pieces_off_their_floors OK. The local-route test was not run (it drives the route planner, a walk). Seen in play is still to come.: Status stays fixed in source until seen in play.
- 2026-12-25 06:03 +0200: shipped: the v0.0.76 release build, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee); the delivered build's commit 5f696ee31 holds the fix commit b8e782474 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.48-dev2 (23 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Possibly related](#possibly-related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

Measured while fixing ROOM-PYLON-ROOF-48: of the 209 exterior (`meshes/x/`) models placed in interior cells, 58
have a convex collision piece that stands more than a step (8.5 units) over a walkable face of its own (the Vivec
canton pieces `ex_vivec_h_*`, `ex_vivec_g_*`, Daedric and Dwemer ruins, Redoran steps, rope bridges, `terrain_volcano`
and others). A player or resident on such a floor in a room stands on an invented slope over it.

## Where

The room converter's collision for those meshes (`mesh_geometry.collision_parts`); the list is in
`config/collision-room-roof.json` (`measured_not_listed`).

## How it happened

Same cause as ROOM-PYLON-ROOF-48: the convex conversion's closure measure only sees surface a hull closes at the
triangles' centres. The room converters read the RootCollisionNode of these models since 22 October 2026.

## Why it was not caught

No check measured surface the pieces cover; the v0.0.48 fix listed only the pylon, whose residents failed the actor
ground check.

## Reproduction

Run `mesh_geometry.collision_pieces` with the profile `{'roof_collision_beyond': 8.5}` on each listed mesh.

## Repair

Open. Measure the clip-node cost of the authored plates in every room that places these meshes, then list the meshes
in `config/collision-room-roof.json`.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76](ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76.md) (open): The room collision's roof rule misses a convex piece standing over a deck that other triangles of the same mesh make. Why: the rule gap left the Dwemer bridge of the survey list closing a walk; the survey measures the other listed meshes against the same rule

## Bugs in the same category

Family: Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`). Convex collision proxies invent steep faces or bury authored surfaces; Morrowind collides with authored geometry (step up 34 units, slope up to 46 degrees). Rule: follow_original_stair_rules plus a walkability gate. See [families](README.md#families).

- [BUILD-ACTOR-GATE-CHIM-FRAMES-36](BUILD-ACTOR-GATE-CHIM-FRAMES-36.md): The actor placement gate ignores CHIM frame residents: a CHIM-only build fails with no actors, and a blocked frame resident passes silently
- [BUILD-FLORA-STAIR-PLATES-BUDGET-36](BUILD-FLORA-STAIR-PLATES-BUDGET-36.md): The stair-plate collision rules raised a legacy open-world map past the BSP clip-node limit: world-flora failed on vf0779 (33,172 aggregate clipnodes > 32,767)
- [BUILD-HULL-ROUTE-BUDGET-33](BUILD-HULL-ROUTE-BUDGET-33.md): Routed standing hulls with copies overflow a legacy map's shared clipnode budget
- [BUILD-ROUTED-FLORA-RESERVE-33](BUILD-ROUTED-FLORA-RESERVE-33.md): Routed standing hulls push a legacy open-world map past the flora collision reserve: the full build stops in world-flora (vf0779)
- [BUILD-STAIR-FLAG-INERT-32](BUILD-STAIR-FLAG-INERT-32.md): The stair rule build option does nothing in v0.0.32
- [BUILD-STAIR-WALK-BRUTE-FORCE-46](BUILD-STAIR-WALK-BRUTE-FORCE-46.md): The builder walks every step of the island to find out whether its own collision can be walked, an answer the game data already holds
- [CHIM-HULL-STAIR-EDGE-33](CHIM-HULL-STAIR-EDGE-33.md): With the qbsp-compiled terrain hull on Balmora's regular ground, one flight of stairs fails at a chunk edge
- [CHIM-HULL-SURFACE-RESURVEY-48](CHIM-HULL-SURFACE-RESURVEY-48.md): The v0.0.48-dev2 build stopped at the collision surface gate in Balmora: the gate measured treads stair method 1 removed, and the hull-surface table was measured under the old collision defaults
- [CHIM-ROOM-CLIP-DRAWN-BOX-48](CHIM-ROOM-CLIP-DRAWN-BOX-48.md): A CHIM room's runtime collision skips a placement by its drawn box, and a store model's hull can reach past that box
- [CHIM-SEYDA-EXPANDED-STAIRS-40](CHIM-SEYDA-EXPANDED-STAIRS-40.md): Expanded Seyda CHIM frame fails stair walks at two original references
- [CHIM-SOLSTHEIM-HULL-SURFACE-64](CHIM-SOLSTHEIM-HULL-SURFACE-64.md): The CHIM collision surface check refuses 25 Bloodmoon meshes that are not in its measured table
- [CHIM-SOLSTHEIM-STAIR-CHECK-64](CHIM-SOLSTHEIM-STAIR-CHECK-64.md): The geometric stair check fails on three Bloodmoon meshes
- [CHIM-STAIR-COLLISION-MESH-47](CHIM-STAIR-COLLISION-MESH-47.md): Stair collision method 1: a stairway collision mesh per flight, proven by a geometric check instead of a walk
- [CHIM-STAIR-GATE-POOL-BROKEN-42](CHIM-STAIR-GATE-POOL-BROKEN-42.md): The CHIM stair gate of a whole-Vivec MiniWind stopped the build: a walk worker was killed
- [CHIM-STAIR-METHOD1-UNFIXED-48](CHIM-STAIR-METHOD1-UNFIXED-48.md): Stair collision method 1 cannot yet make 11 meshes' flights pass the geometric stair check (ships, shipwreck, silt strider, tent, Daedric ruins and four buildings)
- [CHIM-VIVEC-DOCK-WALKWAY-43](CHIM-VIVEC-DOCK-WALKWAY-43.md): The player cannot climb the walkway at the Vivec Hlaalu canton dock and gets stuck
- [CHIM-VOS-TEMPLE-WALKWAY-41](CHIM-VOS-TEMPLE-WALKWAY-41.md): Vos walkway stair starts inside the Velothi temple's collision and fails the stair gate
- [COLLISION-CONVEX-LOSS-32](COLLISION-CONVEX-LOSS-32.md): Convex collision proxies lose and invent authored surfaces
- [COLLISION-DISPARITY-WORLDWIDE-64](COLLISION-DISPARITY-WORLDWIDE-64.md): Collision data is far larger and deeper than the drawn meshes across the game
- [COLLISION-HULL-CHAINS-33](COLLISION-HULL-CHAINS-33.md): 183 brush models across the island collide through standing-hull chains 512 to 31,659 clipnodes deep
- [COLLISION-ICEBERG-CLIPNODE-BUDGET-67](COLLISION-ICEBERG-CLIPNODE-BUDGET-67.md): The two icebergs of the Mortrag Glacier cannot be converted: their collision is over the clipnode budget
- [COLLISION-NC-FLAGS-32](COLLISION-NC-FLAGS-32.md): Morrowind no-collision and editor-marker flags (NC, NCC, MRK, AvoidNode) are ignored by the mesh converters
- [COLLISION-OPEN-ROOM-CLASS-75](COLLISION-OPEN-ROOM-CLASS-75.md): Other models may have open passages or rooms filled in by a single collision piece, as Ghostgate's passage was
- [COLLISION-RCN-SCOPE-32](COLLISION-RCN-SCOPE-32.md): Authored collision meshes (RootCollisionNode) are used by some converters only
- [COLLISION-ROUTE-NO-SPLIT-36](COLLISION-ROUTE-NO-SPLIT-36.md): Routed standing hulls of dense flora (kelp, kreshweed) stay one chain 277-305 clipnodes deep: the router finds no cut, so the cell stays hull-pending
- [COLLISION-SEYDA-PREVIEW-BYPASS-32](COLLISION-SEYDA-PREVIEW-BYPASS-32.md): The legacy Seyda Neen preview builds its own convex collision
- [COLLISION-STAIR-SLOPE-32](COLLISION-STAIR-SLOPE-32.md): Convex collision proxies make stairs unclimbable
- [COLLISION-TRACE-COST-33](COLLISION-TRACE-COST-33.md): Movement traces near large models walk long standing-hull chains: tens of ms per trace on a slow 68040 (emulator-relative)
- [COLLISION-TRACE-LIMIT-ROUTED-ROOM-36](COLLISION-TRACE-LIMIT-ROUTED-ROOM-36.md): The tool collision tracer stops on the Vivec Arena Pit's routed hull (visit limit), so its start spot cannot be traced
- [DOOR-ARRIVAL-CLOSED-CORNER-EIGHT-PLATES-79](DOOR-ARRIVAL-CLOSED-CORNER-EIGHT-PLATES-79.md): The lower door out of the Eight Plates in Balmora can set the player into a closed corner next to the street lamp
- [DOOR-USE-COLLISION-EXPANSIONS-68](DOOR-USE-COLLISION-EXPANSIONS-68.md): 13 exterior entrances of Solstheim and Mournhold cannot be reached in the converted collision: no standing spot at the threshold, or the door out of the use reach
- [GHOSTFENCE-PANEL-SEALS-GATE-PASSAGE-79](GHOSTFENCE-PANEL-SEALS-GATE-PASSAGE-79.md): The Ghostfence's panel inside Ghostgate is solid across the gate's passage, so the player cannot walk through the gate with both portcullises raised
- [GHOSTGATE-PASSAGE-SEALED-HULL-75](GHOSTGATE-PASSAGE-SEALED-HULL-75.md): The collision of Ghostgate's gate building closes the passage between its two gates, so the player cannot walk through it even with both gates raised
- [HEART-CHAMBER-FLOOR-FALL-THROUGH-75](HEART-CHAMBER-FLOOR-FALL-THROUGH-75.md): Akulakhan's Chamber: the player falls through the ground beside the Heart when crossing the rope bridge to it
- [HULL-SURFACE-TENT03-MISSING-57](HULL-SURFACE-TENT03-MISSING-57.md): The collision surface table left out one Ashlander yurt (ex_ashl_tent_03): its walkable collision lay 64 units under its convex pieces
- [OBJECT-SOLID-PAST-FIRST-LOOK-79](OBJECT-SOLID-PAST-FIRST-LOOK-79.md): Many objects are solid further out than the engine first looks, and a walker who gets into that edge is held fast
- [PELAGIAD-STAIRS-STUCK-67](PELAGIAD-STAIRS-STUCK-67.md): A stairway up in Pelagiad cannot be climbed: the player gets stuck on it
- [PENUMBRA-ICE-WALL-NO-PASSAGE-68](PENUMBRA-ICE-WALL-NO-PASSAGE-68.md): After the ice wall of the Halls of Penumbra breaks, the player cannot get past it into the chamber behind it
- [PLAYER-STUCK-BESIDE-NPC-SHACK-72](PLAYER-STUCK-BESIDE-NPC-SHACK-72.md): In a small Khuul shack the player stays stuck in one spot beside the person who lives there
- [RECIPE-ROW-MOVES-COLLISION-57](RECIPE-ROW-MOVES-COLLISION-57.md): A mesh reduction row changed the Imperial ship's collision: the dev4 build stopped at the collision surface gate in Vivec City (64 units)
- [RED-MOUNTAIN-SLOPE-TOO-STEEP-51](RED-MOUNTAIN-SLOPE-TOO-STEEP-51.md): Red Mountain (cell 2,7): a slope too steep to walk up, the player cannot go forward
- [ROOM-PYLON-ROOF-48](ROOM-PYLON-ROOF-48.md): Grand Inquisitor and Tamira Vian (Hall of Processing) stand inside collision: a convex piece of ex_stronghold_pylon01 slopes 14 units over the floor they stand on
- [ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76](ROOM-ROOF-RULE-MISSES-FOREIGN-DECK-76.md): The room collision's roof rule misses a convex piece standing over a deck that other triangles of the same mesh make
- [ROOM-TOOLS-TRACE-TURNED-HULL-76](ROOM-TOOLS-TRACE-TURNED-HULL-76.md): The room-actor bake and the start and arrival checks trace a turned room placement by its rotated stored hull, where the game traces the model's piece table
- [ROUTE-TRACE-HULL-SLIVER-DSTEPS-77](ROUTE-TRACE-HULL-SLIVER-DSTEPS-77.md): On the road from Balmora to Vivec, one set of stairs carries an extra narrow piece in its built collision that its own original collision shape lacks, so the route planner refuses the path there
- [ROUTE-WALK-GHOSTGATE-PORTCULLIS-77](ROUTE-WALK-GHOSTGATE-PORTCULLIS-77.md): A route walk through Ghostgate stops at the closed portcullis south of the gate switch
- [SEYDA-BLOCK-31](SEYDA-BLOCK-31.md): Invisible obstacle blocks the path on a Seyda Neen slope
- [SEYDA-CROSSROADS-PLAYER-STUCK-72](SEYDA-CROSSROADS-PLAYER-STUCK-72.md): The player stays stuck beside the crossroads signpost north of Seyda Neen after a debug teleport there
- [STAIR-DETECT-POSITION-41](STAIR-DETECT-POSITION-41.md): Stair step detection depends on where a frame puts the placement: a few borderline steps are found in one frame's copy and not in another's
- [STAIR-FLIGHT-CORE-SPLIT-41](STAIR-FLIGHT-CORE-SPLIT-41.md): The stair gate marks flights per 1024-unit core: a flight that crosses a core line loses its flight mark, so its failures do not stop a build
- [STAIR-ORIGIN-IN-TERRAIN-24](STAIR-ORIGIN-IN-TERRAIN-24.md): stairs10: the reported stuck position at -685,+619,141 lies inside the terrain
- [STAIRS-ADDAMASARTUS-32](STAIRS-ADDAMASARTUS-32.md): A low step in the Addamasartus cave is blocked
- [STAIRS-BALMORA-B01-32](STAIRS-BALMORA-B01-32.md): A Balmora Hlaalu house staircase cannot be approached from below
- [STAIRS-BALMORA-WESTSOUTH-32](STAIRS-BALMORA-WESTSOUTH-32.md): A Hlaalu hall staircase in a Balmora interior has no clear foot
- [STAIRS-EBONHEART-CHIM-36](STAIRS-EBONHEART-CHIM-36.md): Three Ebonheart flights fail the CHIM stair gate in the whole-city Vivec frame
- [STAIRS-MOLAG-ACCESS-38](STAIRS-MOLAG-ACCESS-38.md): Tel Uvirith walkway step and door stairs block normal walking
- [STAIRS-SEYDA-LIGHTHOUSE-32](STAIRS-SEYDA-LIGHTHOUSE-32.md): Seyda Neen lighthouse stairs are blocked (outside and inside)
- [STAIRS-SEYDA-WAREHOUSE-32](STAIRS-SEYDA-WAREHOUSE-32.md): A spiral stair in the Seyda Neen warehouse tower is blocked
- [STAIRS-VIVEC-ROOMS-JOINT-36](STAIRS-VIVEC-ROOMS-JOINT-36.md): Six flight steps in three Vivec rooms are blocked where one stair piece meets the next
- [STEP-MOVEMENT-OPENMW-RULES-48](STEP-MOVEMENT-OPENMW-RULES-48.md): The player steps by Quake's rules, not Morrowind's, so stairs are proven by walks instead of by rule
- [STEP-RISER-34-TO-35-NOT-CLIMBED-78](STEP-RISER-34-TO-35-NOT-CLIMBED-78.md): A step between 34 and 35 units high is not climbed from a standstill
- [TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75](TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75.md): West of Citadel Vemynal (cell -1,9) the converted ground stands up to 200 units above the original land and is too steep to walk up where the original slope is walkable
- [TERRAIN-TRAP-29](TERRAIN-TRAP-29.md): v0.0.29-dev1: Player reportedly stuck on rocks beside structures
- [TERRAIN-WALKABLE-BELOW-LAND-76](TERRAIN-WALKABLE-BELOW-LAND-76.md): The converted ground can sink more than a step below the original terrain under mounds, so a walkway placed at the original height starts above the player's reach
- [TREE-COLLISION-ON-PATHGRID-70](TREE-COLLISION-ON-PATHGRID-70.md): A large Bitter Coast tree's collision lies across path grid links the residents walk past it (Seyda Neen)
- [VIVEC-ARENA-ACTORS-32](VIVEC-ARENA-ACTORS-32.md): Five Vivec Arena residents fail the actor placement gate
- [VIVEC-ARENA-TP-ARRIVAL-32](VIVEC-ARENA-TP-ARRIVAL-32.md): dbg tp vivec_arena leaves the player at the frame origin under the water
- [VIVEC-TEMPLE-STAIRS-33](VIVEC-TEMPLE-STAIRS-33.md): Palace steps and High Fane quarter flights fail the stair gate on the CHIM Vivec Temple frame
- [WALK-HELD-BY-ALMOST-FLAT-FLOOR-79](WALK-HELD-BY-ALMOST-FLAT-FLOOR-79.md): A character who walks slowly can be held in place by a floor that rises by a tenth of a degree
- [WALK-PLAN-DROPS-CELL-BEHIND-BORDER-79](WALK-PLAN-DROPS-CELL-BEHIND-BORDER-79.md): The automated walk loses the way down from a walkway when it has just crossed a cell border
- [WALK-PLAN-STEPS-INTO-HOLLOW-79](WALK-PLAN-STEPS-INTO-HOLLOW-79.md): The automated walk plans across a deep gap between level floor points and is stuck in it
- [WALK-TRACE-VISIT-GUARD-FOUNTAIN-68](WALK-TRACE-VISIT-GUARD-FOUNTAIN-68.md): The offline collision tracer gives up on traces through the fountain beside Mournhold's ladder down to Bamz-Amschend: its visit guard ends the trace
- [WOLVERINE-STAIRS-FOOT-SOLID-75](WOLVERINE-STAIRS-FOOT-SOLID-75.md): At the foot of Wolverine Hall's outer wall stairs, by its water door in Sadrith Mora, the built collision is solid up to about 230 units over a strip about 80 units wide where the original has open floor at 73
- [WORLD-SLOPE-STUCK-38](WORLD-SLOPE-STUCK-38.md): Player reports being stuck beside Ashlands terrain

Related bugs in other categories:

- [ROOM-RESIDENTS-NO-FIT-48](ROOM-RESIDENTS-NO-FIT-48.md): 19 batch room residents have no spot their room's collision supports: slopes, a rope bridge's hull, no floor in reach

<!-- END GENERATED CATEGORY -->
