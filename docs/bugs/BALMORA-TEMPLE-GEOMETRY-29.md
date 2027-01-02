# BALMORA-TEMPLE-GEOMETRY-29: missing interior walls and floors

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed (date and version not recorded) |
| Last checked | 6 October 2026, in v0.0.29-rc1, a report (time not recorded) |
| Status reason | Fixed in v0.0.30-dev3; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | By someone not recorded, on a date not recorded, in a version not recorded; the maintainer's approval not recorded; fixed |
| Where | Balmora Temple lower rooms |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 6 October 2026, in v0.0.29-rc1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.30-dev3 |
| Severity | high: Missing walls and floors, collision holes and floating objects block traversal of the entrance level. |
| Family | Mesh converter geometry (`converter-geometry`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-06: reported in v0.0.29-rc1
- 2026-10-06: Latest scoped RC2 playtest confirmations: WinUAE guard-follow, race-selection and heavy-load music continuity remain open, including the reopened appearance-entry report below.
- 2026-10-06: Current RC2 issue status: Implemented repairs, demonstrated cases and still-open issues (docs/history/checkpoints/RC2_ISSUE_CHECKPOINT.md).
- 2026-10-06: v0.0.29-rc2: v0.0.29-rc2: Let There Be (Just a Bit More) Light: Recorded 2026-10-06T21:23:03+03:00.
- 2026-10-06: Follow-up evidence and open reports: Delivered v0.0.29-rc1 remains unchanged.
- 2026-10-06: RC1 follow-up evidence: Combined repair candidate: 1,047 tests, zero failures/errors, four documented skips; Amiga build passed.
- 2026-10-06: Current RC1 regression checkpoint: Delivered playtest remains v0.0.29-rc1.
- 2026-10-06: Post-RC1 combined gate: The next candidate passes 1,046 Linux Docker checks, zero failures/errors, and four documented skips: three Windows-only checks and the JavaScript inspector check requiring Node.js.
- 2026-10-06: Balmora Temple geometry/collision report: BALMORA-TEMPLE-GEOMETRY-29: open, major, final-release blocker.
- 2026-10-06: Follow-up validation checkpoint: The post-RC1 repair candidate passes the full 1,047-test suite with zero failures or errors and four documented skips, plus the Amiga build.
- 2026-10-06: Current RC1 regression checkpoint: Consolidated RC1 reports, coordinates and scoped positive observations: RC1 playtest ledger (docs/history/feedback/RC1_PLAYTEST_LEDGER.md).
- 2026-10-07: BALMORA-TEMPLE-GEOMETRY-29: cause found: Entries before 7 October 2026 are in the v0.0.29 bug journal.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (20 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 7 October 2026](#status-7-october-2026)
- [Cause found, candidate repair: 7 October 2026](#cause-found-candidate-repair-7-october-2026)
- [RC2 entrance-level traversal report: 6 October 2026](#rc2-entrance-level-traversal-report-6-october-2026)
- [Packaged interior plane audit: 2026-10-06T20:11:15+03:00](#packaged-interior-plane-audit-2026-10-06t2011150300)
- [Temple plane defect and import risk: 2026-10-06T20:06:10+03:00](#temple-plane-defect-and-import-risk-2026-10-06t2006100300)
- [Native and loader discriminators: 2026-10-06T18:49:45+03:00](#native-and-loader-discriminators-2026-10-06t1849450300)
- [Original mesh completeness: 2026-10-06T15:03:42+00:00](#original-mesh-completeness-2026-10-06t1503420000)
- [Structural packet/BSP comparison: 2026-10-06T14:46:55+00:00](#structural-packetbsp-comparison-2026-10-06t1446550000)
- [Lower-section follow-ups and pipeline regression requirement: 2026-10-06T14:01:20+00:00](#lower-section-follow-ups-and-pipeline-regression-requirement-2026-10-06t1401200000)
- [Scope correction and pipeline audit: 2026-10-06T13:57:39+00:00](#scope-correction-and-pipeline-audit-2026-10-06t1357390000)
- [Reproduction](#reproduction)
- [Investigation and repair plan](#investigation-and-repair-plan)
- [Related lighting observation](#related-lighting-observation)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 7 October 2026

Fixed in v0.0.30-dev3 (Temple rebuilt with the converter correction); carried
through v0.0.30-rc1. Maintainer playtest of the lower rooms pending. The sections
below are kept as recorded.

## Cause found, candidate repair: 7 October 2026

Status: **cause identified; repair is a v0.0.30-dev candidate, not shipped and
not yet maintainer-accepted.** First shipped fixed version: none yet.

**What was wrong.** Some Morrowind meshes carry a transform on the NIF *root*
node. When Morrowind places an object, it ignores that root node's authored
**rotation** but keeps its **translation and scale**. The scenery converter
(`tools/prepare_scenery.py`, `model_geometry`) applied the full root transform,
so any mesh with a rotated root came out turned around its own origin. The
Velothi interior kit pieces used in the Temple carry exactly a 90-degree yaw on
the root node, so whole wall, room and corner pieces were a quarter turn off.

**How it looked in game.** Walls missing where they belong and standing where
they do not; walls seen edge-on as thin slits; black see-through holes (the
black area is the converter's sealed outer box behind the room); floors and
ceilings that could be walked around or through; objects appearing to float
because the surfaces they rested on had moved.

**Why earlier audits missed it.** Triangle counts, surface areas, bounds and
plane checks compared the BSP with source geometry flattened by the same
converter, so both sides carried the same rotation. The 13 off-plane faces fixed
earlier were real but unrelated to the visible holes.

**Evidence.**
- Independent reference: OpenMW at the reported entrance pose (local
  997 1062 3701) shows a closed room with a wall and bench ahead, the entrance
  door, an archway and a banner; v0.0.29 shows an open corridor with black holes.
- Ray-cast of the original scene from the ESM placements and BSA meshes:
  see-through pixels at the reported views drop from 393 / 96 / 39 / 218 to
  **0 / 0 / 0 / 0** when the root rotation is ignored. Applying the root
  rotation in the opposite direction instead closed some holes but left pieces
  90 degrees off (an archway replaced by a solid wall), so that is not the fix.
- Translation check: crates (`contain_crate_01`, root offset z -32) rest exactly
  on the Temple floor only when the root translation is applied, so translation
  must be kept.
- Rebuilt Temple map with the fix: 71 of 76 converted models and all textures
  are byte-identical to the release; exactly the 5 models with a root rotation
  changed (`in_v_s_int_wall_01`, `in_v_s_int_entrance_01`,
  `in_velothismall_room_05`, `in_velothilarge_corner_01`,
  `in_velothilarge_cap_01`). In FS-UAE, four headings at the reported entrance
  pose match OpenMW (wall and bench; bench corner and door; door and archway;
  archway and banner), with no black holes. Only the Temple map was replaced on
  fresh copies of the v0.0.29 disks; the engine was unchanged.

**Repair.** `model_geometry` keeps the root node's translation and scale and
replaces its rotation with identity. Child-node transforms are unchanged.
Regression test: `tests/test_scenery_root_transform.py` (fictional meshes; three
of its four checks fail on the v0.0.29 converter).

**Other maps.** In the base game, 112 placed meshes have a root rotation or
offset. Among maps converted so far, the root *rotation* affects Balmora Temple,
Tharys Ancestral Tomb (same Velothi kit), seven Seyda Neen interiors with
`in_nord_fireplace_01` (180-degree root yaw) and one `furn_pathspear_03` in
Balmora. Those maps need rebuilding with the repaired converter. Root offsets
such as the crate's were already handled correctly.

**Correction, 20 October 2026.** The crate keeps its offset because its root is the NiTriShape itself, not because
the game keeps root translations: a root NiNode loses its whole transform, translation and scale included (rule from
OpenMW file components/nif/node.cpp). The converter kept the translation of root NiNodes, which lifted the Ebonheart
dragon statue off its plaza; repaired under
[MESH-EBONHEART-DRAGON-PEDESTAL-42](MESH-EBONHEART-DRAGON-PEDESTAL-42.md). The rotation repair above is unchanged.

**Still to verify.** Normal walking and collision across the whole lower level,
the remaining door-frame seam, the other affected maps, and maintainer acceptance.

## RC2 entrance-level traversal report: 6 October 2026

Status: **major, open geometry and collision defect**. The player reports that
they cannot cross the broken entrance area and also reports floating objects.
The latest original screenshot visibly shows missing entrance-level coverage at
local XYZ **997 1062 3701**, direction **S197**, pitch **4**, time **06:21** in
v0.0.29-rc2. Earlier views from the same report are local **924 1076 3701**,
SE114, pitch 5, time 05:04, and **995 1033 3701**, NW330, pitch 5, time 05:24.

The affected lower area is specifically the **entrance level**. The upper level
and stairs work and already worked in the previous version; retain them as
intact controls. The player accepts carrying this known issue on the roadmap
for v0.0.29. This is a release-scope decision, not repair acceptance. Missing
wall dimensions is a reported hypothesis; the cause remains unproven.

Do not describe this as cosmetic: blocked traversal and collision holes remain
part of the open report. Normal collision/route replay and exact face/reference
bindings are still required for repair verification.

## Packaged interior plane audit: 2026-10-06T20:11:15+03:00

Read-only check of the sealed v0.0.29-rc1 package completed: all 58 gameplay
interiors, 880,244 faces. Every scanned map matched its packaged SHA-256.
There were 44 faces with vertex-to-stored-plane distance above 0.05 BSP units:

| Map | Flagged faces | Maximum distance |
| --- | ---: | ---: |
| Balmora Temple | 13 | 31.4870 |
| Prison ship interior | 23 | 0.72159 |
| Census Office | 3 | 0.93969 |
| Tradehouse | 4 | 0.93969 |
| Warehouse | 1 | 0.93969 |

The remaining 53 interiors had no failures of this specific threshold check.
The auxiliary character plane was checked separately: 464 faces, no failures.
All 2,723 packaged map names were accounted for: 58 interiors, 2,664 exterior
maps outside this audit scope and one separately scanned auxiliary map. Two
optional section names were absent from the package and were recorded as such.

These additional 31 flagged faces are import-risk findings, not proof of the
same root cause, visible holes or broken collision. Passing this plane check
does not certify an entire interior. No map was modified. The repair remains
limited to Balmora Temple. Future imports should retain this check alongside
source coverage, native rendering and ordinary collision-route validation.

## Temple plane defect and import risk: 2026-10-06T20:06:10+03:00

Affected evidence: v0.0.29-rc1. This is a confirmed exported-face-plane defect,
with a Temple-only repair candidate; the complete Temple geometry/collision
failure remains open. First shipped fixed version: none.

Merged polygons can begin with three nearly collinear vertices. The old
placement exporter normalizes their cross product to construct the BSP plane,
even though the merge stage carries a stable source normal. Tiny coordinate
errors then produce a plane that does not contain the polygon's other vertices.
The incorrect plane is already in the BSP before the engine loads it. Preserved
mesh counts, bounds and triangle totals do not establish correct face planes.

The sealed Temple has 13 faces with vertex-to-plane error above 0.05 BSP units.
Examples: model 38 / face 7961 reaches 31.487 units, model 39 / face 8189 reaches
27.110, and model 95 / face 23838 reaches 7.587. Replaying the exact cached source
triangles through the production merge/split and old placement reproduces the
bad planes in those models. This confirms a correctness failure; no speed or
memory optimization has been demonstrated. Those 13 faces represent less than
0.6% of total face area, so they cannot yet be claimed to explain every gap.

The candidate uses a whole-polygon area normal and validates every vertex
against its plane, without projecting or discarding source geometry. It rejects
nonfinite, degenerate or nonplanar output. The production room builder opts in
only for explicit map identity `bmtemple`. Focused validation passed 23 checks;
all 13 measured errors disappeared in exact polygon replay, with worst float32
error 0.000503 units across 35,190 inline faces. Non-Temple output controls remain
byte-identical. A rebuilt-map native comparison and ordinary collision route
are still required; this is not a full Temple repair acceptance.

For future imports, audit original placements/triangles, merged polygons,
serialized face planes and native visibility/collision separately. Validate
finite normalized planes, whole-polygon area and maximum vertex-plane distance
after serialization; retain face/model/reference identities and input hashes.
Include near-collinear leading edges, large offsets, transforms, UV splits and
intact control rooms in regression coverage. A read-only packaged-interior
audit is in progress. Do not apply the Temple repair to other areas on the
strength of this finding alone. See the [Temple issue](BALMORA-TEMPLE-GEOMETRY-29.md).

## Native and loader discriminators: 2026-10-06T18:49:45+03:00

The original RC1 engine and unchanged Temple BSP reproduced missing lower-room
regions near local 931,1052,3701 and 1063,1048,3700 in FS-UAE. Noclip placement,
rounded positions and quantized view angles make this a rendering diagnostic;
ordinary walking collision acceptance was not established. The intact upper
route was not revisited in this bounded run. Some areas remain intact as the
maintainer reported. No Temple repair has been implemented or delivered.

All 185 inline entity origins fit the transport range and touch the same empty
world leaf at the checked poses. The actual loader passed address/undefined
behavior sanitizer checks. All 35,242 render faces reference planes 0 through
14,622; signed plane overflow is not this artifact's cause. Higher plane totals
include collision planes. Structural export preservation alone does not prove
correct runtime display or collision.

Changing surface ordering/culling did not restore the missing structures.
Logged use was 6,719 of 12,289 surfaces and 13,503 of 24,576 edges, without
observed exhaustion. At the rounded primary pose, noclip-off was refused as
inside solid; later movement remained noclip and is excluded from walking
evidence. Next useful check is placement-specific brush submission and face
rejection compared with the intact upper control. Cause remains unknown.

## Original mesh completeness: 2026-10-06T15:03:42+00:00

All 31 audited structural NIF model sources used by 62 architectural placements
contain 12,913 visible triangles; exported packets retain exactly 12,913.
Current exporter output matches every cached packet byte-for-byte, with bounds
and material face ranges intact. The audit found no hidden-shape or strip
triangles; 1,548 collision-ancestry triangles are excluded from visual export
under the current policy. That exclusion is not proof that runtime collision is
correct. Combined with the earlier packet/BSP area and bounds check, no broad
structural import loss or placement offset is demonstrated for this subset.

Investigate face winding, BSP leaf/visibility membership, runtime culling and
collision at the damaged lower locations versus the intact upper control.
No cause or fix is proven. Latest additional pose: local931,1052,3701,
SE131/pitch8 at game10:21. Geometry edits remain limited to Balmora Temple.

## Structural packet/BSP comparison: 2026-10-06T14:46:55+00:00

A read-only comparison of all 62 architectural instances in the exact packaged
Temple found no missing architectural entity, surface-area differences below
0.1%, and transformed bounds agreeing within 0.000031 runtime units. This checks
the exported MWG geometry against sealed BSP polygons after applying the actual
entity `angles` field. An initial diagnostic read only `angle`; that comparison
was corrected before attributing any placement error to the game.

This narrows the loss search: there is no evidence of large architectural offsets
or widespread surface collapse in the packet-to-BSP stages. Original NIF export
completeness, normals/winding, runtime visibility/culling and collision still need
independent checks. Preserve the damaged lower areas and intact upper/stair route
as separate controls. An omitted rope placement does not identify a visible strip.
Cause remains unproven; no Temple repair or fixed version is claimed. Geometry
changes, once justified, remain explicitly limited to Balmora Temple.

## Lower-section follow-ups and pipeline regression requirement: 2026-10-06T14:01:20+00:00

Additional maintainer RC1 captures show thin horizontal remnants and open lower
structures at local1016,1033,3701 (SW204/pitch13,08:56), 1061,1056,3700
(E072/pitch31,09:24), and1062,888,3697 (SW207/pitch46,09:50).
The last view shows a largely open damaged section. The earlier correction
still applies: other sections, including the tested upper route/stairs, are intact.

Curved/hollow structural conversion and offset handling are maintainer-suggested
diagnostic leads, not confirmed causes. Identify each apparent strip's source
piece before labeling it a collapsed wall; a retained trim/rope can coexist
with an omitted wall. Match source placement IDs, surfaces and collision.

The eventual repair must add a reusable interior-pipeline regression: retain
selected structural references, transformed surface coverage and matching
collision at broken and intact control locations. Shift a synthetic interior
with its door arrivals and collision, retaining equivalent geometry across
large positive/negative local offsets. Exercise curved/hollow pieces and
post-assembly processing. Stage-specific counts and unexplained losses must
fail validation rather than accepting a successful compiler exit alone.
These regression requirements are recorded; no repair is claimed yet.

## Scope correction and pipeline audit: 2026-10-06T13:57:39+00:00

The maintainer clarified that the damage is **partial**, not a wholly absent interior:
some Temple areas retain walls and ceilings. The upper area and the stairs
leading to it looked usable in the latest RC1 playtest. Preserve this intact
route as a regression control while repairing the broken sections.

Additional evidence: thin horizontal strips where walls should be, local
1033,885,3701, NE050/pitch7 at06:50; missing ceiling sections near
1035,882,3701, NE046/pitch-49 at07:13. The maintainer-approved upper-area control is
near1170,1036,3700, S183/pitch-5 at08:29. HUD readings are approximate integer
poses. Seven screenshots now support the issue; captures remain private.

Classification: **major interior geometry/collision failure** with conversion/
BSP loss suspected. Do not reduce this to a missing-texture issue. Conversely,
thin remnants do not prove that the renderer is faithfully drawing complete
input: conversion, assembly and runtime visibility still need comparison.

The historical distance-filter defect is documented in
[Interior coordinate culling](../INTERIOR_COORDINATE_CULLING.md). Current
`prepare_area.build_room` passes explicit exported reference IDs and retains
dressing for Balmora, so the old default736-unit selector is not sufficient
evidence of this RC1 cause. Verify the actual packaged lineage and later stages.
Llarara Omayn259838 appears in the earlier [ground-contact findings](../NPC_GROUND_CONTACT.md);
that is a separate corroborating investigation lead, not proof of a shared cause.

Required first diagnostic: original Temple reference IDs and source triangles,
selected/exported intermediate geometry, base `.map`/BSP, assembled mesh BSP,
post-processing and sealed RC1 BSP. This pipeline compiles the `.map` enclosure
first and then appends original meshes, so architectural triangles must not be
counted as lost merely because the intermediate `.map` contains only enclosure
brushes. Compare actual geometry and collision coverage at both damaged and
intact positions. No fix or native repair acceptance is established yet.

Updated 2026-10-06T13:53:32+00:00. **Open, major geometry/collision defect; final-release blocker.**

| Field | Evidence |
| --- | --- |
| Reported build / environment | v0.0.29-rc1 private playtest / WinUAE |
| First report date | 6 October 2026 |
| Location | Balmora, Temple interior; configured map `bmtemple` |
| Primary maintainer-reported local XYZ | 1063, 1048, 3700 |
| Direction / pitch / game time | E 076 / 65 / approximately 05:28 |
| Additional screenshot positions | 1072,1063,3701 at 05:22; 975,1026,3701 at 05:50; 1071,870,3700 at 06:11 |
| Coordinate qualification | Local HUD coordinates; no exterior global coordinate. Preserve the typed primary position as reported; pixel transcription is not a higher-precision pose. |
| Symptoms | Multiple absent/broken wall, floor and connecting structural surfaces; maintainer can accidentally pass through gaps |
| Cause / introducing version | Unknown; no last-known-good comparison established |
| Fixed / first shipped fixed version | N / none |
| Repair candidate | Not yet established |

## Reproduction

Enter Balmora Temple in RC1. Walk the interior toward the primary position and
the additional locations above, turn through the reported views and look up/down
across the connecting surfaces. Several black/open gaps appear where room walls,
floors or adjoining structures should be. The maintainer reports ordinary movement
can cross the missing geometry. Four retained private captures document the
progression from one suspected missing wall to multiple wall/floor failures.
An independent FS-UAE-in-Docker reproduction remains pending.

Expected: complete authored room boundaries and usable connected floors, with
correct visible geometry and collision. A visual patch without restored collision
does not satisfy this report; invisible blocking planes alone do not satisfy it.

## Investigation and repair plan

Bind the configured Temple entry to the exact packaged BSP and source placements.
Compare source identity/transform, conversion output, packaged model/face counts,
render visibility and collision hull coverage around each reported position.
Distinguish omitted conversion/packaging from culling, face orientation, BSP
partitioning or runtime geometry failure. These are hypotheses, not established
causes. A historical Temple memory warning is not proof of geometry omission.
Do not simplify or remove required architecture as a budget workaround.

Correct the established stage, rebuild an isolated candidate, then test actual
FS-UAE gameplay inside Docker with normal walking and looking, torch off/on,
both passage directions, entry/exit and save/reload. Retain identical-pose before/
after evidence and collision probes for the reported gaps. Record source/packaged
coverage and RAM costs. Update the exact first fixed version only after the
repair is packaged and verified; keep RC1 and its evidence immutable.

## Related lighting observation

The maintainer twice reports carried torches work noticeably better indoors than
outdoors, including the Temple. Compare near/far surface and NPC response at
fixed radius/strength/time without assuming this causes missing architecture.
Track the surface-strength work in [torch notes](../TORCH.md) separately from
this geometry/collision defect.

See [issue index](../BUGS.md), [RC1 tracker](../history/checkpoints/BUGS-v0.0.29-RC1.md),
[coverage](../ASSET_COVERAGE.md) and [roadmap](../ROADMAP.md).

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Converter applied a NIF root rotation that Morrowind ignores; the rebuilt Temple matches OpenMW at the reported views in FS-UAE. Owner informally rated the dev5 look OK; lower-level walking/collision and formal owner acceptance pending. [Record](BALMORA-TEMPLE-GEOMETRY-29.md).
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Mesh converter geometry (`converter-geometry`). Converted faces must be planar, wound to their plane, non-degenerate and within engine ranges; checked by the face validator. See [families](README.md#families).

- [ACTOR-BAKE-GATE-WARN-ONLY-72](ACTOR-BAKE-GATE-WARN-ONLY-72.md): A normal build only warns about actor models with openings, broken joins or thinned limbs, so they reach the game unchecked
- [ACTOR-BAKE-NO-SEAM-STOP-68](ACTOR-BAKE-NO-SEAM-STOP-68.md): The creature library's default bake route and the residents' bake run no seam check, so models with open seams and thinned limbs reach the image unjudged
- [ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72](ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72.md): Creature models: each drawn vertex is rounded to one step of the model's whole pose box (about 0.17 to 0.25 units on the black bear), so a part less than five steps across cannot keep four fifths of its width or depth in every pose, even unreduced
- [ACTOR-ENCODING-IDENTITY-FAILS-VERDICT-77](ACTOR-ENCODING-IDENTITY-FAILS-VERDICT-77.md): The unreduced guar, put through the 8-bit pose encoding alone, already fails the actor shape check on its hands, forearm and upper arm
- [ACTOR-HULL-CHECK-UNREAD-PASSES-72](ACTOR-HULL-CHECK-UNREAD-PASSES-72.md): The actor model check after a stage lets a model it cannot read through even in its strictest mode, and by default does not measure a model that has no recorded baseline
- [ACTOR-MODELS-WORSE-THAN-V067-72](ACTOR-MODELS-WORSE-THAN-V067-72.md): 60 reduced actor models measure worse in the outer-hull check than in v0.0.67: more open edges, more of their joins open, thinner limbs or a changed extent
- [ACTOR-VERDICT-END-OTHER-SURFACE-72](ACTOR-VERDICT-END-OTHER-SURFACE-72.md): The whole-model check can count another surface near a part as that part's end, and pass a shortened part in one pose
- [ACTOR-VERDICT-TEAR-UNMATCHED-JOINS-77](ACTOR-VERDICT-TEAR-UNMATCHED-JOINS-77.md): The actor verdict could pass a reduced model with a new opening at one join when a different join opens wider in the original
- [AKULAKHAN-PALE-PANELS-TEXTURE-75](AKULAKHAN-PALE-PANELS-TEXTURE-75.md): In Akulakhan's Chamber some faces of Akulakhan's frame show flat pale grey-pink panels instead of their texture
- [ASH-TREE-HOLES-62](ASH-TREE-HOLES-62.md): The reduced-polygon ash tree in the Ashlands shows holes in its surface
- [ASTIUS-STAIRS-VERTICAL-PLANE-69](ASTIUS-STAIRS-VERTICAL-PLANE-69.md): Astius Hanotepelus' House, Balmora: a dark vertical plane stands across the staircase where the steps should be
- [ATRONACH-FLAME-MESH-62](ATRONACH-FLAME-MESH-62.md): The flame atronach's reduced mesh is broken and it has no flames
- [AW-20260928-21](AW-20260928-21.md): Exterior Census door/wall overlap
- [AW25-02](AW25-02.md): Dry valleys and rises rendered as flooded after coarse terrain conversion
- [BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75](BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75.md): The collision built for Tel Aruhn's great arch stands about 55 units above the spiral ramp where the ramp passes through it, higher than a step
- [BALMORA-GROUND-DENTS-51](BALMORA-GROUND-DENTS-51.md): Sharp V-shaped dents in Balmora s ground beside the canal wall (cell -3,-2), reported by the maintainer as back
- [BSP-LIGHT-01](BSP-LIGHT-01.md): Vodunius face lightmap range exceeded its lighting lump
- [BUILD-INTERIOR-INDEX-ROUTED-33](BUILD-INTERIOR-INDEX-ROUTED-33.md): Full build stops in the interior stage: the prison ship collision index expects a convex-piece chain, but the converter now routes large standing hulls
- [BUILD-SEYDA-OCEAN-FLOOR-40](BUILD-SEYDA-OCEAN-FLOOR-40.md): Expanded Seyda ocean terrain collapses onto the fixed BSP seal
- [BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76](BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76.md): The terrain fit left one point of Solstheim's ground without a ground face, and the build stopped
- [CANDLESTICK-CANDLES-FLOAT-67](CANDLESTICK-CANDLES-FLOAT-67.md): The candles of the three-candle Silver Candlestick do not touch the holder and seem to float
- [CAVERN-SHRINE-WHITE-COLUMN-72](CAVERN-SHRINE-WHITE-COLUMN-72.md): In the Facility Cavern a solid white column is drawn above the Sixth House shrine, where a blue-green steam and a mist are placed
- [CENSUS-SHELF-PLATE-BAKED-67](CENSUS-SHELF-PLATE-BAKED-67.md): Census and Excise Office: a plate on the bookshelf is drawn as part of the room and cannot be taken, although in the original it is a separate item
- [CHIM-CAVE21-NONCONVEX-FACE-48](CHIM-CAVE21-NONCONVEX-FACE-48.md): The cave piece shared by in_moldcave_21, in_mudcave_21, in_pycave_21 and in_lavacave_21 has a non-convex face, so its collision falls back to the piece chain in every room that uses it
- [CHIM-COLLISION-ROOM-FILLED-54](CHIM-COLLISION-ROOM-FILLED-54.md): One convex collision piece fills the room above a floor of the same mesh: seven trapdoors and a Redoran hut door cannot be used
- [CHIM-DOCK-TERRAIN-SEAM-47](CHIM-DOCK-TERRAIN-SEAM-47.md): A pale sliver gap shows where a dock end meets the ground (Bitter Coast, cell -5,-6)
- [CHIM-DOOR-TERRAIN-COARSE-54](CHIM-DOOR-TERRAIN-COARSE-54.md): The 128-unit terrain tiles bridge the dip a door sits in: two Dwemer doors have ground 170 to 190 units above the threshold
- [CHIM-ROCKS-OPEN-SHELLS-43](CHIM-ROCKS-OPEN-SHELLS-43.md): Several rock meshes on CHIM do not close up: open faces where the rock should be solid
- [CHIM-ROOM-LAVA-TOP-ROUNDING-48](CHIM-ROOM-LAVA-TOP-ROUNDING-48.md): A lava room was kept as a room map: the pool top compared rounded (record -66.55, brush -66.56)
- [CHIM-STRIDER-SCALED-SEAMS-36](CHIM-STRIDER-SCALED-SEAMS-36.md): Seyda Neen's silt strider (scale 0.89 variant) still shows open seams; Balmora's (scale 1.0) is closed
- [CHIM-TERRAIN-DIAGONAL-40](CHIM-TERRAIN-DIAGONAL-40.md): Terrain triangle diagonals differ from the OpenMW 0.48 reference
- [CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72](CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72.md): Two Caldera chimneys draw grey steam puffs, although the original's particle texture for their smoke decodes as fully transparent, so the original may show no smoke there
- [CONVERT-COLLISION-FALLBACK-32](CONVERT-COLLISION-FALLBACK-32.md): Five Balmora meshes fall back to a collision union in qbsp
- [CONVERT-DEGENERATE-FACES-32](CONVERT-DEGENERATE-FACES-32.md): The converter writes degenerate faces (no area, slivers, repeated vertices)
- [CONVERT-FACE-PLANE-32](CONVERT-FACE-PLANE-32.md): Converter takes a merged face's plane from its first three vertices
- [CONVERT-FACE-WINDING-32](CONVERT-FACE-WINDING-32.md): Six prison faces are wound opposite to their plane side
- [CONVERT-MERGE-NONPLANAR-32](CONVERT-MERGE-NONPLANAR-32.md): Merged polygons can be slightly non-planar (up to about 0.05 units)
- [CONVERT-QHULL-FLAT-32](CONVERT-QHULL-FLAT-32.md): Collision building fails on a flat mesh (chitin shortbow)
- [CONVERT-TEXCOORD-RANGE-32](CONVERT-TEXCOORD-RANGE-32.md): Converter does not check the 16-bit texture-coordinate range
- [CRASH-BMODEL-NO-EDGES-CAVERN-72](CRASH-BMODEL-NO-EDGES-CAVERN-72.md): The game stops with "no edges in bmodel" when Dagoth Ur is struck down in the Facility Cavern
- [CREATURE-MESH-HOLES-62](CREATURE-MESH-HOLES-62.md): The Alit model has a hole in its upper torso, and the inspect line shows health 0.0 while it fights
- [EXPANSION-ROOMS-REFUSED-66](EXPANSION-ROOMS-REFUSED-66.md): Seven expansion rooms are not converted: the room stage refuses them
- [EXTENT-RATIO-ROUNDED-BEFORE-LIMIT-77](EXTENT-RATIO-ROUNDED-BEFORE-LIMIT-77.md): The outer measures check rounded the size ratios before comparing them with the limit
- [EXTENTS-RULE-OLD-INTERIORS-32](EXTENTS-RULE-OLD-INTERIORS-32.md): The v0.0.32 extent rule breaks the lightmaps of interiors converted before the grid fix
- [GEO-01](GEO-01.md): Giant mushroom cap gaps after material-wise mesh reduction
- [GEO-03](GEO-03.md): Canonical clipping stored reversed-winding fragments
- [GHOSTFENCE-NO-ANIMATION-46](GHOSTFENCE-NO-ANIMATION-46.md): The Ghostfence's shimmering curtain does not move: its texture scroll is dropped by the converter
- [HAIR-VERDICT-NO-END-MEASURE-72](HAIR-VERDICT-NO-END-MEASURE-72.md): The hair check of the model bake has no length measure, so a hair shortened by less than one unit passes it
- [HAMMOCK-CANVAS-NOT-DRAWN-70](HAMMOCK-CANVAS-NOT-DRAWN-70.md): In the Ulummusa mine the hammocks are drawn as their frame only: the cloth between is missing
- [HEAD-CULL-DROPS-PARTLY-SEEN-FACE-77](HEAD-CULL-DROPS-PARTLY-SEEN-FACE-77.md): A facial triangle with an exposed strip under the hair could be removed, leaving a hole the seam stop passed
- [HELD-BLADE-EDGE-ON-61](HELD-BLADE-EDGE-ON-61.md): A held weapon seen edge-on from behind in third person shows only its hilt: the thin blade draws no pixels
- [HORS-SUPER-SEAMS-OPEN-78](HORS-SUPER-SEAMS-OPEN-78.md): With the super test preset loaded, open seams show on the character
- [HULL-RATCHET-MISSES-SEAM-CLEARANCE-77](HULL-RATCHET-MISSES-SEAM-CLEARANCE-77.md): The actor hull comparison could pass a model whose seams opened wider or whose clearance shrank
- [INLAND-SHORE-29](INLAND-SHORE-29.md): v0.0.29-dev1: Angular/jagged inland shoreline
- [INTERIOR-HULL-CHAIN-33](INTERIOR-HULL-CHAIN-33.md): The Arena Pit's main structure collides through one chain of 36,545 clipnodes; every trace in the room walks it
- [LAVA-POOL-NOT-LAVA-NAMED-66](LAVA-POOL-NOT-LAVA-NAMED-66.md): The hot-oil pools of two Sotha Sil rooms were refused as lava pools without upward lava faces, so both rooms were not converted
- [LIGHTMAP-GRID-31](LIGHTMAP-GRID-31.md): Some baked lightmaps sit one sample row or column off
- [LIGHTMAP-TAIL-31](LIGHTMAP-TAIL-31.md): Interior lightmap: the last face points past the end of the lighting lump
- [MESH-EBONHEART-DRAGON-PEDESTAL-42](MESH-EBONHEART-DRAGON-PEDESTAL-42.md): Ebonheart: the Imperial dragon statue floats; its converted model starts 236 units above its origin, nothing below
- [MESH-EXTENT-GRID-31](MESH-EXTENT-GRID-31.md): Grid-exact mesh faces exceed the 256-texel surface limit on the 68040
- [MESH-LOD-OPEN-SEAMS-33](MESH-LOD-OPEN-SEAMS-33.md): Static mesh reduction pulls open parts apart: the Silt Strider's hull shows the sky through its shell seams
- [MESH-LOD-TORN-MESHES-33](MESH-LOD-TORN-MESHES-33.md): Island-wide seam audit: 49 reduced meshes tear their seams (town flora, rocks, the arrival ship)
- [MESH-MUCKSPUNGE-SEAM-43](MESH-MUCKSPUNGE-SEAM-43.md): A muckspunge shows a black six-sided seam line across its top
- [MESH-REDUCTION-SEAMS-62](MESH-REDUCTION-SEAMS-62.md): Reduced actor models lose seams and thin their limbs, and nothing compared them with the original
- [MESH-VIVEC-CAP-GAP-38](MESH-VIVEC-CAP-GAP-38.md): Vivec giant mushroom cap has a visible opening
- [MESHOPT-SEAM-GATE-RETURNS-FAILING-77](MESHOPT-SEAM-GATE-RETURNS-FAILING-77.md): The mesh reducer's whole-model seam check can keep a reduced result with a new opening when the reduction removed the points where another part was attached
- [MIST-STATIC-WHITE-SCREEN-79](MIST-STATIC-WHITE-SCREEN-79.md): In a dark tomb the mist is drawn as upright screens of bright white dots
- [NPC-GALLERY-SPIKE-33](NPC-GALLERY-SPIKE-33.md): One gallery model has a vertex 12 units outside its source shape (simplifier spike)
- [NPC-HAIR-STRAND-BYTE-GRID-72](NPC-HAIR-STRAND-BYTE-GRID-72.md): Resident models: a hair strand thinner than one step of the model's vertex grid loses part of its outline after the encoding, even unreduced, because the rounding turns some of its triangles over
- [NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md): Character bake: when a head's minimum share does not fit beside a hair kept whole, the bake splits the budget again without the minimum and the head falls to a few dozen triangles, with no message
- [NPC-JOINT-GAPS-33](NPC-JOINT-GAPS-33.md): NPC bodies open at the joints: each body part is reduced on its own and pulls back from the part it meets
- [NPC-WAIST-GEOMETRY-69](NPC-WAIST-GEOMETRY-69.md): Sugar-Lips Habasi's hip and waist are drawn as a stiff flat many-sided plate instead of the body and clothing shape
- [OUTER-HULL-DEAD-POSE-AGAINST-STANDING-72](OUTER-HULL-DEAD-POSE-AGAINST-STANDING-72.md): The actor model check after a stage measures a body that starts dead, baked lying in its death pose, against the original standing, so every such body fails on the check's own fault
- [PRISON-SHIP-TABLE-DARK-TRIANGLE-67](PRISON-SHIP-TABLE-DARK-TRIANGLE-67.md): A large dark triangle lies across the table in the prison ship hold
- [REDUCE-FALLBACK-UNLOCKS-SEAMS-72](REDUCE-FALLBACK-UNLOCKS-SEAMS-72.md): When the protected seams of an actor model part exceed its face budget, some fallback paths of the reduction drop the seam locks and retry, and the later checks only warn, accept a recorded failure or allow an override
- [REDUCE-TWO-SIDED-SHEET-KEPT-WHOLE-72](REDUCE-TWO-SIDED-SHEET-KEPT-WHOLE-72.md): Coupled actor reduction: a part whose triangles are all repeated with the opposite winding is never reduced, so the black bear's head keeps its 2,568 faces and the body is cut from 970 faces to 104
- [ROCK-DRAWN-LOWER-THAN-ITS-SHAPE-79](ROCK-DRAWN-LOWER-THAN-ITS-SHAPE-79.md): Large rocks outdoors are drawn lower than the original's shape, so people and creatures on them stand in the air
- [ROOM-EFFECT-MODEL-NO-TRIANGLES-66](ROOM-EFFECT-MODEL-NO-TRIANGLES-66.md): A summoning effect model without drawn triangles refused the whole Dome of Sotha Sil room
- [ROUTED-HULL-NODE-ORDER-33](ROUTED-HULL-NODE-ORDER-33.md): A routed standing hull can start above nodes it reaches; the engine stops with "SV_RecursiveHullCheck: bad node number"
- [SEAM-AUDIT-IGNORES-RIM-TEARS-54](SEAM-AUDIT-IGNORES-RIM-TEARS-54.md): The seam audit reports meshes with torn rims as ok
- [SEAM-STOP-ACCEPTS-THINNED-LIMB-72](SEAM-STOP-ACCEPTS-THINNED-LIMB-72.md): The seam check of the actor model reduction passes a limb pinched to a tenth of its thickness, although another measurement of the same check reports the thinning
- [SEAM-STOP-ENTRY-BYPASSES-FAIL-72](SEAM-STOP-ENTRY-BYPASSES-FAIL-72.md): A model with an extra-faces entry passes the seam check whatever its geometry, even when the check is set to fail
- [SEYDA-GROUND-BRIDGES-PONDS-69](SEYDA-GROUND-BRIDGES-PONDS-69.md): The coarse terrain of the town map fills in small ponds and dips around the Bitter Coast town, so some lily pads and roots are hidden
- [SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md): Some houses and huts of Seyda Neen lack outside windows and other facade details after their models were reduced
- [SHIP-HULL-STRIPS-WRONG-PLANE-79](SHIP-HULL-STRIPS-WRONG-PLANE-79.md): Narrow plank edges of the prison ship's hull have a wrong stored plane, so they can show through the deck as thin lines
- [SKY-GROUND-28](SKY-GROUND-28.md): Rebuilt LAND faces invisible; clouds scroll too fast
- [SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md): Outdoor smoke and steam puffs are drawn as opaque blue-grey blobs of one sprite, without the see-through fade of the original and without each emitter's own colour
- [SOL-GLACIER-ICE-BROWN-SHEER-68](SOL-GLACIER-ICE-BROWN-SHEER-68.md): The Mortrag Glacier's ice draws brown instead of white and shows a sheer vertical drop where the original slopes
- [TEL-NAGA-LOWER-DOOR-SET-DOWN-ABOVE-GROUND-76](TEL-NAGA-LOWER-DOOR-SET-DOWN-ABOVE-GROUND-76.md): Tel Naga Great Hall's lower door sets the player down about 160 units above the ground, and no walk reaches the door
- [TOOL-ALIAS-FRAMES-33](TOOL-ALIAS-FRAMES-33.md): The alias model writer refuses more than 32 frames
- [TOOL-SIMPLIFY-MANIFOLD-32](TOOL-SIMPLIFY-MANIFOLD-32.md): Mesh reduction can return open or non-manifold meshes
- [TOWN-PAVEMENT-WEDGE-62](TOWN-PAVEMENT-WEDGE-62.md): A wedge of pavement sticks up from the street in Suran, the same kind of fault as once seen in Balmora
- [VERDICT-EMBEDDED-LIMB-BODY-RING-72](VERDICT-EMBEDDED-LIMB-BODY-RING-72.md): The actor verdict's width and depth at a cut measure the body's ring, not the limb's, where the limb's faces are a patch of one closed skin
- [VERDICT-END-LIMIT-ABSOLUTE-72](VERDICT-END-LIMIT-ABSOLUTE-72.md): Actor geometry verdict: a part's end may fall up to 1.0 unit short whatever the part's length, so a small claw can lose a fifth of its length and pass
- [VERDICT-END-ROW-PATCH-SLIVER-77](VERDICT-END-ROW-PATCH-SLIVER-77.md): The actor check can report a limb's end as too short when its own labelled faces end in a thin sliver inside a neighbouring part, though the surface there is intact
- [VERDICT-FLAT-LIMB-GIRTH-UNJUDGED-72](VERDICT-FLAT-LIMB-GIRTH-UNJUDGED-72.md): Actor geometry verdict: a limb part whose every cut reads flat on both cross axes has no width or depth judged, and the verdict still counts it as passing
- [VERDICT-IDENTITY-OWN-POSE-BOX-72](VERDICT-IDENTITY-OWN-POSE-BOX-72.md): Model checks: the identity calibration rounds the unreduced source on its own vertex grid, not on the model's, so a thin part can read thinned on the model and kept on the identity by rounding alone
- [VERDICT-INPUTS-UNREAD-MODELS-72](VERDICT-INPUTS-UNREAD-MODELS-72.md): Actor geometry verdict: 51 of a build's actor models cannot be read and stay unverified (33 creatures with an appended humanoid animation table, 13 corpse death poses, a creature without a keyframe file, three residents without a standard skeleton, a person whose hair has no geometry)
- [VERDICT-LIMITED-IGNORES-MAGNITUDE-72](VERDICT-LIMITED-IGNORES-MAGNITUDE-72.md): Whole-model check: a failure the identity calibration also fails at the same measure is called encoding-limited however far below the identity the model is, so a part that is gone reads as the encoding's limit
- [VERDICT-NEIGHBOUR-LOOP-IN-MODEL-RING-77](VERDICT-NEIGHBOUR-LOOP-IN-MODEL-RING-77.md): The actor geometry check counted a neighbouring part's surface into a part's ring, so a thinned torso could pass beside an attached arm
- [VERDICT-RATIO-ROUNDED-BEFORE-LINE-72](VERDICT-RATIO-ROUNDED-BEFORE-LINE-72.md): Actor geometry verdict: a part kept at 79.96 to 79.99 % of the original's width or depth passes the 80 % line, because the share is rounded to three decimals before the comparison
- [VERDICT-REFERENCE-ON-TABLE-SKELETON-77](VERDICT-REFERENCE-ON-TABLE-SKELETON-77.md): The actor check compares a reduced creature with its source posed on the reduced skeleton, so changes from the skeleton reduction are never judged
- [VERDICT-RING-SELECTION-DROPS-SMALL-PART-72](VERDICT-RING-SELECTION-DROPS-SMALL-PART-72.md): Actor geometry verdict: at a cut through a part under about two grid steps across, the drawn outline selection drops segments the encoder's rounding moved toward a neighbouring surface, so the unreduced model fails its own measure there
- [VERDICT-WHOLE-MODELS-NEVER-JUDGED-77](VERDICT-WHOLE-MODELS-NEVER-JUDGED-77.md): Creature models kept whole are never judged by the actor check at the end of the creature bake
- [VERDICT-WINDOW-PLANE-PICKED-BY-CANDIDATE-72](VERDICT-WINDOW-PLANE-PICKED-BY-CANDIDATE-72.md): Actor geometry verdict: each candidate's cut is compared with the original at whichever of nine nearby planes suits it best, so a thinned cut on a tapering part can pass
- [WEREWOLF-FP-CLAWS-CUT-BACK-74](WEREWOLF-FP-CLAWS-CUT-BACK-74.md): In werewolf form the first-person model has nine of its ten claws cut back to the fingertips, and the reduction check passes it
- [WEREWOLF-HEAD-NOT-REDUCED-68](WEREWOLF-HEAD-NOT-REDUCED-68.md): The outer-measures reduction leaves the werewolf's head whole at every target and reports that as a pass
- [WOLVERINE-BANK-LAND-BAKE-75](WOLVERINE-BANK-LAND-BAKE-75.md): West of Wolverine Hall's water door in Sadrith Mora, the built land of the bank differs from the original: faces of 54 to 60 degrees where the original is 42 to 50, and a band of 33 degrees, 10 to 35 units above the original, that a player can stand on up to the dock's corner

Related bugs in other categories:

- [CONVERTER-ROOT-ROTATION-30](CONVERTER-ROOT-ROTATION-30.md): Converter applied NIF root-node rotation to placed meshes

<!-- END GENERATED CATEGORY -->
