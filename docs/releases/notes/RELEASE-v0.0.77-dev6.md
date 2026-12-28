# AmiWind v0.0.77-dev6 (in development)

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

Development snapshot, 28 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md); previous snapshot:
[v0.0.77-dev5](RELEASE-v0.0.77-dev5.md).

The sixth development snapshot of v0.0.77. The in-game script editor can be used with an Amiga keyboard and opens, saves
and runs scripts from any mounted drive, the disk tool makes floppy exchange disks whole or not at all, without boot
code, and saves over no existing disk in this snapshot, a game started from the hard disk image no longer looks for a
floppy, and the title menu's labels are centred on
its box. A serial debug link, off by default, can carry the console log and scripts to and from another machine (its
whole-log download is held back in this snapshot), the Toolkit's Map page can retire paths, check them and draw a live
walk, and two debug presets load a test character for the
automated runs. The save list refuses to save over a file it could not read. The floppy support, the serial link and the
drive saves are experimental.

- **The script editor:** Amiga keys for its moves and a key list on Help or F1; Load, Save and Save As browse any mounted
  drive, DF0: included; a name that is too long is refused and nothing loads or saves; a red experimental band while a
  floppy file is picked or open.
- **Saves on a drive the player names, and the Hors presets:** Load game reads a save from a typed path; two debug
  presets load a test character, `dbg aw hors super` and `dbg aw hors supergear`. Writing a save to another drive is held
  in this snapshot.
- **Floppy exchange disks:** a new disk or copy lands whole or not at all, a disk carries no boot code, and the disk
  tool checks a disk's contents and makes a clean copy. Saving over an existing disk is held back in this snapshot.
- **Starting from the hard disk image:** the image starts ahead of any floppy, and the emulator presets start with every
  floppy drive empty.
- **The serial debug link (experimental, off by default):** a development tool for the console log (a snapshot, or
  followed into a file), scripts and a live position line between two machines; the whole-log download is held back.
- **The Toolkit's Map page:** seven toolbar buttons, retiring and putting back a path, place and crossing checks, sea rocks
  and a live walk read from the serial line.
- **The title menu:** its labels are centred on the box, under the triangle.
- **Saves:** a save is refused while a file of the character cannot be read, and a damaged header no longer stops the saves
  after it.
- **Route walks (debug automation):** swims, death reasons and help entries; rest and a fight back before a way sets out.
  A run that uses them is a path check, never a played run.
- **The roadmap:** the first two-player goal, an offline Vivec Arena duel over a null-modem cable. It is a plan, not a
  feature of this snapshot.
- **The builder's cache pruner and garbage collector:** dry run, verify and report only in this snapshot; their apply,
  move and deletion are refused, and their reports authorise no deletion, by hand included.

Its emulator presets, `AmiWind-v0.0.77-dev6-FS-UAE.fs-uae` and `AmiWind-v0.0.77-dev6-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.77-dev5

Checked by the native and Python tests and not yet seen in play. Nothing in this snapshot is called fixed or working
until it has been seen in play.

### The in-game script editor

The editor opens from the debug console (`dbg script`); its page is the script editor section of
[FS-UAE development](../../FS-UAE-DEVELOPMENT.md).

- **Amiga keys.** An Amiga keyboard has no Home, End or Page keys, so the editor's line, page and document moves could not
  be reached on one. In the text, Shift-Left and Shift-Right go to the start and end of the line, Shift-Up and
  Shift-Down move a page, and Ctrl-Up and Ctrl-Down go to the start and end of the document; Ctrl-A and Ctrl-E also reach
  the ends of the line, as in the console. The name field of Load and Save As takes the same line moves, and Page Down
  from the name field goes to the list. Home, End, Page Up, Page Down, Ctrl-Home and Ctrl-End work as before where a
  keyboard sends them.
- **A key list.** The Help key or F1 lists every key of the editor in its window; a Help/F1 hint at the bottom right opens
  it with a click. Any key or click closes it and does nothing else, also while that key is held and repeats; a key held
  while the list closes stays inert until it is let go.
- **Any mounted drive.** Load, Save and Save As browse the game drive and any mounted AmigaDOS volume: a device or volume
  name with a colon lists its folders a page at a time, F3 goes up one folder, F5 reads the folder again after a disk
  change and F2 switches between the game folder and DF0:. `dbgscript run`, `loadfile` and `call` accept a
  `VOLUME:folder/file` path, and a script whose file or called macro changes between its parts stops with a failure
  instead of running other steps.
- **The browser keeps its row.** Shift, Ctrl or Alt pressed alone no longer clears the highlighted row, so Enter takes the
  row and not the name typed before it; Page Down on the last page goes to its last row and Page Up on the first page to
  its first.
- **A name that is too long.** A key that would take the name past 127 characters is refused, and Load and Save As then do
  nothing until the name is edited or a row is chosen again; before, a Save As could replace the open file's own path.
- **Disk changes.** A disk put in the drive during a save or a log export no longer has its own recovery files restored,
  removed or published as the first disk's: every write, move and delete after the scratch file goes through a binding to
  the volume it was written on, and a recovery file is removed only when it is proven the save's or the export's own. When
  a check fails nothing more is done on either disk, and the message names the disk to put back; the next save, load or
  export finishes the interrupted one.
- **The floppy band.** A red EXPERIMENTAL band stands over the editor while a file is picked or a floppy document is open,
  and a line asks to wait before ejecting while a floppy path is typed; the headless report carries both.

### Saves on a drive the player names, and the Hors presets

- **Load from a typed path.** In Load game, F opens a path field (`DF0:name`, `VOLUME:folder/name`); Enter asks first and
  then loads the file as a new local character. The other drive is only read.
- **Writing is held.** A copy written to another drive never replaces a file: it writes `aw-save.new` beside the name,
  reads it back and only then renames it, and every step after the file is made goes through the volume binding, so a disk
  changed during the write is never written to or cleaned. Writing stays held (`aw_save_disk_writes` 0): the save list
  offers no drive until this is checked on the Amiga with real disk changes. A disk copied block by block has the
  original's name and date and is taken for the same disk; that is not yet checked on the Amiga
  ([the save plan](../../SAVEGAME_PLAN.md)).
- **The Hors presets (debug commands).** `dbg aw hors super` loads a reviewed test save into a fresh profile at a recorded
  place in Balmora, Tyravel Manor: level 40, the stages after the main quest, faction ranks, the clock and the matched
  world changes. `dbg aw hors supergear`, in play, replaces the character's values, carried items, worn slots and spell
  lists in place and keeps the character, place, quests, clock and factions. Both mark debug use; the bare and `0` forms
  are unchanged ([the debug guide](../../DEBUG_OVERLAYS.md), [the console command list](../../AMIWIND_CONSOLE_COMMANDS.md)).
- **A partial importer.** `tools/import_ess.py` converts an original save into the game's save format partially: 67
  references of the reviewed test save stay unresolved, script locals and active effects are incomplete, and a save with
  masters beyond the three official ones is refused. It is a tool of the tree and not part of the game; the save plan says
  what it leaves out.

### Floppy exchange disks

Floppy support is experimental. The disk tool is `tools/adf_image.py`; the page is
[floppy exchange](../../FLOPPY_EXCHANGE.md).

- **Whole or not at all, and no save over an existing disk.** A new disk, a session copy and a clean copy are made whole
  or not at all and only where nothing is: a create without `--force` never replaces a disk that arrives while it is
  made, and a new file counts as made only once its name, read again, holds every byte written. Saving over an existing
  disk is held back in this snapshot: `add` and `mkdir`, the `--force` of `create`, `clean` and `session`, and in
  Python a save over an image's own file or over any other file, are refused before anything is written, exit 1, and
  the disk keeps every byte. A review found the replace of an opened disk unsafe: after an I/O error at one of its
  steps it could leave the changed disk, or no file, under the disk's name while it said the file was left as it was.
  It comes back once that is fixed. Reading, `check`, `contents` and a new disk where nothing is still work; to change
  a disk, make a new one from a folder.
- **What a failed write leaves.** A file that was ever under a name another program uses may hold that program's bytes
  after a failure, so it is kept and named and never removed; only a write's own temporary names and its empty
  placeholders are taken off. The error names each kept file and the command line lists them with exit 1.
- **No boot code.** An exchange disk holds data only: the disk tool makes every disk with an empty boot block, refuses to
  read a disk that holds boot code (exit 3), and `check` reports it. A session copy that comes back with boot code is
  caught. The page says that nothing in the game can stop a disk that Kickstart starts.
- **The content check.** `contents` judges every file and folder of a disk against what the game reads and writes (saves
  in a character's save folder or `saves/files`, scripts, the editor's copies, the exports, segment logs and the game's
  folders) and reports everything else as unexpected, exit 4. `clean` copies only what passes onto a new disk without boot
  code and names what it leaves out; `--keep-unexpected` carries the unexpected entries across, but a name this tool does
  not write is skipped even then (exit 1), and a disk with a link on it is refused as damaged.
- **Safer host names.** A pull or extract stays inside its folder and writes no name the host cannot take; `--force` never
  writes over the image being read or a linked file; a check finds more of what the reader refuses; a write to an image
  that is not consistent is refused; an explicit `--date` is written as UTC; the boot block names the root of an HD disk.
- **The tests' limit.** The checks do not lock an image against a program that changes it at the same moment: close the
  emulator before changing its copy.

### Starting from the hard disk image

The image's boot partition is written with a boot priority above the floppy drive's, and the image step reads the
partition table back and refuses a drive whose boot partition is not marked bootable. Every emulator configuration the
tools write gives the boot disk that priority: the FS-UAE presets, launcher and sessions, the WinUAE configuration and the
Raspberry Pi stick, which also start with every floppy drive empty, so nothing is put into DF0: at the start. An exchange
disk can still be inserted during play.

### The serial debug link (experimental)

A development tool, described on [its page](../../EXPERIMENTAL-SERIAL.md), off by default.

- **How it is switched on.** It is compiled into a debug image only (`--engine-experiment serialdebug`); a default
  build is the same bytes as before. In a debug image it stays closed until the level `aw_serial_debug` is set above 0
  in the console or a configuration file, or the `-awserial` start option sets level 2, and it can be switched on and
  off while the game runs. The level is 0 closed, 1 read only, 2 also runs, 3 also captures suppressed console
  messages, and is not kept in the configuration file.
- **Where it works.** Only in normal single-player play. An arena fight, a dedicated server, a demo and the remote console
  close it, and a multiplayer game closes it for the rest of the run.
- **What it carries.** A framed, checksummed request wire over the Amiga's serial device: a 16 KiB console ring with
  lost-line detection, the guest's named logs sent in checksummed pieces, scripts staged, read back and run through the
  script reader's checks, and a client tool (`tools/aw_serial.py`: the state, a log snapshot, the console followed into
  a file, commands, batches and scripts) and a runner (`tools/aw_serial_run.py`) on the other machine. The client's
  download of a whole log to a file is held back in this snapshot: the command is refused before the port is opened.
  The hold is the client's: at any open level, read only included, the game still serves its named logs to whatever
  client is on the link, and level 0 refuses them.
  The runner believes only numbers the guest can write; a run the link started is cancelled when its reply cannot be
  written and on every close. In this snapshot the runner judges each frame-interval reading on its own, not against
  the reading before it, so a contradictory pair of readings, or a meter that drops out of one reply and comes back,
  can still pass: its passed results are not evidence of frame time or performance.
- **Cost.** Without the switch the executable is the same bytes as before; compiled in it is 8,168 bytes resident, and
  while it is open (level 1 to 3) 26,650 bytes are allocated. Frame time is not measured yet
  ([debug cost](../../performance/DEBUG_COST.md)).

### The Toolkit's Map page

The page is described in [the Toolkit map](../../TOOLKIT_MAP.md).

- **Toolbar.** The tools and the place names are seven buttons in two groups (Look, Draw, Assisted, Comment, Mark, and the
  place names beside the markers or on hover); pointing at a button says what it does without choosing it.
- **Retire and put back.** In Look, a click within 8 pixels of a drawn line picks the path; Retire asks first, with the
  reason, and moves the file, byte for byte, into a retired folder without deleting it; Put back moves it home. A route
  retired on the Map is left out of the walk batch and named there.
- **Checks.** A click far from the path's last point asks first, and a stray end is said when a path is saved; a route whose
  start and end are one place is saved as a loop with a warning; a place picked from the suggestions is kept with the path;
  the place check knows landmarks, regions and islands; the crossing check tests only the objects near each leg, and a
  sea rock is judged at each place of a leg by its own height. A save sends the path as it was at OK, and a changed From
  or To stays not saved.
- **Walk marks.** A failed walk shows the part it covered in a lighter green; a panel toggle and ground pieces as faint
  tints.
- **Live walk.** The page reads a position file written by the serial client and draws up to 512 recent exterior points
  with the heading, drops every sample more than five seconds from the page's clock, keeps to the session and build of
  its first sample, and stops with a word when the file mixes sessions or goes back.

### The title menu

With the scroll bar drawn, each label of the title menu was centred in the rows' own width, which is 12 columns narrower
than the box, so the labels stood 6 native columns left of the box's centre. Each label is now centred in the inside of
the box's frame, on the box's centre whether the bar is drawn or not; the box, the lit row, the pointer and the bar are
where they were. The pause menu is unchanged ([MENU-TEXT-LEFT-OF-TRIANGLE-77](../../bugs/MENU-TEXT-LEFT-OF-TRIANGLE-77.md)).

### Saves

- **A save over an unreadable file is refused.** After a load whose look over the character's saves could not read one of
  them, the next save reads them again; when one still cannot be read, the save is refused before anything is opened for
  writing, so a save cannot be numbered below a file that was not read.
- **Numbers from whole files only.** A number is taken from a file that could not be read whole only once its bytes check
  as the decode checks them (format, length, checksum, character and place); a damaged number no longer makes every
  later save refused or written at the last number.
- **Slots not read or damaged.** A slot whose head could not be read when the list opened is shown as could not be read
  and asked about before it is written; a load question names the save that loads and says why when an older generation
  loads; a head's values are bounded before anything is drawn ([the save plan](../../SAVEGAME_PLAN.md)).

### Route walks (debug automation)

These are debug commands for the automated runs; a run that uses them is a path check and never a played run.

- **Swims.** A walk swims to a point on open water and keeps a detour to the leg's corridor; swims are judged at the feet
  and the middle.
- **Death reasons.** A failed walk names why: what killed the player, his last hurt and the god-mode fault, or that the
  walk never began; the record is made of whole items and each walk has its own done line.
- **Rest and a fight back before a way sets out.** A run typed while a fight is on fights back first, a pending rest is
  waited for, his own Levitate and a door are asked first, and a bed's rest window is an outcome of its own.
- **Reports.** A route retired on the Map gets no session in the batch, and the session report names no internal tool path
  ([waypoint paths](../../WAYPOINT_PATHS.md)).

### Other changes

- **The Live Feed.** A session's status has one end per run, and a stall report or an end names the run it is for: the
  harness that started a run ends it, and any other end (the gallery's second finish, an end from outside) gives the
  run's id and start time. A stall report or an end by the session alone is refused and changes nothing, so a late end
  of one run never marks the next run of the same session, and an ended run is never shown running again. Each start
  has an id of its own beside its run id and start time, and a start that is refused or not written binds its writer to
  no run. Every writer of a session's status takes its lock or writes nothing. Not every write is bound to a run yet: a
  step, result, place or picture given by the session alone is not told apart from the new run's own, and a late one
  can set a stalled run running again. A tile whose session stopped without ending its run stays as it is until the
  session is started again ([Late writers](../../LIVE_FEED.md#late-writers)).
- **The roadmap.** The first two-player goal is an offline Vivec Arena duel over a null-modem cable, sharing the serial
  code with the debug link; the Extras menu would offer Host Duel and Join Duel, with arena-only commands to connect,
  disconnect and read a combat log. It is a plan of [the roadmap](../../ROADMAP.md), not a feature of this snapshot.
- **The builder's cache pruner and garbage collector: dry run, verify and report only.** In this snapshot
  `tools/cache_prune.py` and `tools/build_gc.py` only list, verify and report. The pruner's apply (`--apply`, with or
  without `--move-to`) and the collector's deletion (`plan --delete`, with or without `--item` or `--items-file`) are
  refused before anything is read or changed, exit 2, and so is a call of either from another tool. A review found both
  unsafe: a path was removed by its path after its last look, so what came to that path in the meantime could be removed
  in its place, and a move could replace a file already at its target. They come back once they remove or move only what
  was checked. Their plans and lists are reports of one moment and authorise no deletion, by hand included: a path they
  name can hold a new run by the time it is read ([the build cache](../../BUILD_CACHE.md),
  [CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77](../../bugs/CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release) and the checklists of
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md#in-game-checklist-for-this-snapshot),
[v0.0.77-dev4](RELEASE-v0.0.77-dev4.md#in-game-checklist-for-this-snapshot) and
[v0.0.77-dev5](RELEASE-v0.0.77-dev5.md#in-game-checklist-for-this-snapshot) stand. Also:

- **The title menu.** Open the title menu in each style and watch that its labels stand on the middle of the box, under
  the triangle of the title art, with the scroll bar drawn.
- **Start from the hard disk image.** Start the game from the image with the emulator preset of this snapshot and watch
  that it starts from the hard disk with the floppy drives empty.
- **The script editor.** Open `dbg script`; move with Shift-Left, Shift-Right, Shift-Up, Shift-Down, Ctrl-Up and Ctrl-Down;
  press Help or F1 for the key list and any key to close it. In Load, press F2 for DF0: and F3 for the folder above, and
  load and run a script from a drive other than the game's.
- **A name that is too long.** Type a name past 127 characters in Save As and watch that Enter saves nothing.
- **A save from a typed path.** In Load game press F, type a path on a drive and watch that the game asks before it loads
  the save as a new character.
- **The Hors presets.** Type `dbg aw hors super` and then `dbg aw hors supergear` and watch the character, place and items
  of the test save; both mark debug use.
- **An exchange disk.** Make a disk with `tools/adf_image.py`, put it in DF0:, let the game write a script or a log to it
  and run `check` and `contents` on it afterwards.
- **A refused save.** Make one file of a character's saves unreadable, load, save to another slot and watch that the save
  is refused and says why.
- **The Map page.** Pick a drawn path, retire it, put it back; click far from a path's last point and watch the question.

## Known in this build

The Known list of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build),
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#known-in-this-build),
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md#known-in-this-build),
[v0.0.77-dev4](RELEASE-v0.0.77-dev4.md#known-in-this-build) and
[v0.0.77-dev5](RELEASE-v0.0.77-dev5.md#known-in-this-build) stands, except for the changes of this snapshot to test.
Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The local route search can still stop at its probe limit in places; its widest lattice is searched to its end
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md)).
- A walked route whose saved point lies under a deck is walked on the deck only through the walked copy that carries the
  measured deck heights ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md)).
- A main quest step walked with the waypoint segment can start an automatic debug fight when a walk fails with an
  attacker near, and the step does not declare it; a walk that fights back and rests is a debug walk too. Such a step
  is not a played step yet.
- Debug help that is on when a New Game starts is not yet carried into the new game's debug-use mark.
- Some windows on Seyda Neen's houses are not drawn from mid distance while the house is
  ([SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](../../bugs/SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md)).
- Floppy support is experimental: the checks of the disk tool and the editor's disk rules are tested on the host and not
  yet on the Amiga with real disk changes, and nothing in the game can stop a disk that Kickstart starts.
- The disk tool saves over no existing disk in this snapshot: `add`, `mkdir` and the `--force` of `create`, `clean` and
  `session` are refused; a changed disk is made as a new one ([floppy exchange](../../FLOPPY_EXCHANGE.md)).
- Writing a save to another drive is held in this snapshot, and a disk copied block by block is taken for the original.
- The serial debug link is a development tool, off by default and compiled out of a default build; its frame time is not
  measured.
- The Hors presets load a test save that is a partial import; script locals and active effects of the original save are
  incomplete.
- The main quest is not yet played to its end in the honest automated run.
- The builder's cache pruner and garbage collector remove nothing in this snapshot: their apply, move and deletion are
  refused, so old cache entries and expired run folders are listed and stay on disk. The lists authorise no deletion
  by hand: a path on an older list can hold a new run, which such a deletion would remove
  ([CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77](../../bugs/CACHE-PRUNE-LIST-DROPS-NAMED-WRITER-77.md)).
- The changes of this snapshot are not seen in play yet.
