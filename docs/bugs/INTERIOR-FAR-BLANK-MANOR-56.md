# INTERIOR-FAR-BLANK-MANOR-56: in Ald'ruhn's Manor District the far parts appear as blank spots instead of fading into dark grey

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 5 December 2026, in v0.0.72-dev4 |
| Last checked | 5 December 2026, in v0.0.72-dev4, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.72-dev4 (1d7ed40), 5 December 2026. |
| Filed | By the maintainer, on 30 October 2026, time not recorded, in v0.0.56 |
| Closed | By someone not recorded, on 5 December 2026, time not recorded, in v0.0.72-dev4; the maintainer's approval not recorded; fixed (1915d00) |
| Where | Ald'ruhn, Manor District (interior 90); likely every large interior |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 29 October 2026, in v0.0.56-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.65-dev1 |
| Severity | medium: a large room looks broken at its far end and costs a lot of frame time |
| Family | Rendering cost and visibility (`render-performance`) |
| Playtest version | 2026_10_29_v0.0.56-dev1_full-dev1-arenapit_5406920 |
| From commit | source 5406920, engine 5406920, CHIM world 5406920 |
| CHIM engine version | CHIM 0.2.2, engine 5406920, world format 0.11 |
| Platform or emulator | Amiberry 8.5.0, JIT, 68040+FPU, Raspberry Pi 4 at 2.0 GHz (the v0.0.56-dev1 image on the boot stick) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| shipped | a numbered build | v0.0.65-dev1 (ad080ce, build 2026_11_11_v0.0.65-dev1_full-v0.0.65-dev1-try2_ad080ce) | 2026-11-11 | the delivered build's commit holds the fix commit 1915d007 (git merge-base, checked 2026-12-04) | a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order) |
| fixed in source | a gated commit | v0.0.64-dev5 (1915d007) | 2026-12-03 | gate 9684 | the item that carried the fix is finished |
| confirmed in play | a play session | v0.0.72-dev4 (1d7ed40) | 2026-12-05 | an emulator session at 32 MB Fast RAM: dbg tp to Ald'ruhn, Manor District, then a 360 degree pan of the debug camera, the frame rate read from the overlay | The far parts fade into the room's fog colour with no blank spots, and the room is not slow: 46 to 61 frames a second through the pan. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-29 | v0.0.56-dev1 | noticed | 2026_10_29_v0.0.56-dev1_full-dev1-arenapit_5406920 | - | - | - | maintainer | - |
| 2026-10-30 | v0.0.56 | filed | - | - | - | - | the maintainer | - |
| 2026-11-10 | v0.0.64-dev4 | seen again | - | - | - | - | - | Seen in Akulakhan's Chamber (room rifa4ef181ed, 3,000 x 2,934 local units; MiniWind at 32 MB Fast, room type 2, build 31c4c27e): flat cream-white areas behind the scaffold near the camera where the far cave wall should be. |
| 2026-12-05 | v0.0.72-dev4 | fixed | 1915d00 | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-29: reported in v0.0.56-dev1
- 2026-11-10: seen again in v0.0.64-dev4: Seen in Akulakhan's Chamber (room rifa4ef181ed, 3,000 x 2,934 local units; MiniWind at 32 MB Fast, room type 2, build 31c4c27e): flat cream-white areas behind the scaffold near the camera where the far cave wall should be.
- 2026-11-11: shipped: a numbered build, v0.0.65-dev1 (ad080ce, build 2026_11_11_v0.0.65-dev1_full-v0.0.65-dev1-try2_ad080ce); the delivered build's commit holds the fix commit 1915d007 (git merge-base, checked 2026-12-04): a numbered build the master builder passed holds the fix (the earliest found, searching its builds in date order)
- 2026-12-03: fixed in source: a gated commit, v0.0.64-dev5 (1915d007); gate 9684: the item that carried the fix is finished
- 2026-12-05: confirmed in play: a play session, v0.0.72-dev4 (1d7ed40); an emulator session at 32 MB Fast RAM: dbg tp to Ald'ruhn, Manor District, then a 360 degree pan of the debug camera, the frame rate read from the overlay: The far parts fade into the room's fog colour with no blank spots, and the room is not slow: 46 to 61 frames a second through the pan.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.56 (30 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 29 October 2026](#status-29-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Related](#related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 29 October 2026

Open. Found by the maintainer on the Raspberry Pi 4 boot stick (v0.0.56-dev1): in the Manor District, far parts load
in as blank spots instead of fading into a darker grey. Shots of the room were taken on the Pi, interior 90.

## Symptom

In the Manor District (the large room inside Skar where the Redoran manors stand) the parts of the room beyond the
draw distance show as blank spots of the clear colour, then pop in as you come nearer, where they should fade into a
dark grey with distance. The room is also slow (the maintainer: the blank spots are not meant to be there, and the
room takes a lot of processing): with no fog, nothing limits how far it draws.

Seen again in the vanity camera's orbit the same evening (a few more frames in the room and the picture falls apart;
two shots taken on the Pi at that moment): large flat cream-white areas where the
floor and the walls should be, around the walkway and under the shells, not only far away: whole surfaces are not
drawn and the clear colour shows through.

## Where

Ald'ruhn, Manor District (interior 90); likely every large interior.

## How it happened

Not known yet. Interiors have no fog: the cell's fog colour and density are never used (INTERIOR-FOG-UNUSED-51), so
nothing hides the edge where the drawing stops; out of doors the fog does that.

## Why it was not caught

The interior checks look at small rooms, where the draw distance never runs out.

## Reproduction

By the maintainer's account: walk through the Manor District and look along it.

## Repair

None yet. DECIDED by the maintainer: interior fog is enabled in places of that size. Large
interiors get fog (the colour of their cell record, else a dark grey) at the draw distance, so far parts fade into it
as outdoors and nothing past it is drawn; small rooms stay as they are. Which rooms count as large comes from their
size in the converted data, listed, not guessed; with FOG-300-DEFAULT-57 the distance follows the same default.

## Verification

None yet. In the Manor District at 32 MB Fast: no blank spots; the far end fades into dark grey.

## Prevention

A large-interior check in the release smoke (the Manor District, the Arena Pit).

## Related

INTERIOR-FOG-UNUSED-51, [CHIM-ROOM-POPIN-51](CHIM-ROOM-POPIN-51.md).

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
- [FOG-SKY-UNFOGGED-57](FOG-SKY-UNFOGGED-57.md): With the 300 fog distance, buildings 20 m away turn solid fog colour while the sky stays clouds: a ragged patch of sky hangs between rooftops
- [FP-ARMS-PARTS-COST-59](FP-ARMS-PARTS-COST-59.md): First-person arms from parts cost about twice the baked arms per frame; their models carry about three times the vertices
- [GAME-TIME-SLOW-LOW-FPS-79](GAME-TIME-SLOW-LOW-FPS-79.md): Below ten pictures a second the game runs slower than real time
- [HEART-CHAMBER-POLYCOUNT-63](HEART-CHAMBER-POLYCOUNT-63.md): Akulakhan's Chamber is to be measured on the polycount heatmap: its room models are likely too heavy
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

- [CHAMBER-FOG-HIDES-AKULAKHAN-72](CHAMBER-FOG-HIDES-AKULAKHAN-72.md): Akulakhan's Chamber: at the default indoor fog distance the giant and the rope bridge are not drawn from the entrance; only the red fog shows until within about 300 units
- [INTERIOR-FOG-UNUSED-51](INTERIOR-FOG-UNUSED-51.md): Interiors have no fog: the cell's fog colour and density are never used, so misty caves and tinted rooms show none

<!-- END GENERATED CATEGORY -->
