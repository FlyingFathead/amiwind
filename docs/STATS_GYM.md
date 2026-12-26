# The stats gym

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

<!-- contents start -->
## Contents

- [Commands](#commands)
- [Entering and leaving](#entering-and-leaving)
- [The Security room](#the-security-room)
  - [The box by script](#the-box-by-script)
  - [Sounds](#sounds)
- [Kits](#kits)
  - [The kits file](#the-kits-file)
- [Spawning](#spawning)
- [The menu](#the-menu)
- [The movement stations](#the-movement-stations)
- [The fall shaft](#the-fall-shaft)
- [The log](#the-log)
- [The casting station](#the-casting-station)
- [The ring](#the-ring)
- [The shooting line](#the-shooting-line)
- [Sparring](#sparring)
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
while the player is there. The stations so far: the Security room, the run lane (Athletics), the jump
spot and the fall shaft (Acrobatics), the casting spot (the magic schools), the ring (anyone spawned
to fight) and the shooting line at the ring (Marksman); `dbg gym menu` lists every skill and attribute
with the station that trains it. At the ring the player and a spawned partner can also be held in place
for set moves (`dbg gym ring`) or for the player's shots (`dbg gym shoot`), or fight freely for a set
time or number of rounds (`dbg gym spar`). More training types follow (the slope station).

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
| `dbg gym seed SEED` | Two seeds at once. The game's rolls (the Security tries, casting and the other rolls of the game's own generator), as `aw_seed SEED`; and the fights' rolls (hits, blocks, damage and knockdowns in the ring, on the shooting line and in any fight after it), which come from their own generator, as `dbg combat seed SEED` (the seed's low 24 bits; 0 counts as 1). So a seeded run repeats its fights. The fight seed stays set after the gym until `dbg combat seed 0`. Without this command each fight draws its own seed, as in play: keep one such run beside the seeded ones. Both seeds are written in the log. |
| `dbg gym seed random` | The unseeded run on purpose, also after a seeded one: the fight seed back to 0, so each fight draws its own seed as in play, and the game's rolls go on from their generator as it runs (the boot's seed in a session that set none). The console says `Gym: random seed random (as aw_seed): unseeded`, and the macro `gym/gym_enter TAG random` waits for it. Every fight's seed is logged as it begins: a `fight seed` event row (the seed, the game's count of encounters, and where the seed came from: `drawn`, `aw_combat_seed` or `recorder`), and for a drawn seed a console line `Gym: fight seed SEED (encounter N, drawn; dbg combat seed SEED replays it)`. Any one fight of such a run replays with `dbg combat seed SEED`. |
| `dbg gym security pick LEVEL TRIES [PICK]` | The Security workout on a lock of LEVEL (1 to 100): TRIES tries with a lockpick (the plainest by default). |
| `dbg gym security probe TRIES [PROBE] [TRAP]` | TRIES tries with a probe on a trapped box (the shock trap by default). |
| `dbg gym security both LEVEL TRIES [TRAP]` | A locked and trapped box: the probe first, then the pick. |
| `dbg gym security world TRIES [TOOL]` | Outside the gym: the same driver at the real lock or trap the player aims at, with the player's own pick or probe (TOOL: one of the player's own, put in the hand as the inventory does). Every try is the game's own, so a try at a lock someone owns is a crime when it is seen, as in the original (see [the measurement session](#the-measurement-session)). |
| `dbg gym security stop` | Ends the workout. |
| `dbg gym pace FRAMES` | One try every FRAMES frames (1, the default: every frame; more keeps each try's sound apart). |
| `dbg gym box LEVEL [TRAP or none]` | Sets the box by hand; E opens it, the attack key picks or probes. Since v0.0.75 `dbg goto aw_gym_box`, `dbg interact aw_gym_box` and the script condition `focus aw_gym_box` name it too (see [The box by script](#the-box-by-script)). |
| `dbg gym kits [WORD]` | The kits by training type; with WORD, the kits it matches and what the one it means holds (see [Kits](#kits)). |
| `dbg gym give KIT [cond N]` | In the gym: gym copies of a kit, worn where the kit says (N: the condition in percent, 0 to 100). |
| `dbg gym ditch KIT` / `all` | Takes the kit's gym copies out (all: every gym copy) and puts the player's own gear back on. |
| `dbg gym spawn [ID [model]]` | In the gym: any person or creature of the game at the ring, its script off (see [Spawning](#spawning)). Without ID: the list box of `dbg spawn`, with its Hostile and Not hostile buttons. |
| `dbg gym menu` | In the gym: every skill and attribute in a list box, with the station that trains it; after Enter on a skill, a second box asks how many or how long and starts the station (see [The menu](#the-menu)). |
| `dbg gym run [LAPS]` | In the gym: Athletics on the run lane, LAPS laps (1 by default), each ending in a recall to the start (see [The movement stations](#the-movement-stations)). |
| `dbg gym jump [TIMES]` | In the gym: Acrobatics at the jump spot, TIMES jumps in place. |
| `dbg gym fall [TIMES] [HEIGHT]` | In the gym: Acrobatics in the fall shaft, TIMES falls (3 by default), each from HEIGHT original units, or without it low, middle and high in turn; the player is put back up the shaft after each landing (see [The fall shaft](#the-fall-shaft)). |
| `dbg gym cast TRIES [rest or potion ID]` | In the gym: the selected spell cast TRIES times at the casting spot, the magicka brought back by resting (the default) or by a gym copy of the potion ID (see [The casting station](#the-casting-station)). |
| `dbg gym ring strike`, `take` or `block` `[BLOWS]` | In the gym: the player and the one last spawned with `dbg gym spawn`, held in place face to face for BLOWS blows (10 by default): the player strikes, the partner strikes the player's armour, or the partner strikes the player's shield (see [The ring](#the-ring)). |
| `dbg gym shoot [SHOTS] [bow|crossbow|thrown]` | In the gym: Marksman at the one last spawned with `dbg gym spawn`, held in place at the ring: SHOTS shots (10 by default) with the weapon in the right hand, or with the marksman kit's bow, crossbow or thrown weapons put on first (see [The shooting line](#the-shooting-line)). |
| `dbg gym spar [ID] [SECONDS] [rounds R] [death]` | In the gym: a free fight at the ring with ID, both moving and fighting as in play, for SECONDS seconds (1 to 3,600) or R rounds (1 to 100), whichever comes first (60 seconds when neither is given); a round ends when a side falls under a third of its health, and nobody dies unless `death` is given. Without ID: the list box of `dbg spawn` to pick the partner (see [Sparring](#sparring)). |
| `dbg gym stop` | Ends the station that runs: the run, the jumps, the casting, the ring, the shooting, the spar, the falls or a Security workout. |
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

### The box by script

Since v0.0.75 the box is a target of the automated player like any placed object of the game: `dbg goto aw_gym_box`,
`dbg interact aw_gym_box` (or `ref 16776960`) and the script condition `focus aw_gym_box` find it, in a gym visit only,
through the same rows the game's own focus reads. No table of the game's placements holds it, so before that a script
could only turn the view until the box happened to be aimed. A use of it is proven by its own counts
(`interact: proof: VERIFIED: aw_gym_box`): the times it opened, the tokens it gave and the tokens carried, each up by
exactly one. A second opening for one use, or a token that is not carried, is `USED, not verified`. `dbg interact` finds a
locked or trapped box and does not press the use key at it, and it does not start while a station runs. There is no
teleport to the box: `tp` ends `not reached`, and `auto` and the assisted lane have no fallback for it. The macro
`mechanics/tooling/find_gym_box` holds both the openings and the refusals.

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

## Spawning

`dbg gym spawn` puts the player at the ring (a station on the open floor beside the Security room, facing
along the room) and opens the list box of `dbg spawn`: every person and creature the build has a model
for, searchable, with the buttons All, NPCs and Creatures and the selected one's level, health, magicka and
Fight. `dbg gym spawn ID` spawns that record at once; `dbg gym spawn ID model` its model only (a
placeholder to look at). The one chosen appears 30 map units in front of the player, facing him, through
`dbg spawn`'s own path: the record as the game makes it, with its stats, its behaviour (an aggressive one
attacks) and its carried items. Since v0.0.77 (SPAWNED-ACTORS-STACK-ON-ONE-SPOT-77) that spot is one where no
one stands: with a person or creature already there, the next one is placed to his right, his left or behind
him, as the game's own placing goes round, and with all four taken on a ring of spots around him (30, 50 and
70 map units out), each on walkable ground and reached from him without a wall in the way; so several spawned
from one place stand apart instead of inside one another. The gym's one partner, alone at the ring, still
stands in front of him.

The spawnable records are the island actor table's: the outdoor people and placed rows, and every creature a
levelled or placed list can give. A person or creature that lives only in rooms is written into each room's map
as a resident there, with its parts, and is not in that table yet. Since v0.0.76 a refused `dbg spawn ID` says
where the id table puts the record instead of calling it a record with no model: `dbg spawn: estirdalin is not
in the spawnable table: a person that lives only in rooms (map bmmages, 1 placement), its model and parts in the
room's own map, which dbg spawn does not read yet; dbg tp id estirdalin goes to it.` A record of another kind
(a container, an item) is named as that kind, and an id neither table holds is no person or creature of the
selected games. Spawning a room resident itself is still to come (`DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74`).

A second row of buttons in the list, Hostile and Not hostile (Shift+Right and Shift+Left step through them,
or a click), keeps only the records that attack the player on sight with nothing else changed, or only
those that do not. The test is the engine's own, the one its fights start by (OpenMW's isAggressive): the
record's Fight, plus iFightDistanceBase less fFightDistanceMultiplier times the distance, plus (50 less
the disposition) times fFightDispMult, attacks at 100 or more. It is taken where `dbg spawn` puts the
record (30 map units, 120 original units, in front of the player), at the disposition its record holds for
a person and at 50 for a creature (a creature has none), with the werewolf's Fight added to a person while
the player is a werewolf. With the original's settings (20, 0.005 and 0.2) a creature attacks on sight from
Fight 81: the slaughterfish (Fight 100), the golden saint (90) and the blighted rat (85) do, the scrib (50)
does not; a person of Fight 90 does at disposition 50 and does not at 100. The line under the list says
`hostile` or `not hostile` after the Fight. The buttons go with All, NPCs and Creatures and with the search.
The stances are worked out when a button is first pressed (one byte a row, held while the list is open and
freed with it; the console prints how many there are and the time it took); without the image's aggro
settings no stance is shown and both buttons keep nothing.

In the gym its script stays off. A record's script can change the quests, the game's global values and the
journal, and the player takes those back from the gym, so a person or creature spawned there never runs it.
`dbg spawn` typed in the gym goes the same way. The console line and the log's `spawn` event say so, with the
record id, the reference it was given and its health.

Every spawn is a new reference, as the original makes one with PlaceAtPC: its record's health, magicka and
fatigue, alive, with nothing on it. A session has 256 spawn references; once they have all been given out (the
ring puts a new partner in after nearly every blow, so a long training run gets there), the reference of one
that is gone is given out again, and nothing of the earlier one comes back with it: not its health, magicka or
fatigue, its death, its spell effects and spells, its fight orders and the orders against it, nor what was
taken from its body. Before v0.0.75 the reused reference kept the earlier one's health, and from the 257th
spawn of a session every new partner came in worn out.

The spawned ones are taken away when the player leaves with `dbg gym leave` (as `dbg despawn all` does), and
the log has a `despawn` event; `dbg despawn` and `dbg despawn all` work in the gym as anywhere. Leaving the
gym any other way, or loading a game, leaves the gym's map and them with it. `dbg gym reset` does not take them
away: they are the station's, not the player's.

## The menu

`dbg gym menu` opens a list box of the 27 skills and the 8 attributes, with the buttons All, Combat,
Magic, Stealth and Attributes and a search as in `dbg tp`. A skill's row shows its value and its station;
the line under the list shows its progress to the next point, its governing attribute and the station.
Enter puts the player at that station, facing its work, and prints the words that run it:

| Skills | Station | Words |
| --- | --- | --- |
| Security | the Security room | `dbg gym security ...` |
| Athletics | the run lane | `dbg gym run LAPS` |
| Acrobatics | the jump spot or the fall shaft | `dbg gym jump TIMES`, or `dbg gym fall TIMES [HEIGHT]` |
| Block, the armour skills, Unarmored, the weapon skills, Hand-to-hand | the ring | `dbg gym spawn ID`, then `dbg gym ring strike`, `take` or `block` `BLOWS`; `dbg gym kits` for the gear |
| Marksman | the ring, shooting | `dbg gym give marksman`, `dbg gym spawn ID`, then `dbg gym shoot SHOTS [bow|crossbow|thrown]` |
| Alteration, Conjuration, Destruction, Illusion, Mysticism, Restoration | the casting spot | select a spell of the school, then `dbg gym cast TRIES` |
| Alchemy, Enchant, Armorer, Sneak, Mercantile, Speechcraft | no station yet | they train outside the gym |

An attribute's row lists the skills it governs: an attribute rises only at a level-up, by the raises of
those skills, so its station is theirs. The menu's labels are made when it opens and freed when it closes.

After Enter on a skill with a station, a second box asks how many or how long: a row for each count from 1
to 1,000 of each kind the station takes (type the number to find it), with a button for each kind when
there are several:

| Station | Kinds | Words it runs |
| --- | --- | --- |
| the Security room | probe tries, pick tries, tries of both | `dbg gym security probe N`; pick and both ask the lock's level (1 to 100) in one more box: `dbg gym security pick LEVEL N` |
| the run lane | laps | `dbg gym run N` |
| the jump spot or the fall shaft | jumps, falls | `dbg gym jump N`, `dbg gym fall N` |
| the ring | blows in the skill's role, seconds of sparring | `dbg gym ring strike N` (a weapon skill, Hand-to-hand), `take N` (an armour skill, Unarmored), `block N` (Block); `dbg gym spar N` |
| the casting spot | casts | `dbg gym cast N` |
| the ring, shooting | shots | `dbg gym shoot N` |

Enter starts the station at once with those words, as if typed on the console, and prints them first after
`Gym:` (for 20 laps, `dbg gym run 20`), so the same run can be repeated by hand or in a macro; the log has a `menu length`
event with the skill and the words. Blows and shots need a partner at the ring: when none stands there, the
list box of `dbg spawn` opens first, and the one picked is put there with `dbg gym spawn ID` (printed as
well) before the station's words run. Seconds of sparring open the spar's own list to pick the partner (see
[Sparring](#sparring)). Escape in this box starts nothing: the player stays at the station, and the words
printed by the menu stay on the console, as before. Nothing of the box is held: each label is made into one
buffer as the box asks for it.

## The movement stations

Both run through the game's own movement, so every skill use is the game's: Athletics a use for each
second of running on the ground, Acrobatics a use for each jump.

- The run lane lies along the room's south side, from its start (-130 -80) to the end line at x 120.
  `dbg gym run LAPS` puts the player at the start facing the line and holds the forward key (as the key
  does) and the game's forced run (as a script's ForceRun does). At the end line the lap is logged and
  the player is recalled to the start: a teleport, logged as `return`, that trains nothing. Nobody walks
  back. The run ends after LAPS laps, or when the player has not moved forward for 3 seconds.
- The jump spot is at (100 80). `dbg gym jump TIMES` holds the game's forced jump (as a script's
  ForceJump does) until TIMES jumps are counted, or no jump came for 5 seconds.

The forced run and jump are given back as they were when the station ends (`dbg gym stop`, its count
reached, `dbg gym leave` or `dbg gym reset`). The log has a `move start` event, each `lap` and `return`,
and a `move end` event with the laps or jumps, the skill uses and the time, and a state row at both ends.

## The fall shaft

Acrobatics trains by falling as well as by jumping: in the original a landing that costs health and does
not knock the player down gives Acrobatics one use (Acrobatics_Fall). The fall shaft is a 64 x 64 opening
in the ceiling over the fall spot (40 96), walled up to 2,048 map units, so every drop the rule needs
fits: a knockdown at Acrobatics 100 takes a fall of about 7,700 original units (4 to a map unit).

`dbg gym fall [TIMES] [HEIGHT]` stands the player at the fall spot, then for each drop puts him over it at
the drop's height, a teleport logged as a `drop` event (nobody climbs), and the game's own fall takes him
to the floor. The height fallen, the health lost, the knockdown, the Health Damage sound and the skill
use are the game's, by the original's rule: nothing under `fFallDamageDistanceMin` (400 original units);
above it the damage grows with the height past 1.5 x Acrobatics + Jump and shrinks as Acrobatics rises
(`fFallDistanceBase`, `fFallDistanceMult`, `fFallAcroBase`, `fFallAcroMult`); the health lost is that
damage x (1 - 0.25 x the fatigue term); the player is knocked down when the damage is over Acrobatics x
the fatigue term, and only a landing without a knockdown trains.

- With HEIGHT (1 to 8,000 original units) every drop is from there.
- Without it the drops take turns: just over the lowest that costs health, the middle of the band, and
  just under a knockdown, worked out before each drop by the game's own fall rule from the player's
  Acrobatics, Jump and fatigue then. When every drop that costs health would knock the player down (a low
  Acrobatics when tired) the station says so and ends: no fall would train.
- A drop that would leave the player under a third of his health waits for a rest first: `dbg rest 8`,
  eight hours asleep as at the casting station (the game's clock moves on, and health comes back at 0.1 x
  Endurance an hour). At full health a drop is made unless it would cost all of it.
- God mode and `dbg vanish` hold a fall's damage, so the station is refused while either is on.

The station ends after TIMES landings, after three drops without a landing (a levitation, a slow fall or
water holds the player; each is a `fall stall` event), when a rest brought no health back within a
minute of its end, when the player dies, or with `dbg gym stop`, `dbg gym leave` or `dbg gym reset`. The log has a
`fall start` event (the drops asked for and, at the player's Acrobatics, the height from which a fall
costs health and the height of a knockdown), a `drop` event a drop, a `restore` event a rest, a `fall` row
a landing, and a `fall end` event with the landings, the hurt ones, the knockdowns, the skill uses and
the rests, and a state row at both ends.

## The log

`dbg gym log on [TAG]` opens `saves/gym-NNN.csv` in the game folder (the first free number; the
console prints the path) and writes, until `dbg gym log off`:

- a header of `#` lines: the format (`AWGYM1`), the engine version, the image's build stamp, the tag,
  the seed (`dbg gym seed SEED`, or the boot seed the console printed at start), the fight seed
  (`aw_combat_seed` as the log opens: set by `dbg gym seed` or `dbg combat seed`; 0: a new seed each fight), the Security settings, the
  class (its specialization and skills), the columns of every row kind;
- `try` rows: every pick and probe try, in the gym or out of it (mode `gym` or `world`): the tool, its
  quality and uses, the lock level, the trap, the trap cost, Agility, Luck, Security, the fatigue term,
  fatigue, the chance, the roll, the result and the copy in the hand (its own number; 0 for an item's
  only copy), so each copy's uses can be followed (logs of v0.0.74-dev3 and older have no copy column);
  the fatigue term and the chance to 9 decimals, the game's single precision values themselves (older
  logs kept 6 and 5, which show a chance a float's step above 0, a roll, as 0);
- `skilluse` rows, apart from the tries (the game raises Security on a success only): the skill, the
  use type, the skill and its progress before and after, a raise;
- `event` rows: enter, arrive, leave, back, reset, give, ditch, spawn, despawn, menu, the workout's start
  and end, a movement station's start, laps, returns and end, the casting station's start, restores and
  end, the ring's and the shooting line's start, stalls, partner resets and end, the spar's start, how each
  round's fight began (`spar fight`, `spar order`), its rounds, restores and end, the menu's length box
  (`menu length`), the fall shaft's start, drops, restores, stalls and end, a trap sprung or disarmed, the
  box opened, a load;
- `cast` rows: one a roll of the player's cast (any cast while the log is on): the school, its skill, the
  spell, its cost, the chance, the roll, the result and the magicka left, before its skill use;
- `blow` rows: one a melee blow between the player and an actor, either way (any blow while the log is on,
  the ring's and others): the attacker and the victim (`you` for the player, else the record id), the
  attack type, the attacker's weapon skill (Hand-to-hand without a weapon, -1 for a creature striking with
  its own attacks), the swing's
  strength, the hit chance and its roll, the block chance and its roll (-1 when no shield faced the blow),
  the outcome (`miss`, `blocked`, `fatigue` or `health`), the damage, a critical hit, a knockdown, a blow
  of no effect (a normal weapon against a full resistance), whether the victim carries a shield, and the
  victim's health and fatigue after it; written before the blow's skill uses;
- `fall` rows: one a landing the game judges (any landing while the log is on: the fall shaft's, a jump's,
  a fall anywhere; none in water or in god mode): the height fallen in original units, Acrobatics, the
  Jump magnitude, fatigue and its maximum, the health lost, a knockdown, and the health before and after
  it; written after the hurt and before the landing's skill use;
- `shot` rows: the player's shots (any shot of his while the log is on, the shooting line's and others),
  each at its moments: `loosed` when it leaves (the weapon, its skill and the draw's strength), `rolled`
  when it strikes an actor in a fight and its hit is rolled (the target's record id, the hit chance and its
  roll, the outcome `miss`, `fatigue` or `health`, the damage, a critical hit, a shot of no effect, the
  target's health and fatigue after it; written before its skill use) and `stopped` when it ends without a
  roll (on the floor or a wall: `world`, on nothing, or on something that is not an actor in a fight); a
  shot cleared in flight (far away) has no end row;
- `state` rows: the level, the attributes, the skills, the Security progress and a checksum, at the
  log's start, entering, leaving, coming back, at each workout's and station's start and end, at each
  round of a spar, on `dbg gym state`;
- at `log off` an end line with the last checksum and the line count.

Rows are written to the file as they come and flushed once a frame. The log holds the character's
numbers and the game's, nothing about the player or the machine, so a tester can send it.

## The casting station

The magic schools train by casting, as in the game: a spell cast with success gives its school one use
(Spellcast_Success), a failed cast gives none. `dbg gym cast TRIES [rest or potion ID]` puts the player at
the casting spot (100 -20, facing the east wall) and casts the selected spell TRIES times through `dbg
cast now`: the game's own cast, with its refusals, its roll at the release and its skill use. The spell is
the one selected in the magic window or with `dbg cast spell N`; the gym picks none itself. One cast at a
time: the next goes once the roll was seen and the cast's own one-at-a-time lock is over.

When the magicka runs short of the spell's cost it comes back the game's way before the next cast:

- `rest` (the default): `dbg rest 8`, eight hours asleep, as the rest window gives them; the game's clock
  moves on by those hours;
- `potion ID`: a gym copy of the potion ID (a restore magicka potion of the game, given as a gym copy)
  drunk through `dbg consume`, the inventory window's Use.

Every roll is a `cast` row of the log (school, school skill, spell, cost, chance, roll, result, magicka
left), written before its skill use; every restore is a `restore` event; the end event counts the tries,
the successes, the skill uses and the restores. The station ends after TRIES rolls, when no cast went off
three times running, when the magicka did not come back, or with `dbg gym stop`, `dbg gym leave` or
`dbg gym reset`.

## The ring

The ring trains the fighting skills by blows, one role at a time, with nothing left to chance but the
game's own rolls. First a partner: `dbg gym spawn ID` puts any person or creature of the game at the ring
(see [Spawning](#spawning)). Then `dbg gym ring ROLE [BLOWS]` puts the player back at the ring facing along
the room and the partner 30 map units in front of him, facing him, starts the partner's fight with the
player (its console line names the ring as the cause) and holds both in place:

- the partner makes none of its own choices: no chase, no flee, no spell, no shot, no step aside after a
  miss; it stands, turns to the player, and does only what its role asks;
- the player stands at his spot; the station presses only the keys the role needs, as a player would.

The roles:

| Role | Who strikes | What it trains | Gear |
| --- | --- | --- | --- |
| `strike` | the player, with the attack key held to the blow (a full swing), weapon or fists made ready first (`dbg ready`) | the weapon's skill, Hand-to-hand without one | a weapon kit, or `handtohand` for the fists |
| `take` | the partner, whenever the player is within its reach and its attack is ready again | the armour skill of the piece struck, Unarmored for an empty slot | an armour kit, or `unarmored` |
| `block` | the partner, the same way; the player holds the block when the game's held block is on (`aw_combat_block 1`) | Block | the `block` kit's shield and a one-handed weapon |

Everything else stays the game's: the hit chance and its roll, the damage, a fist's fatigue blow and the
knockdown, the block chance (the partner blocks the player's blows by the game's own roll when it carries
a shield), the armour's share and its wear, the hit recovery and the getting up. A partner that is knocked
out or worn under a quarter of its health, or, in `strike`, killed by the player's blow, is not healed:
between two blows it is taken away and a new one of the same id is spawned in its place (a `partner reset`
event with the numbers it had). A partner that lies dead when a station starts (the last blow or shot of
the station before killed it, and that station ended on its count) is put back the same way first, so the
next station starts against a living one (up to v0.0.74-dev9 the next station refused it: "its fight did
not start"). The station ends after BLOWS blows of its role, when the player's health
falls under a third of its maximum (rest, then go on), after three stalls in a row (a press of the attack
key without a blow, or no blow of the partner for 8 seconds), when the partner dies in `take` or `block`
or after twenty partner resets, or with `dbg gym stop`, `dbg gym leave` or `dbg gym reset`. With the
inspect HUD on (`dbg hud on`), the strike ring plays the attack button as the automated fight does: its
presses reach the hands and nothing is pinned. Its own `dbg ready`, and an automated fight or autoheal that
starts and ends while it runs, leave it the button (up to v0.0.74-dev2 its `dbg ready` took the button
back, and every press of the ring was a pin). While the ring runs the view is kept on the partner's
centre of mass by the one aim rule of the automated aims (a person at three quarters of its drawn
height above its feet, by its race's height and its own scale; a creature at the middle of its drawn
body), turned and tilted every frame as
`dbg aim follow` keeps it: a small creature below the view is looked down at, so the crosshair and the
blows are on it. A partner that strikes no blow in reach (a passive one, or one with a bow or a thrown
weapon) is refused for `take` and `block`. Marksman trains by shots, not blows: see
[The shooting line](#the-shooting-line).

Every blow is a `blow` row of the log, the ring's and any other; the ring's start and end events name the
role, the partner, the blows, the hits, the blocks, the misses, the skill uses and the partner resets.

## The shooting line

Marksman trains by the player's shots, as in the original: a shot that strikes an actor and gets past the
hit chance gives Marksman one use (Weapon_SuccessfulHit, use type 0, worth 1 by the masters' Marksman
record), with damage or without it (a hit of no effect trains too); a shot that misses gives none, and a
shot that strikes no actor (the floor, a wall) gives none (OpenMW's `combat.cpp`, projectileHit, lines
224 to 276: the miss returns before the use, and the use is the player's only, inside the actor test). A
shot is never blocked.

`dbg gym shoot [SHOTS] [bow|crossbow|thrown]` is the ring with shots: the one last spawned with
`dbg gym spawn` stands 30 map units in front of the player, held in place as in the `strike` role (it
makes none of its own choices and turns to the player), and the player shoots it SHOTS times (10 by
default). The shot is the game's own: the station presses the attack key, as a player draws, and lets it
go when the shot leaves; the round spent, the flight, the hit chance by Marksman, the damage by the draw
and the armour, the round kept by the one struck and the skill use are the game's. With a word, the
marksman kit's bow (and its arrows), crossbow (and its bolts) or thrown weapons are put on first by the
game's own equip rule (`dbg gym give marksman` gives them; the station refuses when they are not
carried); without one the weapon in the right hand shoots, and it must be a bow, a crossbow or a thrown
weapon with a round for it. The weapon in hand is found by the game's own test, the one its attack key
asks before it shoots (the right hand's item), and the fight takes it as the original does: its skill
(Marksman), its damage added to the round's by the draw, its condition (a bow and a crossbow wear with
each shot; a thrown weapon keeps none) and its weight in the fatigue a shot costs. As in the ring, the
view is kept on the partner's centre of mass.

A partner killed by a shot is put back as in the `strike` role: it is taken away and a new one of the same
id is spawned in its place, and the line goes on against it at the same 30 map units until SHOTS shots are
rolled. Its fight starts in the next frame, before the game has stood it up (a spawned person or
creature gets its box a tenth of a second after its spawn); the game's fight stands it up first (see
[Combat](COMBAT.md)), so the shots strike it as they struck the first. Up to v0.0.74-dev4 the fight held
it without a box for the rest of the line: every shot after the first kill passed through it and stopped
short at the floor (the gym, interior of the base game, at the ring: local -60 80 16, facing east 090, the
view tilted 33 down at a mudcrab), so a line of ten bow shots ended after one.

The station ends after SHOTS shots rolled on the partner, after three shots in a row that ended without a
roll on it (one that stopped short, at the floor or a wall, or one cleared in flight), after three presses
of the attack key without a shot (no round left, or the hands not ready), or with `dbg gym stop`,
`dbg gym leave` or `dbg gym reset`; the other ends are the ring's (the player's health, the partner's
resets). At its end the line lets the partner's fight go; an aggressive partner starts it again on sight,
and no further shot leaves (up to v0.0.74-dev4 that new fight took the last swing, still playing out, as
a new one, and one more arrow left at no draw, not counted; the same happened after a partner was put
back, and with any first blow that starts a fight: see [Combat](COMBAT.md)). Every shot is a `shot` row
of the log; the start and end events name the shots, the hits, the misses, the shots that stopped short,
the ones lost in flight, the Marksman uses apart from the other skill uses, and the partner resets. Every
Marksman use of the line is a hit of its own (a miss and a stop train none); the other uses are the
partner's, a blow of its that was already under way when the line began, on the player's armour or
Unarmored.

## Sparring

`dbg gym spar [ID] [SECONDS] [rounds R] [death]` is a free fight at the ring: the player and one person or
creature, both moving and fighting as in play. Nobody is held and the station presses no key: the partner
makes all of its own choices (its weapon, its spells, chasing, fleeing), and the player fights it by hand or
from a macro. Everything is the game's own combat, with the fights' rolls on the fight seed
(`dbg gym seed`), so a seeded spar repeats as far as the player's own moves do.

Without ID the list box of `dbg spawn` opens with its Hostile and Not hostile buttons (see
[Spawning](#spawning)); the one picked runs the spar's own words, printed on the console as they run
(`dbg gym spar mudcrab 60`). With ID the spar starts at once: the player is put at the ring, the ring's last
partner is taken away and the new one is spawned 30 map units in front of him, its script off as every
spawn in the gym.

How its fight starts: a partner that attacks on sight (the Hostile button's rule) gets 3 seconds to start
its own fight; one that does not, or has not by then, is put in combat with the player as a script's
StartCombat puts it (the script function's own order and fight, named "the stats gym's spar" as its
cause). Which of the two happened is a `spar fight` or `spar order` event of the log, so a hostile record
that never attacks on sight shows there.

The length: SECONDS seconds of the game's time (1 to 3,600; it stops while the console or a window is open)
or R rounds (1 to 100), whichever comes first; 60 seconds when neither is given, and an hour at most for a
spar by rounds alone. A round ends when a side falls under a third of its maximum health, the ring's own
line. Neither side dies in a spar unless `death` is given: then a round ends only at a death. One blow
larger than the health left above the line can still kill (the line is looked at every frame, and a blow
lands whole): a dead player ends the spar, a dead partner ends the round.

Between rounds the partner's fight is stopped as StopCombat stops it, a new one of the same id stands in its
place, and the player's health, magicka and fatigue are given back by `dbg restorestats`' own path. The
partner is spawned anew rather than healed because an actor's health has one writer in the engine, and a
new spawn starts from its record whole (health, fatigue, magicka, no spell effect left over), as the ring
puts a worn partner back. A rest would move the clock eight hours a round and is refused with an enemy near.

The spar ends on its time, on its rounds, with `dbg gym stop`, `dbg gym leave`, `dbg gym reset` or by
leaving the gym; the partner's fight then stops and the partner is taken away (a hostile one would fight
on). The log: `spar start` (the partner, its stance, the length, both sides' health), `spar fight` or
`spar order` for each round, a `round` row at each round's end (its number, its time, the blows each way,
both sides' health and who fell), `spar restore` when the next round stands, and `spar end` (the rounds,
the time, the blows each way, both sides' health and why it ended); every blow is a `blow` row, as
everywhere. The reference model judges the spar as a station of its own (see
[The reference model](#the-reference-model)).

## The reference model

`tools/gym_reference.py check LOG --masters Morrowind.esm Tribunal.esm Bloodmoon.esm` reads a log and
works out what every row should have been from the game's records (the settings, the skill's use values
and specialization) and the class in the log's header. It never calls the engine. The verdicts:

- integrity: the header, the rows, the end line's count and checksum;
- mechanical, exact: each try's fatigue term and chance from its logged inputs, its result from its
  roll. The chance is worked out in single precision, each step rounded as the game rounds it, since
  near 0 the rounding decides whether a lock is too complex (chance at most 0) or rolled: Agility 30,
  Luck 40 and Security 6 with an apprentice's pick at a level 20 lock, rested, give exactly 0. A try
  whose logged chance or rule's chance is within 0.001 of 0 is classed by the rule's chance; when the
  fatigue term's logged digits leave it either side of 0 (older logs), the try is counted undecided
  and either result stands. Then one use spent a try, one skill use for each success and none
  otherwise, each skill use's progress gain and raise. Each pick and probe copy is followed by its own uses, as in the original: a
  copy put away partly used keeps its uses and may come back after other copies and tools, a copy is
  gone with its last use, and a copy taken from a stack has all its uses. With the copy column a copy
  is followed by its number (it must come back with exactly one use less than at its last try); in an
  older log by its uses (the next copy has all its uses or exactly those of a copy put away earlier);
  a loaded game starts the account again;
- statistical: the successes against their expectation over the tries with a chance between 0 and
  100, per mode and tool, within 3.29 standard deviations;
- persistence: the state the player left with equals the state he came back with and the state rows
  after it (for example after a save and a load in the world); a reset gives the entry state back; the
  arrival in the gym has the entry state and the health he entered with;
- gym = world: the same rules over the tries in the gym and at a real lock;
- stations: a verdict per station, printed as a `GYM STATION` line each. Security: its tries, as above.
  Run: between a run's start and end, only Athletics run uses; each lap followed at once by its recall
  to the start and a recall only after a lap, so the way back trains nothing; a run of laps with at least
  one use. Jump: only Acrobatics jump uses, as many as the jumps counted. Cast: each cast's result from
  its roll (a roll 0 to 99 at or over the chance cut to a whole number fails, unless the chance is 100 or
  more), a successful spell followed by its school's use and a failure by none, and the successes against
  their expectation (|z| at most 3.29). Ring: between a ring's start and its end, each blow's outcome from
  its rolls (a roll 0 to 99 at or over the hit chance misses; past it a block roll under the block chance
  blocks; otherwise the blow lands), and right after each blow exactly the skill uses the original makes,
  each of use type 0: the player's blow past the hit chance trains its weapon's skill (Hand-to-hand
  without one), blocked or of no effect too, since the original counts the hit before the block and the
  resistance are weighed; a blow on the player that his shield blocks trains Block; one that lands with
  health damage trains an armour skill or Unarmored; a fist's fatigue blow on the player trains none. No
  skill use without its blow; the hits and the blocks against their expectation (|z| at most 3.29 each).
  Fall: every `fall` row's health lost and knockdown worked out again from its height, Acrobatics, Jump
  and fatigue by the original's rule (the five fall settings read from the masters; without them the
  station is UNVERIFIED), the health after it the health before less that, and right after it the
  Acrobatics fall use exactly when the landing costs health without a knockdown, never otherwise; no fall
  use without its landing (inside a run or jump station's window the uses are that station's to judge);
  between a fall start and its end each drop followed by its landing from the drop's height (within 4
  original units: the way up is a teleport, never a climb), no other skill trained, and the end's counts
  those of the window. Shoot: every `rolled` shot's outcome from its roll (a roll 0 to 99 at or over the
  hit chance misses, otherwise it hits; never blocked), the shot of a bow, a crossbow or a thrown weapon on
  the shooter's sheet (a shot with none there was rolled as the fists, not by the weapon) and of
  Marksman, and right after it its skill's use 0 exactly when it hit (of no effect too), none after a miss
  and none after a `stopped` shot; no Marksman use without its shot (inside the shooting line no skill use
  at all without one); between the shooting line's start and end each shot loosed ended, or was logged
  lost, before the next, and the end's counts those of the window; the hits against their expectation
  (|z| at most 3.29). Spar: between a spar's start and its end, each blow's outcome from its rolls and the
  skill uses right after it the original's, by the ring's rules; a use only a melee blow makes (Block, a
  melee weapon's skill, Hand-to-hand) never without its blow, the player's other skills free as in play;
  each `round` row numbered in turn, its blows each way those since the round began, the side it names as
  fallen under the line by its own health numbers and the other not (the log's whole numbers decide only
  when they are more than half a point from the line; at a death only, with `death`); the end's rounds and
  blows those of the window, an end on the rounds only after as many rounds as were asked, an end on the
  time only after as many seconds.
  Each station's skill uses are checked by the progress rule above. A station without rows is
  UNVERIFIED; a failing station fails the log.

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
look-up, an item read, the frame, an arrival, a key, a landing, a shot) tests one pointer that stays empty until the gym is
used: the visit's hooks (the spawn's among them: one pointer test a `dbg spawn`) are set while a visit lasts, the try, skill-use, cast, blow, landing and shot observers (one pointer test a cast that rolls, one a melee blow, one a landing the game judges, one when the player's shot leaves and one at its end) and the frame's
work while a workout or a station runs or the log is on; the ring's hold (one pointer test a fighter's
think) only while the ring runs. The menu's labels (35 rows of 40 bytes) are held
only while it is open; its length box holds none (each label is made into one 40-byte buffer as it is
asked for). The stances of `dbg spawn`'s list are one byte a row, made when Hostile or Not hostile is first
pressed and freed with the list. The spar and the length box add about 250 bytes to the gym's state, which is
about 2 KB (its code and help text apart); no file is opened, and no kit table is kept: the kits are a file
on the disk.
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
- More training types (the slope station) and kits for them.
- The stations are not a page of the confirmed look book yet ([LOOKBOOK.md](LOOKBOOK.md)): the book lists
  the page to write, and it is written once a workout has passed in play and been confirmed, its logged
  run then the baseline that a change to the rules it goes through must pass again.
- The kits are given from the console only; there is no kits menu in the gym yet. There are no kits for
  the magic schools, for Enchant or for the stealth and speech skills beyond Security, and the alchemy
  kit gives apparatus only, no ingredients.
- The `block` kit gives the weapon kit's light and heavy shield; a medium shield is in the
  `mediumarmor` set only.
- The kits in play (worn pieces, refusals for a beast race, the sounds and the effect of `cond N` on
  the armour rating and on a weapon's damage) are checked by the source tests, not yet in a running game.
- A spawn in the gym (its place at the ring, its script off, its removal on leaving) is checked by the
  source tests, not yet in a running game.
- The menu and the movement stations are checked by the source tests, not yet in a running game; the
  reference's per-station verdicts are checked on logs made by the rules and on broken ones, not yet on a
  log of the game.
- The fall shaft is checked by the source tests, by the movement test (`tests/aga_jump_test.c`: the
  player put 300, 460, 800 and 1,300 original units over the floor at Acrobatics 35 lands from exactly
  that height, with the original's health loss, knockdown, sound and use), by the compiled room (the
  standing player fits up the shaft to the highest drop) and by the reference on logs made by the rules
  and on broken ones; not yet in a running game. Whether `dbg rest` is allowed in the gym's room is to be
  seen in play, as for the casting station.
- In god mode the original still gives a fall that costs health and does not knock down its Acrobatics
  use (only the damage and the knockdown are held back); the game here judges no landing in god mode. The
  fall shaft is refused in god mode, so its logs are not touched by it.
- The casting station is checked by the source tests, not yet in a running game: whether `dbg rest`
  is allowed in the gym's room and how many hours a cheap spell needs are still to be seen in play.
- The ring is checked by the source tests and the reference on logs made by the rules and on broken ones.
  It first ran in a game in v0.0.74-dev1, against a mudcrab: strike with a long blade and with the
  werewolf's claws, take in light armour, block with a shield; the ring station of those logs passes the
  reference. Whether the partner stands where it is put on every floor, and the reach at 30 map units for
  every other weapon, are still to be seen in play. The partner is the game's own record
  with its script off, not a gym copy of it. The slope station is not built yet.
- The shooting line is checked by the source tests, by the combat test (`tests/aga_combat_test.c`: 30
  arrows at Marksman 50 at an actor, each seen loosed and then rolled before its use, a use for every hit
  and none for a miss, and an arrow at the floor seen stopped, with no use) and by the reference on logs
  made by the rules and on broken ones. Its first run in a game, in v0.0.74-dev3, refused the kit's bow in
  hand: the station, and the fight's sheet of the player, held melee weapons only, so every ranged weapon
  in hand was missed and the player's own shots were rolled as the fists (Hand-to-hand, no damage of the
  weapon). Both now take the right hand's bow, crossbow or thrown weapon (the native inventory test
  `tests/aga_ammo_slot_test.c` reads the sheet with each in hand and runs the shot's own rule on it:
  Marksman, the weapon's and the round's damage, the wear and the fatigue); a shooting line in a running
  game is still to be seen. Whether every shot of the kit's bow, crossbow and thrown weapons reaches the partner at
  30 map units, and how a creature's small body takes the aim, are to be seen in play. A shot while
  `dbg vanish` is on strikes no one and is not logged; a shot cleared in flight has no end row and is
  counted as lost by the station.
- The spar, the Hostile and Not hostile buttons and the menu's length box are checked by the source tests,
  by the native rule tests (`tests/aga_gym_rules_test.c`: the spar's words, its length, a round's end at the
  line and at a death, its end by rounds and time, the length box's kinds, rows, labels and words;
  `tests/aga_dbgspawn_test.c`: the stance of known records by the engine's rule) and by the reference on logs
  made by the rules and on broken ones; not yet in a running game. Whether each partner's fight starts on
  sight or by the order, how the player's restore between rounds shows on screen, and whether a partner
  killed by one large blow in a spar without `death` counts as a crime are to be seen in play.
