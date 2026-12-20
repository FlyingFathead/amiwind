# AmiWind v0.0.75-dev6 (in development)

_Last updated with AmiWind v0.0.75-dev6 (19 December 2026)._

Development snapshot, 19 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev5](RELEASE-v0.0.75-dev5.md).

The sixth development snapshot of v0.0.75. The builder comes first: a build now checks every dependency before it reads
the game files or a cache, and stops with one block that names what is missing and how to install it. The rest is
automated play and the walk that drives it: a talk that persuades through the game's own Persuasion page, a walk that
uses its target within the use key's reach, a load door into its own map reported as used, and the main quest written
further, through rungs 38 to 48. There is no change to the game itself in this snapshot beyond what these debug tools
use, and the game changes of [v0.0.75-dev5](RELEASE-v0.0.75-dev5.md) and the earlier snapshots stand. Each change is
tested and gated and listed below, each with what is seen in play of it. Its emulator presets,
`AmiWind-v0.0.75-dev6-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev6-WinUAE.uae`, both start with 32 MB of Fast RAM, which the
game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger: a
change with a recorded test session in the emulator says so, and every other change is not yet seen in play. The image of
this snapshot has not been played yet, so no change of this snapshot is recorded as seen in play. Where an item below says
"seen in play on the v0.0.75-dev5 image", the run was made on the previous snapshot's build, before this snapshot, and
not on this one.

## New since v0.0.75-dev5

### The builder

- **A build checks every dependency first.** Every image build, and its `--check` and `--plan`, begins with one check of
  everything it needs, before it reads the game files or any cache: each Python package the builder imports (a real import
  in the Python the build runs in, at the minimum version: setuptools, PyFFI, NumPy, Pillow, fast-simplification, SciPy
  and amitools) and each program and kit its stages call (make, the C and C++ compilers, ffmpeg and ffprobe, xdftool and
  rdbtool, the Amiga cross SDK, ericw-tools, a QuakeC compiler, the console font, and FS-UAE when the build starts it).
  Anything missing stops the build before its first step with one block that names each item, what needs it and how to
  install it. With `--autoinstall` the setup runs first and the check after it; in a terminal on Linux without it the
  build asks once whether to install what is missing; without a terminal it never asks and never installs. An early check
  that needs a package which is missing now names the package and the install command, where it said that the check itself
  had failed. See [the build on Linux](../../LINUX_BUILD.md#the-first-build-the-dependency-check) and
  [the dependency check](../../BUILD_DEPENDENCIES.md#the-dependency-check). Made and tested, not seen in a build yet; the
  tester's report that a first build with `--autoinstall` stopped at once on a missing package
  ([BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75](../../bugs/BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75.md)) is still open
  in the register until a build on a machine without the packages shows it.

### The game

There is no engine change for the game itself in this snapshot beyond what the debug tools below use. The changes of
[v0.0.75-dev5](RELEASE-v0.0.75-dev5.md#new-since-v0075-dev4) stand, and with them those of
[v0.0.75-dev4](RELEASE-v0.0.75-dev4.md#new-since-v0075-dev3): the old area's models freed on every area change, the
lockpick and the probe in the hand with the lock and trap words on the action line, a merchant's own containers and shelf
items on its Barter page, and a load that keeps the save's actor changes.

### Debug tools and automated play

- **The automated talk persuades.** `dbg autodialogue guided persuade:ACTION [until N] [max N]` persuades the speaker
  through the game's own Persuasion page: Admire, Intimidate, Taunt and the three bribes, the game's own rolls deciding
  each try. It stops at the goal, at the try limit, before a bribe the player cannot pay, or when the talk ends. The gym
  macro `gym/persuade_each_action` runs each action ([persuading by script](../../FS-UAE-DEVELOPMENT.md#persuading-by-script),
  [the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Made and tested, not seen in play yet.
- **The automated walk uses its target within the use key's reach.** Beside a barrel, a person or a load door, the walk
  asks for the use key's own focus the way the key does, the opening's own object first, and goes to a load door's front
  when the door's use box is a slab; when it does not use, its line says why. This is the walk stop that ended the
  opening from a complete restart at the courtyard barrel of the census office and the Levitate ascent and rung 28 at a load
  door's front in Vivec's St. Olms canton on the previous image
  ([INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75](../../bugs/INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75.md) stays open until a run on
  the new image passes them). Made and tested, not seen in play yet.
- **`dbg interact` reports a load door into its own map as used.** The door of St. Olms' Haunted Manor that leads to
  another part of the same room was judged as nothing happening although the player went through
  ([INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75](../../bugs/INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75.md), found by reading
  the code, open until a run shows it). Made and tested, not seen in play yet.
- **The Invisibility macro counts no break for a cast with nothing on to end.** A fix in the macro, whose count failed on
  the previous image ([the macro library](../../MACROS.md)). Builder only; the macro has not passed on an image yet.
- **The main quest, rungs 38 to 48, written.** Back to Sul-Matuul with the three tokens, the Moon-and-Star and Peakstar in
  the Cavern of the Incarnate, Nibani Maesa's Fourth and Fifth Trials, the Redoran Hortator (the six councilors, Venim's
  duel in the Arena, Athyn Sarethi naming the player), Dram Bero's Hlaalu vote, and Sul-Matuul naming the player the
  Urshilaku Nerevarine. They are played with the player's own keys, walked and ridden at the asked fares, and none has run
  on an image yet ([the main quest's page](../../macros/quest-main.md)). Written, not seen in play.

### Seen in play on the v0.0.75-dev5 image

These runs were made on the previous snapshot's image (build `450aa34`, 19 December 2026), before this snapshot, as the
macro library's tries ledger records them:

- **A merchant's own gold runs out as the player sells.** Passed in play in Arrille's Tradehouse, Seyda Neen
  (`mechanics/barter/merchant_gold_runs_out`); on the v0.0.75-dev4 image the same run failed.
- **Using an object ends Invisibility.** Passed in play in Arrille's Tradehouse, Seyda Neen
  (`mechanics/spell-effects/invisibility_activation`); on the v0.0.75-dev4 image the same run failed.

The runs that failed on that image are not passes, and this snapshot's changes aim at them:

- The opening from a complete restart stopped at the census yard's barrel in Seyda Neen, where the ring of Fargoth is
  handed out ([MACROS.md](../../MACROS.md)).
- The Levitate ascent, and the main quest's rung 28 run, stopped at a load door's front in Vivec's St. Olms canton.
- The Invisibility macro's break count failed (`mechanics/spell-effects/invisibility_broken`; the fix is in the macro).
- The main quest's rung 16 (the run from the Bonebiter orders) stopped at its first assertion, the silver war axe, in the
  Wise Woman's yurt of the Urshilaku camp: run alone, without the earlier rungs' save, which holds the axe, it had none.

### Seen in play on the v0.0.75-dev4 image

The tries ledger also records these runs on the v0.0.75-dev4 image (build `c8975d1`): a sale to Ra'Virr in Balmora, the
saved disposition of a persuaded person in Seyda Neen, the worn Fortify effect kept, and the worn item added for Fargoth
and Varus, all passed. A merchant's own gold and the Invisibility activation run failed there and pass on the
v0.0.75-dev5 image above.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The main quest walked end to end without debug teleports.** The Ahemmusa, Zainab and Erabenimsun trials are being
  written, and the run is not yet judged played from the opening to the end.
- **A streamed playthrough** of the automated runs at the watchable pace.
- **The creature and character models** are not repaired yet.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev5](RELEASE-v0.0.75-dev5.md#in-game-checklist-for-this-snapshot) stand. Switch on the
developer commands first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Persuasion.** `dbg autodialogue guided persuade:admire until 60` (and `intimidate`, `taunt`, `bribe10`, `bribe100`,
  `bribe1000`) works the Persuasion page and stops at the goal, the try limit or the end of the talk.
- **Walks.** `dbg interact` beside the census yard's barrel and a load door in Vivec uses it; a load door into its own
  room is reported as used.
- **Builder.** A build on a machine without a package or a tool stops with the block that names it; with `--autoinstall` it
  installs first.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.75-dev5](RELEASE-v0.0.75-dev5.md#known-in-this-build) stands, with the entries below added or
adjusted from the bug register. No entry of that list changed its state in this snapshot: nothing is recorded as fixed
since it.

- **Builder, open:** a first build with `--autoinstall` stopped at once on a package the setup had not installed yet
  ([BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75](../../bugs/BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75.md); the
  dependency check above is made for it and not yet seen in a build). Two stages of a development build still run on
  fewer cores than the machine has
  ([BUILD-DEV1-TAIL-STAGES-HALF-CORES-75](../../bugs/BUILD-DEV1-TAIL-STAGES-HALF-CORES-75.md),
  [BUILD-HULL-EARLY-CHECK-FEW-CORES-73](../../bugs/BUILD-HULL-EARLY-CHECK-FEW-CORES-73.md)), and the release check's clone of
  the repository through a shared folder is slow
  ([RELEASE-GUARD-SLOW-CLONE-51](../../bugs/RELEASE-GUARD-SLOW-CLONE-51.md)); all three were seen again on the
  v0.0.75-dev5 build.
- **Escape on a merchant's Barter page ends the whole conversation** where the original returns to it
  ([BARTER-ESCAPE-CLOSES-WHOLE-TALK-75](../../bugs/BARTER-ESCAPE-CLOSES-WHOLE-TALK-75.md)), seen in Arrille's Tradehouse; the
  trade itself loses nothing.
- **Debug tools, open:** the automated walk stops within reach of a barrel or a door with a wall in the line and never
  presses the use key from there
  ([INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75](../../bugs/INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75.md); this snapshot's walk change
  aims at it), `dbg interact` reports a load door into its own room as nothing happened
  ([INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75](../../bugs/INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75.md); the change above
  aims at it), a scripted session's wait for the game screen can pass on a state written before its last key press
  ([SESSION-WAITFOR-SCREEN-STALE-STATE-75](../../bugs/SESSION-WAITFOR-SCREEN-STALE-STATE-75.md)), a scripted session ends as
  a stall when one read of the game's state comes back empty, which came back on the v0.0.75-dev4 image after its fix
  ([SESSION-STALL-EMPTY-STATE-READ-67](../../bugs/SESSION-STALL-EMPTY-STATE-READ-67.md)), and some outdoor place rows of the
  test macros give a wrong town-map position
  ([MACRO-PLACE-EXTERIOR-LOCAL-Z-75](../../bugs/MACRO-PLACE-EXTERIOR-LOCAL-Z-75.md)). The earlier open debug-tool entries
  stand: [DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75](../../bugs/DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75.md),
  [INTERACT-WALK-BLOCKED-BY-WANDERER-75](../../bugs/INTERACT-WALK-BLOCKED-BY-WANDERER-75.md),
  [DBG-CONTAINER-AIM-STALE-ROW-75](../../bugs/DBG-CONTAINER-AIM-STALE-ROW-75.md) and
  [DBG-COMBAT-OFF-STOPS-PICK-PROBE-75](../../bugs/DBG-COMBAT-OFF-STOPS-PICK-PROBE-75.md). They are not part of normal play.
- **Main quest rungs are not seen in play past rung 27.** Rungs 1, 2, 7 to 30, 32, 33 and 35 to 37 walk without a teleport
  in the automated runs, and rungs 38 to 48 are written in this snapshot; none of this snapshot's runs is recorded as seen
  in play.
- **Fixed in source, not seen in play yet** (as in v0.0.75-dev5): the slowdown after coming into Arrille's Tradehouse by
  its back door ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md)) and a trapped container's
  name not saying "Trapped" ([FOCUS-BOX-NO-TRAPPED-WORD-75](../../bugs/FOCUS-BOX-NO-TRAPPED-WORD-75.md)).
- **Open as in v0.0.75-dev5:** the lock status line drawn over the HUD's place line
  ([LOCK-STATUS-LINE-OVERLAPS-PLACE-LINE-75](../../bugs/LOCK-STATUS-LINE-OVERLAPS-PLACE-LINE-75.md)), a pursuing guard that
  walks away ([GUARD-PURSUIT-ENDS-FAR-AFTER-SEEN-PICK-75](../../bugs/GUARD-PURSUIT-ENDS-FAR-AFTER-SEEN-PICK-75.md)), the two
  tomb chests that open without their key
  ([CONTAINER-KEY-ONLY-LOCK-OPENS-75](../../bugs/CONTAINER-KEY-ONLY-LOCK-OPENS-75.md)), picking a script-locked door
  ([DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75](../../bugs/DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75.md)), a turned container that
  takes the use key from the one above it
  ([ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75](../../bugs/ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75.md)), long frames in a fight in the
  Black Shalk Cornerclub ([FIGHT-CORNERCLUB-LONG-FRAMES-75](../../bugs/FIGHT-CORNERCLUB-LONG-FRAMES-75.md)), the Heart
  chamber's colours turning brown
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)), Telekinesis not reaching the
  Seyda Neen courtyard barrel
  ([TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74](../../bugs/TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74.md)), and locks and traps,
  seen in play for the parts run
  ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md),
  [DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)).
- **Most of the casting tracker's results are open** as in the release.
