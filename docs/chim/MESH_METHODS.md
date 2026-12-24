# CHIM mesh methods

_Last updated with AmiWind v0.0.76-dev2 (23 December 2026)._

<!-- contents start -->
## Contents

- [Planar merge](#planar-merge)
- [meshoptimizer with locked borders](#meshoptimizer-with-locked-borders)
- [The method table and its rule](#the-method-table-and-its-rule)
- [Measured](#measured)
  - [Tel Uvirith cell (10,1) diagnostic, 12 October 2026](#tel-uvirith-cell-101-diagnostic-12-october-2026)
- [Hot models](#hot-models)
  - [The everywhere rows in the rooms](#the-everywhere-rows-in-the-rooms)
  - [Method 2: hand-made meshes](#method-2-hand-made-meshes)
  - [Stronger rows for the camps and Ald'ruhn](#stronger-rows-for-the-camps-and-aldruhn)
- [The surface route](#the-surface-route)
- [Selecting a method](#selecting-a-method)
- [Determinism, keys and checks](#determinism-keys-and-checks)
- [Licence](#licence)
  - [Cell (10, 1): shared lantern/support and fixed-stage diagnostic (2026-10-12)](#cell-10-1-shared-lanternsupport-and-fixed-stage-diagnostic-2026-10-12)
  - [Ash-tree sprite trial (2026-10-12)](#ash-tree-sprite-trial-2026-10-12)
  - [Door panel candidate (2026-10-12)](#door-panel-candidate-2026-10-12)
  - [Fixed construction-state conversion](#fixed-construction-state-conversion)

<!-- contents end -->

How the CHIM builder turns each mesh into Quake faces. Quake faces are convex planar polygons, not
triangles, and every face costs memory in the CHIM zone and time in the renderer, so the builder makes as
few faces as the shape allows. Three methods exist and all stay selectable:

What each method makes of every placed model, outdoors and in the rooms, with its quality (open edges, torn seams,
shape error) and the method in use, is in the [model census](../MODEL_CENSUS.md), which every build writes: look a
model up there before changing its method or adding a row, and again afterwards.

| Method | Reduction | Faces | Lossless |
| --- | --- | --- | --- |
| `converter` | the mesh's profile reducer (`static_lod.reduce_for_profile`) | the converter's polygon step (`mesh_geometry.surface_polygons`) | the method before v0.0.36-dev3 |
| `merge` (default) | the same | planar merge (`tools/planar_merge.py`), never more faces than `converter` | yes |
| `meshopt+merge` | meshoptimizer's simplifier with locked borders (`tools/meshopt.py`) in place of the profile's reducer | planar merge | no: a different reduction, chosen by measurement |

## Planar merge

The converter already merges triangles whose plane and texture mapping round to the same key, two at a
time while their union stays convex. Planar merge finds the merges that one misses:

1. **Regions.** Triangles joined across a shared edge when they have the same material, lie in the same
   plane (every corner within 0.01 units of the region's first triangle's plane) and carry the same texture
   mapping up to whole texture repeats (every corner within 0.05 texels after removing a whole-texture
   shift: the same texels). The converter's key keeps such triangles apart when their offsets differ by a
   whole repeat or round differently.
2. **Convex faces.** Each region is split into convex polygons by joining faces across their shared edges
   while the union stays convex (the Hertel-Mehlhorn convex partition), longest edges first, at most 32
   corners. Collinear corners on the outline are kept, so a neighbour's edge that meets the face there
   still meets a corner and no T-junction gap opens.
3. **Extent split.** The converter's 240-texel split, unchanged (the engine's surface limit).

The merged list is used when it has fewer faces than the converter's; on a tie the converter's stays. The
surface, materials and texture mapping are the source's, so planar merge is lossless: seams, rims and
shape are exactly those of the reduction before it.

## meshoptimizer with locked borders

For large hard-surface shells that a profile reduces (the arrival ship: ratio 0.2), meshoptimizer's
simplifier (v1.3) replaces the profile's reducer. Each material is simplified on its own to about the
profile's ratio, welded by exact position and texture coordinate first, with `meshopt_SimplifyLockBorder`:
every vertex on a material's open border keeps its exact position, so the rims where parts meet stay where
the source has them (the seam rule of [MESH-LOD-OPEN-SEAMS-33](../bugs/MESH-LOD-OPEN-SEAMS-33.md)). Every
connected part is simplified on its own (parts of at most 12 triangles stay whole, as in the default
reducer); no collapse may move the surface more than 0.25 % of the whole mesh's diagonal; and a part whose
result no longer spans its source part on every axis (a closed mast pole collapsing to a line) is kept whole.
The result references source vertices only. Planar merge then makes the faces.

## The method table and its rule

`config/mesh-methods.json` holds the default method (`merge`) and the meshes that get another one, each
with the measurement that chose it. The rows come from a rule, applied island-wide by
`tools/mesh_methods.py sweep` to every mesh a CHIM area reduces:

> a hard-surface mesh (meshes/x, d, o, i, l, not flora_ or terrain_) that its profile reduces (ratio below
> 1), with at least 200 faces by the converter, gets `meshopt+merge` when that gives fewer faces, no more
> torn seam or rim length (the seam audit) and no larger shape error (Hausdorff distance, sampled both
> ways) than the converter.

Flora, rocks and creatures keep their reducers (organic shapes: the silt strider stays on its
boundary-locked reducer, [reference models](REFERENCE_MODELS.md)). Meshes that no profile reduces (the
Vivec cantons, houses, docks) get planar merge only.

## Measured

Maintainer's data, the v0.0.36-dev3 world (Balmora, Seyda Neen, 270 CHIMport region cells), every mesh through
the converter (`prepare_mesh_bsp._prepare_model`), 11 October 2026. Render bytes: the model record's
render part (planes, vertices, texture vectors, faces, edges).

| Areas | Meshes | Faces, converter | Faces, mesh methods | Render bytes, converter | Render bytes, mesh methods |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balmora | 225 | 41,886 | 40,878 | 4,239,320 | 4,151,012 |
| Seyda Neen (planar merge; the ship below) | 60 | 21,659 | 21,115 | 2,178,844 | 2,181,736 |
| CHIMport region frames | 120 | 37,608 | 36,743 | 3,837,000 | 3,759,348 |
| **TOTALS** | **405** | **101,153** | **98,736** | **10,255,164** | **10,092,096** |

No mesh gets more faces. The largest gains are flat-sided hard surfaces: the shipwreck 3,740 to 3,657
faces, the longboat 3,302 to 3,234, Hlaalu house 06 910 to 853.

### Tel Uvirith cell (10,1) diagnostic, 12 October 2026

A bounded per-cell trial from source `3fac049` compared the original conversion, a `meshopt+merge`
override (ratio cap 0.5), and that override followed by an opt-in terrain-aware render-face cut.
These are compiled CHIM face counts and modelled active-ring peaks, not native frame times or an
accepted world build. Terrain meshes and collision inputs were excluded from mesh simplification.

| Trial | Placed faces | Stored faces | Modelled active-ring peak |
| --- | ---: | ---: | ---: |
| Original conversion | 56,830 | 41,713 | 11,970,016 B |
| Optimizer override only | 51,435 | 36,710 | 11,113,744 B |
| Optimizer override plus terrain cut | 49,925 | 35,466 | 10,964,336 B |
| Stronger all-mesh optimizer plus terrain cut | 30,985 | 21,087 | 9,045,776 B |

Against the original conversion, the optimizer alone removes 5,395 placed faces and 5,003
stored faces, with 856,272 B lower modelled peak. The added terrain cut removes 1,510 placed
and 1,244 stored faces, with 149,408 B lower modelled peak. Together they remove 6,905
placed faces (12.15%) and 6,247 stored faces (14.98%), with a 1,005,680 B (8.40%) lower
modelled peak.

The stronger row is a separate diagnostic, not the same settings as the preceding rows.
It simplifies all 44 nonterrain source meshes at ratio cap 0.2 instead of 0.5,
with maximum geometric error 0.01 of each mesh's diagonal instead of 0.0025;
locked borders and the extent guard remain. `terrain_` meshes and LAND stay
unchanged. It removes 25,845 placed faces (45.48%) from the original conversion
and 18,940 more than the earlier optimized-plus-clipped trial. The modelled
all-stage peak remains 2,803,472 B over the same budget. All 88 resolved
collision graphs match the earlier clipped candidate; the 169,776 clipnodes
and 507 terrain faces are unchanged. Format, terrain seams, hull policy and
all six doors pass offline; 699 stairs have zero failures and 41 advisories.
This is a different stair sample count from the earlier trial, not a matched
native movement test. Sixteen mesh-method regressions pass.

A hypothetical Stronghold stage-residency filter on this stronger candidate
estimates stages 0Ã¢â‚¬â€œ5 below the budget, with stage 5 at 5,941,424 B and only
300,880 B headroom. Stage 6 reaches 6,242,384 B at one sampled position:
**80 B over** the 6,242,304 B budget. The current engine does not implement
stage-selective residency; transition overlap, neighboring demand, metadata
and deferred actors remain unaccounted. The candidate has no native visual
comparison or release acceptance. In particular, this narrow modeled miss
does not turn the all-stage memory failure into a pass.

The terrain cut removed another 1,510 placed and 1,244 stored faces after optimization, clipped
918 stored faces crossing the ground, and lowered the modelled peak by 149,408 B. The final peak
still exceeds the unchanged 6,242,304 B budget by 4,722,032 B. The 507 terrain faces stayed
at the same count. All 169,776 collision clipnodes stayed at the same count, and a separate
resolved-graph comparison found equal plane tuples, child indices and hull 1Ã¢â‚¬â€œ3 roots for all
88 models; byte identity and native collision behavior have not been established.

The cut uses the cell's exact ground triangles with a recorded 0.5-unit contact overlap. It
removes shared faces only when buried at every placement; crossing faces are clipped only for
unique, unlightmapped models whose result remains a safe convex face. Format, terrain seams,
doors and the stair walk pass offline (1,363 steps, zero failures, 86 advisories), as do 13
existing terrain-cull tests. The CHIM hidden-face audit still reports "not measured"; these
trial counts do not establish a renderer-counter comparison. Matched FS-UAE/OpenMW views,
native gameplay and broader deployment remain pending. See
[CHIM-HIDDEN-FACES-33](../bugs/CHIM-HIDDEN-FACES-33.md) and
[CHIM-MOLAG-MEMORY-38](../bugs/CHIM-MOLAG-MEMORY-38.md).

A separate hypothetical stage-residency calculation on the optimized and clipped candidate
estimates active-ring peaks of 1,115,744; 1,451,376; 1,541,344; 5,113,632; 5,721,376;
6,890,304; and 7,329,328 B at Stronghold stages 0Ã¢â‚¬â€œ6. Stages 5 and 6 remain 648,000 and
1,087,024 B over budget. The current engine does not implement this stage-selective loading;
metadata, transition overlap, neighboring frames and deferred actors are not accounted for.

The maintainer repeatedly identifies lantern assemblies as visual density hotspots. In this cell,
the original streetlight mesh has 149 faces and its separate curved support has 264 faces.
Those observations do not establish that lanterns dominate the ring's memory cost.

A model-record audit of the original and optimized-plus-clipped candidates confirms that
these assemblies are unchanged by the conservative pass. The 149-face streetlight has
18 placements but one shared 26,592 B resident model. The 264-face curved support also
has 18 placements, represented by three variants at 37,920 B each (16, 1 and 1
placements). Together they account for 7,434 placement-expanded faces and 140,352 B
summed across distinct resident model records. That sum excludes textures and placement
records and is not a stage-specific ring peak. They are actionable density hotspots,
but cannot by themselves explain the multi-megabyte deficit; multiplying resident
bytes by placement count would overstate their cost.

A separate opt-in 512-unit model-tiling trial at 256-unit grain was applied after
the optimizer and terrain cut. Placed and stored faces stayed at 49,925 and 35,466,
while models rose from 88 to 96, collision clipnodes from 169,776 to 175,324,
and the modelled all-stage peak from 10,964,336 to 11,634,544 B (+670,208 B).
Its hypothetical stage-6 peak is 7,999,536 B, 1,757,232 B over budget, against
7,329,328 B and 1,087,024 B over budget without tiles. This tested setting
worsens memory; it does not rule out other subdivision strategies. Native
geometry, collision and movement acceptance remain pending.

A further root/slavemarket-focused 128-unit model-tiling diagnostic after the same
optimizer and terrain cut also kept 49,925 placed and 35,466 stored faces. It
raised the model count from 88 to 174, clipnodes from 169,776 to 193,228, and
the modelled all-stage peak from 10,964,336 to 13,282,192 B (+2,317,856 B).
Although the largest model block fell from 645,312 to 327,360 B, the extra
pieces made total residency worse. Three hull-limit checks failed (maximum
depth 3,081). This targeted tile setting is rejected; the result does not
evaluate layout sectors or every model subdivision method.

This cell trial builds on substantial earlier conversion and optimization work in Seyda Neen,
Balmora and Vivec. The existing [CHIM feature measurements](FEATURES.md) and this page's
area table hold the established results; this diagnostic does not remeasure or replace them.

The sweep measured all 102 meshes the dev3 world's areas reduce. One of them is a hard-surface shell, and
the rule chose it:

| Mesh | Method | Faces | Triangles | Torn seam / rim | Hausdorff (MW units) |
| --- | --- | ---: | ---: | --- | ---: |
| x/ex_de_ship (ratio 0.2) | converter | 4,046 | 1,954 | 2.2 % / 1.4 % | 204.4 (mean 4.95) |
| | meshopt+merge | 3,690 | 3,142 | 0 / 0 | 29.8 (mean 0.90) |

The ship's record is 18,364 bytes larger (339,052 against 320,688: it keeps 3,142 triangles' corners where the
converter kept 1,954), so Seyda Neen's render bytes rise by 2,892 bytes in all. The ship gets 9 % fewer faces
than before with closed seams and about a seventh of the shape error: the
converter's reducer reached its ratio by collapsing the hull's ribs and rails into slivers (many triangles
end up as faces cut by the 240-texel split), while meshoptimizer keeps every part's outline. Unbounded,
meshoptimizer reached 2,611 faces but removed the four mast poles and the rope entirely (closed thin parts
have no border to lock); the error bound and the part guard below keep them.

## Hot models

MESHOPT-HOT-MODELS-57 (30 October 2026): the places found slow on the Raspberry Pi 4 ranked by triangles x
placements (the polycount heatmap's data: the v0.0.56 build's world survey and the master file's room
references), the worst through meshoptimizer with locked borders at the default error bound (0.25 % of the
model's diagonal; ratio 0.25 is only the ceiling, the bound stops each model earlier).

| Place | Model | Triangles | Placed | After | Shape error |
| --- | --- | ---: | ---: | ---: | ---: |
| Prison ship hold (drawn faces 26,628) | in_prison_ship (shell, already reduced by its own profile) | 7,997 faces | 1 | unchanged | |
| | active_de_bed_30 | 576 | 14 | 576 (meshopt keeps it) | |
| | contain_barrel_01 | 336 | 15 | 332 (not applied) | |
| Central Ald'ruhn | ex_redoran_hut_02 | 917 | 7 | 727 | 0.27 % |
| | ex_redoran_hut_01_a | 253 | 21 | 215 | 0.26 % |
| | ex_redoran_hut_01 | 917 | 5 | 705 | 0.28 % |
| | ex_ar_01 | 4,226 | 1 | 2,142 | 0.31 % |
| | ex_redoran_tower_01 | 1,593 | 2 | 1,009 | 0.36 % |
| Ald'ruhn, Manor District (room) | in_ar_shelltop_01 | 5,529 | 1 | 2,431 | 0.33 % |
| | in_ar_shellbottom_01 | 4,781 | 1 | 2,857 | 0.29 % |
| Ashlander camps (yurts) | ex_ashl_tent_02 | 2,480 | 49 | 1,756 | 0.33 % |
| | ex_ashl_tent_01 | 2,874 | 5 | 2,434 | 0.24 % |
| | ex_ashl_tent_04 | 1,400 | 11 | 1,222 | 0.34 % |
| | ex_ashl_tent_03 (left out: 2.3 % error) | 6,904 | 4 | | |
| Dwemer pieces | ex_dwrv_statue00 | 2,365 | 10 | 1,280 | 0.31 % |

Every simplified model passes the seam gate (below) and the seam audit (no torn seam or rim). The rows live
in the everywhere recipe of `config/visual-recipes.json` (source + packet SHA-256, so a changed mesh keeps its
original), and the Manor District's shells in that room only (`config/chim-rooms.json` `recipe_rooms`). The
prison ship's hold is not helped by this method: its props are small parts with open rims that the locked
borders keep (meshopt leaves 97-100 % of them even at 1-2 % error), and its shell is already reduced harder by
its own profile; its cost is the count of props in view (14 beds, 15 barrels).

### The everywhere rows in the rooms

Up to v0.0.67-dev1 the everywhere rows reached the outdoor frames only: the CHIM rooms took a recipe only where
`config/chim-rooms.json` `recipe_rooms` named one (the Manor District), and then only its ratio rows. Since v0.0.67
every CHIM room takes the everywhere recipe as the frames do, keyed by the mesh's source and SHA-256, so only the
named model types change (VISUAL-EVERYWHERE-ROOMS-67; [interior store](INTERIOR_STORE.md#builder-changes), item 10).
Counted on the v0.0.67-dev1 run before the change: 3,079 room placements of everywhere models in 570 of 1,317 rooms
drew 667,976 faces; at the faces the same models draw outdoors that is about 471,658 (about 29 % fewer). By land:
Vvardenfell 2,954 placements (629,972 faces, about 444,927 after), Mournhold 83 (20,299, about 14,557), Solstheim 42
(17,705, about 12,174). Most of it is the urns (contain_urn_05 alone: 1,519 placements, 196 to 141 faces each) and
the paper lantern (455 placements, 182 to 128); the street lantern's shell is the largest cut per placement (66
placements, 151 to 20 faces). The rooms with the most everywhere faces are Vivec's Redoran Waistworks and the
ancestral tombs (their urns).

### Method 2: hand-made meshes

Decided for the project on 17 November 2026 (MODEL-REPLACEMENT-OBJ-67): what this page describes so far is method 1,
the conversion every model gets (its profile's reduction, planar merge or meshopt+merge by the method table, and the
recipe rows). Method 2 is a hand-made reduction of one model, for the small detailed props the simplifier cannot
reduce because their rims are open (lanterns, lamps, beds, barrels). A model with a row in
`config/model-method-2.json` is drawn by method 2 wherever it is placed, in every CHIM frame and every CHIM room,
keyed by its model path and the SHA-256 of its NIF file, so only that model type changes. Its collision, its light
(the LIGH record) and its flames stay the original's. Method 1 stays selectable per model (`"method": 1` in its row)
and for the whole build (`AMIWIND_MODEL_METHOD=1`), so every A/B runs both ways. Each row records where it came from
(batch, date, author), its counts before and after and its measured A/B.

The row holds numbers only. The builder makes the mesh and its pictures at build time from the model and textures it
exported from the user's own game files (`tools/model_method2.py`, a unit of its own kind `mesh-method2`, so no
other mesh unit's key reaches that code), and they are never part of the repository or a package.

The first row is the travel lantern `light_com_lantern_02` (kind `lantern_rings`, `tools/lantern_rebuild.py`, from the
maintainer's lantern pipeline, checkpoint 002): six four-corner rings capped top and bottom, the roof as a truncated
square pyramid (four planar sides), the source handle's 24 triangles kept as they are; 229 triangles and 166 distinct
positions become 68 and 39. The posts, braces, glass and candle behind each side are baked into one opaque picture per
side (64 x 64; the four side by side in one 256 x 64 texture: `"panels": "baked"`), or one procedural frosted picture
for every side and every placement (`"panels": "frosted"`: no game artwork, a quarter of the texture). The row takes
the frosted panels, by the memory rule below; `AMIWIND_METHOD2_PANELS=baked` or `frosted` sets every row's panels for
an A/B. The recipe's numbers are in Quake units and the OBJ texture convention, as the checkpoint
measured them; the builder works in Morrowind units, and `lantern_rebuild.py` converts at one place each way. The
rebuilt lantern keeps the original's origin and bounds (within 1e-4 Quake units).

Measured on the user's model through the converter as the rooms convert it (17 November 2026, the v0.0.67-dev1 room
export): one placement draws 58 faces instead of 203. The rooms place it 56 times in 34 rooms (53 in Vvardenfell, 3 in
Mournhold): 11,368 faces today, about 3,248 with method 2. Outdoors the game places it about a hundred times more
(the original game's placements: 88 in Vvardenfell, 16 in Solstheim). Frame time and the in-game look: not measured
yet (the first build that carries the row).

**The hand-made batches 001-004** (17 November 2026, approved by the maintainer by eye; `tools/hand_made_kinds.py`):
18 lights in three more kinds. `conservative` simplifies chosen parts of a model with its borders, texture seams and
extremes locked and keeps its textures; `profile_shell` and `dunmer_lantern` rebuild a closed shell and bake its
appearance into one picture. Each was put through the converter as method 2 and measured against what the v0.0.67-dev1
build's stores hold (faces one placement draws), with the memory as the engine holds it: a baked picture with its mip
levels against the mesh memory saved. The rule: a row is used when the texture memory it adds is at most the mesh
memory it saves.

| Models | Kind | Triangles | Faces a placement, rooms | Outdoors | Texture added | Used |
| --- | --- | --- | --- | --- | ---: | --- |
| light_de_lamp_01 to 07 (seven lamps) | conservative | 280 to 216 | 265 to 205 | rooms only | none | yes |
| light_paper_lantern_01, 02, off | conservative | 194 to 140 | 182 to 138 | 128 to 120 | none | yes |
| light_torch10 | conservative | 238 to 162 | 180 to 137 | 171 to 137 | none | yes |
| light_de_lantern_08, 12 | dunmer_lantern | 178 to 82 | 145 to 72 | 145 to 72 | 21,760 bytes (128 x 128) | no: about 7,700 bytes of mesh saved |
| light_de_lantern_04, 09, 13 | profile_shell | 168 to 112 | 151 to 99 | 151 to 99 | 87,040 bytes (256 x 256) | no: about 5,500 saved |
| light_de_lantern_02, 06 | profile_shell | 228 to 134 | 199 to 120 | 199 to 120 | 348,160 bytes (512 x 512) | no: about 7,800 saved |

The seven baked models are in the table on method 1 with their numbers until the maintainer decides; a smaller
picture would change what he approved. The simplified ones keep every open edge they had (no new hole); the shells
close most of theirs. The travel lantern's baked panels (21,760 bytes) exceed its about 15,100 bytes of mesh saved by
about 6,600 bytes before the two textures it no longer draws; its frosted panels (5,440 bytes) pass, so its row takes
the frosted panels until the maintainer decides otherwise.

### Stronger rows for the camps and Ald'ruhn

POLYCOUNT-CAMPS-ALDRUHN-57 (30 October 2026). The CHIM polycount heatmap of the v0.0.56 build puts six camps and
villages and central Ald'ruhn at the top (faces placed per cell). Which models carry those faces, from that build's
placements (every model's faces x its placements in the cell): in the three Ashlander camps the yurts alone are about
half (Urshilaku Camp 45 %, Zainab Camp 51 %, Ahemmusa Camp 57 %: ex_ashl_tent_02 about 2,140 faces a copy, 7-9
copies a camp, and ex_ashl_tent_03 about 6,460 faces a copy); in Ald'ruhn the Redoran huts, the tavern, the
buildings and their steps, windows and wall corners.

At the default error bound the yurts barely move: the simplifier keeps every open border locked (the rims where
parts and materials meet), so the count stops falling at a floor long before the ratio. These models get their own
rows: ratio 0.1, and an error bound chosen per model from a sweep of 0.25, 0.5, 1, 2, 3 and 5 % of the diagonal,
at the point where the face count stops falling. The borders stay locked at every bound, so no rim moves: every row
passes the seam gate on the whole model (no new and no lost open edge) and the seam audit (torn share 0).

| Model | Faces before | Bound | Faces after | Shape error (share of diagonal) |
| --- | ---: | ---: | ---: | ---: |
| ex_ashl_tent_02 | 1,770 (0.25 %) | 1 % | 1,264 | 3.1 % |
| ex_ashl_tent_03 (row taken out again: it changed the yurt's collision, RECIPE-ROW-MOVES-COLLISION-57) | 5,058 (0.25 %) | 0.5 % | 4,960 | 2.6 % |
| ex_ashl_tent_01 | 2,676 (0.25 %) | 1 % | 2,553 | 2.0 % |
| ex_ashl_tent_04 | 1,095 (0.25 %) | 0.5 % | 1,067 | 0.6 % |
| contain_tramaroot_02 | 360 | 1 % | 274 | 1.3 % |
| ex_siltstrider_01 | 912 | 1 % | 551 | 1.2 % |
| ex_redoran_hut_01 | 672 (0.25 %) | 1 % | 441 | 1.2 % |
| ex_redoran_hut_02 | 707 (0.25 %) | 1 % | 490 | 1.3 % |
| ex_redoran_hut_01_a | 178 (0.25 %) | 2 % | 130 | 1.5 % |
| ex_redoran_tavern_01 | 1,324 | 1 % | 1,142 | 1.0 % |
| ex_redoran_building_01 | 1,400 | 1 % | 1,000 | 1.6 % |
| ex_redoran_building_02 | 1,183 | 1 % | 840 | 1.4 % |
| ex_redoran_steps_01 | 678 | 1 % | 445 | 1.2 % |
| ex_redoran_window_02 | 116 | 1 % | 92 | 1.0 % |
| ex_redwall_corner_02 | 195 | 1 % | 146 | 1.0 % |
| contain_urn_02 | 200 | 1 % | 182 | 0.9 % |

"Faces before" is the merged face count at the default bound (0.25 %) for the models that already had a row, and
unreduced for the rest. The shape error is the largest sampled distance between the two surfaces both ways; the
yurts' larger figure is at their hide edges, not at a rim. Collision stays on the original mesh. Left out after the
sweep: ex_ashl_banner and furn_ex_ashl_guarskin (no gain, or more faces), contain_com_basket_01 (no gain).
Found on the way: ex_ashl_tent_01 at the default bound (its first row) shows 20 new open edges when the whole model
is checked, though each part passes on its own: the gate checks parts one by one, so an edge where two parts meet
can open unseen. Its new row (1 %) has none, and the gate now also checks the whole model: a simplified part that
carries a new or lost open edge of the whole result is put back whole (`meshopt._whole_model_gate`); a model that
passes keeps its output unchanged.

Faces placed per cell, the v0.0.56 build's heatmap figure and the estimate with these rows (each model's placed
faces scaled by its measured cut); the next build's tracker replaces the estimate with the measured figure:

| Cell | v0.0.56 | Estimate |
| --- | ---: | ---: |
| Urshilaku Camp (-4,18) | 63,288 | 48,928 (-22.7 %) |
| Zainab Camp (9,10) | 57,065 | 43,252 (-24.2 %) |
| Ahemmusa Camp (11,16) | 56,144 | 42,754 (-23.8 %) |
| Ald'ruhn (-2,6) | 55,281 | 44,123 (-20.2 %) |
| Bal Isra (-5,9) | 60,840 | 57,928 (-4.8 %) |
| Ald Velothi (-11,15) | 62,234 | 61,614 (-1.0 %) |
| Tel Aruhn (15,5) | 59,446 | 59,446 (not touched: Telvanni roots and menhirs) |

Measured on the full images (v0.0.57-dev1 before, v0.0.57-dev2 after, Urshilaku Camp, the same pose, 32 MB
Fast, JIT, quiet machine): faces drawn at the two heavy headings 10,843 to 7,832 (-28 %) and 11,447 to 7,933
(-31 %); frame time there 30.8 to 15.6 ms and 20.3 to 16.2 ms (dev2 also has the larger surface cache,
RENDER-SURFCACHE-THRASH-32, so the faces are the clean number for this change).

The second set (30 October 2026): the next three cells of the heatmap, by faces x placements in each: Ald
Velothi (the shacks, the longboat; the Imperial ship's row was taken out again: it changed the ship's collision,
RECIPE-ROW-MOVES-COLLISION-57), Bal Isra (the scaffolds, a wall corner, the tramaroot planters) and
Tel Aruhn (the Telvanni menhirs, roots, doorway, manor and tunnel, the paper lanterns, the longboat). Same rule:
ratio 0.1, bound 1 % of the diagonal (2 % for ex_redwall_corner_01), borders locked, every row through the
whole-model seam gate. The menhir ex_t_menhir_l_01 is also the most placed model of the open sea floor (296 to
94 faces). Left out: the dock pieces and misc_com_bucket_01 (no gain), ex_t_stair_spiral (a staircase: kept as
it is). Where a Telvanni town has its own cell recipe (Sadrith Mora, Vos: telvanni-v1), that recipe still wins for
the meshes it names. Estimate (each model's placed faces scaled by its measured cut against the unreduced mesh;
the ship's figure is an upper bound, its converter profile already reduces it): Ald Velothi 62,234 to about
53,400, Bal Isra 60,840 to about 54,700 (with the first set's Redoran rows), Tel Aruhn 59,446 to about 43,500.

The third set (30 October 2026): the six places the v0.0.57-dev2 settlement sweep measured over 50 ms per frame
(Ashurnibibi, Holamayan, Mzuleft Ruin, Nchuleft Ruin, Odrosal, Tureynulal), their heaviest meshes by faces x
placements in the dev2 build: the Daedric ruin pieces, the Holamayan shrine and its cover, the Telvanni coastal
rock and small menhir, the lava vents, the Dwemer ruin pieces (towers, walls, headers, steam stacks, entrances) and
the rope bridge. Same rule (ratio 0.1, bound 1 %, borders locked, whole-model seam gate). Left out:
ex_dwrv_walker00 (shape error 4.7 % of its diagonal) and ex_dwrv_pipe00 (no gain); the short Daedric stair
(a staircase). The Dwemer pieces gain little (most of their faces sit on locked rims: ruin60 886 to 747,
enter00 1,098 to 940), the Daedric pieces and the vents about half (ex_dae_ruin_02_skew 1,530 to 669, the vents
970 to 466). Share of each place's placed faces cut, estimated from the dev2 placements (an upper bound): Holamayan
about 41 %, Mzuleft Ruin 27 %, Ashurnibibi 13 %, Tureynulal 8 %, Nchuleft Ruin 7 %, Odrosal 7 %. The Dwemer
places need another lever (their ruins' faces are mostly rims and flat panels: the planar merge and hidden faces).

The fourth set (30 October 2026): the heatmap ranked again with the first three sets counted (the v0.0.57-dev2
build's placements, each named model scaled by its measured cut), then the heaviest models no row names yet in the
next hot cells: the common thatch tower and tall house and the Nord house (cell -2,2), the Telvanni straight tower,
turret, doorway, manor, slave market and large root (Tel Branora, Tel Mora), the skiff and longboat, the shacks, a
shack door and awning (Gnaar Mok, Hla Oad, Khuul, Dagon Fel) and a Hlaalu curved wall. Same rule (ratio 0.1, bound
1 %, borders locked, whole-model seam gate); cuts of 19-70 % per model (ex_t_root_xl_02 872 to 265, ex_t_manor_02
768 to 320, ex_skiff 1,200 to 582). Left out: what the bound does not reduce (the lanterns, the drystone wall, the
Nord door, the load door, the lamp post, the docks and Imperial bridge and wall pieces under 15 %), and the walked
surfaces (the curved Telvanni bridge, the main dock, ramps and stairs), whose drawn surface should stay where the
player's feet are. With all four sets, the next cells' placed faces drop a further 3-10 % (Tel Mora 10 %, Dagon Fel
6 %, Hla Oad 6 %, Tel Branora 5 %). What remains at the top of the heatmap after this is mostly flora (kelp,
wickwheat, grass, hackle-lo) and the Ashlands rocks: those take the flora and rock rules (sprites, distance drop,
CHIM-TERRAIN-ROCK-EXEMPT-38), not this one.

Tried for the sea flora (30 October 2026): leaving out a placement wholly under the sea when the eye is above it,
in the engine's per-placement far test. On the v0.0.57-dev2 image at Ald Velothi's harbour (eye 122 units above the
sea) it left out nothing: the brush-model counts and faces were identical at every heading, so the kelp there does
not reach that test as placements of its own (most likely drawn through the CHIM chunk's shared render ranges).
Taken out again; the sea flora needs its rule where those ranges are drawn.

A fifth, small set (30 October 2026) for central Ald'ruhn's west view, the slowest heading of the town on the
Raspberry Pi 4B: the urns 01, 03 and 05 at a 2 % bound (198 to 141 faces each; at 1 % they keep almost every face),
the Redoran barracks (833 to 667) and window 01 (120 to 92) at 1 %; no seam or rim torn, no row refused by the
collision preflight. The basket, the overhangs and the guar cart keep over 95 % at any bound and have no row. The
view's cost is mostly how many props it draws, not their faces (22 brush models against 8-10 at the other
headings): the next experiment for it is in [ideas](IDEAS.md#the-slow-accelerator-reality).

**The size-scaled cut-off indoors (30 October 2026).** The engine's size-scaled cut-off (aw_cull 3 and 4) now
applies in interiors too, against the room's distance (4096 units, or a large room's fog distance). In Ald'ruhn's
Manor District (FS-UAE, JIT, 32 MB Fast, the same image with the engine before and after) it leaves out 2 of 16 brush
models at the heaviest heading (faces tested 17,052 to 16,566) and nothing at the other three: the room is mostly
nearer than every share, and that heading's cost is the district's own shell seen from inside (55 brush models in
the room, 17,000 faces tested). Shells like it need tiles, so that the parts behind the view are not tested.

The prison ship's hold is not helped by stronger rows either: its props keep 97-100 % of their faces at any bound
(see above), so its levers stay fewer props drawn and hidden faces (PRISON-SHIP-RENDER-COST-56).

**Collision check of every row.** A row changes the drawn mesh, but the converter's visible-tread rule checks the
collision over a mesh's stairs and walkways against the mesh as drawn, so a row can change the collision too
(RECIPE-ROW-MOVES-COLLISION-57: the Imperial ship and the large yurt). Every build checks each row before its stages
run: the collision surface gate's verdict on the row's mesh with and without the row; a row that makes the gate fail
refuses the build and names the mesh ([recipe collision preflight](../BUILD_PROFILE.md#recipe-collision-preflight)).

**Seam gate.** `meshopt.seam_check` compares the open edges (welded by exact position) of a part before and
after: an open edge the source does not have is a crack, a source open edge that is gone or moved is a gap to
the part or model it meets. `simplify_locked` keeps a part whole when either count is not zero; with locked
borders it does not trigger on any model measured, so outputs and unit keys are those of the method before the
gate. `tests/test_meshopt_seams.py` keeps it.

## The surface route

**Why.** The engine draws each visible lit surface from a surface-cache block of its texture extent (texels
across and down, halved per mip level) and lights it from a lightmap of one sample per 16 texels. Quake's
limit is 256 texels, so the converter cuts every face whose texture span passes it into pieces: a guarded span
over 240 texels is cut 224 texels from its low 16-texel grid line, and the pieces again until each fits. A large
face with a dense texture, or a face that repeats its texture many times, becomes many faces. In the v0.0.66
release build's rooms the Dagoth scaffold of Akulakhan's Chamber is 360 triangles in the game's files and 1,599
faces after the cut: its ropes repeat their texture 999 times along their length, a span of about 64,000 texels
that no limit holds. Cutting does not change the lit texels in total; it adds faces, edges, spans and duplicated
lightmap borders. A census of the v0.0.66 conversion found hundreds of models converting to more triangles than
the original game's, most of them for this reason (CONVERT-HEAVIER-THAN-ORIGINAL-67).

**What.** The models that need it take their own route instead of method 1, each by its own row in
`config/surface-extent-models.json`, keyed by the model's path and the SHA-256 of its NIF file, so only those
model types change and every other model keeps its conversion, its unit keys and its bytes (decided for the
project on 17 November 2026: no world-wide rebuild). The route is experimental and off by default since it came
into the game in v0.0.76: a default build converts every model by method 1, the listed ones too, with the same
unit keys, command lines and stage settings as before; a build takes the route with `--surface-route own`. A
row chooses among three switches, none of which deletes the method before:

| Switch | Where it is set | What it does |
| --- | --- | --- |
| The surface extent limit | the build: `--surface-extent 384`, `512`, `768` or `1024` (the tested values only; 256, Quake's, is the default) | The engine is compiled with it (the load check, the cache block and the lightmap scratch, `engine/aga/src/aw_surfext.h`); the routed models are cut at it with the same margin as today: a guarded span over the limit less 16 texels is cut the limit less 32 texels from its low grid line (240 and 224 at 256). A row may cap its own model lower (`"limit"`). |
| Texel density | the row: `"density": "fit"` | A face the limit would cut gets, along each axis that needs it, its texture at half or quarter resolution (box-filtered from the full-size texture) and a texel scale to match, the least coarsening that fits. Where each repeat lies and the geometry stay the original's; the face is less sharp up close and takes a half or a quarter of the cache bytes and lightmap samples. |
| Repeat bake | the row: `"repeat_bake": "on"` | Along an axis where a face repeats its texture more than 16 times, the texture is averaged along that axis (what so many repeats look like at any distance the screen resolves) and the axis gets one texel per unit, or fewer where that would still be cut. The other axis keeps its mapping and the geometry is kept; no vertex's texture coordinates are wrapped, which would change the interpolation and open seams. |

The textures a planned face draws are derived from the material's own texture at build time, from the game
files of whoever builds, like every texture; none ships. The routed models run on unit kinds of their own (the
mesh, its derived textures, and its variants and tiles when its limit is over 256), whose workers are the
default ones with the cut and the brush check at the route's limit: no default unit kind reaches the route's
code (`tests/test_code_key.py`), and a routed model's row is part of its key, so a new row re-keys only its own
model. A method-2 mesh (a hand-made drawn mesh) never takes the route. Today the route applies in the CHIM rooms;
the open world keeps method 1.

**A/B.** `--surface-route off` (the default) converts every model by method 1 (the method before) and
`--surface-route own` takes the rows' route; with the route taken, `--surface-density off|fit` and
`--repeat-bake off|on` set one switch for every routed model whatever its row says, so each switch can be
measured alone and together on the same build. The engine limit and the routes are separate: an engine built
at a larger limit draws every room made at a smaller one.

**The repeat catcher.** A build that takes the route has its CHIM rooms stage list the models with a triangle that repeats its texture
more than 16 times (more than 64 counted apart), with the rooms they stand in and whether they are routed or
carry a recorded exception (`"exceptions"` in the same file, with the reason they keep method 1): the
stage's `surface-catcher.json` and `surface-catcher.md`. It never fails a build; a model with neither is the
next row or exception to write (UV-REPEAT-CATCHER-67).

**Measured** (17 November 2026, offline: the v0.0.66 release build's room work folders converted by the room
conversion itself, method 1 matching that build's room store face for face; faces and triangles one placement
puts in the store; cache bytes = every face of a placement at that mip, of which the engine builds only the
faces in view, at the mip their distance asks):

| Akulakhan's Chamber, the six models measured | Placed faces | Placed triangles | Cache bytes, mip 0 | Largest block | Lightmap samples |
| --- | ---: | ---: | ---: | ---: | ---: |
| Method 1 (today) | 29,120 | 38,086 | 95.4 MB | 56 KB | 617,351 |
| 256, density | 25,391 | 30,628 | 47.9 MB | 56 KB | 353,011 |
| 256, repeat bake | 22,100 | 24,046 | 18.0 MB | 18 KB | 172,773 |
| 256, density and repeat bake | 22,090 | 24,026 | 17.9 MB | 18 KB | 172,484 |
| 512 | 25,059 | 29,964 | 92.9 MB | 240 KB | 582,672 |
| 512, density and repeat bake | 22,090 | 24,026 | 18.3 MB | 18 KB | 174,570 |

| Model (one placement) | Source triangles | Method 1: faces / triangles | Own route (256, its row): faces / triangles |
| --- | ---: | ---: | ---: |
| `in_dagoth_scaffold00` (3 placed) | 360 | 1,599 / 3,016 | 237 / 292 |
| `in_dagoth_plate00` | 52 | 661 / 1,310 | 31 / 50 |
| `in_dagoth_plate10` | 52 | 700 / 1,386 | 32 / 50 |
| `in_dagoth_plate20` | 52 | 796 / 1,562 | 40 / 50 |
| `in_akulacave00` | 6,532 | 7,210 / 8,310 | 6,321 / 6,532 |
| `furn_pathspear_04` (Zanabi, 17 placed; density only) | 70 | 81 / 118 | 57 / 70 |

Every routed model ends at or under its source's triangles. In Zanabi's egg mine the cavern beams already convert
to 98 faces and their source's 192 triangles, so they need no row. The limit alone (512) removes about a fifth of
the chamber's triangles but keeps nearly all of the cache bytes and makes blocks up to 240 KB; the repeat bake
removes the most, at 256, with the smallest blocks. The in-game A/B (faces drawn, surface-cache use and
rebuilds, settled frame time at 32 MB Fast) follows on the first build that carries the rows.

## Selecting a method

- `tools/build.py --chim-mesh-method table` (default): the table.
- `--chim-mesh-method converter | merge | meshopt+merge`: one method for every mesh (an override; `converter`
  reproduces the earlier output). `tools/chim_build.py --mesh-method` is the same switch.
- Per mesh: a row in `config/mesh-methods.json` (`"method"` and `"measured"`); the table test checks every row.

Only the CHIM builder's profiles carry the method (`chim.build.prepare_area` for towns and CHIMport cells,
`chim.seyda` for Seyda Neen); the legacy converters are unchanged.

## Determinism, keys and checks

- Same input, same output: planar merge uses fixed orders only; meshoptimizer is single-threaded per mesh
  and returns source vertices only. Tests (`tests/test_mesh_methods.py`) compare SHA-256 over repeat runs
  and with one and two workers.
- Each prepared mesh is a hashed CHIM unit (`chim.units`, shared unit cache), keyed by its record and its
  profile. A mesh's method adds `faces`, `reducer` and `method_version` to its profile; `method_version`
  names the planar-merge version and the SHA-256 of the vendored meshoptimizer sources, so a changed step
  makes new units and everything else is reused. The converter method adds nothing, so converter units
  keep their keys.
- Checks: the seam audit measures the reduction of every mesh (planar merge does not change it); the
  variant audit (`tools/chim/variant_audit.py`) checks every baked variant against its base; the sweep
  records seams and shape error of every `meshopt+merge` row before it enters the table.

## Licence

meshoptimizer is MIT (Arseny Kapoulkine). Its simplifier sources are vendored unchanged with their licence
in `third_party/meshoptimizer` (version, SHA-256 per file in its README) and compiled on the build host
with the C++ compiler the build already needs, into a library named by the sources' SHA-256: no download,
no prebuilt binary, nothing linked into the Amiga runtime. Planar merge and the boundary-locked reducer are
AmiWind's own code (methods credited in [licensing and credits](../LICENSING_AND_CREDITS.md)).


### Cell (10, 1): shared lantern/support and fixed-stage diagnostic (2026-10-12)

The next compiled trial replaces the street lantern with a closed outer shell
(20 polygons / 32 triangles) and reduces all three root-hook variants to 66
triangles each. There are 18 lantern placements and 18 hook placements. Relative
to the previous optimized/clipped candidate, placed polygons fall from 30,985
to 27,007; stored polygons fall from 21,087 to 20,682. Terrain remains 507 faces.
The active-ring peak falls from 9,045,776 to 8,988,352 bytes: 57,424 bytes saved,
but still 2,746,048 bytes above the 6,242,304-byte budget. Shared model bytes are
counted once per resident variant, not once per placement. The resolved standing
collision graphs match for all 88 models; this is not native gameplay acceptance.
Lantern texture projection is provisional; decorative bands still need baking.

The original lantern has 149 polygons / 166 fan triangles and one 26,592-byte
shared model for 18 placements; the new shell has 20 polygons / 32 triangles
and one 9,680-byte model. Each original hook variant has 264 polygons / 264
triangles and a 37,920-byte model; after the stronger optimizer it has 158 /
158 and a 23,504-byte model, and the handcrafted trial has 66 / 66 and a
10,960-byte model. Three hook variants remain. Placement-expanded polygon
savings must not be multiplied into resident model-byte savings.

A separate fixed completed-stage (stage 6) diagnostic excludes 33 inactive
construction placements, leaving 120 placements, 59 models and 19,354 placed
polygons. Active-ring peak is 6,167,056 bytes, giving 75,248 bytes of headroom.
The wider load-ring peak is still 6,590,736 bytes (348,432 over budget).
Source parity validation flags the 33 omitted placements, so the overall
candidate is not accepted. This is a fixed-stage build, not implemented runtime
state filtering; saved state, activation transitions and native comparisons
remain pending. Do not describe this as a production memory pass.

The same optimized candidate already reduces ex_t_doorway_01 from 822 to 408
triangles and its shared zone block from 126,272 to 70,000 bytes. The selected
full-size ex_t_slavemarket variant falls from 966 to 423 polygons, with its zone
block falling from 616,240 to 542,976 bytes. Concealed portions require their own
visibility audit; selection of an entire mesh does not prove it can be removed.

A separate door geometry-only sweep from the original 822-triangle source
produced 408, 310, 282 and 260 triangles at increasing simplification error
bounds. Those trial counts are triangles, not compiled polygon or heap
measurements; none of those extra sweep variants was visually accepted.


### Ash-tree sprite trial (2026-10-12)

A fixed construction-stage test of cell (10,1) replaced five placements of
ash-tree models 03, 04, 06 and 07 with the existing shared sprite representation.
The two scales of model 07 share one bitmap. Source assets and generated sprites
remain private and must be generated from the user's own game installation.

The five visual meshes contained 2,632 polygons / 2,744 fan triangles. Their
combined model blocks fell from 397,488 to 34,672 bytes, retaining collision.
All 59 model collision graphs matched the preceding test. Four sprite files
total 41,903 bytes; file size is not runtime allocation.

The sprite files occupy a separate Hunk allocation from the measured CHIM
model blocks. Neither their file size nor the model-block reduction is a
complete runtime memory balance until that allocation is measured.

CHIM active peak changed from 6,167,056 to 6,032,032 bytes; load-ring peak changed
from 6,590,736 to 6,264,336 bytes. The latter remains 22,032 bytes above the
previous 6,242,304-byte budget, before correcting available room for sprite
residency. Do not report this as complete heap acceptance.

A private FS-UAE diagnostic loaded and ran a 31-second scripted session with
a visible tree sprite. The capture is poorly framed; matched original-game
appearance and normal movement/collision acceptance remain pending. This trial
does not implement construction-stage transitions or establish release readiness.

### Door panel candidate (2026-10-12)

A later compiled bitmap-panel trial covers two source door types and six
placements through four distinct transformed models. Each candidate is a
shaped, double-sided panel of 2 compiled polygons / 24 fan triangles. Door 01
previously had 98 polygons / 134 triangles and its model block changes from
15,232 to 1,712 bytes. Door 02 previously had 42 polygons / 70 triangles;
its three transformed model blocks change from 7,552 to 1,872, 7,392 to
1,712, and 7,552 to 1,872 bytes. These are resident model costs, counted
once per variant, not once per placement. All 59 resolved collision graphs
match the preceding fixed-stage candidate; door activation and traversal have
not been tested.

Against the preceding ash-sprite candidate, modelled active-ring peak falls
6,032,032 to 6,008,192 bytes and load-ring peak falls 6,264,336 to 6,240,496
bytes. Relative to the previous 6,242,304-byte room, that is 234,112 bytes
below at active radius and only 1,808 below at load radius. Sprite runtime
Hunk use has not been charged against this room, so these nominal figures do
not establish a playable memory fit. In a 33-second FS-UAE diagnostic, the
door test map loaded and kept running; both panels were visible. The first
capture is very close and pixelated, while the second shows the panel obliquely
with nearby geometry gaps of unknown cause. The camera used noclip, so this
does not establish normal interaction or collision. Better framed native and
matched original-game views remain pending; the candidate is unshipped.


### Fixed construction-state conversion

An explicit area setting `fixed_visibility_state` (for example,
`{"stronghold": 6}`) can select a single-cell construction snapshot. This is
opt-in conversion behavior, not runtime quest progression. Only the source
auditor's complete, recognized enable/disable predicates may exclude a
reference; unknown or unaudited references remain present.

The source stage records the master hash, cell, requested globals and per-reference
decisions in `fixed-visibility.json`. State and evaluator source are cache inputs.
Changing state rebuilds the source stage while preserving the previous evidence.
The same selection applies to resumed frame references and to CHIM placements
after flora merging, without modifying the shared model pool. Missing or mismatched
state receipts fail conversion. Sprite entity integration and exact-frame/native
validation remain necessary before enabling a release cell with this setting.

No shipped cell uses this setting since v0.0.72. Uvirith's Grave (10,1) had
`{"stronghold": 6}`, which left out the 33 stage parts that are hidden at the
finished stage, so the stronghold could never show its earlier stages. Every
stage part is now carried. The scripts of the parts show and hide them by the
`Stronghold` global, as in the original, through the hide rows that every
scripted outdoor placement has. A placement left out by a fixed state is a
builder bug under the full parity rule. The setting stays available as a method
for an explicit comparison only. The cost is one model block per part, because
each part has its own scale and tilt. Carrying the 33 parts adds up to about
1.7 MB of models to the peak ring of the frames around the stronghold (an estimate
from the model blocks of the v0.0.72-dev1 whole-world build, before a build with
the parts). Those frames then need the 32 MB Fast RAM minimum, and the heap gate
marks such frames for it.
