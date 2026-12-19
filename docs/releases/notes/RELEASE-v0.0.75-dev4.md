# AmiWind v0.0.75-dev4 (in development)

_Last updated with AmiWind v0.0.75-dev4 (19 December 2026)._

Development snapshot, 19 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.74: In Good Company](RELEASE-v0.0.74.md). Previous snapshot: [v0.0.75-dev3](RELEASE-v0.0.75-dev3.md).

The fourth development snapshot of v0.0.75. It frees the old area's models on every area change, draws the lockpick and
the probe in the hand and names the lock and trap words and the bound key on the action line, brings a merchant's own
containers and shelf items onto its Barter page, and makes a load keep the save's actor changes and give back the
creatures of the save's levelled points. It also carries debug commands for a paced, watchable run and for the Barter,
inventory and magic windows, a build check of every lock, key, trap and owner against the original game's masters, and
the main quest walked and ridden further without teleports. Each change is tested and gated and listed below, each with
what is seen in play of it. Its emulator presets, `AmiWind-v0.0.75-dev4-FS-UAE.fs-uae` and
`AmiWind-v0.0.75-dev4-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

Whether a change has been seen in play comes from the bug tracker's own records and the macro library's tries ledger: a
change with a recorded test session in the emulator says so, and every other change is not yet seen in play. The image of
this snapshot has not been played yet, so no change of this snapshot is recorded as seen in play. Where an item below says
"seen in play on the v0.0.75-dev3 image", the run was made on the previous snapshot's build, before this snapshot, and
not on this one.

## New since v0.0.75-dev3

### The game

- **Every area change frees the old area's models, and a room is freed in full on leaving it.** The models and textures of
  the area left are released at once on every change of area; a room's own are freed in full, and only an exterior's
  shared set stays. The player's own parts are kept. Together with the previous snapshot's change to the model cache, this
  is aimed at the slowdown on coming into a room by its back door
  ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md),
  [what an area change frees](../../PERSISTENCE_AND_STREAMING.md)). Made and tested, not seen in play yet.
- **The lockpick and the probe are drawn in the hand, and the action line speaks the lock and trap words.** A readied
  lockpick or probe is drawn in the player's hand. Under the view the action line names the key first, as every other
  prompt: `E: Open` or `E: Unlock` on a locked door or container, `Pick lock` with a lockpick readied and `Disarm trap`
  with a probe readied, with the status line saying `Locked, level N` or `Trapped`; a lock the use key does not open and
  no lockpick carried says `You don't have a lockpick.` Every prompt of the view names the key as bound in the controls,
  and the weapon box shows a readied tool
  ([FOCUS-BOX-NO-TRAPPED-WORD-75](../../bugs/FOCUS-BOX-NO-TRAPPED-WORD-75.md),
  [the inventory page](../../INVENTORY.md), [the interaction layouts](../../INTERACTION_LAYOUTS.md)). Made and tested, not
  seen in play yet.
- **A merchant's own containers and shelf items are on its Barter page, with the trade's sound.** The Buy page lists what
  lies in the containers the merchant owns in the place it stands in (never an organic one) and the loose things it owns
  there, as the original sells them, each stacked onto the row of the same thing it carries; a purchase takes the
  merchant's own copy first, then the container's, then the shelf's. A trade closed on the page plays the original's
  trade sound ([the dialogue features page](../../DIALOGUE_FEATURES.md), [the sound parity page](../../SOUND_PARITY.md)).
  Made and tested, not seen in play yet.
- **A load keeps the save's actor changes and gives back the creatures of its levelled points.** A load no longer turns
  every actor's saved place into a permanent change of the world list: an actor takes its place from the save once, and
  a save made at once writes the same as before the load. The cells that join while a load waits for its map read the
  save's list, so a levelled point that gave nothing at the save gives nothing after its load, where it used to roll
  again and give creatures the save never had. A load reads every package a save can write (255, where it read 64), and
  the save names any it had to leave out. The page holds the table of every count a save keeps against the most the game
  reaches ([a load holds what its save held](../../SAVEGAME_PLAN.md#a-load-holds-what-its-save-held-v0075),
  [a load gives back the creatures its save had](../../SAVEGAME_PLAN.md#a-load-gives-back-the-creatures-its-save-had-v0075),
  [the headroom table](../../SAVEGAME_PLAN.md#headroom-every-count-a-save-holds-against-the-most-the-game-reaches-v0075)).
  Native tests cover the rows, the joins and the packages. Made and tested, not seen in play yet.

### Debug tools and automated play

- **A watchable pace.** `dbg watchpace on` makes the automated walk, aim and fight turn the view at a player's rate and
  makes a scripted press under unread text wait a reading pause first; off is full speed. The Live Feed gains a live and
  a watch probe for following a run on the Toolkit ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md),
  [the Live Feed](../../LIVE_FEED.md)). Not seen in play yet.
- **A build check of every lock, key, trap and owner.** The build compares each lock, key, trap and owner of its tables
  with the original game's masters and refuses a difference it cannot name as the game's own
  ([the macro library](../../MACROS.md)). Builder only.
- **The Barter, inventory and magic windows worked by their own keys.** `dbg barter buy` and `dbg barter sell` run a
  purchase and a sale through the Barter page at the page's haggled price; `dbg inventory use` and `dbg inventory equip`
  work the inventory window, and `dbg magic select` the Magic window, with each window's own keys
  ([the console commands](../../AMIWIND_CONSOLE_COMMANDS.md)). Not seen in play yet.
- **The main quest walked and ridden with no teleport.** Rungs 1, 2, 7 and 9 to 30, 32 and 33 are converted: the
  purchases the quest makes go through the Barter page, and the run is judged played only when nothing stood in for the
  player ([the main quest's page](../../macros/quest-main.md)). Not seen in play yet.
- **The walk's holds and detours.** The walk holds while a script's message box is up, the opening's door legs end on the
  next scene, a detour that can no longer reach its target ends as blocked and names who stands in the way, and rung 28
  takes its own way round the corridor of the Hall of Wisdom. Not seen in play yet.

### Work in progress

These are plans, not changes; none of them is in this snapshot.

- **The main quest walked end to end without debug teleports.** Rungs 35 and 36 are still being converted, and the gold
  the quest carries is not yet counted through the whole run.
- **The save headroom.** Several counts of the headroom table are not counted yet (the table says which).
- **A streamed playthrough** of the automated runs at the watchable pace.

The rest of the open plan follows the [roadmap](../../ROADMAP.md).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75-dev3](RELEASE-v0.0.75-dev3.md#in-game-checklist-for-this-snapshot) stand. Switch on the
developer commands first (`developer 1`). Each part below is made and tested and is not yet seen in play:

- **Arrille's Tradehouse and other rooms.** Coming in by the back door keeps the frame rate, and walking out and in
  between areas keeps it.
- **Locks and traps.** With a lockpick readied the action line under a locked door or container says `Pick lock`, with a
  probe on a trapped one `Disarm trap`; with the key carried it says `E: Unlock`; a trapped container says `Trapped`; a
  lock with no pick carried says `You don't have a lockpick.`; the pick and the probe are drawn in the hand.
- **Barter.** A merchant's own chests and shelf things are on its Buy page, and a trade plays its sound.
- **Save and load.** A save and its load at the start of a new game in Seyda Neen leave the same creatures standing and
  waiting.
- **Debug commands.** `dbg watchpace on`, `dbg barter buy`, `dbg inventory use` and `dbg magic select` work from the
  console.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The Known list of [v0.0.75-dev3](RELEASE-v0.0.75-dev3.md#known-in-this-build) stands, adjusted below.

- **Fixed in source in this snapshot, not seen in play yet:** the slowdown after coming into Arrille's Tradehouse by its
  back door, seen again on the v0.0.75-dev3 image and reopened, with this snapshot's freeing of the old area's models as
  its second fix ([FIGHT-FRAMES-REOPEN-MODELS-74](../../bugs/FIGHT-FRAMES-REOPEN-MODELS-74.md)); a trapped container's name
  not saying "Trapped" ([FOCUS-BOX-NO-TRAPPED-WORD-75](../../bugs/FOCUS-BOX-NO-TRAPPED-WORD-75.md)); and the faults of a
  load named above (a load turning saved actor places into permanent changes, a levelled point rolling again, and a load
  reading at most 64 packages), which have no register page of their own: they are described in
  [the save plan](../../SAVEGAME_PLAN.md#a-load-holds-what-its-save-held-v0075).
- **Seen in play on the v0.0.75-dev3 image for the parts run:** locked containers opening to the pick and the key
  ([LOCKED-CONTAINERS-NEVER-OPEN-67](../../bugs/LOCKED-CONTAINERS-NEVER-OPEN-67.md)) and trapped doors and containers
  springing their trap ([DOOR-TRAPS-NOT-SPRUNG-55](../../bugs/DOOR-TRAPS-NOT-SPRUNG-55.md)). Both stay open for the Open
  spell and for trapped doors.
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
- **The Heart chamber's colours turn brown during the fight at the end of the main quest**
  ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)).
- **Telekinesis does not reach the barrel in a Seyda Neen courtyard** that is an opening's own object, unlike the original;
  ordinary containers are reached
  ([TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74](../../bugs/TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74.md)).
- **Main quest rungs are not seen in play past rung 27.** Rungs 1, 2, 7 and 9 to 30, 32 and 33 walk without a teleport
  in the automated runs and rungs 35 and 36 are still converting; none of this snapshot's runs is recorded as seen in play.
- **Most of the casting tracker's results are open** as in the release.
