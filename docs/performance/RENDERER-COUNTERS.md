# Renderer counters (`dbg rcount`)

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [Using it](#using-it)
- [The line](#the-line)
- [The brush-model profile (`dbg rcount 3`)](#the-brush-model-profile-dbg-rcount-3)
- [Where the faces end (`dbg rcount 5`)](#where-the-faces-end-dbg-rcount-5)
- [Ten fixed cameras (8 October 2026)](#ten-fixed-cameras-8-october-2026)

<!-- contents end -->

Counts are the main currency for comparing builds: they do not depend on the emulator
profile or the host PC, while frame times do
([BENCH-JIT-PROFILE-32](../bugs/BENCH-JIT-PROFILE-32.md)). The engine counts what its
renderer does every frame and reports per-frame averages once a second.

## Using it

| Command | Effect |
| --- | --- |
| `dbg rcount 1` (`aw_rcount 1`) | once a second: a `rcount ...` line in the console, and the same line in the remote state file |
| `dbg rcount 2` | the state file line only (no console text over the measured view) |
| `dbg rcount 3` | as 2, plus the brush-model profile line `rprof ...` in the state file ([below](#the-brush-model-profile-dbg-rcount-3)) |
| `dbg rcount 4` | both lines, also in the console |
| `dbg rcount 5` | neither line; once a second, where the faces sent to be drawn end, per model, in the console ([below](#where-the-faces-end-dbg-rcount-5)) |
| `dbg rcount 0` | off (default; nothing is timed) |

With the remote console on (`aw_remote 1`, see the headless test notes) the state file
`state.txt` carries the latest line as `rcount ...`.

## The line

```
rcount 23 frames fps10 222 | bm 654/540/80/76/4 bf 9470/4584 cf 4512 frag 6222/233867 lf 72 wf 654
  | q 6948/4764/1042 e 16737/306/9603 s 4765 sp 4913 | sc 0/0 scb 0/0 al 1
  | us 600/35100/5300/3600/300/42900/45000 pk 60700
```

All figures are averages per frame over the last second, except `frames`, `fps10`
(frames per second times ten) and `pk` (slowest frame).

| Field | Meaning |
| --- | --- |
| `bm` passes/visible/in view/clipped/one leaf | brush model passes considered in `R_DrawBEntitiesOnList` (entities plus render-range views); passed the distance/fog test; not fully outside the view frustum; drawn on the clipped path (box spans world nodes); drawn on the one-leaf path |
| `bf` tested/front | brush model faces given the backface test, and those facing the camera |
| `cf` | front faces on the clipped path (`R_DrawSolidClippedSubmodelPolygons`), after the faces off the view are left out ([below](#faces-off-the-view)) |
| `frag` fragments/nodes | fragments emitted by `R_RecursiveClipBPoly` (calls of `R_RenderBmodelFace`) / world BSP nodes it visited |
| `lf` | front faces on the one-leaf path (`R_DrawSubmodelPolygons`), after the faces off the view are left out |
| `wf` | world faces sent to `R_RenderFace` |
| `q` faceclip/poly/drawn | Quake's own `r_speeds` counts: faces clipped, faces that reached the edge list, surfaces drawn |
| `e` new/cached/used | edges emitted, edges reused from the edge cache, edge records in use |
| `s`, `sp` | span surfaces in use, spans generated |
| `sc` allocations/bytes | surface cache allocations (`D_SCAlloc`) |
| `scb` blocks/texels | surface cache blocks drawn (`D_CacheSurface` misses) and their texels |
| `al` | alias models drawn (`r_amodels_drawn`, the hands included) |
| `us` | microseconds: `R_RenderWorld` / brush models (`R_DrawBEntitiesOnList`) / `R_ScanEdges` including span drawing / `D_DrawSurfaces` alone / alias models (`R_DrawEntitiesOnList`) / the whole `R_RenderView` / the host frame |
| `vd`, `ne` | entities refused because the visible list was full; entities in the visible list / sprites drawn |
| `at` | alias model triangles sent to the alias renderer (`R_AliasDrawModel`, the hands included) |
| `ln` near/coarse/resident | NPCs drawn with their near level (level 0) / with a coarse level (2 or 3) / NPC level models resident ([NPC model levels of detail](../NPC_MODEL_CACHE.md#npc-model-levels-of-detail)) |
| `ft` on/depth/why models/faces/size/detail | the far test ([FAR-TEST.md](FAR-TEST.md)): the share of frames (percent) the fog-exact test applied (`aw_cull 2`), its depth and why it was off; the brush model passes and front faces it proved invisible, passes the size-scaled cut-off dropped (`aw_cull 3`, `4`, `6`), front faces the far detail step dropped (`aw_cull 5`, `6`) |
| `sk` sky/fog | microseconds: the background sky spans (`D_DrawBackground`, part of the `D_DrawSurfaces` figure) / the fog and day/night sky pixel pass (`AW_FogDraw`, part of the `R_RenderView` figure) |

The counters are plain integer increments, like Quake's `c_faceclip` and
`r_polycount`; the timers run only while `dbg rcount` is on. The output uses integer
formatting only.

### Faces off the view

A brush model whose box crosses a side of the view has each front face tested before its edges are copied and
clipped: a face whose every corner lies more than one unit behind one of those sides is left out (`aw_view_reject`,
`dbg view reject`, saved, on by default). The clipper would have cut every edge of such a face away, so the picture
does not change; the work of copying and clipping its edges is saved. A see-through face still goes to its own list
first, and a face the far test proves hidden is counted under `ft` as before. With the setting on, `cf`, `frag`,
`lf` and `q` faceclip fall at the same `bf` front count; the difference between `dbg view reject off` and `on` at
the same spot is the number of faces it left out.

## The brush-model profile (`dbg rcount 3`)

The brush-model slot (`us` second figure) split into its parts, the faces it sends
by distance and model size, and how many world leaves each placement touches. Nothing
of it runs below `dbg rcount 3` (each site tests one integer); its timers read the
EClock, so the slot itself is slower while it is on.

```
rprof 1 frames | r 15.20 us | walk 270731 us nodes 20409 | emit 162309 us frag 2746 | oneleaf 0 us lf 0
  | setup 23116 us passes 42 | added 148121 us | so 0/0 eo 0/0 | hp 2.0,2.0,5.0,0.0/... hf ... hs ...
  | lv 0.0/5.0/10.0/12.0/7.0/4.0/4.0/0.0 mean 11.6 vis 11.1
```

| Field | Meaning |
| --- | --- |
| `r` | measured cost of one clock read (microseconds, two decimals); every timer below is corrected for it (its own reads cost `r`, each timer nested inside it `2r`) |
| `walk` / `nodes` | `R_RecursiveClipBPoly` without the fragments it emits / its calls (world BSP nodes visited) |
| `emit` / `frag` | `R_RenderBmodelFace` calls on the clipped path / fragments |
| `oneleaf` / `lf` | `R_DrawSubmodelPolygons` (backface test and `R_RenderFace`) / faces on that path |
| `setup` / `passes` | the rest of an in-view pass (rotation, lights, box split, backface tests on the clipped path) / in-view passes |
| `added` | what the timers themselves added to the slot |
| `so`, `eo` | frames with surfaces / edges past `r_maxsurfs` / `r_maxedges`, and the average shortage per frame (faces dropped from the view) |
| `hp`, `hf`, `hs` | in-view passes, front faces and sent faces (fragments plus one-leaf faces) per distance band x model size: five rows (model centre depth along the view at 0-25, 25-50, 50-75, 75-100 percent of the draw distance, beyond it), four columns (model radius under 32, 32-128, 128-512, 512 and over units), one decimal |
| `lv` ... `mean` `vis` | in-view passes by the world leaves their box touches (1, 2, 3-4, 5-8, 9-16, 17-32, 33-64, 65 and more), the mean leaves per pass, and the mean of those leaves in the current PVS |

The times are the slow-CPU currency of the speed work (cycle-exact emulation); the
split adds up to the slot measured with the profile off within a few percent.

## Where the faces end (`dbg rcount 5`)

The counts of `q` say how many faces were sent, how many reached the edge list and how many were drawn, not what
became of the others. `dbg rcount 5` follows the faces of one view a second to their end and prints one line for the
whole view and one for each of the 24 models with the most faces that are not seen, the most first
([PRISON-SHIP-RENDER-COST-56](../bugs/PRISON-SHIP-RENDER-COST-56.md)). A model whose faces are all seen has no line.

```
rface all sent 14 off 2 line 2 column 1 hidden 3/1 seen 6 | places 3560 shown 3220 own 60 | records 20 steps 476 looks 179
  | models 9 blank 3/5 | over 0/0 check 0
rface both at 0 0 0 sent 2 off 0 line 0 column 0 hidden 1/0 seen 1 | places 440 shown 400 own 20 behind front
```

| Field | Meaning |
| --- | --- |
| `sent` | faces sent to be clipped (`q` faceclip) after the backface test: the sum of the next five (for a model one of whose five has stopped at 65,535, more than their sum) |
| `off` | no edge is left after the clipping; the face is not put on the surface list |
| `line` | every edge left lies between two lines of the picture, so there is no edge record; such a face is not put on the surface list either ([below](#faces-between-two-lines)) |
| `column` | edge records, but on each line it meets it begins and ends between the same two columns |
| `hidden` all/own | it covers at least one place (a column of a line), and another face is in front at every one; the second number: in front at every one was a face of the same model |
| `seen` | in front at one place at least |
| `places`, `shown`, `own` | the places the faces cover, counted once for each face there; those they are seen at; those lost to another face of the same model |
| `behind` | the model that most of the other lost places are lost to (found by a vote, so it is certain only when one model has more than half of them) |
| `records` | edge records in use (`e` used) |
| `steps`, `looks` | the stretches between two columns in which the nearest face is chosen, over all lines (a crossing of two faces adds one that is not counted here); the faces compared in them |
| `models`, `blank` models/faces | models with a face sent (a `+`: more than 127, and the last row stands for the rest as `other-models`); those of them with no face seen, and the faces they sent |
| `over` | faces dropped because the surface list / the edge list was full |
| `check` | faces for which the drawn spans and the count of the rows disagree, and faces on the surface list without an edge record: always 0 |

The picture is the same with the counting on. No timer runs and no `rcount` or `rprof` line is printed at 5, because a
counted view takes longer than the others; for the times of the same still view use `dbg rcount 1`.

A model's own `off`, `line`, `column`, `hidden` and `seen` stop at 65,535 each; its `sent` and all numbers of the whole
view do not, and the order of the models goes by `sent` less `seen`. `places`, `shown`, `own`, `looks` and the vote of
`behind` are whole for a surface list of up to 26,214 faces in a picture of 320 x 256, each face as large as the
picture. The shipped list holds 12,288 (`r_maxsurfs`); a view with a list too long for its picture is not counted, and
the line `rface not counted` says so.

### Faces between two lines

A face is drawn on the lines of the picture that its edges cross. A face low enough to lie between two of them
crosses none, whatever its width, and covers no place of the picture. Its edges were clipped and projected, no edge
record was made, and the face was still put on the surface list with its depth worked out (a turned normal, a
division and the three depth numbers). From v0.0.79 such a face is left out once its edges are known, before that
work. The test is the edge record itself, never the height: a face from 10.9 to 11.1 lies on line 11 and stays. The
picture, the depths, the edge records and the order of the other faces are the same; the second number of `q` and the
`s` field fall by the `line` count. This holds for views in which the surface list does not fill up (`over` 0): when it
does, the places saved let in later faces that were dropped before.

## Ten fixed cameras (8 October 2026)

> Far detail: every figure on this page before 17 October 2026 was measured with far detail **Full**
> (`aw_cull 1`, the default up to v0.0.41). From v0.0.42 the default is Strong; to compare with these
> figures, set `dbg cull 1` first ([the far test](FAR-TEST.md)).

v0.0.32-dev engine (`dbg rcount`) overlaid on a copy of the v0.0.31 image, playtest
profile (JIT, unlimited speed, see [FS-UAE-PLAYTESTING.md](../FS-UAE-PLAYTESTING.md)),
noon, day/night cycle off, headlamp off, medians of 17-19 one-second lines per
camera. Camera positions: [HARDWARE-BENCHMARK.md](../HARDWARE-BENCHMARK.md#frame-time-in-the-game).
Counts were identical in a repeat run and in the no-JIT and cycle-approximate
benchmark profiles; the times are relative to this profile only (the same cameras at
the benchmark profile, 2.7-8.1 seconds per frame: [FS-UAE-PLAYTESTING.md](../FS-UAE-PLAYTESTING.md#benchmark-profile)).

| Camera | bm passes/visible/in view/clipped/one leaf | front faces | clipped-path faces | fragments (per face) | BSP nodes visited (per face) | one-leaf faces | world faces | edges new | spans | surface cache blocks drawn (texels) | brush models ms | scan ms | view ms | frame ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| Balmora 1 | 654/540/80/76/4 | 4,584 | 4,512 | 6,222 (1.38) | 233,867 (51.8) | 72 | 654 | 16,737 | 4,913 | 0 | 35.1 | 5.3 | 42.9 | 45.0 |
| Balmora 2 | 590/459/60/52/8 | 3,549 | 3,366 | 4,849 (1.44) | 93,122 (27.7) | 183 | 472 | 13,429 | 3,923 | 0 | 15.3 | 4.4 | 22.9 | 24.3 |
| Balmora 3 | 634/623/44/44/0 | 2,623 | 2,623 | 3,975 (1.52) | 84,748 (32.3) | 0 | 490 | 7,434 | 3,498 | 0 | 13.2 | 3.0 | 17.3 | 21.4 |
| Balmora 4 | 555/350/45/39/6 | 2,522 | 2,386 | 3,784 (1.59) | 97,745 (41.0) | 136 | 545 | 12,001 | 4,278 | 0 | 18.1 | 4.8 | 26.4 | 28.3 |
| Balmora 5 | 512/191/43/41/2 | 2,963 | 2,955 | 4,354 (1.47) | 79,907 (27.0) | 8 | 498 | 12,640 | 3,897 | 0 | 15.5 | 4.2 | 23.0 | 24.4 |
| Seyda Neen 1 | 645/642/154/84/70 | 6,736 | 5,733 | 5,998 (1.05) | 18,997 (3.3) | 1,003 | 279 | 10,460 | 5,853 | 914 (764,337) | 7.4 | 8.5 | 19.2 | 22.1 |
| Seyda Neen 2 | 592/591/92/79/13 | 5,305 | 4,895 | 5,098 (1.04) | 16,713 (3.4) | 410 | 267 | 9,985 | 2,325 | 0 | 6.3 | 3.1 | 12.0 | 15.1 |
| Seyda Neen 3 | 907/898/190/138/52 | 10,844 | 9,358 | 9,725 (1.04) | 28,456 (3.0) | 1,486 | 303 | 24,017 | 3,917 | 625 (552,975) | 12.4 | 8.1 | 23.0 | 25.1 |
| Seyda Neen 4 | 770/756/130/130/0 | 6,642 | 6,642 | 6,911 (1.04) | 33,555 (5.1) | 0 | 247 | 14,514 | 2,903 | 0 | 9.5 | 3.4 | 16.2 | 17.7 |
| Seyda Neen 5 | 887/863/145/52/93 | 10,039 | 8,642 | 8,921 (1.03) | 30,909 (3.6) | 1,397 | 345 | 20,701 | 5,118 | 0 | 13.3 | 6.6 | 23.4 | 25.3 |

What the table shows:

- Brush models dominate the view: 67-82 % of `R_RenderView` time in Balmora, 39-59 %
  in Seyda Neen. The world (terrain) itself costs under 1 ms.
- Almost every visible brush model takes the clipped path (Balmora: 39-76 of 43-80 in
  view). Clipped faces split into few fragments (1.03-1.59 per face), but each face
  walks far down the world BSP before it reaches a leaf: 27-52 node visits per face in
  Balmora (up to 234,000 visits per frame at Balmora 1), 3-5 in Seyda Neen. Every visit
  transforms the node plane into model space and tests every edge of the face. The
  cost is the depth of the descent, not the number of fragments
  ([RENDER-BMODEL-FRAGMENTS-32](../bugs/RENDER-BMODEL-FRAGMENTS-32.md)).
- The surface cache is rebuilt every frame at Seyda Neen 1 and 3: 914 and 625 blocks
  (0.76 and 0.55 million texels) drawn and allocated each frame at a fixed camera, so
  the cache is smaller than what those views need and evicts its own blocks. Balmora
  needs no surface cache work once the view has settled.
- The edge cache is used in Balmora (190-350 edges reused per frame) and not in
  Seyda Neen (0).
