# Player scale, collision and camera motion

_Last updated with AmiWind v0.0.76 (22 December 2026)._

<!-- contents start -->
## Contents

- [Movement speed](#movement-speed)
- [Jumping, the air and Levitate](#jumping-the-air-and-levitate)
- [Water Walking](#water-walking)
- [Breath and drowning](#breath-and-drowning)
- [Verified base dimensions](#verified-base-dimensions)
- [Physical recheck, v0.0.24-dev2](#physical-recheck-v0024-dev2)
- [Original race-based heights](#original-race-based-heights)
- [Matching the baked map](#matching-the-baked-map)
- [Ground support and feel](#ground-support-and-feel)
- [Bodies that overlap, and arriving next to an actor](#bodies-that-overlap-and-arriving-next-to-an-actor)
- [Boundary walls of the special maps hold the player only](#boundary-walls-of-the-special-maps-hold-the-player-only)
- [A creature collides only up to its drawn body](#a-creature-collides-only-up-to-its-drawn-body)
- [Checkpoint-013 architectural ghost volumes](#checkpoint-013-architectural-ghost-volumes)
- [Eye-height audit, checkpoint-016 development](#eye-height-audit-checkpoint-016-development)
- [Dev1 regression comparison, 28 September 2026](#dev1-regression-comparison-28-september-2026)
- [dev4 Balmora stair entrance](#dev4-balmora-stair-entrance)

<!-- contents end -->

The maintainer reported blocked stairs, excessive resistance on mild slopes and
idle downhill sliding in checkpoint-011. The old standing player used Quake's
32 x 32 x 56 box although the imported Morrowind world is scaled by 0.25.

## Movement speed

From v0.0.48-dev2 the player walks, runs and swims at the original game's speed, worked out from the
character's own Speed, Athletics and Strength, the carried load and the race, by the rules the OpenMW
engine implements (OpenMW 0.51 `mwclass/npc.cpp` getMaxSpeed / getWalkSpeed / getRunSpeed,
`mwclass/actor.hpp` swim speed, `mwclass/actor.cpp` current speed and load, `mwmechanics/character.cpp`
race weight, strafing and movement fatigue; [PLAYER-MOVEMENT-STATS-PARITY-39](bugs/PLAYER-MOVEMENT-STATS-PARITY-39.md)).
Before it, walking and running used fixed speeds of 120 and 216 units/s whatever the character, which
crossed the island far faster than a new character can. The maintainer asked for this on 23 October 2026
and for the old speeds to stay as a debug mode, **superspeed**.

**The rules** (original units/s; AmiWind units are a quarter of that, the world's 0.25 scale):

```text
walk  = (fMinWalkSpeed + Speed/100 x (fMaxWalkSpeed - fMinWalkSpeed)) x (1 - fEncumberedMoveEffect x load)
run   = walk x (fBaseRunMultiplier + Athletics/100 x fAthleticsRunBonus)
swim  = (walk or run) x (fSwimRunBase + Athletics/100 x fSwimRunAthleticsMult)
load  = carried weight / (fEncumbranceStrMult x Strength); over 1: the player cannot move
moved = speed x input (0..1) x 0.75 when strafing x race weight (male/female, from the race record)
```

The settings are the master file's own (`combat/settings.txt`, "move" lines written by the builder from
the user's Morrowind.esm). Diagonal input is no longer faster than straight input.

**Read live.** Speed, Athletics, Strength and the load are read from the character sheet every frame,
never baked at build time or at character creation: a level-up, a skill gain, a scripted change, and
later a Fortify or Drain effect change the speed at once. `superspeed` with no argument turns superspeed the
other way and prints the current walk, run and swim speed with the stats it used.

| Character | Walk (units/s) | Run (units/s) | Old walk / run |
| --- | ---: | ---: | ---: |
| New Nord male Barbarian (Speed 50, Athletics 35, nothing carried) | 46.9 | 98.4 | 120 / 216 |
| Speed 100, Athletics 100, Nord male | 62.5 | 171.9 | 120 / 216 |

**Fatigue.** Running costs fFatigueRunBase + fFatigueRunMult x load per second of full input, swimming
fFatigueSwimWalkBase or fFatigueSwimRunBase, a jump fFatigueJumpBase + fFatigueJumpMult x load; walking
costs nothing, and no cost goes below 0 (OpenMW lets only a fight's damage take fatigue below 0). The
fatigue comes back as before (fFatigueReturnBase + fFatigueReturnMult x Endurance per second). Godmode
pays nothing.

**Superspeed** (`dbg superspeed [on|off]`, also plain `superspeed`; on/off, true/false or 1/0, no word turns it
the other way; default off, not saved): the earlier movement exactly as it was, `cl_forwardspeed`, Shift x
`cl_movespeedkey`, `sv_maxspeed`, water x 0.7. Since v0.0.62 the stamina is endless while it is on: whatever spends
fatigue (a run, a jump, a swing, a block, a blow taken) is filled again at the next move, and the movement rules read
Speed, Athletics and Acrobatics as 100, the skill and attribute maximum; the character sheet itself is not changed,
so off gives the real values back at once. For debugging and fast travel checks. The same no-word rule holds for
every on/off debug command (`tests/test_console_toggles.py` checks the whole catalogue).

Every factor of the OpenMW rules, and where it comes from in AmiWind:

| Factor | OpenMW | In AmiWind | From |
| --- | --- | --- | --- |
| Speed attribute | walk speed | now | character sheet (base + race/birthsign modifiers - damage) |
| Athletics skill | run and swim speed | now | character sheet |
| Strength | carrying capacity | now | character sheet |
| Carried weight | load | now | owned items x catalogue weight, a running total kept by the item table (v0.0.61; [INVENTORY.md](INVENTORY.md#carry-weight)) |
| Over the limit | no movement or jump, "You are over-encumbered." | now (the message since v0.0.61) | sNotifyMessage59, raised while the player tries to move |
| Race weight | movement scale | now | race record, male/female (builder) |
| Running | run speed, fatigue | now | Shift held |
| Swimming | swim speed, fatigue | now | the water movement path |
| Strafing | x 0.75 | now | sideways input (first-person rule) |
| Input amount | x 0..1 | now | the movement command |
| Knocked down / out | speed 0 | now | combat state |
| Dead | speed 0 | now | health |
| Godmode | no fatigue cost, Burden ignored | now | dbg godmode |
| Running / swimming / jump fatigue | fatigue loss | now | character sheet fatigue (the HUD bar) |
| Fatigue return | fatigue gain | now (before this change) | combat rules, Endurance |
| Fatigue at or below 0 | knocked out | now, for a fight's damage | combat rules; movement never takes it below 0 |
| Sneaking | x fSneakSpeedMultiplier on the walk (0.75 in Morrowind.esm), no running, fatigue | v0.0.58; the key toggles since v0.0.69 | the sneak key (Left Ctrl): one press on, the next off; Options > Controls "Sneak key: Hold" or `aw_sneak_toggle 0` sneaks while the key is held (OpenMW 0.53's toggle sneak setting); a script's ForceSneak |
| Paralysis | speed 0 | later | magic effects (none yet) |
| Feather / Burden | load | in (v0.0.61, `AW_EncumbranceSetEffects`): the spell effects Burden and Feather feed the carry weight | magic effects |
| Fortify / Drain / Damage Speed, Athletics, Strength, Acrobatics | the stats | later (the sheet's damage field already counts) | magic effects |
| Swift Swim | swim x (1 + magnitude/100) | v0.0.72 (the rule was written and tested before, not applied) | the player's effects and always-active spells (OpenMW `mwclass/actor.hpp` getSwimSpeedImpl); an actor's swim speed does not read it yet |
| Levitate | flight along the view at fMinFlySpeed + (Speed + magnitude)/100 x (fMaxFlySpeed - fMinFlySpeed), no gravity; the scripts' DisableLevitation | v0.0.72 (before: the effect only stopped a fall's damage) | magic effects; [Jumping, the air and Levitate](#jumping-the-air-and-levitate) |
| Jump effect, Acrobatics, load, fatigue | jump height (getJump) | v0.0.72 (the rule was written and tested in v0.0.48, not applied) | [Jumping, the air and Levitate](#jumping-the-air-and-levitate); the player falls at the original's gravity ([PHYSICS-GRAVITY-SCALE-36](bugs/PHYSICS-GRAVITY-SCALE-36.md)) |
| Acrobatics | in-air control (fJumpMoveBase / fJumpMoveMult) | v0.0.72 (before: Quake's air control) | [Jumping, the air and Levitate](#jumping-the-air-and-levitate) |
| Slowfall | the falling speed, no fall height | v0.0.62 | the factor 1 - magnitude x 0.005 once each 1/60 s of falling, inside the player's fall steps since v0.0.72 |
| Acrobatics, Jump, fatigue | fall damage on landing (fFallDamageDistanceMin, fFallDistanceBase/Mult, fFallAcroBase/Mult) | v0.0.62 | [MWSCRIPT_BYTECODE.md "Held actors and falls"](MWSCRIPT_BYTECODE.md#held-actors-and-falls); no knockdown yet |
| Water Breathing | no breath used under water | v0.0.63 | [Breath and drowning](#breath-and-drowning) |
| Water Walking | the water's surface is ground: stand, walk, run, jump and land on it; no swimming and no breath used while on it; every other person and creature with the effect walks on it too (v0.0.75) | v0.0.68 | [Water Walking](#water-walking) |
| Storm wind | outdoors in an ash storm, a blight storm or a blizzard every move, the player's and every actor's, x (1 + fStromWalkMult x the cosine between the wind and the move): x 0.75 straight into the wind, x 1.25 with it, x 1 across it (fStromWalkMult 0.25 in Morrowind.esm); the ash and blight wind blows away from Red Mountain, the blizzard's north | v0.0.70 | OpenMW 0.53 `mwphysics/movementsolver.cpp`; the setting from the image's `gfx/hud-settings.txt`, Morrowind.esm's value when it is missing; superspeed keeps the old movement untouched |
| Werewolf | run x fWereWolfRunMult (1.3 with Bloodmoon) with the claws put away; nothing carried weighs | v0.0.69 (the multiplier since v0.0.63, then also with the claws readied; the load since v0.0.69) | OpenMW npc.cpp getMaxSpeed (the draw state Nothing) and getEncumbrance; the player in werewolf form is drawn as the werewolf, see the [release notes](releases/notes/RELEASE-v0.0.68.md#the-werewolf) |

The rules are pure functions in `engine/aga/src/aw_move_rules.c` (tested against hand-worked OpenMW
values in `tests/aga_move_rules_test.c`); `engine/aga/src/aw_move.c` gathers the inputs into one
structure (`aw_move_inputs_t`, a field per factor above, 0 = no effect) and applies them in
`sv_user.c`, so a later effect only fills its field. `tests/aga_move_test.c` checks the engine side:
the old numbers under superspeed, the live sheet, the load, the fatigue costs and the command. In-game
timing against the original is not measured yet.

## Jumping, the air and Levitate

From v0.0.72 the player's jump, his move through the air, his fall and Levitate follow the original's rules as the
OpenMW engine computes them (OpenMW 0.53 `mwmechanics/character.cpp` getJump and the air move,
`mwphysics/movementsolver.cpp` the steps, the inertia and flight, `mwmechanics/spelleffects.cpp` the levitation switch;
read, written independently in `engine/aga/src/aw_move.c` and `aw_move_rules.c`). Before it the jump was the game
code's fixed 150 units/s whatever the character, the fall was Quake's gravity of 800 units/s², 5.1 times the
original's, and Levitate only stopped a fall's damage ([PLAYER-JUMP-ORIGINAL-RULES-48](bugs/PLAYER-JUMP-ORIGINAL-RULES-48.md),
[PHYSICS-GRAVITY-SCALE-36](bugs/PHYSICS-GRAVITY-SCALE-36.md)).

**The rules** (original units; AmiWind units are a quarter):

```text
gravity     = 627.2 units/s² (OpenMW's GravityUnits), in steps of 1/60 s; the fall speed is held at -4005.5 units/s
jump speed  = getJump: (fJumpAcrobaticsBase + (min(Acrobatics, 50)/15)^fJumpAcroMultiplier
               + 3 x fJumpAcroMultiplier x (Acrobatics - 50 above 50) + 64 x Jump magnitude)
              x (fJumpEncumbranceBase + fJumpEncumbranceMultiplier x (1 - load)) x fJumpRunMultiplier when running
              x (fFatigueBase - fFatigueMult x (1 - fatigue / its maximum)), + 627.2, all / 3
standing    = straight up at the jump speed
moving      = 0.707 of it up and 0.707 of it along the move (x the race weight), kept through the air
in the air  = the move keys steer x (fJumpMoveBase + fJumpMoveMult x Acrobatics/100), at most 1
Levitate    = along the view at fMinFlySpeed + (Speed + magnitude)/100 x (fMaxFlySpeed - fMinFlySpeed), x (1 - load
              x fEncumberedMoveEffect), x the race weight; no gravity, the player stays where he is without input
```

Acrobatics, Speed and the load are the live ones, with their Fortify and Drain effects (the scripts' sheet holds the
skill with its effects, `aw_mwhost.c`), read at the moment of the jump. No jump while sneaking, knocked down, over the
carry limit, flying, or in deep water (the jump key swims up there as before; deep lava is walked on and jumped from).
The speed kept from a moving jump stays until the player lands, swims or flies; a wall or a ceiling stops the move but
not that speed, as in OpenMW. The fall's damage on landing is the one of v0.0.62 ([MWSCRIPT_BYTECODE.md "Held actors
and falls"](MWSCRIPT_BYTECODE.md#held-actors-and-falls)), from the height of the whole fall.

| Character | Jump speed (units/s) | Height | In the air |
| --- | ---: | ---: | ---: |
| Acrobatics 35, fatigue full, nothing carried | 307.6 | 75.4 (78.0 in the 1/60 s steps) | 0.98 s |
| Acrobatics 1035 (the Scroll of Icarian Flight: Fortify Acrobatics 1000 for 7 s) | 7753.7 | about 47,900 | about 27.5 s |
| Before v0.0.72, any character | 600 | 56 | 0.38 s |

Under the Scroll of Icarian Flight the player rises for about 12.4 s; the scroll ends after 7 s while he is still
rising, and the landing is judged with the Acrobatics he has then. The fall reaches the speed limit, and the landing
costs about 2,060 health (the fall damage rule with Acrobatics 35 and fatigue near full), as in the original, unless
something stops the fall first: a Levitate or a Slowfall before the ground.

**Levitate** (a spell, a potion, a scroll, an enchanted item or an ability with a Levitate magnitude over 0): the player
flies where he looks, up when he looks up, at the speed above; the jump key does nothing while he flies; when the
effect ends he falls from where he is. While a script has called DisableLevitation, a Levitate effect on the player is
taken off at once with the game's own line (sLevitateDisabled from the master file), and an always-active Levitate
does not lift him; EnableLevitation allows it again.

**`dbg levitate`** (v0.0.73, a debug command for checks and footage): `dbg levitate [on [MAGNITUDE] / off / MAGNITUDE /
status]`, with no argument a toggle. It gives the player his own Levitate effect, magnitude 1 to 100 (default 10), with
no end until it is switched off: the flight, its speed by the rule above, the fall it stops, the effect's icon on the
HUD and a script's GetEffect are the effect's own, as for a spell; the effect list shows its source as the debug
command. It also flies where a script has called DisableLevitation, without changing that switch (a spell's Levitate is
still taken off there, with the game's line); a Paralyze still holds the player. It is never saved: loading a game or
starting a New Game switches it off, with a line in the console. A script that removes the player's effects takes it
for one frame; it is put back on the next. No sound plays: the effect's sounds belong to casting a spell and to its
hit, and the command casts nothing. `dbg levitate status` prints its magnitude and the flying speed it gives now.
While off it costs one test a frame ([DEBUG_COST.md](performance/DEBUG_COST.md)).

**A test run's flight** (v0.0.75): `dbg goto ... fly` and `dbg interact ... fly` fly a levitating player to a placed
person, creature or object by his own Levitate, the view turned and tilted toward the way and the forward key held, as
a player flies; they refuse to start when the move above would not fly him (no Levitate effect, levitation disabled by
a script, or paralysed), and the run ends when the effect ends in the air. A flight on `dbg levitate`'s effect is marked
as such in the run's last line. How it chooses its way and what it prints: [Go to and
use](FS-UAE-DEVELOPMENT.md#go-to-and-use).

**The landing's sounds** (v0.0.73). As in the original, every landing from a jump or a fall makes a sound at the
player: DefaultLand on the ground, DefaultLandWater when his feet are in the water or he comes down into water deep
enough to swim; a landing that costs health plays Health Damage as well (not in god mode). Flying (Levitate) down onto
the ground is no landing. A person who falls (the held actors of [MWSCRIPT_BYTECODE.md "Held actors and
falls"](MWSCRIPT_BYTECODE.md#held-actors-and-falls)) makes the same landing sound; a creature's landing is its own
sound. The landing is a foot sound, at the footstep volume (`aw_player_footstep_volume`, `aw_npc_footstep_volume`), and
it plays whether or not the player's own footsteps are switched on. Every sound of the original and where AmiWind
plays it: [SOUND_PARITY.md](SOUND_PARITY.md).

**The switch.** `aw_jump_rules 1` (the default, written into `id1/default-game.cfg`; not saved) uses these rules;
`aw_jump_rules 0` gives back the method before (the game code's fixed jump, Quake's gravity and air control, no
flight). Superspeed, noclip and `dbg vanish` keep the method before too. The speed kept from a jump is part of the game
state that New Game resets ([GAME_STATE_RESET.md](GAME_STATE_RESET.md)).

**The readout.** `dbg jump` (or `dbg jump status`) prints the last jump the rules made and a jump from where the player
stands now: the jump speed with each of its terms (the skill term, the Jump effect, the load, the run key and the
fatigue, as in the rule above), the Acrobatics and the air factor, the race weight, what is carried with Burden,
Feather and the carry limit, the take-off speed up and along, and the flight as measured: how far it went along the
ground, how high, how long, and whether it ended on the ground, in deep water or flying. A jump's length in play can
so be set against the inputs it was made from.

`tests/aga_jump_test.c` drives the engine's own frame (the move, the jump, the game code's pre-think and the walk) over
a synthetic floor at several frame rates and checks the numbers above, the air control at 0.675 and 1, the running
jump, the scroll's fall held at the limit and its landing damage, Levitate along the view, and DisableLevitation;
`aw_jump_rules 0` misses each of them. It counts the landing's sounds too: one DefaultLand for each jump, one with
Health Damage for the scroll's landing, none while flying, DefaultLandWater for a landing in shallow water and for a
dive into deep water. It also checks the readout's terms (the scroll's jump speed 7753.7 from its
skill term 12,071.457, load 1.5 and fatigue 1.25; 5,238.8 with half the carry limit carried) and that the readout's
measured flight matches the flight it drove.

Not done yet: people, creatures and thrown or dropped items still fall at Quake's 800 (PHYSICS-GRAVITY-SCALE-36 stays
open for them); a hard landing does not knock the player down
([FALL-LANDING-KNOCKDOWN-62](bugs/FALL-LANDING-KNOCKDOWN-62.md)); Paralysis is not read yet. The long
jump from Vvardenfell to Solstheim over the sea between the islands (built since v0.0.68,
[CHIM-SEA-BETWEEN-ISLANDS-64](bugs/CHIM-SEA-BETWEEN-ISLANDS-64.md)) has not been checked in play yet.

## Water Walking

From v0.0.68 a Water Walking effect on the player (a spell, a potion, a scroll, an enchanted item, an ability, or a
script's SetWaterWalking / ModWaterWalking) holds him on the water as on ground, as the original does (the rule as
OpenMW 0.51 implements it in `mwphysics/physicssystem.cpp`, `mwphysics/actor.cpp` and `mwphysics/mtphysics.cpp`,
written independently in `engine/aga/src/aw_walk.c`):

| What | Rule |
| --- | --- |
| The surface | while the magnitude is over 0, the water's surface stops the player as ground does: he stands, walks, runs and jumps on it, lands on it from a fall (a fall still hurts, as on land) and steps onto it from a shore or a quay |
| Under the water when it starts | lifted onto the surface at once when the way up is clear; under a roof or a ledge he stays and swims |
| Cast too deep (v0.0.70) | a Water Walking that lands on someone whose feet are more than 1.9 body heights under the surface (fSwimHeightScale 0.9 + 1), or who has no room up to it (a roof, a ledge, ice), does not take: the player gets the game's own line "You cannot cast this effect right now." (sMagicInvalidEffect), and the spell's other effects land as usual (OpenMW 0.53 `mwmechanics/spelleffects.cpp`, `mwworld/worldimp.cpp` isWaterWalkingCastableOnTarget) |
| When it ends | nothing holds him: he drops into the water and swims as before |
| Lava | walked on already ([LAVA.md](LAVA.md)); Water Walking does not change it |
| Swimming | unchanged |
| Other people and creatures (v0.0.75) | the same rule holds every person and creature with a Water Walking magnitude over 0, its own (a spell, a potion, an ability such as Sinnammu Mirpal's, who walks over the sea behind the player to Ald Daedroth in the main quest): its steps go off a shore or a low quay onto the water, on over the open sea at the surface, and back up onto the land by a stair's height; under the water at a step's start it is lifted onto the surface when the way up is clear; never off a ledge higher than a stair. Without the effect it wades on the bottom as before. Before v0.0.75 only the player was held ([ACTOR-WATER-WALKING-NOT-APPLIED-75](bugs/ACTOR-WATER-WALKING-NOT-APPLIED-75.md)) |

The surface is read from the level's own water (the height where the water above the feet ends), never an assumed sea
level. While the player stands on it the walk tests about ten points and sweeps the box once a frame; the effect is
asked only while his feet are in the water. A person's or creature's step on dry land costs three point tests more
than before and no box trace; the effect is asked at most once a step, only where there is water at its feet or just
under them. `tests/aga_waterwalk_test.c` drives the engine's own walk over a synthetic
sea, an actor's steps off a shore, over the sea and back, and the cast check at every depth. The check runs once for each Water Walking effect that lands (a spell, a potion,
a scroll, an enchanted item), on the player and on the people and creatures it lands on, never per frame. Not done yet:
the original also takes the effect off a creature that only swims while it swims; no creature here is marked as one.

## Breath and drowning

From v0.0.63 the player holds his breath under water as in the original (the rules as OpenMW 0.51 implements
them in `mwmechanics/actors.cpp` updateDrowning and `mwgui/hud.cpp`, written independently in
`engine/aga/src/aw_breath_rules.c`, applied by `engine/aga/src/aw_breath.c` once a frame after the lava damage):

| What | Rule |
| --- | --- |
| Under water | the head (the eyes) in a water volume; standing in shallow water or wading is not |
| Breath | fHoldBreathTime (20) seconds, falling while under water; full again at once on the surface |
| Drowning | once the breath is gone, fSuffocationDamage (3) health a second, continuously; the game's "drown" sound plays while it lasts |
| Water Breathing | no breath used at all while any magnitude of it is on the player: a spell once cast (the Argonians' racial spell Argonian Breathing among them), a potion, a worn Constant Effect item, a script's ModWaterBreathing |
| The bar | a red bar at the top of the view, in the middle, while the breath is under its full time; it flashes once the breath is gone |
| God mode | no drowning damage (the one world-damage check, below) |
| The underwater sound (v0.0.73) | the game's "Underwater" sound loops while the camera is under water: in a water volume, or outdoors below the sea level; it ends when the camera comes up (the third-person camera counts by its own place, as in the original) |
| The water's lapping (v0.0.73) | the game's "Water Layer" sound loops near water, as loud as the original makes it: under water, full; outdoors, while the player's feet are within 1024 units of the sea level, by how much of the ground within 1000 units around him lies under water (8 x 8 points; half of them or more: full); in a room with water, within 512 units of its surface, louder the nearer (Morrowind.ini's [Water] NearWater values) |

The underwater sound and the water's lapping play on the world's area sounds (the route of the weather's and the
scripts' loops), never on one of the eight sound channels of the characters, so they cut no voice, step or drowning
sound; each plays at its record's volume, the underwater sound's sample is in memory only while the camera is under
water, the lapping's while it is heard and ten seconds after. Outdoors the lapping reads the ground from the far
terrain, the one copy of the land that is always loaded (it keeps the water's surface where the ground is under
water); in a room, the room's water surface, where a script moves it too. A map that is no CHIM world and a room whose
water is not one level surface (lava carved beside it) have no lapping yet. With the area sounds off
(`dbg areasounds off`) both are silent.

The two settings and the sound come from the player's own master file at build time (`combat/settings.txt`
"breath" lines, `tools/prepare_combat.py`); an image without them uses the original's values. The breath is not
kept in saved games: a load, a new map or New Game gives a full breath, and it stays full in noclip. Scripts read
and change Water Breathing with GetWaterBreathing, SetWaterBreathing and ModWaterBreathing. `dbg breath` prints
the breath left, whether the head is under water, the Water Breathing magnitude, the drowning damage taken,
what god mode held back, the underwater sound (its file and volume, whether it plays, the dives heard) and the
water's lapping (its files, volumes and numbers, its volume now and the ground points under water).
Measured in game: not yet.

As in the original, an Argonian's water breathing is the race's spell Argonian Breathing (Water Breathing on self for
120 seconds, cost 5, always succeeds), not an ability that is always on: the game data gives no race, birthsign or
ability water breathing for good, and the original applies the spells of a character's list as always active except
spells and powers, which work only when cast. So an Argonian who has not cast it holds his breath like anyone else, and
after casting it breathes under water for 120 seconds; it is cast again before it runs out
([UNDERWATER-BREATH-62](bugs/UNDERWATER-BREATH-62.md)).

God mode (`dbg god`) holds back every kind of damage to the player: a blow in a fight, the lava volume and a lava
script's HurtStandingActor, a fall, drowning (all through `AW_CombatHurtPlayer` in `engine/aga/src/aw_combat.c`),
and any loss of health from a script or a spell effect (SetHealth, ModCurrentHealth, Damage Health, poison, the
elements; `player_store` in `engine/aga/src/aw_mwhost.c`), where a heal still lands (GODMODE-LAVA-DEATH-62).

## Verified base dimensions

The maintainer's `meshes/base_anim.nif` Bounding Box gives half extents approximately
29.28 x 28.48 x 66.5 and centre z=66.5. OpenMW reads that collision box in
`mwphysics/actor.cpp`. `Npc::adjustScale(..., false)` in `mwclass/npc.cpp` does
not apply race height/weight to collision; those proportions affect rendering.
An individual reference scale still applies. This prototype uses reference
scale 1 and a centred player hull:

| Quantity | AmiWind world units |
| --- | --- |
| Minimum | -7.32, -7.12, -16.625 |
| Maximum | 7.32, 7.12, 16.625 |
| Full body dimensions | 14.64 x 14.24 x 33.25 |
| Eye above origin | Selected eye above feet minus 16.625; dev2 pre-creation 14.551 |
| Eye above feet | Race/sex Camera-bone sample; dev2 pre-creation 31.176 |

This replaces a footprint about 2.2 times too wide. It is a base humanoid
collision profile. The dev2 eye-height selection is independent of this box.

## Physical recheck, v0.0.24-dev2

The maintainer reports being too tall relative to both Seyda Neen and Balmora. A live
Amiga calibration room compares body and point sweeps against known flat walls,
floor and ceiling. This tests the effective baked collision, not just constants:

| Axis | Negative body / point stop | Positive body / point stop | Measured full size |
| --- | --- | --- | --- |
| X | -56.64875 / -63.96875 | 56.64875 / 63.96875 | 14.640 |
| Y | -56.84875 / -63.96875 | 56.84875 / 63.96875 | 14.240 |
| Z | 16.65625 / 0.03125 | 43.34375 / 59.96875 | 33.250 |

The common trace epsilon cancels in each difference. No hidden doubled height or
vertical hull-origin shift is present. The original full collision dimensions
are 58.56 x 56.96 x 133; scenery, terrain and player all use the same 0.25 scale.
The two reported Balmora passages also fit this body against original triangles;
their converted concave collision was obstructing the routes. Source triangle
tests include larger-body positive controls. See the full symptom/cause/fix
record in [mesh notes](MESH_TIPS_AND_TRICKS.md#balmora-underpasses-and-global-player-height-v0024-dev2).

Dev1 nevertheless applies the Nord eye fixture to every character. Dev2 exports
the ordinary idle Camera bone (124.7052 source units) and each race/sex height
into an optional AWE1 catalogue trailer. It uses the source Player race before
creation, applies confirmed choices immediately, and reapplies the selected eye
after scene/save restoration. Dark Elf/Imperial eyes are 31.176 units above feet,
Nord 33.047, High Elf 34.294, Breton female 29.617 and Wood Elf male 28.059.
Legacy catalogues retain their baked eye fallback. Physical collision is unchanged.
Host checks cover catalogue bounds, legacy data, pre-creation selection,
confirmation/cancellation and unchanged physical bounds. The native rebuilt
catalogue reports 31.176 before creation.

Keep **90-degree horizontal FOV** and the existing Quake bob. The optional slider
in the roadmap must pass a performance comparison and is not a world-scale fix.
These measurements do not establish original-game animated camera parity or
close the maintainer's broader assessment of player proportions.

## Original race-based heights

Read directly from the owned base `Morrowind.esm` playable RACE records, RADT
male/female height fields (30 September 2026). These are relative height
multipliers, not metres and not the separate weight fields.

| Race | Male height | Female height |
| --- | --- | --- |
| Argonian | 1.03 | 1.00 |
| Breton | 1.00 | 0.95 |
| Dark Elf | 1.00 | 1.00 |
| High Elf | 1.10 | 1.10 |
| Imperial | 1.00 | 1.00 |
| Khajiit | 1.00 | 0.95 |
| Nord | 1.06 | 1.06 |
| Orc | 1.05 | 1.05 |
| Redguard | 1.02 | 1.00 |
| Wood Elf | 0.90 | 1.00 |

Nords are taller than the 1.00 baseline; High Elves are taller still. This is
source-defined character stature, not an AmiWind invention. Dev2 uses these
values for `eye above feet = sampled first-person Camera height * 0.25 * race/sex
height`. It does not multiply the base collision box by race height. The earlier
fixed Nord camera incorrectly applied the 1.06 proportion to all choices.

References inspected at OpenMW revision
`46bd4599203ee52ffc0f3e8edb3fc159a0303a49`:
[actor.cpp](https://github.com/OpenMW/openmw/blob/46bd4599203ee52ffc0f3e8edb3fc159a0303a49/apps/openmw/mwphysics/actor.cpp),
[npc.cpp](https://github.com/OpenMW/openmw/blob/46bd4599203ee52ffc0f3e8edb3fc159a0303a49/apps/openmw/mwclass/npc.cpp),
[movement constants](https://github.com/OpenMW/openmw/blob/46bd4599203ee52ffc0f3e8edb3fc159a0303a49/components/misc/constants.hpp),
[physics constants](https://github.com/OpenMW/openmw/blob/46bd4599203ee52ffc0f3e8edb3fc159a0303a49/apps/openmw/mwphysics/constants.hpp).
No OpenMW implementation is incorporated into the runtime.

## Matching the baked map

Changing the player box alone is insufficient: Quake standing collision is
pre-expanded into a BSP hull. The converter compiles an anisotropically scaled
copy of the world with external unmodified qbsp, then transforms the standing
clip planes back, including the vertical origin offset. It grafts only that
standing hull into the visible world and expands architectural proxies using
the same profile. The image builder rejects a scene without the matching
`tes3-humanoid-v1` marker. Old compiled scenes must be rebuilt.

Visible surfaces, point traces and visibility data remain separate. Building
proxies remain approximate convex unions. Yaw-rotated proxies also rotate the
pre-expanded player footprint; they are not exact arbitrary-orientation AABB
sweeps. This limitation still needs targeted corner/stair tests.

## Ground support and feel

Step-up height is 8.5 units (OpenMW's 34 at scale 0.25). Downward support
is deliberately limited to 8.75 units in this prototype, rather than copying
OpenMW's larger 62-unit descent allowance. Slightly tilted riser planes can
request the same step test as an exactly vertical riser.

A confirmed walkable support suppresses gravity-driven downhill creep and
follows the uphill tangent without reducing the commanded horizontal speed.
Supported walking can follow a bounded downward step. A jumping, falling,
swimming or noclip player must not be glued to nearby ground. The native
step-down code must test the hit object's solidity, not the player's solidity,
before restoring grounded state.

Keep the maintainer's preferred Quake camera motion: `cl_bob 0.02`,
`cl_bobcycle 0.6`, `cl_bobup 0.5`. These defaults and the view code are unchanged.
Collision fixes must not remove bob or replace it with a motionless camera.

RC1 uses the shared `AW_WALKABLE_Z = 0.69f` floor-normal threshold. An authored
Hlaalu stair ramp measured `0.6976600289` and failed the former `0.7` cutoff.
This recurring geometry/movement mismatch and its validation are documented
in [Stair ramp walkability](STAIR_RAMP_WALKABILITY.md). Keep movement, support
and placement tests consistent when changing the threshold.

See checkpoint-012 validation for native evidence and remaining limitations.

## Bodies that overlap, and arriving next to an actor

From v0.0.66 two bodies whose boxes already overlap (the player, residents and creatures, Quake's
`SOLID_SLIDEBOX`) collide as the original game's actors do, by the rule OpenMW 0.51 states in
`apps/openmw/mwphysics/actorconvexcallback.cpp`: overlapping actors collide as cylinders whose diameter is the
distance between them. Only a move that heads horizontally toward the other body's centre is stopped, at once,
on the upright plane facing away from that centre; a move away, along the other body, up or down passes it, so
the two can always walk apart. Quake clips the sum of the two boxes instead: a sweep that starts inside that
sum is solid until a single frame's move leaves it whole, so neither body could move. Bodies that do not overlap
still block each other exactly as before, and a position test (a box at one point) still counts every body, so
the placement searches keep bodies apart. The code is `engine/aga/src/world.c` `AW_BodyOverlap`, called for
each body a sweep meets.

Quake's stuck search (`sv_phys.c` `SV_CheckStuck`, run before every walking step of the player and of each
walking resident) is for the world's clipping hull. It now leaves other bodies out of its position tests
(`SV_TestWorldPosition`, OpenMW's `movementsolver.cpp` unstuck leaves actor-on-actor contacts out too): with an
actor on the player's spot it used to fail every frame, for the player and for the actor's own steps, with up to
164 position tests and the developer message "player is stuck." each time. Since v0.0.72 that message is printed
only when the body is the player; a resident's or a creature's failed search says
`A body (not the player) is stuck at X Y Z.` (the search runs for every walking body, and a resident's failures
were read as the player's).

A door, a teleport or a crossing places the player on the destination's standing spot, and that check keeps
clear of the bodies that stand there at that moment. Outdoors the scene's actors join after it: they are queued
with the arrival's ring, spawned over the next ticks and then moved to where the saved changes left them. So a
wandering guard who had stopped by the Seyda Neen census office's street door, 8 units from its arrival point,
came back onto the player. For three seconds after an arrival, while the player still stands where it arrived,
each frame asks whether a body overlaps the player's box; the first one found steps the player once to the
nearest clear standing spot beside the point: the same standing-spot rule, 16 and then 32 units out, the
directions away from the actor first, and only to a spot that a straight sweep from the point reaches past every
wall. The console says `Arrival: NAME (ref N) stood on the arrival point; the player stands beside it at X Y Z.`
The original and OpenMW put the player on the marker and leave the overlap to the physics; with the rule above
the player could walk out anyway (shown by the native tests; to be confirmed by the opening journey), and this step keeps
the view from starting inside the actor.

Both are switches, on by default and written into `id1/default-game.cfg`: `aw_body_overlap 0` gives Quake's box
clip and stuck search back, `aw_arrival_clear 0` leaves the arrival where it is. The native tests are
`tests/aga_body_overlap_test.c` (the engine's own collision, stuck search and walk, with the boxes and positions
of that arrival) and the arrival case in `tests/aga_scene_test.c`.

## Boundary walls of the special maps hold the player only

Seyda Neen's two special maps, the intro docks and the census courtyard, carry the whole town's frame plus four
invisible clip walls round the part the player may walk in that scene (`tools/chim/frame_map.py` `build_docks`:
brush models without faces, 64 units thick, from the floor to the ceiling, each keyed `"aw_clip" "<map> boundary"`).
In the original both places are part of the open exterior: no wall stands there, and residents wander from their
placement within their wander distance (OpenMW `apps/openmw/mwmechanics/aiwander.cpp`; an actor pressed into
geometry is pushed back out by `apps/openmw/mwphysics/movementsolver.cpp` `unstuck`).

Until v0.0.72 these walls held every body. The census courtyard's north wall runs 1 unit from Vodunius Nuccius'
placement, and about half of the places his wander distance reaches lie north of it; a resident whose box was inside
a wall (a position kept from the town map, which has no such walls, or a walk that did not trace the collision)
started each step in solid, the stuck search could not leave the 64 units (it tries one unit aside and up to 17 up),
and every step failed with two "player is stuck." lines. The automated opening runs printed 20 to 122 such lines at
the courtyard arrival in some builds and none in others. A test run that put Vodunius Nuccius into that wall showed
it: every step printed the line twice and he never moved.

Since v0.0.72 the engine marks a wall whose `aw_clip` value ends in " boundary" when the map is read
(`engine/aga/src/pr_edict.c` hands the key to `world.c` `AW_BoundaryKey`; the marks are cleared with each new map),
and the collision passes a marked wall for every walking body that is not the player (`world.c` `AW_BoundaryPasses`,
asked in `SV_ClipToLinks`): moves, position tests and the stuck search alike. The player is held exactly as before,
as the opening's other invisible walls have always held the player alone (`aw_barrier.c`). The other clip walls (a
town frame's edge, an interior room's edge, a lava bed) still hold everybody. The `aw_clip` key is now read by the
engine, so the map load no longer prints a "not a field" line for each clip wall.

The native test is `tests/aga_boundary_wall_test.c` (the engine's own collision, stuck search and walk against the
courtyard's north wall): a resident inside an unmarked wall fails every step, inside a marked one walks out; the
player still stops at the wall's face.

## A creature collides only up to its drawn body

Every actor used to stand in the same person-sized box (0 to 33.25 units), creatures included. A creature lower
than a person therefore had a column of collision over its back where nothing is drawn. In Solstheim's sea the
levelled horkers (`bm_ex_horker_h20`) swim at their placed depth, wholly under the water surface, and their box
reached up to 11 units above it: a player walking on the water from Khuul stopped against open sea at cell -19,17.
The same column stood over every rat, mudcrab or scrib on land, and over 102 placed creatures in the water across
the map (slaughterfish, dreugh, horkers).

Since v0.0.69 a creature collides up to the top of its drawn idle pose (times its drawn scale), never higher than
the box it was given; people keep the person box. Only collision changes: the hull a creature walks the world
with, its eye height, its combat reach and its spell shells are as before. A step never lands on a body, as in the
original, so a low creature is walked around, not climbed. The original gives each creature the box of its own
model (OpenMW reads the model's "Bounding Box" node); the drawn top is the height that can be checked against what
the player sees.

The switch is `aw_actor_clip` (1, the default, written into `id1/default-game.cfg`; 0 gives the person box back);
`dbg actorclip` turns it the other way, `dbg actorclip on` or `off` sets it. The native test is `tests/aga_actor_clip_test.c` (the
engine's collision and walk with the horker's measured height: the walker on the water passes over it, meets it on
land, and never steps onto a low creature). `tools/world_seams.py` checks every creature of a build's actor table
against the water surface.

Since v0.0.70 a creature is also aimed at and struck in the box of its own model. The cliff racer is drawn as the
original draws it, its body about 50 to 75 units above the point it is placed at, but the aim, the crosshair's name and
the melee contact read the person box, which ends at 33.25 units: the racer was named under its body, where only its
tail hangs, and a swing at its drawn body could not connect. The original gives each creature the box of its model's
"Bounding Box" node (OpenMW 0.53 `components/nifbullet/bulletnifloader.cpp` and `apps/openmw/mwphysics/actor.cpp`), and
its melee contact reaches from the creature's feet up to twice that box's half height (`apps/openmw/mwmechanics/
combat.cpp` getHitContact). The builder reads that box for every creature record (`tools/creature_boxes.py`, written by
the actor library stage beside the bake as `id1/progs/creature_boxes.dat`, about 6 KB for the 375 creature records of the
three masters); the engine reads the table once at start-up and gives a creature its own box after its spawn box
(`engine/aga/src/aw_actor_clip.c`): the box the crosshair and `aw_aim actor` aim at, and twice its half height as the
melee contact height. For the cliff racer that is 36 to 110 units over its point and a contact height of 74; for a rat
0 to 15 and 15, for a kagouti 0 to 40 and 40. Collision keeps the box the creature was given; its own width and the
turning box are a later step. The switch is `aw_creature_box` (1, the default, written into `id1/default-game.cfg`; 0
gives the person box back for aiming and contact); `dbg creaturebox` turns it the other way. `aw_aim actor` prints the
aimed creature's box and contact height. The native test is `tests/aga_creature_box_test.c` (the racer's measured box:
the view on its body names it and the swing connects only with the switch on).

Since v0.0.76 that box, the contact height and the collision top are scaled by the creature's reference's scale times
its record's own (XSCL), as the original scales both the drawn creature and its collision box
(`apps/openmw/mwclass/creature.cpp` adjustScale). The 42 creature records of the expansions with a scale of their own
(a goblin grunt 1.2, a black bear 1.5, a durzog 0.8) were drawn and aimed at the size of their mesh before. A person
collides at his reference's scale only (the race is drawn, never collided: `mwclass/npc.cpp` adjustScale), so a person
placed below scale 1 now has his collision top lowered with it. The builder's table and the engine's rule are on
[ACTOR_RECORDS.md](ACTOR_RECORDS.md#a-creatures-own-scale); the native test is `tests/aga_creature_scale_test.c`.

## Checkpoint-013 architectural ghost volumes

The maintainer reported an invisible square obstruction after slopes/stairs improved.
Expanding only a convex piece's facet planes creates large solid spikes at acute
corners. Add six axial support limits before expanding each piece by the standing
player box. Point traces retain their original hull: the extra limits are only
needed for the expanded standing hull, saving memory and visibility-trace work.

A host grid found 246 old solid hits outside expanded model bounds and zero after
the change. Native comparison reproduced a false-solid point at (0,136,90): old
code refused to leave noclip, while the corrected image grounded the player and
walked across the square. This is a reproduced local defect, not proof that it is
the exact spot in the maintainer's screenshot or that all collision is now exact.
Use `aw_pos` and `aw_blockers` to report any remaining location.

## Eye-height audit, checkpoint-016 development

The maintainer's low-camera report is credible: the existing `view_ofs.z=13.3`
places the nominal eye 29.925 runtime units above the feet (119.7 source units),
before bob and network quantization. That value was a prototype choice, not
verified first-person parity.

The already-converted first-person skeleton's Camera bone is at 31.187569
runtime units above the source origin in the sampled unarmed pose. The owned
Nord race record gives male height 1.05999994: applying that scale gives about
33.0588 runtime units (132.235 source units). This is roughly 10.5% higher than
the old nominal eye. Verify reference origin, animated camera motion and race
transform against an original/OpenMW view before declaring exact parity.

At the pinned OpenMW revision, first-person camera tracking uses the animation's
Camera node (Head fallback), not the constructor's 124-unit third-person height.
Reference: [camera.cpp](https://github.com/OpenMW/openmw/blob/46bd4599203ee52ffc0f3e8edb3fc159a0303a49/apps/openmw/mwrender/camera.cpp),
`calculateTrackedPosition` and `processViewChange`. This is a behaviour audit;
no implementation is copied. The collision footprint should not be widened to
correct an eye-height discrepancy.

Checkpoint-016 now bakes this calibrated eye offset into `aw_eye_height` in both
worlds. Local first-person rendering reads the exact server value to avoid the
legacy signed-byte network view-height quantization. Quake walk bob remains.
`dbg eyeheight` prints the current values; an optional 4..24 offset permits A/B
comparison. This corrects the documented prototype value, not a claim of exact
animated camera parity for every race/equipment combination.

## Dev1 regression comparison, 28 September 2026

Maintainer reported that guards seemed smaller or the player taller. Recompiled the
maintainer's v0.0.17 snapshot and compared it with v0.0.18-dev1 on the same HDF,
scene, spawn and emulator configuration. Both native logs report eye offset
16.434 / eye above feet 33.059, player origin (16,44,60), and identical placed
NPC coordinates. Fargoth/guard MDLs and both BSP files are byte-identical to
the pre-UI scene. The matched native screenshots show the nearest guard at
roughly 89 pixels in both builds.

The UI reserves 48 bottom rows: the 3D viewport is now 320x152, compared with
320x200 when the previous debug strip was off. Horizontal FOV, pixel aspect,
projection scale, collision hull and eye offset are unchanged. The visual centre
moves upward by 24 pixels. FS-UAE scaling is another presentation variable;
these captures held it fixed. Do not rescale actors to compensate for framing.

Original-data caveat: free exploration still uses the calibrated Nord male
first-person fixture. The base master's pre-creation Player record is Dark Elf.
Creation must choose race/sex eye proportions explicitly; existing calibration
is not proof of every original in-game camera or character appearance.


## dev4 Balmora stair entrance

The Nord report at XYZ925,-290,62 identifies `ex_hlaalu_b_17`, reference 32631.
Its convex collision approximation seals the authored stair opening. Preserve
the authored surfaces as thin collision shells for both placements, 32631 and
32644. Native walking reaches XYZ1078,-292,144 through the previously blocked
entrance. Physical dimensions, selected race/sex eye height, step/slope rules,
bob and 90-degree FOV remain unchanged. The later deformed stair report at
XYZ613,-125,59 is a different asset and remains open; see the dev4 investigation.
