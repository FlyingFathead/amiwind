# COMBAT-START-SHEET-READS-61: Several NPCs starting a fight at once hold the frame for over half a second

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.61 at 2026-11-07 03:39 +0200: Release image: the seen theft in Arrille's Tradehouse with four residents starting to fight cost 1,135 ms in the crime step and held a 2,003 ms frame (550 ms in two other sessions).
- Reported with v0.0.78-dev3 at 2026-12-30 19:43 +0200: Seen again on v0.0.78-dev3 outside Arkngthand: three frames of 1.1 to 1.8 seconds at the start of a fight, each with one read of the combat stat sheet from disk.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 6 November 2026, in v0.0.61-dev2 |
| Last checked | 30 December 2026 17:43 UTC, in v0.0.78-dev3, a report |
| Status reason | Seen within the last 3 releases: last seen 30 December 2026, in v0.0.78-dev3. |
| Filed | By a build check, on 7 November 2026, time not recorded, in v0.0.61 |
| Closed | Not closed |
| Where | Combat: fight starts (Arrille's Tradehouse, a theft seen by its residents) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 6 November 2026, in v0.0.61-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.61-dev2 (last seen) |
| Severity | medium: one frame of about 0.64 s on FS-UAE at 32 MB Fast when four residents turn on the player; a frame in play should stay under 0.5 s |
| Family | Rendering cost and visibility (`render-performance`) |
| Feature | Weapons (`melee-ranged`) |
| Playtest version | v0.0.61-dev2 MiniWind seyda (branch v0.0.61-crime) |
| From commit | source 844545e, engine 28d167f, CHIM world 844545e |
| CHIM engine version | CHIM 0.2.2, engine 28d167f, world format unknown |
| Unknown because | a MiniWind test image with the gated engine of the branch; the world format is the image's |
| Platform or emulator | FS-UAE, JIT, 68040 preset, 32 MB Fast |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-06 | v0.0.61-dev2 | noticed | v0.0.61-dev2 MiniWind seyda (branch v0.0.61-crime) | - | - | - | test | - |
| 2026-11-07 | v0.0.61 | filed | - | - | - | - | a build check | - |
| 2026-11-07 03:39 +0200 | v0.0.61 | seen again | - | - | - | - | - | Release image: the seen theft in Arrille's Tradehouse with four residents starting to fight cost 1,135 ms in the crime step and held a 2,003 ms frame (550 ms in two other sessions). |
| 2026-12-30 19:43 +0200 | v0.0.78-dev3 | seen again | 2026_12_30_v0.0.78-dev3_full-v0.0.78-dev3_79142c9 | `vf0944` (exterior, the base game) | global 3392 -15530 3734; local 1872 -810 933; facing S 183; cell 0,-2; from a session report | - | session | Seen again on v0.0.78-dev3 outside Arkngthand: three frames of 1.1 to 1.8 seconds at the start of a fight, each with one read of the combat stat sheet from disk. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-06: reported in v0.0.61-dev2
- 2026-11-06: STEAL-WITNESSED-NO-CRIME-60 in the works: theft seen by witnesses: STEAL-WITNESSED-NO-CRIME-60 (the register's entry): the theft rules of OpenMW 0.51 (commitCrime, reportCrime, awarenessCheck) are being added: witnesses within the alarm ...
- 2026-11-07 03:39 +0200: seen again in v0.0.61: Release image: the seen theft in Arrille's Tradehouse with four residents starting to fight cost 1,135 ms in the crime step and held a 2,003 ms frame (550 ms in two other sessions).
- 2026-12-30 19:43 +0200: seen again in v0.0.78-dev3: Seen again on v0.0.78-dev3 outside Arkngthand: three frames of 1.1 to 1.8 seconds at the start of a fight, each with one read of the combat stat sheet from disk.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.61-dev2 (6 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 6 November 2026](#status-6-november-2026)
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

## Status: 6 November 2026

Open, v0.0.61.

## Symptom

When a theft is seen in Arrille's Tradehouse, four residents turn on the player in the same moment, and that frame
lasts about 0.64 s on FS-UAE at 32 MB Fast.

## Where

The start of a fight (the combat layer), here started by the crime rules for the witnesses of a theft; the same path
starts any fight.

## How it happened

The crime rules themselves take 14 to 20 ms in that room (seven NPCs tested, seven world traces). The rest of the
frame is the fights starting: each one reads the fighter's sheet from combat/actors.txt on disk (four reads), the two
witnesses' Thief lines load their voice files, and the battle music starts.

## Why it was not caught

A fight usually starts one actor at a time; the frame was measured when a theft started four at once.

## Reproduction

In Arrille's Tradehouse, take an item of Arrille's in front of his counter (`aw_placed crime take 331544`): the console
reports a long frame of about 640 ms with combat/actors.txt read four times.

## Repair

Planned: a fight starts from the actor's stat block that the area load already holds in memory (docs/ACTOR_STATS.md),
so no sheet is read from disk in play.

## Verification

To do: the same theft with no frame over 0.5 s.

## Prevention

To do: a check that the fight start reads no file.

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
- [SPRITE-BAD-TYPE-THREADED-56](SPRITE-BAD-TYPE-THREADED-56.md): R_DrawSprite: Bad sprite type ends a load (dbg aw hors 0) on Amiberry with the threaded CPU: the game stays on Loading
- [TOWN-VIS-OCCLUSION-31](TOWN-VIS-OCCLUSION-31.md): Converted buildings, rooms and rocks do not block Quake visibility (func_wall)
- [TREE-SPRITE-DEPTH-23](TREE-SPRITE-DEPTH-23.md): A tree sprite was cut off against the background: a signed depth compared as unsigned
- [VISUAL-EVERYWHERE-ROOMS-67](VISUAL-EVERYWHERE-ROOMS-67.md): The per-model replacements of the everywhere visual recipe reach the outdoor frames only, so rooms draw the heavy original models
- [WALK-FIX-TOWN-FRAME-SPIKES-69](WALK-FIX-TOWN-FRAME-SPIKES-69.md): Three towns show a much longer worst frame after the change that lets residents walk where the ground is not loaded

<!-- END GENERATED CATEGORY -->
