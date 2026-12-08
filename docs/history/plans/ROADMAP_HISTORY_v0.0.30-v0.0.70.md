# Roadmap history: v0.0.30 to v0.0.70

_Last updated with AmiWind v0.0.70-dev2 (28 November 2026)._

<!-- contents start -->
## Contents

- [The old checklists, reconciled on 28 November 2026](#the-old-checklists-reconciled-on-28-november-2026)
- [Notes of 15 October 2026, from the top of the roadmap](#notes-of-15-october-2026-from-the-top-of-the-roadmap)
- [v0.0.70: title to come, in development, first snapshot 28 November 2026](#v0070-title-to-come-in-development-first-snapshot-28-november-2026)
- [v0.0.69: Fix The World After You Put It Together, released 28 November 2026](#v0069-fix-the-world-after-you-put-it-together-released-28-november-2026)
- [v0.0.68: Solstheim Is Here, released 24 November 2026](#v0068-solstheim-is-here-released-24-november-2026)
- [v0.0.67: Tribunal Introduced, released 19 November 2026](#v0067-tribunal-introduced-released-19-november-2026)
- [v0.0.66: Forward It Is, released 16 November 2026](#v0066-forward-it-is-released-16-november-2026)
- [v0.0.65: Reintroducing Vvardenfell](#v0065-reintroducing-vvardenfell)
- [Next version: the two expansion worlds](#next-version-the-two-expansion-worlds)
- [Later: automated playthroughs, 15 November 2026](#later-automated-playthroughs-15-november-2026)
- [v0.0.64: Gone Beyond The Gate, released 11 November 2026](#v0064-gone-beyond-the-gate-released-11-november-2026)
- [v0.0.63: Every Script Of Vvardenfell, released 9 November 2026](#v0063-every-script-of-vvardenfell-released-9-november-2026)
- [v0.0.62: released 8 November 2026](#v0062-released-8-november-2026)
- [v0.0.61: released 6 November 2026](#v0061-released-6-november-2026)
- [v0.0.60: released 4 November 2026](#v0060-released-4-november-2026)
- [v0.0.59: released 3 November 2026](#v0059-released-3-november-2026)
- [v0.0.58: released 1 November 2026](#v0058-released-1-november-2026)
- [v0.0.57: released 31 October 2026; v0.0.58 next](#v0057-released-31-october-2026-v0058-next)
  - [The v0.0.58 list, item by item](#the-v0058-list-item-by-item)
- [v0.0.56: released 29 October 2026; v0.0.57 next](#v0056-released-29-october-2026-v0057-next)
- [v0.0.55: released 29 October 2026; v0.0.56 next](#v0055-released-29-october-2026-v0056-next)
- [Later: an Extras menu, and two players in the arena, 28 October 2026](#later-an-extras-menu-and-two-players-in-the-arena-28-october-2026)
- [v0.0.54: Hair, Movement, Magic And More, 28 October 2026](#v0054-hair-movement-magic-and-more-28-october-2026)
- [v0.0.53: Super Freak Halloween Update, 27 October 2026](#v0053-super-freak-halloween-update-27-october-2026)
- [v0.0.52: Skeletons Of Society, Vvardenfell Edition, 26 October 2026](#v0052-skeletons-of-society-vvardenfell-edition-26-october-2026)
- [Near-term: magic effects as sprites and bitmap planes, 25 October 2026](#near-term-magic-effects-as-sprites-and-bitmap-planes-25-october-2026)
- [v0.0.51: Let There Be More Inner Light, 25 October 2026](#v0051-let-there-be-more-inner-light-25-october-2026)
- [v0.0.50: The Doors: Riders On The CHIM, 24 October 2026](#v0050-the-doors-riders-on-the-chim-24-october-2026)
- [Build turnaround first, 24 October 2026](#build-turnaround-first-24-october-2026)
  - [Why the image is bigger than the original game](#why-the-image-is-bigger-than-the-original-game)
  - [A disk layout that cannot dead-end](#a-disk-layout-that-cannot-dead-end)
  - [The actors get the CHIM rule: store once, place many times](#the-actors-get-the-chim-rule-store-once-place-many-times)
  - [One standard timedemo for real Amigas (v0.0.49)](#one-standard-timedemo-for-real-amigas-v0049)
- [Test on Amiberry, 21 October 2026](#test-on-amiberry-21-october-2026)
- [30-minute rebuilds, 20 October 2026](#30-minute-rebuilds-20-october-2026)
- [Collision from what the game already knows, 20 October 2026](#collision-from-what-the-game-already-knows-20-october-2026)
- [Cell crossings: one continuous world, 19 October 2026](#cell-crossings-one-continuous-world-19-october-2026)
  - [Decisions of 20 October 2026](#decisions-of-20-october-2026)
- [The road after v0.0.44, 19 October 2026](#the-road-after-v0044-19-october-2026)
- [Interiors: shell baked, takeable things as objects](#interiors-shell-baked-takeable-things-as-objects)
- [Distant views without pop-in, and the screen the Amiga need not redraw, 19 October 2026](#distant-views-without-pop-in-and-the-screen-the-amiga-need-not-redraw-19-october-2026)
- [Colour: AGA ramps for the ash, the blight and Red Mountain, 19 October 2026](#colour-aga-ramps-for-the-ash-the-blight-and-red-mountain-19-october-2026)
- [Next: the outdoors complete, then every entrance and every interior, 18 October 2026](#next-the-outdoors-complete-then-every-entrance-and-every-interior-18-october-2026)
- [Near future: the baseline stays, extra RAM becomes speed, 16 October 2026](#near-future-the-baseline-stays-extra-ram-becomes-speed-16-october-2026)
- [Near future: one game for the 68040 and the 68060, 16 October 2026](#near-future-one-game-for-the-68040-and-the-68060-16-october-2026)
- [Goal: every exterior on CHIM, 16 October 2026](#goal-every-exterior-on-chim-16-october-2026)
- [v0.0.42: Complete Vivec (the city), 16 October 2026](#v0042-complete-vivec-the-city-16-october-2026)
- [Effects to investigate: Quake machinery first, 16 October 2026](#effects-to-investigate-quake-machinery-first-16-october-2026)
- [v0.0.41 "More Fixes" and v0.0.42, 16 October 2026](#v0041-more-fixes-and-v0042-16-october-2026)
- [v0.0.41 candidate - visibility aprons, 15 October 2026](#v0041-candidate---visibility-aprons-15-october-2026)
- [v0.0.41 candidate - window support, 15 October 2026](#v0041-candidate---window-support-15-october-2026)
- [v0.0.41 candidate - lava coverage, 15 October 2026](#v0041-candidate---lava-coverage-15-october-2026)
- [Compiled apron selection, 15 October 2026](#compiled-apron-selection-15-october-2026)
- [Paired boundary validation, 15 October 2026](#paired-boundary-validation-15-october-2026)
- [Owner apron follow-up, 15 October 2026](#owner-apron-follow-up-15-october-2026)
- [Combined-world gate update, 15 October 2026](#combined-world-gate-update-15-october-2026)
- [v0.0.41-dev1: ring3 feasibility after v0.0.40 delivery](#v0041-dev1-ring3-feasibility-after-v0040-delivery)
- [v0.0.40 release scope - 15 October 2026](#v0040-release-scope---15-october-2026)
- [v0.0.40-dev1 gameplay priority, 14 October 2026](#v0040-dev1-gameplay-priority-14-october-2026)
- [Additional RC1 inspection findings, 13 October 2026](#additional-rc1-inspection-findings-13-october-2026)
- [Release hold and RC2 request, 13 October 2026](#release-hold-and-rc2-request-13-october-2026)
- [v0.0.39 - Cell By Cell, Piece By Piece](#v0039---cell-by-cell-piece-by-piece)
- [Movement presets and all eight attributes, 13 October 2026](#movement-presets-and-all-eight-attributes-13-october-2026)
- [v0.0.40 - Unfinished work and new features](#v0040---unfinished-work-and-new-features)
- [v0.0.38 - Lava Is All You Need (And A Hint Of Tel Uvirith)](#v0038---lava-is-all-you-need-and-a-hint-of-tel-uvirith)
- [v0.0.37 - Proofreading the Cantons (fix release)](#v0037---proofreading-the-cantons-fix-release)
- [v0.0.36 - 36 Lessons of Vivec's Cantons (And Vvardenfell Shorelines) (released)](#v0036---36-lessons-of-vivecs-cantons-and-vvardenfell-shorelines-released)
- [v0.0.35 - CHIMporting It All: Gathering Up The Loose Branches From The Seashore (released)](#v0035---chimporting-it-all-gathering-up-the-loose-branches-from-the-seashore-released)
  - [Next: build system](#next-build-system)
  - [Build pipeline speed (very near term, after Vivec)](#build-pipeline-speed-very-near-term-after-vivec)
  - [Perf, profiler and optimizer (future)](#perf-profiler-and-optimizer-future)
  - [Next: CHIMport region by region, coast first](#next-chimport-region-by-region-coast-first)
  - [Gameplay](#gameplay)
  - [CHIM maps become their own format (approved 10 October 2026)](#chim-maps-become-their-own-format-approved-10-october-2026)
  - [Tiny squeezes: memory that stays resident](#tiny-squeezes-memory-that-stays-resident)
  - [Roadmap horizon: one partition with CHIM](#roadmap-horizon-one-partition-with-chim)
- [v0.0.34 - CHIM: Tightening the Bolts (released)](#v0034---chim-tightening-the-bolts-released)
- [v0.0.33 - Towards CHIM: Replacing the Engine Block (released)](#v0033---towards-chim-replacing-the-engine-block-released)
- [v0.0.32 - Last Stop on the Old Line: Window-Shopping in Vivec (released)](#v0032---last-stop-on-the-old-line-window-shopping-in-vivec-released)
  - [Decided: a world streamer with no duplicated assets - the whole game on one hard file](#decided-a-world-streamer-with-no-duplicated-assets---the-whole-game-on-one-hard-file)
  - [Near future: fires and lava across the world](#near-future-fires-and-lava-across-the-world)
- [Planned: heap size matched to the machine it runs on, 7 October 2026](#planned-heap-size-matched-to-the-machine-it-runs-on-7-october-2026)
  - [The cache plan: extra RAM spent on not doing work twice (16 October 2026)](#the-cache-plan-extra-ram-spent-on-not-doing-work-twice-16-october-2026)

<!-- contents end -->

Until v0.0.70 the [roadmap](../../ROADMAP.md) was a log kept by version, newest first: what each version set out to do, what shipped, the dated notes and the checklists. On 28 November 2026 the roadmap became one forward page, the road to a feature-complete game, and this log moved here whole, as it was written, with only its links set for this folder. The entries of v0.0.29 and earlier are in [Roadmap history: v0.0.29 and earlier](../../ROADMAP_HISTORY.md). Every box of its checklists that was still open was reconciled one by one: each is marked below with where it went, and the table that follows lists them all.

<!-- BEGIN GENERATED RECONCILE: tools/complete_game.py render from docs/complete-game.json; do not edit by hand -->
## The old checklists, reconciled on 28 November 2026

_Generated by tools/complete_game.py from docs/complete-game.json, AmiWind v0.0.72-dev10._

Every box of the checklists below that was still open on 28 November 2026, checked against the game parity tracker, the bug register and the changelogs: 21 had shipped (ticked below with the version), 41 are carried into the [road to a feature-complete game](../../ROADMAP.md#the-road-to-a-feature-complete-game), 48 into the roadmap's work outside the game features, and 2 were replaced by later decisions. Nothing was dropped.

| Box | Where it went |
| --- | --- |
| In progress: the conversation system complete against the original... | carried into the roadmap: Dialogue. The conversation's own tracker page lists every part and its proof. |
| The dialogue conditions read the live state of the game... | carried into the roadmap: Dialogue. The journal, globals and faction standing have been read live since v0.0.57. |
| In progress: the rest of the original dialogue window... | shipped in v0.0.62. The choices as rows to pick came with it; what is left of the conversation is in the Dialogue line. |
| In progress: joining and rising in factions... | carried into the roadmap: Factions and ranks. |
| The full trade window: buying and selling with prices... | carried into the roadmap: Barter. |
| Topic names in the journal quest entries become links too... | carried into the roadmap: Journal and quests. |
| Companions and escorted characters follow the player through doors... | carried into the roadmap: Followers and companions. |
| Levelling as in the original: skills rise with use... | carried into the roadmap: Levelling. |
| Morrowind's own mouse cursor from your game data in every window... | shipped in v0.0.59. |
| In progress: every item has its own model when dropped or placed... | carried into the roadmap: Placed objects. The items have been placed from the shared model table since v0.0.59. |
| In progress: each map can use more models than before... | shipped in v0.0.59. 512 models per map. |
| A test that every kind of item can be dropped from the inventory... | carried into the roadmap: Inventory. |
| A scripted check of the game's own scripts: taking the silver tray... | carried into the roadmap: Scripts that run whole. |
| In progress: every character voice line and every creature sound... | carried into the roadmap: Voices. |
| The area sounds of the invisible sound markers play as looping sounds... | carried into the roadmap: Area sounds. |
| The original crime system: theft, pickpocketing, attacks, killing... | carried into the roadmap: Crime and the law. |
| Player casting: ready a spell, pay its magicka, roll to succeed... | shipped in v0.0.61. What is left is in the Player casting line. |
| A spell-effect system: effects applied over their duration... | shipped in v0.0.61. 143 effects; what is left is in the Spell effects line. |
| Weapons and shields of every type in first and third person... | shipped in v0.0.61. With the debug weapon and gear menus; what is left is in the Weapons line. |
| First-person hands with the weapon in them for every weapon type... | carried into the roadmap: The player's body and gear. |
| Cliff racers that attack the player land their strikes... | carried into the roadmap: Creatures. |
| Characters and creatures placed by scripts through one shared spawn... | carried into the roadmap: Spawning by script. |
| An object spawner for scripts that place characters, creatures... | carried into the roadmap: Spawning by script. |
| Characters that live by their records: creatures on their own skeletons... | carried into the roadmap: Creatures. |
| Walk and run cycles for every moving character at low CPU cost... | carried into the roadmap: Animation. |
| Every character plays its full animation sequences... | carried into the roadmap: Animation. |
| Every guard that carries a torch in the original has it lit at night... | shipped in v0.0.69. Everyone whose own record carries a light holds it lit at night and puts it away by day, by the original's rule. |
| The arena minigame and the MiniWind playground merge into one arena mode... | carried into the roadmap's work outside the game features: AmiWind's extras: the arena, DemoWind and the other additions of our own. |
| Compiled scripts and compiled wander packages, built but off by default... | carried into the roadmap: Wander, idle and travel. |
| More of the game's scripts run as compact bytecode... | carried into the roadmap: Scripts that run whole. The scripts have run as bytecode since v0.0.54; 1,066 run whole now. |
| Saves that keep the whole game: moved or taken objects... | carried into the roadmap: Saved games. One change list has kept the world's changes since v0.0.59. |
| Saves are titled by default with the player's name... | carried into the roadmap: Saved games. |
| Import saves from the original game and OpenMW... | carried into the roadmap: Saved games. |
| The in-game map in the original style: explored areas shown as visited... | carried into the roadmap: The in-game map. |
| An index of every item you can pick up, from the game's records... | shipped in v0.0.59. |
| New defaults reach existing installs: the settings file records its version... | carried into the roadmap: Menus and options. |
| A Performance, Balanced or Quality preset in the options... | carried into the roadmap: Menus and options. |
| A screen-mode choice in Options > Video, PAL letterbox or NTSC... | carried into the roadmap: Menus and options. |
| Later: an Extras entry on the main menu, and a two-player arena... | carried into the roadmap's work outside the game features: AmiWind's extras: the arena, DemoWind and the other additions of our own. |
| Every tested build visits all 82 named places by teleport... | carried into the roadmap's work outside the game features: Releases, kits and deliveries. Every delivered build runs its journeys through the named places. |
| Lighter large interiors: Ald'ruhn Manor District built from tiles... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| The most expensive models go through the mesh optimizer... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| Fog distance 300 is the default since v0.0.57... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| Render cost on the Raspberry Pi 4: the town alone against the scene... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| A study of why DoomAttack runs so fast on the same machines... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| Trees with depth by distance: the real mesh near the player... | carried into the roadmap: Placed objects. |
| Gates, trapdoors, hatches, bar counter flaps and lids that move... | carried into the roadmap: Doors and load doors. The bar counter flaps and the trapped doors are also lines of the interactive things. |
| Weather by region from the region records: ash storms in the Ashlands... | carried into the roadmap: Weather. |
| The Ghostfence shimmers from the original's own animation... | carried into the roadmap: World effects. The curtain ripples since v0.0.47 and the pylons' glow came in v0.0.68-dev4. |
| DemoWind, a fullscreen browser of cheap effects with their cost... | carried into the roadmap's work outside the game features: AmiWind's extras: the arena, DemoWind and the other additions of our own. |
| Teleports to Suran, the Suran club and Ald'ruhn land on the street... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| The in-game warning shown in solid view mode is checked in game... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| QuakeC's share of the frame is measured, then only its hot functions... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| A per-version table of boot time, load times and the standard Halloween... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| The actor-library build stage uses all the cores it is allowed... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| The CHIM frame heap report becomes identical between a reused build... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| A whole-world build checks the machine's memory before it starts... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| The world-map tracker is fed by every build; the one remaining odd cell... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| Builder fixes: whole mesh-table keys, building under memory pressure... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| The build garbage collector ages its unit cache... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| The release kit validation runs its independent cases side by side... | carried into the roadmap's work outside the game features: Releases, kits and deliveries. |
| One GitHub check run per release: tag pushes no longer rerun... | carried into the roadmap's work outside the game features: Releases, kits and deliveries. |
| Stale topic pages are refreshed or moved to the history folder... | carried into the roadmap's work outside the game features: The documents. The docs index shows each page's last update and marks the pages due for a refresh. |
| The project status card lists every drive in use... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| Six bugs deferred out of v0.0.55 are each fixed or have their deferral... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| A tool that makes a Raspberry Pi boot stick with Amiberry... | shipped in v0.0.56. |
| Later: the builder builds both expansions, interiors and exteriors... | shipped in v0.0.68. Mournhold came in v0.0.67 and Solstheim in v0.0.68. |
| In progress: the release check also verifies two kinds of claim... | carried into the roadmap's work outside the game features: Releases, kits and deliveries. |
| A build from scratch of the release line, recorded with its result... | carried into the roadmap's work outside the game features: Releases, kits and deliveries. |
| A from-scratch build of each release line is made and recorded... | carried into the roadmap's work outside the game features: Releases, kits and deliveries. |
| Survey what the game data holds for each effect... | shipped in v0.0.66. The spells' look, first an experiment in v0.0.54, has been on by default since v0.0.66. |
| What AmiQuake already draws, cheaply, before anything new... | shipped in v0.0.66. The spells' look is drawn with Quake's own machinery. |
| The casting glow as a small animated sprite on each hand... | shipped in v0.0.66. |
| Bolts as animated sprites in flight, the hit and area bursts... | shipped in v0.0.66. |
| Shields and force fields as a see-through plane or shell... | shipped in v0.0.66. |
| Each one A/B'd against the original at the same pose before it is adopted... | carried into the roadmap: Player casting. The side-by-side check of each spell's look goes with the casting line. |
| Build Amiberry from its source in a Docker image... | carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi. |
| Boot the AmiWind hard disk image directly, with no Workbench needed... | shipped in v0.0.56. The Raspberry Pi image starts straight into Amiberry and AmiWind. |
| Measure with 2 MB Chip, 32 MB Fast, the CPU JIT and the FPU JIT on... | carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi. |
| The engine reads the CPU and FPU type at start-up... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| The CPU support library (`68040.library` or `68060.library`... | carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi. |
| If the CPU needs a library that is not there, the game says so... | carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi. |
| dbg orbit` (planned): an inspection camera that orbits... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| The stair gate only where something changed: each flight walked once... | replaced: Stair walks were stopped for the project; the stairs are checked by geometry on the collision data instead. |
| dbg flyingcam` (planned): a fly-over camera that spirals... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| Seabed cells (land records entirely under water) planned and converted... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. The seabed cells are still read as open sea (its register entry is open); the creatures of the rooms have been placed since v0.0.62-dev1. |
| Every Vivec interior in the build. Today 14 of 144 rooms are left out... | shipped in v0.0.68. Every room of the three masters is in the game. |
| Vivec himself in his palace: the demigod floats above the floor... | carried into the roadmap: Animation. |
| The city frame owns only the city's cells, on whole-cell borders... | carried into the roadmap: Placed objects. |
| The open Vivec entries of the bug register reviewed... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| Vivec's interior plants that cost frame time drawn as sprites... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| The batch import of the easy cells (maintainer, 16 October 2026)... | shipped in v0.0.43. Every outdoor cell of Vvardenfell joined CHIM. |
| The builder names the neighbour overlap (maintainer, 16 October 2026)... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| An automatic cause overview for every frame over the budget or tight... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| The remaining cells, by weight: a table generated from the tracker... | replaced: Every outdoor cell of Vvardenfell joined CHIM in v0.0.43, so no cell is left to list. |
| The inland lava group as ordinary region cells, with the lava stored once... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. The lava cells joined CHIM in v0.0.43; storing the lava surface once is left. |
| The electric pulse: a flickering light style... | carried into the roadmap: World effects. |
| Smoke plumes rising from the lava pools (maintainer, 16 October 2026... | carried into the roadmap: World effects. |
| Each effect A/B'd against the original at the same pose, headlamp off... | carried into the roadmap: World effects. |
| Builder: chim stage key only its own inputs; stair walks and units reused... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| Town frames own only the town's cells, on whole-cell borders... | carried into the roadmap: Placed objects. |
| Mesh optimizer threshold measured (50 to 400 faces)... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. |
| Interior map: each original interior cell, our maps and their format... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. The progress tracker lists every room of the three masters with its state. |
| Planar merge and the mesh optimizer for interiors... | carried into the roadmap's work outside the game features: Speed and memory on the Amiga. Every room is in the game as CHIM rooms or a room map of our own. |
| Inventory: the original posture per weapon type... | carried into the roadmap: Inventory. |
| Quest journal indices as a small table, with a... | shipped in v0.0.69. The debug console's quest command shows every stage of every quest and where it is set. |
| Toolkit: a settlement list from your own game files... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| Full rotation and scale in the CHIM placement record... | carried into the roadmap's work outside the game features: The builder, its caches and the gates. |
| Telvanni towns (Vos, Sadrith Mora) fit with per-mesh recipes... | shipped in v0.0.43. Every outdoor cell of Vvardenfell joined CHIM. |
| Whole-region CHIM for the lava regions; revisit Seyda Neen... | shipped in v0.0.43. The town optimizations are part of the speed work. |
| Tracker: inclusion by release with a percentage, label fixes... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
| Bug tracker: an "introduced in" commit for regressions... | carried into the roadmap's work outside the game features: The Toolkit and the project's tools. |
<!-- END GENERATED RECONCILE -->

## Notes of 15 October 2026, from the top of the roadmap

These notes stood at the top of the roadmap, above its log, from the v0.0.41-dev1 work on.

[CHIM-CELL-FEATURE-LIST-INCOMPLETE-38](../../bugs/CHIM-CELL-FEATURE-LIST-INCOMPLETE-38.md) — 15 October 2026, v0.0.41-dev1: full-build preparation rejected five explicitly selected ocean routing cells absent from the original CELL/LAND inventory, before legacy compilation. The source checklist now records additional ocean routing cells separately and allows their absence only before routing rows are appended. Final classification/stage verification still requires every row and CHIM routing flags; undeclared or unselected missing cells are rejected. All 98 targeted checks across five modules pass, including three new ocean checklist regressions. Exact production conversion, native ocean behavior, image/package and delivery checks remain pending; coverage states are unchanged.

[CHIM-FRAME-STATIC-SEAM-40](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1: whole-world metadata binding failed because tutorial barrel reference 172851 lacked its original CELL, while the original audit records [-2,-9]. A narrow source correction restores only that missing field before capture, rejecting nonempty wrong cells and every other identity/transform mismatch. Fifty focused Seyda/ownership checks pass, including three new semantic regressions. The preceding 4,247-test full-suite pass remains historical; the repaired world is pending. The prepared Linux source kit is held and undelivered. Native, image/package and playtest acceptance remain pending; coverage states are unchanged.

[CHIM-FRAME-STATIC-SEAM-40](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1 image integration follow-up: added Seyda dependency numbers and model digests are checked against the world-index-bound source manifest before source-carrier static parity includes them. Frames without supplements retain prior behavior. The focused ownership/apron module now passes 33 checks, including five new semantic regressions and missing/rebound-model rejection. The issue remains OPEN; exact world rebuild, held-boundary/native and image/package checks remain pending.

[CHIM-FRAME-STATIC-SEAM-40](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1: a source repair supplements only missing Seyda apron dependencies using the included original-cell owner's exact compiled mesh and textures, preserving original identity and unique ownership while translating frame-local origins. It targets rock reference 251397 and shell reference 461804; 32 focused ownership/apron checks pass. The rebuilt world and held boundary/native checks remain pending. Separately, independent normal interior/actor/UI conversion completed 2,451 files with unchanged source and inputs; it is not image, native or package acceptance. CHIM coverage states are unchanged. Earlier full-suite and world results remain bound to their preceding source; changed apron acceptance is pending.

[CHIM-FRAME-STATIC-SEAM-40](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41-dev1: exact source validation completed 4,242 tests (4,236 passed, three Windows-only skips and three Census expected failures), with zero failures/errors; the matching engine compiled. The completed 369-frame world passed structural/source, modeled heap, host zone-walk and scoped stair gates. Of 547 boundary comparisons, 544 measured agreement and three remain held (237, 241, 242). Of 36 sampled models, 22 have matching face counts and unique face correspondence; 14 differ in collision-only versus visual representation and require payload/sprite/native review. These measurements do not establish visual severity or universal equivalence. Native captures, independent interior conversion, image assembly/readback and package acceptance remain pending; coverage states are unchanged. Stair evidence retains 15,348 advisory findings despite zero blocking failures.

15 October 2026: active preparation now targets v0.0.41-dev1. The planned final release title is **v0.0.41: Collisions And Boundaries**. Earlier source snapshots, checks and findings retain their recorded version identities; they do not establish acceptance of this development candidate. Matching source validation, completed image assembly/readback, native checks, packaging and delivery remain separate gates. See the [current development candidate](../../releases/notes/RELEASE-v0.0.41-dev1.md).

[BUILD-INVENTORY-PALETTE-41](../../bugs/BUILD-INVENTORY-PALETTE-41.md) — 15 October 2026, v0.0.41 source candidate: image assembly prepares inventory before the sky palette pass, which rejected current AWIC icons and AWI2/AWST metadata as unknown images. The source repair validates each inventory format at its exact path, remaps only icon pixels and preserves metadata bytes. Scoped evidence contains 15 passing palette checks and 2 passing inventory-asset checks on matching unchanged source. Actual image assembly, native verification, packaging and shipment remain pending.

[CHIM-FRAME-STATIC-SEAM-40](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md) — 15 October 2026, v0.0.41 source candidate: the 941 world stopped at the unchanged ownership guard because ten explicitly deferred Seyda references reappeared through a named-town apron. The candidate applies the existing exact owner dispositions to named and regional neighbours alike. All ten original deferred IDs are verified and 38 focused checks pass. Fresh affected-world conversion and renewed boundary/memory checks remain pending; no coverage, native, package or maintainer acceptance is promoted.

[CHIM-MODEL-ARENA-RESERVE-41](../../bugs/CHIM-MODEL-ARENA-RESERVE-41.md) — 15 October 2026: exact allocation and predecessor-world checks remain separately recorded. The later 941 world stopped at its ownership guard because named aprons bypassed ten existing deferred-owner dispositions. The source-only disposition repair passes 38 focused checks; fresh world, boundary/model review and native/package acceptance remain pending.

[CHIM-RECIPE-APRON-SCOPE-41](../../bugs/CHIM-RECIPE-APRON-SCOPE-41.md) — 15 October 2026, v0.0.41 candidate: recipe repair converted all four affected frames with structural PASS. Three still failed the unchanged memory gate (peaks 6,957,632; 6,939,952; 6,644,768 bytes for (10,0), (10,1), (9,2)); (11,0) passed at 5,875,568 bytes. The separate placed-model reserve repair passes all four on identical world bytes. A complete successor world and recipe/model/sprite equivalence and native checks remain pending.

15 October 2026: exact-source validation completed 4,231 tests: 4,225 passed, three Windows-only skips and three tracked Census expected failures. The 71 focused tests and original-data readback across nine frame positions passed, consistently hiding 33 of 158 original references at stronghold state 6 while preserving unknown scripts. All 243 player resources are reusable after exact producer, input and file verification. Complete combined-world conversion, native comparison, packaging and shipment remain pending; coverage counts are unchanged.

## v0.0.70: title to come, in development, first snapshot 28 November 2026

The v0.0.70 line is open, with its own work list, and every snapshot keeps the confirmed behaviour working while the open
list is worked down. The first snapshot, [v0.0.70-dev1](../../releases/notes/RELEASE-v0.0.70-dev1.md), takes the small game
rules first. A Water Walking cast is turned down, with the game's own line, when its target is far below the surface or
cannot rise to it, as the original does. Walking into the wind of an ash storm, a blight storm or a blizzard is slower and
walking with it faster, for the player and every walking actor, outdoors only; the weathers' own sounds are a separate
open item. The journal's Topics open on the original's A to Z letter index. Before any carried issue is worked again, it is
checked against the fixes that already shipped, and the ones already fixed are closed with their evidence: on 28 November
2026 the walking residents, the talking mouths, the sneak toggle, the outdoor creatures, the opening's dock guard, the
prison ship's dishes, god mode across a map change and the Ghostgate gate switches were confirmed fixed in play on the
v0.0.69 build, while the opening guards' spears are proven in part and stay open. Next: the weathers' sounds, every weapon
use as in the original (the people's ranged weapons and the armed creatures first), the cliff racers' body above their
position, the tutorial box shown twice, the pier's census door, the Companion Share
entry, and then the rest of the open entries, the game rules first.

## v0.0.69: Fix The World After You Put It Together, released 28 November 2026

v0.0.69, "Fix The World After You Put It Together", is made from the ninth development snapshot and the snapshot's build and
caches ([release notes](../../releases/notes/RELEASE-v0.0.69.md); every change with links to the nine snapshots' notes). What it
brings: the people of the world holding the weapons, shields and lights of their own records and shooting the rounds they
carry; plants, items and the opening's rooms picked, aimed at, drawn and dropped as they should be; walking residents
without the snap back; voiced characters moving their mouths; the scripts' clock following the game's, so the night events
can start; the werewolf form's rules; a quest debugger; an open sea off Solstheim without an invisible wall; a world map
that shows a place as soon as any of its cells is explored; and a screen mode found on more graphics card setups. What
moved to the next version: the measured frame cost of the carried lights, every weapon use as in the original (stance,
attack types, reach, blocking, bows), fighters that weigh their weapons at every action, broken weapons put away, armed
creatures with a shield swinging their weapon, the rest of the werewolf form (the refusals, the view, the HUD and its
sounds), the small mushrooms under the original's window, and then the open entries of v0.0.68's list, the game rules
first: conversation with creatures and the Companion Share entry, Water Walking deep under the water, the walk in storms,
the ice wall of Penumbra, water ripples, the weathers' cloud pictures, the journal's letter index, the frame rate of
Mournhold's districts, and the builder's four items. The snapshots that follow below are kept as they were written.

The ninth snapshot, [v0.0.69-dev9](../../releases/notes/RELEASE-v0.0.69-dev9.md), gives the people of the world their lights and
their arrows. The people whose own record carries a light, 47 people records of the three game files and nobody else, hold
it lit at night and put it away by day by the original game's own rule (outdoors before 06:00 and after 20:00 in the weathers that allow lights, indoors in
dark rooms where sleeping is allowed, the shield first in a fight, out in water), each light drawn as its own model with
its flame; how many of them light their surroundings is a named budget, `dbg guardtorch budget N`, default 2 and at most
5, with its frame cost still to be measured. Bow, crossbow and thrown-weapon fighters shoot the rounds their records carry
and, out of rounds, weigh their weapons as the original: the bow is put away for their best melee weapon or their fists,
and a creature keeps its own attacks. Scripts that wait for an actor's travel or package to finish now get the answer, so
Fargoth's night walk goes on to his stump, with 35 other scripts that wait on a package. Next: measuring the carried
lights' frame cost, fighters that weigh their weapons at every action, broken weapons put away, armed creatures with a
shield swinging their weapon, every weapon use as in the original (stance, attack types, reach, blocking), the rest of the
werewolf form (the refusals, the view and the HUD), the small mushrooms under the original's window, and then the open
entries of v0.0.68's list, the game rules first.

The eighth snapshot, [v0.0.69-dev8](../../releases/notes/RELEASE-v0.0.69-dev8.md), draws what the world offered and did not
show, and lets the game's clock reach its scripts. Seyda Neen's 392 outdoor plants, 24 green muck ponds and 118 plant
containers are drawn, a plant picked outdoors disappears until it refills, and every full build counts the outdoor plants
that nothing draws. The scripts' time of day and date follow the game clock, so Fargoth's night walk to his stump, the
Bloodmoon werewolf nights and the other night events can start. The battle music starts in a fight again, an object
without a name shows its record id, creatures with a skeleton of their own keep their weapon and shield bones and use their
own moves, the werewolf form follows the game's rules for health, attributes, speed, witnesses and rest, and `dbg quest`
shows every stage of every quest with where it is set. Next: the rest of the werewolf form (the refusals, the view and
the HUD), people who carry a torch lighting it at night, ranged fighters with ammunition, armed creatures with a shield
swinging their weapon, every weapon use as in the original (stance, attack types, reach, blocking), the small mushrooms
under the original's window, and then the open entries of v0.0.68's list, the game rules first.

The seventh snapshot, [v0.0.69-dev7](../../releases/notes/RELEASE-v0.0.69-dev7.md), works on the world's items and on fighting.
Plants, mushrooms, egg sacks, kollops, spore pods and ore rocks are picked with one press and the pick sound, with the
original's container window as an option in the options (stashes keep their window); items without a name, such as the
Temple Sewers' burned-out torches, can be taken; plants have measured aim boxes; outdoor items are drawn once; and the
census office's table items are drawn whole. Each person holds the weapon and shield of its own record, 47 of the 58 armed
creature records do too, every armed person draws its weapon, and swings and shots last as long as the weapon's own
animation and land on the shown blow, with the weapon appearing at the draw while the legs keep walking. The open sea off
Solstheim has no invisible wall, the world's seams are checked by a gate test, the actor checks judge every placed actor,
and the script feature page is measured again. Next: plants shown picked outdoors and the small mushrooms under the
original's window, the weapons of the rieklings and the lich Barilzar (`lich_barilzar`), ranged fighters with ammunition and shots at other actors,
every weapon use as in the original (stance, attack types, reach, blocking), and then the open entries of v0.0.68's list,
the game rules first.

The sixth snapshot, [v0.0.69-dev6](../../releases/notes/RELEASE-v0.0.69-dev6.md), answers the faults of the latest play
report: the walking residents of Seyda Neen walk smoothly without snapping back, every armed person holds its weapon in
its hand through every attack, items can be dropped inside tombs, caves and houses and stay where they were dropped, the
census office's platter is a takeable item, voiced characters move their mouths with their voice lines, one press of the
sneak key keeps the player sneaking and the third-person body walks crouched at the right pace, and residents walk their
routes through the converted world's collision without getting stuck. The bug tracker also keeps every entry when
several writers file at once and links entries that are probably the same fault. Next: every character and creature
handling its weapons as in the original (draw, stance, attack types, speed, reach, blocking, bows and thrown weapons),
the bow in the left hand, and the opening's people using the same paths as the rest of the world.

The fifth snapshot, [v0.0.69-dev5](../../releases/notes/RELEASE-v0.0.69-dev5.md), names the place and its map file together
in the failed-load box.

The fourth snapshot, [v0.0.69-dev4](../../releases/notes/RELEASE-v0.0.69-dev4.md), takes the next small item: the box shown when
a load runs out of memory names the place instead of the map file.

The third snapshot, [v0.0.69-dev3](../../releases/notes/RELEASE-v0.0.69-dev3.md), starts on the Known lists, small items first:
a video a script plays to its end can no longer be skipped. Water Walking deep under the water comes next; its rule is
found.

The second snapshot, [v0.0.69-dev2](../../releases/notes/RELEASE-v0.0.69-dev2.md), makes the start more reliable with a graphics
card: the game checks the screen mode the card offers, searches the card's modes when that offer cannot be used, and
opens the normal AGA screen when the card has no usable mode. A log from an affected Picasso96 setup will confirm it.

The first snapshot, [v0.0.69-dev1](../../releases/notes/RELEASE-v0.0.69-dev1.md), carries the world map fix (a place
shows as soon as any of its own cells is explored; checked in play) and the written result of building the v0.0.68
release again from nothing, which came out identical and showed two things to improve: the expansion stages use under half
of their cores and the actor library is limited by memory. Those two are planned for the next snapshots. The line goes on
with what v0.0.68 moved on, listed below; no dates are promised.

## v0.0.68: Solstheim Is Here, released 24 November 2026

v0.0.68, "Solstheim Is Here", is made from the twelfth development snapshot and the snapshots' builds and caches
([release notes](../../releases/notes/RELEASE-v0.0.68.md); every change with links to the twelve snapshots' notes). What it
brings: all 153 of Solstheim's cells built, land and sea, with the Mortrag Glacier; the quest and underwater entrances
used in play; the werewolves drawn and fighting as in the original; scripted objects that answer the use key and move as
their scripts say; fights that no longer stutter; the menus, the map and the talk window as the original's; and a builder
whose cache ages and whose plan fits a 32 GB machine. Every room of the three game files is in the game, and one open sea
joins Vvardenfell and Solstheim as in the original, with the world map spanning it. Water Walking holds the player on the
water, and a load that runs out of memory frees the game's caches and tries once more before a box takes the player
back to where he came in; both were seen in play.

**What comes next, moved to v0.0.69 and later:** playing Tribunal's and Bloodmoon's quests through from start to finish,
every creature checked against its original record, every lever and valve listed, the progress summary's converted
cells, conversation with the creatures that have lines and the Companion Share entry, each weather's own cloud picture and the
slowed walk in storms, the werewolf's remaining rules (silver weapons, its own sounds), the frame rate of Mournhold's
districts, the trees' method for Solstheim's forests and the region draw distance once the frame rate is measured on real
hardware, and the open builder entries (the reuse keys read by lookup, the build volume's cleanup). No dates are promised.

The twelve development snapshots, newest first, as they were written: the twelfth snapshot, [v0.0.68-dev12](../../releases/notes/RELEASE-v0.0.68-dev12.md), is out. What dev12 carries (checked by tests and the
gates of their commits; the talk window and persuasion also seen in play): **the talk window laid out as the original's**,
with the disposition bar and its number on top, only the services the speaker offers in the original's order, a divider,
the topics and Goodbye at the bottom, and the speaker's name on the title bar; **persuasion seen working**; for the
builder, **a build cache that ages**: unit cache entries and pool keys no build used or wrote within 14 days and no kept
run needs expire, and the collector walks the runs on all its worker processes; and **the main page written again** as a
short summary checked against the bug tracker. Still open: the Companion Share entry, conversation with the creatures that
have lines, the skip rule of a script's videos, and the reuse keys read by lookup that record no use. The eleventh
snapshot, [v0.0.68-dev11](../../releases/notes/RELEASE-v0.0.68-dev11.md), is out. What dev11 carries (checked by tests and the
gates of their commits; the fight's frame times, the werewolf character's missing offer to talk and the glacier's weathers
also seen in play): **fights that no longer stutter when blows land** (the fighters' spell lists are kept from the start of
the fight and its sounds load with the area; with six fighters the worst fight frame went from 219 ms to 50 ms; a voice
line's first read is still left); **a character in werewolf form that can no longer be talked to**, as in the original;
**rows in the dialogue and voice tables for the 46 creatures that have lines** (talking to them is not done yet);
and **Solstheim's weather with its own look**: a blizzard is a storm blowing north, and each weather has its own fog
distance and cloud speed (clear weather unchanged; the falling effect for ash and blight storms is a switch, off by
default). Still open: each weather's own cloud picture, the walk slowed in storms, and the chamber behind the broken ice
wall; for the builder, the build volume's cleanup keeps the runs a finished build request named for good. The tenth snapshot,
[v0.0.68-dev10](../../releases/notes/RELEASE-v0.0.68-dev10.md), is out. What dev10 carries (checked by tests and the gates of
their commits; the werewolves' fight, the player's werewolf size and the ice wall's breaking also seen in play on the
emulator): **the characters a script turns into werewolves drawn as werewolves**, holding nothing, a dead one staying a
werewolf corpse; **a werewolf fighting with its claws only**, and every werewolf drawn at its race's size; **a script's
animation group on a placed object leaving it in its end pose** (the Halls of Penumbra's ice wall breaks, the Sotha Sil
lever doors open, the Bamz-Amschend cave-ins fall); and, for the builder, a completeness plan that counts the cells inside
the towns' frames and a public progress tracker written again from the dev9 build. Still open: the broken ice wall cannot
be passed, the use key offers to talk to a werewolf, and silver weapons' extra damage, the werewolf's own sounds and the
readier attack on a werewolf are left. The ninth snapshot, [v0.0.68-dev9](../../releases/notes/RELEASE-v0.0.68-dev9.md), is out.
What dev9 carries (checked by tests and the gates of their
commits; the entrances, the ice wall's question and the player's werewolf form also seen in play on the emulator):
**all 153 of Solstheim's cells built** (the last two open-sea cells); **the quest and underwater entrances of Solstheim
usable** (a placement that an expansion's script switches off is hidden, among them the ice covers at Stahlman's Gorge and
the Caves of Fjalding and the rock at Glenschul's Tomb, and 840 placements of Mournhold; a door under the crosshair takes the
use key from a creature around the player; a player put into water stays at that depth); **named objects whose script
answers on use take the use key** (1,712 placed activators, the Halls of Penumbra's ice wall among them, which still
plays no breaking animation); **the player in werewolf form drawn as the werewolf** (the people a script turns into
werewolves not yet); **a script's ForceGreeting opening the conversation** as the original does; and, for the builder, a
release check that refuses a release with a missing cell, room or load door, and a door check that judges by what play
showed. The eighth snapshot, [v0.0.68-dev8](../../releases/notes/RELEASE-v0.0.68-dev8.md), is out. What dev8 carries (checked by tests and the gates of
their commits, not yet in play): **the windows of a running game in the game's own colours** after a start from the main
menu by a console command, and **Escape in play opening the in-game menu**, which now has the original's rows, its
questions before a game in progress is lost, and a Paused caption that can be switched off; **map version 2 as the
default map screen**, the original's map in the menus' framed style (the map before it stays behind `dbg maptype 1`);
**containers and bodies whose script takes their use give it to the script**; **fights started by scripts for sixteen
actors** instead of four (a StartCombat past the sixteenth is still not taken up later); **a draw distance by region**,
with the option Fog distance auto on by default and Solstheim's longer distance a trial until the frame rate is
measured on real hardware; two debug camera moves for video; and Solstheim's rally-game trees and a see-through fix for
outdoor models, both behind switches that are off until the pictures are seen and the maintainer chooses the trees'
method. The seventh snapshot, [v0.0.68-dev7](../../releases/notes/RELEASE-v0.0.68-dev7.md), is out. What dev7 carries: **a cool ice and snow ramp in the scene
palette** (16 little-used warm colours replaced; the ice no longer turns brown-grey; the glacier's cells stay out of the
build while the ways to fit its ice are compared), **the census back room answers the use
key again after a visit to the courtyard** (seen in play: the opening journey passed 50 of 50 checks on the dev6 image with
the engine change), a debug free flight that no longer throws the player back to where it began when switched off inside a
solid, and a builder's check of the opening that comes down the ship's plank to the dock guard and walks to the crab meat
along the table's edge. Two more caches that tell a new map only by its model's slot are the next finding to mend. The sixth
snapshot, [v0.0.68-dev6](../../releases/notes/RELEASE-v0.0.68-dev6.md), is out. What dev6 carries (checked by tests and the gates of their
commits, not yet in play): **the scripts of Mournhold's five districts run on their frames** (the courtyard's living and
dead trees, the districts' ambient sounds, the Plaza's fabricant attacks, the turning signs, the city gates and Azura's
statue outside the Temple; 366 scripted objects on the dev5 build's data, none left unattached), which moves the script
tracker to 1,062 of the original's 1,074 scripts running; **a load door that a script has switched off is no longer
taken** by the use key, the prompt or the map's door markers (the Skaal village's houses before and after the attack, the
Raven Rock colony's stage doors); and a Solstheim test image's image step waits for its test world. The districts' frame
rate with the new scripts is still to be measured. The fifth snapshot,
[v0.0.68-dev5](../../releases/notes/RELEASE-v0.0.68-dev5.md), is out. What dev5 carries (checked by tests and the
gates of their branches, not yet in play): people knocked out in water drown at once and a drowning person makes the
drowning sound; and the builder's door check walks the lands with a store of their own, Solstheim and Mournhold's
districts, with the 13 entrances it cannot reach listed. The glacier's brown-grey ice is a known fault with a fix under
test that is not in dev5. The fourth snapshot, [v0.0.68-dev4](../../releases/notes/RELEASE-v0.0.68-dev4.md), is out. What dev4 carries (checked by tests and the gates of
its branches, not yet in play): **the game's invisible walls as solid boxes a script can switch** (the five lids over
Mournhold's districts, the wall at exterior cell 15,5 and the falling mage's platform, beside the opening's own boxes);
**the Ghostfence's glow and the curtain's own scrolling layers**, each behind a switch that is off until its frame cost
is measured; more of the original's console commands (the interpreter's own opcodes, the cell commands, and a row for
every function of the script language: 502 commands, 428 run through the script interpreter); and builder work for
Solstheim's glacier, whose ice is being compared by named sets of mesh methods (the glacier is not in the build yet),
and for the image's disk plan, which now counts the expansions' stores. The third snapshot,
[v0.0.68-dev3](../../releases/notes/RELEASE-v0.0.68-dev3.md), is out. What dev3 carries: **Solstheim's first cells in the
build**, work in progress: 135 of the island's 144 open terrain cells (110 land, 25 sea floor) as a world of their own,
reached only by the debug teleport to their frames and not yet seen in play; no door, travel or place name leads there,
the sea frames around the coast, the people, creatures and containers outdoors are still to come, and the glacier and its
eight neighbouring cells wait for their collision to be reworked. Also in dev3: the original's console commands for
spells, items and topics, `GetEffect` for all 143 magic effects, an unlimited list of outdoor pieces taken or disabled,
the hide rows of every outdoor piece a script switches off (190 objects that scripts switch are still not in the built
world at all), and builder work for Solstheim's collision and the keys of the outdoor world stage. The second snapshot,
[v0.0.68-dev2](../../releases/notes/RELEASE-v0.0.68-dev2.md), is not Solstheim. What dev2 carries: the hands
mended after the v0.0.67 playtest (a light and a one-handed weapon held together, third-person fists with the original's
animations, readied magic through doors, the item box's Enter); the moving water of Old Mournhold's two levers and the
drowning of people under water, both seen working in play; more of the original's console commands (weather,
werewolf, scripts, sounds, placing); the region table that made weather scripts change the wrong region; the region
converter for Solstheim's open terrain, which is converted but not in the game yet; the build's memory plan; and the
outer-hull measure of reduced models. The first snapshot,
[v0.0.68-dev1](../../releases/notes/RELEASE-v0.0.68-dev1.md), carried the opening rooms counted as ready, the plain block of a
stopped build and the playthroughs' waits by condition. The work of this line was Tribunal's Mournhold scripts and
Bloodmoon's Solstheim; what is left moved to v0.0.69 (above).

Planned in this line, besides the plan below:

- **Every creature as its original record.** Moved to v0.0.69 and later (CREATURE-RECORDS-PARITY-AUDIT-68): every
  creature of the game carries the level, health, attributes, attacks, soul, diseases and items of its original record,
  checked field by field with a count for each, and the netch roam where the original places them.
- **Every lever, valve, button and crank listed.** Moved to v0.0.69 and later (ACTIVATORS-AUDIT-ALL-LANDS-68): each one
  the player can use is listed with what it does and whether it works in the game, land by land, and each one that does
  nothing is tracked as a fault.
- **The progress summary shows converted cells.** Moved to v0.0.69 and later (TOOLKIT-SOL-CONVERTED-COUNT-68): for every
  land, the cells already converted but not yet in a built image, with each cell's state, next to the cells that are
  ready in the game.
- **The werewolf drawn without gaps.** Done in v0.0.68 (dev9, dev10, seen in play for six races): a player who becomes a
  werewolf is drawn as the werewolf (WEREWOLF-BODY-63).

- **A build that fits a 32 GB machine, and continues after a stop.** A plan from the measured stage peaks in the build's
  first minute, stages that do not fit side by side run one after another, every reduction written as a warning in the
  log, the work of the long stages stored as it finishes so a stop does not redo hours, and the CHIM world stage's main
  process split; the build guide and the README state the memory a build needs (BUILD-TESTER-32GB-OOM-67). The advice
  after a stop is in dev1; the plan from the measured peaks, the resident stores and the catalogue cache are in dev2.
- **The debug arena's custom play mode.** A choose-your-opponent list of every creature and person of the game (search,
  sort by name or level) with a stats box to confirm, one or several opponents with their aggression on, and your own
  level, stats, skills and gear set on a console-font screen, started from the arena's title screen
  (DBG-ARENA-PICKER-62).
- **The debug teleport says when it sets the player down in water** with no dry floor at that point, such as a flooded
  room or a dive-only passage (DBG-TP-WATER-ARRIVAL-WARNING-68).
- **Early studies in their own folder.** Studies and plans of earlier development eras move into the history folder,
  each marked as historical, so the main docs describe the game and the builder as they are now
  (DOCS-EARLY-STUDIES-ARCHIVED-68).

## v0.0.67: Tribunal Introduced, released 19 November 2026

v0.0.67, "Tribunal Introduced", is made from the third development snapshot, from its builds and caches
([release notes](../../releases/notes/RELEASE-v0.0.67.md); every change with links to the three snapshots' notes: the
[changelog](../../CHANGELOG.md#v0067-tribunal-introduced-19-november-2026)). What already works, of the plan below: Tribunal's
additions to Vvardenfell are in the build and Mournhold can be reached from Ebonheart in the dialogue window used by hand
and walked from the Reception Area through the palace door and the gate to Plaza Brindisi Dorom, with the way back by
Effe-Tei, shown in the emulator on the v0.0.67-dev3 image (step 2, begun); Mournhold's five districts are a build module of their own with their things and people
(step 4, begun; the districts' open entries are in the bug tracker); the expansions' scripts of placed objects are bound
(step 5, begun); Solstheim's and Mournhold's collision rows and the Toolkit's room and cell views are in (steps 3 and 7,
begun). It also mended the three critical faults found in play on v0.0.66 (the stop on a loading screen in busy places,
the missing autosaves, the missing wild creatures), gave every race its own first-person hands, the inventory's
actions, the confirmed look book, creatures and spell effects as in the original, and a builder that fails fast and
reuses earlier builds by default.

**What comes next, moved to v0.0.68 and later:** Mournhold's quests and the rest of its play (the Dark Brotherhood's attack in sleep, seen on the release image at level 40 and still being tested at other levels, the journal, a save and load there, the districts' frame rate and open
entries), Solstheim built like the island, the expansions' remaining scripts and dialogue, the save with their counts,
the playtests of every chain, the Heart Chamber's collapse and the end of the main quest, the shores' saw-tooth steps,
and the builder's open entries (the under-used image and room batch stages, the town stages' resident bake cost, the
journey's door aim). The order of record is the plan under "Next version" below; no dates are promised. The line
v0.0.67 held, in order:

1. **Tribunal and Bloodmoon in the game**, by the plan under "Next version" below: the files checked; every change the
   expansions make to Vvardenfell working end to end (the boat at Khuul, Louis Beauchamp in Ald'ruhn, Asciene Rane in
   Ebonheart, the Dark Brotherhood); Solstheim built like the island; Mournhold's districts as one exterior of their own;
   their scripts and dialogue; the save; the Toolkit's views; and playtests.
2. **A builder that fails fast and says why.** Its own live numbers from the first second (phase, cores in use against the
   planned ones, time since the last progress, stage time against its history), the image stage's own checks at the start
   of a build, and a strict reuse check that does not count a bake's older cached units as work to redo.
3. **The build times recorded again.** Every build records its stage times in the performance database, and build
   estimates come from it.
4. **The bug register's sweep.** The findings and closing steps of the v0.0.66 release are recorded, and the seven
   long-open entries deferred to this version are taken up (the under-used player view and the actor library's missing
   unit cache in the builder, the journey's door aim, the stall after a long frame in test sessions, the residents that
   stand at doors, the buttons and levers, and the missing outdoor actors).

**Acceptance of each expansion, in four steps, each on a measured run (a journey, a memory record) and the next not
started before it:** reach (the player can get there: the way, the load, no crash, the memory fits at 32 MB), play (one
quest is played from start to end, with its journal, rewards and world changes right), continue (a save, a restart and a
load in the middle of it, and carry on), and broaden (the rest of the expansion's quests and places, one at a time, each
through the same journey).

## v0.0.66: Forward It Is, released 16 November 2026

v0.0.66, "Forward It Is", is made from the twelfth development snapshot and the changes after it
([release notes](../../releases/notes/RELEASE-v0.0.66.md); every change with links to the twelve snapshots' notes: the
[changelog](../../CHANGELOG.md#v0066-forward-it-is-16-november-2026)). What it did of the plan below: the builder reads
Tribunal and Bloodmoon with the base game by default, with the expansions' files checked before any stage, every table
reading their data and every key following the selected layers (steps 1 and the table census); the rooms of Mournhold
and Solstheim are converted and in the image; the script engine is sized from the game's counts with both expansions
(step 5, in source, to be confirmed in a session); and the save holds every change without fixed limits (step 6's
groundwork). In play it brings characters that cast spells, shoot bows and move at their own speeds, the dead that stay
dead with the original's body clearing, the explored map with a local map and markers, and an opening that holds its
controls and doors as the original does.

**Moved to v0.0.67 and later:** the expansions' finished content (Solstheim built like the island, Mournhold's five
districts as one exterior, the way there and back, their scripts, dialogue and journal in play, the Toolkit's views of
both and the playtests: steps 2 to 8 below), the Heart Chamber's collapse and the end of the main quest, the open
spell-casting stance's remaining checks in play, the shores' saw-tooth steps, and the builder entries the maintainer
deferred to v0.0.67 (the under-used image and room batch stages, the unit keys that re-key on settings they never
read, the memory leases, the gate smoke's remote control). Their entries are in the [bug tracker](../../BUGS.md).

## v0.0.65: Reintroducing Vvardenfell

v0.0.65, "Reintroducing Vvardenfell" (titled "Reintroduction" in dev1 and rc1), is a fix release made from v0.0.64,
released on 12 November 2026 ([release notes](../../releases/notes/RELEASE-v0.0.65.md)). The previous version had a fault in
the game's scripting of the start area that kept the opening from working properly (the dock guard, the race choice, the
census office, Sellus Gravius' papers). v0.0.65 fixes it, and the opening now follows the original Morrowind more
exactly: the original game's own scripts run the opening, with AmiWind's own rules kept on top. It also mends the torch,
the fists, readying magic and the census office's fights. Everything else is v0.0.64 unchanged. The release follows the
snapshot [dev1](../../releases/notes/RELEASE-v0.0.65-dev1.md) and the candidates
[rc1](../../releases/notes/RELEASE-v0.0.65-rc1.md), [rc2](../../releases/notes/RELEASE-v0.0.65-rc2.md),
[v0.0.65-rc3](../../releases/notes/RELEASE-v0.0.65-rc3.md) (the opening's dialogue windows and Sellus Gravius' papers) and
[v0.0.65-rc4](../../releases/notes/RELEASE-v0.0.65-rc4.md) (the opening's fights, the tutorial boxes once, no hidden door by the
census office). The opening was played in the emulator on the candidates' images, and by the maintainer on the
Raspberry Pi 4B through the census office to Seyda Neen. The work on the expansions moves to
v0.0.66, and in it the census office becomes a room built like every other interior.

## Next version: the two expansion worlds

The next line, after v0.0.69, carries the expansions on to their finished content and takes up what v0.0.69 moved on; no dates
are promised. The plan below was begun in v0.0.66 and carried on in v0.0.67, v0.0.68 and v0.0.69 (see their sections above), and the v0.0.66 snapshots are kept under it as they were written. The measured speed figures of the v0.0.66 line and what is still to
be measured, among it the frame rate on the Raspberry Pi 4B, are on the
[v0.0.66 performance page](../../performance/V0.0.66-PERFORMANCE.md).

**Every table reads the expansions (done in v0.0.66).** With Tribunal and/or Bloodmoon selected (both are selected by
default), every table the builder makes from the game data reads the expansions' data too, and a check lists any table
that still reads the base game alone ([expansion tables](../../EXPANSION_TABLES.md)). With the base game alone the tables stay
as they are.

**The plan for Bloodmoon and Tribunal, in order** (the [expansions page](../../EXPANSIONS.md) has the detail and the
chains from person to place):

1. **The files checked.** The selected expansions' files are required and compared with known SHA-256 values before any
   stage (done in dev3), and every stage reads the selected archives (done in dev2).
2. **Every change the expansions make to Vvardenfell, working end to end.** The changes are listed from the game files
   and checked in the build: the people and objects placed in the base game's cells, the changed records, the new dialogue
   topics and the scripts. For each one the speaker is placed, the dialogue line can be reached, its script runs and the
   destination is present. This covers the boat at Khuul to Fort Frostmoth and the Khuul topic, Louis Beauchamp outside
   the Mages Guild in Ald'ruhn and The Patchwork Airship, Asciene Rane in Ebonheart and the way to Mournhold and back,
   the Mazed Band, and the Dark Brotherhood's attacks while resting. The list is being made.
3. **Solstheim built like the island:** the next island of the one outdoor grid, through the same conversion and
   reduction methods as Vvardenfell, with Raven Rock's stages measured, the sea between the islands, and its rooms as
   ordinary rooms.
4. **Mournhold's five districts as one exterior of their own** with the universal sky, the region's weather and the sun,
   joined by their doors; set aside in dev2. Its rooms are ordinary interiors. A playtest of the trip there and back
   follows.
5. **The expansions' scripts and dialogue,** the journal and the topics. The limit of 256 script instances and the store
   of script variables are widened in source in v0.0.66-dev12, sized from the game's counts, to be confirmed in a
   session (`EXPANSION-SCRIPT-LIMITS-66`).
6. **The save with the expansions' counts** (about 13,800 placed actors and about 3,300 scripted references with
   variables).
7. **The Toolkit's Solstheim and Mournhold views,** with the completion map and the heatmap.
8. **Playtests:** every chain from person to place in game, the Mournhold transfer, Raven Rock's stages and a walk across Solstheim.

Alongside, every item the game places in the world (weapons, armor, books, ingredients, keys and the rest, loose in the
wild and in rooms) is counted from the game files and checked in the build.

**Twelfth snapshot, 16 November 2026:** [v0.0.66-dev12](../../releases/notes/RELEASE-v0.0.66-dev12.md), the snapshot the
v0.0.66 release is made from, carries dev11. **The game changes:** the script engine is sized for the whole game with both expansions, from the
counts in the three game files (791 attached instances, 1,475 local values, 5,478 parked objects and 12,811 parked
values, about 83 KB more resident memory), so a map with more than 256 scripted objects runs every one
(`EXPANSION-SCRIPT-LIMITS-66`; the first step of bringing Tribunal and Bloodmoon in, fixed in source and covered by
tests, to be confirmed in a session), and a fighter's spell costs its magicka again (`NPC-CAST-MAGICKA-NOT-PAID-66`).
**The builder** writes every image partition in one pass and takes an unchanged partition from a cache
(`BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66`; the boot partition 16.8 s instead of 115.5 s on the dev11 inputs, to be
confirmed on this snapshot's build). **Confirmed in play on dev11:** residents keep off doors and the opening journey
passed 42 of 42 checks (`WANDER-DOOR-RULE-66`), and Dagoth Ur's shield followed the Heart's strike count
(`MWSCRIPT-MEMBER-READS-ID-AS-SCRIPT-66`). **The load stall in test sessions:** 8 valid runs with 2 stops as sessions
run today against 8 runs with none with the emulator's deterministic option; the comparison continues. **Still open in
dev12:** that comparison, the chamber's collapse (`ENDGAME-CHAMBER-COLLAPSE-63`), one of three scripted deaths missing
(`MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66`), the packet overflow in Vivec (`NET-VIVEC-ENTITY-PACKET-OVERFLOW-66`), the
performance guard's partition-write basis (`PERF-GUARD-BASIS-BY-COUNT-66`) and one script engine limit (`MWVM-PLACE-COPIES-FOUR-66`), 4 live copies per
scripted Place row in one map.

**Eleventh snapshot, 16 November 2026:** [v0.0.66-dev11](../../releases/notes/RELEASE-v0.0.66-dev11.md) is in development
and carries dev10. **The game changes:** residents that wander keep off doors as in the original
(`WANDER-DOOR-RULE-66`), and a script's read or write of another object's local variable and a script's `SetHealth 0`
work as in the original (`MWSCRIPT-MEMBER-READS-ID-AS-SCRIPT-66`, `MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66`), fixed in source
and covered by tests, to be confirmed in play. **The builder** runs its reuse check once per snapshot
(`BUILD-CHECK-ONE-CORE-66`), fixed in source, to be confirmed by this snapshot's build. **Testing tools:** `chim actors summon` by reference for the opening
journey's step 7, the stall examination naming the stuck request's file, emulator options in session scripts, and a
test session for the end of the main quest, whose first run loaded the Heart Chamber in play at 32 MB and whose second
destroyed the Heart of Lorkhan with Sunder and Keening and ran the end script from the entrance. **The load stall
in test sessions** has its cause found in the emulator's source and shown in a test session (an interrupt request lost
in the drive that serves the remote-console folder; players have no such drive), and the way out, an emulator option, is
being measured. **Still open in dev11:** that measurement, the chamber's collapse (`ENDGAME-CHAMBER-COLLAPSE-63`), the
packet overflow in Vivec (`NET-VIVEC-ENTITY-PACKET-OVERFLOW-66`), the door arrival and the wander rule until they are
seen in play (`DOOR-ARRIVAL-INSIDE-ACTOR-66`, `WANDER-DOOR-RULE-66`) and the image partitions written slower since dev2
(`BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66`).

**Tenth snapshot, 15 November 2026:** [v0.0.66-dev10](../../releases/notes/RELEASE-v0.0.66-dev10.md) is in development and
carries dev9; the game is the same as dev9 apart from the version and one test-only setting (`aw_remote_log`, the remote
console's log of the test sessions). **Testing tools:** the stall examination reads the game's own disk request, every
handler's wait and the game's own clock and can no longer leave the emulator paused; a repeat test session of the load
stall stopped once, after 19 good loads, in play and not in a map load, reading as inside the remote console's log write
on its folder (the cause is not proven; being measured with the log on and off). **Seen on the dev9 image:** the opening
journey passed 41 of 42 checks; step 7's fighter was chosen as the nearest resident, Fargoth (`fargoth`), who fights
unarmed (`JOURNEY-STEP7-FIGHTER-NEAREST-66`). **Still
open in dev10:** the load stall in test sessions, the door arrival until it is seen in play
(`DOOR-ARRIVAL-INSIDE-ACTOR-66`), the packet overflow in Vivec (`NET-VIVEC-ENTITY-PACKET-OVERFLOW-66`), wanderers that do
not keep away from doors (`WANDER-DOOR-RULE-66`), the reuse check on one core (`BUILD-CHECK-ONE-CORE-66`) and the image
partitions written slower once (`BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66`).

**Ninth snapshot, 15 November 2026:** [v0.0.66-dev9](../../releases/notes/RELEASE-v0.0.66-dev9.md) is in development and
carries dev8. **The game changes:** the player no longer ends inside an actor at a door's or a teleport's arrival point
(`DOOR-ARRIVAL-INSIDE-ACTOR-66`), fixed in source and covered by tests, to be confirmed by this snapshot's opening
journey. **Testing tools:** the stall examination reads the running game correctly, and the journey's door aim refuses a
door whose use goes to an actor. **Corrected:** the journey's stops at the census street door on the dev4, dev6 and dev8
images were not the load hang; only the stop in the dev7 delivery's area hops matches it. **Still open in dev9:** the
load hang (one real sighting, cause not found), the door arrival until the journey shows it, wanderers that do not keep
away from doors (`WANDER-DOOR-RULE-66`), the packet overflow in Vivec (`NET-VIVEC-ENTITY-PACKET-OVERFLOW-66`) and the
reuse check on one core (`BUILD-CHECK-ONE-CORE-66`).

**Eighth snapshot, 15 November 2026:** [v0.0.66-dev8](../../releases/notes/RELEASE-v0.0.66-dev8.md) is in development and
carries dev7; the game is the same as dev7 apart from the version. **Fixed in source, to be confirmed:** the builder's
reuse check plans the same commands as the build (`BUILD-REUSE-STOP-COUNTS-STORED-GROUP-64` stays open until this
snapshot's own check runs without the world scenery and flora allowances; seen fixed in the dev8 unit check), and the
check's whole output is kept beside
its result. **Added:** the studies of [a PiStorm Amiga 500](../../PISTORM_RTG_STUDY.md) and of
[the THEA1200](../../THEA1200_STUDY.md), feasibility notes with nothing run on that hardware. **Seen on the dev7 image:** the
opening journey passed all nine steps (42 of 42 checks). **Still open in dev8:** the reuse check's stop until that check
has run, a load that can stop in the emulator, and the player arriving inside the guard at the census office's street
door (`DOOR-ARRIVAL-INSIDE-ACTOR-66`; no crime is involved, see the ninth snapshot).

**Seventh snapshot, 15 November 2026:** [v0.0.66-dev7](../../releases/notes/RELEASE-v0.0.66-dev7.md) is in development and
carries dev6; the game is the same as dev6 and dev5 apart from the version. **Seen in play on the dev6 image:** the use
key takes the crab meat from the census office's silver plate, not the plate. **Measured on the dev6 image:** the sound
stage of a map load, 59 ms at Seyda Neen, 118 and 147 ms at Balmora and 147 and 165 ms at Vivec, below the dev1 figures at Seyda Neen and Vivec, at Balmora one load below and one just above
its dev1 figure, all three far below dev2's,
and the 72 to 73 KiB of Fast RAM the disk buffers cost. **Still open in dev7:** the reuse check's stop on the world
scenery and flora stages (BUILD-REUSE-STOP-COUNTS-STORED-GROUP-64), a load that can stop in the emulator, and the later
steps of the test journey of the opening, which did not run past that stop.

**Sixth snapshot, 15 November 2026:** [v0.0.66-dev6](../../releases/notes/RELEASE-v0.0.66-dev6.md) is in development and
carries dev5; the game is the same as dev5 apart from the version. **Done in dev6** (checked by tests): the build's reuse
check counts the regions a world scenery or flora stage converts; the play journey aims from where the player stands,
checks the crab meat on the census office's silver plate, and brings the fighter of its fight step to the player.
**Seen in play on the dev5 image:** the opening holds fighting and magic until the release papers.
**Still open in dev6:** the reuse check's own stop on the world scenery and flora stages (this snapshot's check still
stopped both; BUILD-REUSE-STOP-COUNTS-STORED-GROUP-64), the load times on the new disk buffers are not measured yet,
the crab meat's check has not run in play, and a load that can stop in the emulator.

**Fifth snapshot, 15 November 2026:** [v0.0.66-dev5](../../releases/notes/RELEASE-v0.0.66-dev5.md) is in development and
carries dev4. **Done in dev5** (checked by tests, not yet in play): the opening's scripts keep fighting and magic switched
off from the prison ship until the release papers, as in the original, and the ready-magic key follows them; of two items
lying one on the other, the use key goes to the one the view meets first, so the crab meat on the census back room's
plate is taken and not the plate under it; and the image step lays out the disk's folder chains and buffers so that area
loads read their sounds quickly again. **Seen in play on the dev4 image:** the census captain's two doors open every
time. **Still open in dev5:** a load that can stop in the emulator (twice in the dev4 journey on foot), a stuck arrival
in the census courtyard seen once, and the console's count of an item no script names.

**Fourth snapshot, 15 November 2026:** [v0.0.66-dev4](../../releases/notes/RELEASE-v0.0.66-dev4.md) is in development and
carries dev3. **Done in dev4** (checked by tests, not yet in play): a scripted object takes the player's use only while
its script reads it, as in the original, so the census captain's two doors, which opened only once, open every time; the
play journey walks the opening on foot as a player plays it, through the census office to the release and on, and stops
at the first wrong turn; and, in the dev3 build already, a teleport typed during a load runs on arrival and the image
step's actor check reads the room stage's empty rooms. **Still open in dev4:** fighting switched on before the release
papers, the crab meat's use going to the plate under it, a stuck arrival in the census courtyard seen once, the console's
count of an item no script names, and the slower sound loading on area changes since dev2 (a fix in the image step's
layout).

**Third snapshot, 14 November 2026:** [v0.0.66-dev3](../../releases/notes/RELEASE-v0.0.66-dev3.md) is in development and carries
dev2. **Done in dev3** (checked by tests, not yet in play): the save without the fixed limits that could refuse it or drop
state (the actors' rows on the world change list, the explored map in a section of its own, script values saved by name
and an item's with it, two copies of one item kept apart, made spells, items, potions, soul gems, crime marks and revealed
places growing with the game, saves all or nothing with the failed part named, and a save asked for inside a script step
written when it ends); the selected expansions' files required and checked by size and SHA-256 before any stage; every
table reading the expansions' data; the seven expansion rooms the room stage refused built or listed; the builder's new
work first, its stall alert and failure page; `dbg tp` by category and to people and creatures by name. **Still open in
dev3:** the save's round trip in the emulator with its times on the Amiga presets, a sparser record for each changed
actor, the flora slot count with the expansions, and a player model for Bloodmoon's werewolf form.

**Second snapshot, 13 November 2026:** [v0.0.66-dev2](../../releases/notes/RELEASE-v0.0.66-dev2.md) is in development and carries
dev1. The data of Tribunal and Bloodmoon is part of the build by default, and the build's cache keys know which
expansions are selected, so switching them rebuilds only what they change; the cells and rooms of Mournhold and
Solstheim are not played yet. **Done in dev2** (checked by tests, not yet in play): the unit caches keyed by what each
unit reads and an early check of the image step's file formats; an explored-land map, a local map and an interior room
plan, named places on hover, up to 256 named markers with a Markers menu, a hot marker and a compass, names for
signposts and named objects; people and creatures that cast the spells they know, with the cast look on by default;
fighters that move at their own speeds, the load in fatigue, bows and crossbows held and shot, the audit of every
actor's record and creatures baked on the skeletal method, Dagoth Ur's own animations, the Heart of Lorkhan staying in
place, the original's murder bounty; the dead staying dead across area changes and saves, bodies cleared as in the
original, the essential message, saves refused when part of the state fails to go in; outdoor containers that can be
pointed at, a lighter prison ship hold, the outdoor creatures of the town cells, the inventory page arrows, the script
timers and `SetDelete` as in the original, a play journey that checks the opening after every build, each fighter's
weapon chosen by its own skills, outdoor bodies kept until the original's delay, and the builder's check of every actor
against the original. **Still open in dev2:** the crime audit and potions as a fighter's best action, the stop in an
ancestral tomb, and the Heart chamber's collapse animation.

**First snapshot, 12 November 2026:** [v0.0.66-dev1](../../releases/notes/RELEASE-v0.0.66-dev1.md) is in development, built on
the v0.0.65 release with all of its fixes to the opening. It has the
builder's reader that merges the base game file with the Tribunal and Bloodmoon files, stage keys that follow the selected
expansion layers with a check of the expansion files, the expansions' cells and rooms in the base lists (Solstheim's
finished cells, Mournhold's rooms as their own batches), archives read in load order, layer stores in the image, the Heart of Lorkhan as a room resident, the row of active-effect
icons, and groundwork for the Heart chamber's collapse (a track reader the game does not use yet). The expansions' cells
and rooms are being brought in through the same builder and stages as Vvardenfell; no expansion area is built in this
snapshot, and the dev1 build itself has not been made yet.

- **Tribunal (Mournhold) and Bloodmoon (Solstheim) built in by default** where the player owns them
  ([the expansions page](../../EXPANSIONS.md) says what is in and what is planned). The builder warns
  when their files are not found and has a switch to build the base game only. The builder already reports what it
  finds of each, chooses the expansion layers (`--dlc`, `--no-dlc`) and counts both from the game files
  ([census](../../performance/EXPANSIONS-CENSUS-v0.0.64.md)).
- **The tree method Solstheim's forests need:** a dense forest view draws about six times the faces of a median
  Vvardenfell view; the star-shaped spruces and tree crowns of v0.0.64 are test-build methods that are measured but not
  settled (their crowns pop in and out and a flight over them has single-frame hitches).
- **Their scripting:** the 433 scripts of Mournhold and Solstheim that wait for those worlds (27 of them also lack a
  function), so that the scripts of all three game files run, and the scripted world events of the two worlds.
- **The Heart Chamber on the full image,** and the end of the main quest: the heart placed in the room and the chamber's
  collapse animated.
- **The spell-casting hands and every animation mode of a character:** readied magic shows the open hands of the
  original and casts with them (v0.0.65 raises the fists of hand-to-hand), and every character has all of the original's
  animation modes.
- **The remaining partial systems** of the [game systems table](../../GAME_FEATURES.md) (7 of 49 done, 39 partial, 3 missing),
  among them pickpocketing and owned locks, locks on doors, enchanting at an altar and spellmaking in play, per-area data
  tables, outdoor items that can be picked up, dropped lights with their flame, the werewolf's body, and the in-game
  check of the pieces listed under "Known in this build" in the [v0.0.64 release notes](../../releases/notes/RELEASE-v0.0.64.md).
- **The shorelines:** the saw-tooth steps at shores and pond edges need a world rebuild.
- **The builder and the image:** a build that measures the lighter room collision on an image, every stage on all cores,
  and a smaller image.

## Later: automated playthroughs, 15 November 2026

Test sessions that play quest lines by themselves in the emulator, run faster than real time in the emulator's fast
mode. The game runs on the emulated Amiga's own clock, so a fast run is the same game, only sooner. What it would take:

- **Session steps that wait for what happens in the game** (an area loaded, a quest stage reached), with a time limit,
  instead of fixed waits. This also makes the existing test journeys quicker and less brittle.
- **Console commands that give a test what it needs,** each answering in one line: a quest's journal stage, talking to a
  character on a topic, walking on foot to a marker, waiting game hours. They come on top of the commands that exist
  (the teleport, journal, item and position commands).
- **Quest sessions,** starting with the opening and the first main quest steps, with their results kept as a list of
  quests known to be completable.
- **The fast mode is for playing through only:** frame rate, timing, sound and music are still checked at real speed.
- **The speed-up is measured on one journey first,** before anything is promised. Not scheduled.

## v0.0.64: Gone Beyond The Gate, released 11 November 2026

v0.0.64, "Gone Beyond The Gate", shipped with its final version number after five development snapshots
([release notes](../../releases/notes/RELEASE-v0.0.64.md)); it prepares the road to the two expansion worlds and mends what the
checks of v0.0.63 found. **Done in v0.0.64:** game spells, powers and enchantments take effect again; spell and trap
damage meets resistances and weaknesses; scrolls cast from the Magic window; trapped doors and containers spring their
trap; the console activates the Ghostgate's switches by id; lava kills; god mode survives map changes; the journal
follows a quest's endings, the stats page lists the factions and the console takes the original journal and faction
commands; lighter approximate collision in every room, fog in large rooms and see-through cobwebs, moss and leaves by
default; the builder's expansion switch with the base world's keys independent of the expansion files, the CHIM stage
keyed by what reaches the world, a Raspberry Pi 4B drive image, and a load trace for the stall on the trip from Seyda
Neen to Balmora; the Toolkit's three map panes and the [CHIM progress tracker](../../chim/PROGRESS_TRACKER.md) written newest
first. **Not in v0.0.64:** the Mournhold and Solstheim worlds (Solstheim exists as test builds), the Heart Chamber's check
on the full image and its animated end, locks on doors; these moved to "Next version" above. The release's changes were
checked by tests; a few were seen on test builds, none yet on its image.

**The snapshots of v0.0.64:**

**First snapshot, 10 November 2026:** [v0.0.64-dev1](../../releases/notes/RELEASE-v0.0.64-dev1.md) has the builder's
expansion switch (`--dlc`, `--no-dlc`), per-stage game-input keys so the base world does not depend on which expansion
files are present, master-list cell and room readers, the expansions' own room id ranges and store units, and the
[census of Tribunal and Bloodmoon](../../performance/EXPANSIONS-CENSUS-v0.0.64.md). No expansion area is built yet; the console
also reaches world objects that are not characters, and scripts cast spells on other characters.

**Second snapshot, 10 November 2026:** [v0.0.64-dev2](../../releases/notes/RELEASE-v0.0.64-dev2.md) makes trapped doors and
containers spring their trap on the player (the first part of the scripted world events, which moved to the next version), adds the switchable load
trace and the memory line per load for the Seyda Neen to Balmora load stall, gives the Toolkit's CHIM Progress Tracker a
view for each expansion, and measures the first Solstheim frame as a test build: the memory fits at 32 MB Fast RAM, and
the trees, which are most of the drawn faces, need the cheaper method before Solstheim ships (the meshes the frame first
stopped on are fixed). Traps on a failed lock pick, trap sounds and the expansions' traps are still to do.

**Third snapshot, 10 November 2026:** [v0.0.64-dev3](../../releases/notes/RELEASE-v0.0.64-dev3.md) carries dev1 and dev2 (neither
was published on its own, so it is the first v0.0.64 snapshot on GitHub). It makes the game's spells, powers and
enchantments take effect again (the actor table read 32 of 39 sections of the compiled scripts file), lets the console
activate the Ghostgate's switches and other objects no script names, stands in lava and kills, keeps god mode across map
changes, sorts a quest's state in the journal by its endings, and shows the expulsion message of a faction. The renderer
gained a see-through face pass for cobwebs and hanging growths, off by default in that snapshot.
For Solstheim, a test-only star-shaped copy of the spruces brings a forest view from 45,964 faces at the median to 6,096;
that tree method still needs a measurement on a full build before it is the default. The Toolkit's tracker has a pane
for each map.

**Fourth snapshot, 10 November 2026:** [v0.0.64-dev4](../../releases/notes/RELEASE-v0.0.64-dev4.md) carries dev1 to dev3. It
draws cobwebs, hanging moss and leaves with their see-through parts instead of solid rectangles, now on by default
(`aw_seethrough_material` 0/1/2), weighs spell and trap damage against the target's resistances and weaknesses, lists the
player's factions on the stats page, no longer skips a quest's ending entry, and gives back the area cache before a room
load grows. It lays the groundwork for Solstheim's map rows and HUD region names; Solstheim is not playable yet. The
builder keys the flora units narrower and ranks models by collision bytes; the Toolkit's pages follow the build's version
and reload themselves, and its 3D Map Inspector opens CHIM rooms with collision views. The Heart Chamber's load at 32 MB
and its animated end, and the tree methods (test-only), are still to do.

**Fifth snapshot, 11 November 2026:** [v0.0.64-dev5](../../releases/notes/RELEASE-v0.0.64-dev5.md) (not pushed on its own; its work
went into the v0.0.64 release) carried the work of the night after dev4. Hollow models in every room use approximate standing bevels by default and large
models' standing hulls are routed, which takes the rooms' collision to about 46 % of before by the builder's estimate
([collision meshes](../../COLLISION_MESHES.md)); large rooms such as the Heart Chamber fade into fog, with their own fog
settings in Options > Video and on the console; the console takes the original journal and faction commands and scrolls
are cast from the Magic window; the builder keys the world by what reaches it and makes a Raspberry Pi 4B drive image;
the Toolkit and the [CHIM progress tracker](../../chim/PROGRESS_TRACKER.md) follow the newest build. The Heart Chamber on the
full image, the measured collision on an image, and the tree methods are still to check.

## v0.0.63: Every Script Of Vvardenfell, released 9 November 2026

v0.0.63, "Every Script Of Vvardenfell", shipped with its final version number after five development snapshots
([release notes](../../releases/notes/RELEASE-v0.0.63.md)): [dev1](../../releases/notes/RELEASE-v0.0.63-dev1.md),
[dev2](../../releases/notes/RELEASE-v0.0.63-dev2.md), [dev3](../../releases/notes/RELEASE-v0.0.63-dev3.md) (not published on its own;
it came to the main line with dev4), [dev4](../../releases/notes/RELEASE-v0.0.63-dev4.md) and
[dev5](../../releases/notes/RELEASE-v0.0.63-dev5.md).

**Done in v0.0.63:**

- **The base game's scripting:** 605 of the 1,074 scripts the original game uses run and 9 more are carried by AmiWind's own code (133 scripts that nothing in the original names are listed apart), so every
  script of Vvardenfell that has something to do runs; 460 of the original's 504 script functions are carried out; the
  original game's console commands. The scripts of Mournhold and Solstheim wait for those worlds.
- **The game systems table:** 49 systems with their state, proof and the work that carries the rest (7 done, 39
  partial, 3 missing; [game features](../../GAME_FEATURES.md)).
- **Combat, creatures and the player:** creatures that walk, run and attack wherever they are met; characters that fight
  each other; the original's chance to hit; breath and drowning under water; god mode against every damage; health that
  never stands above its maximum.
- **The text box of a spoken line** drawn at once, leaving the stats visible; the opening closer to the original; fire
  pits and scripted turning objects; `dbg tp` into any room.
- **The builder and the image:** every finished unit kept the moment it comes back, the plan of a build shown before any
  stage runs, world stages keyed on their own inputs only, actor models sharing their repeated shapes.

**Shipped, with its in-game check still to do:** the pieces listed under "Not yet seen in game" in the release notes.

**The snapshots of v0.0.63:**

**In dev5:**

- **The text box of a spoken line** is drawn at once, without the rising animation, and blackens nothing outside the
  box, so the stats under the view stay visible; this box type is the default, the old rising strip stays a choice in
  Options.
- **The builder** states for Tribunal and Bloodmoon whether their files were found and what of each it uses and what
  still waits.
- **The game's scripts:** unchanged, 605 of 1,207 run; the README gives the breakdown of all 1,207.

**In dev4:**

- **The game's scripts:** 27 more functions carried out (460 of 504), the console's own commands callable from scripts;
  605 of 1,207 scripts run, as in dev3; the 28 that lack a function belong to the add-on worlds.
- **The builder:** worker pools start queued units between two results; the world key counts only what the model
  file's loaders reach, so a change to the actor model reader no longer rebuilds the world; the dialogue and voice
  tables and the actor ground check come from the unit cache.

**In dev3:**

- **Creatures walk, run and attack again** wherever they are met: the engine's animation tables no longer fill up over a
  session, and the arena's fighters move and show their shields.
- **The game's scripts:** 66 more functions carried out (433 of 504): the magic effect family, the game hour, the moons,
  placed position and angle, the view switches, jumping, the readied spell, the armour type, faction reactions, the soul
  gems and the level-up window; five console toggles mapped; 605 of 1,207 scripts run, as in dev2.
- **The builder** reuses every earlier run at once and shows its plan for each stage before any stage runs.
- **The image:** a read-only size report, and actor skin tiles as an experimental method that is off by default.

**In dev2:**

- **Fights between characters:** a script sets two characters against each other; allies and guards join, and
  followers side with the player, moving by one follow behaviour.
- **The opening closer to the original:** the ship guard's steps, the captain's hint, cloudy weather, the dock guard's
  own post and the prison ship's blocker.
- **The original game's console commands** on any reference (`dbg help mw`).
- **The game's scripts:** 605 of 1,207 run (599 in dev1) and 8 more are carried by the game's own code.
- **Fire pits burn; scripted turning objects** are kept in saved games.
- **The builder:** every NPC, creature, arena fighter and room resident fit kept as its own unit, read back at once;
  the player's view baked in one flow; the risky stages first; world stages keyed only on the engine values they read.

**In dev1:**

- **The builder keeps every finished unit** (world units, player body parts, first-person parts) the moment it comes
  back, with a `[done/total]` line per unit.
- **The image starts to shrink:** actor models share their repeated texture coordinates and triangles (78.4 MB less on
  the v0.0.62 payload). The character models baked whole for every appearance are next.
- **The game's scripts:** 599 of 1,207 run (588 in v0.0.62): TurnMoonRed, HasItemEquipped, ForceRun, ExplodeSpell,
  GetAttacked, GetSpellEffects, the werewolf functions, GetPCTraveling, SetScale and the Water Breathing functions.
- **Breath and drowning under water, and god mode against every damage.**
- **Creatures** stand on the ground and attack on sight; a fight left through a load door resumes on return.
- **Combat:** the best-attack option in Options, the original's hit chance with the active effects, and its hit cone.
- **Drops on uneven room floors;** the blight cloud at Dagoth Ur no longer drawn as a solid shape.

**Moved to v0.0.64:** see "v0.0.64: Gone Beyond The Gate, released 11 November 2026" and "Next version" above.

## v0.0.62: released 8 November 2026

v0.0.62, "Stick To The Script", shipped as what was to be its third development snapshot, with its final version
number ([release notes](../../releases/notes/RELEASE-v0.0.62.md); snapshots [dev1](../../releases/notes/RELEASE-v0.0.62-dev1.md) and
[dev2](../../releases/notes/RELEASE-v0.0.62-dev2.md), which was not delivered and whose work ships in v0.0.62).

**Done in v0.0.62:**

- **Alchemy** as in the original: the alchemy window, potions drunk, ingredients eaten (dev1).
- **The creatures placed in rooms:** 228 creature records built, 527 of 904 room placements; the creature and flora
  census; pickable tree fungi (dev1).
- **The game's scripts:** 588 of 1,207 run (479 in dev1); the new-game scripts, the falling mage, falls, PositionCell,
  followers and the Place functions; the census office runs its own scripts; items carried or kept in containers and
  characters from levelled lists run theirs.
- **The crime system, except pickpocketing and owned locks:** assault, murder and trespass seen by guards, arrest, fine,
  resisting arrest and jail, with pursuers and marks saved.
- **Dialogue:** choices as rows to pick, links that stay clickable, scroll bars, persuasion, fights that an answer sets.
- **A failed room load recovers, and a New Game resets the game state.**
- **Characters reduced with measured and locked seams;** summoned creatures; a double-click in the inventory; debug
  commands for gold, the carrying limit, the level and the stats.

**Shipped, with its in-game check still to do:** the pieces listed under "Not yet seen in game" in the release notes.

**Moved on from v0.0.62:** the rest of the game's scripts and the script functions listed there shipped in v0.0.63
(605 of 1,207 run, 9 more carried). Still open after v0.0.63, and moved to v0.0.64: pickpocketing and picking owned
locks; enchanting at an altar and spellmaking in play; per-area data tables for containers, doors, items, activators and
creatures; outdoor items that can be picked up; dropped lights with their flame; the Constant Effect items of other
characters; summoned creatures that fight for the player.

## v0.0.61: released 6 November 2026

v0.0.61, "Keep Your Lantern Lit", shipped as its third development snapshot with its final version number
([release notes](../../releases/notes/RELEASE-v0.0.61.md); snapshots [dev1](../../releases/notes/RELEASE-v0.0.61-dev1.md),
[dev2](../../releases/notes/RELEASE-v0.0.61-dev2.md) and [dev3](../../releases/notes/RELEASE-v0.0.61-dev3.md)). It was cut there on
purpose so that one update does not carry too much: the rest of the list moves, openly, to v0.0.62.

**Done in v0.0.61:**

- **Casting and the spell-effect system:** ready a spell, pay its magicka, roll to succeed, deliver Self, Touch and
  Target effects; 143 effects applied over time to any actor and kept in saves (dev2, dev3).
- **Enchanted items and the class starting spells:** Cast When Strikes, Cast When Used and Constant Effect items work
  for the player (dev3).
- **Weapons and shields of every type** in their stances, first-person bow, crossbow and thrown stances, two styles of
  weapon sway, creatures that resist normal weapons, god mode, and cliff racers that land their strikes (dev2).
- **Every person and creature carries the full stats of its record,** in one place (dev2).
- **The inventory has no fixed number of kinds;** carry weight and burden limit it, and it opens fast with hundreds of
  kinds (dev2, dev3).
- **Carriable lights take their flame and light with them,** and held candles, candlesticks and lanterns are drawn and
  lit as themselves (dev2, dev3).
- **Theft seen by a witness is reported** with the bounty, the witnesses' lines and attacks (dev3).
- **Dialogue and loot windows:** item notices, messages on top, picked answers as the player's line, keys, and a loot
  window with room, wrapped names and the item's properties (dev3).
- **First-person arms in their own view,** the armour rating, swimming in the worn clothes, trees that reach the ground
  on slopes, and a faster game: 28.9, 32.2 and 39.6 fps in the standard emulator benchmark over the three snapshots (dev3).
- **The in-game recorder, slice 1:** record, replay and checkpoints (dev3).

**Shipped, with its in-game check still to do:** the pieces listed under "Not yet seen in game" in the release notes
(held lights against the original, the first-person bow and crossbow stances, a weapon that casts on strike used by a
non-player character, the shore wall pose, a swimmer in a worn robe, resting after damage).

**Known problems in v0.0.61:** a dropped light gets no flame; a Shield effect does not soften blows; an ended Fortify
effect counts as damage; a theft seen by several witnesses holds one frame for about 0.6 s; the baked light of a room
stays when a light in it is taken; Seyda Neen's carriable lanterns are missing from the open world; the first frame in
Seyda Neen takes about a second; the resident bake of the Vivec town costs about three and a half times the CPU it used
to; the trip from Seyda Neen to Balmora sometimes stalls on the loading screen in the emulator; some rooms still load in
after you arrive.

**What moved from v0.0.61 to v0.0.62** (what v0.0.62 did with each is in the section above):

- The in-game check of the third snapshot and the fixes it brings.
- The original crime system: theft, pickpocketing, attacks, killing and trespass seen by witnesses raise a bounty, and
  guards arrest, fine or jail.
- Alchemy as in the original: combine ingredients with your apparatus to make potions, and eat ingredients for their
  first effect.
- Enchanting as in the original: put a trapped soul into an item to give it a spell effect, by yourself or at an
  enchanter.
- Spellmaking as in the original: make your own spells at a spellmaker from the effects you know.
- Containers, doors, items, activators and creatures take their data from small tables per cell and per interior,
  loaded with the area, so nothing is searched on disk during play.
- New approach being tried: all game data in small chunks per cell and interior, loaded with the area, kept in memory
  as far as memory allows.
- Items lying outdoors can be picked up and stay taken, as in the original.
- The build reports the size of every lookup table the game reads while playing and refuses tables that grow past
  their limits, so loading stays quick on the Amiga.
- A carriable light that is dropped or put down again burns and lights the place where it lies.
- Characters other than the player get the effects of the Constant Effect items they wear.

**In v0.0.62-dev1** ([release notes](../../releases/notes/RELEASE-v0.0.62-dev1.md), 7 November 2026): alchemy; the creatures
placed in rooms (228 creature records built, 527 of 904 room placements); the new-game scripts and the falling mage with
falls, fall damage and Slowfall; PositionCell, AIFollowCell, AIEscort and the Place functions; pickable tree fungi; the
creature and flora census; the MWScript tracker at 479 of 1,207 scripts running; the in-game check of v0.0.61 and its
fixes. Still to do from the list above: the crime system, enchanting, spellmaking, the per-area tables, outdoor items,
dropped lights and the Constant Effect items of other characters.

**In v0.0.62-dev2** ([release notes](../../releases/notes/RELEASE-v0.0.62-dev2.md), 7 November 2026, not delivered; its work
ships in v0.0.62): a failed room load recovers and a New Game resets the game state; the census office runs the game's
own scripts; guards arrest for assault, murder and trespass, with the fine and jail; dialogue links and persuasion;
summoned creatures.

The longer list that stood for v0.0.61 before this cut, with the status of each item at the time, follows under
v0.0.60.

## v0.0.60: released 4 November 2026

v0.0.60, "Work With What You've Got", shipped as its fourth development snapshot with its final version number
([release notes](../../releases/notes/RELEASE-v0.0.60.md)). It is a smaller release: the fixes of its snapshots, looting, the
per-area tables for the residents, and a tracker of the base game. The release notes of each snapshot are
[dev1](../../releases/notes/RELEASE-v0.0.60-dev1.md), [dev2](../../releases/notes/RELEASE-v0.0.60-dev2.md),
[dev3](../../releases/notes/RELEASE-v0.0.60-dev3.md) and [dev4](../../releases/notes/RELEASE-v0.0.60-dev4.md).

**Done in v0.0.60 (dev1 to dev4):**

- **Containers whose contents come from levelled item lists show their items,** rolled by the original rules and kept
  across saves (dev2, checked in game).
- **Bodies of dead NPCs and creatures can be looted** through the container strip, kept across saves (dev3, checked in
  game).
- **Compiled game scripts are rebuilt whenever the script compiler changes;** the image step refuses compiled scripts
  made by another compiler, so beds and the two rank raises work again (dev2).
- **Residents drawn from parts get their appearance from small tables per cell and per interior,** loaded with the
  area, instead of one table for the whole island (dev4; the old files stay behind a switch).
- **One tracker for the whole base game:** every system with its state, its reference and its proof, and the share of
  the game done ([game features](../../GAME_FEATURES.md): 48 systems, 10 done, 29 partial, 9 missing) (dev4).

**Shipped, with its check still to do:**

- **The walking residents' data per area.** The walking residents read their data from small tables kept in memory per
  area instead of searching files while you walk (dev1 to dev4; the frame times are not yet measured).
- **`dbg kill`,** a test command that kills the person or creature picked with a red crosshair, and the game's message
  when an essential character dies (dev4; checked by tests, in-game check pending).
- Release-build tooling: earlier warnings for size growth and output names, a faster reuse check, and safe disk image
  copies (dev1 and dev2).

**Known problems in v0.0.60:** the first frame in Seyda Neen still takes about a second and the walking residents'
steps can cost 200 to 800 ms on some frames; the trip from Seyda Neen to Balmora sometimes stalls on the loading screen
in the emulator; some rooms still load in after you arrive; the resident bake of the Vivec town costs about three and
a half times the CPU it used to.

**The v0.0.61 list as planned after v0.0.60** (what shipped is in the v0.0.61 section above; the items still open
moved to v0.0.62): the combat block, the larger data and dialogue items, the v0.0.59 items whose in-game checks were
still pending, and the builder and release tooling work:

- Combat and magic:
  - Weapons and shields of every type in first and third person, a debug weapon menu and gear menu, and a tester mode
    giving every weapon, all kept in the save. In progress: in v0.0.61-dev2; the first-person ranged stances and
    thicker blades are checked on that image.
  - First-person hands with the weapon in them for every weapon type; 4 of 103 animation groups exist today. In
    progress: bow, crossbow and thrown stances are in v0.0.61-dev2.
  - Cliff racers that attack the player land their strikes and are drawn at the right size; then fish in the water and
    the kill-and-return behaviour. In progress: the strikes land in the open world (v0.0.61-dev2); the drawn size, the
    fish and the pack test are next.
  - Player casting: ready a spell, pay its magicka, roll to succeed and deliver Self, Touch or Target effects, with
    the casting animation and HUD. In progress: casting works and is in v0.0.61-dev2; the starting spells of race,
    birth sign and class and items that cast (Cast When Strikes, Cast When Used, Constant Effect) are in
    v0.0.61-dev3; the casting gesture and the Constant Effect items of non-player characters are next.
  - A spell-effect system: effects applied over their duration to actors and kept in saves, with the script calls that
    wait for it. In progress: in v0.0.61-dev2; the active effects now survive a load (v0.0.61-dev3); resistances from
    abilities, reflection and the movement effects are next.
  - Ghosts and other creatures that resist ordinary weapons take no harm from them, as in the original; silver and
    magical weapons still work. In progress: in v0.0.61-dev2, checked on that image.
  - Every person and creature, and the player, carries the full stats of its record, kept in one place that every
    game system reads ([actor stats](../../ACTOR_STATS.md)). In progress: in v0.0.61-dev2; the stat window, levelling, rest
    and combat sheets move onto it next.
  - Alchemy, enchanting and spellmaking work as in the original (next; spellmaking's service exists since v0.0.58).
  - The original crime system: theft, pickpocketing, attacks, killing and trespass seen by witnesses raise a bounty,
    and guards arrest, fine or jail. In progress: a theft seen by a witness is reported with the bounty, the witnesses'
    lines and attacks (v0.0.61-dev3); guards who arrest, pickpocketing, trespass, assault and murder are next.
  - The in-game check of `dbg kill`, a test command that kills the person or creature picked with a red crosshair.
- Data and dialogue:
  - Characters in the world drawn from the same body and clothing parts as the player, so they can change what they
    wear, and the image needs far less space for them.
  - Containers, doors, items, activators and creatures take their data from small tables per cell and per interior,
    loaded with the area, so nothing is searched on disk during play.
  - Each resident's possible dialogue prepared in advance and loaded with the area, so opening a conversation reads
    nothing from disk.
  - Dialogue texts use the same compact macro table as books and the journal; action keys show the bound key.
  - The conversation system complete against the original and OpenMW 0.51, with a tracker page listing each part, its
    state and its proof, and a release check that refuses unfinished rows.
  - New approach being tried: all game data in small chunks per cell and interior, loaded with the area, kept in
    memory as far as memory allows.
  - Measuring the walking residents' per-area tables in game.
- Checks and work carried over from v0.0.59:
  - Containers such as baskets, crates, barrels and chests open, and a strip at the bottom of the screen lists their
    items to take or put back.
  - Resting and waiting work as in the original game: resting heals and lets you level up, waiting only passes the
    time, and neither works with enemies near.
  - What you change in the world stays: items taken or moved, NPC disposition, topics learned, journal and script
    state, across cells and saves.
  - Scripts, lamps, weather and the camera find the right place in the game world on every map, the streamed towns
    included.
  - Every item placed in the original game appears in its place, drawn from one shared model table, and can be aimed at
    and taken.
  - What the player wears and wields shows in first person and on the third-person body, changing as the equipment
    changes.
  - An index of every item you can pick up, from the game's records: cell, position, item and owner (work item
    ITEMS-INDEX-57).
  - A test that every kind of item can be dropped from the inventory indoors and outdoors, lands in front of the
    player, can be picked up again and stays where it was dropped across a save.
  - A scripted check of the game's own scripts: taking the silver tray in the Census and Excise Office behaves as in
    the original.
  - Levelling as in the original: skills rise with use, and resting brings the level-up box with its picture and text,
    where three markers pick the attributes to raise, each with its multiplier.
  - Every character voice line and every creature sound mapped into the world and heard in game, with combat sounds on
    by default and a tracker page showing each kind and its proof.
- Found while playing v0.0.61-dev1, being fixed:
  - After character creation the inventory opens and the character is dressed at the same moments as in the original,
    also after leaving the Census and Excise Office.
  - Picking up a lit candle or lamp takes its flame and its light with it (TAKEN-LIGHT-FLAME-STAYS-60). In progress:
    in v0.0.61-dev2; the flames of the town lights are tied to them in v0.0.61-dev3, checked on that image; the baked
    light of a room stays when a light in it is taken, and Seyda Neen's carriable lanterns are missing from the open
    world. Next: a dropped light burns and lights the place where it lies.
  - A held candle, candlestick or lantern is drawn as itself and lights by its own record radius, as the original.
    In progress: in v0.0.61-dev3; the lantern's place in the hand, its light colour and its burn time are next.
  - Dialogue and loot windows: item notices, messages on top of the window, picked answers shown as the player's line,
    the arrow, Tab and Enter keys, and a loot window with room, wrapped names and the item's properties. In progress: in
    v0.0.61-dev3, checked on that image.
  - Opening a container or a body while carrying hundreds of kinds of item no longer holds the game for seconds; a
    creature that starts a fight while walking its route fights with its own frames; walking residents no longer fall
    into the stuck-movement retry. In progress: in v0.0.61-dev3, checked on that image.
  - Clothes show at once in the inventory preview, the pit axe can be taken, the Census Office is a no-rest cell, the
    burden bar numbers are legible, the armour rating is shown, the first-person arms and sleeves show in their own
    view, swimming keeps the worn clothes and tree trunks reach the ground on slopes. In progress: in v0.0.61-dev3,
    checked on that image.
  - The inventory works as in the original: no limit on the number of kinds of item, only carry weight, with the burden
    shown and movement stopped when over it. In progress: in v0.0.61-dev2, checked on that image.
  - A blank sheet of paper is taken instead of read; traders refuse service only under the original's conditions;
    tombs and caves have the creatures of their levelled lists. In progress: in v0.0.61-dev2, checked on that image.
  - The ground along the Balmora canal no longer dips below the original terrain, without adding to the number of
    triangles the game draws (a few ground points added; in progress).
  - Inside ancestral tombs the tomb ambience plays instead of the exploration music; battle music still starts when an
    enemy attacks.
  - The death music plays only when the player dies, never as exploration or battle music.
  - The first-person weapon sway is kept, with a switch to turn it off for still hands: a debug command, a saved
    setting and an Options menu row (also useful if the sway costs too much on slower machines).
- Builder and release tooling:
  - Release-build tooling: earlier warnings for size growth and output names, a faster reuse check, and safe disk image
    copies.
  - Each method is measured once when it works and the result is kept in [docs/performance](../../performance/) per build,
    so later comparisons reuse it instead of measuring again.
  - When a build stage needs most of the memory for its worker pool, the builder runs it on its own first so it can use
    every core; the builder may use more of the build machine's memory, so more of its stages run on every core.
  - The release check also verifies two kinds of claim in the release notes: the mention of a build from scratch, and
    any claim of full core use against the build measurements.
  - The resident bake of the Vivec town in the builder costs about three and a half times the CPU it used to; the
    cause is being found and fixed.
  - Test sessions in the emulator sometimes stopped while loading Seyda Neen; the cause is being found and fixed. The
    suspected causes (a lost disk-completion signal inside the emulator, the remote-console folder) and the plan to test
    them are on the [bug page](../../bugs/CHIM-SEYDA-BALMORA-LOAD-HANG-43.md); the same route is also run on the Raspberry
    Pi 4B.
  - A [gameplay recorder](../../GAME_RECORDER.md) for testing: armed from the console, Ctrl+R records a session (the version line
    at the top reads RECORDING) and says where the recording was saved. A recording holds a save of the character and
    the world at the start and the player's inputs (15 bytes a frame, written when recording stops), so another game
    replays it exactly (PLAYBACK), with checkpoints every 5 seconds that show where a replay differs. In progress:
    slice 1 is in v0.0.61-dev3; the pointer in windows, segment marks, frame times per segment and the smoke suite made
    from recordings are next. Recordings also serve as frame-rate benchmarks over marked segments, and become gameplay
    tests in the boot smoke and the delivery checks.

## v0.0.59: released 3 November 2026

v0.0.59, "Assembling The Bits And Pieces, Once Again", shipped as its sixth development snapshot with its final
version number ([release notes](../../releases/notes/RELEASE-v0.0.59.md)): every item with its own world model and the
game's items in their places, the world change list across rooms and saved games with respawn, the player's body and
hands from parts kept in memory, the container strip, the original journal view, and resting and waiting as in the
original. The release notes of each snapshot are [dev1](../../releases/notes/RELEASE-v0.0.59-dev1.md),
[dev2](../../releases/notes/RELEASE-v0.0.59-dev2.md), [dev3](../../releases/notes/RELEASE-v0.0.59-dev3.md),
[dev4](../../releases/notes/RELEASE-v0.0.59-dev4.md), [dev5](../../releases/notes/RELEASE-v0.0.59-dev5.md) and
[dev6](../../releases/notes/RELEASE-v0.0.59-dev6.md). Only fixes known to work went into the final; every item that is not
finished moves to v0.0.60, listed below.

**Done in v0.0.59 (dev1 to dev6):**

- **A world model for every item,** 880 distinct models in one shared table, with a builder check of every carriable
  item, and a model table of 512 entries per map (it held 256). Every kind of item can be carried and dropped. Shipped
  in dev1 to dev6.
- **Items in their places.** The items the game data places in the world are drawn from the shared table in rooms and
  outdoors and can be aimed at and taken. Shipped in dev4.
- **The world change list.** One list for the whole world keeps what the player changes (items taken, dropped or
  moved, objects a script disables or locks, the stolen mark) across rooms, outdoor areas and saved games. Since dev5
  it also keeps open doors, locks, the contents of containers and the faction ranks of NPCs; since dev6 it covers
  respawn (containers refill and the actors the original brings back return) and saved games made with other game
  data, where what no longer exists is left out.
- **The player's body and hands from parts.** The third-person body is assembled from parts by what is worn on the
  shared skeleton (2,156 part models in the shared table), armour over clothing, the drawn weapon in the right hand and
  the shield on the left arm; the first-person arms are assembled the same way. The baked body stays selectable.
  Shipped in dev5. The inventory picture and the journal's book are made from the same parts (dev5 and dev6).
- **The player's body kept in memory (dev6).** The parts of the body are looked up once and kept, instead of being
  looked up again on every arrival, so the first frame in Seyda Neen takes about a second. It lasted 12 to 15 seconds
  before, most of it spent in file calls (see the frame wait counters below).
- **Frame wait counters (dev6).** The frame timing lines show how long each frame waited on the disk, on the copy to
  the screen and on the buffer swap, so a long frame says whether the game was working or waiting
  ([frame waits](../../performance/FRAME-WAITS.md)). First readings: of a 12.75 second arrival frame, 9.9 seconds were inside
  file calls; the walking residents spend 95 % of their time in reads and seeks.
- **A kit of every weapon type for testing:** a debug command gives one weapon of every type and the shields and
  prints each one's stats from the game's records. The HUD weapon box shows a picture for every weapon. Shipped in
  dev5.
- **Named sound events** for the combat and creature sounds, each played from its mapped sound, with a coverage line in
  the build report. Shipped in dev5.
- **One shared conversion between map units and the original's coordinates,** so scripts, lamps, weather and the
  camera find the right place on every map, the streamed towns included. Shipped in dev5.
- **Text macros as compact codes in dialogue,** with the bound key shown for action words; the first conversation
  opens at once again (the v0.0.58 stall); topic words show whole and as links. Shipped in dev2 to dev6; the talk
  window opens faster in dev6.
- **Morrowind's own mouse cursor** from your game data in every window, with the previous cursor as the fallback and a
  choice in the Options menu. Shipped in dev4.
- **The journal as in the original game:** it opens at the newest dated entries, two pages at a time, with the quest
  list one key away and no cap on the history. Shipped in dev6.
- **The container strip:** E on a container (baskets, crates, barrels, chests) opens a strip at the bottom of the
  screen listing its items to take or put back, with owned containers and locks marked. Shipped in dev6.
- **Resting and waiting as in the original,** the first slice of levelling: resting heals and leads to the level-up
  box, waiting only passes the time, and neither works with enemies near ([Resting](../../RESTING.md)). Shipped in dev6.
- **Fewer rebuilds:** an engine-only change or a development label change no longer rebuilds the CHIM world, its
  rooms or the progress pages, and a change of a text define no longer re-keys the stages that write no text. Shipped
  in dev1 to dev6.
- **An index of the items you can pick up,** from the game's records: [cell, kind and owner](../../ITEMS_INDEX.md), made by
  the builder as its own stage. Shipped in dev6.

**Not finished at the release, moved to v0.0.60:**

- The checks on the release image: dropping every kind of item indoors and outdoors and picking it up again across a
  save, the container strip, the journal view, the time of day and an action key in a text, the mouse cursor in the
  windows.
- The world change list's remaining parts: script locals and running global scripts, the journal, engine facts and
  globals, the actor pool limits, and migration when the content changes.
- Levelling: the skill rises with use and the level-up box with the attribute picks.
- The conversation, complete, with a tracker page listing each part, its state and its proof, and the rank changes an
  NPC script can make; the voice and sound mapping with its tracker page.
- The builder's resident bake of the Vivec town costs about three and a half times the CPU it used to; the cause is
  being found and fixed.
- A scripted check of the silver tray in the Census and Excise Office, and the two release checks on the notes' claims
  about builds from scratch and core use.

**Known problems in v0.0.59:** the first frame in Seyda Neen still takes about a second, and the walking residents
search their data file while they walk, costing 200 to 800 ms on some frames (v0.0.60, below); containers whose
contents are levelled lists open empty, and bodies of the dead cannot be looted yet (both v0.0.60, below); the trip
from Seyda Neen to Balmora sometimes stalls on the loading screen in the emulator.

**Also moved to v0.0.60:**

- **Voices and sounds in place:** every character voice line and creature sound mapped into the world and heard in
  game, with a tracker page for each kind and its proof. v0.0.59 maps every voice and sound moment with its engine
  hook, the combat ones included; the combat ones are played in play with the combat work (v0.0.61).
- **Levelling as in the original,** completed with the level-up box.
- The actor-library build stage using all the cores it is allowed, and a from-scratch build of the release line
  recorded as proof that the shipped image can be reproduced.
- The conversation fix of v0.0.58 ships with this release; no separate v0.0.58 patch was made.

## v0.0.58: released 1 November 2026

v0.0.58, "Time To Talk", shipped as its sixth development snapshot: links, persuasion, the services, enchanting,
choices and journal topic pages in the dialogue window; character creation with the class list, questions or a class
of your own, the birthsign page and the review sheet; the aim box, placed items that can be taken ("E: Take", "E:
Steal"), books and letters read in place, the Census and Excise Office's small items and sneaking; creature sounds and
combat sounds on by default; and the fixes to the cliff racer, the character restart command, the NTSC start, the
presets and the Seyda Neen shore wall ([release notes](../../releases/notes/RELEASE-v0.0.58.md)). The game's scripts, which
the engine had refused for their number until dev6, run again. Checked in game: character creation in order, the stolen
item kept through a save and load, no aim box on creatures, residents that walk by their Wander packages and the debug
restart from the main menu. Not yet checked in game: the filled text macros in books and the journal, taking a free
item, the aim box on doors, the Fargoth greeting, your own footsteps, the creature sound test, and character creation's
class questions with the install's data, a class of your own and the class list.

**Moved to v0.0.59 at the release.** What v0.0.58 planned and did not finish moves, openly, to v0.0.59, with the same list below: world
models and object placement (every item with its own model when dropped or placed, every placed item in its place from
one shared model table, and more models per map than the present limit of 256), what the player wears and wields on
the body in first and third person, the crime system, player casting and the spell-effect system, weapons of every
type, levelling with the original's level-up box, the full trade window, links in the journal's quest entries,
characters and creatures placed by scripts, saves that keep the whole game and the save import, lighter large
interiors, the area sounds and Morrowind's own mouse cursor, and a performance history per version.

v0.0.59 starts with the world models: the 512-entry model table, every item with its own model when dropped or placed,
and every item the original places in its place from one shared model table, with what the player wears and wields
following from it. The dialogue macros filled at run time and the bound-key names are done in the same version. The
rest of the list below follows in the tracker's order.

The list below is the v0.0.58 plan with its states at the release; its open items are the v0.0.59 list.

## v0.0.57: released 31 October 2026; v0.0.58 next

v0.0.57, "Remembering The Emperor", dedicated to the memory of Sir Patrick Stewart, shipped as its fifth development
snapshot with the first conversations added: the dialogue window with the game's own answers and the disposition bar,
people and creatures that wander, walk, run and attack by their own records, every resident animated, guards' torches
at night, 957 of the game's 1,207 scripts running whole, the fog at 300 by default with the sky fading into it, and
lighter heavy models ([release notes](../../releases/notes/RELEASE-v0.0.57.md)). The whole game was also built from scratch,
nothing reused, and every game file came out identical to the release image.

**v0.0.58, "Time To Talk": the conversation and the character** (planned). The plan first made for v0.0.59 was folded
into this version because its parts depend on each other. The main parts:

- **The conversation, complete,** against the original and OpenMW 0.51, with a tracker page that shows every part
  and its proof: links in the text, persuasion (admire, intimidate, taunt, bribe), disposition that can start a fight,
  the services (travel, training, spells, barter, repair, spellmaking, enchanting), result scripts and choices, every
  quest's journal, and the conditions reading the game's live state.
- **Levelling with the original's level-up box** (below).
- **Character creation at the Census Office as in the original:** the class, the birthsign, the review sheet, and the
  race's own numbers on the race screen.
- **The box you see when you aim at something** within the game's own reach (name, and for items weight and value),
  tried first on the Census Office's own items and its dagger.
- **A performance history:** every build records its boot time, load times and the standard Halloween benchmark, on
  the build machine and on a Raspberry Pi 4 running Amiberry, in one table per version.
- **Every voice and sound in place, and heard:** each character's voice lines (greetings, hellos, idle remarks, the
  lines for thieves and intruders, and in fights the attack, hit, flee and alarm lines, pain and taunts), every
  creature's own sounds, and the combat sounds as the original plays them (the swing, the armour piece struck, blocks,
  punches, critical strikes, bows and spells), on by default. A tracker page shows each kind of sound and its proof;
  two Orcs whose names carry accented letters get their voices and their conversations back.
- Riding along: the area sounds and Morrowind's own mouse cursor (below).

The former v0.0.59 items (characters and creatures placed by scripts through one shared spawn, more weapons, lighter
large interiors, saves that keep everything, the save import, the original-style map, weather by region, moving gates
and trapdoors, and the rest) are in the list below.

Planned for v0.0.58 on 31 October 2026 and moved to v0.0.59:

- **Levelling, as in the original.** Skills rise with use, by the class's major, minor and miscellaneous skills and its
  specialization, with the game's own settings; after ten raises of major and minor skills the game asks you to rest,
  and resting brings the original's level-up box with its sound: the level-up picture, "You have ascended to Level N"
  and the level's own text from the game data, the eight attributes in two columns with each one's multiplier (x2,
  x3) from the skills raised, three picks marked with the round coins, and OK; then health, magicka and fatigue are
  worked out again. Every check that reads skills and
  attributes (hitting, persuading, prices, casting) then uses the new values. The rules are the original's, with
  OpenMW 0.51 as the readable reference and the test to compare against; a design note comes first, as for the
  dialogue.
- **The game's area sounds.** Morrowind's invisible sound markers (boats creaking at a pier, a hull under the planks,
  water) are already placed in the world but silent (SOUND-MARKERS-SILENT-48); they
  become looping sounds with the range of the original records, only the ones near the player loaded, measured for
  the mixer's cost at 32 MB Fast; then the sounds the game's scripts start.
- **Morrowind's own mouse cursor** in the windows, taken from your game data, with today's drawn cursor as the
  fallback when it is not found (a planned `dbg cursortype 1` today's, `2` the original's, the default).

Done in v0.0.58, in the development snapshots ([dev3](../../releases/notes/RELEASE-v0.0.58-dev3.md),
[dev4](../../releases/notes/RELEASE-v0.0.58-dev4.md), [dev5](../../releases/notes/RELEASE-v0.0.58-dev5.md) and
[dev6](../../releases/notes/RELEASE-v0.0.58-dev6.md)) and the release ([notes](../../releases/notes/RELEASE-v0.0.58.md)); what
the in-game check did not reach is named in each line:

- Dialogue links, persuasion, the services (travel, training, spells, barter, repair, spellmaking), enchanting,
  answers that run their scripts, and the voices and creature sounds of the first snapshots.
- Placed items taken with "E: Take" or a red "E: Steal", books and letters read in place, the Census and Excise
  Office's small items within the engine's model limit, and sneaking on Left Ctrl.

- The cliff racer is drawn whole; the character restart debug command no longer crashes after the Halloween scene and
  works from the main menu; an NTSC machine starts; the emulator presets show only the drawn 320x200 picture.
- Dialogue: the journal's topic pages and their links, exhausted topics drawn dimmer, a "journal updated" notice,
  the greeting picked at talk time, faction rank checks and more live conditions (same sex, same race, should attack,
  disease, a drawn weapon, the Charm effect).
- Character creation: a scrolled class list, the birthsign page, the review sheet, the install's class questions and
  a class of the player's own.
- The aim box for items and doors, in rooms and outdoors (not yet checked in game on doors), and placed items that
  can be picked up (an owned item checked in game; a free item not yet).
- The game's scripts run (8,618 kept, none refused), and the game's text macros are filled in books, the journal and
  messages (not yet checked in game).
- Combat sounds on by default, and the creature sound test that keeps playing; the Seyda Neen shore wall gap closed.
- The build monitor: the amber "passed, perf guard failed" state, one overall progress bar, a machine view of gates and
  tests with their cores, and timeline boxes for cores and memory; the build report gives the voice coverage.

What is left is in the list below and moves to v0.0.59.

### The v0.0.58 list, item by item

The same list as the project's internal tracker at the v0.0.58 release, grouped. The plan first made for v0.0.59 was
folded into v0.0.58 because its parts depend on each other; the items that are not done carry over to v0.0.59. Items
marked done are finished (some shipped in v0.0.57 and carry over for the record); items marked "In progress" have work
in the v0.0.58 snapshots and are not finished. At the release: 27 done, 6 in progress (the complete conversation
tracker, faction ranks, the world models and the larger model table, the voice coverage, and the release check on
notes claims) and 63 open, 96 in all.


**The conversation and the character**

- [ ] In progress: the conversation system complete against the original and OpenMW 0.51, with a tracker page listing
  each part, its state and its proof, and a release check that refuses unfinished rows. _(Reconciled 28 November 2026: carried into the roadmap: Dialogue. The conversation's own tracker page lists every part and its proof.)_
- [ ] The dialogue conditions read the live state of the game: journal, globals, locals, dead counts, and the
  player's faction and rank (same sex, same race and should attack are live since v0.0.58; journal, globals, locals
  and dead counts follow). _(Reconciled 28 November 2026: carried into the roadmap: Dialogue. The journal, globals and faction standing have been read live since v0.0.57.)_
- [x] In progress: the rest of the original dialogue window. Clickable links in text, persuasion, services, exhausted
  topics and journal topic pages shipped in v0.0.58 (the Fargoth greeting is not yet checked in game). Dialogue
  choices and the outcomes that depend on them are not done yet: choices do not show as rows to pick, and each
  choice does not yet lead to the answer the original gives, such as paying only when you have the gold. Characters
  who threaten you in dialogue attacking when the talk ends, and fights that start from dialogue results across the
  whole game, are being checked. These lead the next landmark: every game script running as in the original,
  measured by the MWScript feature tracker; other fixes continue alongside. _(Reconciled 28 November 2026: shipped in v0.0.62. The choices as rows to pick came with it; what is left of the conversation is in the Dialogue line.)_
- [ ] In progress: joining and rising in factions: ranks are kept, saved and checked by dialogue. _(Reconciled 28 November 2026: carried into the roadmap: Factions and ranks.)_
- [ ] The full trade window: buying and selling with prices from disposition and skill. _(Reconciled 28 November 2026: carried into the roadmap: Barter.)_
- [ ] Topic names in the journal quest entries become links too. _(Reconciled 28 November 2026: carried into the roadmap: Journal and quests.)_
- [ ] Companions and escorted characters follow the player through doors. _(Reconciled 28 November 2026: carried into the roadmap: Followers and companions.)_
- [x] The first dialogue system, shipped in v0.0.57: the window, greetings, the disposition bar and the game's own
  answers from the live state; the rest is tracked as the complete conversation.
- [ ] Levelling as in the original: skills rise with use, resting brings the level-up box with the attribute picks,
  and health, magicka, fatigue and all checks use the new values. _(Reconciled 28 November 2026: carried into the roadmap: Levelling.)_
- [x] The rest of character creation at the Census Office as in the original: class by list, questions or
  own, birthsign, the review sheet, and the office's characters and doors in order; shipped in v0.0.58; checked in
  game: the order of the pages, the name on the review sheet, the greyed questions button and the birthsign page; the
  class questions with install data and a class of your own are not yet checked in game.
- [x] A View Stats button on the race selection screen shows the race's base attributes and skill bonuses from the
  game data; shipped in v0.0.57.
- [x] Morrowind's own mouse cursor from your game data in every window, with the current cursor as the fallback and a
  choice in the Options menu. _(Reconciled 28 November 2026: shipped in v0.0.59.)_
- [x] The box shown when you aim at an item within the game's own reach (name, weight, value), tried
  first on the Census Office items and its test dagger. It shows for items and doors; the reach is still
  measured to an item's origin ([FOCUS-REACH-ITEM-ORIGIN-58](../../BUGS.md)), the office's back-room table is not yet
  drawn ([CENSUS-BACK-TABLE-NOT-DRAWN-58](../../BUGS.md)), and the box on doors is not yet checked in game.
- [x] Items placed in the world can be picked up when a room draws them as objects, and the taking is kept in the
  saved object state; an owned item taken is kept taken through a save and load (checked in game). Taking a free item
  is not yet checked in game; items without a model of their own wait for the world models (v0.0.59).
- [x] Owned items show a red "E: Steal" prompt, unowned ones "E: Take", in the same place as "E: Talk"; checked in
  game for the owned item.
- [x] Sneaking on Left Ctrl as in the original: slower, lower view and the sneak indicator; shipped in v0.0.58. The
  sneak animation and detection are in v0.0.59.
- [ ] In progress: every item has its own model when dropped or placed, and every kind of item can be carried and
  dropped. _(Reconciled 28 November 2026: carried into the roadmap: Placed objects. The items have been placed from the shared model table since v0.0.59.)_
- [x] In progress: each map can use more models than before (the old limit was 256), so rooms with many items fit. _(Reconciled 28 November 2026: shipped in v0.0.59. 512 models per map.)_
- [ ] A test that every kind of item can be dropped from the inventory indoors and outdoors, lands in front of the
  player, can be picked up again and stays where it was dropped across a save. _(Reconciled 28 November 2026: carried into the roadmap: Inventory.)_
- [ ] A scripted check of the game's own scripts: taking the silver tray in the Census and Excise Office behaves as in
  the original. _(Reconciled 28 November 2026: carried into the roadmap: Scripts that run whole.)_

**Sound**

- [ ] In progress: every character voice line and every creature sound is mapped into the world and heard in game,
  with combat sounds on by default and a tracker page showing each kind and its proof
  ([NPC-VOICE-NONASCII-IDS-48](../../BUGS.md)). Dev4 turns the combat sounds on by default and adds the voice coverage to the
  build report. _(Reconciled 28 November 2026: carried into the roadmap: Voices.)_
- [x] The sound table no longer fills up: a name slot nothing uses is reused, so voice lines and effects
  stay audible in long sessions, and the mixer limits are written down ([AUDIO-SFX-NAME-TABLE-FULL-58](../../BUGS.md)).
- [ ] The area sounds of the invisible sound markers play as looping sounds with the original range, only those near
  the player loaded, measured for cost at 32 MB Fast ([SOUND-MARKERS-SILENT-48](../../BUGS.md)). _(Reconciled 28 November 2026: carried into the roadmap: Area sounds.)_

**Characters, creatures and combat**

- [ ] The original crime system: theft, pickpocketing, attacks, killing and trespass seen by witnesses raise a bounty,
  and guards arrest, fine or jail. _(Reconciled 28 November 2026: carried into the roadmap: Crime and the law.)_
- [x] Player casting: ready a spell, pay its magicka, roll to succeed and deliver Self, Touch or Target effects, with
  the casting animation and HUD. _(Reconciled 28 November 2026: shipped in v0.0.61. What is left is in the Player casting line.)_
- [x] A spell-effect system: effects applied over their duration to actors and kept in saves, with the script calls
  that wait for it. _(Reconciled 28 November 2026: shipped in v0.0.61. 143 effects; what is left is in the Spell effects line.)_
- [x] Weapons and shields of every type in first and third person, a debug weapon menu and gear menu, and a tester
  mode giving every weapon, all kept in the save. _(Reconciled 28 November 2026: shipped in v0.0.61. With the debug weapon and gear menus; what is left is in the Weapons line.)_
- [ ] First-person hands with the weapon in them for every weapon type; 4 of 103 animation groups exist today. _(Reconciled 28 November 2026: carried into the roadmap: The player's body and gear.)_
- [ ] Cliff racers that attack the player land their strikes and are drawn at the right size; then fish in the water
  and the kill-and-return behaviour. _(Reconciled 28 November 2026: carried into the roadmap: Creatures.)_
- [ ] Characters and creatures placed by scripts through one shared spawn, proven in game across save and reload. _(Reconciled 28 November 2026: carried into the roadmap: Spawning by script.)_
- [ ] An object spawner for scripts that place characters, creatures, activators and items, with spawned references
  kept in saves. _(Reconciled 28 November 2026: carried into the roadmap: Spawning by script.)_
- [ ] Characters that live by their records: creatures on their own skeletons, the Dagoth Ur fight and voice, and
  full-detail heads. _(Reconciled 28 November 2026: carried into the roadmap: Creatures.)_
- [ ] Walk and run cycles for every moving character at low CPU cost, with the animation table on disk and feet that
  do not slide. _(Reconciled 28 November 2026: carried into the roadmap: Animation.)_
- [ ] Every character plays its full animation sequences, those with their own animation keep it, and the shared
  table stays small. _(Reconciled 28 November 2026: carried into the roadmap: Animation.)_
- [x] Every guard that carries a torch in the original has it lit at night, in the hold pose, with the light not too
  bright. _(Reconciled 28 November 2026: shipped in v0.0.69. Everyone whose own record carries a light holds it lit at night and puts it away by day, by the original's rule.)_
- [ ] The arena minigame and the MiniWind playground merge into one arena mode, with fights between two characters
  of the game to watch. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: AmiWind's extras: the arena, DemoWind and the other additions of our own.)_
- [ ] Compiled scripts and compiled wander packages, built but off by default, are tested in game, fixed where needed
  and then switched on by default. _(Reconciled 28 November 2026: carried into the roadmap: Wander, idle and travel.)_
- [ ] More of the game's scripts run as compact bytecode, with the engine's tables read from disk on demand; 957 of
  1,207 scripts run whole today. _(Reconciled 28 November 2026: carried into the roadmap: Scripts that run whole. The scripts have run as bytecode since v0.0.54; 1,066 run whole now.)_

**Saves, the map and the interface**

- [ ] Saves that keep the whole game: moved or taken objects, containers, doors and locks, characters, script
  variables, the journal and the calendar, as a compact change list. _(Reconciled 28 November 2026: carried into the roadmap: Saved games. One change list has kept the world's changes since v0.0.59.)_
- [ ] Saves are titled by default with the player's name and the in-game date and time, and a custom title can still
  be typed. _(Reconciled 28 November 2026: carried into the roadmap: Saved games.)_
- [ ] Import saves from the original game and OpenMW into the AmiWind save format from a save browser in the Load
  menu, validated and cleaned, one way only. _(Reconciled 28 November 2026: carried into the roadmap: Saved games.)_
- [ ] The in-game map in the original style: explored areas shown as visited, the local map, and markers for Vivec and
  every landmark. _(Reconciled 28 November 2026: carried into the roadmap: The in-game map.)_
- [x] An index of every item you can pick up, from the game's records: cell, position, item and owner. _(Reconciled 28 November 2026: shipped in v0.0.59.)_
- [ ] New defaults reach existing installs: the settings file records its version and a default changed since then
  applies once unless the player set it by hand. _(Reconciled 28 November 2026: carried into the roadmap: Menus and options.)_
- [ ] A Performance, Balanced or Quality preset in the options that sets the related options together, default
  Performance, each still changeable on its own. _(Reconciled 28 November 2026: carried into the roadmap: Menus and options.)_
- [ ] A screen-mode choice in Options > Video, PAL letterbox or NTSC full screen, with the emulator crop settings
  documented beside it. _(Reconciled 28 November 2026: carried into the roadmap: Menus and options.)_
- [ ] Later: an Extras entry on the main menu, and a two-player arena over a null modem cable or TCP/IP. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: AmiWind's extras: the arena, DemoWind and the other additions of our own.)_
- [ ] Every tested build visits all 82 named places by teleport and records arrival, load and frame time in one
  table. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Releases, kits and deliveries. Every delivered build runs its journeys through the named places.)_
- [x] The teleport debug command with no place name opens a searchable list of the 82 named places; shipped in
  v0.0.57.

**The world, weather and drawing**

- [ ] Lighter large interiors: Ald'ruhn Manor District built from tiles by the Arena Pit method, then the prison hold
  and the Vivec cantons. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] The most expensive models go through the mesh optimizer with a check that no seam opens; the Ashlander yurts and
  camp props are first. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] Fog distance 300 is the default since v0.0.57; still to do: a fog distance by place for the measured slow
  places, and the Raspberry Pi frame-time measurement. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] Render cost on the Raspberry Pi 4: the town alone against the scene cast measured, then the larger share is cut. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] A study of why DoomAttack runs so fast on the same machines, and which of its methods can make AmiWind faster
  (screen copy, span drawing, memory layout). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] Trees with depth by distance: the real mesh near the player, crossed panels between, billboards far away, as
  tree type 1 or 2, so plants at a trunk foot can be picked. _(Reconciled 28 November 2026: carried into the roadmap: Placed objects.)_
- [ ] Gates, trapdoors, hatches, bar counter flaps and lids that move, and trapped doors, from a census of the game's
  records. _(Reconciled 28 November 2026: carried into the roadmap: Doors and load doors. The bar counter flaps and the trapped doors are also lines of the interactive things.)_
- [ ] Weather by region from the region records: ash storms in the Ashlands, blight at Red Mountain, full weather
  colours and the storm pose. _(Reconciled 28 November 2026: carried into the roadmap: Weather.)_
- [ ] The Ghostfence shimmers from the original's own animation. _(Reconciled 28 November 2026: carried into the roadmap: World effects. The curtain ripples since v0.0.47 and the pylons' glow came in v0.0.68-dev4.)_
- [ ] DemoWind, a fullscreen browser of cheap effects with their cost on screen; the Red Mountain sky is in, more
  effects follow. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: AmiWind's extras: the arena, DemoWind and the other additions of our own.)_
- [ ] Teleports to Suran, the Suran club and Ald'ruhn land on the street, checked in game at 32 MB Fast. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] The in-game warning shown in solid view mode is checked in game. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] QuakeC's share of the frame is measured, then only its hot functions move into C. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [x] The Toolkit world map shows the faces placed per cell from the newest CHIM build; shipped in v0.0.57.

**Fixes**

- [x] Fixed a crash when the character restart debug command is used after the Halloween scene in Seyda
  Neen ([HORS-AFTER-HALLOWEEN-CRASH-58](../../BUGS.md)); a new server resets the scene and the ambient sound slots, and the
  restart lands in Seyda Neen ([HORS-AFTER-HALLOWEEN-STAYS-ARENA-58](../../BUGS.md)).
- [x] The story-point debug command works from the main menu, starting a game at that point of the story,
  so a test needs no game started first ([HORS-FROM-MENU-58](../../BUGS.md)); checked in game.
- [x] The cliff racer is drawn whole again: wings joined to the body, no stray spike; every creature
  model checked for the same fault ([CREATURE-RACER-MESH-SPIKE-58](../../BUGS.md)). The netch bull's reduced model still
  loses a stretch of one leg ([CREATURE-NETCH-BULL-LEG-REDUCED-58](../../BUGS.md)).
- [x] A stop of the test run a few seconds after a load, first taken for a talk box, is traced to the known emulator
  disk stall ([SMOKE-TALK-BOX-BLOCKS-REMOTE-57](../../BUGS.md)).
- [x] The FS-UAE and WinUAE presets show only the drawn 320x200 picture, filling a widescreen monitor at no cost to
  the game.
- [x] An NTSC Amiga no longer stops at start: without a PAL screen mode the game takes the default
  monitor's mode ([VIDEO-NTSC-NO-PAL-MODE-58](../../BUGS.md)).
- [x] Tree sprites no longer draw in front of the wall behind them: the dark wedge at the Seyda Neen
  shore wall is gone ([SEYDA-WALL-SHAPE-31](../../BUGS.md)); the flora cards are pushed back only at the trunk base.
- [x] The game's scripts run: the engine takes up to 16,384 scripts (8,618 are kept) and the builder refuses a script
  file over the engine's limits ([MWSCRIPT-REFUSED-SCRIPT-COUNT-58](../../BUGS.md)); checked in game.
- [x] The game's text macros (the player's name, race, class and the like) are filled in books, the journal and
  messages ([BOOK-TEXT-MACROS-58](../../BUGS.md)); not yet checked in game. Dialogue texts fill them at run time and
  action-key macros show the action's word: both in the next version.

**Performance history and builds**

- [ ] A per-version table of boot time, load times and the standard Halloween benchmark, on the build machine and on a
  Raspberry Pi 4 running Amiberry, filled in by every build. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] The actor-library build stage uses all the cores it is allowed instead of about eight, with an early check that
  a stage's worker count follows its allowed cores ([BUILD-ACTOR-LIBRARY-UNDERUSED-54](../../BUGS.md)). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] The CHIM frame heap report becomes identical between a reused build and a build from scratch, so the next
  comparison differs only in times. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] A whole-world build checks the machine's memory before it starts and warns or refuses on a 15 to 16 GiB machine;
  the build docs state the real minimum ([BUILD-CHIM-MAIN-MEMORY-46](../../BUGS.md)). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [x] The build monitor shows a build whose stages all passed but whose performance guard failed as its own amber
  state, not as a failed build ([PERF-GUARD-RESIDENT-BUSY-HOST-57](../../BUGS.md)); shipped in dev4.
- [x] The Raspberry Pi boot stick no longer prints a misleading first-login warning, and its update script labels the
  verified image hash clearly.
- [x] The Toolkit build monitor shows one overall progress bar with the percentage and the expected finish time;
  shipped in dev4.
- [x] The Toolkit build monitor also lists the gates, test sessions and other jobs using the machine, with their cores,
  so its core count matches the machine's real load; shipped in dev4.
- [x] The build monitor's stage timeline gets two checkboxes, Cores used and RAM usage, both on by default, each in
  its line's colour, to show or hide that line; shipped in dev4.
- [ ] The world-map tracker is fed by every build; the one remaining odd cell on the map is explained or registered. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] Builder fixes: whole mesh-table keys, building under memory pressure without dying, a less pessimistic plan, and
  a start-up memory check with an hours estimate. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] The build garbage collector ages its unit cache, keeping what the kept runs use, and older material is archived
  off the build volume. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] The release kit validation runs its independent cases side by side on all cores instead of one after another. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Releases, kits and deliveries.)_
- [ ] One GitHub check run per release: tag pushes no longer rerun the full suite. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Releases, kits and deliveries.)_
- [ ] Stale topic pages are refreshed or moved to the history folder, and the docs index shows each page's
  last-updated line. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The documents. The docs index shows each page's last update and marks the pages due for a refresh.)_
- [ ] The project status card lists every drive in use, the archive drive included. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] Six bugs deferred out of v0.0.55 are each fixed or have their deferral renewed with a stated reason. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [x] A tool that makes a Raspberry Pi boot stick with Amiberry after a successful build, from the player's own game
  and ROM; no image is published. _(Reconciled 28 November 2026: shipped in v0.0.56.)_
- [x] Later: the builder builds both expansions, interiors and exteriors, Bloodmoon first, with the base game still
  buildable without them. _(Reconciled 28 November 2026: shipped in v0.0.68. Mournhold came in v0.0.67 and Solstheim in v0.0.68.)_
- [x] A section on running the game on a PiStorm-accelerated Amiga, with the Raspberry Pi 4 results as the yardstick;
  shipped in v0.0.57.

**Release checks**

- [ ] In progress: the release check also verifies two kinds of claim in the release notes: the mention of a build from scratch,
  and any claim of full core use against the build measurements. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Releases, kits and deliveries.)_
- [x] The commit check refuses assistant and model names in public text and in file and folder names, in any case;
  shipped in v0.0.57.
- [ ] A build from scratch of the release line, recorded with its result; the v0.0.57 one matched the release image,
  and v0.0.58 repeats the proof before its final. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Releases, kits and deliveries.)_
- [ ] A from-scratch build of each release line is made and recorded, as proof that the shipped image can be
  reproduced. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Releases, kits and deliveries.)_

## v0.0.56: released 29 October 2026; v0.0.57 next

v0.0.56, "Some Velvet Morning", shipped early and short: AmiWind on a Raspberry Pi 4 from a USB stick, the tool to
make your own ([your own AmiWind boot stick](../../PI_BOOT_IMAGE.md)), a gallery of Ald'ruhn taken on it, and `dbg fps on`
working by itself ([release notes](../../releases/notes/RELEASE-v0.0.56.md)). Everything else planned for v0.0.56, the list
below included, moves to v0.0.57 as it stands, with the build from scratch of the release line first (skipped again
for v0.0.56, the maintainer's call) and, new, cheaper models for the places full of detailed objects: the prison
ship's hold, Seyda Neen, the Dwemer ruins ([PRISON-SHIP-RENDER-COST-56](../../bugs/PRISON-SHIP-RENDER-COST-56.md)).

New for v0.0.57 (30 October 2026): **saves that keep the whole game, and saves from the original game and from OpenMW
loaded into AmiWind.** First a study of what the original game's saves and OpenMW's saves keep and lose, next to what
AmiWind keeps today; then a save that holds every change to the world (objects moved, taken or dropped, containers,
doors and locks, characters, scripts, the journal, the in-game calendar) as a compact list of changes against your own
game data. Then an import: a C routine in the game reads an original save (`.ess`) or an OpenMW save once, record by
record from disk, matches its references to AmiWind's own through a table the builder makes, and writes an AmiWind
save. The same save then opens in OpenMW and in AmiWind in the same state, so every comparison between the two
starts from the same place, quest stage, inventory and time ([save plan](../../SAVEGAME_PLAN.md#planned-importing-original-and-openmw-saves)).

## v0.0.55: released 29 October 2026; v0.0.56 next

v0.0.55, "Sky Is Turning Red (Among Other Things)", shipped the Red Mountain sky in the game, builds that survive
memory pressure on any machine, memory, disk and warnings in the Toolkit's build monitor, the garbage collector's
age rule with the disk warnings, the organised docs and DemoWind
([release notes](../../releases/notes/RELEASE-v0.0.55.md)).

What did not make v0.0.55 moves to v0.0.56, in order: first the build from scratch of the release line (skipped for
v0.0.55 to ship it the same day) and the stale-docs pass, then:

- **Characters that live by their records.** NPCs and creatures wander, idle and attack on sight by what their own
  record holds (its wander and travel packages, its Fight value), as the original game does; since v0.0.54 every
  character has that record ([ACTOR-WANDER-AGGRO-52](../../BUGS.md), [ACTOR_STATE.md](../../ACTOR_STATE.md)).
- **Creatures on skeletons of their own files**, as the humanoids are since v0.0.52
  ([modular NPCs](../../MODULAR_NPCS.md#getting-npc-movement-right)).
- **Dagoth Ur's fight and voice**, his whole original model kept ([scripted actors](../../SCRIPTED_ACTORS.md)).
- **Full-detail heads** on skeletal characters where the rooms have room ([SKEL-VERTEX-LIMIT-52](../../BUGS.md)).
- **One arena mode.** The main game's arena minigame (`dbg arena`) and the combat playground MiniWind are studied side
  by side first, then merged into one mode in the main game, with fights between two characters of the game to watch
  (NPC against NPC, by OpenMW's combat rules) ([ARENA-MERGE-54](../../BUGS.md)).
- **First-person hands for every weapon type,** with the weapon mesh in the hand: today 4 of the 103 animation groups
  are built (fists and the torch). The hand driver already runs in C since v0.0.54.
- **QuakeC's share of the frame, measured,** then only its hot functions moved into C.
- **DemoWind:** cheap animated effects tried one by one with their cost on screen; the first, the blood-red sky over
  Red Mountain, is in v0.0.55-dev1 (`dbg demowind`, [DEMOWIND.md](../../DEMOWIND.md)); rain on water, the Ghostfence
  shimmer, lava and ash storms follow, and the good ones go into the game.
- **Rooms that are still loading in on arrival** ([CHIM-ROOM-POPIN-51](../../bugs/CHIM-ROOM-POPIN-51.md)).
- **Streaming ideas:** the player's speed capped by the measured stream rate, reading ahead along the heading, and the
  type 3 panels (the maintainer's call).
- **The RTG display path.**
- **Performance,** after the features: the measured slow spots first.

## Later: an Extras menu, and two players in the arena, 28 October 2026

Ideas of the maintainer for when they fit, not scheduled:

- **An Extras choice on the main menu** that opens what the game already holds: the arena combat mode, the dance
  scenes (the Halloween one), a player for the in-game videos, and later a library of every book in the game
  ([EXTRAS-MENU-54](../../BUGS.md)).
- **Two players in the arena,** further out: Quake's own network code over a null modem cable or an Amiga TCP/IP
  stack.
- **The chip bus and DMA per frame,** measured next to the frame times, to see where each frame's time goes against
  the limits of real Amiga hardware. First the engine's own counters, which work on every machine (the
  [frame wait counters](../../performance/FRAME-WAITS.md) are that first part); then, for deep dives, an emulator's DMA
  view on one profile of the Seyda Neen arrival and a walk. Not scheduled.

## v0.0.54: Hair, Movement, Magic And More, 28 October 2026

Done in the v0.0.54 release ([release notes](../../releases/notes/RELEASE-v0.0.54.md)), which the maintainer named "Hair, Movement, Magic
And More":

- **Characters move by what they are doing**, every animation group chosen by state by OpenMW's rules, and **hair is
  kept whole**, with heads that keep enough triangles beside it.
- **One record per character:** all 3,437 NPCs and creatures with their stats, behaviour, items and spells from the
  game data, kept in saved games; the experimental scripts use them (715 of 1,207 scripts run whole).
- **Travel services again**, **magic effects** as sprites and particles (experimental), weather, smoke and fog
  indoors, levelled creatures outdoors, a crosshair and more of the interface, and NPC Gallery v2.0.
- **34 of the 35 entrances** the converted collision kept out of reach can be used
  ([DOOR-USE-COLLISION-FILLED-53](../../bugs/DOOR-USE-COLLISION-FILLED-53.md)).
- **The Halloween benchmark in the release images**, and an engine change no longer rebuilds the CHIM world.

## v0.0.53: Super Freak Halloween Update, 27 October 2026

Done in the v0.0.53 release ([release notes](../../releases/notes/RELEASE-v0.0.53.md)), which the maintainer named "Super Freak Halloween
Update":

- **Doors after a streamed crossing.** Walking across a frame border into another region frame left that frame's
  doors unusable until the next load: the engine read only the start frame's door bank (830 of 1,102 entrances).
  Fixed ([DOOR-BANK-STREAMED-FRAME-51](../../bugs/DOOR-BANK-STREAMED-FRAME-51.md)); every build now checks all 1,102 entrances
  with the engine's own door code, and `dbg door roulette` loads a random room.
  A doorway slack fixed the use of 31 more entrances in the stricter wall-traced check (1,067 usable)
  ([DOOR-USE-BLOCKED-53](../../BUGS.md)).
- **The dancers' own dance.** The four characters of the base game with an animation file of their own, among them
  Desele's dancers in Suran, play it from the shared table ([DANCER-OWN-ANIM-IGNORED-53](../../BUGS.md)).
- **The free space a build needs, known and checked first.** Every build checks, before anything else and again
  before each stage, the last known good build's measured footprint plus 30 % (never below 35 GiB; both settings in
  the build defaults, changing them rebuilds nothing), and every passing build records its own; the release ships the
  last figure ([BUILD-DISK-NEED-UNKNOWN-52](../../BUGS.md)).
- **Faster GitHub checks**, a **version-only change that rebuilds nothing but the engine and the image**, and
  **maintainer deferrals that expire** at the version they name.
- **The Halloween scene** ([HALLOWEEN.md](../../HALLOWEEN.md), [HALLOWEEN-SCENE-53](../../BUGS.md)): `dbg halloween` on the
  animation stage's roof in Balmora, the game's skeletons, Desele's dancers and Dagoth Ur dancing on the beat, in two
  versions (Dagoth Ur in the centre, or the skeletons alone), filmed by a small camera director, opening on a black
  greeting; a MiniWind preset; the custom OST slot, a builder option and a player routine for one track of your own
  (public builds ship no song) ([CUSTOM-OST-SLOT-53](../../BUGS.md)); and `aw bench halloween` (aliases `aw halloweenbench`
  and `dbg halloween bench`), the standard benchmark for real Amigas ([BENCH-NO-STANDARD-DEMO-48](../../BUGS.md)). The first
  creatures on skeletons: the skeleton on the shared humanoid table, Dagoth Ur on a table of his own.

## v0.0.52: Skeletons Of Society, Vvardenfell Edition, 26 October 2026

Decided by the maintainer on 25 October 2026: v0.0.51 ships what its third development build holds, so one update
does not carry too much; everything else moves here. First: the coloured light of rooms such as the Heart Chamber,
which the bake takes as brightness only ([INTERIOR-SUNLIGHT-COLOUR-51](../../BUGS.md)); the census office's own judged
light ([CENSUS-OFFICE-BRIGHT-32](../../bugs/CENSUS-OFFICE-BRIGHT-32.md)); a larger CHIM model zone
([CHIM-ZONE-BUDGET-33](../../bugs/CHIM-ZONE-BUDGET-33.md)); a builder that reruns only the stages whose inputs changed
([BUILD-CUTOFF-WHOLE-ANCESTOR-51](../../bugs/BUILD-CUTOFF-WHOLE-ANCESTOR-51.md)). Then the rest of the v0.0.51 list below.

The light input audit, started for v0.0.51 ([interior lighting](../../INTERIOR_LIGHTING.md#what-this-taught-us-every-light-input-first-then-any-brightness-knob)),
goes on in v0.0.52: every light value the game data holds, against what the bake and the engine use. Found so far:
rooms have no fog, though their cells carry a fog colour and density (the haze of the Dwemer ruins;
[INTERIOR-FOG-UNUSED-51](../../BUGS.md)), and the fog distance could also cut drawing in heavy rooms; outdoors, each
weather's ambient and sun colours are never used, only its sky and fog, so the land under an ash or blight storm
at Red Mountain keeps a neutral light ([WEATHER-AMBIENT-SUN-UNUSED-51](../../BUGS.md)). Requested with it: characters
shielding their eyes in ash and blight storms, as in Ald'ruhn ([ACTOR-STORM-POSE-51](../../BUGS.md)). Outdoor lights
without a mesh come later ([CHIM-MESHLESS-LIGHTS-33](../../bugs/CHIM-MESHLESS-LIGHTS-33.md)).

Done in the v0.0.52 release ([release notes](../../releases/notes/RELEASE-v0.0.52.md)), which the maintainer named "Skeletons Of Society,
Vvardenfell Edition":

- **One skeleton for everyone.** Every humanoid moves by one shared skeleton and one shared table of every action a
  humanoid can do, as in the original game: 512 MB of character models against 3,222 MB baked
  ([modular NPCs](../../MODULAR_NPCS.md#getting-npc-movement-right)). On a slow 68040 a town frame draws as fast as with
  baked characters ([SKEL-RUNTIME-COST-52](../../BUGS.md)).
- **Dagoth Ur and the Heart of Lorkhan** in Akulakhan's Chamber, and the chamber on 32 MB, also coming from a town
  ([CHIM-ROOM-HEART-CHAMBER-LOAD-50](../../bugs/CHIM-ROOM-HEART-CHAMBER-LOAD-50.md)).
- **Coloured light in the rooms**: Akulakhan's Chamber is lit red as in the original
  ([INTERIOR-SUNLIGHT-COLOUR-51](../../bugs/INTERIOR-SUNLIGHT-COLOUR-51.md)).
- **No Software Failure from a full memory**, and a WARNING box under 32 MB of Fast RAM.

Moved to v0.0.53, after its own list above: the census office's own judged light; the reuse cutoff by the files a
stage reads; the light input audit (room fog, the weather's ambient and sun colours, the storm pose); the remaining
long-persisting bugs; doors into rooms that read the game's locks; Bloodmoon; the Morrowind-style UI boxes; the old
town frames as ordinary CHIM region frames.

## Near-term: magic effects as sprites and bitmap planes, 25 October 2026

Maintainer request, 25 October 2026: the magic graphics belong on the near-term list (v0.0.53 if they fit, else the
release after). Morrowind draws spells with a peculiar set of its own: the glow on the casting hands, a bolt per
school of magic with its hit and area bursts, and the auras on characters (shields and force fields, light,
levitation), besides the spell icons in the HUD and the menus.

To research first, in the spirit of [effects to investigate](#effects-to-investigate-quake-machinery-first-16-october-2026):
Quake's sprites and flat bitmap planes rather than models. A sprite is one camera-facing picture, a plane one
textured quad, and either can be animated by a few frames and drawn additive or see-through; they cost a quad where
a model costs every vertex. So:

- [x] Survey what the game data holds for each effect (the effect meshes and their textures, the icons) and how
  OpenMW draws it (`mwrender/effectmanager.cpp`, `mwmechanics/spellcasting.cpp`). _(Reconciled 28 November 2026: shipped in v0.0.66. The spells' look, first an experiment in v0.0.54, has been on by default since v0.0.66.)_
- [x] What AmiQuake already draws, cheaply, before anything new: its fireball (the rocket's flight with its smoke and
  fire trail, the explosion sprite and burst of particles), the lava ball, sparks (the particle bursts where a nail
  or a shot hits a wall), the lightning beam (segments drawn between two points), the teleport splash and the
  blood and slime spurts. Fire damage spells, shock bolts, frost and hit sparks map onto these with Morrowind's own
  colours and textures, through the code paths the engine already has (`r_part.c` particles, `cl_tent.c`
  temporary effects and beams, the sprite renderer). _(Reconciled 28 November 2026: shipped in v0.0.66. The spells' look is drawn with Quake's own machinery.)_
- [x] The casting glow as a small animated sprite on each hand (the hands are bones of the
  [shared skeleton](../../MODULAR_NPCS.md#getting-npc-movement-right), so the sprite follows the hand). _(Reconciled 28 November 2026: shipped in v0.0.66.)_
- [x] Bolts as animated sprites in flight, the hit and area bursts as a few expanding sprites or planes. _(Reconciled 28 November 2026: shipped in v0.0.66.)_
- [x] Shields and force fields as a see-through plane or shell around the character, its texture scrolled or
  warped (as the Ghostfence uses Quake's turbulent surface). _(Reconciled 28 November 2026: shipped in v0.0.66.)_
- [ ] Each one A/B'd against the original at the same pose before it is adopted, and its cost read on the slow-CPU
  preset. _(Reconciled 28 November 2026: carried into the roadmap: Player casting. The side-by-side check of each spell's look goes with the casting line.)_

## v0.0.51: Let There Be More Inner Light, 25 October 2026

v0.0.51 takes up what moved from v0.0.50. First the fixes that could not wait, then the game work.

Done in the v0.0.51 release ([release notes](../../releases/notes/RELEASE-v0.0.51.md)); the interiors also get the light the original
gives them from above ([INTERIOR-SUNLIGHT-UNBAKED-51](../../bugs/INTERIOR-SUNLIGHT-UNBAKED-51.md)), and the interior
brightness default goes back to 1.0:

- **Builds rebuild less.** An engine edit no longer rebuilds the CHIM world, and a helper added to a shared module no
  longer does either ([BUILD-ENGINE-SOURCE-KEY-BROAD-36](../../bugs/BUILD-ENGINE-SOURCE-KEY-BROAD-36.md)).
- **32 MB is a real 32 MB.** The extra CHIM cache now takes spare Fast RAM from 4 MiB up: Akulakhan's Chamber loads,
  and the three old towns load with no "zone full" retry ([CHIM-AUTO-BANK-CLIFF-51](../../bugs/CHIM-AUTO-BANK-CLIFF-51.md)).
- **The music through loads.** The CHIM world's reads feed the music between slices, and every load reports its
  longest pause ([AUDIO-LOAD-29](../../BUGS.md)); the opening is judged on WinUAE.
- **The game's scripts, object state.** Enable, Disable, locks, OnActivate and Activate run (doors first), kept in
  saved games; EXPERIMENTAL, off by default ([the game's scripts](../../MWSCRIPT_BYTECODE.md)).
- **The game's scripts, message boxes.** MessageBox shows its text with its numbers; a box with buttons waits for
  the player's choice, and GetButtonPressed reads it (the same experimental switch).
- **The bug register.** Bugs seen in three releases are listed with why they are not fixed yet, and a release does
  not ship while one has no reason of record ([register rules](../../bugs/README.md)).

Moved to v0.0.52, in order: the remaining long-persisting bugs (fixed, or deferred by the maintainer); doors into rooms
that read the game's locks once a lock can be opened ([DOOR-LOAD-LOCKS-MISSING-51](../../BUGS.md)); the actor
sizes; Bloodmoon; the Morrowind-style UI boxes; the old town frames as ordinary CHIM region frames.

## v0.0.50: The Doors: Riders On The CHIM, 24 October 2026

Decided by the maintainer on 24 October 2026: v0.0.50 is "The Doors: Riders On The CHIM". Every exterior entrance in the game is linked to
its interior, and every way back out is linked too. Everything planned before for v0.0.50 (actor sizes, the game's
scripts and logic, object state in rooms, Bloodmoon and the Morrowind-style UI work) moves to v0.0.51. The builder
fixes already made on v0.0.50-dev (no hidden version read in the build stages, so a version change rebuilds only the
engine and the image) stay in v0.0.50.

Door audit of the published v0.0.49 image against every load door of the base game's master file: 3,133 load doors,
3,027 lead where they should and 106 do not yet.

- 85 ways back out of rooms around Vivec and Ebonheart (among them Hawkmoth Towers, the Grand Council Chambers, the
  East Empire warehouses, several Vivec waistworks and Telvanni Plaza): the builder did not look up the town frames
  for cells a town holds.
- 15 entrances that no door list carries (among them in Pelagiad, Ebonheart, Wolverine Hall, Moonmoth and Buckmoth
  Legion Forts, and some tombs, grottos and a shipwreck around Seyda Neen).
- 6 to check by hand (doors of the opening sequence's census office).

The doors of Balmora, Seyda Neen and Vivec and all room-to-room doors (914) are linked. Tracked as
[CHIM-REGION-DOORS-NO-ROOMS-48](../../bugs/CHIM-REGION-DOORS-NO-ROOMS-48.md), marked as persisting in v0.0.49.

The plan:

1. One door table for the whole world, built from the game's own door data (no new content: only the links the
   original data has).
2. Every door looked up in that table.
3. A build check that fails the image when a door the game can reach is not linked.

Done in the v0.0.50 release ([release notes](../../releases/notes/RELEASE-v0.0.50.md), [door graph](../../chim/DOOR_GRAPH.md)): all three steps,
the jail markers kept as rows of the table for the jail system and the game's scripts, and the opening's maps (the
prison ship, the pier, the census office) left with the doors the opening scene gives them. Next on this line: the old
town frames' geometry as ordinary CHIM region frames (later; the doors already use one table).

## Build turnaround first, 24 October 2026

Decided by the maintainer on 24 October 2026, during the v0.0.48 release builds: v0.0.49 starts with build
turnaround, before game logic and MWScript. Slow builds hold back every fix and feature behind them, and MWScript
will bring hundreds of small fix-and-rebuild loops.

| What (measured on the v0.0.48 builds) | Took | Target |
| --- | --- | --- |
| A release candidate from the previous development build's caches | about 1 h 35 min (28 of 43 stages rebuilt) | minutes, when the candidate is that build plus its version |
| The image step | 20 to 30 min, parts of it on 2 or 3 of 24 cores | the cores it has |
| A bug register update with its tests | 5 to 6 min on one core | seconds (cached), under a minute (parallel) |
| A gate with one failing test | 4 min | seconds (fail-fast) |

### Why the image is bigger than the original game

The original game's Data Files (Morrowind, Tribunal and Bloodmoon, with every video, sound and music file) take
1,840 MB. The v0.0.48 release image takes about 4 GB unpacked:

| Part of the v0.0.48 image | Size | Why |
| --- | --- | --- |
| Actor models | about 1.5 GB | Bloat: every character stores its own animation frames and skin (next section) |
| CHIM world | about 2.0 GB | Mostly a trade: Morrowind computes lighting, collision and visibility while it runs, on a PC with a graphics card; a 68040 cannot, so the build computes them once and stores them (baked lighting, collision hulls, visibility, distant terrain) |
| Interior store | about 320 MB | The same trade for the interiors |
| Sound, intro video, music | about 390 MB | Converted for the Amiga |

The actors are the part to cut. The world's share has never been measured by kind, so v0.0.51 also measures
what each byte of the CHIM world is (geometry, lighting, collision, visibility, textures, distant terrain), to keep the
trade that is needed and find anything stored twice.

### A disk layout that cannot dead-end

The image's partitions are planned by a small packer (`tools/layout_plan.py`). The release candidate builds of v0.0.48
stopped three times on it: the plan was made before the image step had finished adding and sharing files, and the
packer and its minimality check used two different rules for "fits". v0.0.48 plans once more from the staged files with
one rule ([build output](../../BUILD_OUTPUT.md#disk-layout-the-fewest-partitions-each-with-headroom)). The next version makes
it a solver that:

- **never throws away finished work**: a layout problem leaves every built file valid, and a retry redoes the layout
  only, in seconds, never the image or anything before it;
- **treats the partition count as a result**: a MiniWind on a fraction of one partition, the whole island on two or
  three, a larger world on many; fewer or more partitions than before is never an error by itself;
- **always has a fallback**: the minimal layout first, then one more partition, then units moved by size, then a second
  drive; a layout that is valid but not minimal is a warning with the bytes it would save, and only a payload that no
  layout can hold within the Amiga's limits stops, before anything is written;
- **uses one rule** for packing, checking and the free space left on each partition, tested with real payloads from a
  MiniWind up to far beyond the island.

### The actors get the CHIM rule: store once, place many times

The world shrank when it moved to CHIM: a rock, a wall or a house is stored once and placed thousands of times. The
actors never got that treatment, and they now take more space than the whole original game:

| Measured on 24 October 2026 | Size |
| --- | --- |
| The original game's Data Files (Morrowind, Tribunal, Bloodmoon, with music, video and sound) | 1,840 MB |
| `Morrowind.bsa`, the base game's meshes and textures | 297 MB |
| AmiWind's actor models in the v0.0.48 release candidate image | about 1,500 MB |

The reason is the model format. Morrowind animates people with a skeleton: one animation file is shared by every
humanoid, and the body parts (head, hair, chest, hands) are separate meshes shared between characters and assembled
when the game runs. The Quake model format the engine draws stores every vertex of every animation frame. Every NPC
record with its own look is baked into its own model of 64 full frames of about 1,500 vertices, roughly 400 to 700 KB,
for about 1,769 records ([ROOM-RESIDENT-MODELS-SIZE-48](../../bugs/ROOM-RESIDENT-MODELS-SIZE-48.md)). That is fast to draw
on a 68040 and very large on disk, and on an Amiga every megabyte on disk is also loading time.

How a resident drawn from parts finds its appearance (v0.0.60): each exterior cell and each interior has its own
small table of the residents placed there, in a compact binary form, loaded together with the cell (and the
neighbouring cells loaded ahead of the player) or when the player enters the interior, and dropped when the area is
left. A lookup searches only the tables of the areas loaded at that moment, never a list for the whole island. From
v0.0.60 these tables sit in one pack with the same layout and the same area keys as the container tables and the
walking residents' tables.

The same rule applies to everything the game looks up while you play. In v0.0.59, containers (their contents, owner
and lock) moved into such per-area tables, so opening a container or taking from it reads nothing from disk. In
v0.0.61, doors, activators, creatures and each resident's possible dialogue follow, so opening a conversation reads
nothing from disk either.

Inside those 1,468 MB (4,225 complete models): 992 MB of animation frames and 587 MB of skin textures, one skin stored
inside every model. Two design faults double it: each character has a standing model and a separate "mover" model
for walking and fighting, although every character can move, so every body is stored twice, each copy with its own
skin. Every character keeps all of its animation; the size comes from storing things once
([where the modular NPC plan stands](../../MODULAR_NPCS.md#where-it-stands-24-october-2026)).

The work, measured before and after each step:

0. **One model per character, not two**: all animation groups in one set of frames, one skin.

1. **Finish the modular NPCs.** The design has existed since 9 October 2026: [Modular NPCs: every body part stored
   once, assembled per actor](../../MODULAR_NPCS.md) (1,726 distinct parts serve 3,500 appearances, each part used about 39
   times; [NPC-BAKED-WHOLE-DUPLICATION-33](../../bugs/NPC-BAKED-WHOLE-DUPLICATION-33.md)). The builder half exists: the
   parts library (`tools/npc_parts.py`, `--npc-models parts`, its own cache) converts each part once and composes
   appearances from recipes, but it is not the default and is used for the gallery only, and it still writes one
   complete model per actor, which saves build time but not disk. Never built: the residents made from the library
   (stage 2) and the engine composing actors from the shared parts at load time (stage 3), the half that ships only
   the parts. The room residents of v0.0.48 were baked whole, every one with its own frames. Stages 2 and 3 come
   first; the disk then falls to the parts library.
2. **Frames per role.** A merchant behind a counter never runs; frames nobody will see are not stored.
3. **Compact frames**, and frames shared between characters wherever they come out the same.
4. **A size budget** for the actors in the build's size ledger, so the payload can never again grow unnoticed.

The work:

1. **The AmiWind version keys nothing that does not show it.** A version-only change (a release candidate becoming
   the final) rebuilt the whole CHIM world, because the world's records carried the version
   ([BUILD-CHIM-KEY-VERSION-48](../../bugs/BUILD-CHIM-KEY-VERSION-48.md)). The CHIM label already has this treatment: a
   label change keys only what shows the label, the rest counts its compatibility line
   (`config/chim-compatibility.json`). The AmiWind version gets the same: it moves out of the CHIM world's records into
   the image receipts, and a version-only change rebuilds only the stages whose outputs show it.
2. **Other over-broad keys**: engine sources in the keys of stages that never use them
   ([BUILD-ENGINE-SOURCE-KEY-BROAD-36](../../bugs/BUILD-ENGINE-SOURCE-KEY-BROAD-36.md)), and stages that read files their
   key leaves out and so rerun on every reuse
   ([BUILD-STAGE-READS-UNFINGERPRINTED-48](../../bugs/BUILD-STAGE-READS-UNFINGERPRINTED-48.md)).
3. **Development builds carry the NPC gallery from the cache**, so a release candidate never builds it fresh.
4. **The image step on its cores**
   ([BUILD-IMAGE-WORLD-READ-FRAMES-47](../../bugs/BUILD-IMAGE-WORLD-READ-FRAMES-47.md)).
5. **The bug register's own tools**: cached and parallel, with size warnings at the moment a bug is added.
6. **A realistic resource plan**: it plans with the measured overlap of stages, not every stage at full speed at once.

Each item is measured before and after on the same work and kept by a test. A release candidate is the last passing
development build plus its version and notes, and a final is that candidate plus its version. The final is rebuilt
from the finished candidate's caches: a test plans that build and fails if any stage but the engine and the image would
run again, so the image step (assembled and checked fresh for every release) is the whole cost of a final.

### One standard timedemo for real Amigas (v0.0.49)

Two real machines have now reported a frame rate: an A4000 with a 68060 at 100 MHz (AGA, an earlier build, about
0.2 frames per second) and an A3000 with a 68060 at 80 MHz through RTG (the tester's own RTG changes on a build from the public repository of
22 October 2026, the v0.0.48-dev1 pre-release, about 0.6 to 0.7 on a short timedemo). The two cannot be compared: each tester recorded their own walk with their own settings, and the
hardware page did not say how to show the frame rate (BENCH-NO-STANDARD-DEMO-48 in the [bug register](../../BUGS.md)).
For v0.0.49:

1. **A standard demo in every image**: one fixed walk in Balmora and one outdoors, recorded once on the shipped CHIM
   world and kept with the source, so every machine draws the same frames.
2. **One command to run it**: plays the standard demos with `timedemo`, and writes the machine (CPU, FPU, clock,
   Chip and Fast RAM, AGA or RTG), the settings that change the frame (screen size, detail, the CHIM caches), the
   frame rate and the renderer counters to one file to send back.
3. **The hardware page leads with it** ([AmiWind on real hardware](../../REAL_HARDWARE.md)), and the results go into one
   table there, machine by machine.
4. **The same demos in the emulator** on every development build, so a frame-cost change shows up before a release,
   and an emulator figure sits beside every real one.

Until then, the steps on the hardware page give a comparable number by hand.

## Test on Amiberry, 21 October 2026

Amiberry is an open-source Amiga emulator, and it is the emulator inside the upcoming THEA1200, an A1200 replica
with CPU JIT and FPU JIT options and adjustable RAM (one visitor's report saw 32 MB of Fast RAM). A reviewer reports that
it loads WHDLoad installs and floppy, hard drive and CD images from a USB stick, offers RTG and switchable chipsets
(OCS, ECS, AGA), and launches on 4 December 2026 (an earlier report said June; the launch was delayed). Games that
run well in it will be what many people try first, so AmiWind should be checked there. The open questions and the
test order are in the [THEA1200 study](../../THEA1200_STUDY.md) (13 November 2026).

- [ ] Build Amiberry from its source in a Docker image (a new image, so the maintainer's go comes first). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi.)_
- [x] Boot the AmiWind hard disk image directly, with no Workbench needed. _(Reconciled 28 November 2026: shipped in v0.0.56. The Raspberry Pi image starts straight into Amiberry and AmiWind.)_
- [ ] Measure with 2 MB Chip, 32 MB Fast, the CPU JIT and the FPU JIT on, with the same scripted routes as the
  other emulators ([relative numbers](../../REAL_HARDWARE.md#first-measure-then-play) until a real figure exists). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi.)_

Open questions: the most RAM the replica can have; whether the reported hard drive images from USB take the AmiWind image (to confirm); whether its JIT runs
the 68040 code the game uses correctly; and its real speed (a claimed 68060 at 70 MHz is not a measurement).

## 30-minute rebuilds, 20 October 2026

The goal, set by the maintainer on 20 October 2026: a build that can load what it already made from the cache takes
30 minutes at most, wherever the change was. A build is the tool every fix, test and release passes through, so
every hour it takes is an hour taken from the game.

Two reference times show how far off that is:

- The v0.0.46-dev1 rebuild (try 2) took 3 h 02 min after one function of the shared collision converter changed: the
  CHIM stage alone took 2 h 33 min, the NPC gallery 36 min and the image step 15 min 38 s.
- The v0.0.46 release build reused the dev1 build and took about 45 minutes (an estimate from its log while it was
  still running; the real total replaces this figure when the build has finished).

The work, in order:

1. **Stop needless rebuilds.** A rebuilt unit whose output is byte-identical (by SHA-256) must not rebuild what comes
   after it, and every key must cover exactly the inputs its unit reads.
   [BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46](../../bugs/BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46.md),
   [BUILD-CHIM-VIS-ROWS-KEY-BROAD-46](../../bugs/BUILD-CHIM-VIS-ROWS-KEY-BROAD-46.md),
   [BUILD-NPC-GALLERY-REBUILT-46](../../bugs/BUILD-NPC-GALLERY-REBUILT-46.md),
   [BUILD-CACHE-NO-CUTOFF-33](../../bugs/BUILD-CACHE-NO-CUTOFF-33.md),
   [BUILD-REUSE-SCHEDULER-TOP-45](../../bugs/BUILD-REUSE-SCHEDULER-TOP-45.md).
2. **Stair walks only where something changed.** Walk the flights, the reach around a changed piece and a watch
   list, not the island (BUILD-STAIR-WALK-SCOPE-KEY-46), and in the long run replace the walk by a check from the
   game's own collision data (the next section,
   [BUILD-STAIR-WALK-BRUTE-FORCE-46](../../bugs/BUILD-STAIR-WALK-BRUTE-FORCE-46.md)).
3. **Use the whole machine, in every stage.** The 20 October build left cores idle in these places, each tracked:
   - the CHIM areas side by side: 50 min at 14.1 of 24 cores, big frames last
     ([BUILD-CHIM-REGION-FRAMES-TAIL-43](../../bugs/BUILD-CHIM-REGION-FRAMES-TAIL-43.md));
   - queues that sit with units waiting and none running between CHIM phases, and the serial pack
     ([BUILD-CHIM-SERIAL-SECTIONS-44](../../bugs/BUILD-CHIM-SERIAL-SECTIONS-44.md));
   - validation, heap gate and zone walk made of many tiny units, to be batched per worker
     ([BUILD-CHIM-STAGE-SERIAL-TAIL-36](../../bugs/BUILD-CHIM-STAGE-SERIAL-TAIL-36.md));
   - the NPC gallery on 11 cores while CHIM ran beside it
     ([BUILD-NPC-GALLERY-REBUILT-46](../../bugs/BUILD-NPC-GALLERY-REBUILT-46.md));
   - the image step: 15 min 38 s at 8.9 of 24 cores, partitions written one after another, a 281 s stall
     ([BUILD-IMAGE-UNDERUSED-32](../../bugs/BUILD-IMAGE-UNDERUSED-32.md)), the stair-walk tail of two single rooms
     ([BUILD-IMAGE-STAIR-WALK-CORES-43](../../bugs/BUILD-IMAGE-STAIR-WALK-CORES-43.md)), the body bake
     ([BUILD-BODY-BAKE-SLOWER-44](../../bugs/BUILD-BODY-BAKE-SLOWER-44.md));
   - small stages under half their cores: chim-town-seyda, hand-catalog, interior, intro, census
     ([BUILD-IDLE-STAGES-33](../../bugs/BUILD-IDLE-STAGES-33.md));
   - the resident-map step 55 to 60 percent slower than its baseline
     ([BUILD-RESIDENT-MAP-SLOWER-46](../../bugs/BUILD-RESIDENT-MAP-SLOWER-46.md)).
4. **The build says it.** The build summary's "Needs attention" list gets an entry when a build that used its cache
   still takes more than 30 minutes, naming the stages that used the time.

## Collision from what the game already knows, 20 October 2026

Decided for the project, 20 October 2026. Today the converter cuts each drawn mesh into convex collision pieces as
well as it can, and the builder then walks every step and ramp of the island to find out whether the result can be
walked: about 1.5 million stair walks in a full build of the v0.0.46-dev1 line, and hours of build time. That is
brute force on an answer the game already holds: each Morrowind mesh says what the player collides with (its
collision node, or the drawn mesh when it has none), and the movement rules (the highest step, the steepest walkable
slope, the player's size) are known from the original game and OpenMW. The dock walkway repair of 20 October
showed the cost of the old way: keeping every point of each collision piece added 55 MB of stored planes and nodes
over the island and pushed six frames over the memory budget.

The plan, in order:

1. A second collision method beside today's, selected by a builder switch. It builds collision from the game's
   collision data and the movement rules, so stairs and walkways are walkable by construction: one plate per tread
   or an invisible ramp under a flight, while the steps are still drawn as steps.
2. A check that is arithmetic instead of a walk: no standing surface lower than drawn by more than a step, no step
   higher than the step limit. Seconds instead of hours; the stair walk stays as a sample.
3. Nothing is removed. Today's converter, stair rules, stair gate and walk records stay as the first method, and the
   results they have already recorded (every passed and failed walk, by the SHA-256 of the data walked) are kept as
   the reference the new method is compared against. Each kept result says how it was made: which method, which
   rules and which build (the stair records already carry that provenance), so a later comparison can always tell
   "this is what we did then, and with which workflow".
4. A/B of both methods on the same frames: memory (bytes, planes, nodes), build time, the stair walk sample and
   in-game clips at stairs, docks and ladders.
5. The first test set is the places where we already know the answer: every flight that passes today (Balmora,
   Seyda Neen, Vivec, the Temple) must give the same result, and every fixed stair or collision bug must stay fixed.
   The new method becomes the default only after that.

Tracked as [BUILD-STAIR-WALK-BRUTE-FORCE-46](../../bugs/BUILD-STAIR-WALK-BRUTE-FORCE-46.md); the walkway memory cost as
[CHIM-VIVEC-DOCK-WALKWAY-43](../../bugs/CHIM-VIVEC-DOCK-WALKWAY-43.md).

## Cell crossings: one continuous world, 19 October 2026

v0.0.45 reads the frames around the player into spare Fast RAM, which roughly halves a crossing on a 128 MiB
machine. What is left is mostly the engine restarting the game for every new frame: measured on the v0.0.44 data,
about 220 to 260 ms of every crossing, the same with 16 or 128 MiB, because today every CHIM frame is its own
Quake map and a crossing is a full level change (the game-logic half respawns everything, the display half
reconnects and reloads its model and sound lists).

The next method ("type 1") makes the outdoors one continuous world, with the frames as a sliding window:

(Status 20 October 2026: a prototype exists but creates no people, creatures, doors or plants in the frames it
joins, so it is not the default and its first timings are not comparable with the level change; see
[Cell crossings](../../chim/CELL_CROSSINGS.md).)

- **Nothing restarts.** The game-logic and display halves stay connected the whole time; a frame is only which part
  of the island is loaded, not a map.
- **The origin moves, rarely.** Since v0.0.36 the engine uses wide coordinates by default: ±32,768 units
  (`engine/aga/src/aw_coord.h`), instead of Quake's ±4,096. A cell is 2,048 units wide, so the island is larger than
  that range, but a rebase is a separate event from crossing a border: it is triggered by how far the loaded
  surroundings reach, with a margin, and many borders are crossed at one origin. A rebase moves the loaded
  geometry too (plane distances, vertices, bounds, texture offsets, as CHIM's terrain shift already does) and the
  entities, as one coherent step. The one-cell frames are not forced by the coordinate range.
- **Entities come and go by distance.** The next frame's NPCs and objects spawn a little before the border and the
  last frame's are removed a little after, with a margin so standing on the line does not flicker; the read-ahead
  already has their data in memory.
- **One composite world from several frames.** CHIM already grafts its streamed chunks into one world model for
  rendering, collision and visibility; it is extended so the active chunks can come from several frames, with one
  owner per physical chunk so overlapping terrain margins are never loaded twice.
- **Memory that does not depend on a level reset.** Today a level change also frees entity data in bulk (entity
  strings, for example, are freed only when the map's memory is reset). Entities that come and go need their own
  reclaimable or shared memory, checked by walking the same area again and again with memory staying bounded.
- **Model and sound lists that grow.** Quake fixes these lists per map, with a hard limit of 256 each; type 1 adds
  entries during play. Freeing an asset's loaded data and reusing its list slot are different things: an entity can
  still refer to a slot, so slots get stable identities and are reused only when nothing refers to them. CHIM
  scenery already needs no list slots; this concerns actors, animations, sounds and scripted entities.
- **Saves keep a stable place.** A save records the source cell and the position inside it plus the changed object
  state, so a game restores the same way whatever was loaded.
- **Spread over many frames.** Each step runs in small pieces over many rendered frames before the border, so no
  single frame pays for the switch.

Today's method ("type 0", the level change) stays selectable, and Quake's networking stays in the code: the Vivec
Arena duel idea is for the indoor Arena, an ordinary level. The order of work, each step measured: the restart
split by its parts to find what is thrown away and rebuilt although it is the same in neighbouring frames; a design
note reviewed for its weak points (the origin shift, the model-list limit, saved games); a prototype in a small
sandbox of 2×2 frames; an A/B against type 0 on the same crossing route; then the whole island
([plan section 1](PLAN-v0.0.45.md#1-cell-crossings); the full design: [Cell crossings](../../chim/CELL_CROSSINGS.md)).

### Decisions of 20 October 2026

Decided for the project on the evening of 20 October 2026, in plain words:

1. **One streamed world outdoors; Quake levels only behind doors.** The outdoors is one continuous world and a
   level change happens when the player goes through a door into an interior. This stands as decided at noon.
2. **The streamed crossing is not the default yet.** The prototype of type 1 (`chim crossing 1`, on the branch
   v0.0.46-stream-type1; its notes join [Cell crossings](../../chim/CELL_CROSSINGS.md) when it is merged) becomes the
   default only when it carries the world's entities. Until then the level change (type 0) stays the default.
3. **What it needs, in order:**
   1. One world-state change list, keyed by reference ID: moved, dead and following NPCs, picked plants, opened
      doors and the contents of containers. A frame that joins the window is its base data plus its changes; a frame
      that leaves writes its state back; saves write the same list. This is the object and container state item of
      [the road after v0.0.44](#the-road-after-v0044-19-october-2026), with machines that have little RAM keeping
      part of the list on disk.
   2. Entity windowing: the NPCs, creatures, doors and plants of every frame in the window exist, each with its
      state.
   3. Followers and escorts cross frame borders with the player. Some quests, the main quest included, cannot be
      finished otherwise, so the companion test must pass with the streamed crossing as it does with the level
      change, with behaviour following the original game and OpenMW's rules.
   4. NPC traversal across frame borders.
4. **Every comparison like for like.** Both methods must do the same work before a figure is reported. The first
   prototype figures compared a crossing that creates the new frame's people with one that creates none; they are
   marked as not comparable and are not used as a speed-up.
5. **The menu.** The old read-ahead experiment (the Load method and Read-ahead buffer lines, built for the region
   maps from before CHIM) leaves the menu; its code stays. One Options line shows the active crossing method.

## The road after v0.0.44, 19 October 2026

Decided for the project on 19 October 2026, in this order. Each step ends in a build that works and is shipped,
as with the outdoors: the world first, then what is in it, then what happens in it.

1. **v0.0.44: By Azura's Trees!** Published 19 October 2026: the patch release with the Bitter Coast tree fix
   ([CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](../../bugs/CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md); [release notes](../../releases/notes/RELEASE-v0.0.44.md)).
2. **Bug fixes, cell crossings first.** Walking from one CHIM cell into the next still pauses the game, worst at
   cell corners ([CHIM-CROSSING-SLUGGISH-43](../../bugs/CHIM-CROSSING-SLUGGISH-43.md)). AmiWind uses the RAM an
   accelerator card has: 16 MB stays the baseline that must work, and memory past it holds the neighbouring frames
   ready, so a crossing becomes a copy in memory instead of a disk read. Loading is spread over many rendered
   frames before the border instead of one pause at it. Every change is an A/B/C run on a fixed route with edge and
   corner crossings, measured with the profiler at 16 MB and at 128 MB, and kept only when it wins. The cache
   adapts to the memory there is: 16 MB keeps what fits, 128 MB or 1 GiB keep more frames ready. It is designed
   for the load still to come: most of the open world has no NPC placements yet, and each crossing will also bring
   people, their models and their state, so those are prepared before the border too and measured on a busy town
   frame with its people in place. The open bugs
   from the v0.0.43 playtests follow, among them rocks that do not close up
   ([CHIM-ROCKS-OPEN-SHELLS-43](../../bugs/CHIM-ROCKS-OPEN-SHELLS-43.md)).
   **Then, before the interiors: one model at any angle.** Decided for the project, 19 October 2026: right after
   the cell crossings, a placement records its full rotation and scale, and the engine turns one shared model when
   it draws it, instead of storing a separate copy of the model for every tilt or scale. Measured on the v0.0.45
   world: 33,426 stored models made from only 1,400 distinct meshes, 26,477 of them tilted variants (550 MB), and
   91 % of the 713 MB of model data copies beyond one per mesh (barnacles alone in 2,022 variants)
   ([CHIM-TILT-VARIANTS-SPLIT-33](../../bugs/CHIM-TILT-VARIANTS-SPLIT-33.md)); the CHIM world is 1.32 GB of a 2.76 GB
   payload. One shared model per mesh could save up to about 650 MB, less what collision copies keep. The first step
   is a study, before any code: how the engine draws a turned model today (`R_RotateBmodel`: the viewer is moved
   into the model's frame once per model, with all three angles), how far its collision with turned models holds
   (the trace is turned into the model's frame but the player's box is not, so a tilted model is only approximated),
   what CHIM's placements do (yaw only), and what scale needs, which Quake does not have: the drawing transform,
   texture scale on scaled surfaces, the bounds used for culling, and collision sizes; then the cost per model on
   the 68040 and 68060, and the collision decision. The interiors need the
   same mechanism, so it comes first. Drawing a turned model is Quake's own path; collision is the open question,
   because Quake's movement code only collides with unturned models: either a small baked collision copy stays, or
   the collision code learns rotation, chosen by measurements on the 68040 and 68060 profiles. A world format and
   engine step, with the old storage kept selectable.
3. **Every interior of the base game, with an interior progress tracker, and interiors on CHIM too.** Measured on
   19 October 2026: the base game has 1,328 interiors; 176 are in the game today and 919 on Vvardenfell are not
   converted yet ([checklist](PLAN-v0.0.45.md#3-every-interior-of-the-base-game)). Today every interior is its own
   Quake map that carries its own copy of every mesh and texture it uses, about 2 MB a room. About 950 more rooms
   that way would add about 2 GB to an image of 3.62 GB, past the 4 GiB a drive image may hold. So the interiors go
   the way the outdoors went: each mesh and texture stored once in the shared CHIM store and placed by reference in
   every room that uses it. That comes first; then the entrance audit, the tracker and the conversion batches
   described [below](#next-the-outdoors-complete-then-every-entrance-and-every-interior-18-october-2026).
   Status, 22 October 2026: CHIM rooms are being built on the v0.0.48 line (design:
   [INTERIORS ON CHIM](../../chim/INTERIOR_STORE.md)). Measured so far: 55 test rooms on a store of 20.7 MB plus 0.59 MB of
   room maps, against 79.3 MB of today's room maps (about 3.7 times smaller); frame time, memory and door load time
   in game are not measured yet. Next goal: every interior and its exterior entrances in the game without bloating
   the image; then the game logic (MWScript) is measured.
   The rooms set aside (water, lava, over the size limit, Levitate-only, no entrance area) and how each comes back are in
   [the door graph page](../../chim/DOOR_GRAPH.md#rooms-set-aside-and-how-they-come-back).
4. **Object and container state.** The game remembers what the player changes: an object moved, taken or
   dropped, a door unlocked, a container's contents. As in the original game, only the changes are stored, each
   against the object's original record in the game data, so an untouched object or an unopened chest costs
   nothing. The changes are grouped by cell and applied as a cell loads. With 16 MB, only the cells around the
   player keep their changes in memory and the rest wait in a state file on disk; with more RAM they stay in
   memory. The saved game is that state.
5. **NPC placement.** The people and creatures of every town and interior in their places, with their inventories
   held in the object state of step 4.
6. **MWScript compiled by the builder.** The game's scripts become compact bytecode run as one state machine
   (details [below](#next-the-outdoors-complete-then-every-entrance-and-every-interior-18-october-2026)): the
   globals, journal indexes and each object's script values as small tables, scripts as checks that run only when
   their inputs change, the whole machine measured for its size and its cost per frame on the 68040 and 68060.
   Status, 23 October 2026: started with audio, at the maintainer's request ("all of the audio is already in the
   game so we should start utilizing it as per MWscript"); design and measurements in
   [MWSCRIPT_BYTECODE.md](../../MWSCRIPT_BYTECODE.md). Every script of the three masters is measured (1,207 scripts,
   942,627 bytes of source; 251 distinct functions); the builder compiles them into one file of typed bytecode
   (156,838 bytes of code, 39 % of the original editor's compiled form) with the sounds, voices and music they name
   mapped by index to the media catalogue's converted files. The engine's interpreter runs the audio, journal,
   globals, timers and distance tests (142 scripts whole, more in part); everything else is "not yet", logged once.
   EXPERIMENTAL: off by default (`dbg mwscript on`) until the in-game check. 55 % of the scripts also need AI packages,
   inventory, combat, spells or positioning, and most need object state (step 4) first.
7. **Tribunal and Bloodmoon included, the base game alone still buildable.** Decided for the project, 22 October
   2026. The expansions are part of AmiWind: Bloodmoon's Solstheim (its 144 exterior cells, then its interiors from
   the same shared interior store) and Tribunal's Mournhold, whose way in needs the scripts of step 6. A player who
   owns only the base game can still build it. The builder's first search of the game data reports which masters it
   found; if `Tribunal.esm` or `Bloodmoon.esm` is missing, it warns at once, names the missing expansion, and builds
   without it, and the summary at the end of the build repeats the warning: "Bloodmoon (and/or Tribunal) was not
   found and is not included in this build". Nothing that belongs to a missing expansion is referenced by the image.
   Bloodmoon comes first (the maintainer, 23 October 2026: it is an essential part of Morrowind): right after the
   base game's interiors and actors are in, Solstheim's 144 exterior cells go to CHIM the way Vvardenfell's did, then
   its 96 rooms by batch from the same door graph and room store, with its actors. Both expansions' audio and video
   are already converted into AmiWind by default, so what remains is the territory, not the media.

## Interiors: shell baked, takeable things as objects

Decided for the project, 21 October 2026. The maintainer: interiors cannot be fully pre-baked, because rooms are where
the things on tables and shelves are, things you can take. So an interior has two kinds of content:

- **The shell:** walls, floors, stairs, fixed furniture and fixtures. Baked into the map as today (lightmaps,
  visibility and collision compiled once).
- **Everything that can be taken, moved or opened:** items on tables and shelves, books, bottles, plates, weapons on
  racks, containers and their contents, ingredients. Never baked. At build time the builder splits each room's
  references; every such reference goes into a per-room object table, one shared model per item type placed by
  reference (the pattern of the outdoor actor table). In the engine each is a Quake entity, drawn with the light
  sampled from the baked lightmap at its spot. Its state (taken, moved, emptied) is kept per room in the save, on disk
  on machines with little RAM.

Measured first: a pass counts the takeable objects per room (entities, memory, draw cost on a 68040); a busy room may
group its untouched clutter into one object until the player touches it. Proven small in v0.0.47 with indoor mushroom
picking ([HARVEST-INTERIOR-PICK-47](../../bugs/HARVEST-INTERIOR-PICK-47.md)). Order: interiors next after v0.0.47, then
object and container state, then the game logic (MWScript compiled to bytecode). Report:
[INTERIOR-PLACED-ITEMS-47](../../bugs/INTERIOR-PLACED-ITEMS-47.md).

Status, 22 October 2026: CHIM rooms are being built on the v0.0.48 line (design:
[INTERIORS ON CHIM](../../chim/INTERIOR_STORE.md)). Measured so far: 55 test rooms on a store of 20.7 MB plus 0.59 MB of
room maps, against 79.3 MB of today's room maps (about 3.7 times smaller); speed and memory in game are not measured
yet. Next goal: every interior and its exterior entrances in the game without bloating the image; then the game logic
(MWScript) is measured.

## Distant views without pop-in, and the screen the Amiga need not redraw, 19 October 2026

Two engine items from the maintainer's playtest of v0.0.44, both measured before anything becomes a default.

**Nothing is cut where the fog is still see-through.** Bridges that appear piece by piece and hillsides seen
through before they turn solid ([CHIM-BRIDGE-POP-PIECES-44](../../bugs/CHIM-BRIDGE-POP-PIECES-44.md),
[HORIZON-POP-29](../../BUGS.md#fix-index), [HORIZON-HOLES-31](../../bugs/HORIZON-HOLES-31.md),
[VIVEC-DISTANT-BRIDGES-32](../../bugs/VIVEC-DISTANT-BRIDGES-32.md)) all come from a distance cut made while the fog in
front of it is not yet fully opaque. The maintainer's examples (19 October 2026): Vivec's walkways cut in the
middle at a distance, Balmora's walls, hillsides and the Ghostfence; all of them should stay solid. Proposed order,
cheapest first: (1) the fog rule below, a settings and builder change with no new drawing code; (2) long structures
(walkways, town walls, the Ghostfence) cut as one piece at one distance, so they fade into the fog together instead
of losing their middle; (3) the far shell in flat fog colour, measured in the sandbox; (4) as a fallback if the
68040 cannot afford (3), a painted horizon: a 360-degree silhouette strip per frame, rendered by the builder and
drawn like the sky with no 3D work, flat (no parallax) and so only for what lies far behind the fog. Games with fog
and little compute avoid this with one rule: the fog reaches
full opacity before anything is dropped, so an object only ever emerges from the haze. First step: every distance
cut (object draw distance, frame and chunk edges, the far band) at or beyond the fog's full-opacity distance, per
region, with its cost measured, and a builder check that refuses a cut closer than the fog end. Status, 20
October 2026: (1) and (2) are in source as the switches `dbg fog rule` and `dbg cut groups` (bits of the far detail setting `aw_cull`; structures found by the
CHIM builder, a `.cut` sidecar per frame map) with the builder's fog check; both off until the maintainer has seen
the in-game A/B; the inventory of every cut and the cost on paper are on
[CHIM-BRIDGE-POP-PIECES-44](../../bugs/CHIM-BRIDGE-POP-PIECES-44.md). Then the
[island cut-out](../../DISTANT_TERRAIN.md#horizon-ponderings-the-island-cut-out-19-october-2026) for the far skyline.
Its form, settled the same day: one opaque far shell of the whole island (terrain plus the silhouettes of
buildings, towers and bridges) in the fog's colour, drawn through the engine's existing solid-surface path
(`D_DrawSolidSurface` in our AmiQuake source) as its own surface class with real depth, built as one coherent
model, loaded before the detail it stands in for; its edge cost against the work it saves is measured on the
68040 and 68060 profiles first. The shell and the world streaming are designed as one system (one handover
distance tied to the fog, the shell split along the streamed chunks, a late chunk showing its silhouette instead of
a hole): [near and far as one system](../../chim/CELL_CROSSINGS.md#near-and-far-as-one-system-upcoming-direction). Once it
passes the sandbox measurement it becomes the default distant drawing; today's horizon methods stay selectable
(decided for the project, 19 October 2026).

**Only the 3D window goes through the conversion.** The engine converts its chunky picture to AGA's bitplanes
every frame, from the top row down to the lowest changed area (Quake's update rectangles), so the HUD's lines
below the 3D view are skipped only when nothing in the HUD changed. To measure: rows converted per frame next to
the conversion time, in a normal build and with the debug HUD. If the HUD is changed most frames, it moves to its
own planar screen area set up by the Copper, redrawn only where a value changes, and the conversion covers only
the 3D window. Hardware sprites take the small moving overlays (crosshair, pointer, text cursor); they cost Chip
RAM DMA and few colours, and a scanline holds at most eight, so they are not for whole HUD bars or particles.
Measured on the emulator first, and on a real accelerated Amiga before any claim.

## Colour: AGA ramps for the ash, the blight and Red Mountain, 19 October 2026

Decided for the project on 19 October 2026: AmiWind uses what AGA can show. AGA picks each of its 256 on-screen colours
from 16.7 million (24-bit), so smooth ramps are possible where the old 12-bit chipset banded them. Measured on the
v0.0.44-dev1 palette: of a 160-colour grey, ash, brown, rust and red chart (20 hues by 8 brightness steps), today's
single shared 256-colour palette has only 56 near matches; dark reds fall into brown, the darkest steps lose their
red, and the mid reds jump. A smooth grey to red ramp gets 11 colours.

The plan:

1. **A reserved ash and red ramp** of about 30 to 40 palette slots for the Ashlands, the Red Mountain region and
   blight storms, chosen from the original game's textures and fog colours of those regions.
2. **Colour grading per region:** fog, sky and light tinted toward that ramp where the original weather does it
   (ash storms, blight storms), measured for what it costs per frame.
3. **A palette per region,** if one shared palette cannot hold it: AGA can switch its 256 colours between areas, so
   the Ashlands can have more of their reds than the Bitter Coast needs. Decided the same day: a gradient, not a
   switch: the closer the player is to Red Mountain, the more of the palette goes to the ash and red ramp, in rings
   around the mountain, so the colours shift as the land does: the blue sky toward the mountain meets more and more
   grey, brown and red, so Red Mountain looks menacing before the player gets there. Measured first: what the switch costs at a
   region border and what the surface cache needs.

4. **Ash and blight storms with AmiQuake's own particles** (maintainer, 19 October 2026): windblown ash and blight
   dust from Quake's particle system (`r_part.c`: the pool, its ramps and per-particle velocity and gravity),
   blown along the storm's wind and coloured from the ash and red ramp, with the count set by what a frame can
   afford on the 68040 and 68060. No new engine feature first; measured for its cost per frame.

Every step is an A/B against the original game at the same place and time, with stills and a short clip.

## Next: the outdoors complete, then every entrance and every interior, 18 October 2026

**v0.0.43, published 19 October 2026: every exterior cell of Vvardenfell on CHIM** (1,409 cells: 1,348 in
one-cell region frames and 61 in town frames, [what these numbers count](../../chim/CELL_TRACKER.md#what-we-count); [release notes](../../releases/notes/RELEASE-v0.0.43.md)). **v0.0.44: By Azura's Trees!**, the patch
release that followed, was published on 19 October 2026: the trunk shape guard had made the Bitter Coast trees too
large for memory, and v0.0.44 fixes it ([CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](../../bugs/CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md);
[release notes](../../releases/notes/RELEASE-v0.0.44.md)). After it come bug fixes, the pauses when crossing from cell to cell first, and
every interior missing from the base game (below; step by step in the [v0.0.45 plan](PLAN-v0.0.45.md)).

History, as written during v0.0.43 (all of it is done; v0.0.43 shipped the whole outdoors): after v0.0.43-dev2 the cells still classic
are the ones held by the stair walk (Ald-ruhn, Maar Gan, Suran and one rope bridge cell, with the town cells
around them), eight Balmora border cells and fourteen open-sea cells; the last two are fixed, the stair fix is
in the shared converter. v0.0.43-dev3 is meant to be the first build with the whole outdoors on CHIM
([progress tracker](../../chim/PROGRESS_TRACKER.md#history-current-state-as-written-24-october-2026)).

**Milestone, 18 October 2026: every exterior cell converted to CHIM.** The v0.0.43-dev3 build converted the
whole outdoors of Vvardenfell to CHIM in one run (1,351 frames: 1,348 region frames and 3 town frames; the stair gate passed every flight it walks, but it
does not catch everything: walkways where the player sinks into the planks, such as the Vivec docks, are still
broken, [CHIM-VIVEC-DOCK-WALKWAY-43](../../bugs/CHIM-VIVEC-DOCK-WALKWAY-43.md)).
Its image step then stopped on a check that had never seen a world with no classic maps left
([BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43](../../bugs/BUILD-IMAGE-ALL-CHIM-PREFLIGHT-43.md)); the check now counts the CHIM
maps, and the whole outdoors shipped in v0.0.43.

**After the v0.0.44 patch, decided for the project on 18 October 2026: entrances and interiors.**

1. **An entrance audit, island-wide.** From the game data, every load door (outside to inside, inside to
   inside, inside to outside) is checked against the build: the destination interior is converted and in the
   image, the door shows its prompt, the player arrives standing inside the room and not in a wall, and a door
   leads back near the entrance. Doors to rooms left out on purpose are named with the reason. It is a data
   check, not a walk through every door.
2. **An interior progress tracker,** the interior twin of the exterior cell tracker: one row per interior cell
   with its entrances, whether it is converted and in which build, its limits (inline models, room memory,
   coordinate range), its audits (stairs, lighting, actors, harvestables) and a status colour with the reason
   for anything left out. It is shown in the Toolkit, linked from the doors on the exterior map, published as a
   reference with every build, and fed after every build like the cell tracker.
3. **Missing interiors become conversion batches,** through the interior procedure
   ([interiors over a limit](../../INTERIOR_SECTIONS.md)): numerous decorative meshes as sprites, per-mesh recipes,
   sections cut at hallways and doorways. Vivec's rooms left out so far come first.
4. **Ambient sound from the game's own sound markers, if it is cheap enough to fit, decided for the project on
   18 October 2026.** Morrowind places invisible marker objects that play a looping sound where they stand (boats
   creaking at a pier, a hull under the planks) or carry an effect (waterfall mist, steam, sprays): 2,565 sound
   markers and 778 effect markers across the game data. Since v0.0.43 the builder keeps them as invisible
   objects, never drawn and never solid, and writes a table of them with each build (position, sound file,
   volume and range from the original records). The sound markers then become looping ambient sounds through
   Quake's own static sounds, with their range from the original record (a fallback where the record stores
   none), measured for their cost in the mixer. The effect markers follow later, as Quake particle emitters.

**After the interiors and the fixes that come with them: the game logic.** With the world and its rooms in
place, the work turns to what happens in it: MWScript, the game's own script language, compiled by the builder
from the original scripts in the game data (below); dialogue conditions and quests; NPC and creature behaviour; combat, magic,
inventory and services. As everywhere else, the original game's records and behaviour are the reference for what
it should do, OpenMW the readable reference for how it fits together, and AmiQuake's machinery (QuakeC, entities,
the server loop) the means, measured for its cost on the 68040 and 68060.

**MWScript compiled at build time, decided for the project on 18 October 2026.** The Amiga does not interpret the
game's script text while it plays. The builder parses every script once into compact bytecode (or QuakeC), folds
constants, drops dead branches, and turns the scripts that run on every frame into cheap event checks. Behaviour
stays identical, quirks included: some of the original scripts depend on odd timing and corner cases, and quests
rely on them, so each optimization is checked side by side against the original game (and OpenMW) before it is
kept. Optimized, never changed. The one exception is the original's known script and engine bugs that OpenMW
fixes: AmiWind takes the same fixes, written in its own code and each named with the OpenMW issue or change it
follows, so a player sees the behaviour OpenMW players see. These fixes are on by default.

## Near future: the baseline stays, extra RAM becomes speed, 16 October 2026

The game keeps working on the current memory setup (the reference configuration and its budgets decide every
gate), and uses more RAM as caches when a machine has it: a larger surface cache, resident streamed chunks,
prefetch, visited interiors kept, read caching. Details: [the cache plan](#the-cache-plan-extra-ram-spent-on-not-doing-work-twice-16-october-2026).

## Near future: one game for the 68040 and the 68060, 16 October 2026

Project decision, 16 October 2026: one game binary that recognises the machine at start-up.
The 68060 plan, its rules and steps: [AmiWind on the 68060](../../68060.md).

- [ ] The engine reads the CPU and FPU type at start-up (the system's attention flags) and picks its 68040 or its
  68060-tuned version of each hot routine (span drawing, edge clipping, the surface cache builder) once, through
  a function pointer. The 68040 path stays the baseline; the 68060 path is our own measured code, pixel-identical
  at the same poses, and avoids the instructions the 68060 emulates in software. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] The CPU support library (`68040.library` or `68060.library`, the user's own, never shipped by us) either set
  when building or dropped into the game disk's library folder afterwards; the boot script loads the one
  matching the CPU. Default folder when building: `amiga-libs` next to the Morrowind `Data Files` folder, used
  when present; `--amiga-libs DIR` chooses another. The hardware guide keeps the
  [compatibility roadmap](../../REAL_HARDWARE.md#compatibility-roadmap). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi.)_
- [ ] If the CPU needs a library that is not there, the game says so in plain words (which file, where to put it)
  instead of crashing on the first emulated instruction. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Emulators, real Amigas and the Raspberry Pi.)_

## Goal: every exterior on CHIM, 16 October 2026

Project decision, 16 October 2026: everything above ground (and the sea around it) is CHIM; interiors are each a
Quake map or CHIM, whichever suits the room. When every exterior cell is CHIM, the classic region maps leave the
game: no edges between CHIM and classic cells, no border copies of classic objects in CHIM frames, no object
stored many times over, one world format outdoors. The classic region builder stays in the code, selectable for
A/B regression tests, but no build ships it. The path: v0.0.41 (rings 0 to 4 with the Bitter Coast and Azura's
Coast whole), the batch import of the easy cells in v0.0.42, the remaining cells by weight, the seabed cells and
the open sea, then Solstheim ([v0.0.42 working plan](PLAN-v0.0.42.md)).

## v0.0.42: Complete Vivec (the city), 16 October 2026

Project decision, 16 October 2026: v0.0.41 ships the first regional build (More Fixes, Fewer Planes
(A Telvanni Root Story)); v0.0.42 completes the city of Vivec.

The step-by-step checklist, with what counts as done for each step, is the
[v0.0.42 working plan](PLAN-v0.0.42.md).

- [ ] `dbg orbit` (planned): an inspection camera that orbits the object under the crosshair, a world position or an
  original reference number, with the debug HUD, noclip and god mode on; mouse wheel for distance; orbit speed
  settable (a number of degrees per second, and + / - while orbiting, 0 to hold still); right click or Esc
  restores everything. A photo variant, planned as `dbg orbit photo`, hides the HUD and all interface for
  full-screen promo clips. Built on Quake's chase camera; the test harness records one orbit as a short clip. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] The stair gate only where something changed: each flight walked once, a pass kept by the SHA-256 of what it
  read, and known-good stair records (place, behaviour, hash; no game data) shipped in the repository so a build
  from unchanged data skips the walk ([plan 1.0b](PLAN-v0.0.42.md#10b-the-stair-gate-walk-each-flight-once-keep-every-pass-ship-the-known-results)). _(Reconciled 28 November 2026: replaced: Stair walks were stopped for the project; the stairs are checked by geometry on the collision data instead.)_
- [ ] `dbg flyingcam` (planned): a fly-over camera that spirals across the whole island at a set speed and
  height above the ground, from the coast inwards like the CHIMport's own ring order, and slows to a stop over
  the highest terrain point, on Red Mountain (found from the land records). Flown in noclip and god mode by default;
  speed and height settable; `hud on` / `nohud` for the debug HUD; `photomode` for full screen without the
  player's stats interface; Esc ends it and restores every setting. Uses: a streaming and frame-time run over
  every CHIM cell (memory, load hitches, missing or broken cells seen in one pass) and a promo clip.
  A tracking-shot variant, planned as `dbg flyingcam mountain`, starts at eye height, climbs past the top of the
  Ghostfence and comes to rest on the summit of Red Mountain. Both fly smooth, steadicam-like shots: head bob and
  view sway off by default. Both go on the test list: a fly-over of every
  release candidate, and, as more of the island is on CHIM, the whole-island performance check against the
  previous release's fly-over. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] Seabed cells (land records entirely under water) planned and converted as their own CHIM cells
  ([CHIMPORT-OCEAN-LAND-41](../../bugs/CHIMPORT-OCEAN-LAND-41.md)); interior creatures placed, the demigod Vivec first
  ([INTERIOR-CREATURES-MISSING-41](../../bugs/INTERIOR-CREATURES-MISSING-41.md)). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates. The seabed cells are still read as open sea (its register entry is open); the creatures of the rooms have been placed since v0.0.62-dev1.)_
- [x] Every Vivec interior in the build. Today 14 of 144 rooms are left out: 11 over the 220 placed-model limit,
  4 over the room memory budget (one by 964 bytes), 1 past the coordinate range. In order: numerous plants as
  sprites, per-mesh reduction measured as an A/B, sections cut at hallways and doorways, recentring
  ([Interior sections](../../INTERIOR_SECTIONS.md#interiors-over-a-limit-the-order)). _(Reconciled 28 November 2026: shipped in v0.0.68. Every room of the three masters is in the game.)_
- [ ] Vivec himself in his palace: the demigod floats above the floor, meditating in the lotus position, as in the
  original (his own idle pose and hover height; the actor ground check accepts a floating actor where the
  original places one). _(Reconciled 28 November 2026: carried into the roadmap: Animation.)_
- [ ] The city frame owns only the city's cells, on whole-cell borders
  ([CHIM-VIVEC-FRAME-WIDE-41](../../bugs/CHIM-VIVEC-FRAME-WIDE-41.md)); the two banner-draped giant mushroom caps closed
  ([MESH-VIVEC-CAP-GAP-38](../../bugs/MESH-VIVEC-CAP-GAP-38.md)). _(Reconciled 28 November 2026: carried into the roadmap: Placed objects.)_
- [ ] The open Vivec entries of the bug register reviewed: each one still real, fixed, or replaced by the whole-city
  frame, with evidence; the still-real ones fixed or scheduled. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] Vivec's interior plants that cost frame time drawn as sprites, measured in game. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [x] The batch import of the easy cells (maintainer, 16 October 2026), once Vivec is done: every converted cell with all
  audits passing and comfortable memory headroom joins CHIM in one step, whole regions where possible. Measured
  16 October: 524 such cells outside v0.0.41, 459 of them with at least 2 MB of headroom (Ashlands 157, Molag Amur
  91, West Gash 77, Ascadian Isles 58, Sheogorad 53, Grazelands 53, Red Mountain 35). Every CHIM edge removed is a
  frame that no longer carries copies of a classic neighbour's objects, and every classic region map retired is
  one of the old, overlapping maps gone. Order by weight (maintainer, 16 October 2026): the lightest cells first, then
  the heavier, the heaviest last, each step measured again with the current builder (CHIMport) and prechecked in
  the CHIM stage before one build. Converting the light cells first turns the heavy cells' classic neighbours into
  CHIM, which removes the border copies that push them over; the heaviest then go through the over-budget
  procedure. _(Reconciled 28 November 2026: shipped in v0.0.43. Every outdoor cell of Vvardenfell joined CHIM.)_
- [ ] The builder names the neighbour overlap (maintainer, 16 October 2026): each frame's memory peak split into its own
  objects, border copies from CHIM neighbours and border copies from classic neighbours (a model used by the
  frame's own objects counts as its own). The heap gate's failure message, the heap report and the master
  builder's over-budget summary say how much of a peak is classic-neighbour overlap and from which cells, and warn
  on tight frames (over 90 %) where that share is large: those neighbours go first in the light-to-heavy order. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] An automatic cause overview for every frame over the budget or tight (maintainer, 16 October 2026: "show it in the
  logs or errors ... what exactly caused the heap excess"): in the log, the error, the heap report and the master
  builder's summary, the peak by kind (drawn, collision, terrain, textures; collision planes and nodes no longer
  counted as drawn), by source (own cell, classic and CHIM neighbours), the top models with their heavy part
  (planes, clipnodes or faces), tilted copies per mesh, collision fallbacks with their reasons, which top meshes a
  recipe covers, and a one-line hint per cause pointing at the CHIMport procedure. The Polycount inspector shows
  the same overview next to its heatmap. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] The remaining cells, by weight: a table generated from the tracker after every build (cell, place, region,
  memory headroom, placed faces, status), lightest first, in the CHIMport guide. Measured 16 October, after
  v0.0.41 and the easy batch 54 Vvardenfell cells would remain: the inland lava group (24 cells, light but one
  shared lava frame group with 175 KB headroom); settlements and heavy spots with 1-2 MB headroom (Zergonipal,
  Bal Isra, Zainab Camp, Dren Plantation, Erabenimsun Camp, Urshilaku Camp and eight more); tight cells under
  1 MB (Suran, Vos, three Red Mountain cells, one in Sheogorad); four over budget (Tel Vos 57 KB, cells in
  Sheogorad, Red Mountain and the Grazelands); four failing other audits (Ald-ruhn, Maar Gan and two more); and
  Caldera, never converted. Each group is worked through in that order, measured again first. _(Reconciled 28 November 2026: replaced: Every outdoor cell of Vvardenfell joined CHIM in v0.0.43, so no cell is left to list.)_
- [ ] The inland lava group as ordinary region cells, with the lava stored once: the lava surface a shared,
  content-keyed piece every lava cell references (as the shared ocean chunk and CHIM's terrain references), so
  no lava is stored twice on disk or in memory (maintainer, 16 October 2026: avoid duplicates). Measured first: each
  of the 24 cells built on its own against the memory budget. The other options stay open and selectable, as
  every method does: smaller lava frame groups split along natural breaks, the shared lava surface on its own,
  and ordinary cells with each cell's own lava; all three are measured, the default is the maintainer's choice. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga. The lava cells joined CHIM in v0.0.43; storing the lava surface once is left.)_

## Effects to investigate: Quake machinery first, 16 October 2026

Maintainer request, 16 October 2026: future effects start from what AmiQuake already draws, mapped onto the Morrowind
data, before any new engine feature ([IDEAS](../../chim/IDEAS.md#the-ghostfence-as-a-quake-turbulent-surface)).

- [x] The Ghostfence and the Ghostgate: the upright shimmering curtain between the pylons (electricity and water
  at once) as a Quake turbulent surface (the default of a build from v0.0.47-dev1, commit 43abedc7; `dbg ghostfence
  off` draws it still). Textures named with a leading `*` are drawn by the warp that ripples
  water, slime, lava and Quake's upright teleporter fields; our lava already uses it. The fence's energy texture
  becomes such a texture on the fence walls, with no new engine feature.
- [ ] The electric pulse: a flickering light style (Quake's animated light patterns) on the fence's glow, so the
  light around it pulses like the original's shimmer. _(Reconciled 28 November 2026: carried into the roadmap: World effects.)_
- [ ] Smoke plumes rising from the lava pools (maintainer, 16 October 2026: "they can be massive, use AmiQuake cheap
  ones"): large animated Quake sprites over the pools the build already records. A sprite is one camera-facing
  picture, so a massive plume costs what a small one does (one quad, a few frames), with its outline kept like the
  tree sprites. The plumes can be intense: two or three overlapping, nearly opaque smoke sprites per pool at
  different sizes and animation phases give a thick, churning column for the cost of three quads. Quake's
  particles (`pt_fire`, 1-4 pixel squares) only as a few embers close by; a plume of particles would cost
  hundreds per frame. _(Reconciled 28 November 2026: carried into the roadmap: World effects.)_
- [ ] Each effect A/B'd against the original at the same pose, headlamp off, before it is adopted. _(Reconciled 28 November 2026: carried into the roadmap: World effects.)_

## v0.0.41 "More Fixes" and v0.0.42, 16 October 2026

v0.0.41 is a fix release, published once rings 0, 1 and 2 are complete. v0.0.42 brings rings 3 and 4
(149 and 138 cells, all converted) to CHIM. Planned:

- [ ] Builder: chim stage key only its own inputs; stair walks and units reused by hash; every worker used
  ([BUILD-REUSE-KEYS-TOO-BROAD-35](../../bugs/BUILD-REUSE-KEYS-TOO-BROAD-35.md)). Lava regions measured against the
  storage budget before a build. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [ ] Town frames own only the town's cells, on whole-cell borders, Vivec first
  ([CHIM-VIVEC-FRAME-WIDE-41](../../bugs/CHIM-VIVEC-FRAME-WIDE-41.md)); closed giant mushroom caps in towns
  ([MESH-VIVEC-CAP-GAP-38](../../bugs/MESH-VIVEC-CAP-GAP-38.md)). _(Reconciled 28 November 2026: carried into the roadmap: Placed objects.)_
- [ ] Mesh optimizer threshold measured (50 to 400 faces); a Dwemer ruin by the lava pools (cells 8,0, 9,2). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga.)_
- [ ] Interior map: each original interior cell, our maps and their format (BSP29 or CHIM), built or excluded
  with the reason, doors that reach it; exterior entrances first. Shown in the tracker's Interiors table. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools. The progress tracker lists every room of the three masters with its state.)_
- [ ] Planar merge and the mesh optimizer for interiors; the 14 excluded Vivec rooms measured again; a CHIM interior
  trial; the Arena Pit's polycount reduced. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: Speed and memory on the Amiga. Every room is in the game as CHIM rooms or a room map of our own.)_
- [ ] Inventory: the original posture per weapon type (A/B with the original game), the title plaque, picked
  mushrooms shown. A stats screen on O. A separate switch for combat speech gating. _(Reconciled 28 November 2026: carried into the roadmap: Inventory.)_
- [x] Quest journal indices as a small table, with a `dbg journal QUEST INDEX` command. _(Reconciled 28 November 2026: shipped in v0.0.69. The debug console's quest command shows every stage of every quest and where it is set.)_
- [ ] Toolkit: a settlement list from your own game files. Done: the polycount inspector opens a build's world
  from its address (`toolkit_serve.py --chim-world`). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] Full rotation and scale in the CHIM placement record: one drawn model per mesh, collision kept per tilt;
  41-57 % less model data in the cells over budget ([IDEAS](../../chim/IDEAS.md#memory)). _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The builder, its caches and the gates.)_
- [x] Telvanni towns (Vos, Sadrith Mora) fit with per-mesh recipes
  ([CHIMport](../../chim/CHIMPORT.md#when-a-cell-does-not-fit-the-memory-budget)). _(Reconciled 28 November 2026: shipped in v0.0.43. Every outdoor cell of Vvardenfell joined CHIM.)_
- [x] Whole-region CHIM for the lava regions; revisit Seyda Neen, Balmora and Vivec optimizations. _(Reconciled 28 November 2026: shipped in v0.0.43. The town optimizations are part of the speed work.)_
- [ ] Tracker: inclusion by release with a percentage, label fixes, world data size per build. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_
- [ ] Bug tracker: an "introduced in" commit for regressions; bugs filed from one validated input file. _(Reconciled 28 November 2026: carried into the roadmap's work outside the game features: The Toolkit and the project's tools.)_

## v0.0.41 candidate - visibility aprons, 15 October 2026

[CHIM-VISIBILITY-APRON-SCOPE-41](../../bugs/CHIM-VISIBILITY-APRON-SCOPE-41.md) - The combined world stopped at Tel Uvirith, original cell (10, 1), because
its approved fixed stronghold snapshot required a source radius of zero.
Regional frames now audit neighbouring cells for separate aprons. The repair
keeps visibility snapshots bound to each original cell across all frames that
audit it. Unknown scripts and unaudited references remain visible. Runtime
quest progression is still deferred; complete conversion and native/package
acceptance remain pending. Coverage counts are unchanged.

## v0.0.41 candidate - window support, 15 October 2026

[CHIM-WINDOW-TOWER-SUPPORT-41](../../bugs/CHIM-WINDOW-TOWER-SUPPORT-41.md) - The combined v0.0.41 world build stopped while mounting four Nordic windows
from original cell (7, 22) into the adjacent frame apron. Their supporting
thatched tower was present, but the facade search accepted only model names
containing "house". Exact source triangles support all four windows under the
existing distance and outward-normal checks.

The candidate recognizes the original thatched-tower model in both local and
neighbouring facade searches. It keeps original reference ownership, geometry,
collision, mounting range and clearance. Arbitrary props are still rejected.
The failing build is preserved; complete conversion, native comparison and
fresh package readback remain pending. Coverage counts are not promoted.


15 October 2026, v0.0.41 candidate: 50 focused lava/polygon/terrain checks
and 47 emulator preset/launcher checks pass. Both original failing chunks pass
coverage against the unchanged cached geometry. Full combined-world, exact
source suite, native, package and shipment checks remain pending.

## v0.0.41 candidate - lava coverage, 15 October 2026

[CHIM-LAVA-DUPLICATE-VERTEX-40](../../bugs/CHIM-LAVA-DUPLICATE-VERTEX-40.md) - The v0.0.40 combined-world build stopped on two chunks in cell (2, -2).
Readback of the exact cached units found five affected coverage samples:
each has one lava surface and lava contents (-5) at the required depth.
A tiny edge collapses to identical adjacent vertices when the chunk is
translated into float32 frame coordinates. The polygon test mistook this
zero-length edge for a boundary through every sample.

The v0.0.41 candidate skips only exactly identical adjacent XY vertices.
It preserves edge ambiguity, outside rejection and empty/degenerate rejection;
no geometry, collision, pool height, tolerance or engine format is changed.
Full-world validation, native checks, fresh package readback and delivery
remain separate and pending. No coverage count is promoted.

## Compiled apron selection, 15 October 2026

CHIM-FRAME-STATIC-SEAM-40 — The full combined conversion found a conservative
source box overlapping an apron although the compiled rock footprint ends
0.83 game units outside it. The selection now records and excludes only external
references whose compiled pieces all miss that apron. Owned originals, reaching
pieces and missing-piece failures remain protected. The original reference and
compiled boxes remain in the source receipt. All 68 focused checks pass.
The preceding source passed 4,218 tests: 4,212 passed, three Windows checks
skipped and three tracked Census cases were expected failures. The later source
requires its own full suite and combined validation. Native, package and shipment
acceptance remain pending; no converted or accepted coverage count is promoted.

[Canonical report](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

## Paired boundary validation, 15 October 2026

CHIM-FRAME-STATIC-SEAM-40 — The latest v0.0.40 paired conversion passes structural, heap, zone-walk and
stair validation. The 3,836 tested steps and ramps pass; 610 advisory results
remain recorded. Across 2,816 paired positions, full-static support states agree
and the maximum supported-height difference is 0.000077 game units. Terrain,
water and common standing-hull controls agree. The complete 369-frame successor
is being built from the same converter source; its acceptance remains pending.
The exact source full suite is running. Native gameplay, other boundary segments,
fresh package readback and shipment remain separate unfinished gates.

[Canonical report](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

Release preparation, 15 October 2026: all 369 combined candidate frames pass
conversion and structural, heap, zone-walk and stair validation. A later
combined ownership failure keeps the candidate held; corrected compiled-world,
native and package acceptance remain pending. Complete rings 0, 1 and 2, original
references, actors, horizons and visual/collision seams remain release gates.
See [release preparation](../../releases/notes/RELEASE-v0.0.40.md) and
[the static seam report](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md).

## Owner apron follow-up, 15 October 2026

The source owner check found twelve additional references in the sampled
regional apron: four placements of the fourth kelp mesh, four objects already
deferred by Seyda, and four nonsolid grasses represented by existing sprites.
The successor retains all four original kelp models. Regional aprons now honor
the included town's exact declared deferrals; nonsolid grasses retain the same
hash-verified sprite bytes and original transforms instead of duplicate meshes.
Unrecorded missing owners, changed original identities and corrupt sprite assets
still fail. The existing ownership validator is unchanged. Forty-seven focused
checks pass, including serialized ownership and sprite corruption controls.

The earlier authored-collision source passed 4,213 tests: 4,207 passed, three
Windows-only checks skipped, and three tracked Census expected failures. This
does not certify the later source. Combined conversion, native seams, gameplay,
fresh packaging and delivery remain pending; no coverage acceptance is promoted.

[Canonical report](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md).


## Combined-world gate update, 15 October 2026

All 369 frames in the combined candidate passed conversion, structural,
heap, zone-walk and stair validation on 15 October 2026. This establishes a
conversion result for that exact source, not native or packaged acceptance.
The initial comparison measured six of 547 original-cell boundary segments:
five agreed, while southern Seyda between (-2,-12) and (-2,-11) had 477
full-static support disagreements. Later scoped results are recorded below;
the remaining 541 segments are unmeasured.

The regional scenery apron first reduced the southern Seyda comparison from
477 to 69 support-status disagreements. Original reference 463188 had identical
63 rendered faces but 40 collision hit-presence disagreements in 588 rays:
the regional path retained the authored RootCollisionNode while the legacy
Seyda carrier omitted it. A CHIM-only supplement verifies the original NIF and
visual hashes, preserves carrier bytes and appends the original authored hulls.

The corrected Seyda frame now compiles with zero structural failures and passes
heap and zone-walk checks. Compared with the repaired regional frame, the same
boundary has zero full-static support-status disagreements across 2,816 samples
(5,632 queries); terrain and water controls also agree. Its complete stair gate
is unfinished: the parallel run exceeded its memory limit and was stopped by
out-of-memory termination. A passing boundary sample is not a complete stair,
combined-world, native or package pass.

The combined attempt then stopped at ownership validation before packing:
original kelp references, including 463098, were omitted from the Seyda frame.
These references are present in the original source carrier and absent from the
existing flora sprite receipt; a legacy dressing filter removed them. The next
source correction retains only the three known original kelp meshes 01/02/03,
binds additions to the original scenery index and leaves unrelated deferred
dressing unchanged. All 43 focused Seyda, town and ownership checks pass.
Compiled verification of this later correction, native checks and packaging
remain pending. The earlier source's running full suite does not certify it.
[Static seam](../../bugs/CHIM-FRAME-STATIC-SEAM-40.md) and
[boundary ownership](../../bugs/CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md).


## v0.0.41-dev1: ring3 feasibility after v0.0.40 delivery

Current work remains v0.0.40; no v0.0.41 version switch has begun.
Begin this expansion after the v0.0.40 playtest and matching source are delivered.
The 15 October tracker identifies 149 Vvardenfell ring3 cells. Seventeen already
lie within the current town ownership cores; none is an existing regional core.
The provisional extension therefore needs 132 regional frames: 129 currently
eligible by offline status and three held cells. Retaining the current frames
would give 501 frames before pocket and routing reconciliation. These are
feasibility counts, not new converted, native-checked or packaged coverage.

| Held ring3 cell | Retained failed checks |
| --- | --- |
| Ald Velothi (-11,15) | Hull-chain limit and memory fit; headroom -280,976 bytes |
| Ald Daedroth (11,20) | Hull-chain limit and memory fit; headroom -206,256 bytes |
| Tel Mora (13,14) | Memory fit; headroom -2,641,936 bytes |

Reassess those older per-cell findings on the next pinned source. Keep all holds
explicit; excluding a cell must also pass the enclosed-pocket check. Reuse the
existing original-cell selection, ownership/dependency records, palette, source
archives, compiled hulls, shared terrain and far horizon layer. Preserve separate
aprons and exclude replaced legacy terrain/scenery from compilation and payloads.
Resolve the current static seam before extending its boundary checks inward.

Across these 149 cells the original-reference accounting includes 8,430 statics,
4,511 flora, 63 activators, 1,308 containers, 62 doors, 16 items and 318 lights.
It separately defers 37 NPCs, 455 creature references and 280 meshless lights.
Flora placements do not by themselves establish their runtime conversion policy.
Retain original reference types, dependency copies and all unimplemented gameplay.
Solstheim is outside this ring3 scope. Revalidate compiled contact, memory,
stairs, horizons and both sides of each handover before native and package gates.

## v0.0.40 release scope - 15 October 2026

**v0.0.40: Rings 0, 1 and 2 of Vvardenfell in Full CHIM** is the selected title. Rings 0-2
are the complete planned CHIM conversion scope; other exterior cells retain the
legacy route except already converted CHIM towns. Door-entered interiors remain
independent. All 336 ring cells appear in the 435-cell spatial plan; that plan
is not a package manifest. The combined 369-frame world, preserved horizons,
original references, deferred features and adjacent visual/collision seams must
pass their gates before release. The combined conversion has passed; the later
source repair needs its own checks and compiled boundary verification. See
[coverage](../../chim/CELL_TRACKER.md) and
[ownership](../../bugs/CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md).

Public gameplay images must be actual AmiWind captures. Original-game reference
images remain private; the previous exception is removed and the export
regression passes. See [public image selection](../../bugs/PUBLIC-REFERENCE-SCREENSHOT-40.md).


Earlier source checkpoint, 15 October 2026: boundary ownership repair passed
37 focused checks and the source contract for all 369 frames. Combined-world
readback, split-model/sprite dependencies, seams, native gameplay and full
package gates remain pending. Converted, audited, native-checked and packaged
coverage retain their previous receipts.
[Ownership repair](../../bugs/CHIM-FRAME-DEPENDENCY-OWNERSHIP-40.md).


Scoped combat follow-up, 14 October 2026: Khajiit female physical ready movement
and stationary/strafe punches are positive controls. Keep the reported
[movement](../../bugs/PLAYER-READY-MOVEMENT-39.md) and
[attack](../../bugs/PLAYER-PUNCH-THIRDPERSON-39.md) cases open. Next acceptance work
must resolve the failing character/context and compare motion with the original;
these controls do not establish hit/damage or gait quality. Preserve the
[Seyda allocation retry](../../bugs/CHIM-CHUNK-LOAD-FAIL-33.md) separately from cell
conversion, inclusion and visual/collision coverage.

15 October 2026 terrain follow-up: original-spacing diamond topology and two
local LAND-detail repairs are integrated. Source coordinates and affected edges
agree; the dreamer contact issue remains open. The complete source gate now
passes with explicit skips and expected failures. Original ray measurements
are distinguished from rendered/contact triangles. Complete the original
foot-pose comparison, compiled contact and native cell/chunk
crossings before accepting rings 0-2 or packaging dev2. Existing conversion and
package counts remain separate and unchanged.
[Diagonals](../../bugs/CHIM-TERRAIN-DIAGONAL-40.md),
[contact](../../bugs/CHIM-SEYDA-ACTOR-CONTACT-33.md).


- BUILD-PLAYER-BODY-BUDGET-FALLBACK-39 — 15 October 2026, v0.0.40-dev2:
  continue past reduced animation fits to seek full action sampling under
  unchanged geometry and memory guards. The canonical Argonian diagnostic
  fits122 frames; production and native verification remain pending.
  [Report](../../bugs/BUILD-PLAYER-BODY-BUDGET-FALLBACK-39.md).


v0.0.40-dev2 candidate preparation, 15 October 2026: the animation correction
passes 115 shared converter checks. Regenerated assets, full release gates and
shipment remain pending. [Candidate notes](../../releases/notes/RELEASE-v0.0.40-dev2.md).


Animation follow-up, 15 October 2026: the
[rotating-offset converter correction](../../bugs/NPC-ANIMATION-OFFSET-40.md)
has nine focused checks. Rebuild affected player bodies and compare gait,
limb shape, ready movement and combat before the next v0.0.40-dev2 inspection
candidate. Keep original-asset, native, packaging and shipment gates separate.
CHIM cell ownership and coverage are unchanged by this converter work.



Original gait reference, 14 October2026: Nord male/Barbarian/Steed controls now
cover physical lowered/ready W and Shift+W. Correct camera-eye/actor labels
before measuring movement. Resolve the measured eye-height residual and compare
actual speed/phase with current and v0.0.38 motion before closing
[gait](../../bugs/PLAYER-MOVEMENT-FRAME-SKIP-39.md) or
[ready movement](../../bugs/PLAYER-READY-MOVEMENT-39.md). Head and scene differences
remain explicit; reference evidence is not repaired-game acceptance.


Nord gait follow-up, 14 October2026: physical ready walking and running have a
scoped positive control, with changing limb poses in retained original frames.
Complete the matched original and historical v0.0.38 motion comparison before
accepting [gait quality](../../bugs/PLAYER-MOVEMENT-FRAME-SKIP-39.md). Keep the
[reported ready-movement failure](../../bugs/PLAYER-READY-MOVEMENT-39.md) and
[terrain allocation retries](../../bugs/CHIM-CHUNK-LOAD-FAIL-33.md) open; initial
blocked-endpoint controls are excluded and no cell coverage is promoted.


## v0.0.40-dev1 gameplay priority, 14 October 2026

The unreleased dev2 documentation rotates selected older journal entries before
adding further findings; keep the existing size guards and preserve archive
links in the next source export. [Tracker maintenance](../../bugs/TRACKER-REGISTER-SIZE-33.md).

Selected actual item lookup/icons and physical sword/shield equip are observed in native diagnostics. The exact later target/FPU and full suite pass; actual Nord steel-weapon/shield blocking credits two incoming blocks. Normal HUD Guard text is absent with target names retained, and live no-dice health/fatigue readouts are correct. Selected legacy Argonian held/released shield and fists-readied movement are scoped positive controls; closer pose, anatomy, jump/death, matched gait and all-appearance acceptance remain pending. [Catalogue](../../bugs/INVENTORY-CATALOG-LOOKUP-40.md), [blocking](../../bugs/COMBAT-BLOCKING-36.md), [HUD](../../bugs/HUD-STATS-29.md).

The selected dev1 body payload retains the previously packaged 122-frame
Argonian male and matching tags alongside nineteen current bodies, preserving
hit/death/jump sampling. Its legacy block holds a sample about 67 ms before the
authored hit, and current anatomy/quality limits remain open. Selected-payload native held/released shield and movement are observed;
closer pose, anatomy and jump/death checks remain pending. Do not infer
complete Argonian acceptance from Nord controls. [Body fitting](../../bugs/BUILD-PLAYER-BODY-BUDGET-FALLBACK-39.md).

The bounded dev1 gameplay inspection candidate is delivered. Continue dev2.
Dev2's primary objective is CHIM mapping for rings 0, 1 and 2, with separate
conversion, audit, native, packaging and acceptance records. The inventory
requirements below remain planned follow-up work.

CHIM static-mesh performance remains a measured dev2 audit even in already
mapped areas. Playtesting reports occasional exterior Dwemer FPS drops; exact
site/build/cause and measurements remain unknown, with no reproduced repair.
After selecting an exact scene, profile static meshes, visibility, transforms,
clipping, surface-cache/overdraw, server/collision and streaming costs separately.
Compare fixed pose and route with warp off and controlled settings, then preserve
original geometry/gameplay through matched OpenMW and native before/after checks.
Mapping alone does not establish an FPS budget, and an optimizer is not assumed
to fix the report. Rings 0, 1 and 2 remain dev2's primary objective.
[CHIM-VIEW-FACES-33](../../bugs/CHIM-VIEW-FACES-33.md).


Plan compact lookup tables for all original item identities, properties and
effects, with explicit support states and bounded on-demand resources. Preserve
original typed effect, enchantment/charge, equip/use and save semantics; do not
substitute default values for unsupported records. Current basic AWI2 rows and
ten selected asset pairs are incomplete: actual picked Luminous Russula resolves
name/count/weight/value but has no converted icon/model or admitted action.
Keep authoritative carried IDs, counts, condition and equipped state reliable.
Quest logic must query actual AW_ITEM inventory, not a hot-swap list or the UI's
visible rows. A bounded hotbar/equipped asset cache may stay resident for fast
use; other descriptors, icons and models load on demand. Full-catalogue lookup
coverage does not require full-catalogue residency. This is a cache plan, not
an implemented optimization or measured speed/memory saving.

Original UI textures must be derived from the locally supplied owned game
during conversion and excluded from public source. The fixed right-hand corner
must mirror the left border pattern, with no movable-window or resize control.
Interim authored placeholders do not establish original artwork parity.

Require original golden title/tab frames and font, with no movable-window
top-right corner decoration in the full-screen modal. Add actual carried-weight/
capacity and Armor-rating readouts from game state, plus a mouse-operable
vertical scrollbar on the right and keyboard navigation. These readouts and
visual refinements remain planned. The dev2 scrollbar source follow-up below
has focused automated checks; native acceptance remains pending.

Reserve an inset, readable bottom control/status area in inventory, with
enough vertical margin and wrapping to keep hints away from the screen edge and
item details. A new supplied image confirms crowded bottom hints; its exact
running binary is unverified. This spacing refinement and the original-style UI
features above remain planned, with actual native/reference checks required.
[UI-INVENTORY-LAYOUT-40](../../bugs/UI-INVENTORY-LAYOUT-40.md).

14 October post-dev1 source follow-up: inset inventory status/control rows and
literal Inventory heading pass executable bounds/actions and map/journal
checks. Target/native visual comparison, original plaque/artwork/pose and the
remaining inventory requirements stay pending; delivered dev1 is unchanged.

Add a persistent View option for item list versus icon grid, reusing the same
actual carried selection, category/filter/sort, equip/use/drop admission and
keyboard/mouse actions. Persisting a view must not duplicate inventory state
or change item ownership. This list/grid option remains planned follow-up.

Plan E or a double-click on the actual selected carried item to open its
context actions: equip/unequip, consume/use and read books or papers as the item
supports. Share the existing action admission and authoritative ownership state;
unsupported effects or reading paths must be labelled unavailable rather than
simulated. These expanded shortcuts/use/read actions are planned, not dev1
implementation.

Equipped items also require a thin golden outline. Dedicated original inventory
poses, the original inset black name plaque and camera parity remain planned;
none of these additions is implemented by this roadmap update.

The inventory title must read the literal "Inventory" in the original inset
black plaque/golden border. The planned attributes/stats panel uses the actual
player name as its header. Keep title content distinct from player identity;
these refinements remain planned and must follow the supplied original UI.

The planned dev2 [inventory follow-up](../../INVENTORY.md#next-inventory-pass-v0040-dev2-14-october-2026)
requires the actual race/sex/head/hair/clothing/equipment appearance, full original
item icons and original equip/use/drop, ownership, save and effect rules.
Drag-to-character equip/use, category/value/weight/item-stat sorting and filters,
a black full-screen paused backdrop, original golden borders, the original inset black
title plaque within the gold top border reading "Inventory" and a readable F10 console-font hover-detail variant remain
required. The preview posture still needs original-reference refinement; neither
that posture nor the inset plaque is implemented by this plan. The dedicated
original inventory pose (fixed time zero), rather than a rotated live idle,
remains required; selected male-Nord modal pause evidence is scoped. Minimize RAM
through compact item lookup tables (LUTs), on-demand disk
assets and measured cache/preview choices. Give inventory preparation an explicit
master-builder phase, monitor build/runtime performance, and keep the producer,
consumer and public source export synchronized. Plan a controlled MiniWind
`--inventory-test` scene with explicitly tracked original test items. The linked
inventory page owns the detailed requirements and verification gates. These
additions and the planned ring/town/seam expansion are not included in dev1.

Reconcile the three experimental quick-character expected failures under
[TEST-CENSUS-CONTRACTS-40](../../bugs/TEST-CENSUS-CONTRACTS-40.md): meaningful source
routing checks, supported debug aliases and direct-start documentation. Keep
these open contracts separate from native menu/gameplay acceptance; remove each
decorator only after its replacement passes. This follows the urgent physical
combat and inventory gates.


Spell follow-up: magicka use, shield effects, destruction types and player
casting animations remain required gameplay work. Inspect existing AmiQuake
projectile movement/collision, damage, particles and lighting before designing
new effects; compare spell costs, eligibility, delivery and effects against the
original. Reusable projectile machinery is not complete spell-system parity.
No spell implementation is included in this roadmap update.

The v0.0.40 exterior target is CHIM coverage of rings 0, 1 and 2, with every failed, held, partial or excluded cell explicit. The shipped v0.0.40-dev1 gameplay inspection candidate omitted the town-boundary/seam expansion; dev2 requires the approved original-cell ownership and full rings 0, 1 and 2. For each included CHIM maintainer, exclude its replaced legacy BSP29 map before compilation and from the final payload. Preserve independently selected interior formats and required nonduplicate dependencies; conversion/audit alone does not prove runtime inclusion. Adjacent-cell acceptance must cover shared border heights/coordinates, water and surface continuity, collision crossings in both directions, and unique edge-object ownership.

Keep a per-reference entrance ledger for converted CHIM cells: original location/type/destination, visible geometry, activation bank, configured target, actual packaged destination and native entry/return states. Reuse the existing unavailable-interior handler for registered entrances with deferred destinations. Actual interior implementation follows in the next pass. Resolve the six partial town overlaps in dev2 through the approved original-cell-aligned town ownership and complete reference-band conversion, with separate terrain aprons.

Ring 0 needs five runtime core owners and a compatible shared ocean terrain path before inclusion. Preserve four original deferred LEVC references. Plan outward grid-aligned CHIM town frames at Vivec x=1..6, y=-14..-9 and Seyda Neen x=-3..0, y=-11..-8; audit overlap ownership and boundaries before conversion. No frame expansion or new native coverage is implemented by this plan.

Movement parity: use the [source speed study](../../MOVEMENT_SPEED_STUDY.md) and [PLAYER-MOVEMENT-STATS-PARITY-39](../../bugs/PLAYER-MOVEMENT-STATS-PARITY-39.md). Next quantify forward walk/run/level-swim in matched scenes with effective stats, load/effects, race/sex, original race-speed setting and simulation time recorded. Then verify direction, readied states and save/load. Keep faithful gameplay and convenient fast debug policy distinct; no tuning or proposed maximum-stat option is implemented by the study.

The inventory's current safe placement boundary is plain BSP. Active CHIM,
captured scenery and restricted story contexts refuse drops and retain the
item; full-game CHIM/scenery placement is required next under
[UI-INVENTORY-INTEGRATION-40](../../bugs/UI-INVENTORY-INTEGRATION-40.md). Keep the
distinct limits visible: 32 carried IDs, 32 persistent ground records and 16
distinct new inventory model precaches per loaded level. Repeated models reuse
a slot and scene changes reset that cache. Expanding the model limit requires
explicit table-budget validation. Target compilation and selected native lookup,
physical equip and first-person RMB raising are observed. The repaired complete
suite, full native modal, third-person block pose, plain-BSP transfer/save/load
and CHIM-refusal gates remain pending.


Maintainer-published v0.0.39 source is commit
`751e1efa6b28e7fc58453fc81c73100715b88195`; the maintainer reports the same gameplay
in inspected RC2 and final. The current bounded priority is the renewed
[physical-LMB punch](../../bugs/PLAYER-PUNCH-THIRDPERSON-39.md),
[ready-state inability to move](../../bugs/PLAYER-READY-MOVEMENT-39.md),
[both-view blocking presentation](../../bugs/COMBAT-BLOCKING-36.md) and
[sinking/upright swim body](../../bugs/WATER-GAMEPLAY-PARITY-38.md) failures.

For punch acceptance captures, drain diagnostic commands before physical input
and avoid a wait/readout burst ahead of that input. A later state-2-only capture
is inconclusive because its wait/readout burst can defer physical LMB execution;
exact guest timing and Preview-specific suppression are unproven. Keep original footage and actual
state transitions with event timing. This is a measurement correction, not a
gameplay fix. [Punch record](../../bugs/PLAYER-PUNCH-THIRDPERSON-39.md).

Reproduce maintainer input/state first, repair the diagnosed paths, then check the
exact target and package with ordinary physical input, matched original views
and maintainer inspection. A successful Nord ready-movement or input/damage control
is scoped evidence; it does not accept the maintainer failure. Preserve good ready
posture, original shield eligibility and earlier historical receipts.

The requested `dbg characterchange` testing command is implemented in source:
it reuses the existing pier race/gender/head/hair appearance menu by default;
`all` selects the full quick-character page sequence. Two focused C/console
checks pass. Native Nord-male to Orc-female menu/confirmation/reopen and exact
engine readback pass. Story-registration restrictions remain in place. Package
and maintainer acceptance remain pending; it is a diagnostic aid,
with no gameplay repair claimed.
The new source race-testing shortcut dbg set race/playerrace accepts a strict
zero-based loaded ID or normalized race name, with no-value/list output for
IDs/names/current selection. The refined contract preserves stats/level/current
health, gender/name/class/birth and equipment while changing only validated
race/head/hair and live eye height. It reuses the existing character builder on
a temporary copy, without reapplying racial stats. A same-race request preserves
head/hair; another race selects its first valid gender-compatible pair.
Invalid/context-restricted changes are refused. Fourteen final focused checks
pass; new target/native/package verification remains pending, with no gameplay
repair inferred.
[Contract](../../CHARACTER_CREATION.md#diagnostic-race-shortcut-14-october-2026).
The complete candidate gate rejects a direct resident registration at270 versus
269commands (+32B). Reuse existing on-demand AWDC1 dbg routing without raising
the budget. Twenty focused actual character/console/catalogue/registry checks
pass after correction; new target/full-gate/native/package remain pending under
[ENGINE-RESIDENT-REGISTRY-GROWTH-36](../../bugs/ENGINE-RESIDENT-REGISTRY-GROWTH-36.md).

CHIM remains 360 whole cells plus six excluded partial overlaps; no new cell
coverage is established by this follow-up.

## Additional RC1 inspection findings, 13 October 2026

Vivec mushroom seams and missing swimming remain open. The maintainer also reports
coarse Nord/Khajiit third-person gait and an Ordinator appearance mismatch.
Five original screenshots were inspected and retained privately. No new cell
conversion, native coverage or packaged coverage follows from these reports.

- [MESH-VIVEC-CAP-GAP-38](../../bugs/MESH-VIVEC-CAP-GAP-38.md): Vivec giant mushroom cap has a visible opening.
- [NPC-ORDINATOR-APPEARANCE-39](../../bugs/NPC-ORDINATOR-APPEARANCE-39.md): Vivec Hlaalu Ordinator has an unhelmeted Fargoth-like appearance.
- [PLAYER-MOVEMENT-FRAME-SKIP-39](../../bugs/PLAYER-MOVEMENT-FRAME-SKIP-39.md): Third-person Nord and Khajiit fast movement loses smooth foot animation.
- [WATER-GAMEPLAY-PARITY-38](../../bugs/WATER-GAMEPLAY-PARITY-38.md): Water gameplay lacks complete original behavior verification.

## Release hold and RC2 request, 13 October 2026

Post-pin evidence, 14 October: exact RC2 package/readback and scoped Nord
punch/torch/water inspection passed; inspection artifacts were finalized at
2026-10-13T22:15:44Z. Final source packaging was authorized on 14 October; individual gameplay acceptance remains separate. Leg/seam,
fast-gait, actor/equipment, memory/streaming and wider gameplay acceptance remain
open in the [register](../../BUGS.md#fix-index). This continuation records observations
after the immutable RC2 source/package pin; it does not rewrite those artifacts.

The [spear-resident candidate](../../bugs/NPC-SPEAR-ATTACK-REGRESSION-39.md) now selects the authored attack from equipped weapon type; affected asset/native/package checks are pending.

RC2 update, 14 October: [third-person torch](../../bugs/PLAYER-TORCH-THIRDPERSON-38.md) has scoped native holding/movement evidence. All 20 [swim companions](../../bugs/WATER-GAMEPLAY-PARITY-38.md) are built and select in water; inherited idle sinking is repaired in source with target/reference checks pending. RC2 package/readback and scoped water checks have passed. Final packaging is authorized; CHIM coverage and individual maintainer acceptance are unchanged.

The maintainer stopped final preparation after RC1 playtest reports. RC2 must
address the third-person punch animation, reported Nord leg shape, recurring
NPC chase animation and guard spear-attack regression before final delivery.
Earlier RC1 release approval does not clear these newly reported blockers.
The canonical reports and corrected fatigue observation are linked below.

All 20 candidate body model/layout pairs now pass offline binary checks within
the unchanged 512 KiB limit, superseding the earlier incomplete bake set.
Possible knee/calf section gaps remain under
[PLAYER-BODY-LEG-SHAPE-39](../../bugs/PLAYER-BODY-LEG-SHAPE-39.md); numeric fitting does
not establish visible seams, gait, punch, memory or maintainer acceptance. Complete RC2 package readback and scoped native checks passed; wider visual acceptance remains open.

- [PLAYER-PUNCH-THIRDPERSON-39](../../bugs/PLAYER-PUNCH-THIRDPERSON-39.md): Third-person punches have no visible player-body attack animation.
- [PLAYER-BODY-LEG-SHAPE-39](../../bugs/PLAYER-BODY-LEG-SHAPE-39.md): Nord player legs appear abnormally thin in RC1.
- [NPC-SPEAR-ATTACK-REGRESSION-39](../../bugs/NPC-SPEAR-ATTACK-REGRESSION-39.md): Seyda Neen guard spear attack animation is missing in first-person view.
- [COMBAT-FATIGUE-HEALTH-DAMAGE-39](../../bugs/COMBAT-FATIGUE-HEALTH-DAMAGE-39.md): Clarify Eldafire bare-fist fatigue damage versus armed guard health damage.
- [NPC-NO-RUN-ANIM-35](../../bugs/NPC-NO-RUN-ANIM-35.md): Companions and hostile NPCs walk but never run, and the walk looks wrong: release residents had only idle frames.
- [ANIMKIT-COVERAGE-35](../../bugs/ANIMKIT-COVERAGE-35.md): NPCs that move or fight have no walk, run or attack animation: Fargoth and other Seyda Neen villagers glitch toward the player.

## v0.0.39 - Cell By Cell, Piece By Piece

v0.0.39 keeps the implemented RC1 scope: safer automatic checkpoints and death
UI, third-person jump and bare-hand ready/draw/lower source work, body budget
fallback, current help, sound cancellation and exclusive exterior ownership.
The maintainer initially approved RC1 on 13 October 2026, then stopped final
preparation and requested RC2 after the additional playtest reports above.
On 14 October the maintainer authorized the final release package from RC2.
Exact-source checks, image readback, native acceptance and publication remain
separate gates; only the agreed repair/diagnostic scope enters RC2.

The README map uses the sanitized 13 October 2026 reference snapshot.
Converted, audited, native-checked and packaged coverage remain separate;
planned or converted cells do not count as included. The [bug register](../../BUGS.md#fix-index)
retains all unresolved findings.

## Movement presets and all eight attributes, 13 October 2026

The maintainer requests faithful normal-game movement using original Speed, Athletics,
encumbrance and running-fatigue rules. Keep convenient fast, less strict debug
builds distinct: this report does not authorize silently slowing the current
debug preset. A proposed maxstats option would accept on/off, true/false and1/0.
The requested future maxstats/godmode speed extension would provide maximum debug
walking/running while enabled; disabling both would restore normal effective
values without destroying real character stats. These movement extensions are
not implemented; the existing godmode immunity toggle is separate. See
[PLAYER-MOVEMENT-STATS-PARITY-39](../../bugs/PLAYER-MOVEMENT-STATS-PARITY-39.md).
Movement and the [speed-linked body animation](../../bugs/PLAYER-MOVEMENT-FRAME-SKIP-39.md)
need separate original/native comparisons and actual baked pose checks.

All eight attributes must eventually have their original gameplay effects:
Strength, Intelligence, Willpower, Agility, Speed, Endurance, Personality and Luck.
Require matched original shield-block balance/stagger/knockdown/recovery checks,
including return to control and distinct incoming weapon cases. A successful
block or raised shield alone does not establish those reactions. The applicable
original rule/formula still needs audit; this requirement adds no implementation
or native acceptance. See [COMBAT-BLOCKING-36](../../bugs/COMBAT-BLOCKING-36.md).

Maintain a mechanics matrix with original formula/settings, implemented consumers,
remaining unsupported rules, automated checks and native evidence for each.
Required coverage includes Strength for melee/carrying/fatigue; Intelligence
for magicka; Willpower for spell checks/fatigue; Agility for combat/balance/fatigue;
Speed for movement; Endurance for health progression/fatigue recovery; Personality
for disposition/persuasion; and Luck for the original skill-check modifiers.
Verify the original consumers and exceptions rather than applying one universal
bonus. Displaying or saving a stat is not proof that its gameplay effects are complete.
Reuse existing combat/stat consumers and Quake physics before adding new work;
this roadmap requirement does not claim new attribute implementation in RC2.

The requested [raw identity inspector](../../bugs/DBG-ENTITY-INSPECT-39.md) is a source
candidate to bind reports to entities/references. Its ordinary overlays remain
separate from click interception. Torch equipment and both-view swimming repeats
remain open; no broader mechanics acceptance follows from the RC1 inspection.

The latest maintainer instruction makes
[third-person torch holding](../../bugs/PLAYER-TORCH-THIRDPERSON-38.md) required for RC2.
Its source candidate is implemented; all 20 isolated companion bake/readbacks,
35 converter and 36 runtime focused checks pass. Fresh target/native, matched
original, complete image/package and maintainer checks remain pending. This supersedes
the earlier player-torch deferral.

## v0.0.40 - Unfinished work and new features

The maintainer's reported swimming/diving, gait and combat repairs are required for
RC2. Their source, matched original reference, native/package and maintainer gates
remain open; this future-feature milestone does not defer them. v0.0.40 retains
new extensions such as optional cloud/lava effects and terrain texture fidelity.
Existing open issues retain their IDs/evidence and require scoped acceptance;
no broad closure or new gameplay completion is claimed here.

## v0.0.38 - Lava Is All You Need (And A Hint Of Tel Uvirith)

v0.0.38 is published. Its full-world conversion includes both lava paths, all
27 lava-bearing exterior cells and the optimized completed-stage Tel Uvirith
stronghold in cell (10,1). The compact replacement passed exact RC1 HDF/package
readback, scoped native inspection and delivery. Final v0.0.39 retains that
implemented scope and requires its own final-source and image checks. See the
[release checklist](../../releases/notes/RELEASE-v0.0.38.md) for acceptance requirements and the
[bug register](../../BUGS.md) for current issue status.

The Toolkit's Included counts must come from verified package contents.
Conversion plans, passing offline checks and packaged coverage remain distinct.
Further coast coverage, gameplay repairs and measured streaming/cache work
continue after this release; they are not implied to be shipped in v0.0.38.

## v0.0.37 - Proofreading the Cantons (fix release)

The v0.0.36 release notes and README brought in line with the released code, and the logo images fixed. No
game change. Its earlier roadmap assigned a working title and broader feature
plans to v0.0.38; the release sections above supersede that assignment.
For real machines with lots of Fast RAM (first tester: A4000 with a 68060 accelerator),
adaptive cache sizing and non-blocking CHIM disk reads remain follow-up work;
the cache, prefetch and lookahead themselves exist already
([real hardware](../../REAL_HARDWARE.md)).
The proposed follow-up is adaptive CHIM caching and non-blocking world streaming: keep `-chimcache` as the manual
override; detect usable Fast RAM and grow the cache conservatively without touching the tested baseline heap (done
in v0.0.42-rc1: [memory guide](../../chim/build_guide/MEMORY.md#more-fast-ram-the-automatic-chim-cache)); count
cache hits, misses and evictions; and turn CHIM's blocking pack reads (`Chim_PackRead`,
[ENGINE-SYNC-IO-MAIN-LOOP-36](../../bugs/ENGINE-SYNC-IO-MAIN-LOOP-36.md)) into reads that complete in the background,
starting from the asynchronous music reader (`aw_aread.c`). A cache only makes a hit faster; only asynchronous reads
stop a miss from stalling a frame. The 2 MiB Chip + 16 MiB Fast machine stays a supported, tested fallback.

## v0.0.36 - 36 Lessons of Vivec's Cantons (And Vvardenfell Shorelines) (released)

v0.0.36 starts moving the open world onto CHIM inside the game itself. Converted areas sit inside
the legacy island, the border between the two is measured and made seamless, and CHIM takes over
cell by cell, from the sea and the coast inward. Draft notes: [release notes](../../releases/notes/RELEASE-v0.0.36.md).

Historical target: v0.0.36 = the whole coastline on CHIM (every cell of the outer ring and every passing cell of the second ring),
the open ocean placed in the game (one shared ocean chunk), the whole city of Vivec by default, and Seyda Neen and
Balmora. The earlier plan assigned every green zone on the map to v0.0.38.
That was a target, not a record of shipped coverage; use the release's package
evidence and the current coverage explanation above for actual inclusion.

Steps, each one a playtest build:

1. One CHIM block inside the legacy island (a 3 x 3 Bitter Coast area): the handover between CHIM
   and legacy land, the border audit ([STITCH_AUDIT.md](../../chim/STITCH_AUDIT.md)) and its fixes
   (shoreline detail, a terrain margin around the frame). Measured after the fixes: no height
   step and no gap on any edge of the test area.
2. The sea and the shoreline ring: the seabed cells, the open sea (one shared ocean chunk stored
   once) and the coastal cells, chosen as cell lists (region names, a CSV or JSON list, or a
   selection exported from the Toolkit's World Map). Their legacy region maps leave the image.
3. Vivec, which closes the ring on the south coast: the existing canton split as CHIM areas, with
   very large models cut into chunk-sized pieces and the densest meshes simplified. If Vivec is
   not ready in time, it moves to the next release instead of holding this one.

Measured on the way (10 October 2026): with shared terrain stored once and referenced by each cell
(`--chim-terrain-refs on`, with `--chim-terrain-hull compiled`; experimental, off by default), CHIM cells
in the open world take 0.91 to 0.93 times the bytes of the legacy maps they replace, where each cell's
own terrain copy took about 3.5 times. Cells the legacy builder split over several maps cannot switch
yet (CHIM-REGION-DIVIDED-CELLS-36).

World bounds (on by default, `--world-bounds off` to turn off; `dbg worldbounds` in game): a player who
swims or sails out past the island meets a sea current along the edge of the world and is pushed back, instead
of the invisible wall at the end of the outer maps; out of the water the push back works the same way, and the
edge moves out by itself as more cells join the world. Quake's own current, applied by position. The original
game has no such limit; this is an AmiWind addition ([WORLD_BOUNDS.md](../../WORLD_BOUNDS.md)).

Still to do along the way: buildings of a CHIM area appear only when the player crosses into it
(seen from legacy land the area shows its ground and rocks); harvestable plants in extra CHIM
areas; collision for thin underwater plants; and rebuild cascades in the builder.

Next, v0.0.38: all green zones. Every cell shown green (finished) on the CHIM Progress Tracker map, about 670 cells,
moves onto CHIM in the game and is tested there, with bug fixes along the way. The first item is the lava
stale-source fix (CHIMPORT-RETRY-LAVA-STALE-SOURCE-36). The tracker already shows this plan in pale gold.
Also for v0.0.38, from the maintainer's dev5 playtest: the NPC you are fighting must stay visible in third person
(CAMERA-THIRDPERSON-COMBAT-NPC-HIDDEN-36), and, longer term, blocking: NPCs block by their Block skill with a block animation, and the player
blocks with the right mouse button, with the companion pick on another key (COMBAT-BLOCKING-36; the original rules are
researched first).
Then the rest of the island follows the conversion spiral, ring by ring from the coast inward. Each ring gets the
same border checks and a playtest.

## v0.0.35 - CHIMporting It All: Gathering Up The Loose Branches From The Seashore (released)

v0.0.35 gathers in the work that was finished over the last releases but left on side
branches: builder improvements (resumable image step, unit caches and output hashes, a
shared storage pool, a build preflight, tighter reuse keys), lava, the CHIMport tracker
and more. Unfinished or experimental work ships behind a switch that is off by default.
Release notes: [RELEASE-v0.0.35.md](../../releases/notes/RELEASE-v0.0.35.md).

After v0.0.35, with no dates promised:

### Next: build system

**Very near term: a fast build system (11 October 2026, top priority after the current fixes).**

- Fast and parallel everywhere it is safe: no phase runs on one core while the others wait; any phase over 30 s below
  half of its core budget is flagged by the build itself.
- No useless runs and no re-runs: every step is computed once, recorded by the SHA-256 of its inputs, and reused by
  every build and every developer job; only what changed is computed again.
- Checks that have passed stay passed: the stair walk becomes a lookup of recorded results (walked again only when a
  frame's collision changes, with a small random spot check); smoke tests run on fuller builds when they are needed,
  not on every build.
- Every phase shows what it is doing and how long it took.

Build speed (10-11 October 2026): a rebuild should cost only what changed, and a first build should keep every core busy.
Every step keyed by the SHA-256 of its inputs and reused (stair walks, CHIM statistics per frame, image passes per map);
CHIM region frames prepared side by side; the worker pool resizes while it runs; side jobs back off during a release
build; no silent phases (start and end lines with timings, progress counters, a heartbeat; quiet only as an option);
honest per-phase time estimates; the live stage timeline in the Toolkit Monitor. Engine side: the float-to-integer
conversion overhead, the edge and clip code, then hand-written 68k routines where measurements point.

- One build tool with the stages described as a table, so a stage's inputs and outputs are
  declared once and checked by the builder.
- Smaller units of work for the slow stages (rooms, regions, image parts), each with its own
  content hash, so a change or a failure rebuilds only what it touches.
- One shared content store for every cache, with clear cache keys, and a checked build
  environment.
- A test harness and continuous checks that run the same way locally and on a second machine.

### Build pipeline speed (very near term, after Vivec)

A build should spend time only on what changed, and the first build should keep the whole machine busy. In order:

1. A world map manifest first. One list decides, for every map, CHIM or legacy before the first stage runs; every stage
   reads it. The image step's replace-in-place becomes a check that must find no legacy map of a CHIM cell
   (a v0.0.36 development build converted and optimized 270 such maps, 194.7 MB, and threw them out at the end).
2. Dead weight out: legacy maps of CHIM cells are neither built nor processed (a development build built 335 of them,
   65 Seyda Neen maps and 270 CHIM region cells, and removed them again before packing; this saves build time, not
   image size).
3. Every phase parallel: the image step (maps, audio, video), the statistics step and the optimizer, through the shared
   worker pool, with results identical for 1 and for 24 workers.
4. Incremental rebuilds by hash for every unit, and the optimizer cache key fixed so a small change redoes only its units.
5. No silent phases: verbose by default with a heartbeat, quiet only as an option.
6. One profiler (`tools/build_profile.py`): the timeline and the optimize sweep in one tool.
7. The Toolkit Monitor shows the activity of each phase.
8. Honest estimates: a time estimate is based on measured earlier runs and says how reliable it is.
9. A measured build that proves it: cores used per section, what was reused, and the time against the earlier build.

These problems are persisting, not resolved: several were found and fixed in part since 8 October 2026 and came back. Tracker: BUILD-PIPELINE-UNDERUTILIZATION-36, whose page indexes these as the eight build rules with every earlier entry, and the bugs linked from it.

### Perf, profiler and optimizer (future)

A better pipeline for finding and removing slow or idle build sections:

- A perf database of every run (stage times, cores used, what was reused, host load).
- Automatic detection of sections that leave cores idle, with each one turned into a tracker item automatically.
- Per-section core use in every build summary.
- Comparison across runs, so a slower section shows up at once.
- A CI or gate check on a benchmark build that fails on new underutilization.

### Next: CHIMport region by region, coast first

- The open world converted to CHIM region by region, from the sea and the coast inward, with
  live cell status in [docs/chim/CELL_TRACKER.md](../../chim/CELL_TRACKER.md).
- CHIM lighting: the terrain light bake (the "hybrid" lighting type is partial until then).
- Heightmap terrain collision: a prototype, measured first.

### Gameplay

- Implemented in published v0.0.38 source: saved noclip-only walking bob and
  movement roll, `dbg noclipwobble [on|off]` with alias `dbg noclipbob`, default
  **off** (`0` / `false`). It reuses AmiQuake's view-bob and roll paths in
  `view.c`; ordinary walking retains its existing behavior. Photo mode
  temporarily disables it and restores the previous setting. Preserve the
  existing off/on, normal-walking and photo-restoration checks in later builds;
  source presence alone does not establish native acceptance for a new image.

- Combat and companion leftovers: hit chance, block, voices, death animation and sound,
  first-person weapons.
- Background music: the `dbg music on/off` / `aw_music` switch already exists.
  The audio settings menu, saved setting and builder option remain follow-up
  work ([ENGINE-MUSIC-NO-OFF-SWITCH-36](../../bugs/ENGINE-MUSIC-NO-OFF-SWITCH-36.md)).
- More of Morrowind's animation groups wired ([ANIMKIT.md](../../ANIMKIT.md) lists them).
- Modular NPCs: a shared parts library converted once, with per-character recipes.
- A third-person view, following the original game's camera (the original and OpenMW as the references),
  which also gives the death scene its original look: the view leaves the player and fades out.
  In v0.0.36-dev: Tab, the held orbit, the wheel zoom, the vanity camera and the death camera with a stand-in
  body per race and sex ([THIRD_PERSON.md](../../THIRD_PERSON.md)). Next: the character's own head and hair, the
  worn clothes and armour, a jump group and smoother walk/run cycles.
- After a lost fight: the original's choices (load a save, main menu) plus an optional quick retry (in
  v0.0.36-dev: `--death-retry`, default on).
- The original's on-screen display, bottom corners (planned for a later version, agreed 10 October 2026;
  OpenMW frames as the reference): bottom left the player's health, magicka and fatigue bars, the equipped weapon box and the
  selected spell box; bottom right the local map with the player's arrow and the active magic effect icons.
  The original draws its local map live from the world; here the builder pre-draws one small map picture per
  exterior cell and per interior, and the engine shows the current one and turns the arrow. If that proves too
  heavy, a simple compass in the same frame replaces it (both kept selectable). Drawn with Quake's own status
  bar pictures, converted at build time from the maintainer's game data; memory measured against the town limits
  first.
  Layout: sizes and positions from OpenMW's HUD files, scaled to the AmiWind screen, A/B'd at the same pose.
- Waiting and resting with the original's rules (planned, 10 October 2026). Today **T** only moves the clock
  forward ([DIALOGUE_AND_WAIT.md](../../DIALOGUE_AND_WAIT.md)); nothing is restored while waiting. To be taken from the
  original's own rules (OpenMW's source, the game settings in the master file and the original's documentation),
  never invented: rest versus wait (where sleeping is allowed, enemies nearby, owned beds), what each restores per
  hour (health, magicka, fatigue) and from which attributes, what blocks it (for example a birthsign that stops
  magicka returning), what does not heal with time (diseases, blight), timed spell effects running out, sleep
  interrupted by a creature in the wilderness, and levelling up when sleeping. Each rule records its source.
  The study with numbers and sources: [WAIT_AND_REST.md](../../WAIT_AND_REST.md).
  Memory: nothing about where sleeping is allowed stays in memory. The builder writes one bit per exterior cell into a
  small table indexed by the cell's coordinates; pressing T reads the one byte that holds the current cell's bit from
  disk. An interior carries its flag in its own map, which is loaded anyway. Rare rule lookups in general follow the
  same pattern: coordinates to an index, read on demand.
- Living towns: every NPC that can move or fight gets walk, run, swim and attack animations (checked by the
  builder for every NPC), and residents follow their original Wander packages - strolling within their
  authored radius along the cells' path grids and playing their idles, as in the original.

### CHIM maps become their own format (approved 10 October 2026)

CHIM frame maps are named `.chim`, separately from legacy `.bsp` maps. Their
current shell still uses the BSP29 binary layout and decoder; the streamed
world already has its separate container format. The next format step remains
planned: a `.chim` gets its own header
(CHIM magic, map version, world format) and its own loader in the engine, a CHIM major-version step; then its
contents leave BSP29 one measured step at a time: entities as a compact binary table, no dummy BSP parts, no BSP29
limits where CHIM needs more, precomputed tables. An interior's format is
independent of exterior replacement and may remain BSP29 or move to CHIM. Design and
measurements: [.chim map format](../../chim/CHIM_MAP_FORMAT.md).

### Tiny squeezes: memory that stays resident

Small savings that add up, and a guard so they cannot grow back (10 October 2026; candidates with numbers in
[MEMORY_ALLOCATION.md](../../MEMORY_ALLOCATION.md)):

- A ratchet test: every command, setting and permanent name table the engine registers is counted with its exact
  byte cost against a committed budget. Growing past it fails the gate; moving something to disk lowers the budget
  for good. In place (ENGINE-RESIDENT-REGISTRY-GROWTH-36, `tests/test_resident_registry.py`); budget of 10
  October 2026: 266 commands (32 bytes each, 8,512 bytes of hunk) and 321 settings (7,704 bytes of structures and
  10,496 bytes of zone for their values).
- Console commands behind on-disk routes: the `dbg` names, aliases and help are already read from disk only when a
  command is submitted; most of the commands behind them can follow, leaving a few dispatchers per module (keys
  that are held, such as Tab, keep real commands).
- Rare rule lookups from disk: coordinates to an index, one byte read when the question comes up (where sleeping is
  allowed first, then similar rules).
- Disk-backed console history instead of the resident 16 KiB output ring.
- About 13 KB in Balmora's CHIM ring, so that exact building collision can be switched on for every model.

### Roadmap horizon: one partition with CHIM

With the whole island on CHIM, the whole game on one disk image, with the world in a single
partition. This is a horizon, not a promise for a release: the image stays as it is until the
whole island runs on CHIM. Details and measurements: [IMAGE_SIZE.md](../../IMAGE_SIZE.md).

The goal is one image file, not two. v0.0.36-dev3 ships as two image files (4,026,564,608 and 1,610,645,504 bytes, 5.25 GiB
together) with three world partitions (the system partition and one world partition on the first disk, two world partitions
on the second). Every partition is under 2 GiB and starts below 2 GiB, so the platform limits hold, but the target is not
met. One image of about 3.75 GiB means the payload must shrink by about 1.5 GiB. The path: dead weight out (see the
build pipeline section above, which saves build time, not image size), store-once CHIM for the open world, and a payload breakdown by kind printed by every image
summary so each kind has a visible budget:

| Kind | dev3 today | Budget for one image |
| --- | --- | --- |
| World maps (CHIM and legacy) | not yet measured per kind | to be set from the breakdown |
| Audio: voices (6,447 files) | not yet measured per kind | to be set from the breakdown |
| Audio: effects (717) and music (18) | not yet measured per kind | to be set from the breakdown |
| Video (17 files) | not yet measured per kind | to be set from the breakdown |
| Interiors | not yet measured per kind | to be set from the breakdown |
| Total | 5,637,210,112 bytes | about 3.75 GiB (4,026,531,840 bytes) |

Tracker: IMAGE-ONE-HDF-TARGET-36 and BUILD-PARTITION-GROWTH-UNGATED-36 (nothing gates the number of world partitions or the image size yet).

## v0.0.34 - CHIM: Tightening the Bolts (released)

A fix release on top of v0.0.33: the silt strider's hull is closed and every Bitter Coast
mushroom can be picked, each with an island-wide check that runs in every build
([release notes](../../releases/notes/RELEASE-v0.0.34.md)).

## v0.0.33 - Towards CHIM: Replacing the Engine Block (released)

v0.0.33 is out: the first release on the CHIM engine, the world streamer, with
Balmora and Seyda Neen on CHIM and the CHIM builder as the default
([release notes](../../releases/notes/RELEASE-v0.0.33.md); plan below and [world streamer](../../WORLD_STREAMER.md)).
The release before it, v0.0.32, was the last on the legacy engine
([release notes](../../releases/notes/RELEASE-v0.0.32.md)).
What CHIM is, its versions and milestones: [CHIM](../../chim/README.md); every
idea that is designed, measured or held back, with its status:
[CHIM ideas](../../chim/IDEAS.md).

Next: the animation kit for all character types, Vivec on CHIM and the CHIM open
world (milestones M3 and M4), with no dates promised.

The open world on CHIM started with v0.0.35 (above); live cell status in
[docs/chim/CELL_TRACKER.md](../../chim/CELL_TRACKER.md) (generated from the conversion tracker). A cell is only complete
when it is lit like the original: the [CHIM lights roadmap](../../chim/LIGHTING_ROADMAP.md) lists the lighting milestones
for this release and later (light tracker done; shared light entities and lightstyles; terrain lightmaps; a light
level per placed model; dynamic lights of every class; per-plant glow; later per-placement lightmaps for an
increased-memory version, shadows and interiors).

## v0.0.32 - Last Stop on the Old Line: Window-Shopping in Vivec (released)

v0.0.31 (Lamps, Lanterns and Loading) was out. v0.0.32 started with Vivec, built
by the generic town importer with no hand-building, and with fixes found by
measuring the whole island on 8 October 2026
([world progress](../../trackers/WORLD_PROGRESS.md), [bug register](../../BUGS.md)):

1. **Vivec first.** The Arena and the cantons through the normal doors, after
   the limits that block them: texture mappings read unsigned (32,767 to
   65,535, [VIVEC-TEXINFO-31](../../bugs/VIVEC-TEXINFO-31.md)), leaf face lists read
   unsigned ([MODEL-MARKSURF-SIGNED-31](../../bugs/MODEL-MARKSURF-SIGNED-31.md)),
   surface extents ([MESH-EXTENT-GRID-31](../../bugs/MESH-EXTENT-GRID-31.md)), the
   lightmap overrun ([LIGHTMAP-TAIL-31](../../bugs/LIGHTMAP-TAIL-31.md)), the night
   lamp cache ([LAMPS-CACHE-31](../../bugs/LAMPS-CACHE-31.md)) and interior
   coordinates ([INTERIOR-COORDS-31](../../bugs/INTERIOR-COORDS-31.md)).
2. **Real 68040 compatibility and speed.** The engine reaches FPU instructions
   the 68040 does not implement, every frame, and the boot disk loads no FPU
   support library; the emulator hides both
   ([ENGINE-FPU-UNIMPL-31](../../bugs/ENGINE-FPU-UNIMPL-31.md),
   [ENGINE-FPSP-MISSING-31](../../bugs/ENGINE-FPSP-MISSING-31.md)). Fixes reuse
   Quake's own answers: no rotation for unrotated brush models, table
   sine and cosine, work done once per frame.
3. **Distant shells.** Buildings far away drawn as closed low-poly shells
   instead of full meshes, so the town stays visible without its full cost
   (prototype on Balmora first).
4. **Your own estimate.** A builder command that estimates every map of the
   island from your own Morrowind files, shown as a layer on the Toolkit's
   World Map.

Before the v0.0.32 release (fix-before-release list):

- Visiting Vivec: `dbg tp vivec` takes you to the Vivec Arena preview (outside only;
  its doors do not open yet), and the release notes say so
  ([DEBUG-TP-TOWN-NAMES-32](../../bugs/DEBUG-TP-TOWN-NAMES-32.md), fixed in source).
- A from-scratch build with the repository builder reproduces the release payload,
  file by file, with the recorded Seyda Neen exception
  ([BUILD-WORLD-LAYOUT-DRIFT-32](../../bugs/BUILD-WORLD-LAYOUT-DRIFT-32.md) byte check
  included).
- No private-test waiver: the Arena residents pass the actor check or are left out
  ([VIVEC-ARENA-ACTORS-32](../../bugs/VIVEC-ARENA-ACTORS-32.md)).

### Decided: a world streamer with no duplicated assets - the whole game on one hard file

Keep the AmiQuake engine (renderer, lighting, collision, QuakeC) and change how
the open world is stored: every asset stored once and placed by reference, as
Morrowind itself does (its base game holds all meshes and textures in about
310 MB and the whole world in an 80 MB file), streamed around the player.

**Why.** Today every exterior region is a self-contained Quake map holding
everything visible from it, so each exterior object is stored about ten times
([WORLD-REGION-DUPLICATION-31](../../bugs/WORLD-REGION-DUPLICATION-31.md); Seyda Neen
24 times per face, Balmora 7 times, [sub-cell redundancy](../../SUBCELL_REDUNDANCY.md)).
Two towns and the terrain already take 4.8 GB; with today's pipeline the whole
game would need about 24 GB (15 legacy partitions), and the oversized regions
cause most heap failures. Quake's `vis` gives little outdoors
([town visibility](../../performance/TOWN-VISIBILITY.md)), so the new layout gives up
nothing it was providing.

**Measured result (8 October 2026, estimate built from the game's own data:
every unique mesh, collision hull and texture counted, light per placement
checked against real bakes; [asset census](../../ASSET_CENSUS.md),
[streamer design](../../WORLD_STREAMER.md)):**

| | Today's pipeline | World streamer |
| --- | ---: | ---: |
| Whole game, all files | about 24 GB | **about 1.75 GB** (a leaner layout 1.61 GB) |
| Legacy-safe drive images (under 4 GiB) | 8 | **1** (estimated; see the note below the table) |
| Every texture of the game | about 1.4 GB (a copy in every map) | **19 MB** (each stored once) |
| Island terrain | about 1.8 GB compiled | **17 MB** as a heightfield |
| Exterior model variants | 33,076 | **1,405** meshes (scale and tilt applied at run time) |
| Worst memory around the player | regions over the heap budget | **4.9 MB** with 256-unit chunks |
| Largest load while walking Balmora | 4.6 MB per region crossing | **0.8-1.4 MB** per chunk |

The non-map part of these totals (sound, music, video, the NPC gallery) is still
v0.0.31's, which covers two towns: the whole game's actors and voices will add to
it, so expect the hard file to be well over half full, but still one hard file.

The target is the whole game on one legacy-safe drive image (under 4 GiB, with
partitions under 2 GiB); two images is the absolute limit. Every file follows
classic FFS: files well under 2 GiB (asset packs of about 1 GiB at most, split
by area), names of at most 30 characters, few files per directory, packs
written last and whole in map order. The builder will check this layout.

**How it works:**

- **Asset packs** (Quake PAK files, split by area and stored in map order): each
  mesh, collision hull and texture once, one shared texture pool.
- **Chunks** (grain still to be measured; 256 units looked best on memory, larger
  chunks need fewer disk reads): each holds terrain (compiled per chunk first; a
  quantized heightfield built at load is a later optimisation, because collision
  then needs a new path) and a list of placements: which mesh, where, which
  way, how large, and a lighting record.
- **Scale and tilt at run time** for drawing; collision hulls stored once and
  expanded per placement at load.
- **Three lighting tiers:** terrain keeps its lightmaps; buildings, furniture
  and rocks get lightmaps per placement on shared geometry; flora and clutter
  get one light level each (outdoor objects already have no lightmaps today).
- **Memory:** a ring of chunks around the player inside draw distance, loaded
  ahead of you and released through Quake's cache (made able to move brush
  models); a loader process reads the disk while the game keeps drawing;
  coordinates re-centred as you travel so they stay within Quake's range.
- **Distance tiers** for the frame rate: full detail nearby, closed low-poly
  shells further out, the horizon beyond.
- **Interiors** stay legacy Quake maps behind doors in the first CHIM releases.
  Moving their pieces to shared placements later removes the 220-model limit, but
  then they also need the per-sector visibility lists outdoors needs, because
  placements are not culled by Quake's `vis`.

**Plan:**

1. **v0.0.32 - Last Stop on the Old Line: Window-Shopping in Vivec** (released, the last
   release on the legacy engine and builder, built from scratch): Vivec with today's format; the measurements behind the
   streamer (census done; renderer counters and a cycle-approximate emulator
   profile in progress); real 68040 safety (no library sine and cosine per
   frame, Quake-style number parsing, your own FPU support library if you have
   one); a map loader without temporary copies; one shared face builder with a
   validator; builder types: today's region pipeline kept as the "legacy"
   builder, CHIM as the new one (named, not numbered; CHIM has its own version).
2. **v0.0.33 - Towards CHIM: Replacing the Engine Block** (released, the first CHIM engine release): the streamer (CHIM builder and engine 0.1.0) on Balmora, Seyda Neen and the cells
   between them, measured against v0.0.31 on the same routes: worst frame time,
   bytes per crossing, memory peak, saves mid-stream.
3. **Next:** the south-west corridor (Seyda Neen, Pelagiad, Balmora, Vivec,
   Ebonheart exteriors), then the rest of the island release by release. CHIM 1.0
   is the release in which the whole island runs; expect months, not weeks. We
   are aiming for the whole island by Morrowind's 25th anniversary, 1 May 2027:
   an aim, not a promise.

Repository layout from v0.0.33 (decided 8 October 2026). CHIM is the same AmiQuake
engine growing a streamer, not a second engine, so the engine stays one tree:

- `engine/aga/src/` remains the one engine; CHIM's own code (model library, chunk
  loader, world shift) lives in `engine/aga/src/chim/` with small hooks in the
  Quake files. "Legacy" is the old code path, used whenever no CHIM data is
  present, and the v0.0.32 tag.
- `tools/chim/` holds the CHIM builder. The parts both builders use (model and
  texture conversion, BSP writing) move step by step into one shared package, so
  the legacy builder and CHIM call the same code rather than copies.
- `docs/chim/` holds the CHIM format, design, measurements and release notes.
- Licences stay clear per folder: the engine is GPLv2 (from Quake), the builder
  GPLv3.
- Existing files move only after v0.0.32 ships, in one restructure commit with
  `git mv` (history follows) and the path tests and release file list updated
  in the same commit. Until then CHIM work only adds new folders.

The open question is speed on a real 68040: every figure so far comes from the
emulator ([BENCH-JIT-PROFILE-32](../../bugs/BENCH-JIT-PROFILE-32.md)), so a small
benchmark for real accelerated A1200s is being prepared. How data streams
today: [DATA_STREAMING.md](../../DATA_STREAMING.md).

### Near future: fires and lava across the world

- **Fires everywhere.** The new hearth fire (flames shaped by each Morrowind
  emitter, a hot colour ramp and rising embers) reaches every fireplace,
  brazier, campfire and firepit as maps are rebuilt; each keeps its baked
  light, and Morrowind's flicker and pulse light flags become Quake light
  styles so the firelight flickers (cost measured on the 68040 first).
- **Lava fields** (Molag Amur and Sheogorad outdoors, and 59 interiors such as
  the Dagoth Ur facility, [lava census](../../LAVA.md)): Morrowind's lava pools
  converted to Quake liquid surfaces, which the engine already draws with an
  animated warp and full brightness, with lava contents (blood-red view tint
  and Morrowind's damage when entered) and a few embers rising from the surface.

Before building more of the world at scale: the [trackers](../../trackers/README.md)
(world progress, entities, points of interest), so nothing is left behind.

After that: lighting follow-ups, a battle-arena test room, then inventory,
character statistics, a map that reveals as you travel, and the heap option
below.

## Planned: heap size matched to the machine it runs on, 7 October 2026

The game heap is a fixed 11 MiB. On the reference configuration a fully loaded
Seyda Neen sub-cell leaves only about 2.6 MB of it for cached models, so each
crossing evicts and re-reads actor models
([Seyda Neen performance](../superseded/SEYDA_NEEN_PERFORMANCE.md)). Accelerated Amigas such
as an A1200 with a PiStorm32 Lite or a full 68060 board have far more Fast RAM
([hardware FAQ](../../FAQ.md#can-todays-heavily-upgraded-amigas-realistically-run-amiwind)).

Plan, measured before it is built:

1. Emulator test: more Fast RAM and a larger heap on the same Seyda Neen route.
   Continue only if evictions and crossing times improve clearly.
2. [x] Startup check: when much more Fast RAM is available, the game uses it by itself
   (maintainer, 16 October 2026: the benefits come automatically): a short notice in plain
   words says how much extra RAM was found and that it is being used for caches, with a key
   (M) to skip it for this start (the game then runs on the baseline). An Options setting
   (Extra RAM) turns it off for good; the engine falls back to no extra caches if the larger
   allocation fails. Done in v0.0.42-rc1 for the CHIM cache, the chunks kept after leaving
   them and the look-ahead, with no upper limit but the machine (one bank per memory region,
   each under 2 GiB); measured 17 October 2026 in FS-UAE, 16 MiB against 128 MiB: zone
   failures 625-655 and 288-312 to none, evictions on a Seyda Neen flight 487-550 to none,
   frame time unchanged within drift; 16 MiB takes nothing
   ([memory guide](../../chim/build_guide/MEMORY.md#more-fast-ram-the-automatic-chim-cache)).
   The game heap stays at its built size: a larger heap only feeds Quake's actor and sound
   cache, and step 1 (does it help the Seyda Neen crossing?) is not measured yet, so it
   stays manual (`-heapmb`).

The baseline does not change: AmiWind must stay playable on the reference
configuration with the 11 MiB heap. Memory budgets, release gates and
acceptance stay measured there, and nothing may depend on the larger heap.

### The cache plan: extra RAM spent on not doing work twice (16 October 2026)

Project decision, 16 October 2026: the baseline game keeps working on today's memory setup, and the game uses more
RAM when a machine has it, as caches. This extends the 11 October plan (adaptive CHIM caching and non-blocking world
streaming). Step zero exists already: the start arguments `-chimcache KIB` (shared models and textures kept across
map changes) and `-heapmb N` ([hardware guide](../../REAL_HARDWARE.md#more-fast-ram-the-memory-settings-that-exist-today));
they stay as the manual override when the sizing becomes automatic. The memory budgets that must fit (the CHIM zone gate) stay the same; a
16 MB machine plays exactly as today, a 128 MB card or a PiStorm plays smoother. At start-up the engine asks how
much fast RAM is free and sizes the caches from it; each gain is measured in the emulator, then on real hardware,
in order of expected gain:

1. A larger surface cache: Quake's lit surfaces rebuilt less often, a direct frame-rate gain.
2. [x] Streamed CHIM chunks, models and textures kept resident in a larger LRU cache (Quake's `Cache_*`), so ground
   already seen costs no disk reads. v0.0.42-rc1: the automatic CHIM cache banks (step 2 above); measured: no
   evictions and no failed loads where 16 MiB had hundreds.
3. [x] Prefetch further ahead: the next frames' chunks loaded before the edge is reached, seamless crossings on slow
   disks. v0.0.42-rc1: the look-ahead doubles from 8 MiB of cache and triples from 32 MiB; first-time ground
   still reads in the frame (worst frames 0.19-0.29 s on a flight in FS-UAE, against 0.22-0.36 s on 16 MiB):
   that needs reads that finish in the background.
   [x] v0.0.43 (CHIM-CROSSING-SYNC-LOAD-43): outdoors every cell is its own frame map, so the pauses were the cell
   crossings themselves, a map change each. With extra RAM the files of the cells ahead are read into spare RAM in
   slices (the 2x2 block at the nearest corner first, the cell walked towards leading, then the 3x3 ring; the block
   moves only past a margin, so a corner or an edge does not load and drop the same cells), and the world index and
   each frame's placement count stay in RAM instead of being read on every crossing. Measured in FS-UAE (JIT,
   128 MiB, the same open-world route on the dev2 data): crossing median 452 ms to 223 ms, seconds with a frame of
   300 ms or more 11 to 2 of 178; a four-cell corner 426 ms to 146 ms. 16 MiB unchanged.
4. Visited interiors kept in RAM: going back through a door needs no loading pause.
5. Read caching for the hard file: recently read blocks stay in memory. (v0.0.43: the CHIM prefetch above is this
   for the world's files: read ahead, kept, served from RAM.)
6. [x] The game heap sized from the free Fast RAM (v0.0.43, ENGINE-HEAP-FIXED-SIZE-43): the built 11 MiB on 16 MiB
   machines, up to 24 MiB with plenty of RAM (128 MiB: 24 MiB heap, 82 MiB CHIM cache), so Quake's own cache keeps
   actors and sounds across map changes and the maps keep their 2 MiB safety gap; `-heapmb` stays the override.
