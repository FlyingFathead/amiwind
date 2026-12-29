# AmiWind v0.0.77: And The Seventh Brings Return

_Last updated with AmiWind v0.0.77 (29 December 2026)._

Release, 29 December 2026. Running on CHIM Engine v0.2.2. Previous release: [v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md). Made from the
sixth snapshot of the version and the changes of its review: the serial debug link compiled into the game and closed
until it is switched on, the serial client's console, its whole-log download and its quit command, the waypoint list in
pages and narrowed by words, the checked map routes in the public route library, the benchmark reader refusing a
result that disagrees with its own frame lines, and the 68060 play presets and the standalone launcher showing only the
drawn picture. The six snapshots are
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md), [dev2](RELEASE-v0.0.77-dev2.md), [dev3](RELEASE-v0.0.77-dev3.md),
[dev4](RELEASE-v0.0.77-dev4.md), [dev5](RELEASE-v0.0.77-dev5.md) and [dev6](RELEASE-v0.0.77-dev6.md). The emulator presets
are `AmiWind-v0.0.77-FS-UAE.fs-uae` and `AmiWind-v0.0.77-WinUAE.uae`, both with 32 MB of Fast RAM.

## What v0.0.77 is

The version is about the game keeping more of the player's state in a save, and about the tools around the game: a script
editor that works with an Amiga keyboard and with any mounted drive, floppy exchange disks, a game that starts from the
hard disk image alone, a serial debug link, the Toolkit's map with its routes and its live walk, and the automated runs
that walk those routes, rest after a fight and fight back. The title menu, the save and load lists and the gameplay
recorder are changed too. No space is new. The [roadmap](../../ROADMAP.md) follows it.

The changes are made and checked by the native and Python tests. None of the version's changes has been seen in play yet,
and the main quest has not been played to its end in the honest automated run; the sections below say so where it
matters. Floppy support, the serial debug link and saving to another drive are experimental or held back, as said below.

## New

### Saves

- The save keeps more of the player's state: the selected spell, the powers used and when, the breath left under water,
  and the condition and charge of an item stored in a container. The comparison with the original's save, field by field,
  is not finished ([the save plan](../../SAVEGAME_PLAN.md))
  ([SAVE-SELECTED-SPELL-NOT-KEPT-77](../../bugs/SAVE-SELECTED-SPELL-NOT-KEPT-77.md),
  [POWER-COOLDOWN-NOT-SAVED-66](../../bugs/POWER-COOLDOWN-NOT-SAVED-66.md),
  [CONTAINER-ITEM-OWN-STATE-LOST-72](../../bugs/CONTAINER-ITEM-OWN-STATE-LOST-72.md)).
- The Save game and Load game lists show each slot's title (or Empty), the character and level, the place and the game
  time, and a save to a manual slot asks for its title. The title is kept in the save's existing label, so the save format
  is not changed: earlier saves load, and these saves load in earlier builds.
- A save is refused while a file of the character cannot be read, its number comes only from files that check whole, and
  a damaged header no longer stops the saves after it.
- Load game can read a save from a typed path on another drive and asks first. Writing a save to another drive is held
  back in this version, and the save list offers no drive.

### Menus and the screen

- The title menu shows four rows at a time in a box with a scrollbar. A saved setting picks one of three styles (a list
  at the left, the box at the left, or the box centred, which is the default), a greyed Extras row sits below the others,
  and Credits opens a choice between the Morrowind credits video and two scrolling pages of AmiWind's own credits. Its
  labels are centred on the box
  ([MENU-TEXT-LEFT-OF-TRIANGLE-77](../../bugs/MENU-TEXT-LEFT-OF-TRIANGLE-77.md)).
- The look range is the original's, 89 degrees up and 89 down, with every rule that limits the view reading it from one
  place. The aim row shows an aimed item's weight and value after its action.
- `dbg vanish photo` turns vanish and photo mode on in one switch.

### The world and its creatures

- The creatures placed on both sides of the edge between a town and the land around it are joined, each placement once
  ([TOWN-EDGE-CREATURES-NOT-JOINED-77](../../bugs/TOWN-EDGE-CREATURES-NOT-JOINED-77.md)).
- A person or creature made with `dbg spawn`, a creature summoned by a spell or a scroll, one that interrupts a rest and an
  actor a script places each get a free spot of their own.
- A creature's spawn that would leave too few free entity slots is turned away with a line on the console, where it had
  ended the session; `dbg edicts` reads the table, and the build checks each map's room in it.
- Melee hits have a third choice, larger hitboxes for very small creatures, off by default.
- The gameplay recorder goes on in numbered parts that replay in order when a recording grows past one file, and its keys
  are F7 and F3 with no Ctrl combination, so they no longer toggle sneak
  ([RECORDER-CTRL-R-TOGGLES-SNEAK-77](../../bugs/RECORDER-CTRL-R-TOGGLES-SNEAK-77.md)).

### The script editor and the drives

- The in-game script editor (`dbg script`) takes Amiga keys for its line, page and document moves, lists every key on Help
  or F1, and opens, saves and runs scripts from any mounted drive: Load, Save and Save As browse the game drive and any
  AmigaDOS volume, DF0: included. A name past 127 characters is refused and nothing loads or saves. A disk changed during
  a save or an export is never written to or cleaned as the first disk. A red experimental band shows while a floppy file
  is picked or open.
- Floppy exchange disks are experimental. The disk tool (`tools/adf_image.py`) makes a new disk, a session copy and a
  clean copy whole or not at all, makes every disk without boot code and refuses to read one that holds it, and checks a
  disk's contents against what the game reads and writes. Saving over an existing disk is held back in this version
  ([floppy exchange](../../FLOPPY_EXCHANGE.md)).
- A game started from the hard disk image no longer looks for a floppy: the image's boot partition has a priority above
  the floppy drive's, and every emulator configuration the tools write starts with every floppy drive empty.
- Two debug commands, `dbg aw hors super` and `dbg aw hors supergear`, load a test character for the automated runs. Both
  mark debug use.

### The serial debug link (experimental)

- A development tool that carries the console log, the guest's named logs, scripts and a live position line between two
  machines over the Amiga's serial device, with a client tool and a runner on the other machine
  ([the serial link](../../EXPERIMENTAL-SERIAL.md)).
- It is compiled into the default game and stays closed until a step of your own opens it: `aw_serial_debug 1` in the
  console reads state, the console and the named logs, `2` also takes commands, batches and scripts, `3` also captures
  the messages the screen leaves out, and `0` closes it; the start option `-awserial` sets 2. A level set while the
  game starts is not used, and a demo or a multiplayer game closes the link for the rest of the run. At level 0 the
  tests count no call of the serial device. The builder's `--serial-link out` makes the minimal engine without it.
- AmigaOS must be able to open `serial.device`. We tested in FS-UAE with the stock A1200 Kickstart 3.1 ROM. That ROM
  does not contain serial.device, and the AmiWind boot image does not have it: on a private copy of the image, put it
  from your own Workbench 3.x into a Devs folder at the root of the boot drive (create the folder if there is none),
  or start the game from a Workbench set-up that has it. AmiWind does not include the driver. "Serial debug
  unavailable" means the link could not be opened, for this or another reason (for example memory, the message port,
  the request, the line's settings or the exit handler).
- The client's console takes every typed command in order, while the log goes on; a line is sent once it is complete.
- The client downloads a whole log to a file only when the run asks for it with `--enable-dump`, and it keeps a failed
  download's bytes under a name of their own.
- The runner counts a run as passed only after its meter checks the frames, ticks and steps it reports
  ([SERIAL-RUN-METER-FALSE-PASS-77](../../bugs/SERIAL-RUN-METER-FALSE-PASS-77.md)). Its frame time is not measured.

### The automated playthrough and the debug tools

- `dbg printstats` and `dbg printinventory` print the whole character and the whole inventory, and mark and compare them
  across a save and its load; they cost nothing while not typed.
- `dbg goto waypoint` walks a saved route with the player's own movement: it counts a route as arrived only on its last
  stretch, keeps no goal of the old map after a map border, takes a fresh goal when it stalls going straight on, says why
  a local route search stopped, uses a switch named on the way, and plans drops to a point well below the floor. A
  stalled walk recovers along stretches earlier walks validated, a fight holds the walk, and swims and death reasons are
  reported ([waypoint paths](../../WAYPOINT_PATHS.md), [route recovery](../../ROUTE_RECOVERY.md)).
- Debug help is declared: `dbg smite`, `dbg autorest`, `dbg rest healed` and a walk that fights back and rests are
  debug commands, and a run that uses them is a path check and never a played run.
- `dbg menurows`, `dbg menu pick`, `dbg exitmenu`, `dbg newgame` and `dbg backtomainmenu` start a run from the title menu,
  and a macro reaches each of the catalogue's 17 videos. A failed run keeps short videos of its first stall and its final
  failure, and the Playtest page filters its list by kind of run.
- The finished runs of the automated playthrough are recorded in the tries ledger, and the macro pages are drawn again
  from it.

### The builder and the Toolkit

- The Toolkit's Map page shows Vvardenfell and Solstheim, made at build time from the player's own game files, with
  layers (land, water, roads, trees, buildings, lava, switches, doors, recorded runs, the bug register's entries and the
  route library) and a path editor. A path is saved as a waypoint file, retired and put back without deleting it, and
  checked for places and crossings; a failed walk is drawn on it, and a live walk is read from the serial line. The routes
  drawn there ship in the game image ([the Toolkit's Map](../../TOOLKIT_MAP.md)).
- A Toolkit page maps the levelled walkways of Vivec ([the Vivec atlas](../../VIVEC_MAP.md)). The Machine panel says what
  each job does, and the Dev Tracker shows where each fix was made and shipped.
- A build is faster and reuses more: the image stage uses the free cores and writes its partitions in one pass, the unit
  caches are keyed by the code their units run, the CHIM room records hold content only, and the map stage's key no longer
  changes after its first run. The first build after the second snapshot makes the CHIM and expansion stages again once.
- The builder's cache pruner and garbage collector only list, verify and report in this version: their apply, move and
  deletion are refused, and their reports authorise no deletion, by hand included
  ([CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77](../../bugs/CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77.md)).
- The Live Feed names the run a stall report or an end is for, so a late end of one run never marks the next
  ([Late writers](../../LIVE_FEED.md#late-writers)).
- The roadmap holds the first two-player goal, an offline Vivec Arena duel over a null-modem cable. It is a plan, not a
  feature of this version.

## Seen in play, and not yet

Nothing of the version has been seen in play. The changes are tested outside the game, and the release image goes through
the automatic start, map, journey and look book checks. These have not been seen in play on this version yet:

- a save, its load and the lists with their titles, and a save made by an earlier build loaded in this one;
- the title menu in its three styles and its credits;
- the script editor with an Amiga keyboard, and a script loaded from a drive other than the game's;
- starting the game from the hard disk image with every floppy drive empty;
- a waypoint walk over a drawn route, a walk across a map border, and a walk that rests and fights back;
- the main quest from its first step to its last in one game.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM, and both emulator presets are set to it. With less memory parts of the game run, but
that is below the requirement.

## In-game checklist for this release

The checklists of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release),
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md#in-game-checklist-for-this-snapshot),
[dev2](RELEASE-v0.0.77-dev2.md#in-game-checklist-for-this-snapshot),
[dev3](RELEASE-v0.0.77-dev3.md#in-game-checklist-for-this-snapshot),
[dev4](RELEASE-v0.0.77-dev4.md#in-game-checklist-for-this-snapshot),
[dev5](RELEASE-v0.0.77-dev5.md#in-game-checklist-for-this-snapshot) and
[dev6](RELEASE-v0.0.77-dev6.md#in-game-checklist-for-this-snapshot) stand. The first checks to make:

- Start the game from the hard disk image with the emulator preset and watch that it starts with the floppy drives empty.
- Select a spell, use a power, put a charged item in a chest, save, load: the spell is still selected, the power cannot
  be used again the same day, and the item keeps its charge. Open Save game and Load game and read each row.
- Open the title menu in each of its three styles, then Credits: both choices play or show.
- Open `dbg script`, move with the Shift and Ctrl arrows, press F1 for the key list, and load a script from DF0:.
- Type `dbg goto waypoint list`, walk one route, and watch that it stops only at its end.

## Known in this build

The Known lists of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build) and of the six snapshots stand, except for the
changes of this version that are to be tested. Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The local route search can still stop at its probe limit in places; its widest lattice is searched to its end
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md)).
- A walked route whose saved point lies under a deck is walked on the deck only through the walked copy that carries the
  measured deck heights ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md)).
- A main quest step walked with the waypoint segment can start an automatic debug fight when a walk fails with an
  attacker near, and the step does not declare it; a walk that fights back and rests is a debug walk too. Such a step is
  not a played step yet ([MSQ-WAYPOINT-SEGMENT-AUTO-FIGHT-UNDECLARED-77](../../bugs/MSQ-WAYPOINT-SEGMENT-AUTO-FIGHT-UNDECLARED-77.md)).
- Debug help that is on when a New Game starts is not yet carried into the new game's debug-use mark
  ([NEWGAME-EMPTIES-MARK-AIDS-ON-77](../../bugs/NEWGAME-EMPTIES-MARK-AIDS-ON-77.md)).
- Some windows on Seyda Neen's houses are not drawn from mid distance while the house is
  ([SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](../../bugs/SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md)).
- Floppy support is experimental: the checks of the disk tool and the editor's disk rules are tested on the host and not
  yet on the Amiga with real disk changes, and nothing in the game can stop a disk that Kickstart starts. The disk tool
  saves over no existing disk: `add`, `mkdir` and the `--force` of `create`, `clean` and `session` are refused, and a
  changed disk is made as a new one.
- Writing a save to another drive is held back, and a disk copied block by block is taken for the original.
- The serial debug link is a development tool, closed until it is switched on, with no authentication: keep the cable
  between your own machines. Its frame time is not measured, it has not been tried on a real Amiga's serial port, and
  the runner's passed results are not evidence of frame time or performance. It needs serial.device from your own
  Workbench, which the AmiWind boot image does not have.
- `bsdsocket.library` is not needed to play. The line `OpenLibrary("bsdsocket.library") failed, no networking
  available` at start is harmless; with an emulator's socket emulation or a TCP/IP stack switched on, the inherited
  network start-up is untested and can stop the game at boot
  ([NET-UDP-INIT-CRASH-32](../../bugs/NET-UDP-INIT-CRASH-32.md), [networking](../../NETWORKING.md)).
- The Hors presets load a test save that is a partial import; script locals and active effects of the original save are
  incomplete.
- The comparison of the save with the original's is not finished: the fields not kept yet are the next work.
- The Map page needs a build that made the game map, and its crossing check does not read the walking surface of a roof
  or a canton's top yet.
- The builder's cache pruner and garbage collector remove nothing, so old cache entries and expired run folders are
  listed and stay on disk.
- In Akulakhan's Chamber the floor in front of the Heart of Lorkhan stays open until it is seen holding in play
  ([HEART-CHAMBER-FLOOR-FALL-THROUGH-75](../../bugs/HEART-CHAMBER-FLOOR-FALL-THROUGH-75.md)).
- The fixes for the Heart taking the player's blow, for Dagoth Ur's fight and for the frames that grow longer while a
  window stays open outdoors are not yet seen in play
  ([HEART-TAKES-NO-BLOW-75](../../bugs/HEART-TAKES-NO-BLOW-75.md),
  [DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75](../../bugs/DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75.md),
  [VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- The frame rate may drop on the opening ship and at the docks on the Raspberry Pi 4B; the entry has not been checked
  since v0.0.73
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- The main quest is not yet played to its end in the honest automated run.
- The installed game takes about 3.5 GB (3,535,860,729 bytes of game data) on two hard disk partitions, a boot
  partition and a world partition. Fitting it on one partition below 2 GiB is the next work: where the space goes,
  the data that is stored twice and the data that could be packed smaller are being measured.
