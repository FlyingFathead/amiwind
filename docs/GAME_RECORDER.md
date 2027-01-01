# Gameplay recorder

_Last updated with AmiWind v0.0.79-dev1 (1 January 2027)._

<!-- contents start -->
## Contents

- [How to use it](#how-to-use-it)
  - [The keys](#the-keys)
- [What a recording holds](#what-a-recording-holds)
- [Reading a recording](#reading-a-recording)
- [How a playback retraces the session](#how-a-playback-retraces-the-session)
- [Macros: record, save, repeat](#macros-record-save-repeat)
  - [Recording one](#recording-one)
  - [The macro file](#the-macro-file)
  - [Running and repeating one](#running-and-repeating-one)
  - [A long recording in parts](#a-long-recording-in-parts)
  - [Into the library](#into-the-library)
  - [A session example](#a-session-example)
- [Budget](#budget)
  - [Budget of the macros](#budget-of-the-macros)
- [Checked in game](#checked-in-game)
- [Not yet covered](#not-yet-covered)
- [Recordings as benchmarks](#recordings-as-benchmarks)
- [Gameplay journeys](#gameplay-journeys)
  - [Playing a journey by hand](#playing-a-journey-by-hand)
  - [What it costs](#what-it-costs)
- [Gameplay smoke tests](#gameplay-smoke-tests)
- [Workflow](#workflow)

<!-- contents end -->

The recorder records and replays a session on the emulator (since v0.0.61-dev3; register: GAME-RECORDER-MISSING-61).
Replay on the Raspberry Pi 4B and the gameplay smoke set are not built yet
([Not yet covered](#not-yet-covered)); the mouse is recorded, so a session that clicks in a window replays; benchmark segments are marked with the mark key (F3) and measured by each playback
([Recordings as benchmarks](#recordings-as-benchmarks)). Since v0.0.73 a recording can be kept as a macro: a script of the
macro library, with the console commands typed during it, run by its name and repeated a number of times or until a
target ([Macros: record, save, repeat](#macros-record-save-repeat); register: GAME-RECORDER-61). The automated tests
that are run, and how far each has been played, are kept in the [macro library](MACROS.md), not on this page.

A recorder for testing. It records what the player does in a session, keeps a save of the character and the world at
the start, and plays the session back in another game instance, so a route played once can be repeated exactly: to
reproduce a problem, to test the game's logic, and to measure frame times in the same places on every build.

## How to use it

- `dbg recorder` in the console arms the recorder. The version line at the top of the screen then reads
  `AmiWind v<version> - F7: record` (the recorder's key, [The keys](#the-keys)). Nothing is recorded yet.
  `dbg recorder off` disarms it. The line and the recorder's messages are left out while the Duel page of
  Extras > Vivec Arena shows its full-screen picture, and are back on every other page; the recorder itself works on
  unchanged.
- **F7** starts a recording. The game takes a save of the character and the world as they are, loads that save at
  once (a short load), and records from the first frame in play after it. While recording, the version line reads
  `AmiWind v<version> (RECORDING)`. The key is the recorder's only after `dbg recorder`; in normal play F7 does
  nothing else in the game.
- **F7** again stops it, also with a window open (the dialogue, the inventory, the menu or the console): while the
  recorder is armed or running, F7 belongs to it everywhere and never reaches the window, so nothing is typed into the
  dialogue's search field (register: GAME-RECORDER-HOTKEY-DIALOGUE-61). A
  recording starts only in play: with a window open, F7 says to close it first. The file is written once, at the
  stop, and the screen names it, for example `Saved recordings/001.awr` (the next free number in the `recordings`
  folder of the game folder).
- **F3** while recording marks a benchmark segment: the first press begins it at the frame being recorded, the
  next ends it there, and the stop ends one still open (`dbg recorder mark` does the same from the console). At most
  16 a recording, one after another. F3 is the recorder's only while a recording runs, in every window, and is
  not recorded itself. A macro's recording keeps none yet: F3 says so ([Recordings as
  benchmarks](#recordings-as-benchmarks)).
- `dbg recorder play 001` (or `play 001.awr`, or `play last` for the one saved last since the game started, as a
  script that records and replays names it) loads the recording's save and plays the session back. While it plays,
  the version line reads `AmiWind v<version> (PLAYBACK)`, the keyboard is taken by the playback (F7 stops it), and
  the console prints a line for every checkpoint. At the end one line sums it up:
  `RECORDER RESULT match 7/7 checkpoints, ...` or `RECORDER RESULT diverged at checkpoint 3 (0:15, in <place>) ...`,
  and the screen shows the same for 30 seconds.
- `dbg recorder start`, `dbg recorder stop` and `dbg recorder status` do the same from the console (for scripted test
  sessions). `dbg recorder status` names the two keys in use.

### The keys

The recorder has two keys of its own, each a setting saved with the game's other settings (`config.cfg`, as the key
bindings are):

| Setting | Default | What it does |
| --- | --- | --- |
| `aw_recorder_key` | `F7` | starts and stops a recording, stops a playback and a macro's run or repeat, in every window |
| `aw_recorder_mark_key` | `F3` | while a recording runs: a benchmark segment begins or ends |

Each takes a key name as `bind` does (`aw_recorder_key F9` moves the recorder to F9, and F7 is the game's again). A key
that types a character, Enter, Tab, Escape, Backspace and the modifiers Shift, Ctrl and Alt are refused: the console
says so once and the default stays in use. Every text of the recorder (the version line, its messages, its help) names
the key the setting holds.

No modifier is part of either key. Until v0.0.77-dev4 the keys were Ctrl+R and Ctrl+B: the Ctrl press reached the
game, where Ctrl is the sneak key and sneak toggles, so each start or stop also switched sneaking on or off (register:
RECORDER-CTRL-R-TOGGLES-SNEAK-77). Alt was not taken instead, because on the Amiga's keymaps Alt with a letter types a
character of its own, which a text field could then no longer receive while the recorder is armed. A plain function
key types no character in any text field, and F3 and F7 have no other use in the game, its key bindings or its
documents (F1 opens the help in some windows, F2 is the gym and the editor's drive switch, F4 the key setup, F5 and F9
quicksave and quickload, F6 and F8 the music, F10 the console).

In the emulators' default setups neither key has a host action of its own, read from their sources and settings:

- FS-UAE (5.x) maps F7 and F3 straight to the Amiga's F7 and F3.
- WinUAE: F7 is the Amiga's F7; F3 is the Amiga's F3, and changes floppy 2 only with WinUAE's own special key held.
- Amiberry 8.5 (on the Raspberry Pi image, with no settings file of its own there): F7 is the Amiga's F7 (PCMCIA only
  with the special key held) and F3 the Amiga's F3 (a floppy only with the special key held); its hotkeys by default
  are the menu on F12 and Action Replay on Pause, with quit, full screen and screenshot unset.

A player's own emulator settings can bind either key to something of the emulator's; then the setting moves the
recorder to another key.

## What a recording holds

One file (`.awr`) holds everything needed to repeat the session:

- the starting save: the character and its attributes, the inventory, the world change list, the journal, the time of
  day, and the random seed the game's rolls start from;
- every frame of the session, keyed to the game's frame number, never to the clock: the frame's length, the move
  (forward, side, up) and the view angles the game sent, every key pressed or released (movement, E, attack, menus,
  console typing), every move of the mouse in its order among those keys (since v0.0.76: the pointer of the windows,
  the inventory, the dialogue, a message box, moves by it as it did; a recording with a move is read as damaged by
  an older engine) and the command lines of the remote test channel;
- checkpoints every 5 seconds of game time: the frame, the player's position, health, the place and a hash of the world
  change list;
- the benchmark segments marked with the mark key (F3), when there are any: each one's first frame and the frame it ends at, in
  a block after the checkpoints. A recording without segments is the same file as before; one with segments is read
  as damaged by an engine older than v0.0.76.

Only what the player does is recorded. The game works out everything else again during playback, which is what makes
it a test of a build. This differs from the engine's demo recording (`record` / `playdemo`), which stores what the
server sent to the client: an exact replay to watch, not a run of the game's logic again.

## Reading a recording

`tools/awr_read.py` lists what was played in a recording: which keys, which commands, which way the player looked, and
where he was (since v0.0.78; register: GAME-RECORDER-61). It needs only Python, reads the file and changes nothing:

```
python3 tools/awr_read.py recordings/001.awr
```

It reads both kinds: a plain recording and a macro's (the `.awr` beside its script). This is the sample of the macro
library, `tests/macros/mechanics/tooling/recorded_sample.awr`:

```
recording   recorded_sample.awr: a macro's recording (AWR2, as text, 950 bytes)
build       v0.0.73
seed        12345
save        0 bytes, profile 0, sequence 0
start       map seyda, exterior, base, cell -2,-9, region Bitter Coast Region, local 1024 -2048 96, global -11264 -71680 384, facing 270, tilt 0
length      0.250 s, 5 frames, 2 checkpoints

   seconds   frame  what
     0.000       0  checkpoint 1 of 2: Seyda Neen, at 1024.0 -2048.0 96.0, health 100, magicka 50, fatigue 200, bounty 0, 3 items carried, world changes 00001234
                      attributes: Strength 40, Intelligence 41, Willpower 42, Agility 43, Speed 44, Endurance 45,
                        Personality 46, Luck 47
                      skills: Block 5, Armorer 6, Medium Armor 7, Heavy Armor 8, Blunt Weapon 9, Long Blade 10, Axe
                        11, Spear 12, Athletics 13, Enchant 14, Destruction 15, Alteration 16, Illusion 17,
                        Conjuration 18, Mysticism 19, Restoration 20, Alchemy 21, Unarmored 22, Security 23, Sneak 24,
                        Acrobatics 25, Light Armor 26, Short Blade 27, Marksman 28, Mercantile 29, Speechcraft 30,
                        Hand-to-hand 31
     0.000       0  view: facing 180.0, tilt 0.0
     0.050       1  w down
     0.050       1  moves forward
     0.150       3  command: echo recorded sample
     0.150       3  w up, held 0.10 s
     0.150       3  stops
     0.250       5  checkpoint 2 of 2: Seyda Neen, at 1034.0 -2048.0 96.0, health 100, magicka 50, fatigue 200, bounty 0, 3 items carried, world changes 00001234

read whole
```

The head names the build, the random seed, the starting save, the start and the length. A plain recording keeps no map
name, so its start is the place and the position of its first checkpoint. (The sample is built by a test, whose frames
look another way than its start place says; a recording from play begins with the view it started with.) Then every line is one event, with its time
from the start in seconds and the number of its frame:

- **a key or mouse button** pressed (`down`) or released (`up`), by the name `bind` uses. A key held down repeats; the
  repeats are counted on the line of its release, with how long it was held.
- **`command:`** a console command of a macro, or a command line of the remote test channel in a plain recording. What
  was typed into the console of a plain recording is in it as keys.
- **`view:`** a turn of the view, from and to. `facing` is the compass heading the debug HUD shows (0 north, 90 east),
  `tilt` is above 0 looking down. One turn is one line: it ends when the view has rested for a quarter of a second, or
  after 45 degrees, where the next line goes on. The mouse's moves that came with it are summed on the same line.
- **`mouse:`** the mouse moved while the view stood still, as in a window: summed until it rests or a key is pressed.
- **`moves`** and **`stops`**: the direction the player walks in changed.
- **`segment`**: a benchmark segment begins or ends ([Recordings as benchmarks](#recordings-as-benchmarks)).
- **`checkpoint`**: the place, the position on its map, the health and the hash of the world change list. A macro's
  checkpoint also holds magicka, fatigue, the bounty, the number of carried items, the attributes and the skills: all of
  them on the first checkpoint shown, afterwards those that changed.

| Option | What it does |
| --- | --- |
| `--from S`, `--to S` | only the events between two times, in seconds |
| `--keys` | only the keys and mouse buttons |
| `--commands` | only the commands (with `--keys`: both) |
| `--json` | the same as one JSON document, every checkpoint with all its fields |

A file that was cut short is listed up to the cut, and the last line says `CUT SHORT` and where. Bytes that do not fit the
format end the reading, and the last line says `DAMAGED`, at which byte and why; nothing is guessed. The exit code is 0
for a recording read whole, 1 for a damaged or cut one, and 2 for a file that is no recording.

## How a playback retraces the session

The recording starts from a fresh load of its own save, and so does the playback: both begin in the same state, at
the same first frame in play. Every random stream the game's logic draws from follows the recorded seed
(register: GAME-RECORDER-FIGHT-SEED-61):

- at that first frame the fights' dice, the script language's Random and the levelled container rolls are set from
  it. A fight that was on when the recording started (or began again in the load of the starting save) rolls the same
  dice in the recording and in its playback, and a fight that begins later takes its seed from the recording's own
  count of fights, not from how many fights the replaying game has seen;
- the general generator (monster moves, spells, persuasion, rests, harvest rolls, effects) is set again at the start
  of every frame from the seed and the frame's number, so a roll drawn on one frame in one run and not in the other
  cannot shift the rolls of the frames after it;
- the game no longer draws a roll per wall-clock frame while the recorder runs;
- since v0.0.67 each boot starts the game's random numbers from the machine's clock
  ([Resting: the roll](RESTING.md#the-roll)); a recording does not depend on it: the generator is set every frame as
  above, and a load inside the recording (a New Game) starts the script language's Random from the recording's seed,
  not the boot's. When the recorder stops, the boot's start comes back.

Each played frame uses the recorded length instead
of the measured one, so a slow machine and a fast one run the same frames. The actors' animation follows the same
lengths: while the recorder records or plays, the clock that times their idles, turns and forced groups (an attack, a
cast) is the game time of the frames kept or played, not the wall clock, and their animation choices start afresh
at the first frame, after the seed (register: GAME-RECORDER-WORLD-CLOCK-73; before, a playback's animation ran by the
wall clock). The recorded keys go through the game's
own key handling as if typed, and the recorded move and view replace the live ones. Autosaves are off while
recording and playing back (a save changes the world change list's tables, and nothing is written during play).
After a playback the game is the recording's character, with the character folder it had where it was
recorded: a save then goes into that folder, which is made when this machine does not have it (a recording
made on another machine; since v0.0.76, before which such a save was not written and nothing said so).

Matching checkpoints mean the route was retraced. The first mismatch is reported with its number, time and place: on
the same build it is a hole in the determinism to fix; on a new build it is a finding (a bug, or a real change of
behaviour).

## Macros: record, save, repeat

A macro is a recording kept as a script of the macro library ([tests/macros/README.md](../tests/macros/README.md)):
plain text whose steps replay the recorded play in stretches, with the console commands typed during it between them,
each where it was typed. It runs by its name like every other script (`dbg script run NAME`), and it can be repeated
a number of times or until a target, from its save or from where the player stands (register: GAME-RECORDER-61).

### Recording one

- `dbg recorder macro [TYPE/]NAME [feature KEY] [what TEXT]` arms a macro. TYPE is a folder of the library (`gym`,
  `mechanics`, `sweep`, `quests`, `routes`, `regression`, `smoke`; a name without one goes to `routes/`); `feature`
  names the row of the game's feature list it tests and `what` says what it does in one line (without it the game
  writes one from the place, the commands and the time). The version line reads
  `AmiWind v<version> - F7: record macro NAME`.
- **F7** starts it as every recording starts (a save of the character and the world, loaded at once). The console
  may be opened while it records: while it is open the world holds (nothing moves, nobody thinks) and those frames are
  left out of the recording, and each command entered there becomes a step of the macro at its frame. A line with
  several commands (`;` between them) becomes one step each. `dbg recorder lines off`, typed before F7, keeps the
  commands out of the macro: they still run, and the macro replays the play alone. `lines on` is the default, and New
  Game puts it back.
- **F7** again (or `dbg recorder stop`) writes two files in `awdbg/` of the game folder: `TYPE/NAME.awr`, the
  recording (the save, the frames, the start place and the checkpoints; text: a line `AWR2 BYTES`, then the bytes in
  base64, so the library keeps it with the scripts), and `TYPE/NAME.awdbg`, the macro. The console line names both
  and counts the frames, the game time, the commands kept and the console frames left out.
- A macro's part holds at most 40 minutes of game time and 150 console commands. A full part no longer stops the
  recording (since v0.0.77): the part is saved and the recording goes on in the next one by itself
  ([A long recording in parts](#a-long-recording-in-parts)).

### The macro file

The game writes the header: `what`, `feature` when given, `kind: recorded`, `recording:` (the `.awr` beside it),
`level: B`, `shortcuts: none`, `start: in-play`, the start place as the debug HUD shows it (`map`, interior or
exterior, base game, Tribunal or Bloodmoon, the cell and the region, the local and the global position, facing and
tilt; the region, then the cell, is left out of a line that would be too long), `expect: in-play`, the budget (the
recorded game time times 1.5, plus two minutes), and `last-pass: unrecorded`. A comment names the build that recorded
it. Then its steps, as in the library's sample written by the recorder's own code
([recorded_sample.awdbg](../tests/macros/mechanics/tooling/recorded_sample.awdbg)):

```
dbg recorder begin mechanics/tooling/recorded_sample
waitfor line Recorder: mechanics/tooling/recorded_sample begins timeout 300
dbg recorder frames mechanics/tooling/recorded_sample 0 3
waitfor line Recorder: mechanics/tooling/recorded_sample frames 0-3 done timeout 61
echo recorded sample
dbg recorder frames mechanics/tooling/recorded_sample 3 5
waitfor line Recorder: mechanics/tooling/recorded_sample frames 3-5 done timeout 61
dbg recorder end mechanics/tooling/recorded_sample
waitfor line Recorder: mechanics/tooling/recorded_sample end: match timeout 60
```

- `dbg recorder begin NAME` reads the recording and loads its save (in a repeat with `here`, it takes the player as
  he stands instead), then holds the world for the steps that follow.
- `dbg recorder frames NAME A B` plays frames A to B of the recording through the playback above (the same frame
  lengths, keys, moves and random rolls) and compares the checkpoints in them; the wait after it allows three times
  the stretch's game time plus a minute.
- Each console command runs where it was typed, with the world held, as the open console held it while recording.
- `dbg recorder end NAME` compares the last checkpoints and prints the run's result line.

A command that cannot be a step is kept as a comment, `# left out (why): ...`: one with `|` or `>>`, one whose first
word is a word of the step language (`sleep`, `waitfor`, ...), and a script or batch started inside the macro (one
runs at a time). The file can be edited like any script: commands added or taken out between the stretches; the
library's checker holds the stretches, their waits and the place rows to what the game wrote.

### Running and repeating one

- `dbg script run TYPE/NAME` runs it once, from its save, and ends with one `RECORDER RESULT` line:
  `RECORDER RESULT match 7/7 checkpoints, 1830 frames, macro NAME`, or the first difference (below).
- A recorded macro is a script file like any other, so a script chains recorded segments with `call TYPE/NAME`
  ([FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md), Scripts): the segments run one after the other, each step of
  one waiting for its own replay line, and a segment whose end does not match stops the script there, so the next
  segment never starts (tests/aga_exec_test.c chains the macro library's recorded sample this way).
- `dbg recorder repeat TYPE/NAME [N | until CONDITION] [here] [max N]` runs it again and again:
  - `N` passes (1 to 1000; one without a count);
  - `until CONDITION`: until the condition holds, looked at on every frame of a pass, at most `max N` passes (100
    unless given). The conditions are those of the scripts' `waitfor`: `skill NAME OP N` and `attribute NAME OP N`
    (the stats window's names, `until skill athletics >= 30`, `until attribute speed > 45`), the bars, the bounty, a
    carried item's count, a quest's stage, `line TEXT` (a console line printed during a pass). A target that holds
    already, or a name the stats window does not have, is refused before the first pass;
  - each pass starts from the recording's save by default; with `here` it starts from the character and the place as
    they are and keeps what each pass gained (the stats gym). A `here` pass starts only within 32 units of the
    macro's start place on its map; from farther away the game first takes the player there, says so, and refuses the
    pass when he has not arrived within 150 frames;
  - the field-by-field compare at each checkpoint: the position (within 0.5 units from the save; with `here`, how far
    the player moved since the pass started, within 8 units of the recorded move), the place, health, magicka and
    fatigue (within 0.01; with `here`, their change within 5), the 8 attributes and 27 skills (equal; with `here`, a
    gain is kept and only a loss below the pass's start differs), the count of carried items and the bounty (equal;
    with `here`, their change), and, from the save only, the world change list. The first difference stops the
    repeat and names the field, the pass and the checkpoint:
    `RECORDER RESULT pass 2/5 differs at checkpoint 4/7 (1:31, frame 914, in Balmora): place Balmora, recorded Seyda Neen; macro NAME`;
  - one `RECORDER RESULT` line a pass and one at the end:
    `RECORDER RESULT repeat NAME: 3 of 3 passes match`, `... target reached after pass 4 (4 of 4 passes match): Athletics 31`,
    `... no target after 100 passes (100 match): Athletics 30`, or `... stopped by F7 at pass 2 of 3 (1 passes matched)`;
  - the version line shows the pass: `AmiWind v<version> (PLAYBACK, pass 2/3)`. F7 or `dbg recorder stop` ends
    it.
  - a repeat runs one part of a long recording alone: its last step, the one that names the next part, is passed over
    with a console line.

### A long recording in parts

A macro's part is full at its 150th console command, at 40 minutes of game time, when its script would come near the
64 KiB a script file holds, or when its recording as text comes within 128 KiB of the 1 MB the macro library takes
for one recording (about 680,000 bytes of save, frames and checkpoints; register: RECORDER-150-COMMAND-PARTS-77;
before v0.0.77 the recording stopped there, and a walk from Balmora to Pelagiad with its commands filled one in about
nine and a half minutes, so the next part had to be started by hand). Since v0.0.77 the recording goes on by itself:

- at the next frame in play (the console and every window closed; until then the full part keeps what comes, and the
  screen says so once) the part is saved, as a stop saves it, and the recording goes on in the next part from a save
  of the game as it is then, loaded at once as at any start. The parts are `NAME`, `NAME-002`, `NAME-003`, ... up to
  `NAME-999` (a name whose parts would pass 57 characters ends with its first part). Each part is a macro of its own,
  with its save, its frames, its checkpoints and its start place, so each can also be run or repeated alone;
- the console prints one line a part, for example
  `Recorder: part 1 of the recording routes/walk saved as routes/walk; the recording goes on in routes/walk-002.`,
  then `Recorder: part 2 of the recording routes/walk records as routes/walk-002.` at its first frame. The version
  line reads `AmiWind v<version> (RECORDING, part 2)`. While the next part's save loads (a frame or two), no key but
  F7 reaches the game, the keys held are let go, and the remote console's command files wait, so nothing is done that
  the part would not keep;
- F7 or `dbg recorder stop` ends the recording in the part it is in. Stopped before the next part's first frame, the
  part before it is made the last again (its next step taken out);
- each part's script says so in a comment (`# Part 1 of the recording routes/walk; it goes on in routes/walk-002.`,
  and `..., its last.` for the last) and, every part but the last, ends with the step
  `dbg recorder next NAME NEXT` after its end step. When a script runs the part and its end matched, that step
  makes the same run go on with the next part's script once its own file ends: `dbg script run routes/walk`
  replays every part in order, as one script, with one done line and one result file under the first part's name,
  and the console line `dbgscript routes/walk.awdbg goes on with routes/walk-002.awdbg: N steps from ...` at each
  part. A part whose end differs stops the run there; a next part that is not in the script folders ends it with
  `RECORDER RESULT macro NAME: its next part NEXT is not in the script folders ...`.

A script runs its file in parts of up to 64 steps (the step executor's batch). Since v0.0.77 such a part never ends
between a command and the `waitfor` right after it (register: DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77): the wait
reads the line its command printed, which the next batch would not see, so a stretch of a recorded macro and its
wait cut apart timed out.

The memory, measured from the code: a part's frames take 3 to 15 bytes a frame and a command 3 bytes and its text,
in a buffer that grows from 32 KB to at most 2 MB; its checkpoints at most 1,270 of 136 bytes (172,800 bytes); and
the script is written at the stop in a buffer of 64 KiB, taken and given back there. Parts add no memory: each part's
buffers are given back before the next part's grow, and at the change of part the next part's save is held beside
the full part's buffers for that one frame. What bounds a part is the script file, not the memory: the 150
commands of the longest kind (255 characters each, with the two-line stretch before each) would make a script of
about 70,000 bytes, past the 64 KiB a script file holds, and such a part could not be saved before. Each command's
share of the script is now counted as it is kept (at most 2,560 bytes of the script are its header, notes and its
begin, end and next steps), so a part is full before its script could pass the limit; with commands of 255
characters a part ends at 119 of them (about 55,600 bytes of script), with commands of 40 characters at the 150th.
A larger count than 150 would fit the memory, but parts make it unneeded. The frames bound a part in the same way:
the macro library takes a recording of at most 1 MB of text (its bytes and a third more as base64), which a part
recorded at a high frame rate can reach in about 15 minutes (at 15 bytes a frame and 50 frames a second, about
45 KB a minute), so a part ends before its recording passes it, and every part can go into the library.

### Into the library

`python3 tools/macro_library.py import GAME/awdbg/TYPE/NAME.awdbg [--type T] [--name NAME] [--feature KEY]
[--replace]` takes a recorded macro and its recording from a session's game folder into `tests/macros/`: renamed when
asked (a mechanic goes to `mechanics/<feature>/`), its feature, its shortcuts (from the console commands it keeps) and
its level set (A when a shortcut is on the feature it tests), checked as the library checks every entry, both files
listed for the release and [MACROS.md](MACROS.md) written again. The test harness runs it by name like the other
entries (`tools/engine_smoke.py --macro NAME`), carrying the recording into the remote folder beside the script.

### A session example

In Seyda Neen, outside the Census and Excise Office:

```
dbg recorder macro mechanics/census-door feature doors-travel
  (F7; walk into the office; open the console and type one command; close it; walk out; F7)
dbg script run mechanics/census-door
dbg recorder repeat mechanics/census-door 3
```

then `python3 tools/macro_library.py import GAME/awdbg/mechanics/census-door.awdbg` puts it in the library under the folder of its feature, for example as
`mechanics/doors-travel/census-door` (an example name: no entry of that name is in the library). For the stats gym: at a station, `dbg recorder macro gym/athletics-lap feature
stats-skills`, one lap recorded, then `dbg recorder repeat gym/athletics-lap until skill athletics >= 30 here`.

## Budget

Measured or counted for this slice on FS-UAE at 32 MB of Fast RAM, 68040 with JIT:

- **Off:** one test per hook and frame (the frame, the input, each key, the move, the drawing); about 1.2 KB of
  static data; no allocation.
- **Per frame while recording:** 3 bytes (flags and length), 12 bytes for the move and view, 2 bytes per key event,
  and the length of a command line when there is one: 15 bytes in a frame without keys. At 10 frames a second, about
  9 KB a minute and about 0.5 MB an hour.
- **Memory:** the frames are kept in one buffer that starts at 32 KB and doubles up to 2 MB (about three hours at 10
  frames a second; when it is full the recording stops and is saved); the checkpoints take 48 bytes every 5 seconds;
  the starting save is held from the start to the stop (its size is that of an ordinary save). All of it is freed at
  the stop.
- **Processor:** a 15-byte copy and one reseed of the general generator (a few multiplies) per frame while recording
  or playing back; every 5 seconds a pass over the world change list for its hash.
- **Disk:** nothing during play. One write when recording stops, one read when a playback starts.
- **Drawing:** the version line (and, for a few seconds, the saved file's name or the playback result) at the top of
  the screen; a message wider than the screen goes on a second line instead of running past the edge.

### Budget of the macros

Written before the code, from the code's own constants; measured in the game later (not measured yet). A macro is a
recording kept as a script of the macro library (GAME-RECORDER-61):

- **Off (nothing armed, nothing running):** the hooks above, plus one test when a console line is entered and one test
  in the rule that decides whether a window holds the world this frame. No allocation, no file access. The static
  data (the macro's name, feature and line, the start place, a run's and a repeat's state) and the code are resident:
  counted with the host compiler (x86-64, `-Os`, `size` of the objects against the slice-1 recorder), about 2.4 KB
  more static data and about 34 KB more code (the recorder, the macro rules and the stats conditions); the Amiga
  build's own sizes are not read yet. The stats sheet a checkpoint reads (1.2 KB) is on the stack only while it is
  read, never resident.
- **Recording a macro:** what a recording costs (above), with these differences:
  - the console is never in the frame stream: the frames while it is open, and its keys, are left out, and each
    console command is kept as a step record in the same frame buffer (3 bytes and its text, at most 255 characters);
  - a checkpoint holds the status a repeat compares (magicka, fatigue, bounty, the count of carried items, the 8
    attributes and the 27 skills): 136 bytes in place of 48, every 5 seconds, about 1.6 KB a minute; the checkpoints
    stay in the recorder's one checkpoint buffer (at most 172,800 bytes, as before);
  - a macro's part holds at most 40 minutes of game time and 150 console commands (the script file's 64 KiB and the
    step executor's timeouts); a full part is saved and the recording goes on in the next one
    ([A long recording in parts](#a-long-recording-in-parts)): per command, one sum of its script bytes (its pieces'
    lengths); at the change of part, the full part's two writes and one save taken and loaded, as a stop and a start
    do; no memory more than one part's;
  - processor: every 5 seconds the status snapshot (35 numbers copied and one pass over the carried items' rows to
    count them); nothing more per frame than one test for the console;
  - disk: nothing during play; at the stop two writes in the game's `awdbg/` folder, the recording (`.awr`, its bytes
    as base64 text: a third more than the bytes) and the macro (`.awdbg`, text, at most 64 KiB).
- **Running or repeating a macro:**
  - memory: the recording read once at the first step into one buffer and decoded there (its save, frames and
    checkpoints, about 85 KB for a minute and a half of play, by the size measured above, read as about 115 KB of
    text) and held until the run, or the repeat, ends;
  - processor: per played frame the same as a playback; per checkpoint the field-by-field compare (44 numbers and the
    place's name); while a repeat waits for a target, one look at its condition per frame (a number read, or a search of the
    console lines of the last two steps);
  - the frames between the recorded stretches, while a console command of the macro runs, hold the world (no
    movement, no thinking), as the open console held it while recording;
  - disk: one read at the first step; nothing during play.
- **Drawing:** the version line as above, with the pass while repeating (`(PLAYBACK, pass 2/3)`).

## Checked in game

v0.0.61-dev2 recorder engine on the emulator, 32 MB of Fast RAM, 68040 with JIT: a recording that starts inside
Arrille's Tradehouse in Seyda Neen, walks to the door, opens it with E (the load out to the street) and walks on:
5,502 frames, 1 minute 20 seconds of game time, 82,667 bytes of frames (15.0 bytes a frame) and a 5,002-byte starting
save. Its playback matched all 18 checkpoints to 0.0 units and ended on the same spot. A test recording on the
dev3 engine, 3,797 frames (0:58 of game time), held 13 of 13 checkpoints in its replay. The engine's generated version
header is rewritten only when it changes, which stops an engine build from failing on a header that is briefly shorter
than expected ([BUILD-VERSION-HEADER-RACE-61](bugs/BUILD-VERSION-HEADER-RACE-61.md)).

## Not yet covered

- The segments' frame times kept with the build and the commit in [docs/performance](performance/) (each playback
  prints them; nothing saves them yet), and segments in a macro's recording.
- Replay on the Raspberry Pi 4B.
- Anything that depends on loading speed or wall time rather than game frames (the streaming of the outdoor world,
  some timers) can still make a playback differ; the checkpoints show where.

## Recordings as benchmarks

A recording is also a frame-rate benchmark (since v0.0.76; register: GAME-RECORDER-61). While recording, the mark key
(F3 by default, the setting `aw_recorder_mark_key`; Ctrl+B until v0.0.77-dev4, [The keys](#the-keys)) or
`dbg recorder mark` begins a segment at the frame being recorded and the next press ends it; the screen shows
`Segment 1 begins` and `Segment 1 ends`. A playback measures each segment on the machine that replays it: every
played frame inside it, timed by the machine's clock from that frame's start to the next one's, against the length
the recording kept. At the playback's end, after the `RECORDER RESULT` line, one line a segment:

```
RECORDER SEGMENT 1/2 frames 120-480: replayed 360 frames in 25.2 s, mean 70.0 ms (14.3 fps), worst 141.0 ms;
recorded 24.0 s, mean 66.7 ms; file 001.awr
```

(one line in the console; the numbers here are an example). A playback stopped before a segment's end adds `cut:`
with the frames played, and a segment that began after a checkpoint differed adds `after the playback differed: not
comparable`: from there the replay no longer walks the recorded route. The same recording played on every build
measures the same places, so its lines compare builds. Saving them with the build and the commit, in the same way as
the other measurements in [docs/performance](performance/) (measured once, compared later), is not built yet.
Measuring costs nothing in a recording without segments, and nothing while the recorder is off
([cost](performance/DEBUG_COST.md)).

## Gameplay journeys

A journey is a fixed play route with checks that read the game's own state, never a picture: the inventory counts,
the journal index, the control switches, health, the actor list (who is alive, fighting or dead) and the script
globals, each through the console commands the game already has (`player->getitemcount`, `getjournalindex`,
`player->gethealth`, `chim actors list` and the `aw_mwscript_status call` reads). The standard journey is
`tests/sessions/journey_opening.txt`. It plays the opening the way a player does: the ship, the pier, the clerk's
registration, then the census office on foot (the papers taken off the table, the hall guard's door, the back room,
the courtyard, the captain's door), with the use key on what the view is aimed at and Sellus Gravius' topics chosen
by name (Morrowind, whose answer names his duties, then duties). Its nine steps:

1. The opening to the papers taken at the census office: fighting is switched off from the ship until the papers;
   after them the papers are carried and fighting and magic are on. The player meets the dock guard from the ship's
   side, as in the original: on the ship's deck, then down the plank toward him, and the walk ends with his greeting
   (the race menu opens on it, never after a fixed time). He waits at the foot of the plank, which meets the dock end
   13 units past him, so a player coming down the plank is greeted on it. After the race menu the player stays on
   the plank while the dock guard walks to his post beside the office door; then `aw_intro_status` must show him
   there (done, at most 3 units from his post), his body never inside a solid on any tick of his walks (a pier post),
   and the fixed route along the pier's centre line as the walk that ran.
2. The hall guard's door and the back room: the door opens once the papers are carried, and the iron dagger on the
   back-room table (the one the clerk's tutorial box asks for) is taken. Then the crab meat (`ingred_crab_meat_01`) on
   the Silverware Plate (`misc_imp_silverware_plate_01`): the view is aimed at the crab meat, the game's focus row must
   name it and not the plate, the use key takes it, the crab meat is counted in the inventory and the plate is not
   (the theft ledger names none).
3. Out to the courtyard and back in through the other door: the dagger is not on the table again (the game's aim
   report lists its row switched off; the console cannot count an item no script names).
4. Fargoth's ring (the Engraved Ring of Healing, `ring_keley`) from the courtyard barrel, then Sellus Gravius: the papers are gone, the package and the directions
   are carried, 87 gold more, the journal of `A1_1_FindSpymaster` is at 1; asking again gives nothing a second time.
5. The release: the exit door lets the player out with the package, and the opening's state is over (`CharGenState`
   -1). The release's map change is the first after which the game may save, so the game's own autosave must be on
   disk a few seconds later: `dbg save status` (`aw_save_status`) answers `autosaves -> N` and must read at least 1;
   on a miss its answer says what held the autosave back and how the last save ended. Seyda Neen is outdoors, so its
   creatures are counted too: `chim actors creatures on` (the switch is on by default) must count at least one alive.
6. An actor killed, an interior entered (the captain's room by the street door), out by its courtyard door, in
   again and out by the exit door to the street: the actor is still listed dead, and both doors let the player out.
   The victim is named by reference (`chim actors kill 128960`, Erene Llenim, who stays by his shack on the west of
   the town): the nearest resident, which a plain `chim actors kill` takes, can be the guard standing by the street
   door, and his body there then takes the use key instead of the door (changed in v0.0.66-dev9; seen working in the
   v0.0.66-dev9 and v0.0.66-dev10 journeys).
   God mode is on for the kill only and off again right after it, since it blocks every kind of damage and would
   leave step 7's health readings all the same.
7. A spell cast (a Restore Health made for the test) and a fight: the health rises, the cast is counted as landed,
   and the fight takes health. The fighter is a copy of a resident put at the player's feet first: the nearest resident
   by itself can stand behind a wall, cannot reach the player and flees, and can be one who fights unarmed (Fargoth,
   `fargoth`: misses and fatigue damage only). The copy is of the Seyda Neen guard, who carries a weapon, named by
   reference (`chim actors summon 128967`; without a reference the command copies the nearest resident, and a
   reference of nobody living there copies nobody and says so; changed after v0.0.66-dev10, to be confirmed by a
   journey).
8. The game's own quicksave, then a new start of the engine and the load through the Load game window: the package,
   the gold, the ring, the journal, the dead actor and a script global are as they were saved.
9. Through a door with E: the next area loads and the game goes on with the loaded inventory. The player first walks
   to the census office's street door's arrival point, as a player walks up to a door, and then aims and uses it: the
   quicksave holds the player where step 7's fight left it, and the dodges of that fight slide the player aside, in the
   v0.0.67-dev2 journey past the door's use reach (changed after v0.0.67-dev2; the aim and the reach are those of every
   other door). At the end, every map change since the release has written its autosave (the release's, the captain's
   room, the courtyard and back, and this door; the load of the quicksave is not a map change), and `dbg save status`
   says nothing holds the next one back.

A second journey, `tests/sessions/journey_tarhiel.txt`, checks the falling mage on the Bitter Coast near Seyda Neen.
Outside the trigger it checks that the mage is still held on his platform and that nothing has landed. After a walk
to within 2000 units of his journal it checks from `aw_mwscript_status` that he fell, landed and died.

A third, `tests/sessions/endgame_heart.txt`, plays the end of the main quest without the quest before it. A test
character (`dbg aw hors`, then `dbg maxstats`) is given Sunder (`sunder`), Keening (`keening`) and Wraithguard
(`wraithguard`), the quest `C3_DestroyDagoth` is set to 10 (Dagoth Ur defeated in the Facility Cavern) and
`dbg tp heartchamber` takes the character to Akulakhan's Chamber. Its nine steps:

1. The character: fighting allowed, every attribute and skill at 100.
2. The tools: all three carried. Wraithguard is worn, both by the original's console `Equip` and by the inventory's
   own route, and its global `wraithguardEquipped` is read after each. Sunder is in hand and does no harm for four
   seconds without god mode.
3. Dagoth Ur, Facility Cavern first, as the quest goes: Dagoth Ur's first form is defeated (by reference, as at stage
   10), and below stage 20 Azura's spirit and the Ring of Azura are hidden by their scripts. Then the chamber loads at
   32 MB Fast with the Heart of Lorkhan (`heart_akulakhan`) and Dagoth Ur (`dagoth_ur_2`) in it.
4. In front of the Heart: the Heart's script moves Dagoth Ur to his place and sets him on the player. His own script
   gives back the health a console blow takes and holds his first shield.
5. One strike with Sunder: the Heart's script takes it (its first local is 1, its `HitOnMe` matched once) and plays
   nothing yet.
6. Five strikes with Keening. After each one the Heart's script has taken one more blow and played one more
   animation (Idle2 to Idle5, then Death1), and Dagoth Ur's shield follows the count. The fifth sets `HeartDestroyed`.
7. The Heart destroyed: Dagoth Ur's health is capped at 200 (he can die now) and the three dreamer workers die.
8. Back at the entrance, within reach of the detector: the end script `EndGame` sets the quest to 20, ends the
   blight (`DestroyBlight` -1, two weather calls), kills Dagoth Ur, turns teleporting back on and gives 10
   reputation. The collapse of Akulakhan and the bridge is checked as a known gap
   ([ENDGAME-CHAMBER-COLLAPSE-63](BUGS.md)).
9. In Dagoth Ur, Facility Cavern, near Azura's spirit: the spirit is shown, takes the controls and plays the ending
   video, then the quest ends (`C3_DestroyDagoth` and `A1_SleepersAwake` at 50), the Ring of Azura is enabled, the
   controls are given back and the spirit goes.

Dagoth Ur is fought in god mode, not killed by reference: his script keeps him alive while the Heart lives, and that
is part of what is checked. The Heart is set on the player first (`chim actors fight`), as the first blow would do,
so a swing finds it by the original's hit cone over the fighters. The strikes are counted from the game's own state,
never from a picture: the Heart's `HitOnMe` calls that took a blow and its `PlayGroup` calls (`aw_mwscript_status`),
its first local (`aw_mwscript_status call getlocal 197602`) and Dagoth Ur's shields (`getspell`). After step 7's checks
the session sets `HeartDestroyed` from the console, which changes nothing when the fifth strike set it, so steps 8
and 9 are checked even when a strike did not register.

Some checks cannot pass today and are checked as known gaps, each with its register entry:

- Four console reads:
  - `player->getitemcount keening`: the console counts only the items of the actor table's list
    ([CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66](BUGS.md));
  - the original's `player->equip`: it wore the item without its script's OnPCEquip; it now runs the item's script
    as the inventory window does, and the check stays a known gap until a run of the session passes it
    ([CONSOLE-EQUIP-SKIPS-ONPCEQUIP-66](BUGS.md));
  - `dagoth_ur_2->getpos` reads the console's own instance ([CONSOLE-GETPOS-SCRATCH-ORIGIN-66](BUGS.md));
  - `heart_akulakhan->sv` shows the console's own instance ([CONSOLE-SHOWVARS-SCRATCH-INSTANCE-66](BUGS.md)).
- Dagoth Ur's shield, which his script changes with the Heart's count: a read of another object's local gives 0
  today ([MWSCRIPT-MEMBER-READS-ID-AS-SCRIPT-66](BUGS.md)).
- The deaths of the dreamer workers and of Dagoth Ur: a script's `SetHealth 0` leaves an actor alive
  ([MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66](BUGS.md)). The workers' health set to 0 is a counted check.
- The collapse ([ENDGAME-CHAMBER-COLLAPSE-63](BUGS.md)).

Keening is checked from the grant's own answer, and Dagoth Ur's move from the script host's count of a
`PositionCell` carried out in the chamber.

Both runs so far used the v0.0.66-dev10 image.

- **The first run** stopped before the first strike, on an emulator disk stall in the test console's own state file
  ([CHIM-SEYDA-BALMORA-LOAD-HANG-43](BUGS.md)). Before that, it passed steps 1 and 3: the chamber loaded at 32 MB Fast
  from Seyda Neen in 41 seconds.
- **The second run** played the whole session with the emulator option meant to keep the test console's folder from
  stalling (the comparison is still being measured).
  - Sunder registered, the five Keening strikes were taken and played on the Heart, and the Heart was destroyed.
  - Dagoth Ur's health was capped at 200.
  - The end script ended the blight, set the quest to 20, gave 10 reputation, changed the weather and turned
    teleporting back on.
  - It failed on the known gaps above, and in the Facility Cavern: that run came there first at stage 20. Azura's
    spirit had never been hidden, and its script shows it only when it was hidden, so the quest's end never started.
    The session now visits the cavern before the chamber.

A fourth, `tests/sessions/cavern_dagoth_first_strike.txt`, plays the route on which a v0.0.72-dev1 game stopped with
"no edges in bmodel" ([CRASH-BMODEL-NO-EDGES-CAVERN-72](BUGS.md)). The same test character with the three tools is
taken to Dagoth Ur, Facility Cavern, is greeted within reach of Dagoth Ur's first form (`dagoth_ur_1`) and strikes him
once with Sunder. His death script turns the two Akula doors 45 degrees over 4.5 seconds while the view is on them. The
checks: the game runs on in the cavern, he is dead and disabled, both doors turned through their own entity
(`GetAngle` before and after, and the `Rotate` count of `aw_mwscript_status`), and the cell door to Akulakhan's
Chamber, used with E, loads the chamber.

A fifth, `tests/sessions/endgame_start.txt`, starts with `dbg aw nerevarine` alone: a new game, reset as New Game
does, with Hors at level 30 and the main quest done up to its last step, at the door of Dagoth Ur's first chamber
(the arrival of the Facility Cavern's exit door 258122 in Dagoth Ur, Lower Facility, turned round to face the
chamber's door 257763). Nothing is given, raised or set by hand; god mode is on from the start, because the Lower
Facility's ash vampire attacks on sight. Its six steps check the place (`GetPos`), the sheet (level 30, every
attribute and skill 100, health 390, magicka 100, menus and controls on), the quest's stages (`A2_6_Incarnate` 50,
`B8_All_Nerevarine` and `B8_All_Hortator` 50, `B5_RedoranHort` 70 (its result writes 70, 50 and 60, and a lower
`Journal` only dates its entry), `B8_MeetVivec` 55, `C3_DestroyDagoth` still 0, `HeartDestroyed` and `DestroyBlight`
still 0, the Nerevarine faction joined, 27 reputation), the gear (Wraithguard worn with `wraithguardEquipped` 1,
Sunder in the right hand, the shield, the armour, Keening, the Moon-and-Star and the potions carried, `C0_Act_C` 10 or
more from the tools' own scripts), then the chamber's door used with E: the Facility Cavern loads with Dagoth Ur's
first form alive, Sunder does no harm for four seconds with god mode off, and a walk takes the player within his
greeting's reach. What the command sets
and the record each part comes from: `config/endgame-start.json` and
[AMIWIND_CONSOLE_COMMANDS.md](AMIWIND_CONSOLE_COMMANDS.md).

A sixth, `tests/sessions/endgame_whole.txt`, plays the whole end of the main quest in one run: the fifth journey's
steps (the debug start, the door on foot, the walk towards Dagoth Ur), then those of `endgame_full.txt` from the first
kill to the Ring of Azura, the cell door last. On the way it takes stills and clips of the places where the ending
still differs from the original: the death sparkles' place before and after the first kill, the chamber's colours
with no light of the player's (at the arrival, round the Heart before the first strike and after its death, after the
end script, and before and after a light near the player goes out), the living Heart and its death from beside it at
its own height, the inside of the exit drum while it turns back, and Azura's place for the nine seconds after the
ending video. The coordinates overlay is in every still; the checks are those of the two journeys it joins.

Each part of a journey (`part A`, `part B`) runs as its own game: part B starts the engine again and loads the save
part A wrote. The journey file is the session-script language of `tools/engine_smoke.py` with four more words:
`step` (a numbered stage), `probe NAME COMMAND` (read one value), `pick NAME PROBE after|before TEXT` (the number
right after or before TEXT in an earlier probe's answer, such as one count of the long `aw_mwscript_status` answer)
and `expect` (a check on it, for example `expect gold_again == gold_sellus`, `expect dead victim in list_back`,
`expect fighting 262014 in list_near` with a reference number, or `expect lacks table_back reference 454283`).
`expect known REGISTER-ID CHECK` is a check for a step that cannot pass today: it is printed as `KNOWN` with its
register entry and is not counted in the result, and when it passes the result line says the gap closed.
`expect when NAME OP VALUE or REASON: CHECK` judges CHECK only when its guard holds, for a check that has nothing
to judge in some runs (a container whose levelled lists rolled empty has nothing to take:
`expect when crate_mid > 0 or rolled empty: crate_after == crate_mid-1`): a guard that was read and does not hold is
printed as `NOT APPLICABLE` with its reason and is not counted, and the result line counts those; a guard with no
reading fails the check.
`expect autosaves from step N` checks the game's autosave over the run's console: from step N on, every map load (a
streamed crossing and the load of a save are none) must be followed by a `Saved Autosave` line before the next map
load or the end of the part, and a failure names each map change without one. In a later part the count starts at
its `Game restored` line, since the start of a fresh engine is not a map change of the game.

Every session of a journey, like every smoke run, also fails on the engine's known failure lines anywhere in its
console (an entity update that overflowed the message, a frame update dropped or unreadable, any `Host_Error`) and
on a `dbg netstat` reading whose fullest frame wanted more than the game's own connection carries, or that counts a
frame update not sent (`tools/engine_smoke.py`; `--allow-engine-errors` only counts them, for a run that shows one on
purpose).

The walk itself never counts key presses blindly. Its steps wait for the game and stop the session at the first wrong
turn, naming where the player stands:

- `walkto X Y SECS`: walk to a point of the map until the engine says it is there; a message box on the way is
  answered with Enter;
- `waitfor KEY SECS TEXT`: wait until the game's state says so (the dialogue window is open, the census map runs);
- `boxes`: answer the message boxes that are showing;
- `face X Y Z` and `aimed REF`: turn the view to a point and check that the use key would go to that placed
  reference (the game's own focus or the crosshair's pick), nudging the aim a little around the point as a player
  does. Every aim is worked out from the eye as it is when it is made: `aimed` reads the eye again before each try and
  turns again when it has moved since `face`, and the nudges are centred on the aim from that eye. A point nearer than
  2 units on the floor plane, or needing more than 89 degrees down or 89 up (the player's look range; 80 down and 70 up
  before v0.0.76), first has the player step back 12 units.
  A focus row on the reference counts only while the game's own use-key verdict names no actor: with a body or a
  person in front of a door the use key would search or talk instead, and the step fails naming them. A message box
  still showing is answered before the aim is checked, so the use key is never taken as its button;
- `lookat REF`: turn the view to a small placed item that the map does not draw itself (the town's items, not a
  room's own) with the game's own test aim at the nearest placed items;
- `topic NAME`: in the open dialogue window, type the topic's name into its search box and choose it;
- `ask N NAME`: the topic asked again and again, at most N times, while the dialogue window stays open, with a
  picture after each; the window shutting (a person who attacks ends the conversation) ends the step, not the run,
  and a window still open after N is left to the next steps to judge (the persuasion session's taunts);
- `mark` and `saw SECS TEXT`: a console line printed after the mark;
- `until loaded SECS`: after a door or a teleport, wait until the new map is in play and has settled, instead of a
  fixed number of seconds; `until map NAME SECS` (also `screen`, `server`) and `until journal QUEST N SECS` (the
  quest's journal index reaches N) wait the same way. The opening journey uses `until loaded` after every map change
  and `until journal` for Sellus Gravius' entry.

A part whose session stopped is reported with the step it stopped in and why, and every check it never reached says
so. `tools/journey_smoke.py`:

- `check JOURNEY`: the file is well formed and every check names values read before it;
- `scripts JOURNEY OUTDIR`: the session script of each part (`part-A.txt`, `part-B.txt`);
- `judge JOURNEY RUN-A RUN-B`: reads each session's `logs/steps.log` and `logs/console.log`, prints one line per
  check, `PASS` or `FAIL` with the value read and the value wanted, and a last line
  `JOURNEY RESULT PASS 42/42 checks, 9 steps` or `JOURNEY RESULT FAIL ... (steps 6)` (the counts are an example);
- `walkthrough JOURNEY`: the same journey as a checklist to play by hand.

A journey's checks read the game's state, so they also hold when its sessions run in the emulator's warp mode. Its
times never do: warp runs the emulated machine without frame pacing or sound, and every performance check and
benchmark runs without it (decided for the project, 17 November 2026; [FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md#engine-boot-and-map-load-smoke)).
The result line of a warp run ends with `[warp run: no timing verdict]`.

### Playing a journey by hand

`python3 tools/journey_smoke.py walkthrough tests/sessions/journey_opening.txt` prints, step by step, the console lines
to type and what each answer must show. Play the opening as usual; at each step open the console (the backquote key)
and type the lines, for example `player->getitemcount gold_001` before and after talking to Sellus Gravius, or
`chim actors kill` next to an actor, then `chim actors list` after a visit to a room (the actor's line must end in
`DEAD`). In step 8, quicksave; then quit the game, start it again and load that quicksave from Load game. Any answer
that differs from the checklist is a finding, with the step it belongs to.

### What it costs

Nothing in the game: the journey uses only existing console commands, and a probe is one console line and its answer.
A run is two emulator sessions (the opening walk takes most of the first).

## Gameplay smoke tests

Planned. Today's boot smoke moves between places with the `dbg tp` console command. A recording walks the real paths
instead: doors opened with E, and the loads that follow. The planned starter set is a group of short recordings made
by the maintainer on the Raspberry Pi 4B, each with named checkpoints:

1. Doors: the Seyda Neen street, into Arrille's Tradehouse, back out, then into the Census and Excise Office (exterior
   to interior and back, both ways).
2. A town walk: the streets of Balmora with their residents, into a shop and out again, with benchmark segments outside.
3. Travel: a silt strider ride and the load on arrival.
4. Containers and a body: open, take, leave, return, and the item is still taken.
5. A conversation and a purchase.
6. Resting, and the level-up box.
7. Saving, quitting to the menu, loading, and carrying on.

Each replays in the boot smoke and the delivery checks. A stall, a door that does not open or a divergence fails the
build and names the checkpoint; the marked segments give the frame-time line of the build.

## Workflow

1. The maintainer plays on the Raspberry Pi 4B and records.
2. The recording file is copied off the Pi's game disk.
3. It is replayed on the emulator and on the Pi, as gameplay tests (logic: checkpoints and divergence) and as
   benchmarks (frame times in the marked places).
4. A set of recordings becomes part of the boot smoke and the delivery checks: a divergence or a stall fails the check
   and names the checkpoint where it happened.
