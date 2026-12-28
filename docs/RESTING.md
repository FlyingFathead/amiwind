# Resting and waiting

_Last updated with AmiWind v0.0.77-dev4 (27 December 2026)._

<!-- contents start -->
## Contents

- [Rest or wait](#rest-or-wait)
- [Where you can sleep](#where-you-can-sleep)
- [Beds](#beds)
- [When the window will not open](#when-the-window-will-not-open)
- [What the hours do](#what-the-hours-do)
- [The level-up after a rest](#the-level-up-after-a-rest)
- [Interrupted in the wilderness](#interrupted-in-the-wilderness)
- [The Dark Brotherhood in your sleep](#the-dark-brotherhood-in-your-sleep)
- [Resting and waiting from the debug console](#resting-and-waiting-from-the-debug-console)
- [Resting after a fight](#resting-after-a-fight)
- [How each rest ended](#how-each-rest-ended)
- [Rules followed and what is not in yet](#rules-followed-and-what-is-not-in-yet)

<!-- contents end -->

Since v0.0.59 the T key and the game's beds work as in the original game. The rules are the original's, written
independently; the OpenMW engine (0.51) is the reference used to check them. Every number and every line on screen
comes from your own game files when the image is built (`levelup/rest.txt`, written by `tools/prepare_levelup.py`).
The rules themselves are in `engine/aga/src/aw_rest_rules.c`, the window in `engine/aga/src/aw_wait.c`.

## Rest or wait

The T window lets you pass 1 to 24 hours (arrow keys, Enter). It opens in one of two modes:

- **Rest** where you may sleep. Health, magicka and fatigue come back over the hours, a wilderness rest can be cut
  short, and a level-up that is due follows a rest. When health or magicka is below full, **Until Healed** (H)
  rests exactly as long as it takes to fill both.
- **Wait** where sleeping is not allowed. The window shows the game's line that resting here is illegal. Only the
  hours pass: fatigue comes back, health and magicka do not, and no level-up follows.

## Where you can sleep

Each cell of the game says whether sleeping without a bed is allowed. Towns are marked: the town cells of Seyda Neen,
Balmora, Pelagiad, the Vivec cantons and the other settlements give Wait, while the outskirts around them and the
wilderness give Rest. Most interiors with an owner (shops, houses, inns, temples, guild halls) give Wait; caves,
tombs, ruins and mines give Rest. The mark is read per cell, never per town name.

## Beds

Using a bed runs the bed's own script, which opens the window with that bed. A bed you may use always gives Rest,
even inside a cell where sleeping is otherwise not allowed:

- an unowned bed, or your own;
- a bed in a room you rented (the innkeeper's rent sets a game variable named on the bed for the rest of that day;
  the bed is yours while that variable is not 0, as in the original; since v0.0.75 the variable the game's scripts
  set is the one read, before which a rented room's bed stayed its owner's);
- a guild bed, when you are a member at the rank the bed asks for.

A bed that belongs to someone else does not open the window: the game's line says it is not your bed. (Using it is a
trespass in the original; the crime itself comes with the crime rules.) A bed also lets you rest where the ground is
uneven, but not in water or with enemies near.

## When the window will not open

- On water or in it, in the air (jumping, falling, levitating, flying): the game's line that you can only rest on
  solid ground. A bed lifts the air rule, not the water rule.
- With enemies near: the game's line that you cannot rest with enemies nearby. Both lines can show together. An enemy
  is a person or creature within 7,168 units of you (the original's actors processing range, 1,792 units in the
  engine's own scale, the whole distance up and down included, 7,168 itself counted), alive, and not a pure water
  creature (one that only swims, such as a slaughterfish, never counts, even while it fights you), who either:
  - fights you, also while it flees from you (its fight goes on through the flight), or
  - would attack you by the original's rule (since v0.0.75), whether or not they have seen you: not a follower of
    yours, not one that cannot move or is calmed, and whose Fight + 20 - 0.005 x the distance + 0.2 x (50 - their
    disposition), the sum after the Fight rounded toward zero, reaches 100 (a creature's disposition counts as 50; a
    flier's or a swimmer's distance is measured level; a werewolf's form adds 100 for a person). So a Fight 90
    creature keeps you from resting within 2,000 units, a Fight 85 one within 1,000, a Fight 100 one within 4,199,
    behind a wall or while you are invisible too.

  The same rule holds for T, for waiting and for a bed, and for `dbg rest`, `dbg wait` and `dbg levelup rest`. Since
  v0.0.76 a fight farther away than 7,168 units no longer stops a rest or a wait, nor does a pure water creature's
  fight; before, any fight with you did, at any distance. The console names the nearest enemy on its own line: a
  fighter as `Rest refused: enemies near: NAME (reference R, fighting you at D units)`, else the nearest who would
  attack as `NAME (reference R, Fight term T at D units)`, D in the original's units.
- Before your character is registered at the Census Office: nothing opens.
- In a cell where sleeping is illegal, among them the Census and Excise Office itself (since v0.0.61-dev3): the
  game's line, and the window offers Wait only.

Seen in game on the v0.0.67-dev3 image (19 November 2026, 32 MB of Fast RAM in the emulator, the Bitter Coast, level 40,
walking): the T window opened as Rest, a 12-hour rest that ran its full length opened the level-up box, and a cut rest
did not (see [below](#interrupted-in-the-wilderness)). Not yet seen in game on a numbered build: Until Healed after
damage.

## What the hours do

Since v0.0.67 (fixed in source, still to be seen in play) the hours pass over the following frames, as in the original: about sixty hours a second, at least one
each frame, with the window showing how many have passed. No key stops them. While the hours of a rest pass, the
game's scripts see the player asleep (GetPCSleep), so the scripts that wait for a sleeping player run: the Dark
Brotherhood attack of Tribunal, the vampire and werewolf scripts of Bloodmoon, the dream lines of the main quest. A
script that wakes the player (WakeUpPC) stops the hours there: the hours already passed count, no level-up follows,
and an interruption planned for that rest still comes. Before v0.0.67 all the hours passed at once when Enter was
pressed, and a script never saw the player asleep.

Hour by hour the clock moves, and with it the sky and the weather, the magic items recharge and your spell effects
run out as they would over that time. Each hour counts as 3,600 / time scale seconds of effect time (120 at the
game's time scale 30). Since v0.0.75 the same goes for the effects on every person and creature near you, as in
OpenMW (`Actors::rest`). That covers a Calm or a Frenzy on them, a damage over time, and a summoner's summon, which
goes when its effect ends. "Near" is OpenMW's actors processing range: the `actors processing range` setting of its
`settings-default.cfg`, 7,168 units by default, 1,792 units in the engine's own scale. An actor farther away keeps its
effects as they were, and a dead one loses them. The other paths that pass hours age effects the same way: a training
session (two hours, awake), a paid ride (its hours, asleep) and a jail stay (its days, asleep). Before, only your own
effects aged, so a summoner calmed for twenty seconds was still calmed, and his sixty-second summon still fought,
after a training's two hours. The others' fatigue does not come back over the hours, nor do their packages move on in that
time. After the hours, by the game's settings:

| | Rest | Wait |
| --- | --- | --- |
| Health per hour | a tenth of Endurance | nothing |
| Magicka per hour | fRestMagicMult (0.15) x Intelligence; nothing under stunted magicka (the Atronach) | nothing |
| Fatigue per hour | (fFatigueReturnBase + fFatigueReturnMult x (1 - load)) x fEndFatigueMult x Endurance x 3600, which in practice fills it within an hour | the same |

Load is what you carry over what you can carry (fEncumbranceStrMult x Strength). A fatigue raised above its maximum by
an effect is left as it is. Each stat stops at its maximum.

## The level-up after a rest

When a level-up is due (see [Levelling](CHARACTER_CREATION.md#levelling)), the level-up box opens after a rest that
ran its full length. A wait never opens it, and neither does a rest cut short: the level-up stays due for the next
full rest.

## Interrupted in the wilderness

A rest outdoors, in a region that has a list of creatures that disturb sleepers (the Bitter Coast, the Ascadian Isles,
the West Gash, the Ashlands, Red Mountain and others), can be cut short. When the rest starts, a die with as many
faces as hours is rolled; a roll under fSleepRandMod (0.25) x the hours means the rest stops after the hours minus
int(fSleepRestMod (0.3) x the hours), with the game's line that your rest has been interrupted. Rests of three hours
or less are never interrupted; an eight-hour rest is cut after six hours one time in four. Interiors and towns are
never interrupted this way.

Measured on the v0.0.67-dev3 image (19 November 2026, 32 MB of Fast RAM in the emulator, Bitter Coast, cell -2,-8): of
14 twelve-hour rests, 2 were cut, each after 9 hours (12 minus int(0.3 x 12) = 9), against the rule's chance of one in
four. A cut rest opened no level-up box and no creature was placed beside the player (the nearest wild creature, a
mudcrab, was about 1,550 units away) and no line was shown beyond the game's own
([REST-CUT-NO-CREATURE-67](bugs/REST-CUT-NO-CREATURE-67.md)).

Since v0.0.67 (fixed in source after that image, still to be seen in play) the creature comes too: when the rest
stops, one creature of the region's list, picked at your level by the game's rule for levelled lists, appears 220 units
in front of you (the next direction when that way is blocked or, since v0.0.77, when someone stands there; with all
four taken a ring of spots around you), facing you, as the game makes it: its stats, its
behaviour (a hostile one attacks) and its script. The builder puts the 13 regions' lists (Vvardenfell's nine and
Solstheim's four) into the actor table; every one of the 133 creatures they can give has a model in the build. The
interrupted line is also written to the console log. The creature stays while the area is loaded; leaving the area or
loading a save does not bring it back, where the original keeps it in its cell.

### The roll

On the v0.0.67 release image (19 November 2026, 32 MB of Fast RAM in the emulator, one Bitter Coast spot, a fresh
session) 7 of 8 twelve-hour rests were cut after 9 hours, and the ninth rest of that session carried a planned cut
too: 8 of 9, where one in four gives that about once in 9,000 sessions. The rule, the cut hour and the settings in the
image (fSleepRandMod 0.25, fSleepRestMod 0.3) were right. The roll came from the C library's random number generator
(`rand()`), which nothing seeded: every boot started the generator from the same state. The generator itself is a good
one (the toolchain's newlib: a 64-bit state, and a remainder by 12 of its output cuts one time in four over any long
run), so the eight draws of that session cannot be explained by the generator's bits, and the log held no count of
draws to replay them.

Since v0.0.67 (in source after that image, still to be seen in play):

- the game's random numbers start from the machine's clock once a boot (the console's `Random: boot seed N` line), so
  a new session no longer repeats the last one's rolls; the first fight's dice (the per-encounter seed) and the
  scripts' Random start from it too. `aw_seed N` still sets the generator for a test, and `dbg combat seed N` a
  fight's dice;
- every roll that decides a game outcome (this one, alchemy, casting, persuasion, the dialogue's random choice,
  voice and idle picks, spell magnitudes, the scripts' random(), monster moves) takes its number from the generator's
  top bits, one draw each, as before, so the same rule holds whatever C library a build links;
- each rest that a sleep list can cut writes its roll to the console log, cut or not: a cut rest's line `rest: Your
  rest has been interrupted. (after 9 of 12 h, sleep list ex_bittercoast_sleep)` is followed by `rest: roll 1 of
  0..11, a cut below 3`, and a rest that runs its hours writes `rest: not interrupted (12 of 12 h, sleep list
  ex_bittercoast_sleep; roll 7 of 0..11, a cut below 3)`, so the cut rate of a session is counted from its log;
- a game recording and its replay still draw the same numbers: the recorder sets the generator every frame from the
  recording's own seed, and the scripts' Random from it at a load inside the recording.

## The Dark Brotherhood in your sleep

With Tribunal, the game's own script for it may send a Dark Brotherhood assassin while you sleep: the script waits for
the player's sleep, rolls its chance, wakes you, places an assassin matched to your level beside you and marks the
attack, and the journal entry that follows starts Tribunal's main quest. The scripts that wait for the player's sleep
run since v0.0.67 (seen in play on v0.0.67, 19 November 2026;
[GETPCSLEEP-NOT-CARRIED-OUT-67](bugs/GETPCSLEEP-NOT-CARRIED-OUT-67.md), closed in v0.0.72-dev2); before that the
script's test never held and no attack came.

To test it without waiting for the roll, `dbg dbattack` in the debug console, where the rest window offers Rest, starts
an eight-hour rest on which the script attacks for certain: only its random roll is made sure for that one rest, and
everything else is the script's own path. The console names each step and its number; a step that fails says FAILED
and why, and the script's own exclusions (an attack already made, the Census and Excise Office, its odds spent after
earlier attacks) are reported as the step where it stopped. Nothing of it is saved.

## Resting and waiting from the debug console

`dbg rest HOURS` (1 to 24) rests as the rest window does, without the window (v0.0.73): the window's own code opens,
with the same refusals and the same lines on screen (water or the air, enemies near, rest not unlocked yet), then the
same Enter: the wilderness roll, the hours over the frames with the player asleep for the scripts, health and magicka
while asleep, fatigue, the interruption and its creature, and the level-up box after a full rest when it is due.
`dbg rest HOURS bed REFERENCE` rests in that bed as using it does (someone else's bed is refused with the game's line).
Since v0.0.76 the player must stand within the use reach of the bed, as for the use key: the activation distance (48
map units), more with Telekinesis, measured from the eye to where the line to the bed's middle meets its box. From
farther away the command is refused
with the distance and names the walk there (`dbg goto ref REFERENCE walk`); within it a line gives the distance before
the rest starts. In the assisted lane (`dbg lane assisted`) no reach check is made, and the line says so. Before
v0.0.76 a bed anywhere on the map could be used.
Where the window offers only Wait (a place where sleeping is not allowed, the werewolf form) `dbg rest` is refused with
the window's own line and changes nothing; `dbg wait HOURS` waits there.

`dbg rest healed` (and `dbg rest healed bed REFERENCE`, v0.0.77) rests as the window's Until Healed does: the hours
are the window's own count for it (the hours until health and magicka are full at the rates of the rest), and they
pass as above, with the same refusals, roll and level-up. Where health and magicka are already full the window offers
no Until Healed, so nothing passes and the line says so (`dbg rest: OK: nothing to heal: ...`).

`dbg wait HOURS` waits as the window's Wait does: fatigue only, no roll, no level-up. Where the window would offer
Rest, `dbg wait` waits all the same, which the window itself does not offer; its result line says it was a debug
intervention.

Both print the health, magicka and fatigue before and after, the hours that passed, how the rest ended (all its hours,
cut by the roll, woken by a script, or stopped when other code closed the window), the frames the scripts saw the
player asleep, and the sleep scripts' outcome:
how many times a script woke the player and placed something, and for Tribunal's Dark Brotherhood script whether it
ran, its roll and its chance (`sleep scripts: dbAttackScript rolled 37 of 0..99 (1 draw), chance 20 (20 for level band
1, less 0 for earlier attacks): over it: no assassin this sleep`), or why it did not roll. The last line is `dbg rest:
OK (...)` or `dbg rest: REFUSED: ...`, so a scripted run reads whether it ran. Nothing of it is saved.

## Resting after a fight

`dbg autorest on` (v0.0.77) rests until healed after each fight of the player's, for automated playthroughs: once no
actor has fought the player for a second, the rest window opens from code and its Until Healed begins, as a player
presses T and H. Nothing is restored by the command itself: the hours pass and the rest's own rules restore health and
magicka, so every rule of the window holds. Its refusals keep their lines and change nothing: in the water or the air
there is no rest; where the window offers only Wait (a no-sleep place, the werewolf form) no wait is made in its place;
with enemies near the rest is asked again once none is near (none within the actors processing range, or each one
dead), for 300 seconds at most after the fight's first refusal. The wilderness roll can cut the rest, and its creature
is a new fight: the rest is asked again after it (three rests a fight at most). The level-up box after a full rest opens
as after any rest. A `dbg goto` walk holds for the rest and then goes on, never with the player hurt after a rest that
could not heal him; a walk typed while the recovery is still to come, or while an actor fights the player, waits for it
(the fight back first) before it sends anything, and a bed in reach is still used (opening its window heals nothing by
itself: the rest in it does). It goes on hurt only away from the fighters it keeps, since no rest is allowed with an enemy
near ([Attacked on the way](WAYPOINT_PATHS.md#attacked-on-the-way-v0077)).

Healed means the player's health at its maximum, read once the rest's report is out and the game has the keys again
(after the level-up box, with the new maximum it gives). It is never taken from the hours alone: an hour of rest
restores a tenth of the modified Endurance in health, so with an Endurance of 0 every hour passes and no health comes
back. A rest whose every hour passed without health rising ends with `dbg autorest: no progress: ...` and is not asked
again for that fight; a rest that left the player hurt otherwise (cut short, or a new maximum after a level-up) is asked
again. `dbg rest healed` and dbg autorest's rest both end their report line with `; healed: health at its maximum` or
`; NOT healed: health H/M, below its maximum`; when the rest opened the level-up box, the line is written before its
choices, which can raise the maximum, so health at its maximum then reads `; health H/M before the level-up box's
choices: not judged here`.
The verdict to go by is dbg autorest's own line once the game has the keys again (`dbg autorest: healed: ...`, or the
rest asked again), or, after `dbg rest healed`, the health once the box is closed. How the last fight's recovery
ended (none, under way, healed, blocked) is kept apart from the fight's own number: a refusal where only Wait is offered, in the water or the air, a wait for
enemies that ran out, the tries spent or no progress leave it blocked until the player is healed by other means (a
potion, a spell, a bed, `dbg rest healed`), which prints `dbg autorest: healed otherwise: ...`. A walk that gave up on
the recovery (its rest did not come and pass in 360 s, or he was hurt again after it healed him) marks it given up:
the status says `a walk gave up on it`, and no walk sets out on it while he is hurt, until he is healed, a new fight
starts or dbg autorest is turned off (`dbg autorest: the recovery a walk gave up on is let go: ...`).

Each step prints one console line beginning `dbg autorest:`: the fight seen (who fights the player and how far away),
the fight over (health, magicka and fatigue, and where), the rest starting (its hours) and its report (`dbg autorest:
after: ...` and `dbg autorest: OK (...)`, as for `dbg rest`), healed (after how many rests), a refusal, a rest that
left the player hurt, no progress, or no rest (given up, or the player dead). `dbg autorest status` names the state, how
the last fight's recovery stands, the player's numbers, the counts since it was turned on and how the last rest after a
fight ended; `dbg autorest off` turns it off (a rest already
under way ends as the window's own does). It is off by default and after New Game, and nothing of it is saved. Off, it
costs one pointer test a frame (the debug frame hook); on, one pass over the fight slots a frame and, while it waits for
enemies to go, the rest window's enemies test once a second.

## How each rest ended

Since v0.0.74 every rest and wait, from the window, a bed, `dbg rest`, `dbg wait` or `dbg dbattack`, ends with one
console line that names its one cause, the frame after it ends (before `dbg rest`'s own report), with what scripts
placed during the hours and the player's place as the debug HUD gives it:

- `rest: ended: woken by a WakeUpPC from WHO after N of M hours`, then, for example, `; placed during the rest: ID
  (reference R) by PlaceAtPC from WHO` and `; at map bmcaius, Interior, cell "Balmora, Caius Cosades' House", local X
  Y Z, facing ...`: a script's WakeUpPC. WHO is `global script ID` (with `on reference R` when it runs on one),
  `script ID on reference R` for a reference's own script, or `an unnamed caller`. When the wilderness roll had
  planned to cut the same rest, the line says so, with its sleep list, roll and creature;
- `rest: ended: the wilderness roll after N of M hours: sleep list LIST, roll R of 0..M-1, a cut below C; creature:
  ID (reference R)` (or `none placed`);
- `rest: ended: the window closed by other code after 3 of 8 hours, not a WakeUpPC`;
- `rest: ended: the level-up box after a full rest of 8 hours`, `rest: ended: a full rest of 8 hours, no level-up box`
  or `rest: ended: a full wait of 1 hour`;
- `rest: ended: no clock after ...`, and `rest: ended: the game ended or was left after ...; at no game`.

Up to four placements are named (`and more` after them); a placement after the line is not added to it. The line is
printed whatever the debug settings; `dbg events on box dialogue attack` adds the notice of an interrupted rest, each
script's box and the button pressed, the dialogue windows a script opens (a ForceGreeting names its script) and each
attack on the player with its cause and the script or the roll that placed the attacker
([the console commands](AMIWIND_CONSOLE_COMMANDS.md)). `tools/playthrough_report.py` and `tools/quest_ladder.py` list
them for each run.

## Rules followed and what is not in yet

The project follows OpenMW 0.51 where it settles a question the original leaves open: both refusals can show at once;
a level-up follows only a full rest; the interruption applies only outdoors.

Not in yet:

- the creature that interrupts a rest is not kept when you leave its area or load a save (the original keeps it);
- seen in play on an image of this release: the creature of a cut rest (on the v0.0.67-dev3 image a cut rest placed
  none, [REST-CUT-NO-CREATURE-67](bugs/REST-CUT-NO-CREATURE-67.md), open until then);
- the enemy check counts the actors the world keeps near you (every one with a wander package, and every one whose
  Fight could make it attack); an actor that has neither and whose Fight a script raises later is not counted until
  the place is entered again (since v0.0.75 the original's wider rule is in: before, only an actor already fighting you counted,
  [REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75](bugs/REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75.md));
- NPCs do not yet walk on through the passed hours (they continue from where they stood);
- the trespass crime for a stranger's bed.

In werewolf form (since v0.0.69) the window only waits where a man could sleep, with the game's line that a werewolf
cannot rest instead of the line about resting here being illegal; a bed still lets him sleep, as in the original.

For testing, `dbg levelup rest [HOURS]` still passes the hours and opens a due level-up without the window, and
`dbg levelup bed REF` opens the window as the bed with that reference would (its ownership, Rest even in a town), only
from within the use reach of that bed, the same check as `dbg rest HOURS bed REFERENCE` (since v0.0.76).
