# PRISON-SHIP-UPPER-DECK-WORLD-GONE-73: On the upper deck of the Imperial Prison Ship the ship's floors and walls are not drawn: only the placed objects and people show

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 18 December 2026, in v0.0.75-dev2 |
| Last checked | 18 December 2026, in v0.0.75-dev1, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d), 18 December 2026. |
| Filed | By the developer, on 11 December 2026 at 14:27 UTC, in v0.0.73-dev4 |
| Closed | By the developer, on 18 December 2026 at 12:14 UTC, in v0.0.75-dev2; approved by the maintainer; fixed (11e434e, gate 17911) |
| Where | Imperial Prison Ship (the opening), the upper deck, right after the stairs; reproduced by the automated run of the macro mechanics/interiors/prison_ship_upper_deck_whole (tests/lookbook/prison_ship_upper_deck_whole.txt, the step at line 13; page docs/MACROS.md) |
| Map | `prison` (interior, the base game; map file `maps/prison.bsp`) |
| Coordinates | local -39 310 43; facing S 159, tilt P:4; cell Imperial Prison Ship (interior 471); unavailable; from a picture's debug HUD |
| Clicked on | `unavailable`, an unnamed func_wall, reference 391417; entity entity 31 / collision pick; model `*29`; position 2.5 110.9 58.0; pinned lines: `PINNED: entity 31 / collision pick`<br>`class/name: func_wall / unnamed`<br>`source id: unavailable`<br>`source ref: 391417`<br>`model: *29`<br>`server runtime: frame 0 / skin 0 / health 0.0`<br>`scene: prison / hit -21.7 263.1 54.1`<br>`server local XYZ: 2.5 110.9 58.0`<br>`global XYZ: unavailable` |
| First noticed | 11 December 2026, in v0.0.73-dev3 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | fixed in v0.0.73-dev5 |
| Severity | high: the first room of a new game is drawn without its floors and walls, so the player sees objects floating in black |
| Family | Rendering cost and visibility (`render-performance`) |
| Feature | Interiors (`interiors`) |
| Fix commit | `ff35b6c36` |
| Planning item | `PRISON-SHIP-UPPER-DECK-WORLD-GONE-73` |
| Regression guard | look book [PRISON-SHIP-UPPER-DECK-WHOLE](../lookbook/PRISON-SHIP-UPPER-DECK-WHOLE.md) ([regression markers](../LOOKBOOK.md#regression-markers)) |
| Playtest version | v0.0.73-dev3 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | unknown (not stated with the report and he mentioned trying another emulator the same hour; asked; his standing setup is FS-UAE on Linux with 2 MB Chip and 32 MB Fast) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.73-dev5 line (ff35b6c36, merged 81e6f3fd5) | 2026-12-11 | tests/test_room_map_dressing.py test_the_budget_keeps_the_hold_as_it_was (fails on the code of v0.0.72-dev3 to v0.0.73-dev4); gate 17911 passed | the hold is built without its 79 decorations under the default method again, as up to v0.0.72-dev1, so the upper deck view fits the surface table; not yet seen in a build or in play |
| shipped | the v0.0.73-dev5 snapshot build | v0.0.73-dev5 (492b54042, build 2026_12_11_v0.0.73-dev5_full-v0.0.73-dev5_492b540) | 2026-12-11 23:48 +0200 | the delivered build's commit 492b54042 holds the fix commits ff35b6c36, 81e6f3fd5 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |
| confirmed by a test | an emulated session at the reported spots | v0.0.73-dev5 (492b54042) | 2026-12-12 | a scripted session on the v0.0.73-dev5 image placed the camera at the two reported spots of the Imperial Prison Ship from the entry's place rows: local -39 310 43 facing S 160 tilt 2, and local 14 269 44 facing S 167 tilt 12, each also turned west; the upper deck, its walls, tables and the people on it are drawn, and the engine reported no surface or edge overflow | the deck was reported missing at these spots in v0.0.73-dev3; the fix is in v0.0.73-dev5, and the maintainer's own play is still to confirm it |
| confirmed in play | a test session in the emulator | v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e) | 2026-12-13 | A session put the camera at the reported spot on the prison ship's upper deck, taken from the entry's own place, and looked ahead, around, up and down: the ship's plank walls, the doorway to the deck below and the floor were all drawn. | The upper deck of the prison ship is drawn whole again, its floors and walls as well as the people and objects. |
| confirmed in play | a scripted test session | v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d) | 2026-12-18 | The look book page `prison-ship-upper-deck-whole` (macro mechanics/interiors/prison_ship_upper_deck_whole) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: at both reported spots of the Imperial Prison Ship's upper deck its floors and walls are drawn, and the overflow windows at both show no frame short of surfaces or edges. The page passed; stills and a clip in the gallery. | The fix of v0.0.73-dev5 seen working in play on the current image. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-11 | v0.0.73-dev3 | noticed | v0.0.73-dev3 | `prison` (interior, the base game; map file `maps/prison.bsp`) | local -39 310 43; facing S 159, tilt P:4; cell Imperial Prison Ship (interior 471); unavailable; from a picture's debug HUD | `unavailable`, an unnamed func_wall, reference 391417; entity entity 31 / collision pick; model `*29`; position 2.5 110.9 58.0 | maintainer | - |
| 2026-12-11T14:27Z | v0.0.73-dev4 | filed | - | - | - | - | the developer | - |
| 2026-12-11 17:22 +0200 | v0.0.73-dev4 | seen again | 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7 | `prison` (interior, the base game; map file `maps/prison.bsp`) | local -18 345 43; facing S 173, tilt P:0; cell Imperial Prison Ship (interior 471); unavailable; from a picture's debug HUD | `unavailable`, an unnamed func_wall, reference 391417; entity entity 31 / collision pick; model `*29` | maintainer | Seen again in v0.0.73-dev4 at the top of the stairs: the decorations drawn, the walls and floor not. |
| 2026-12-18T12:14Z | v0.0.75-dev2 | fixed | 11e434e | - | - | - | the developer | fixed; approved by the maintainer |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-11: reported in v0.0.73-dev3
- 2026-12-11: fixed in source: a gated commit, v0.0.73-dev5 line (ff35b6c36, merged 81e6f3fd5); tests/test_room_map_dressing.py test_the_budget_keeps_the_hold_as_it_was (fails on the code of v0.0.72-dev3 to v0.0.73-dev4); gate 17911 passed: the hold is built without its 79 decorations under the default method again, as up to v0.0.72-dev1, so the upper deck view fits the surface table; not yet seen in a build or in play
- 2026-12-11 17:22 +0200: seen again in v0.0.73-dev4: Seen again in v0.0.73-dev4 at the top of the stairs: the decorations drawn, the walls and floor not.
- 2026-12-11 23:48 +0200: shipped: the v0.0.73-dev5 snapshot build, v0.0.73-dev5 (492b54042, build 2026_12_11_v0.0.73-dev5_full-v0.0.73-dev5_492b540); the delivered build's commit 492b54042 holds the fix commits ff35b6c36, 81e6f3fd5 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2026-12-12: confirmed by a test: an emulated session at the reported spots, v0.0.73-dev5 (492b54042); a scripted session on the v0.0.73-dev5 image placed the camera at the two reported spots of the Imperial Prison Ship from the entry's place rows: local -39 310 43 facing S 160 tilt 2, and local 14 269 44 facing S 167 tilt 12, each also turned west; the upper deck, its walls, tables and the people on it are drawn, and the engine reported no surface or edge overflow: the deck was reported missing at these spots in v0.0.73-dev3; the fix is in v0.0.73-dev5, and the maintainer's own play is still to confirm it
- 2026-12-13: confirmed in play: a test session in the emulator, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e); A session put the camera at the reported spot on the prison ship's upper deck, taken from the entry's own place, and looked ahead, around, up and down: the ship's plank walls, the doorway to the deck below and the floor were all drawn.: The upper deck of the prison ship is drawn whole again, its floors and walls as well as the people and objects.
- 2026-12-18: confirmed in play: a scripted test session, v0.0.75-dev1 (15b584dd6, build 2026_12_18_v0.0.75-dev1_full-v0.0.75-dev1_15b584d); The look book page `prison-ship-upper-deck-whole` (macro mechanics/interiors/prison_ship_upper_deck_whole) on the v0.0.75-dev1 image in FS-UAE at 32 MB Fast: at both reported spots of the Imperial Prison Ship's upper deck its floors and walls are drawn, and the overflow windows at both show no frame short of surfaces or edges. The page passed; stills and a clip in the gallery.: The fix of v0.0.73-dev5 seen working in play on the current image.

<!-- END GENERATED TIMELINE -->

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

- [REGISTER-CONFIRMED-NEVER-CLOSED-75](REGISTER-CONFIRMED-NEVER-CLOSED-75.md): Register entries stay open after their fix is confirmed in play: the confirmation step does not move the entry's state, and nothing reports the mismatch

<!-- END GENERATED CATEGORY -->
