# AmiWind v0.0.75-dev7 (in development)

_Last updated with AmiWind v0.0.75-dev7 (19 December 2026)._

Development snapshot, 19 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev6](RELEASE-v0.0.75-dev6.md).

The seventh development snapshot of v0.0.75, and a small one: a single change to the builder. A build now says which Python
it runs on and which builder environment it looked for, so a build that starts on the wrong Python is no longer silent
about it. There is no change to the game in this snapshot, and the changes of
[v0.0.75-dev6](RELEASE-v0.0.75-dev6.md) and the earlier snapshots stand. The change is tested and gated and listed below.
Its emulator presets, `AmiWind-v0.0.75-dev7-FS-UAE.fs-uae` and `AmiWind-v0.0.75-dev7-WinUAE.uae`, both start with 32 MB of
Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger. The
change of this snapshot belongs to the builder, not to the game, and has not been seen in a build yet.

## New since v0.0.75-dev6

### The builder

- **The build says which Python it runs on and which builder environment it looked for.** At its start, when there is no
  builder environment at the tools folder (`--tools-dir`, by default next to the source checkout), the build says so and
  names the Python it runs on. When `AMIWIND_PYTHON` sets the Python, it says that too. The dependency stop now also names
  the builder environment next to the Python: there is none at the path, it is in use, or it is present but not in use.
  A first build that was started on the system Python stopped on packages that were installed in the tools' environment
  elsewhere, and nothing said so. To avoid it, keep the tools folder next to the source checkout, or name it with
  `--tools-dir`. See [the build on Linux](../../LINUX_BUILD.md#the-first-build-the-dependency-check) and
  [the dependency check](../../BUILD_DEPENDENCIES.md#the-dependency-check). Made and tested, not seen in a build yet; the
  report that a first build stopped on a missing package
  ([BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75](../../bugs/BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75.md)) stays open in
  the register until a build on a machine without the packages shows it.

### The game

There is no change to the game in this snapshot. The changes of [v0.0.75-dev6](RELEASE-v0.0.75-dev6.md#new-since-v0075-dev5)
and the earlier snapshots stand.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev6](RELEASE-v0.0.75-dev6.md#in-game-checklist-for-this-snapshot) stand. There is nothing new to
check in the game; the change of this snapshot is the builder's. Made and tested, not yet seen in a build:

- **Builder.** A build started with no builder environment at the tools folder says so at its start and names the Python it
  runs on; a dependency stop names the builder environment. Report: what the build printed, and the build's name.

## Known in this build

No entry of the [v0.0.75-dev6 list](RELEASE-v0.0.75-dev6.md#known-in-this-build) changed its state in this snapshot; the builder entry this change aims at,
[BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75](../../bugs/BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75.md), stays open until a build shows it. The list as it stands:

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
