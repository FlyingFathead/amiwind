# The stats gym

_Last updated with AmiWind v0.0.73-dev3 (11 December 2026)._

<!-- contents start -->
## Contents

- [Commands](#commands)
- [Entering and leaving](#entering-and-leaving)
- [The Security room](#the-security-room)
- [Kits](#kits)
- [The log](#the-log)
- [The reference model](#the-reference-model)
- [Cost](#cost)
- [Not covered yet](#not-covered-yet)

<!-- contents end -->

`dbg gym` is a development harness for measuring the game's progression: a plain, lit test grid
(`id1/maps/gym.bsp`, built in every image by `tools/build_gym.py`) that the player enters as the same
character and leaves with every gain made there. Nothing is copied and nothing is multiplied: a skill
use in the gym is the game's own skill use, through the game's own rules, and the game's clock runs on
while the player is there. The first room is the Security room. More training types follow (the
sparring partner, the slope station).

The gym is a measuring instrument first and a way to train test characters second. Every
measurement run writes a log (`dbg gym log on`), and `tools/gym_reference.py` checks that log against
the game's records and settings: no log, no verdict.

## Commands

All of them work from the console (F10) and from a debug script, and each prints result lines a script
can check.

| Command | What it does |
| --- | --- |
| `dbg gym` | Enters the gym from the place the player is in (a place the game can save in). In the gym: the help. |
| `dbg gym leave` | Back to the place the player came from, at the same spot and view, with every gain. |
| `dbg gym reset` | In the gym: the state the player came in with, back (logged). |
| `dbg gym report` | The entry state, the state now and the difference of every value (level, attributes, skills and their progress, maxima). |
| `dbg gym state [TAG]` | The character's numbers and their checksum; with the log on, a state row tagged TAG. |
| `dbg gym log on [TAG]` / `off` | The CSV log, one file a session (see below). The console names the file. |
| `dbg gym seed SEED` | The rolls' seed, as `aw_seed SEED`; written in the log. |
| `dbg gym security pick LEVEL TRIES [PICK]` | The Security workout on a lock of LEVEL (1 to 100): TRIES tries with a lockpick (the plainest by default). |
| `dbg gym security probe TRIES [PROBE] [TRAP]` | TRIES tries with a probe on a trapped box (the shock trap by default). |
| `dbg gym security both LEVEL TRIES [TRAP]` | A locked and trapped box: the probe first, then the pick. |
| `dbg gym security world TRIES [TOOL]` | Outside the gym: the same driver at the real lock or trap the player aims at, with the player's own pick or probe (TOOL: one of the player's own, put in the hand as the inventory does). |
| `dbg gym security stop` | Ends the workout. |
| `dbg gym pace FRAMES` | One try every FRAMES frames (1, the default: every frame; more keeps each try's sound apart). |
| `dbg gym box LEVEL [TRAP or none]` | Sets the box by hand; E opens it, the attack key picks or probes. |
| `dbg gym kits [WORD]` | The kits by training type. |
| `dbg gym give KIT [cond N]` | Gym copies of a kit (N: the condition in percent). |
| `dbg gym ditch KIT` / `all` | Takes the kit's gym copies out. |
| `dbg gym help`, F2 in the gym | The help, on the console and in a message box. |

## Entering and leaving

Entering records the game as it is (as the debug galleries do): the world, the story, the people, the
player's place, view and equipment. Leaving builds the way back from that record with the character
and the inventory as they leave: the world is the one the player left, the character is the one who
trained. Leaving by any other way (a teleport, a map change) ends the visit there; the gains are kept
and the gym copies are taken out. Loading a saved game ends the visit as well (the loaded game is the
one that counts). The game cannot be saved in the gym: it is no place of the game, as the other test
rooms are not, so no gym copy and no gym state ever reaches a saved game.

`dbg gym reset` puts the entry state back in the gym, so a run can be repeated from the same start. It
is logged with the state before and after.

## The Security room

One box stands in the middle of the room, the player's station in front of it, facing it. The box is
the gym's own object: its reference lies above every reference of the game's masters, so it is no
object of the game and nothing about it is saved. A workout sets its lock level and its trap (one of the
game's own trap spells), then drives the game's own paths, a step every frame (or every FRAMES frames
after `dbg gym pace FRAMES`):

- the station: the player is put at the station and turned to the box; if the box is not aimed, or the
  player leaves the station, the workout stops (the position guard);
- the tool: a gym copy of the workout's lockpick or probe in the right hand, put on by the game's own
  equipment rule;
- the try: the attack key's work with a pick or probe in the hand (the chance, the roll, the sound,
  the line on screen, the use spent, the skill use on a success), exactly as when the player presses it;
- the opening: when the lock and the trap are gone, the box is opened by the use key's path (a locked
  box answers with the locked sound, a trapped one springs its trap), and the debug token in it (a gym
  copy of a Dwemer coin) is taken; then the box is set again.

A workout has a size before it starts (at most 2,000 tries) and prints its plan: the tries, the tools
given, the lock and the trap. It is never a sweep. Its time is the number of frames at the session's
speed.

### Sounds

The tries play the game's own sounds: a picked lock "Open Lock", a failed pick "Open Lock Fail", a
disarmed trap "Disarm Trap", a failed probe "Disarm Trap Fail", a locked box "LockedChest", a sprung trap
"Disarm Trap Fail" (the trap action's sound). A pick or probe that is used up plays no sound of its own
(the try's sound plays), and opening an unlocked, untrapped box plays none, as in the original.

## Kits

A kit is a set of gym copies of game items: the item's own record (its quality, uses and other
numbers) under the id `aw_gym_<id>`, named "Gym: <name>", worth nothing. Gym copies never leave the gym:
they are taken out when ditched, at `dbg gym reset`, when the player leaves the gym (by any way), and at
a load or New Game. The player's own gear is never touched; what the gym puts in the hand is put back
when the gym copies go. The first kit is `security`: a lockpick and a probe of every quality.

## The log

`dbg gym log on [TAG]` opens `saves/gym-NNN.csv` in the game folder (the first free number; the
console prints the path) and writes, until `dbg gym log off`:

- a header of `#` lines: the format (`AWGYM1`), the engine version, the image's build stamp, the tag,
  the seed (`dbg gym seed SEED`, or the boot seed the console printed at start), the Security settings, the
  class (its specialization and skills), the columns of every row kind;
- `try` rows: every pick and probe try, in the gym or out of it (mode `gym` or `world`): the tool, its
  quality and uses, the lock level, the trap, the trap cost, Agility, Luck, Security, the fatigue term,
  fatigue, the chance, the roll and the result;
- `skilluse` rows, apart from the tries (the game raises Security on a success only): the skill, the
  use type, the skill and its progress before and after, a raise;
- `event` rows: enter, arrive, leave, back, reset, give, ditch, the workout's start and end, a trap
  sprung or disarmed, the box opened, a load;
- `state` rows: the level, the attributes, the skills, the Security progress and a checksum, at the
  log's start, entering, leaving, coming back, at each workout's start and end, on `dbg gym state`;
- at `log off` an end line with the last checksum and the line count.

Rows are written to the file as they come and flushed once a frame. The log holds the character's
numbers and the game's, nothing about the player or the machine, so a tester can send it.

## The reference model

`tools/gym_reference.py check LOG --masters Morrowind.esm Tribunal.esm Bloodmoon.esm` reads a log and
works out what every row should have been from the game's records (the settings, the skill's use values
and specialization) and the class in the log's header. It never calls the engine. The verdicts:

- integrity: the header, the rows, the end line's count and checksum;
- mechanical, exact: each try's fatigue term and chance from its logged inputs, its result from its
  roll, one use spent a try, one skill use for each success and none otherwise, each skill use's
  progress gain and raise;
- statistical: the successes against their expectation over the tries with a chance between 0 and
  100, per mode and tool, within 3.29 standard deviations;
- persistence: the state the player left with equals the state he came back with and the state rows
  after it (for example after a save and a load in the world); a reset gives the entry state back;
- gym = world: the same rules over the tries in the gym and at a real lock.

A cut log, a log without its end line, missing game values or a run without tries are UNVERIFIED, never
a pass. `tools/gym_reference.py plan --rate P --within H` gives the tries a measurement of a success rate
P to within H needs (the worst case when P is unknown).

## Cost

Off (the default): nothing of the gym runs. Each place the gym listens at (a try, a skill use, a trap
look-up, an item read, the frame, an arrival, a key) tests one pointer that stays empty until the gym is
used: the visit's hooks are set while a visit lasts, the try and skill-use observers and the frame's
work while a workout runs or the log is on. The gym's own state is about 2 KB (its code and help text
apart); no file is opened.
In the gym: the entry record (a saved game in memory, as the debug galleries keep). With the log on:
one CSV row a try, skill use or event, flushed once a frame. The frame time with the gym off and on
at 32 MB Fast is not measured yet.

## Not covered yet

- The attack swing itself (its animation and any fatigue it costs) is not played by the driver: the
  driver runs the strike's work directly. Whether a pick or probe swing costs fatigue in the original is
  not checked here; until it is, a workout runs at the fatigue the player has.
- More training types (the sparring partner, the slope station) and kits for them.
