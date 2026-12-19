# AmiWind v0.0.75-dev5 (in development)

_Last updated with AmiWind v0.0.75-dev5 (19 December 2026)._

Development snapshot, 19 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev4](RELEASE-v0.0.75-dev4.md).

The fifth development snapshot of v0.0.75. It is mostly automated play and the walk that drives it: a scripted walk that
stops within the use key's reach now uses its target, a walk to a load door is planned to the middle of the door's use
box, a hinged door with no box of its own is aimed at, the opening from a complete restart takes the release papers once
the census office's script has laid them, and the main quest is walked and ridden further, through rungs 35, 36 and 37,
with its gold counted over the whole ladder. There is no change to the game itself in this snapshot: the changes below
are in the debug tools and the macro library, and the game changes of v0.0.75-dev4 stand. Each change is tested and gated
and listed below, each with what is seen in play of it. Its emulator presets, `AmiWind-v0.0.75-dev5-FS-UAE.fs-uae` and
`AmiWind-v0.0.75-dev5-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger: a
change with a recorded test session in the emulator says so, and every other change is not yet seen in play. The image of
this snapshot has not been played yet, so no change of this snapshot is recorded as seen in play. Where an item below says
"seen in play on the v0.0.75-dev4 image", the run was made on the previous snapshot's build, before this snapshot, and
not on this one.

## New since v0.0.75-dev4

### The game

There is no engine change for the game itself in this snapshot. The changes of
[v0.0.75-dev4](RELEASE-v0.0.75-dev4.md#new-since-v0075-dev3) stand: the old area's models freed on every area change,
the lockpick and the probe in the hand with the lock and trap words on the action line, a merchant's own containers and
shelf items on its Barter page, and a load that keeps the save's actor changes.

### Debug tools and automated play

- **A scripted walk that stops short uses its target.** A walk that ends within the use key's own reach of its target
  (a door 56, a person or creature 72, anything else 48) now uses the target when the use key's focus from where the
  player stands is that target. Made and tested, not seen in play yet.
- **A walk to a load door is planned to the middle of the door's use box.** The walk was planned to the door's placed
  point, which for the Urshilaku camp's yurt door is the middle of the yurt; it now goes to the middle of the door's use
  box ([DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75](../../bugs/DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75.md) and
  [INTERACT-WALK-BLOCKED-BY-WANDERER-75](../../bugs/INTERACT-WALK-BLOCKED-BY-WANDERER-75.md) stay open). Made and tested,
  not seen in play yet.
- **A hinged door with no box of its own is aimed at.** The walk aims at it with the crosshair positions a door in the way
  gets, which is what the census office's hall door needs. Made and tested, not seen in play yet.
- **The opening from a complete restart takes the release papers once the census office's own script has laid them.**
  Made and tested, not seen in play yet.
- **`dbg autoheal` drinks its potion through the inventory window's own keys**, as the debug commands of the previous
  snapshot work the windows ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Made and tested, not seen in
  play yet.
- **The macro library refuses a declared shortcut that no step runs.** An entry that says it takes a shortcut must have a
  step that runs it; 85 rows that said otherwise were corrected ([the macro library](../../MACROS.md)). Builder only.
- **The main quest walked and ridden further.** Rung 8 earns its two levels by the player's own jumps, with no gym; one
  gold ledger runs over the whole ladder at the prices asked, and the gear of the thugs is looted and sold; rungs 35 and 36
  walk the camp to Kogoruhn over the map borders and buy the potions for Dagoth Ulen from Nibani Maesa; rung 37 goes down
  through Kogoruhn's lower halls to the Shadow Shield on foot ([the main quest's page](../../macros/quest-main.md)). Made
  and tested, not seen in play yet.

### Seen in play on the v0.0.75-dev4 image

These runs were made on the previous snapshot's image (build `c8975d1`, 19 December 2026), before this snapshot, as the
macro library's tries ledger records them:

- **A save and its load by the state digest.** The save and load round trip passed in one place and across a change of
  map ([the saves page](../../SAVEGAME_PLAN.md)).
- **The lock journeys.** Passed in play: a locked chest opened with a lockpick in Draren Thiralas' House; the back door of
  Arrille's Tradehouse refused, then picked; a locked shack door; a lockpick try seen by a town guard (the first run of it
  stopped waiting for the dialogue, the second passed); and a probe on a trapped urn in a tomb, whose trap sprang.

The runs that failed on that image are not passes, and this snapshot's walker changes aim at them: the opening from a
complete restart stopped in the census office at the release papers and, in a later run, at the second rung's hall step;
the Levitate ascent stopped in Vivec's St. Olms canton before its next map; and the run from the Bonebiter orders stopped
short of a door of the Urshilaku camp.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The main quest walked end to end without debug teleports.** Rungs 38 and 39 are written for the next snapshot, and the
  run is not yet judged played from the opening to the end.
- **A streamed playthrough** of the automated runs at the watchable pace.
- **The creature and character models** are not repaired yet.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev4](RELEASE-v0.0.75-dev4.md#in-game-checklist-for-this-snapshot) stand. Switch on the
developer commands first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Walks.** `dbg interact` to a door, a person or a creature that stands within the use key's reach uses it; a walk to a
  load door ends at its use box; the census office's hall door opens to the walk.
- **The opening.** `dbg restartgame` and the opening's run take the release papers in the census office.
- **Debug commands.** `dbg autoheal` drinks its potion from the inventory window.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.75-dev4](RELEASE-v0.0.75-dev4.md#known-in-this-build) stands, with the entries below added or
adjusted from the bug register.

- **Fixed in source, not seen in play yet** (as in v0.0.75-dev4): the slowdown after coming into Arrille's Tradehouse by
  its back door ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md)) and a trapped container's
  name not saying "Trapped" ([FOCUS-BOX-NO-TRAPPED-WORD-75](../../bugs/FOCUS-BOX-NO-TRAPPED-WORD-75.md)).
- **Locks and traps, seen in play for the parts run:** locked containers opening to the pick and the key
  ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md)) and trapped doors and containers
  springing their trap ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)) were seen in play on the
  v0.0.75-dev3 image, and the lock journeys above on the v0.0.75-dev4 image. Both entries stay open for the Open spell and
  for trapped doors.
- **The lock status line under a focused door is drawn over the HUD's place line when the place line is long**
  ([LOCK-STATUS-LINE-OVERLAPS-PLACE-LINE-75](../../bugs/LOCK-STATUS-LINE-OVERLAPS-PLACE-LINE-75.md)), found in the
  automated run at Arrille's Tradehouse back door.
- **A town guard marked as pursuing after a seen lockpick try sometimes walks away and never reaches the player**
  ([GUARD-PURSUIT-ENDS-FAR-AFTER-SEEN-PICK-75](../../bugs/GUARD-PURSUIT-ENDS-FAR-AFTER-SEEN-PICK-75.md)); in the lock
  journeys the first run of the seen try failed on it and the second passed.
- **Two chests of Ravel Ancestral Tomb and Dralas Ancestral Tomb locked by a key alone open without it**
  ([CONTAINER-KEY-ONLY-LOCK-OPENS-75](../../bugs/CONTAINER-KEY-ONLY-LOCK-OPENS-75.md)).
- **Picking a door that a script or the Lock effect locked is no trespass** where the original makes it one
  ([DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75](../../bugs/DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75.md)).
- **In a room, a turned container stacked on another can take the use key** while the crosshair is on the side of the
  container below it ([ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75](../../bugs/ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75.md)).
- **During a long automated fight in the Black Shalk Cornerclub, a third of the frames take more than half a second**
  ([FIGHT-CORNERCLUB-LONG-FRAMES-75](../../bugs/FIGHT-CORNERCLUB-LONG-FRAMES-75.md)).
- **Debug tools, open:** the walk to the Census office's pier-side door stops short
  ([DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75](../../bugs/DBG-GOTO-CENSUS-PIER-DOOR-UNREACHED-75.md)), the walk to a door
  stops behind a person who wanders on the path grid's link
  ([INTERACT-WALK-BLOCKED-BY-WANDERER-75](../../bugs/INTERACT-WALK-BLOCKED-BY-WANDERER-75.md)), the debug container aim can
  name another object outdoors ([DBG-CONTAINER-AIM-STALE-ROW-75](../../bugs/DBG-CONTAINER-AIM-STALE-ROW-75.md)) and
  `dbg combat off` also stops the pick and the probe
  ([DBG-COMBAT-OFF-STOPS-PICK-PROBE-75](../../bugs/DBG-COMBAT-OFF-STOPS-PICK-PROBE-75.md)). They are not part of normal play.
  This snapshot's walker changes aim at the first two; neither entry is changed by them until a run on the new image shows
  it.
- **The Heart chamber's colours turn brown during the fight at the end of the main quest**
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)).
- **Telekinesis does not reach the barrel in a Seyda Neen courtyard** that is an opening's own object, unlike the original;
  ordinary containers are reached
  ([TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74](../../bugs/TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74.md)).
- **Main quest rungs are not seen in play past rung 27.** Rungs 1, 2, 7 to 30, 32, 33 and 35 to 37 walk without a teleport
  in the automated runs, and rungs 38 and 39 are written for the next snapshot; none of this snapshot's runs is recorded as seen in play.
- **Most of the casting tracker's results are open** as in the release.
