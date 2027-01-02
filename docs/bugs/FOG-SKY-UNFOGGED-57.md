# FOG-SKY-UNFOGGED-57: With the 300 fog distance, buildings 20 m away turn solid fog colour while the sky stays clouds: a ragged patch of sky hangs between rooftops

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 31 October 2026, in v0.0.57 |
| Last checked | 30 October 2026, in v0.0.57-dev3, a report (time not recorded) |
| Status reason | Fixed in v0.0.57; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 31 October 2026, time not recorded, in v0.0.57 |
| Closed | By someone not recorded, on 31 October 2026, time not recorded, in v0.0.57; the maintainer's approval not recorded; fixed |
| Where | Seyda Neen start street looking north (local 16 44 60, cell -2,-9): aw_fog.c colour fog vs the sky |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 30 October 2026, in v0.0.57-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.57 |
| Severity | high: the first street of a new game shows sky cut-outs between pale building shapes |
| Family | Rendering cost and visibility (`render-performance`) |
| Playtest version | v0.0.57-dev3 full |
| From commit | source 8297a0b, engine 8297a0b, CHIM world 8297a0b |
| CHIM engine version | CHIM 0.2.2, engine 8297a0b, world format unknown |
| Unknown because | the world format of the dev3 image was not read for this entry |
| Platform or emulator | FS-UAE, JIT, 68040+FPU, 32 MB Fast |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.57-dev4 (30 October 2026)._

<!-- contents start -->
## Contents

- [Status: 30 October 2026](#status-30-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [Cause](#cause)
- [Fix](#fix)
- [Measured (30 October 2026)](#measured-30-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 30 October 2026

Fixed in the source on the v0.0.57 alive branch (the sky haze, `aw_sky_haze`, on by default); in-game A/B below.

## Symptom

At the Seyda Neen start street, looking north, the buildings at the end of the street are drawn as flat shapes in
the pale fog colour up to the top of the view, and the cloud sky shows only in the gaps between their rooflines: a
ragged patch of sky seems to hang in the middle of the street.

## Where

Every exterior with the v0.0.57 default draw distance of 300 (FOG-300-DEFAULT-57). The colour fog
(`engine/aga/src/aw_fog.c`) and the day/night sky tables (`engine/aga/src/r_sky.c`).

## Cause

The colour fog reaches its full strength at the draw distance, so with 300 a building about 20 m away is drawn
entirely in the fog colour. The sky was never fogged: it stays clouds right down to the scenery. Same pose on the
v0.0.57-dev3 image: at 540 the same buildings are textured and the sky reads normally; with the colour fog off both
are normal. The same mechanism as HORIZON-HOLES-31 (fogged scenery against an unfogged sky), made common by the
shorter default.

## Fix

- The sky fades toward the fog colour as the draw distance gets shorter, the way OpenMW blends its sky into the fog:
  no change at 540 and beyond (the HORSTATOR APPROVED horizon as before), rising linearly to 13 of the 15 fog levels
  at 260 and nearer (11 at the default 300; first 9, one step stronger after the A/B still showed the cloud patch faintly). Exteriors only; interiors keep their own fog.
- No per-pixel work is added: the fog pass already costs 150 to 210 ms a frame on a slow 68040
  (RENDER-FOG-PASS-COST-33). The level is folded into the sky's own colour tables (`sky_gradient` in `r_sky.c`) once,
  when the level or the sky's phase changes, and the pass reads those tables as before.
- `aw_sky_haze 0` (console alias `skyhaze`) keeps the sky as before.
- Kept by `tests/test_sky_haze.py`.

## Measured (30 October 2026)

Like for like: one engine, the v0.0.57-dev3 image, the Seyda Neen start street, 32 MB Fast, the slow-CPU emulator
preset, headlamp off, the same view in every variant; only the sky table differs. Averages of the renderer timing
(`aw_rcount 1`):

| Variant | Frame | Sky | Fog pass |
| --- | --- | --- | --- |
| A: draw distance 300, `aw_sky_haze 0` (the sky as before) | 1,461 ms | 6.44 ms | 132.79 ms |
| B: draw distance 300, `aw_sky_haze 1` (new) | 1,509 ms (one 2.2 s frame in its window) | 6.41 ms | 132.79 ms |
| C: draw distance 540 (no haze) | 2,148 ms | 5.15 ms | 111.78 ms |

The sky and the fog pass cost the same with and without the haze. Emulator numbers are relative; the verdict on
the 300 default comes from the Raspberry Pi 4B.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in source (0bd5d1a5, aa2d16ee; in v0.0.57-dev5 and the v0.0.57 release): the sky fades toward the fog colour as the draw distance shortens, folded into the sky tables, no per-pixel cost; level 11 at 300.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Rendering cost and visibility (`render-performance`). Read the visibility data and renderer counters before any performance claim. See [families](README.md#families).

- [AMBIENT-SOUND-READ-IN-FRAME-68](AMBIENT-SOUND-READ-IN-FRAME-68.md): In a fight, one play frame stalled for half a second while an ambient sound and fight data were read from disk
- [AW-20260928-07](AW-20260928-07.md): Slow opening exterior / excessive residency
- [CELL-FACES-SUM-OVERLAPPING-FRAMES-77](CELL-FACES-SUM-OVERLAPPING-FRAMES-77.md): The cell statistics count a cell's faces over every overlapping frame, so cells near frame borders rank above their own geometry
- [CENSUS-FLOOR-CEILING-NOT-DRAWN-73](CENSUS-FLOOR-CEILING-NOT-DRAWN-73.md): In the Census and Excise Office parts of the floor, a wall and the ceiling are not drawn, though the player still stands on them
- [CHIM-MODEL-FENCE-FACES-64](CHIM-MODEL-FENCE-FACES-64.md): CHIM model faces cannot be alpha-tested, so crossed tree panels cannot be drawn as model variants
- [CHIM-SLOWCPU-FRAMETIME-33](CHIM-SLOWCPU-FRAMETIME-33.md): Balmora on CHIM runs at about 1 frame per second on a slow 68040 (cycle-exact emulation)
- [CHIM-SOLSTHEIM-TREE-FACES-64](CHIM-SOLSTHEIM-TREE-FACES-64.md): A dense Solstheim forest frame draws about six times the faces of a median Vvardenfell view
- [CHIM-TRACE-TAIL-33](CHIM-TRACE-TAIL-33.md): A few CHIM collision traces visit thousands of clipnodes
- [COMBAT-START-SHEET-READS-61](COMBAT-START-SHEET-READS-61.md): Several NPCs starting a fight at once hold the frame for over half a second
- [CONSOLE-UP-FRAME-RATE-LOW-73](CONSOLE-UP-FRAME-RATE-LOW-73.md): With the console open over the game every sampled frame time is at its 100 ms limit, against 14 to 28 ms in play
- [CONVERT-HEAVIER-THAN-ORIGINAL-67](CONVERT-HEAVIER-THAN-ORIGINAL-67.md): Some models convert to many more faces than their source triangles: surfaces whose texture repeats hundreds of times are split again and again at the texture extent limit
- [DAEDRIC-RUINS-FRAME-RATE-78](DAEDRIC-RUINS-FRAME-RATE-78.md): The frame rate falls in the Daedric ruins of the wilderness
- [DEATH-WINDOW-FRAME-RATE-DROPS-74](DEATH-WINDOW-FRAME-RATE-DROPS-74.md): With "Try the fight again?" open after a death, the game runs at one to four frames a second
- [DEMOWIND-54](DEMOWIND-54.md): Requested: DemoWind, a small fullscreen AGA build with only cheap animated effects, browsed one by one
- [DISTRICT-FRAME-RATE-LOW-67](DISTRICT-FRAME-RATE-LOW-67.md): Mournhold's districts draw at 8 to 16 frames a second: the Temple courtyard 8.1, the Great Bazaar 10.7, the Royal Palace courtyard 16
- [ENGINE-C2P-ROWSTRIDE-35](ENGINE-C2P-ROWSTRIDE-35.md): The display conversion ignored the bitmap row stride: a screen whose rows are padded for the fetch mode rendered skewed
- [ENGINE-CEILF-PER-EDGE-36](ENGINE-CEILF-PER-EDGE-36.md): R_EmitEdge calls the C library ceil twice per edge
- [ENGINE-DEAD-FIXEDPOINT-GRADIENTS-36](ENGINE-DEAD-FIXEDPOINT-GRADIENTS-36.md): The 68040 build converts every drawn surface's gradients to fixed point that nothing reads
- [ENGINE-FLOATTIME-DIV64-35](ENGINE-FLOATTIME-DIV64-35.md): Sys_FloatTime made two 64-bit library divisions per call to build seconds and microseconds
- [ENGINE-FPCR-DANCE-36](ENGINE-FPCR-DANCE-36.md): Every float-to-int conversion in the engine saves, changes and restores the FPU control register
- [ENGINE-RTG-SLOW-PATH-52](ENGINE-RTG-SLOW-PATH-52.md): With a graphics card installed the engine picks an RTG screen, then draws it through the slow generic path: the direct CyberGraphX copy is switched off
- [ENGINE-UPSTREAM-ASM-UNUSED-36](ENGINE-UPSTREAM-ASM-UNUSED-36.md): The engine is built without AmiQuake's 68k assembly: spans, fixed point and maths run as C at -O1
- [ENGINE-UPSTREAM-SPANS8-SPRITE-LOOP-36](ENGINE-UPSTREAM-SPANS8-SPRITE-LOOP-36.md): Upstream AmiQuake's assembly D_DrawSpans8 has the shape of the sprite span loop; it never runs at the default d_subdiv16 1
- [ENGINE-VID-UPDATE-FIRST-RECT-35](ENGINE-VID-UPDATE-FIRST-RECT-35.md): VID_Update converted only the first rectangle of the update list
- [EVERYWHERE-ROWS-HEAVIER-67](EVERYWHERE-ROWS-HEAVIER-67.md): Suspected: the everywhere recipe's reduction rows give their models more triangles than the converter's own profile
- [FENCE-PLACED-ORIGIN-68](FENCE-PLACED-ORIGIN-68.md): See-through faces of outdoor placed models are not drawn see-through: the spruce needle cards show as solid sheets, and many such faces are not drawn at all
- [FP-ARMS-PARTS-COST-59](FP-ARMS-PARTS-COST-59.md): First-person arms from parts cost about twice the baked arms per frame; their models carry about three times the vertices
- [GAME-TIME-SLOW-LOW-FPS-79](GAME-TIME-SLOW-LOW-FPS-79.md): Below ten pictures a second the game runs slower than real time
- [HEART-CHAMBER-POLYCOUNT-63](HEART-CHAMBER-POLYCOUNT-63.md): Akulakhan's Chamber is to be measured on the polycount heatmap: its room models are likely too heavy
- [INTERIOR-FAR-BLANK-MANOR-56](INTERIOR-FAR-BLANK-MANOR-56.md): In Ald'ruhn's Manor District the far parts appear as blank spots instead of fading into dark grey, and the room is slow
- [INTERIOR-MORAG-TONG-FPS-43](INTERIOR-MORAG-TONG-FPS-43.md): The Morag Tong Guild interior runs at a very low frame rate
- [INTERIOR-RECEPTION-AREA-FPS-67](INTERIOR-RECEPTION-AREA-FPS-67.md): Mournhold, Royal Palace: Reception Area runs at 3.0 to 5.7 frames a second on the Pi 4B
- [MODAL-WORLD-29](MODAL-WORLD-29.md): Head/race and journal backgrounds consume world work
- [MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75](MODEL-CACHE-LRU-PROMOTED-BY-UNSEEN-ACTORS-75.md): The engine's per-frame actor animation scan marks every actor's model as recently used, seen or not
- [NPC-TARGET-REDUNDANT-31](NPC-TARGET-REDUNDANT-31.md): NPC targeting runs 2-4 times per frame and checks every NPC
- [PERF-ARENA-PIT-SLOW-48](PERF-ARENA-PIT-SLOW-48.md): The Vivec Arena Pit runs slowly: a large interior with heavy drawn and collision geometry
- [PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md): On the Raspberry Pi 4B the opening's prison ship decks and the Seyda Neen docks run much slower than before, while the stairway and the census office stay fast
- [POLYCOUNT-CAMPS-ALDRUHN-57](POLYCOUNT-CAMPS-ALDRUHN-57.md): The Ashlander camps and central Ald'ruhn are the hottest cells of the polycount heatmap: the yurts alone carry about half of a camp's faces
- [PRISON-SHIP-RENDER-COST-56](PRISON-SHIP-RENDER-COST-56.md): The prison ship's hold draws slower than the Vivec Arena Pit: frame rate dips in the opening room
- [PRISON-SHIP-SHELL-ONE-MODEL-66](PRISON-SHIP-SHELL-ONE-MODEL-66.md): The prison ship hold's shell is one brush model whose box is the whole room: all its 7,997 faces are tested at every heading, though at most headings a few hundred are on screen
- [PRISON-SHIP-UPPER-DECK-WORLD-GONE-73](PRISON-SHIP-UPPER-DECK-WORLD-GONE-73.md): On the upper deck of the Imperial Prison Ship the ship's floors and walls are not drawn: only the placed objects and people show
- [RENDER-BMODEL-FRAGMENTS-32](RENDER-BMODEL-FRAGMENTS-32.md): Brush models spanning many terrain leaves are clipped face by face down the terrain BSP
- [RENDER-EDGECACHE-SEYDA-32](RENDER-EDGECACHE-SEYDA-32.md): No edges are reused between frames in Seyda Neen views
- [RENDER-SURFACE-CAP-DROPS-FACES-64](RENDER-SURFACE-CAP-DROPS-FACES-64.md): The renderer posts at most 800 surfaces and 2,400 edges a frame and drops further faces silently, so a dense view such as a Solstheim forest loses most of its faces
- [RENDER-SURFCACHE-THRASH-32](RENDER-SURFCACHE-THRASH-32.md): Seyda Neen views rebuild the surface cache every frame at a fixed camera
- [SKEL-16MB-TRAP-52](SKEL-16MB-TRAP-52.md): With skeletal actors the game stops loading Balmora at 16 MB of Fast RAM with a software failure (error 80000027); the baked build loads
- [SKEL-RUNTIME-COST-52](SKEL-RUNTIME-COST-52.md): The skeletal prototype poses every vertex twice a drawn frame, with three divisions and three float-to-integer conversions each: it must cost what a baked frame costs
- [SOL-FROSTMOTH-DOCK-FRAME-RATE-68](SOL-FROSTMOTH-DOCK-FRAME-RATE-68.md): Fort Frostmoth's dock on Solstheim runs at about a quarter of the island's usual frame rate when looking over the dock and the ship
- [SPRITE-BAD-TYPE-THREADED-56](SPRITE-BAD-TYPE-THREADED-56.md): R_DrawSprite: Bad sprite type ends a load (dbg aw hors 0) on Amiberry with the threaded CPU: the game stays on Loading
- [TOWN-VIS-OCCLUSION-31](TOWN-VIS-OCCLUSION-31.md): Converted buildings, rooms and rocks do not block Quake visibility (func_wall)
- [TREE-SPRITE-DEPTH-23](TREE-SPRITE-DEPTH-23.md): A tree sprite was cut off against the background: a signed depth compared as unsigned
- [VISUAL-EVERYWHERE-ROOMS-67](VISUAL-EVERYWHERE-ROOMS-67.md): The per-model replacements of the everywhere visual recipe reach the outdoor frames only, so rooms draw the heavy original models
- [WALK-FIX-TOWN-FRAME-SPIKES-69](WALK-FIX-TOWN-FRAME-SPIKES-69.md): Three towns show a much longer worst frame after the change that lets residents walk where the ground is not loaded

Related bugs in other categories:

- [HORIZON-HOLES-31](HORIZON-HOLES-31.md): Distant buildings break up against the sky

<!-- END GENERATED CATEGORY -->
