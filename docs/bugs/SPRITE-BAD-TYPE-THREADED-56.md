# SPRITE-BAD-TYPE-THREADED-56: R_DrawSprite "Bad sprite type" ends a load on Amiberry with the threaded CPU

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 4 times; something has to be done

- Reported with v0.0.57-dev2 at 2026-10-30 14:58 +0200: FS-UAE JIT, 32 MB Fast, dev2 image d725e23: crash R_DrawSprite: Bad sprite type 1073750932 just after the Gnisis region load (first-presented), in a settlement sweep; the same teleport passed in the dev2 sweep an hour earlier, so not every time
- Reported with v0.0.68 at 2026-11-27 00:55 +0200: Seen again on the v0.0.68 release image: right after a teleport the Water Walking cast effect left out its two sprites once, their sprite data not loaded.
- Reported with v0.0.72-dev7 at 2026-12-07 22:33 +0200: Seen again on v0.0.72-dev7 after a cell change to the coast below Seyda Neen: one chimney smoke puff was skipped because its sprite had not been read yet. The area finished loading normally.
- Reported with v0.0.72-dev8 at 2026-12-08 10:22 +0200: Seen again in v0.0.72-dev8: in the first fight with Dagoth Ur in the Facility Cavern, two sprites of his spell cast on the player were left out and not drawn.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 December 2026, in v0.0.75 |
| Last checked | 8 December 2026 08:22 UTC, in v0.0.72-dev8, a report |
| Status reason | Not seen or checked since v0.0.72-dev8 (7 releases); the last look: a sighting, 8 December 2026. |
| Filed | By the maintainer, on 30 October 2026, time not recorded, in v0.0.56 |
| Closed | Not closed |
| Where | Amiberry 8.5.0 on a Raspberry Pi 4 with cpu_threaded=true; dbg aw hors 0, Seyda Neen |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 29 October 2026, in v0.0.56-dev1 |
| Reproduction | once |
| Duplicate of | no |
| Persists in | v0.0.56-dev1 (last seen) |
| Severity | critical: the game stops for good during a load (the maintainer rated it critical); the cause, emulator mode or engine, is not known yet |
| Family | Rendering cost and visibility (`render-performance`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Playtest version | 2026_10_29_v0.0.56-dev1_full-dev1-arenapit_5406920 |
| From commit | source 5406920, engine 5406920, CHIM world 5406920 |
| CHIM engine version | CHIM 0.2.2, engine 5406920, world format 0.11 |
| Platform or emulator | Amiberry 8.5.0, JIT, 68040+FPU, cpu_threaded=true, JIT cache 16384 KB, Raspberry Pi 4 at 2.0 GHz |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-29 | v0.0.56-dev1 | noticed | 2026_10_29_v0.0.56-dev1_full-dev1-arenapit_5406920 | - | - | - | maintainer | - |
| 2026-10-30 | v0.0.56 | filed | - | - | - | - | the maintainer | - |
| 2026-10-30 14:58 +0200 | v0.0.57-dev2 | seen again | - | - | - | - | - | FS-UAE JIT, 32 MB Fast, dev2 image d725e23: crash R_DrawSprite: Bad sprite type 1073750932 just after the Gnisis region load (first-presented), in a settlement sweep; the same teleport passed in the dev2 sweep an hour earlier, so not every ... |
| 2026-11-27 00:55 +0200 | v0.0.68 | seen again | - | - | - | - | - | Seen again on the v0.0.68 release image: right after a teleport the Water Walking cast effect left out its two sprites once, their sprite data not loaded. |
| 2026-12-07 22:33 +0200 | v0.0.72-dev7 | seen again | 2026_12_07_v0.0.72-dev7_full-v0.0.72-dev7_a7fbc68 | `seyda` (exterior, the base game; map file `maps/seyda-chim.chim`) | global -12288 -77824 56; local -256 -1536 14; facing S 180, tilt P:0; cell -2,-10; Bitter Coast Region; from a picture's debug HUD | - | session | Seen again on v0.0.72-dev7 after a cell change to the coast below Seyda Neen: one chimney smoke puff was skipped because its sprite had not been read yet. |
| 2026-12-08 10:22 +0200 | v0.0.72-dev8 | seen again | v0.0.72-dev8 (8a34799a8) | `ri71c3339d8b` (interior, the base game) | global 3900 4008 14168; local 975 1002 3542; facing SW 212, tilt P:3; cell Dagoth Ur, Facility Cavern; from a picture's debug HUD | - | journey | Seen again in v0.0.72-dev8: in the first fight with Dagoth Ur in the Facility Cavern, two sprites of his spell cast on the player were left out and not drawn. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-29: reported in v0.0.56-dev1
- 2026-10-30 14:58 +0200: seen again in v0.0.57-dev2: FS-UAE JIT, 32 MB Fast, dev2 image d725e23: crash R_DrawSprite: Bad sprite type 1073750932 just after the Gnisis region load (first-presented), in a settlement sweep; the same teleport passed in the dev2 sweep an hour earlier, so not every ...
- 2026-11-27 00:55 +0200: seen again in v0.0.68: Seen again on the v0.0.68 release image: right after a teleport the Water Walking cast effect left out its two sprites once, their sprite data not loaded.
- 2026-12-07 22:33 +0200: seen again in v0.0.72-dev7: Seen again on v0.0.72-dev7 after a cell change to the coast below Seyda Neen: one chimney smoke puff was skipped because its sprite had not been read yet.
- 2026-12-08 10:22 +0200: seen again in v0.0.72-dev8: Seen again in v0.0.72-dev8: in the first fight with Dagoth Ur in the Facility Cavern, two sprites of his spell cast on the player were left out and not drawn.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.57-dev3 (30 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 4 times; something has to be done](#persisting-reported-4-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 29 October 2026](#status-29-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Seen again: 30 October 2026, v0.0.57-dev2 on FS-UAE](#seen-again-30-october-2026-v0057-dev2-on-fs-uae)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Related](#related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 29 October 2026

Open. Seen once, by the maintainer on the Raspberry Pi 4 boot stick: `dbg aw hors 0` (his test character in the
middle of Seyda Neen) stayed on "Loading...", and when Amiberry was restarted the screen showed an error about a bad
sprite type in the engine's exit message. The maintainer judged it a critical bug. With the threaded CPU switched off
again, the same `dbg aw hors 0` loaded at the first try: one run, not yet the proof.

## Symptom

The load never finishes. The engine has stopped with `Sys_Error ("R_DrawSprite: Bad sprite type %d")`; the
loading screen stays, and the message shows only when the emulator closes.

## Where

Amiberry 8.5.0 on a Raspberry Pi 4 (JIT, 68040+FPU, JIT cache 16384 KB) with `cpu_threaded=true`, the 68k CPU on its
own thread, an experimental Amiberry mode switched on for speed the same evening; `dbg aw hors 0`, Seyda Neen.

## How it happened

Not known yet. The renderer reached a sprite model whose header holds a type that is not one of the five Quake
sprite types: the model's memory was overwritten or freed while still linked. Two causes are open:

- the emulator: the threaded CPU mode is experimental, and a race between the CPU thread and the emulator's other
  threads can corrupt memory the game wrote; the earlier loads that evening finished, slowly;
- the engine: a sprite model freed or moved by a load while an entity still points at it, the shape of
  CHIM-FRAME-EDGE-EFRAG-CRASH-36 ("R_StoreEfrags: Bad entity type"), which only showed now.

A recording of the hang (90 s, once a second): no reads from the stick after the first second, both Amiberry
threads at 100%.

## Why it was not caught

The emulator presets the gates and smoke tests use have no threaded CPU, and no smoke test loads `dbg aw hors 0`.

## Reproduction

Once so far: on the stick with `cpu_threaded=true`, `dbg aw hors 0`.

## Seen again: 30 October 2026, v0.0.57-dev2 on FS-UAE

FS-UAE with JIT at 32 MB Fast, no threaded CPU: at the end of a settlement sweep (28 teleports), a few seconds
after the Gnisis region load, the engine stopped with "R_DrawSprite: Bad sprite type 1073750932". That number is
0x40002094, an address: the sprite model's memory had been freed or reused while an entity still pointed at it.
So the engine has the bug; the threaded CPU is not the only cause. Ten more teleports into Gnisis (five from
Ghostgate, five from Gnaar Mok) did not repeat it.

## Repair

A guard, not the cause yet: `R_DrawSprite` checks a sprite's data (its type and frame count) before drawing it and
leaves a bad one out of the frame instead of ending the game. The console names it once per model: the CHIM
streamed static and its chunk when it is one, else the entity's address, with the model's name and the bad fields
(`SPRITE-BAD-TYPE: ...`). A native test covers the check. The next sighting names the entity, which shows the list
that keeps it past its model.

Before that: none. The threaded CPU is off again on the stick and in the stick's preset. Next: the same load without it, a
few times (if it never fails, the emulator mode is the cause), and the same load on FS-UAE at 32 MB Fast (if it
fails there, the engine is). If the engine: find which sprite model the entity points at after the load, as for
the efrag crash.

## Verification

`dbg aw hors 0` loads every time on the stick and on FS-UAE.

## Prevention

A smoke hop to `dbg aw hors 0`, and the threaded CPU only after loads are proven with it.

## Related

[CHIM-FRAME-EDGE-EFRAG-CRASH-36](CHIM-FRAME-EDGE-EFRAG-CRASH-36.md).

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
- [TOWN-VIS-OCCLUSION-31](TOWN-VIS-OCCLUSION-31.md): Converted buildings, rooms and rocks do not block Quake visibility (func_wall)
- [TREE-SPRITE-DEPTH-23](TREE-SPRITE-DEPTH-23.md): A tree sprite was cut off against the background: a signed depth compared as unsigned
- [VISUAL-EVERYWHERE-ROOMS-67](VISUAL-EVERYWHERE-ROOMS-67.md): The per-model replacements of the everywhere visual recipe reach the outdoor frames only, so rooms draw the heavy original models
- [WALK-FIX-TOWN-FRAME-SPIKES-69](WALK-FIX-TOWN-FRAME-SPIKES-69.md): Three towns show a much longer worst frame after the change that lets residents walk where the ground is not loaded

<!-- END GENERATED CATEGORY -->
