# STAIRS-SEYDA-LIGHTHOUSE-32: Seyda Neen lighthouse stairs are blocked (outside and inside)

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.32-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 8 October 2026, time not recorded, in v0.0.32 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | Seyda Neen lighthouse, outside (sn012) and inside |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | medium: Stairs cannot be used. |
| Family | Collision shapes and climbing (stairs, ramps, walkways) (`stairs-collision`) |
| Playtest version | v0.0.32-dev2 |
| From commit | source and engine 2af54eb |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev2
- 2026-10-08: Stair gate merged on v0.0.33-dev; BUILD-NAME-MOJIBAKE-32 closed as a duplicate: COLLISION-STAIR-SLOPE-32: the stair rule, switch and stair walkability gate are merged on v0.0.33-dev.
- 2026-10-08: Seyda Neen on CHIM: first world, stair gate and findings: The CHIM builder regenerates Seyda Neen's exterior (format 0.5) and validates it, but the stair gate fails: the rule does not clear the exterior lighthouse ...
- 2026-10-08: Stairs follow Morrowind's rules, and a gate walks them: COLLISION-STAIR-SLOPE-32: the maintainer order, stairs follow the original rules in the next build.
- 2026-10-08: v0.0.32-dev3: v0.0.32-dev3 the maintainer play reports: Stair walkability findings on the v0.0.32-dev2 maps, registered on a development branch whose gate is not in v0.0.32, brought into the v0.0.32 register because they describe the shipped maps ...
- 2026-10-09: Last failing stair flights were gate artefacts: STAIRS-BALMORA-B01-32, STAIRS-BALMORA-WESTSOUTH-32, STAIRS-SEYDA-WAREHOUSE-32 and STAIRS-ADDAMASARTUS-32: fixed in source on branch v0.0.33-stairs-2.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev3 (18 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 9 October 2026](#status-9-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [Regenerated Seyda Neen (CHIM, 8 October 2026)](#regenerated-seyda-neen-chim-8-october-2026)
- [Interior (9 October 2026)](#interior-9-october-2026)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 9 October 2026

Fixed in source (not in a build yet). Exterior: the shared stair rule now cuts slanted risers back
to vertical at the tread edge (`mesh_geometry.vertical_risers`, commit c1f4d87 on
v0.0.33-chim-format); the regenerated CHIM Seyda Neen passes the stair gate. Interior: the last
step was a gate artefact (branch v0.0.33-stairs-2, see "Interior" below).

Was (8 October 2026): the stair rule did not clear the exterior: verified on Seyda Neen regenerated
by the CHIM builder (M2), 8 October 2026 (see "Regenerated Seyda Neen" below). The interior step fails the gate. Found by the stair walkability gate ([COLLISION-STAIR-SLOPE-32](COLLISION-STAIR-SLOPE-32.md), `tools/stair_walk.py`) on the v0.0.32-dev2 maps, 8 October 2026.

In v0.0.32: the stair walkability gate that found this (`tools/stair_walk.py`, in the image step) is on a development branch and not in v0.0.32; v0.0.32 ships the staircase as described here.

## Symptom

See Where; the gate report (`stair-walk.json`) gives the walk detail.

## Where

Exterior sn012, `ex_common_lighthouse` (ref 114026): 5 steps at local about -244..-313 -585..-607 224..261, rises 3.8-6.7, blocked by vertical collision. Interior lighthouse, `in_common_lighthouse` (ref 129152): riser at local 45.7 16.5 -131.3, rise 4.1.

## Regenerated Seyda Neen (CHIM, 8 October 2026)

The CHIM builder regenerates Seyda Neen from the scene stage's inputs with the stair rule on. The
rule acts on this mesh (no RootCollisionNode): "authored plates" for four buried treads, 54 pieces
with exact bevels. The CHIM stair gate (the shared walker on the frame's own collision) still fails
the same five flight steps, all "blocked" on the way up. A trace at the blocked point:

- forward: a vertical face, the riser itself;
- the step up of 8.5: free;
- forward after the step up: free;
- settling down from there: the box lands on the next riser's authored plate, sloped with normal
  z 0.25-0.31 (72-76 degrees), so the walk (as the engine's step: the floor after a step must be
  walkable) rejects the step.

The steps' fronts lean back about 75 degrees in the mesh. The fix is in the shared stair rule
(`mesh_geometry.vertical_risers`, the same for the legacy maps and CHIM, c1f4d87): a collision
face steeper than walkable whose top edge is a tread's front edge is cut back to the vertical
plane through that edge. With the cut, the CHIM stair gate passes all five steps (a private lab
on the maintainer's mesh: 3 of 5 fail without the cut, 5 of 5 pass with it; the Seyda Neen world:
gate passed). Regression test: `tests/test_stair_slanted_risers.py`.

## Interior (9 October 2026)

On the lighthouse map rebuilt with the rule, the previous gate fails one step (local 45.7 16.5
-131.3, "start in solid"): the walk's settle point 8 units above its start was solid. With the
start column rule of [STAIRS-BALMORA-B01-32](STAIRS-BALMORA-B01-32.md) the walk starts, and is
blocked where the straight line meets the visible lighthouse wall (x 52.2 in the map, 0.9 units
into the standing box even within the gate's visual tolerance): the step has no straight visible
approach and is untestable, not a collision failure. Rebuilt map, this gate: 17 flight steps
passed, 0 failed.

## How it happened

Exterior: the lighthouse collides with its visual mesh through convex proxies; a vertical railing or wall arc closes the spiral treads. The stair rule changes this model (authored plates), but v0.0.32 ships the recorded Seyda Neen stage (BUILD-SEYDA-REGEN-30), so the shipped maps keep the old collision; the gate reports them without failing. Interior: two steps failed; with the rule one still starts in solid.

## Why it was not caught

No check walked converted stairs before the gate.

## Reproduction

`python3 tools/stair_walk.py <id1> --out stair-walk.json` on a build's final maps.

## Repair

- Exterior: `mesh_geometry.vertical_risers` in the shared stair rule (c1f4d87): a collision face
  steeper than walkable whose top edge is a tread's front edge is cut back to the vertical plane
  through that edge (regression test `tests/test_stair_slanted_risers.py`).
- Interior: the gate's start column rule (`tools/stair_walk.py`, v0.0.33-stairs-2; fixture in
  `tests/test_stair_walk_cases.py`).

## Verification

- Exterior: CHIM Seyda Neen world (seyda-003, built with c1f4d87): previous gate 7 flight steps
  passed (1 covered, 1 advisory); this gate 7 passed, 0 failed. Model-space lab of
  `ex_common_lighthouse` with the scene stage's collision: 5 of 5 flight steps pass.
- Interior: see above (17 passed, 0 failed on the rebuilt map).
- Pending: in-game walks inside and outside.

## Prevention

The stair walkability gate in the image step.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.33 (c1f4d87, 787bf9c): slanted risers cut back to vertical; CHIM Seyda stair gate 7 passed, interior 17 passed, 0 failed; test_stair_slanted_risers.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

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

<!-- END GENERATED CATEGORY -->
