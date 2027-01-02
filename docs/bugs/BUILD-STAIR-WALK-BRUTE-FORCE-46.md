# BUILD-STAIR-WALK-BRUTE-FORCE-46: the builder walks the island to rediscover what the game already says

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 3 times; something has to be done

- Reported with v0.0.46-dev1 at 2026-10-20 14:48 +0300: Seen again in the v0.0.46-dev1 rebuild (try2): the CHIM stair gate walked 1196 frames again, 261,038 steps and ramps, 8 min 53 s (the first dev1 run is the first report)
- Reported with v0.0.46-dev1 at 2026-10-20 18:11 +0300: 2026-10-20 15:11 UTC: the dev1 rebuild walked 1,198 frames and 1,553 maps again after the heap fix (BUILD-STAIR-WALK-SCOPE-KEY-46)
- Reported with v0.0.76-dev4 at 2026-12-24 09:47 +0200: Seen again on the v0.0.76-dev4 line: the stair walk is still how the builder answers it; its key option only chooses how the walks are keyed (`tools/build_parser.py` line 622, `tools/chim/collision.py` line 748), and no method that reads the answer from the game data was found in the builder.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026 07:47 UTC, in v0.0.76-dev4, a report |
| Status reason | Not seen or checked since v0.0.76-dev4 (3 releases); the last look: a sighting, 24 December 2026. |
| Filed | By the maintainer, on 20 October 2026, time not recorded, in v0.0.46 |
| Closed | Not closed |
| Where | collision conversion and the CHIM stair gate (mesh_geometry, chim/validate) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 20 October 2026, in v0.0.46-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.46-dev1 (last seen) |
| Severity | medium: About 1.5 million stair walks per full build, hours of build time, and collision kept more exact than needed (+55 MB planes and nodes island-wide) |
| Family | Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`) |
| Feature | The builder, its caches and the gates (`builder`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_20_v0.0.46-dev1_dev1_f5a1404a |
| From commit | source f5a1404, engine f5a1404, CHIM world f5a1404 |
| CHIM engine version | CHIM 0.2.1, engine f5a1404, world format 0.5 |
| Platform or emulator | not in game (a builder method, seen in build logs and timing) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed by a build | developer | v0.0.76-dev3 (the try3 build, source 31a9c924a3) | 2026-12-24 | Off by default since f0139e6cb4: the dev3 build skipped it (no flight tried) and judged its stairs from their geometry instead, with method 1 collision (the default since 2eb382d693); its stair check passed in every area. | Checked against the build's own outputs; still to be seen in play before it is closed. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-20 | v0.0.46 | filed | - | - | - | - | the maintainer | - |
| 2026-10-20 | v0.0.46-dev1 | noticed | 2026_10_20_v0.0.46-dev1_dev1_f5a1404a | - | - | - | maintainer | - |
| 2026-10-20 14:48 +0300 | v0.0.46-dev1 | seen again | - | - | - | - | - | Seen again in the v0.0.46-dev1 rebuild (try2): the CHIM stair gate walked 1196 frames again, 261,038 steps and ramps, 8 min 53 s (the first dev1 run is the first report) |
| 2026-10-20 18:11 +0300 | v0.0.46-dev1 | seen again | - | - | - | - | - | 2026-10-20 15:11 UTC: the dev1 rebuild walked 1,198 frames and 1,553 maps again after the heap fix (BUILD-STAIR-WALK-SCOPE-KEY-46) |
| 2026-12-24 09:47 +0200 | v0.0.76-dev4 | seen again | - | - | - | - | test | Seen again on the v0.0.76-dev4 line: the stair walk is still how the builder answers it; its key option only chooses how the walks are keyed (`tools/build_parser.py` line 622, `tools/chim/collision.py` line 748), and no method that reads ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-20: reported in v0.0.46-dev1
- 2026-10-20 14:48 +0300: seen again in v0.0.46-dev1: Seen again in the v0.0.46-dev1 rebuild (try2): the CHIM stair gate walked 1196 frames again, 261,038 steps and ramps, 8 min 53 s (the first dev1 run is the first report)
- 2026-10-20 18:11 +0300: seen again in v0.0.46-dev1: 2026-10-20 15:11 UTC: the dev1 rebuild walked 1,198 frames and 1,553 maps again after the heap fix (BUILD-STAIR-WALK-SCOPE-KEY-46)
- 2026-12-24: confirmed by a build: developer, v0.0.76-dev3 (the try3 build, source 31a9c924a3); Off by default since f0139e6cb4: the dev3 build skipped it (no flight tried) and judged its stairs from their geometry instead, with method 1 collision (the default since 2eb382d693); its stair check passed in every area.: Checked against the build's own outputs; still to be seen in play before it is closed.
- 2026-12-24 09:47 +0200: seen again in v0.0.76-dev4: Seen again on the v0.0.76-dev4 line: the stair walk is still how the builder answers it; its key option only chooses how the walks are keyed (`tools/build_parser.py` line 622, `tools/chim/collision.py` line 748), and no method that reads ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.46-dev1 (20 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 3 times; something has to be done](#persisting-reported-3-times-something-has-to-be-done)
- [Timeline](#timeline)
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

## Symptom

A full build walks every step and ramp of every frame to find out whether the collision it made can be walked:
about 1.5 million stair walks in the v0.0.46-dev1 build, most of the CHIM stage's time. The collision itself is
kept more exact than walking needs: the dock walkway repair (CHIM-VIVEC-DOCK-WALKWAY-43) kept every point of each
convex piece of 484 mesh types and added about 55 MB of stored planes and nodes over the island, enough to push six
frames over the memory budget.

## Where

The collision conversion (`tools/mesh_geometry.py`, the convex pieces) and the CHIM stair gate
(`tools/chim/validate.py`, the stair records).

## How it happened

The converter cuts each drawn Morrowind mesh into the convex pieces Quake collision needs, and the cut cannot always
keep the surface the player stands on. Every time a flight failed, a stair rule and a wider walk were added to catch
it. The answer was in the game data the whole time: each mesh's own collision node (or its drawn mesh), and the
original movement rules (the highest step, the steepest walkable slope, the player's size), which OpenMW's movement
code and the game settings give.

## Why it was not caught

The cost of the walks was treated as a speed problem each time, never as a sign that the method was the wrong way
round. Earlier entries of the same theme: BUILD-CHIM-STAIR-WALK-UNCACHED-36, BUILD-IMAGE-STAIR-WALK-SERIAL-36,
CHIM-STAIR-GATE-WORLD-RELOAD-36, BUILD-STAIR-KEY-BOOKKEEPING-36, BUILD-STAIR-WALK-BORDER-COPIES-41,
BUILD-STAIR-PASS-NOT-KEPT-41, BUILD-CHIM-STAIR-JOBS-AT-LAUNCH-42, BUILD-CHIM-STAIR-NO-REUSE-42 and
BUILD-IMAGE-STAIR-WALK-CORES-43. Each made the walks cheaper; none asked why they were needed.

## Reproduction

Any full build: the CHIM stage's stair gate and its time in the build summary.

## Repair

Open. Decided for the project, 20 October 2026 (roadmap: "Collision from what the game already knows"): a second
collision method beside today's, selected by a builder switch, built from the game's collision data and the movement
rules so that stairs and walkways are walkable by construction (a plate per tread or an invisible ramp under a flight,
steps still drawn). Its check is arithmetic: no standing surface lower than drawn by more than a step, no step above
the limit. The stair walk stays as a sample. Today's method is kept unchanged, with its stair gate and stair rules,
and the walk results already recorded (passed and failed, by the SHA-256 of the data walked) are kept as the
reference for the A/B.

## Verification

An A/B of both methods on the same frames: memory (bytes, planes, nodes), build time, a stair walk sample, and
in-game clips at stairs, docks and ladders. First, the same result at every place where a stair or collision bug
was fixed (Balmora, Seyda Neen, Vivec, the Temple and the bugs above).

## Prevention

A cost that comes back under new names is a method question: the register entries of one theme are read together
before the next speed fix.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`). Convex collision proxies invent steep faces or bury authored surfaces; Morrowind collides with authored geometry (step up 34 units, slope up to 46 degrees). Rule: follow_original_stair_rules plus a walkability gate. See [families](README.md#families).

- [BUILD-ACTOR-GATE-CHIM-FRAMES-36](BUILD-ACTOR-GATE-CHIM-FRAMES-36.md): The actor placement gate ignores CHIM frame residents: a CHIM-only build fails with no actors, and a blocked frame resident passes silently
- [BUILD-FLORA-STAIR-PLATES-BUDGET-36](BUILD-FLORA-STAIR-PLATES-BUDGET-36.md): The stair-plate collision rules raised a legacy open-world map past the BSP clip-node limit: world-flora failed on vf0779 (33,172 aggregate clipnodes > 32,767)
- [BUILD-HULL-ROUTE-BUDGET-33](BUILD-HULL-ROUTE-BUDGET-33.md): Routed standing hulls with copies overflow a legacy map's shared clipnode budget
- [BUILD-ROUTED-FLORA-RESERVE-33](BUILD-ROUTED-FLORA-RESERVE-33.md): Routed standing hulls push a legacy open-world map past the flora collision reserve: the full build stops in world-flora (vf0779)
- [BUILD-STAIR-FLAG-INERT-32](BUILD-STAIR-FLAG-INERT-32.md): The stair rule build option does nothing in v0.0.32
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
- [ROOM-X-MESH-ROOF-SURVEY-48](ROOM-X-MESH-ROOF-SURVEY-48.md): 57 more exterior meshes placed in rooms have a convex collision piece standing more than a step over their own floor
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

- [BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46](BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46.md): A change in the shared collision converter rebuilds every CHIM frame and everything after it, even where the output is identical
- [BUILD-CHIM-VIS-ROWS-KEY-BROAD-46](BUILD-CHIM-VIS-ROWS-KEY-BROAD-46.md): The CHIM visibility rows are keyed on the frames' whole collision, so every collision change redoes 75,904 units, and each frame took 4 times longer
- [BUILD-NPC-GALLERY-REBUILT-46](BUILD-NPC-GALLERY-REBUILT-46.md): The NPC gallery (3,551 models, 36 minutes) is rebuilt after a change in collision code that its models do not use
- [BUILD-RESIDENT-MAP-SLOWER-46](BUILD-RESIDENT-MAP-SLOWER-46.md): The resident-map step of the area and balmora-interiors stages ran 55 to 60 percent slower than its baseline with the same units
- [BUILD-STAIR-WALK-SCOPE-KEY-46](BUILD-STAIR-WALK-SCOPE-KEY-46.md): Development builds walk every step of the island again after any collision change: the CHIM gate ignored the walk scope and keyed each frame by all of its collision

<!-- END GENERATED CATEGORY -->
