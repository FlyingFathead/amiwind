# The stats gym

_Last updated with AmiWind v0.0.73-dev6 (12 December 2026)._

<!-- contents start -->
## Contents

- [Commands](#commands)
- [Entering and leaving](#entering-and-leaving)
- [The Security room](#the-security-room)
- [Kits](#kits)
- [The log](#the-log)
- [The reference model](#the-reference-model)
- [The formula check](#the-formula-check)
- [The measurement session](#the-measurement-session)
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
| `dbg gym security world TRIES [TOOL]` | Outside the gym: the same driver at the real lock or trap the player aims at, with the player's own pick or probe (TOOL: one of the player's own, put in the hand as the inventory does). Every try is the game's own, so a try at a lock someone owns is a crime when it is seen, as in the original (see [the measurement session](#the-measurement-session)). |
| `dbg gym security stop` | Ends the workout. |
| `dbg gym pace FRAMES` | One try every FRAMES frames (1, the default: every frame; more keeps each try's sound apart). |
| `dbg gym box LEVEL [TRAP or none]` | Sets the box by hand; E opens it, the attack key picks or probes. |
| `dbg gym kits [WORD]` | The kits by training type; with WORD, the kits it matches and what the one it means holds (see [Kits](#kits)). |
| `dbg gym give KIT [cond N]` | In the gym: gym copies of a kit, worn where the kit says (N: the condition in percent, 0 to 100). |
| `dbg gym ditch KIT` / `all` | Takes the kit's gym copies out (all: every gym copy) and puts the player's own gear back on. |
| `dbg gym help`, F2 in the gym | The help, on the console and in a message box. |

## Entering and leaving

Entering records the game as it is (as the debug galleries do): the world, the story, the people, the
player's place, view, health and equipment. The player arrives in the gym with the health he entered
with (the character sheet follows it), not the sheet's last value or the maximum. Leaving builds the way back from that record with the character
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
a load or New Game. The player's own gear is never given away or changed; what a kit takes off or
replaces is put back on when its gym copies go and when the player leaves.

`dbg gym kits` lists the kits by training type; `dbg gym kits WORD` lists those WORD matches (a kit's
name, its training type, its skill's name or a word for what it holds: `light`, `sword`, `bow`,
`repair`), and when WORD means one kit, what that kit holds now. `give` and `ditch` take a kit's name or
any word that means one kit only (`dbg gym give sword` gives `longblade`; `armor` means several kits and
gives nothing).

| Training type | Kit | What it gives | Skill |
| --- | --- | --- | --- |
| armour | `lightarmor` | a light armour set, a piece for every armour slot it has, worn | Light Armor |
| armour | `mediumarmor` | a medium armour set, worn | Medium Armor |
| armour | `heavyarmor` | a heavy armour set, worn | Heavy Armor |
| armour | `unarmored` | nothing: every armour piece the player wears is taken off (clothes stay on) | Unarmored |
| armour | `block` | the weapon kit's light and heavy shield, the first worn | Block |
| weapons | `shortblade` | the weapon kit's short blade, worn | Short Blade |
| weapons | `longblade` | the weapon kit's one- and two-handed long blades, the first worn | Long Blade |
| weapons | `blunt` | the weapon kit's one- and two-handed blunt weapons and staff, the first worn | Blunt Weapon |
| weapons | `axe` | the weapon kit's one- and two-handed axes, the first worn | Axe |
| weapons | `spear` | the weapon kit's spear, worn | Spear |
| weapons | `marksman` | the weapon kit's bow, crossbow, thrown weapons, arrows and bolts; the bow and its arrows worn | Marksman |
| weapons | `handtohand` | nothing: the right hand is emptied | Hand-to-hand |
| security and stealth | `security` | a lockpick and a probe of every quality | Security |
| craft | `armorer` | a repair tool of every quality, used from the inventory | Armorer |
| craft | `alchemy` | an apparatus of every kind and quality, used from the inventory | Alchemy |

Where the items come from, by rule and never from a hand list:

- The armour sets are chosen from the item catalogue when the kit is given. A piece belongs to a class
  by its weight, as in the original (OpenMW's armour equipment skill: light up to the type's weight
  setting x `fLightMaxMod`, medium up to x `fMedMaxMod`, heavy above). Only plain pieces count (no
  enchantment, no script, a condition). A piece's set is the first word of its name that is not Left or
  Right. Each set keeps its cheapest piece for each of the nine slots (helmet, cuirass, both pauldrons,
  greaves, boots, both gauntlets or bracers, shield); the kit is the set with the most slots, then the
  lowest value together, then the first word. With the three masters this gives Netch Leather (light),
  Bear (medium) and Iron (heavy), each with a piece in all nine slots; `tools/gym_reference.py kits
  --masters ...` prints the sets.
- The weapons and shields are the weapon kit's (`inventory/weapon-kit.txt`, the rows `dbg give weapons`
  gives: one plain item of every weapon type, iron, steel or chitin first, and a light and a heavy shield).
- The tools are one item of every kind and quality in the catalogue (the lowest id where two share them):
  the lockpicks and probes, the repair tools, the mortars, alembics, calcinators and retorts.

Wearing goes through the game's own equip rule: a beast race's helmet and boots are refused with the
game's own line (the piece is carried, the line names why), as is a broken piece, and a two-handed weapon
or a bow empties the shield's hand as the game does. Each piece put on plays its item's sound, as the
game's equip does, and each piece taken off its sound (a sound once a command, not once a piece).

`cond N` gives the kit at N % of each item's full condition (0 to 100): the armour's rating counts with
its condition and the weapon's damage with its condition, as in the original, and a tool's uses are its
condition. Thrown weapons, arrows, bolts and apparatus have no condition and are given as they are.

`dbg gym ditch KIT` takes that kit's gym copies out (the security kit: every gym lockpick and probe, the
workouts' too) and puts the player's own gear back on where a slot is empty; after `unarmored` or
`handtohand`, ditching that kit frees its slots again. `dbg gym ditch all` takes every gym copy out.
The console line counts the copies taken out and the pieces of the player's own put back on, and the
log (when on) has a `give` and a `ditch` event with the same numbers.

### The kits file

The kits above are a file, `config/gym-kits.txt`, which the builder checks and copies onto the boot disk
as `id1/gym-kits.txt`. `dbg gym kits`, `give` and `ditch KIT` read it when they run and free it before
they end; nothing of it stays in memory, and `dbg gym ditch all` and the Security workouts do not read
it. Its first line is `AWGK1`; then one kit a line, in the order `dbg gym kits` lists them:

    name|training type|skill|source|class or strip|what it holds|more search words

- name: 1 to 15 of `a-z` and `0-9`, no two the same; training type: 1 to 31 characters.
- skill: the original's skill index, 0 to 26 (Block 0, Armorer 1, ... Hand-to-hand 26).
- source: `tools` (one item of every kind and quality the skill's tools rule takes), `set` (an armour set
  by class, the next field `light`, `medium` or `heavy`), `weapons` (the weapon kit's rows of the skill;
  Block takes its shields) or `strip` (the next field `armour` or `hand`); `-` in the next field otherwise.
- what it holds: the line `dbg gym kits` shows; more search words: any, for `dbg gym kits WORD`.

Empty lines and lines starting with `#` are skipped. Every line is printable ASCII and at most 255
characters, 1 to 32 kits, the file at most 8192 bytes. A file outside these is refused at its line,
by the builder (`tools/gym_kits.py`, which reads it the way the engine does) and by the engine (the
console says the line, and no kit is given). A line here changes what the kit commands list and find;
what a kit gives is still the rule of its source.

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
  after it (for example after a save and a load in the world); a reset gives the entry state back; the
  arrival in the gym has the entry state and the health he entered with;
- gym = world: the same rules over the tries in the gym and at a real lock.

A cut log, a log without its end line, missing game values or a run without tries are UNVERIFIED, never
a pass. `tools/gym_reference.py plan --rate P --within H` gives the tries a measurement of a success rate
P to within H needs (the worst case when P is unknown).

## The formula check

The gate's own check of the engine's levelling against the original's rules, with no emulator: for
Acrobatics (a jump, a fall), Athletics (a second of running, of swimming) and Security (a disarmed trap, a
picked lock), as a major, minor and miscellaneous skill, in a class of the skill's own specialization and
of another, at skill values 5, 15, 30, 50, 75 and 99, `tools/gym_reference.py` works out in exact
fractions the actions one skill point takes ((skill + 1) x the major, minor or miscellaneous factor, x
the specialization factor when it applies, over the skill's use value), what the raise adds (the level
progress, the governing attribute's and the specialization's counts) and the actions a whole level takes
from there. The values are the masters' (the game settings and the skill records); the rules are those
of OpenMW's skill progression scripts. The engine's own functions then run every case
(`tests/aga_gym_formula_test.c`, from `tests/test_stats_gym.py`) and must show the same counts; at 100 a
use gains nothing, and a miscellaneous skill never brings a level. Four deliberately wrong rules (the
major and minor factors swapped, no specialization factor, the use types swapped, a miscellaneous skill
counting for the level) must each fail.

The engine adds the progress in single precision, so where the exact count is next to a whole number the
check allows the count on either side of it (the bound is worked out from the precision, not chosen),
and elsewhere exactly the whole number above. Examples from the table: a major Security skill at 15 in a
Stealth class rises on the 5th picked lock (4.8 exactly), and the next level from there takes 66 or 67
picks; a miscellaneous Acrobatics skill at 5 in another class takes 50 jumps; a major Athletics skill at
30 in a Combat class takes 930 seconds of running. `tools/gym_reference.py formula --masters
Morrowind.esm Tribunal.esm Bloodmoon.esm` prints the whole table.

What the check does not cover: when the game reports a use (a jump, a fall that costs health without a
knockdown, each whole second of running or swimming, a success with a pick or probe); that is the
measurement session's and the log's part.

## The measurement session

`tests/sessions/stats_gym_a4.txt` is the emulator session that makes a log for the reference model: a
new game in Seyda Neen, the log on, the trip into the gym hurt (the arrival must keep that health), the
three Security workouts, the report, the way back, a save and a load, the trip from an interior and back,
and gym = world at a real lock. That lock is the Chest in Pelagiad, Ahnassi's House
(`com_chest_02_pos`, reference 276407, lock 15, no trap): it has no owner and no faction and nobody is in
the house, so no try there is a crime. A pick try at a lock someone owns is a crime when it is seen, as
in the original, and an earlier run at the Census and Excise Office's small chest ended in a guard's
arrest talk; the session asserts the bounty is still 0 after the world tries.

## Cost

Off (the default): nothing of the gym runs. Each place the gym listens at (a try, a skill use, a trap
look-up, an item read, the frame, an arrival, a key) tests one pointer that stays empty until the gym is
used: the visit's hooks are set while a visit lasts, the try and skill-use observers and the frame's
work while a workout runs or the log is on. The gym's own state is about 2 KB (its code and help text
apart); no file is opened, and no kit table is kept: the kits are a file on the disk.
In the gym: the entry record (a saved game in memory, as the debug galleries keep). With the log on:
one CSV row a try, skill use or event, flushed once a frame. A kit command reads the kits file (one
block of about 3.7 KB with today's file) and the item catalogue (and, for a weapon kit, the weapon kit
file) when it runs; the kits file's block and the armour sets' table (about 30 KB) are held only while
the command runs, and nothing of the kits stays in memory. The frame time with the gym off and on at
32 MB Fast is not measured yet.

## Not covered yet

- The attack swing itself (its animation and any fatigue it costs) is not played by the driver: the
  driver runs the strike's work directly. Whether a pick or probe swing costs fatigue in the original is
  not checked here; until it is, a workout runs at the fatigue the player has.
- More training types (the sparring partner, the slope station) and kits for them.
- The kits are given from the console only; there is no kits menu in the gym yet. There are no kits for
  the magic schools, for Enchant or for the stealth and speech skills beyond Security, and the alchemy
  kit gives apparatus only, no ingredients.
- The `block` kit gives the weapon kit's light and heavy shield; a medium shield is in the
  `mediumarmor` set only.
- The kits in play (worn pieces, refusals for a beast race, the sounds and the effect of `cond N` on
  the armour rating and on a weapon's damage) are checked by the source tests, not yet in a running game.
