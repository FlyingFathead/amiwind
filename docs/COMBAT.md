# Combat and the Vivec Arena minigame

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [Playing the Vivec Arena (testing guide)](#playing-the-vivec-arena-testing-guide)
  - [Fight orders](#fight-orders)
  - [The script variable OnPCHitMe](#the-script-variable-onpchitme)
- [Combat playground](#combat-playground)
- [How combat works](#how-combat-works)
- [Blocking](#blocking)
- [Ordinary weapons and creatures that resist them (v0.0.61)](#ordinary-weapons-and-creatures-that-resist-them-v0061)
- [Weapons, stances and the debug menus (v0.0.61)](#weapons-stances-and-the-debug-menus-v0061)
- [First-person attacks (v0.0.76)](#first-person-attacks-v0076)
- [Spells, enchanted weapons and theft in a fight (v0.0.61)](#spells-enchanted-weapons-and-theft-in-a-fight-v0061)
- [The werewolf's claws (v0.0.68)](#the-werewolfs-claws-v0068)
- [A werewolf among people (v0.0.71)](#a-werewolf-among-people-v0071)
- [What a werewolf cannot use (v0.0.71)](#what-a-werewolf-cannot-use-v0071)
- [Where a body comes to rest (v0.0.71)](#where-a-body-comes-to-rest-v0071)
  - [A body on a slope lies along it (v0.0.76)](#a-body-on-a-slope-lies-along-it-v0076)
  - [What a body holds (v0.0.72)](#what-a-body-holds-v0072)
  - [A knocked-down or knocked-out actor (v0.0.71)](#a-knocked-down-or-knocked-out-actor-v0071)
- [An actor that cannot fight (v0.0.72)](#an-actor-that-cannot-fight-v0072)
- [Two-handed weapons](#two-handed-weapons)
- [Automated fights (v0.0.73)](#automated-fights-v0073)
  - [The stance (v0.0.73)](#the-stance-v0073)
- [Cost on a 68040](#cost-on-a-68040)
- [Known limits](#known-limits)

<!-- contents end -->

Melee combat is one shared layer for every NPC. The Vivec Arena minigame in
the debugger is its test room: pick an opponent, fight, read the result,
rematch. Development builds only; nothing here changes saved games.

**In the menu since v0.0.79 (experimental).** **Extras > Vivec Arena**, on the title
menu and in the menu of a running game, starts what the console starts: Practice
fight is `aw_arenapit` with the default opponent, Host duel and Join duel open the
Duel page, a picture with the buttons of the cable duel below, and Setup has its
serial speed. They need a game in progress and
bring you back to it as it was. [The pages and their keys](KEYMAPS.md#extras-and-the-vivec-arena).

**Planned.** The debug room stays the framework. The following modes are planned.

- **Solo** plays against an NPC. Choose **Preset fighter** or **Use stats from a save**.
  Show the character name, level and save title before confirming. Read a compatible
  AmiWind save into temporary storage and preview the fighter's level, attributes,
  skills and maximum health, magicka and fatigue. Choose an arena loadout and opponent.
  Start each fight at full resources. Keep the same fighter available for a rematch.
  Keep debug access off, as in every Arena mode and in network, dedicated and demo sessions.
- **1v1** opens **Host Duel** and **Join Duel** for a direct match. In the proposed
  [dedicated mode](NETWORKING.md#dedicated-vivec-arena-matches), both players join
  the same server. Use agreed arena loadouts and keep personal save imports in Solo.
- **The cable duel, a first test (v0.0.78-dev1, experimental).** Two Amigas joined by a
  null-modem cable fight in the Arena Pit, started from Extras > Vivec Arena or from the
  console with `aw_pit host` and `aw_pit join`, after a cable warning. Both use a fixed duel loadout. T taunts; the inventory,
  stats and magic windows pause nothing; the journal, map, Wait, Rest and saving are refused
  with a box; Always use best attack is left out of the duel (the solo Arena keeps it). Not
  yet played on two real Amigas. Details: [networking notes](NETWORKING.md#the-cable-duel-in-v0078-dev1).

The Solo picker reads a character sheet without loading the campaign. Leave equipment,
inventory, quests, location and world changes in the save. Disable campaign saves and
autosaves throughout the arena session. If a slot changes after selection, cannot be
read or fails validation, return to the picker with the reason. Never silently load a
different generation. Discard the temporary fighter on exit.

**Solo acceptance check.** Compare two saves with different skills and health limits.
Check the preview against the selected slot and the fighter in the pit. Try cancelling,
losing a round, winning, rematching and leaving. Verify that the active profile and
all save files are unchanged. Repeat with a damaged save and with a changed slot.
The current debug option `aw_arena_player 0` uses the active character. Choosing
a different save directly from the Arena menu is new work.

## Playing the Vivec Arena (testing guide)

Open the console (F10) and type:

```
dbgmode arenapit
```

The same mode answers to `dbg arenapit`, `dbg battlearena`, `dbg arenatest`,
`dbg arena`, `testarena` and `dbg combattest`. It captures the game you are
in and puts it back exactly when you leave.

1. A title card names the opponent and level ("VIVEC ARENA").
2. "FIGHT!" and the opponent attacks. Raise your hands with F and punch with
   the attack button. Stay in reach: about one step from the opponent.
3. The result: victory or defeat, the fight's time and seed, your hits and
   misses, damage dealt and taken (health / fatigue).
4. Enter rematches, S rematches with the same seed (the same rolls), N and B
   take the next or previous opponent, P lists opponents in the console, Esc
   or Ctrl+X leaves. F1 shows help at any time.

Choosing an opponent:

| Command | Opponent |
| --- | --- |
| `dbgmode arenapit` | the current opponent, at first the default (Mevil Molor) |
| `dbgmode arenapit list` | the Arena fighters, the gallery and how to pick |
| `dbgmode arenapit ultis salam` | a fighter by name or record ID |
| `dbgmode arenapit #12` or `12` | NPC number 12 of the NPC gallery |
| `dbgmode arenapit fargoth` | any NPC or creature record (the model the world draws it with, else a stand-in) |
| `dbgmode arenapit next` / `prev` | step through the fighters, then the gallery |

The Arena fighters (config/arena_fighters.json: Mevil Molor, Ultis Salam,
Farmin, Seanwen) are baked with 42 combat frames: idle, run, attack, hit,
knockdown and death (the alias writer limits frames by bytes, not count).
A knocked-out fighter stays on the ground until its fatigue returns. Gallery NPCs fight in their one gallery pose; any other
record borrows a resident's model. Statistics always come from the record
itself: level, attributes, skills, health, fatigue, best melee weapon, armour
and shield.

Where: `dbgmode arenapit pit` (the Vivec Arena Pit, when the build has it;
the default then), `floor` (the NPC gallery's floor) or `here` (the current
scene, the opponent appears ahead of you). Without the pit the gallery floor
is used, without that the current scene. Spectators leave; the two fighters
stand on the pit floor 300 units apart, facing each other, at full health and
fatigue.

You fight as the arena's set fighter, so fights test the rules with a capable character:
config/arena_player.json (default a level 9 Nord Monk: Hand-to-hand is a major skill, boiled netch
cuirass and helm, fists only). The builder computes its sheet with the original autocalculation and
writes arena/player.txt; `aw_arena_player 0` fights with your own character instead. Your character
comes back unchanged when you leave. The quick character screen will take this over when it lands.

Loadouts: `dbgmode arenapit loadout NAME` picks one of config/arena_player.json's
loadouts for the next fight: fists (default), sword_shield, mace_shield,
axe_shield, shortsword, spear, claymore. A shield needs a one-handed weapon.
`dbg combat loadout NAME` uses the same test sheet for fights in the world
(`dbg combat loadout off` ends it). An Arena visit has its own and gives this one
back; during the visit `NAME` is refused and `off` counts from its end. A weapon loadout fights with its own weapon and
shield, and the first-person hands and the weapon box show them, whatever your
character holds. Your own gear is not read, worn down or changed by such a fight.
With fists you fight with what your character holds.

Other switches:

- `dbgmode arenapit seed N`: the next fights use seed N (0: a new seed each
  fight; this is the cvar `aw_combat_seed`).
- `dbg combat readout on/off`: one console line per swing with the hit
  chance, the roll, the outcome and the damage (cvar `aw_combat_readout`,
  default on). Your own blows that land end with what the victim has left,
  for example `[fatigue 42 of 180, health 61 of 61]`, with `down`, `out` or
  `dead` when it is; a swing of yours that meets no one in reach says so
  (`out of reach`, with the gap and your reach, or `no one in reach` while a
  fight is on). Before v0.0.71 both were silent, so fist blows that only took
  fatigue read as no damage at all.
- `dbg combat`: status, both sheets, thinks per second, trace counts and the
  bytes per NPC. `dbg combat calm` ends every fight and every fight order
  (below), so nobody stays hostile; `dbg combat off` does the same and turns
  the layer off (`aw_combat`).
- `dbg combat music on/off`: the battle music switch (`aw_combat_music`).
- `dbg combat music`: the battle music's state: whether it plays, how many of the actors fighting you hold it, and
  for each its distance in original units and, when it fled, since when and why. `dbg combat music hold N`: the hold
  below in seconds, 0 to 600 (default 10, not saved); `dbg combat music hold 0` gives OpenMW's rule alone.
- `dbg combat slots N`: at most N actors fight at a time, 1 to 16 (cvar `aw_combat_slots`, default 16, not saved).
  4 is the cap before v0.0.68, kept for a comparison. Fights under way keep their slots.
- `dbg combat ways on`, the setting a game starts with: a walking fighter in a room takes the room's path grid to you
  when the straight way does not lead there ([below](#how-combat-works), "A target on another floor");
  `dbg combat ways off` leaves it the straight walk alone. Not saved.

### Fight orders

A fight a script or a conversation starts (StartCombat), a crime witness's attack and an ally's or a guard's join are
kept as an order on the actor's record: that it fights, and whom (the player or another actor). The order stays until
StopCombat, a paid fine, the actor's death or its target's, as the original keeps a combat package on the actor
(OpenMW 0.51 `mechanicsmanagerimp.cpp` startCombat, `aicombat.cpp`). A fight slot holds the actor only while it can
fight. So a StartCombat on an actor whose place is not loaded, or given while every slot is taken, is not lost: once a
second the orders whose actor and target are both loaded and alive within 7,168 original units of the player start
their fights, the nearest first, while a slot is free. The orders are saved with the game, and a fight between two
actors that a load or a return to their place starts again is against the same actor, not the player. New Game clears
them. `aw_mwscript_status` prints how many records hold an order and how many were kept, taken up later and ended
unfought this session. Up to v0.0.68-dev7 a StartCombat past the slots or on an actor that was not loaded did nothing,
and a kept fight between two actors came back as a fight against the player.

A person or creature that has just been spawned is put down without its box and is not solid until its first think, a
tenth of a second later, sets it on the floor and gives it its box. A fight holds the actor's own think until the fight
ends, so a fight that starts in that tenth of a second (on sight, by a script's StartCombat right after a placement,
the stats gym's partner put back after a kill) now runs that first think before it holds it: the actor stands up with
its box at the fight's start. Up to v0.0.74-dev4 such an actor fought the whole fight without a box, and every shot
passed through it.

### The script variable OnPCHitMe

When the player's blow reaches for an NPC or a creature, a hit or a miss, or the player's harmful spell lands on it,
the variable `OnPCHitMe` of that actor's own script is set to 1; the script sets it back itself, as in the original
(OpenMW 0.51 `mwclass/npc.cpp` and `creature.cpp` onHit). 32 scripts of the game declare it and 31 test it, 19 of them
on Solstheim: Toralf (`Toralf`) and his band, the other Raven Rock colony scripts, Hroldar the Strange, the Glenmoril
raven, the Ghost of Ulfgar the Unending; in Mournhold Gaenor, Karrod, King Helseth and Almalexia; on Vvardenfell the
vampires' cattle and four writ targets. The engine finds the variable by its name in the table a saved game names
script variables by, once per script. `aw_mwscript_status` counts the blows and the variables set. Up to v0.0.68-dev7
nothing set it. Not yet: the original's rule that an actor whose script declares the variable and whose Fight is 0
(25 records: the cattle, Hroldar, the raven, Ulfgar's ghost, the Almalexia of the last fight) does not fight back
when the player strikes it; here it fights back like anyone.
- `dbgmode arenapit setup`: fighter setup before the title card arrives with
  the quick character screen; until then fighters use their own sheets.

Since v0.0.33 `dbg combattest` enters the arena. The previous empty-floor
test (current hands, punch on an empty gallery floor) is
`dbg combattest gallery` (or `dbg combattest floor`, `dbgmode combattest`),
with its actions `idle`, `draw`, `lower`, `punch`, `center`, `help` and
`exit` as before.

## Combat playground

The combat playground is the Vivec Arena's set of test modes. The MiniWind preset `--miniwind-combat-playground`
builds a small image that starts in the Arena Pit and lists the modes. Pick a mode in the console with
`dbg playground MODE` (or `dbgmode combat MODE`, `dbgmode arenapit MODE`). `dbg playground modes` lists them.
Development builds only; nothing is saved.

| Mode | What it shows |
| --- | --- |
| `duel [opponent]` | The Vivec Arena minigame above: one opponent fights you. |
| `anim [actor]` | One actor plays every combat group of its animation table in turn, over and over: idle, walk, run, the attack groups of each weapon class (hand to hand, one-handed, two-handed, two-handed wide, bow, crossbow, thrown), the shield block, hits, knockdown, knockout and deaths. The bottom of the screen names the group and, in an attack group, its phase (equip, chop, slash, thrust, shoot, unequip). A baked Arena fighter has no animation table, so its animations play on the model of a skeletal resident of the scene. A model without a table plays its own groups. |
| `aggro [id, id, ...]` | Up to four actors who are not fighting yet. Each one decides on its own whether to attack, by the Fight rule below, and runs away by the Flee rule. The screen shows each actor's Fight, distance, rating and state (calm, HOSTILE, FLEEING, down, dead). Without names it uses the default cast: four NPC records with Fight 100, 90, 85 and a Flee-100 pacifist (config/arena_fighters.json `playground_casts`). They stand in a row along the Pit at 600 to 1,920 original units from you. |
| `group [N] [id, id, ...]` | N fighters (1 to 4; without names, the Arena fighters) all attack you at once. The screen shows each fighter's health and the measured cost of their thinks: thinks a second, mean and longest think in milliseconds. |
| `sounds [creature]` | Every combat sound in turn, one every 1.6 seconds, named on screen with its event (see Sounds below), then the sound generators of a creature record (default `daedroth`): left and right foot, swimming, moan, roar, scream and land. |
| `loadout NAME` | Your weapon and shield for the next fight (config/arena_player.json). |
| `creatures` | Says what creature fights do and do not have yet (see Known limits). |

A playground fighter is spawned from its record id, not placed in the world, so it has no live actor record. Since
v0.0.69 a bow, crossbow or thrown fighter there shoots the rounds its record carries (the record's own inventory, read
and never written; what it shoots is counted for that fight only), and out of rounds it takes up its best melee weapon
or its fists as every fighter does ([actor records](ACTOR_RECORDS.md#ranged-fighters)). Before, every ranged fighter of
the playground was out of ammunition at its first shot. A console `AddItem` reaches a fighter placed in the world (its
live record), not a playground fighter, and a rematch starts it again with its record's rounds.

The rules the aggro mode runs, with the game settings read from your master file:

- Attack on sight (OpenMW 0.51 `mechanicsmanagerimp.cpp` isAggressive, `combat.cpp` getFightDistanceBias,
  `actors.cpp` engageCombat). The effective Fight is Fight + iFightDistanceBase - fFightDistanceMultiplier x
  distance + (50 - disposition) x fFightDispMult. The distance is in original units. The actor attacks when the
  effective Fight reaches 100 and it can see you. Each actor checks about once a second (1 s, give or take 0.25 s).
  A player who is not sneaking is always noticed. With the original settings (20, 0.005, 0.2), a Fight-90 actor
  attacks within 2,000 units and a Fight-85 actor within 1,000. A townsperson with Fight 30 never attacks on sight.
- Disposition: creatures use 50. NPCs also use 50 until the actor record carries their disposition, so the
  disposition term is 0 for now.
- Flee (OpenMW `aicombataction.cpp` vanillaRateFlee and makeFleeDecision, `weaponpriority.cpp`
  vanillaRateWeaponAndAmmo). An actor with Flee 100 or more rates its Flee value. Any other actor rates
  (1 - health / maximum) x fAIFleeHealthMult + Flee x fAIFleeFleeMult, plus the distance term when that is not 0.
  A rating under 100 counts as 0. The actor runs when its rating beats the rating of its best action. Hand to hand
  rates 0. A melee weapon rates armour rating x fAIMeleeArmorMult + the weapon's best maximum damage x skill / 100
  x fAIMeleeWeaponMult. The original settings (7, 0.3) mean that only actors with a very high Flee ever run.
  The Flee weighed is the actor's own as it is now (since v0.0.76): a script's SetFlee or ModFlee counts from the
  fight's start, and at once when it runs during the fight.
  A fleeing actor runs for one second, then stands and watches. It runs again whenever you come within its reach.
  It decides again after three seconds (ActionFlee).
- The Flee rule is the switch `dbg combat flee on/off`. It is on by default since v0.0.66, as the original plays it
  (off: the earlier rule, where a fighter flees only when it cannot reach you). An NPC below iWereWolfLevelToAttack
  rates iWereWolfFleeMod against a werewolf, and a spell that is the fighter's best action rates against fleeing by
  its success chance ([MECHANICS_PARITY.md](MECHANICS_PARITY.md) row 16). The aggro and group modes switch it
  on for their session and restore it afterwards. The sounds rule (`dbg combat sounds on/off`, see Sounds) is on
  by default since v0.0.58; the aggro, group and sounds modes switch it on for their session too. Since v0.0.57 attack on sight also runs in the
  world for the creatures that wander (placed and levelled ones): the same rule, on the same one-second check, see
  [NPC pathfinding](NPC_PATHFINDING.md) "Aggro on sight"; `chim actors ambient aggro off` turns it off.

## How combat works

Every NPC the player hits starts fighting back; the Arena opponent is hostile
from the start. The same code runs for both. The rules are the original
game's, written independently; the OpenMW engine's source (0.51) is the
reference used to check them, and the numbers are the game settings read from
your own master file when the image is built.

- Hit chance: (weapon skill + Agility/5 + Luck/10) x fatigue term of the
  attacker, plus Fortify Attack, minus Blind, minus the defender's evasion
  ((Agility/5 + Luck/10) x its fatigue term + Sanctuary, at most 100) and its
  Chameleon and Invisibility (each fCombatInvisoMult x the magnitude, at most
  100); no evasion while knocked down or unaware, no defence at all below zero
  fatigue. Attributes and skills are the current ones (a Fortify Agility or
  Luck counts). A creature aims its melee blow with its Combat value, whatever
  it strikes with (its own attack, its fists or a weapon), and its shot with its
  Marksman as its sheet has it (its Stealth value), as in the original; before
  v0.0.70-dev6 its own attacks and fists took its Hand-to-hand, a Stealth
  skill, so a creature with a low Stealth value missed far more often
  (reference: `creature.cpp` evaluateHit). A roll of 0..99 below it hits. Fatigue term = fFatigueBase -
  fFatigueMult x (1 - fatigue/maximum). `dbg combat readout on` prints the
  chance and the roll of every swing. Reference: OpenMW `combat.cpp`
  getHitChance, `creaturestats.cpp` getFatigueTerm and getEvasion (the effects
  since v0.0.63).
- Reaching the target: how your melee swing finds its target is a saved
  setting, Melee hits under Options > Controls (the console's
  `dbg combat melee exact`, `dbg combat melee cone` and `dbg combat melee large` set the same value).
  Exact (the default) strikes the actor on the crosshair's vertical line: a
  low creature in front of you (a mudcrab, a rat, a kwama forager, a scrib) is
  struck looked at level as well as looked down at, as the original allows,
  while one beside the crosshair is not. Its body has to be within the
  original's up-and-down tolerance of your view (fCombatAngleZ, about 42
  degrees), within the weapon's reach of you (measured to its body, so the
  front of a long creature counts), less than that reach above your head or
  below your feet, and in sight. While you sneak, the line starts from the
  lowered view you see. Before v0.0.74 the swing that started a fight looked
  along the crosshair's thin line alone, from the standing eye: it passed over
  every low creature looked at level, and ran out before a distant one looked
  down at, so standing blows missed it while sneaking ones hit. Morrowind cone
  strikes, as the original does, the nearest living actor in front of you
  within the weapon's reach and the original's hit cone (fCombatAngleXY to the
  side, fCombatAngleZ up and down from eye level, about 42 degrees each), in
  sight, whether it fights you yet or not; the crosshair plays no part. In
  Exact, when the crosshair is on nobody, the nearest fighter in that cone is
  struck, or an actor that cannot fight and stands still (the Heart of
  Lorkhan, which never starts a fight; since v0.0.76). The crosshair finds
  no one while you fly (noclip), so then the cone alone decides. A flyer such as
  a cliff racer can be struck this way while it hovers beside the crosshair.
  The target's height in that cone is a creature's own: twice the half height
  of its model's Bounding Box node (since v0.0.70; before, every actor had
  the person box's 33.25 units, under the cliff racer's body), see
  [PLAYER_MOVEMENT.md](PLAYER_MOVEMENT.md) and `dbg creaturebox`.
  Larger hitboxes uses Exact first. If that finds nobody, you get up to
  3 units of aim tolerance on either side and 10 above a creature with its
  own box up to 22 units tall below eye level. A dagger reaches 32 units.
  The real body must still be visible and in reach. Your hit chance,
  damage, walking collision and ranged attacks stay the same.
  A swing that reaches nobody is not a miss of the dice: it only costs fatigue.
  Console: `dbg combat contact on/off` (on by default; off = the crosshair
  alone, the earlier rule); `dbg combat` counts the swings the cone found and
  the blows each Melee hits rule found its target by. With
  `dbg combat readout on` every blow that finds a target prints a line such as
  `Combat: your blow finds Mudcrab by the crosshair's column (gap 12, reach 32)`
  (by the crosshair's column, its ray, the hit cone, the Morrowind cone or larger hitboxes).
  Reference: OpenMW `combat.cpp` getHitContact, isInMeleeReach and
  getDistanceToBounds.
- Weapons: short and long blades, blunt weapons, axes and spears, one- and
  two-handed, each with its own skill. Damage: minimum + (maximum - minimum)
  x swing strength for the attack type (chop, slash, thrust), times the
  weapon's condition (current / full) and fDamageStrengthBase + Strength x
  fDamageStrengthMult x 0.1. Every swing in reach wears the weapon by
  fWeaponDamageMult x damage (at least 1, a miss 1); at 0 it breaks and the
  fighter continues with fists. Reference: `npc.cpp` Npc::hit, `combat.cpp`
  adjustWeaponDamage and reduceWeaponCondition. A person's weapon and shield
  start a fight at the condition its sheet holds (the record's full health;
  from v0.0.54 to v0.0.76 the sheet's condition was not read, so they never
  wore). A thrown weapon has no condition: its shots never wear it and its
  damage never falls (OpenMW `store.cpp`: the thrown type has no health). Since
  v0.0.76 a person's or creature's weapon that breaks leaves its hand at once,
  with no put-away, and it fights with its fists (a creature with its own
  attacks) until its next think, when it takes up its best weapon left; the
  broken one rates 0 for the rest of the fight (`weaponpriority.cpp`
  rateWeapon: an item at 0 health), another of the same kind it carries is
  whole. A shield that breaks on a block leaves its arm and it blocks no more
  (`combat.cpp` blockMeleeAttack). The condition lost is not kept on the
  record after the fight yet. `dbg combat` counts the weapons and shields broken
  ("Broken in a fight").
- Attack type: your movement when the swing starts picks it (forward or back:
  thrust; sideways: slash; standing or diagonal: chop), or the weapon's best
  attack (highest minimum + maximum), the original "Always use best attack"
  option, in Options > Prefs (`aw_combat_best_attack`, `dbg combat bestattack
  on/off`; one saved setting, the menu and the console show the same value).
  It is off by default, as in the original (from v0.0.63 to v0.0.77 it was on
  by default, and nearly every blade swung a chop). A configuration saved
  before v0.0.78 is switched off once; switch it on again in Options > Prefs.
  Best attack changes the damage of a blow, not its chance
  to hit. With fists the attack type does not change the damage. NPCs pick an attack weighted by
  its average damage. Swing strength: yours is how long you hold the attack
  button until the strike (the punch plays at once, so the hold stands in for
  the original draw-back); an NPC's is random. Reference: `character.cpp`
  getMovementBasedAttackType and getBestAttack, `aicombat.cpp`
  chooseBestAttack.
- Hand to hand (the player's punch): Hand-to-hand skill x (fMinHandToHandMult
  + (fMaxHandToHandMult - fMinHandToHandMult) x swing). It drains fatigue;
  only a knocked-down victim loses health (x fHandtoHandHealthPer).
  Strength does not count (the original rule). Reference: `combat.cpp`
  getHandToHandDamage. Worked through with the game's numbers (Hand-to-hand
  100 against Terenu Uveran in Ulummusa: fatigue 180, Endurance 33, no armour,
  Unarmored 20, so an armour rating of 2.6): a quick tap (swing 7 %) takes
  12.9 fatigue, a full swing 50; she is out once her fatigue is below 0, and
  then a full swing takes 50 x 0.1 x 1.5 = 7.5, 5.6 after armour, and a tap
  the 1-point minimum; from -45 fatigue she is out for about 14 seconds (3.16
  a second back). The health bar shows no fatigue, so the first blows look
  like no damage; the readout's own lines show it.
- Armour: health damage x max(damage / (damage + armour rating),
  fCombatArmorMinMult), at least 1. The rating weighs cuirass 0.3; shield,
  helm, greaves, boots and pauldrons 0.1; gauntlets 0.05; empty slots count
  the Unarmored skill. Reference: `combat/local.lua` adjustDamageForArmor and
  getArmorRating.
- Difficulty (Options > Prefs, `aw_difficulty` / `dbg difficulty`, -100 to 100,
  0 the default): after armour the health damage of a blow or shot between you
  and another is scaled by the game's fDifficultyMult (5): above 0 a hit on you
  takes x (1 + d x 5) and yours x (1 - d / 5), below 0 a hit on you x (1 + d / 5)
  and yours x (1 - d x 5), d the difficulty / 100 (at 100: x 6 and x 0.8); a hit
  between two others is not scaled, nor fatigue damage. As in the original; there
  was no difficulty before v0.0.70-dev7. Reference: `combat/common.lua`
  adjustDamageForDifficulty.
- Block: a shield with a one-handed weapon (fists and two-handed weapons
  cannot block), the attacker in front (fCombatBlockLeftAngle..
  fCombatBlockRightAngle), not staggered or down; since v0.0.70-dev6 also in the
  middle of the defender's own swing, as in the original (before, a swinging
  defender never blocked). Rolled only after a
  hit: (Block + Agility/5 + Luck/10) x (swing x fSwingBlockMult +
  fSwingBlockBase), x fBlockStillBonus when not moving forward, x the fatigue
  term, minus the attacker's (skill + Agility/5 + Luck/10) x fatigue term,
  clamped to iBlockMinChance..iBlockMaxChance. A block stops the damage, wears
  the shield by it (at 0 the shield is gone), costs the blocker
  fFatigueBlockBase + load x fFatigueBlockMult (the load over the capacity,
  at most 1) + weapon weight x swing x fWeaponFatigueBlockMult fatigue,
  plays the shield's light, medium or heavy armour hit sound and the original
  block animation. Reference: `combat.cpp` blockMeleeAttack. "Not moving
  forward" is the forward key, as in the original (sideways or backwards still
  counts as standing). Since v0.0.70-dev6 a person's or creature's block plays
  from the clip's start ("block start", after the blow, as the original plays
  it; it began at the clip's hit moment), and the next swing, shot or cast may
  start under it, as in the original; a defender that blocks in the middle of
  its own swing or cast goes on with it and its blow still lands (the original
  raises the shield arm over the attack; one whole-body pose here shows the
  attack). A creature with a weapon and shield (golden saints, goblins,
  rieklings, skeleton champions) carries its shield on its fight sheet and
  blocks by the same rule; its shield adds no armour rating, as in the original.
  Reference: `character.cpp` refreshHitRecoilAnims and readyToStartAttack.
  The AmiWind miss style's block (a failed roll shown as a block) still plays
  from the clip's hit moment, so the shield is up at contact.
- Critical strike x fCombatCriticalStrikeMult, and no evasion, on a resident
  that was not yet fighting and does not notice you: the awareness check of the
  original (your sneaking, Chameleon and Invisibility against its Sneak,
  Agility, Luck, Blind and fatigue, easier from behind; a creature's Sneak is
  its Stealth value), asked at your first blow or shot. If you do not sneak it
  notices you. Before v0.0.70-dev6 every first blow was a critical strike.
  One swing strikes once: up to v0.0.74-dev4 a first blow or shot that started
  a fight while no other fight was on was struck a second time at once, at no
  strength (a bow loosed a second arrow at no draw), because the new fight took
  the swing still playing out as a new one.
  `dbg combat` counts the first blows and the unaware ones. Reference:
  `npc.cpp` hit, `mechanicsmanagerimp.cpp` awarenessCheck. x fCombatKODamageMult
  on a knocked-down victim. A shot (an arrow, a bolt, a thrown weapon) on a victim
  that does not notice the shooter, or is down, or both, takes x
  fCombatKODamageMult (1.5) once, with the critical sound when it is not down,
  and never the blow's critical multiplier, as in the original; before
  v0.0.70-dev7 a sneak shot took the blow's x 4 (x 6 on a victim also down).
  `dbg combat` counts such shots. Reference: `combat.cpp` projectileHit.
- Every damaging hit staggers the victim briefly (no block meanwhile). A
  person struck in the middle of its own swing, shot or cast goes on with it
  and its blow still lands; the stagger runs under the attack and ends with it.
  A creature that is attacking or casting is not staggered at all. Only a
  knockdown or a knockout cancels an attack. As in the original; before
  v0.0.70-dev6 every damaging hit replaced the victim's attack, so a fast
  attacker could keep an enemy from ever striking. `dbg combat` counts both
  cases. Reference: `character.cpp` refreshHitRecoilAnims and
  updateWeaponState.
- Knockdown when health damage reaches Agility x fKnockDownMult and a roll
  passes the odds (iKnockDownOddsBase + Agility x iKnockDownOddsMult / 100;
  Agility 100 is immune). The damage weighed is the blow's before armour
  (after the critical and knocked-down multipliers), as in the original; before
  v0.0.70-dev6 it was the damage left after armour, so a well armoured fighter
  was knocked down less often. Reference: `combat/local.lua` onHit and
  applyStagger. It lasts the original knockdown clip (2.7 s): no
  moving or acting, 50 % more damage taken, no evasion. Below zero fatigue a
  fighter is knocked out until fatigue returns (fFatigueReturnBase +
  fFatigueReturnMult x Endurance per second); its knockout clip goes round its
  loop while it is out, and once its fatigue is back the clip plays on to its
  end, the get-up, with the fighter still down, as in the original (before
  v0.0.70-dev6 it stood up at once, a jump cut; `dbg combat` counts the
  get-ups; reference: `character.cpp` refreshHitRecoilAnims). A knocked actor lies on the ground where its fall
  carries it and gets up there ([below](#a-knocked-down-or-knocked-out-actor-v0071)). You too: the view drops to the
  floor and your movement and attacks are locked (the console still works);
  you get up over the end of the clip, or shortly after a knockout. Reference:
  `npc.cpp` Npc::onHit, `character.cpp` hit states, `actors.cpp`
  calculateRestoration.
- An NPC that cannot reach you (no route found by the companion's navigation: stuck ping, then the
  step-cell search) never warps and never gives up: it flees, running straight away for one second,
  then stands and watches, and decides again every three seconds, so it comes back as soon as you
  are reachable. Reference: `aicombat.cpp` (no path: flee; flee cooldown 3 s; no combat timeout).
  With the combat readout on (the default) its line says where it gave up: its place and yours, the
  gap between the two bodies and how high your feet are over its own, so a flight in the open can
  be told from a player out of reach on a rock.
- A target on another floor (v0.0.79; `dbg combat ways off` takes it away). A fighter walks straight at its target and round
  what stands in the way. With you on a gallery or a walk over its head that brings it to the spot under you, where it
  can neither strike nor shoot, and there it stayed: a skeleton archer in the Andrano Ancestral Tomb did, with the stairs
  up to you in the same room. In the original a fighter in range and in sight needs no way; any other walks the way
  planned from where it stands, which takes the stairs, and only with no way at all does it stay near you or flee
  (reference: `aicombat.cpp`). Here a walking fighter asks its room's path grid when you are out of its
  sight and more than 32 map units above or below its feet, or when its straight walk is lost. It goes from grid point
  to grid point, faces the way it walks and leaves the way as soon as you are in its range and in sight, or on its floor
  in sight with the line between you clear. Where the grid has no point on your floor that it can come to, it does as
  before. The limits: one search of the grid per fighter per second at most, and none while you are in its range and in
  sight; up to 16 points of the way are kept and walked in between; all the fighters together look at no more than 64
  points in a frame. A larger grid is therefore searched over several frames, one fighter's search at a time: until its
  way is found a fighter walks on as before, and one whose straight walk is lost stands and does not flee. Flyers, swimmers and everyone outdoors keep their
  own way. `dbg combat` says it on its "Ways over the room's path grid" line: the searches, the ways taken, the points
  walked to, the ways ended and given up, the searches that found none, the grid held with its bytes, and the most
  points looked at in one frame. The cost: one search reads every point of the room's grid once (58 points in that
  tomb; the median room has 24, the largest 217), one to seven box traces for its start, and the time and memory in
  [NPC pathfinding](NPC_PATHFINDING.md#a-fighters-way-in-a-room-v0079).
- Chases beyond the collision (v0.0.76). Outdoors the game holds the collision of the ground only around you (as far
  as the view distance plus a margin, about 396 units at the default view distance of 300), while a fight can start
  farther out. Before v0.0.76 a walking fighter out there found no ground under any step, its route search gave up and
  it fled from you on open ground ("cannot reach you and flees", seen with grey wolves in the forests of Solstheim at
  gaps of 868 to 1186 units) and never moved, its flight failing the same way. Now a walking fighter beyond the
  collision comes straight at you, as OpenMW's actors go straight at their target where there is no navigation mesh
  (`pathfinding.cpp` buildPath), with no traces: its feet follow the distant terrain layer where the area has one
  (Vvardenfell), else they climb or drop toward your height at the walk's steepest slope, within the lowest and
  highest ground of the chunk under it. It does not step onto water (the layer's surface at the water level, or a
  chunk that is all water) or up a rise the walk does not take (the layer's surface). Where it reaches the held ground
  it is set on the floor there and finds its way on the real collision, so a player on a roof, across deep water or up
  a cliff still makes it flee; refused steps out there count as its route search's stalls, and after 20 in a row (2
  seconds) it flees. Flyers and swimmers already came straight at you. `dbg combat` says it on its "Chases beyond the
  collision" line: the steps taken (on the distant terrain layer), the steps refused at water and at a rise too steep,
  the chases given up, and the fighters set on the held ground (and those that found no floor there). Its cost is two
  ground lookups, at most two chunk ranges and two terrain layer samples of four heights a think (at most six where the
  ground falls off under him), no trace; the route search it replaces cost up to two traces and the step three. Setting
  him on the held ground takes up to two traces (up, then down), once, and again at each think while no floor is found.
  A fighter out there who stands on a bridge, a deck, a quay or a rock waits on it (v0.0.78): when his feet are more than
  a stair over the terrain under his whole body, no step is taken, in a flight neither, because nothing beyond the
  collision tells how far a deck goes on, how it slopes or where it is broken. When you come near enough for the
  collision to reach him (about 396 units at the default view distance) he is set on the deck and comes to you over it.
  "dbg combat" counts the waits. Before v0.0.78 his first step put him on the terrain below (Snowy Granius on the Dwemer
  bridge before Arkngthand, from 623 to 391), where neither could reach the other.
- A fighter that cannot fight its target at all gives up (v0.0.74, OpenMW 0.53 `aicombataction.cpp` canFight,
  `aicombat.cpp` attack). It asks at each reaction, fleeing or not, in the original's order: a target hidden by
  magic (Invisibility, or Chameleon 75 or more) that it does not notice; for a creature that only swims, a target
  not even knee deep in the water; a target within its attack distance and in sight can always be fought; for a
  creature that only walks, a target walking on the water; for a creature that only walks or only flies, a
  swimming target; for a bipedal or flightless one, in an exterior, a target levitating higher than its attack
  distance over it and over the ground; a fighter that flies or swims, one levitating and one swimming can still
  fight; otherwise a target straight above or below it cannot be fought. When it cannot fight you after a blow,
  shot or harmful spell between the two of you (a hit or a miss), it flees, asking again at each reaction; else its
  fight ends. Its own harmful spell that reaches you counts since v0.0.76; before, only blows, shots and your spells
  did, so a caster that had fought you with spells alone ended its fight once you stood below it (Dagoth Ur on his
  balcony when you dropped to the bridge under it), and did not come after you. None starts a fight on sight against a player hidden by magic or one it cannot fight. Its awareness
  of a hidden player uses the roll kept for five seconds, where the original rolls anew. `dbg combat` counts the
  reasons on its "Can fight" line. Before v0.0.74 nothing asked this: a water creature went after a player on land,
  anyone after an invisible player, until its route gave up.
  The attack distance is the original's: with a spell readied (any spell, a summoning too) 1000 units, with fists or a
  melee weapon 128 units times the weapon's reach. "Straight above or below" is the original's last test: the distance
  between the two less the height between them is no more than the two bodies' half depths together (about 57), so
  for a player 600 units below a fighter's feet it holds within about 270 units of the point straight under it.
  A caster above a swimmer therefore casts while it sees him; out of sight, near the edge over him, it cannot fight him
  and flees, comes back once the flight's 3 seconds are over and may flee again: the original's rule, not a fault.
  Since v0.0.75 each such line ("cannot fight you ... and flees", "... its fight ends") is followed by a line with its
  numbers: its place and its target's, the gap between the bodies and the height of the target's feet over its own
  (original units, as the next action's line), whether it saw its target at its last test and its attack distance.
- A creature whose Fight cannot reach 100 at any distance never attacks on sight, as in the original
  (Fight plus 20 near you, less with distance): a scrib (Fight 50) goes on with its wandering when
  you come near, as it does in the original.
- Every swing costs fatigue: fFatigueAttackBase + load x fFatigueAttackMult +
  weapon weight x swing x fWeaponFatigueMult (the load counts since v0.0.66;
  the original masters set both load factors to 0, a mod may not). Reference: `combat.cpp`
  applyFatigueLoss.
- After a swing, a shot or a cast a character waits fCombatDelayNPC and a creature fCombatDelayCreature, each plus
  up to 0.9 s (OpenMW 0.53 `aicombat.cpp` startAttackIfReady). Since v0.0.74; before, creatures waited the
  characters' delay. The original masters set both to 0.1 s, a mod may not. `dbg combat` counts the delays by kind.
  The delay counts down by 0.25 s (the reaction time) at each reaction that finds the fighter ready to attack with
  its weapon out, and such a reaction starts no attack, so the next attack waits at least one reaction after the
  swing ends; a fight starts with no delay. Since v0.0.74; before, the delay ran down with the time since the
  fighter's last think, part of the swing included, and the next swing could follow almost at once.
- A fighter starts its swing once the gap between the two bodies is within its
  whole reach (fCombatDistance x the weapon's reach, x fHandToHandReach with
  the fists), as in the original; before v0.0.70-dev6 it stepped in to 80 % of
  it first, so a spear or staff fighter came closer than the original's.
  Reference: `aicombat.cpp` attack, `aicombataction.cpp` getCombatRange.
- Chase and flee speed (v0.0.66): every fighter moves at its own speed. An NPC
  runs at its run speed from Speed and Athletics, a creature moves at its walk
  speed (fMinWalkSpeedCreature + Speed / 100 x (fMaxWalkSpeedCreature -
  fMinWalkSpeedCreature); creatures do not run faster), a flyer by the fly
  speeds, a swimmer by the swim speed. Until v0.0.65 every fighter chased at
  one fixed 200 game units a second, about 2.4 times the run of an NPC with
  Speed 50 and Athletics 45 (82.5 game units a second);
  `aw_combat_speed` above 0 still sets such a fixed speed. Reference:
  `npc.cpp` and `creature.cpp` getMaxSpeed, `actor.hpp` getSwimSpeedImpl. The
  formula table: [MECHANICS_PARITY.md](MECHANICS_PARITY.md).
- Rolls come from one seeded generator per fight (xorshift, 4 bytes), so a
  seed replays a fight swing for swing when both fighters act the same.
- Levelling: your stats in these rolls are your character's own (skills, attributes, level), so a skill or
  attribute raised by levelling changes your hit, block and damage chances from the next fight on. Your blows that
  pass the hit chance train their weapon's skill (Hand-to-hand for fists), a blocked one and one of no effect too, as
  in the original (since v0.0.74-dev2; before, only a blow that landed with an effect trained it; reference:
  `npc.cpp` hit, the use before the block), a block trains Block, and a blow that hurts you trains
  the armour skill of the piece it lands on (Unarmored for an empty slot). Reference: `combat/local.lua`. The rules
  of the training and the level-up: [Levelling](CHARACTER_CREATION.md#levelling).
- The red hue when you are hurt (v0.0.67): the screen takes a short red hue whenever your health drops, from a
  blow, a spell, a fall, lava or drowning. The original shows its hit overlay texture at full strength on every loss
  of health and fades it out over half a second (OpenMW `mwgui/windowmanagerimp.cpp`,
  `WindowManager::activateHitOverlay`). AmiWind draws it as Quake's damage palette shift, in the overlay's own colour
  and strength read from the game data (`textures\bm_player_hit_01`: dark red 129 0 0, a mean opacity of about 15 %
  of the screen). It fades over the same half second. Before v0.0.67 only a blow showed a flash, at a strength that
  a small hit barely moved.
- Actors a script keeps out of the world (v0.0.67; fixed in source after the third snapshot, still to be seen in play): a person or creature its script has disabled starts no fight
  and joins none (on sight, by a script's StartCombat, as a crime witness, as an ally or as a resumed fight), and its
  wandering stops until a script enables it again; one disabled during a fight leaves it. The original takes a
  disabled reference out of the scene (OpenMW `mwworld/worldimp.cpp` World::disable), so nothing fights it. Before,
  only its model was taken off: the eight fabricants of Plaza Brindisi Dorom, which their own scripts disable until
  the attack on the city begins, attacked a new player on sight and were drawn again for the fight.
- A fight belongs to the actors in it (v0.0.67; fixed in source after the third snapshot, still to be seen in play): a map change (a door, a teleport, a load) drops the fights of the
  map left before the new map's actors spawn; an actor of the old map that was fighting takes its fight up again
  when the player returns to it, from its own entry in the world's change list. Before, the new map's actors that
  took the fighters' places in memory attacked at once: after a fight in Plaza Brindisi Dorom, both Gaenors of the
  Temple Courtyard, or two merchants of the Great Bazaar. `dbg combat` counts the fights refused for a disabled
  actor and the fight slots dropped at map changes.

## Blocking

The original game has no block button: blocking is automatic whenever a shield
is equipped (the rule above). The automatic block is the default (project
decision, 7 November 2026). AmiWind adds a held block as an option, an AmiWind
extension that is switched on in Options > Controls:

- Blocking: Automatic (default, `aw_combat_block 0`): the original rule, the
  shield blocks by itself and the button does nothing.
- Blocking: Hold to block (option, `aw_combat_block 1`). Hold the right mouse
  button (the Block action in Options > Controls) to raise your shield. You
  block only while it is held, and each blow is still decided by the original
  formula and settings above (Block skill, Agility, Luck, swing, fatigue,
  facing, 10 to 50 % chance): the button decides when you block, your skill
  decides whether the block holds. While you guard you cannot swing: let go to
  attack. "Guard" shows under the crosshair. Without a shield (or with a
  two-handed weapon or fists) there is nothing to raise and the console says
  so. In third person your body raises the shield (the original block
  animation: it rises to the block's hit key and stays up while you hold, and
  plays out after a blocked blow). In first person a block gives the shield's
  sound and a kick of the view; a first-person shield model is a later step.

NPCs always block the original way (automatic, by their skill), with the
block animation of the animation kit and their shield's sound; only fighters
with a shield and a one-handed weapon can block, which is why most residents
never do. Your character from the character creation carries no shield yet;
the arena loadouts with a shield (for example `dbg combat loadout
sword_shield`) can block. Console: `dbg combat block hold|auto`; `dbg combat`
reports the mode and the blocks of the fight (yours and the NPCs').
References: UESP Block (automatic blocking), OpenMW `combat.cpp`
blockMeleeAttack and `character.cpp` (isReadyToBlock, the block hit state).

Two switches, both in Options > Controls and saved with the game settings:

- Combat style: AmiWind (default) or Original Morrowind (`aw_combat_miss` 1 or
  0). Original: a failed roll is a swing through the air with the miss sound.
  AmiWind (an AmiWind extension, not in the original): the defender visibly
  avoids the blow. With a shield and a plausible block (one-handed weapon,
  facing the attacker, not busy) it raises the shield (the original block
  animation and the shield's sound; no damage and no shield wear, since the
  roll missed); otherwise it dodges: the original game has no dodge
  animation, so the dodge is a quick step aside, a few frames of the side
  walk plus a real 10-unit move through the collision (no warp). Your own
  dodge slides the view aside the same way, to your right, else to your left,
  and since v0.0.75 only onto ground you can stand on within a step down (the
  original's step down, 62 units, and its steepest walkable slope): at a
  ledge's edge the slide stops or goes the other way, so a run of misses never
  carries you off a ledge (before, six misses in a row could walk you off one;
  swimming or flying, no ground is asked). The swing is resolved once, at
  its contact time; the reaction only presents that result (no second roll,
  no block skill or shield effects for a cosmetic block) and starts at the
  same moment, the block clip at its hit key so the shield is up on contact.
  A swing out of reach is just a swing (no reaction). A fighter that is
  mid-swing, staggered, down, fleeing or dead does not react. Behaviour
  reference (ideas only): the OpenMW mod "Can't Touch This - Combat Miss
  Feedback" (see docs/ROADMAP.md).
- Dice rolls: On (default, `aw_combat_dice 1`, the original rolls) or Off
  (`aw_combat_dice 0`, an AmiWind extension): every swing in reach hits,
  nothing is blocked, a knockdown happens whenever the damage reaches
  Agility x fKnockDownMult (no odds roll) and NPCs swing at half strength.
  Damage, armour, fatigue and condition work as with dice.

Battle music: while an actor that fights the player is within 7,168 original
units of the player (OpenMW's actors processing range, the whole distance in
three dimensions) the battle playlist plays; when the last one is down, out of
that range or behind a door, the explore playlist returns in the next frame,
each switch starting a new track (OpenMW `scripts/omw/music/music.lua`: the
battle playlist outranks explore while an actor within that range has combat
targets). Before v0.0.76 an actor counted at any distance, so a fight left
behind kept the battle music for good. The same range decides whether you are
in a fight for reading a carried book, using a soul gem and the autosave.
When the player dies the special
death track plays once; it plays only then (an area change is never read as a
death: the combat frame waits for the spawned player).

The battle music's hold (an AmiWind rule, `dbg combat music hold N`, default 10
seconds): OpenMW keeps the battle music for an actor that flees, because its
fight goes on through the flight, so one that cannot reach you (a slaughterfish
in the water beside you on the shore, a creature whose way to you is lost) kept
it playing as long as it stayed near. Here an actor that fled (it cannot reach
you, cannot fight you, or fled by its Flee rating) stops holding the battle
music 10 seconds after its flight, unless since then it attacked, a blow, shot
or harmful spell passed between it and you, or it came 256 original units
nearer you than where it fled. Its fight goes on as in OpenMW: within 7,168
units you still cannot rest or wait (unless it only swims: a pure water
creature never stops a rest, [Resting](RESTING.md#when-the-window-will-not-open)),
and it attacks again when it can reach you, which brings the battle music back. With the readout on, the console says why the music ended (`Combat: the
battle music ends: ...`); `dbg combat music` shows each actor's part.

Tombs and caves (decided for the project, v0.0.61): while one of the original's
dungeon ambience markers loops (the ancestral tombs' haunted sound and spirit
voices, the caves' drip and wind) the explore playlist rests and only the
ambience is heard. The battle playlist still starts when an enemy attacks, and
after the fight the ambience alone returns. The original and OpenMW keep the
explore playlist on everywhere; this is an AmiWind choice.

The enemy's health bar: the original HUD's yellow bar of the health bar's
size, just above it, appears for fNPCHealthBarTime seconds (3) after each of
your attacks that reaches the enemy, hit or miss, and fades over the last
fNPCHealthBarFade seconds (0.5) (OpenMW `hud.cpp` setEnemy /
updateEnemyHealthBar, `openmw_hud.layout` EnemyHealth). On the 8-bit screen
the fade is a stipple. It is the same for NPCs and creatures; since v0.0.63 a
swing that finds its target by the hit cone (above) shows it too, so a cliff
racer beside the crosshair gets its bar from the first swing that reaches it.

Sounds: the original sound records, read from your master file and converted to 11 kHz. Which sound plays for what
follows OpenMW 0.51; the rule is the switch `dbg combat sounds on/off` (on by default since v0.0.58; off plays one
sound per outcome, as before). Your own footsteps are a separate setting, off by default (`dbg footsteps on/off`
and Options > Audio); NPC and creature footsteps play with the rule. With it on:

| Event | Sound record | Rule from |
| --- | --- | --- |
| Every melee swing, hit or miss | Weapon Swish (a werewolf's: WolfSwing, since v0.0.74) | `character.cpp` prepareHit, playSwishSound |
| A werewolf's blow connects (blocked or not) | WolfHit (since v0.0.74) | `combat.cpp` getHandToHandDamage |
| Your swing misses | miss (only for the player's swings) | `combat/local.lua` onHit |
| A blow is blocked | the shield's Light, Medium or Heavy Armor Hit | `combat.cpp` blockMeleeAttack |
| A punch tires (no health damage) | Hand To Hand Hit or Hand To Hand Hit 2 | `combat.cpp` getHandToHandDamage |
| A blow takes health | the armour piece struck: Light, Medium or Heavy Armor Hit (none for an empty slot), then Health Damage | `combat/local.lua` pickRandomArmor, applyArmor, onHit |
| A critical strike | critical damage | `npc.cpp` hit |
| Knocked down or killed | Body Fall Medium (the earlier sound; the original plays it from the animation) | `character.cpp` |
| NPC footsteps | FootBare, FootLight, FootMed or FootHeavy Left and Right by the boots worn; FootWater and Swim in water | `npc.cpp` getSoundIdFromSndGen ([ANIMATION.md](ANIMATION.md)) |

The piece struck is picked as OpenMW picks it: cuirass 30 %, helmet, greaves, boots and each pauldron 10 %, each
gauntlet 5 %, the shield 10 %. Each combat sheet carries the armour class of each of those slots.

Creatures: the builder writes every creature record's sound generators (combat/sndg.txt; the SNDG records) by
OpenMW's rule (`mwclass/creature.cpp` getSoundIdFromSndGen): the creature's own generators of each type, else
those of the first other creature with the same model, else the generic ones; one of a type's sounds is picked at
random. Types: left and right foot, swim left and right, moan, roar, scream and land. In Morrowind.esm: 260
creatures, 147 sounds. The combat playground's `sounds` mode plays them; creature fights (see Known limits) will
use the same table.

Voices: the layer calls one voice hook per event (the fight starts, the NPC swings, takes a hit, flees, dies);
the character animation kit plays the original combat lines through it (the "hit" voice when an NPC loses
health, OpenMW `npc.cpp` onHit). The attack line (iVoiceAttackOdds, one attack in ten) comes at the start of a swing,
of a shot and of an enchanted item's use, and at a spell's cast only when the spell's first effect is on Target, as in
OpenMW 0.53 (`aicombat.cpp` startAttackIfReady). Since v0.0.74; before, a Self or Touch spell had the line too and a
shot had none.

Sound events: every voice and sound moment has one named engine hook (`aw_glut.c` AW_SoundEvent), which plays the
sound the voice table maps for it: the speaker's line of a Voice topic (picked by the original's filter), a named
sound, or a creature's sound generator moment. `dbg sound MOMENT [N]` plays any of them on the actor you aim at
(else on you); `dbg sound list` shows what each plays in this build. The combat work of v0.0.60 calls these hooks;
until then the moments it needs (ranged weapons, casting) are proven through `dbg sound`. The tracker page is
[VOICE_FEATURES.md](VOICE_FEATURES.md).

| Moment | Plays | N |
| --- | --- | --- |
| hello, idle, intruder, thief, hit, attack, flee, alarm | the speaker's line of that Voice topic | |
| taunt | the speaker's Attack line | |
| pain | your own Hit line, by your race and sex | |
| swish, miss, damage, critical | Weapon Swish, miss, Health Damage, critical damage | |
| armorhit, block | Light, Medium or Heavy Armor Hit (a block: the shield's) | 0 light, 1 medium, 2 heavy |
| punch, punch2 | Hand To Hand Hit, Hand To Hand Hit 2 | |
| bowdraw, bowshoot, crossbowdraw, crossbowshoot | bowPull, bowShoot, crossbowPull, crossbowShoot (`character.cpp`) | |
| throw | Weapon Swish (a thrown weapon's release, `character.cpp`) | |
| projectilehit | Health Damage (a projectile striking an actor takes the hit sounds, `projectile.cpp`) | |
| cast, spellhit, spellfail | the school's cast, hit and Spell Failure sound (`spellcasting.cpp`) | the school, 0 Alteration .. 5 Restoration (default 2, Destruction) |
| knockdown, death | Body Fall Small, Medium or Large | 0 small, 1 medium (default), 2 large |
| creatureattack, roar, moan, scream, land | the creature's sound generator (an attack plays its roar) | |

The Thief line is raised by a witnessed theft (v0.0.61-dev3); the Intruder line has its hook, but no game event raises
it yet, as there is no trespass detection. The data's one Alarm line has no NPC that can say it. Every build's report names what is not mapped
(the voice coverage line: NPCs and creatures without a sound, creature moments, named sounds and sound records).

The enemy's bar is yellow: the reserved UI palette bank (indices 225..253)
holds the yellow bar's colours since format 2 of the bank; the sky palette's
approval ignores the bank, so world colours and the sky are unchanged.

## Ordinary weapons and creatures that resist them (v0.0.61)

Ghosts and other creatures with Resist Normal Weapons are hurt less, or not at all, by an ordinary weapon, as in the
original (OpenMW 0.51 `combat.cpp` `resistNormalWeapon` and `isNormalWeapon`):

- A weapon is ordinary unless it is silver, magical (the record's flags) or enchanted. Hand to hand is never resisted.
- The blow's damage, right after the weapon's own damage and its wear, is multiplied by 1 - min(1, resistance -
  weakness), with both as fractions of 100 (Resist Normal Weapons and Weakness to Normal Weapons). A weakness makes the
  blow stronger.
- At 100 % or more the blow does nothing (no hit sound, no hit recovery; the weapon's skill use still counts, as in
  the original, since v0.0.74-dev2) and the player is shown the
  game's own message box, the setting `sMagicTargetResistsWeapons` ("Your weapon has no effect." in the original
  data), also on a miss, as OpenMW does.
- The same rule applies to the player and to any actor when a person or creature strikes with a weapon. Since
  v0.0.76 its weapon is judged by its own flags and enchantment, as the player's is: a silver, magical or enchanted
  weapon meets no resistance (before v0.0.76 every weapon of an NPC or creature counted as ordinary). The flags come
  from the item catalogue (the actor table's rows carry none), read only for a target that resists or is weak to
  ordinary weapons and kept for the last 32 weapons looked up; without the catalogue the enchantment alone decides.
- A shot is resisted only when the bow or crossbow and the round are both ordinary (OpenMW `combat.cpp`
  projectileHit), and a thrown weapon by itself. Since v0.0.76 that holds for the player too: a silver arrow or an
  enchanted one from a plain bow hurts a ghost, and a plain arrow from a magical bow too; before, the player's shot was
  judged by his bow alone, and an actor's shot always counted as ordinary.
- A fighter weighs its weapons by its enemy's resistance now (`weaponpriority.cpp` rateWeapon): an ordinary weapon or
  round against a target immune to them rates 0, so an archer with only plain arrows against a ghost puts its bow
  away and takes up another weapon or its fists. Before v0.0.76 it weighed them by the resistance the last blow on its
  enemy had met. `dbg combat` counts the weapons looked up ("Ordinary weapons").

The resistance comes from the target's active effects (cast spells, worn items: the script host's effect list) and,
since v0.0.62, from the spells of its own list that act always: abilities, blights, diseases and curses (OpenMW 0.51
`activespells.cpp`: every spell of an actor's list that is neither a castable spell nor a power stays active). In the
game data that is the "immune to normal weapons" ability (100 %) of 68 creatures and one NPC (ancestor ghosts, the
atronachs, daedroths, dremora, golden saints, hungers, ogrims, scamps, bonelords and more), the vampires' 50 % and a
few named abilities (Almalexia's shield 30 %, the Hircine aspects and the frost giant 100 %). Before v0.0.62 only the
`dbg combat resistnormal` test value reached the rule, so a real ghost still took full damage. Cost: once per landed
swing; the list part reads the target's spells from the game's actor table on disk the first time and is then kept
(eight answers by actor, effect and list size, refreshed when a script changes the list or a game loads), so a fight
reads nothing after its first blow; `dbg mwscript stats ID` shows an actor's value and how many answers were read and
kept. The weapon's flags are byte 506 of its row in the item catalogue
(`inventory/items.awi`; 0 in older catalogues). `dbg combat resistnormal N` (test only, not saved) gives every target
of the player's swings N % until `dbg combat resistnormal off`, and says whether the effect list is connected and the
message text the image carries.

## Weapons, stances and the debug menus (v0.0.61)

- **Every weapon and shield type is drawn in its stance** on the player's assembled body (one-handed, two-handed close
  and wide, the swings, the unequip), and the held weapon is attached to the hand as in the original. A blade is at
  least one unit thick in the build, so its edge does not vanish when seen edge-on. The first-person view has the
  matching stances, bow, crossbow and thrown included (196 frames in the first-person table;
  [FIRST_PERSON_HANDS.md](FIRST_PERSON_HANDS.md)). Ranged weapons can be equipped and thrown weapons are equipped as
  their stack; since v0.0.70 the player's attack shoots the round of the ammunition slot (described further down
  and in [INVENTORY.md](INVENTORY.md#the-ammunition-slot-v0070)).
- **Two sway styles** for the first-person weapon: hands that hold still (Morrowind stiff, the default since
  v0.0.78-dev6) and hands that swing (the AmiWind groove), in Options, Controls, Weapon sway, or `dbg camera sway 1|2|bench` (the last one measures the cost per frame).
- **God mode** (`dbg god on`) takes no damage, knockdown, fatigue loss or wear, and every cast succeeds and is free.
- **Debug menus.** `dbg weapon` lists every weapon (536 rows) and `dbg gear` every piece of gear (739 rows); each reads
  in about 75 ms and holds about 133 KB only while open.
- **The armour rating** is shown in the inventory window as "Armor: N" under the character picture, worked out from the
  worn pieces, their condition and the skills by the rule above, plus the magnitude of an active Shield effect. Since
  v0.0.72 the blows use the Shield part too: a blow that lands on the player or on any other person or creature is
  lowered by the worn rating plus its Shield (a creature's worn pieces do not count, its Shield does), read at each blow
  (`COMBAT-SHIELD-EFFECT-NO-ARMOR-61`).
- **Cliff racers** that attack the player land their strikes: on dry land beside a racer in the open world it attacked
  on sight and hit 11 of 36 swings at its 31 percent chance. Its drawn size, the fish and the pack behaviour are not
  yet seen in game.
- **Creatures keep their fighting frames.** A creature that starts a fight while walking its route used to be handed
  its standing model (16 frames) instead of the walking model (38); it now fights with its own run and attack poses.

## First-person attacks (v0.0.76)

The first-person arms play the attack the swing deals: a chop, a slash or a thrust, the one the damage and the
third-person body take (by the movement when the swing starts, or the weapon's best attack: "Attack type" above). It is
chosen once, at the swing's start, so a swing never changes its attack half way. Before v0.0.76 the arms always played
the chop, while the blow and the body could be a slash or a thrust (`ATTACK-TYPE-ANIMS-62`).

| Weapon | First-person group (the original's `base_anim.1st.nif`) | Arms' stance |
| --- | --- | --- |
| Hand to hand | `handtohand` | `hh` |
| Short blade, long blade one-handed, axe one-handed, blunt one-handed | `weapononehand` | `1h` |
| Long blade two-handed, axe two-handed, blunt two-handed close (a warhammer) | `weapontwohand` | `2c` |
| Spear, staff | `weapontwowide` | `2w` |

The original's first-person file has no blunt or axe groups of its own (`bluntonehand`, `blunttwohand`: third person
only), so axes and blunt weapons take the blade group of their hands, as they always have in the first-person stances.
For each of the four stances the first-person table holds the slash and the thrust next to the chop: the group's
`slash start` to `slash large follow stop` and `thrust start` to `thrust large follow stop`, ten frames each, on the
chop's clock (each attack's `hit` key falls within a sixth of a frame of the chop's), so the blow still lands at the same
moment of the swing (`aw_combat_punch_hit`, 0.71 of the swing). That is 80 frames more in the table, about 22 KB in
memory (`progs/humanoid_1st.awsk`: 336 frames before, 416 now); no model is added and nothing more is loaded per swing.
The cost in precision: an arm part's vertices are drawn on one 8-bit grid per part that spans every pose of the table,
and the thrust reaches further forward and the slash further sideways than the chop, so the grid's steps grow by about
a third along the view and a half across it, up and down unchanged (measured on the Imperial man's hand, wrist and
forearm, every frame of the table drawn as the engine decodes it: the largest distance of a drawn vertex from its exact
place 0.060 to 0.074 view-model units on the hand, 0.050 to 0.060 on the wrist, 0.039 to 0.048 on the forearm; the
largest drawn gap where the wrist meets the forearm 0.072 to 0.090, where the exact gap is 0.0001).
`tools/prepare_player_fp_parts.py` `SWING_STANCES` (the four melee stances, the shipped default) set to `()` builds
the table and the parts as before v0.0.76: the arms then chop for every attack.

Where there is nothing to play, the chop stays, as before:

- the baked arms (`dbg camera hands off`, `aw_hand_parts 0`): one chop for every attack;
- the werewolf's claws (the werewolf's first-person table has no slash or thrust);
- the bare hand while a light is held and nothing is drawn (the light's own stance);
- an image built before v0.0.76 (its table has no slash or thrust groups: `dbg camera swings` says so);
- bows, crossbows, thrown weapons, the spell stance and a lockpick or probe keep their own clips.

`dbg camera swings on` (not saved, off by default) prints one console line per swing, when it ends: the attack, the
arms' group (first person) and the body's group and first key (third person), each with "follows the attack" or "does
NOT follow the attack", the table frames each drew, and what chose the attack (the movement at the swing's start, or the
best attack). For example, a one-handed weapon swung while moving sideways in first person:

```
Swing: slash; arms 1h-slash follows the attack; body not drawn; frames: arms 356..365 (drawn 24 times), body -1..-1 (drawn 0 times); chosen by the movement at its start: forward 0.00, side 1.00
```

(the table frames from the first drawn to the last, and how many times the view drew the swing; the numbers here are an
example, not a measurement)

`dbg camera swings` alone says whether the lines are on and how many slash and thrust groups the arms' table has. The
playtest macro `mechanics/melee-ranged/fp_attack_types` swings every weapon kind standing, walking forward and walking
sideways, in both views, and fails when a view's clip does not follow the attack. Tests:
`tests/test_fp_attack_types.py`, `tests/aga_fp_attack_types_test.c`, `tests/test_player_fp_parts.py`.

## Spells, enchanted weapons and theft in a fight (v0.0.61)

- A harmful spell cast at an actor is an attack and starts the fight; its damage feeds the fight as a blow's does
  ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md), "Casting").
- A weapon with a Cast When Strikes enchantment casts on a landed blow, a hit or a block, and spends charge by the
  striker's Enchant skill, also on a killing blow. Weapons and shields with such enchantments can be equipped.
- From v0.0.73 an enchanted arrow, bolt or thrown weapon casts its Cast When Strikes enchantment on the one its shot
  hits, as in the original: the player's round and an actor's, on the player, on another fighter and on an actor in no
  fight; at a hit only (a missed shot casts nothing), once, before the shot's damage, so that a Soultrap on the round
  still takes the soul of a creature the shot kills. A round spends no charge. Every effect lands on the one struck
  with its hit sound and look; the player's Enchant skill gains its strike use. An actor's own harmful spell or
  enchantment that lands on another actor is no longer counted as the player's attack (no fight with the player, no
  crime). `dbg combat` counts the rounds' casts and the kills by their effects. Not yet: the area burst of an area
  effect on the others near the hit, and a round that hits a wall (the original casts there too, for its area effects).
- Taking an owned item in view of its owner or another witness reports the crime ("Your crime has been reported!"),
  adds a bounty and the witnesses speak their Thief line and attack. Witnesses are looked for only at the moment of the
  take. Guards who pursue to arrest, pickpocketing, trespass, assault and murder are not in yet. Several witnesses
  that start fights in the same frame hold that frame for about 0.6 s, because each fight start reads its sheet from
  disk ([COMBAT-START-SHEET-READS-61](bugs/COMBAT-START-SHEET-READS-61.md)).
- From v0.0.66 the fighters cast the spells they know, from the spell's range and with their spellcast animation
  ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md), "Characters cast too"). `dbg combat spells off` keeps them to their weapons.
  Since v0.0.76 a fighter whose action is a spell or a magic item puts its weapon away and readies the spell before
  it casts, and lowers it and draws its weapon before its next blow; no cast or blow starts while its stance changes
  ([ANIMKIT.md](ANIMKIT.md#an-npcs-spell-stance)).
- From v0.0.74 the fighters drink the potions they carry: a hurt fighter with Restore Health drinks it, an unhurt one
  keeps it. One potion leaves its inventory, its effects land on the drinker, the drinking sound plays there, and for
  0.75 s it neither attacks nor flees ([ALCHEMY.md](ALCHEMY.md), "Characters drink too"). `dbg combat potions off`
  stops it; `dbg combat` counts the weighings and drinks.
- From v0.0.74 the fighters also use their enchanted items against their enemy: a Cast When Used item they wear with
  charge left for a use, or a scroll, cast from its range like a spell (the spellcast group and the effect's look, no
  magicka, no roll); the use spends the item's charge or the scroll
  ([MAGIC_EFFECTS.md](MAGIC_EFFECTS.md#characters-cast-too-v0066)). `dbg combat items off` stops it.
- **One decision per reaction (since v0.0.74).** As in OpenMW 0.53 (`aicombat.cpp`, `aicombataction.cpp`, read and
  written independently), each fighter reacts about four times a second (every 0.15 to 0.35 s). At a reaction, once
  its last action's cooldown has run out (a potion's or an item's 0.75 s, a flight's 3 s; none for a weapon or a
  spell), it weighs everything at once against its enemy, the player or the character or creature it fights: its
  potions and enchanted items first, then the weapon in its hand, then its spells, each taking over only by rating
  above everything before it, and last whether to flee (never right after choosing a potion or an item). A potion is
  drunk there; the weapon, a spell or an item is its action until the next decision. Before, the spells were weighed
  once a second against the player only, the potions and items on a clock of their own, and the flight at every think;
  fights between characters used weapons only.
- **In range and in sight.** The chosen action starts at a reaction that finds the enemy within that action's range
  (the weapon's reach, a bow's flight, a spell's or an item's range by its effects) and in sight; the sight is tested
  every half second. A fighter behind a wall does not swing at you, even within its reach. A spell or item chosen out
  of its range is not replaced by a swing of the weapon: the fighter closes in to that range first. A fighter in melee
  that had to come up keeps closing to 64 units of its enemy's body.
- **Turning.** A fighter turns toward its enemy at its own rate, 900 degrees a second (more for a creature whose top
  speed is above 200), every frame, and starts its blow or cast only once it faces its enemy (within 3 degrees, half a
  degree for a ranged action). Before, it was snapped round at each think.
- `dbg combat readout on` names each new action as it is chosen (`Combat: NAME's next action is its spell ID (rating
  R, its weapon W; it casts from D, now G away: it closes in)`); `dbg combat` ends with an `Actions:` line: the
  weighings by kind, the choices out of range, the sight tests and how many found a wall, the thinks a due reaction
  waited for the turn, the frames turning at the full rate and the closing steps.
- Cost: each fighter slot holds 4 bytes more than before (the three action clocks and the action's state); a fighter's
  spells are now rated at each reaction (about 4 times a second, once a second before), the flight once per reaction
  (it was at every think, up to 10 times a second); a sight test is one line trace every half second per fighter
  (before: one at every think while a spell, an item or a bow was ready); the turn is one arctangent per fighter and
  frame. Nothing new is drawn. Not measured on the Pi yet.
- Not yet as in the original: the weapon in hand is weighed at each decision, but a fighter does not yet pick another
  of its carried weapons there (it changes weapons when its rounds run out or a bound weapon comes or goes).
- Both can be checked in the stats gym with two run-by-name macros ([tests/macros](../tests/macros/README.md)): the ring's
  partner given a Restore Health potion, hurt and set on the player (`mechanics/alchemy/fighter_drinks_potion`), and
  given a Cast When Used ring (`mechanics/casting/fighter_casts_ring`); `dbg combat readout on` prints each choice,
  and both end with the `Actions:` line of `dbg combat`.

## The werewolf's claws (v0.0.68)

A werewolf fights as in the original: with its claws only (NPC-WEREWOLF-FIGHTS-ARMED-68 in the bug register). This
holds for the player in werewolf form and
for every character a script turns (the Skaal hunt, the wild hunt, the maze of Mortrag Glacier, the ceremony in the
Tombs of Skaalara, the wilderness werewolves).

- **Ready the claws first (F), then strike.** As in the original, the change of form readies nothing (it only puts a
  readied spell away), and the attack button strikes only with the claws readied: F readies them (the paws come up into
  the first-person view and the third-person body takes the hand-to-hand stance) and F again puts them away. With the
  claws put away the attack button does nothing, in first and in third person alike, and the first-person view shows no
  paws while standing, walking or running (the werewolf's own first-person groups hold the paws below the view then).
  While it sneaks with the claws put away the paws are in the view, as in the original (since v0.0.74): standing, they
  move on the original's sneaking idle; moving, on the sneak gait of the movement (forward, back, or to a side when the
  side movement is over twice the forward one), its lead-in once and then its loop, at the movement's pace. They go
  below the view again when the sneak ends ([THIRD_PERSON.md](THIRD_PERSON.md#the-werewolf)).
  With `dbg hud on` the left button pins the inspected target instead of striking: leave the inspect mode with the
  right button first.
- **Its own sounds (since v0.0.74).** Every action of the form plays the original's own sound, a record picked at random
  among Bloodmoon's: WolfEquip when the claws are readied, WolfSwing in place of the weapon swish on every swing (the
  player's and a turned character's), WolfHit on a blow that connected (blocked or not; a miss plays none), and WolfRun,
  the panting, looped while the player runs with the claws put away, on foot (not sneaking, not swimming), alive and not
  knocked down; it stops at once when any of these ends, and while the game is paused or a window is open. A game
  without the Bloodmoon records plays the weapon swish and nothing else. `dbg mwscript` counts the werewolf sounds asked
  and played.
- **No weapon, no shield, no armour.** The change of form takes every item off, so the werewolf strikes hand to hand
  with its own Hand-to-hand skill, never blocks with a shield and is unarmoured (its Unarmored skill counts). It carries
  no load.
- **No spells and no magic items.** A werewolf weighs no spell and casts none, and it never weighs fleeing by the Flee
  rating; it still runs from a place it cannot reach. A cast under way when the change comes is put away. The player in
  werewolf form cannot ready magic: the game's own refusal line shows (since v0.0.71; the console also says "Ready
  magic: a werewolf casts nothing.").
- **The claws' damage.** A claw blow is health damage, never fatigue: Hand-to-hand x (fMinHandToHandMult + the swing's
  strength x (fMaxHandToHandMult - fMinHandToHandMult)) x the global WerewolfClawMult x fHandtoHandHealthPer, then the
  victim's armour as any blow. WerewolfClawMult is a global of the game's scripts, read at every blow: 25 at the start,
  35 after the Dream of Hircine (25 when a game has no such global). With the original settings a werewolf of skill 100
  strikes up to 125 health at full strength. The attack type is a random one, as for any hand-to-hand fighter.
- **Its own form again.** At UndoWerewolf in the middle of a fight the character takes up its own weapon, shield and
  armour again and weighs its spells again.
- **Against a werewolf.** A character below iWereWolfLevelToAttack that faces a werewolf, the player in that form or a
  turned character, rates fleeing by iWereWolfFleeMod; a fleeing actor turns to fight again once the werewolf is within
  its attack distance, fCombatDistance x (1 + fCombatDistanceWerewolfMod) (0.3 when the image has no such setting).
- `dbg combat` prints the werewolves in the fights, how many turned or changed back during a fight, the claw blows, the
  claws' multiplier and the attack distance; `dbg werewolf` prints the multiplier and where it comes from.

Rules from OpenMW 0.51, read and not copied: `mechanicsmanagerimp.cpp` setWerewolf, `aicombataction.cpp`
prepareNextAction, vanillaRateFlee and getMaxAttackDistance, `combat.cpp` getHandToHandDamage, `npc.cpp`
getEncumbrance, the player controls' ToggleWeapon, Use and ToggleSpell, `character.cpp` (the WolfEquip at the claws'
readying, playSwishSound, the player's WolfRun) and `store.cpp` searchRandom. Cost: about 48 bytes more per fight slot
(what a turned character held, given back at UndoWerewolf), one bit test per think for a character not turned, one
name lookup of the global at the change of form; no read in a fight's frame. The sounds: 88 bytes for their rows, found
in one pass of the sound table at the first one asked; out of the form one compare per frame.

## A werewolf among people (v0.0.71)

Until v0.0.71 a werewolf drew no reaction at all: nobody attacked it on sight and so nobody fled, a guard came to
arrest it and talked to it, and that arrest could clear the bounty its change of form had raised
(WEREWOLF-FORM-NO-REACTION-71 in the [bug register](BUGS.md)). Now, as in the original, everywhere in the game (towns
and their rooms, the wilderness, Mournhold and Solstheim alike):

- **People attack a werewolf on sight.** A person's Fight rating toward the player in werewolf form gains
  iWerewolfFightMod (100 in the masters), so anyone who sees him attacks, whatever its own Fight. The same holds in his
  own form once he is known as a werewolf (the global PCKnownWerewolf: a witness of a change of form, or the game's own
  scripts, set it). Creatures gain nothing. The rating counts in the attack on sight, in the crime rules' test of
  whether a person is hostile, and in the dialogue's ShouldAttack condition.
- **The weaker ones flee.** In that fight a person below iWereWolfLevelToAttack (20) rates fleeing by iWereWolfFleeMod
  and runs (the rule above, "Against a werewolf").
- **No arrest.** No guard sets out to arrest a werewolf and a guard already on its way does not talk to it, whatever
  the bounty; the bounty stays, and the arrest comes back once the player is in his own form. A guard also joins a fight
  against a character a script turned into a werewolf, as it joins one against a creature, and such a character is no
  crime's victim: a blow on it is no assault and its death no murder.
- **The change seen.** A witness of the change shows the game's own line for it, and one with an Alarm above 0 reports
  it: the bounty rises by iWereWolfBounty. The image now carries the werewolf's settings and lines from the expansion's
  master (iWerewolfFightMod, fCombatDistanceWerewolfMod, fWereWolfHealth, iWereWolfBounty, the alarm line and the
  refusal line); the engine had used the masters' values as fallbacks.
- `dbg combat` prints the Fight the werewolf adds now, whether the player is in the form or known, the fights it started
  and the flee settings; the ambient status (`chim actors ambient`) prints the actors without a package watched for it;
  `aw_placed crime` prints the arrests held back.

Rules from OpenMW 0.53, read and not copied: `combat.cpp` isAggressive, `aicombataction.cpp` vanillaRateFlee,
`actors.cpp` updateCrimePursuit and engageCombat, `mechanicsmanagerimp.cpp` setWerewolf. Cost: one flag and, for the
known mark, one read of a kept global per aggression check; the actors without a package are tried again for the check
after the werewolf's Fight comes into force, three a second (each reads its sheet once); 2.4 KB for their marks.

## What a werewolf cannot use (v0.0.71)

Until v0.0.71 the player in werewolf form could still take items, open containers, read books and scrolls, use
activators and search bodies, and a bed let him sleep; only the talk was refused, without a word
(WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 in the [bug register](BUGS.md)). Now, as in the original, everywhere in the game:

- **Refused, with the game's line.** In werewolf form the use key takes no item (placed or dropped) and picks no plant,
  opens no container, reads no book or scroll, uses no activator without a script of its own (a sign, a banner), talks to nobody and
  searches no body of a person or creature, and a bed refuses him. Each attempt shows the game's own refusal line,
  "You cannot do this as a werewolf." (from the expansion's master; the image carries it since v0.0.71-dev5), and
  nothing is used. Readying magic says the same line.
- **Doors open.** A door, a load door into a room or out of it included, opens as in his own form.
- **A script still answers first.** An object whose script takes the use (a lever, a scripted door, a bed's rest
  script, a quest item) gets it as before; the refusal comes where the object's own use would, also when a script
  passes the use on to an item, a container or a body. While the game's scripts keep the inventory closed (the
  opening), an item or container stays as silent as before.
- **The rest key.** Away from a bed the rest window still opens and only waits, with the game's werewolf line there.
- `aw_placed crime` prints the refusals by kind and whether the image carries the line; each refusal also prints a
  console line ("Werewolf: item refused (sWerewolfRefusal).").

Not carried yet: the original also plays a random werewolf sound of the refused kind's set; the quick keys and
cycling weapons or spells, which the original refuses with the same line, are not refused in this form yet; a script's
Activate on a living person opens the talk as before.

Rules from OpenMW 0.51, read and not copied: `mwworld/class.cpp` getWerewolfRefusalAction and defaultItemActivate,
`mwclass/book.cpp`, `container.cpp`, `activator.cpp`, `npc.cpp` and `creature.cpp` activate, `mwworld/refdata.cpp`
activate (the script first), `mechanicsmanagerimp.cpp` sleepInBed with `mwscript/guiextensions.cpp` ShowRestMenu, the
player controls' ToggleSpell. Cost: one flag read per use of the key; the line comes with the crime settings' one read;
128 bytes for it and eight counters; nothing per frame.

## Where a body comes to rest (v0.0.71)

A death animation carries the body away from where the actor stood: the humanoid deaths fall 21 to 32 units back or
aside (84 to 128 in the original's units). Until v0.0.71 the body was drawn
there at the height where the actor fell, so on a slope or an uneven cave floor it lay under the ground wherever the
ground behind it rose (a body falling back on a slope that climbs 7 units over its 22 lay wholly under it) and in the
air wherever it fell away (CORPSE-SINKS-INTO-GROUND-70 in the [bug register](BUGS.md)).

Now a dead body rests on the ground where it lies, as in the original: while the death plays, the place of the body's
root (its pelvis) is followed over the world from where the actor fell, a stride at a time, up a step or a walkable
slope, down onto the ground or off a ledge, and the body is set a quarter unit over the ground there. A wall stops the
body at the wall, a face too steep to lie on or the water's edge ends the move where it is, and a body that dies in
water is left to the water. Every kind of actor rests so: people and creatures on an animation table by the table's
root bone, a model with baked frames by the middle of its drawn frame.

The move carries the actor's standing box, but the body's height comes from the ground under its root itself. In
v0.0.71-dev2 it came from the box, and a box on a slope stands on its uphill corner and on anything higher under its
14.6 by 14.2 units: on a slope rising about 8 units over the 28 a death fell back, the body lay 5 to 7.5 units over
the ground (CORPSE-SINKS-INTO-GROUND-70, seen again). Where the ground under the root lies deeper than a box on
walkable ground can stand over it (a gap narrower than the box, the edge of a ledge), or is too steep to lie on, the
body keeps the box's height and lies across it.

The rule as OpenMW plays it, read and not copied: the death's root travel moves the actor (`character.cpp`
setAccumulation and isMovementAnimationControlled), a dead actor stays in the physics with its collision with the world
(`actors.cpp` setActorCollisionMode, `physicssystem.cpp` the inert actor), and the movement solver's ground test sets
it on the ground where it ends (`movementsolver.cpp`).

`dbg combat bodyrest off` (not saved) keeps a body at the height where the actor fell, the earlier method, for a
comparison. It applies to the deaths that play, or are waiting to be rested, from then on, so switch it off before the
kill and on afterwards to see the same body both ways; a body already rested is not moved back. `dbg combat` counts the bodies rested and how; `aw_placed body` (the nearest body) prints the body's origin,
where its root is drawn, the ground under both and the drawn pose's lowest point against that ground.

Cost: resident, one 3 KB pose buffer; for each body only while its death plays, at its drawn frame's changes, one pose
of its table's bones and, for a person's death (a travel of up to 32 units), at most 14 box traces (3 x 4 + 2) and one
point trace under the root.

### A body on a slope lies along it (v0.0.76)

The rule above sets the body's height from the ground under its root, and the lying pose was drawn level. A body lies
30 to 40 units long, so on a slope the ground under its far end is that far times the slope higher: in v0.0.76-dev1 a
body on a slope of 10 to 18 degrees lay with its root on the ground and much of the rest under it
(CORPSE-SINKS-INTO-GROUND-70, seen again). Measured on the build's own models over the original's terrain, every death
in 24 facings: the deepest drawn point lay up to 6.4 units under the ground under it at that place, 7.9 at a steeper
spot nearby and 7.8 on the slope of the first report, with up to half of the body under; the humanoid's lying pose on
flat ground goes 0.3 to 1.4 units under its own floor. The check of v0.0.71 compared the pose's lowest point with the
ground under the root only, which a level body on a slope passes.

Now the body is laid along the ground under it, AmiWind's own way: the original and OpenMW draw a dead actor level (no
actor is turned off the vertical; its collision box rests on its highest contact, so on a slope the downhill part
floats and the uphill part sinks). The ground is sampled under the root and under a 3 by 3 grid over the drawn pose's
footprint (a body on an animation table by its posed bones, a model with baked frames by its frame's box), a plane is
fitted to those points, and the body is turned onto it by its pitch and roll as its death plays (upright at the fall's
first frame, along the plane when it lies), its floor through the plane's height under the root, raised by half of the
highest point over the plane (so on a crest it neither sinks nor floats by the whole height). The angles are kept in
the steps the network sends (1.4 degrees), the nearest one. Level ground keeps the body exactly as before; where the
ground under it is no plane (a sample over 4 units from it: a rock, a ledge), steeper than a body lies on, or found at
fewer than four points, the body stays level. What the body holds turns with it. The same measure after, on those
three places: the deepest drawn point at most 1.8 units under the ground under it and at most 1.1 deeper than the same
death on flat ground, the lowest part at most 1.2 over the ground, at most 4 % of the drawn points more than half a
unit under. That measure is of the terrain alone; a rock or a step between the sampled points can still leave up to
about 2 units of a body under its edge (a step 6 high under half a body: the level body floated 6 over the lower
side, the laid one floats less and goes at most 2 under the step's edge).

`dbg combat bodytilt off` (not saved) draws the bodies that die from then on level, the earlier method, for a
comparison. `aw_placed body` prints the plane under the body (its rise, its angle, the ground points found, how far
the farthest lies from it), the angles it is drawn with, and the measure that decides: every drawn vertex of its pose
against the ground under that vertex (the vertices in 4-unit cells, the lowest of each traced down), the deepest and
how many cells lie more than half a unit under.

Cost: nothing resident; for each body only while its death plays, at its drawn frame's changes, one more pose of its
table's bones and 10 point traces; `aw_placed body` poses the body's vertices once and traces one point per cell.

### What a body holds (v0.0.72)

A weapon, a shield or a carried light taken from an actor leaves its hands at once, as in the original, where an actor
is drawn from what its inventory holds every time that changes: a take or Take All from a body, a steal, a trade, or a
script's RemoveItem. Before v0.0.72 an actor's held set was chosen when it appeared and kept until its fight ended, so a
body went on holding the sword the player had just taken from it (ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 in the
[bug register](BUGS.md)). An item put back into a body is held again the next time its set is shown.

A fighter that dies with its weapon drawn keeps it in its hand, with its shield, until they are taken, and only then:
an actor that died with nothing drawn shows nothing. Until v0.0.72 the set went with the fight's slot, so a body lay
empty handed once another fighter took the slot, and when its place was loaded again (CORPSE-WEAPON-GONE-AFTER-FIGHT-69).
Now the actor's record keeps whether it died holding its set (saved with the game); a body whose fight slot goes keeps
the set in a list of its own, and a saved death laid down again holds what it died holding, less what was taken since.

The original's rule, read in OpenMW 0.51 and not copied: a weapon is shown only while the draw state is Weapon
(`mwmechanics/weapontype.cpp` getActiveWeapon), an actor set up dead shows it again (`character.cpp`), and the parts are
made again from the inventory's slots when they change (`mwrender/npcanimation.cpp` updateParts).

`dbg combat` counts the bodies holding what they died holding, those kept from their fight (and any left out with the
list full) and the bodies laid again holding their set; `dbg animkit pick` counts the held items taken from their actor,
the lights let go and the actors that appeared without one. Cost: per edict 6 bytes (the rows of its weapon and shield
and which it still has), 128 bytes for a quick test of the rows held in the level, 16 body entries of 12 bytes; a
change of an actor's items costs one bit test unless an actor of the level holds that item, then one look at the sets
shown; a body's set takes the edicts a fighter's would, counted with them, so a new fighter's items are drawn only
with edicts to spare.

### A knocked-down or knocked-out actor (v0.0.71)

Knockdowns and knockouts carry the body too: in the humanoid and beast tables the knockout ends 18 units from where it
began (73 in the original's units), get-up included, and lies about 19.6 away; the knockdown goes up to 12 units away
and comes back. A creature's own knockdown or knockout ends up to 51 units away (31 to 34 of the 53 animation tables
that have one end more than a unit away). Until v0.0.71 a knocked actor was drawn that far from a place that stayed
where it was knocked, at that height: on a slope the body lay in or over the ground, and as the get-up ended and the
next animation stood at that place the body jumped back by the whole distance (ACTOR-KNOCKOUT-DRAWN-AWAY-71 in the
[bug register](BUGS.md)).

Now a knocked actor lies as a body does: while its knockdown or knockout plays, the place of its root is followed over
the world from where it was knocked and the actor is set so that the root lies on the ground there. When it gets up it
stands where its body lay, its standing box resting on the ground at that place (on a slope on its uphill corner, as
every standing actor), so the get-up runs on without a jump. Unlike a body, a knocked actor is still solid: its fall
stops at the player and at other people, as it stops at a wall (a knockout falls forward, toward whoever struck it), so
it never stands up inside them. A fight that ends while the actor is down stands it there too, and a death while it is down rests the body from where it was knocked, so the death goes on from the knock's fall.
People and creatures alike: on an animation table by the root bone the death uses, from where the knock group starts;
a model with baked frames by the middle of its drawn frame against the group's first frame.

As OpenMW plays the original, read and not copied: while a hit state is set (a knockdown and a knockout among them) the
animation's horizontal root travel moves the actor (`character.cpp` isMovementAnimationControlled, the animation's
movement queued to the physics, setAccumulation), so it lies where its fall takes it and rises there.

`dbg combat knockrest off` (not saved) draws a knocked actor from where it was knocked and stands it up there, the
earlier method, for a comparison. With `dbg combat readout on` each step of the rest prints the actor's origin, where
it will stand up and how far that is from where it was knocked; `dbg combat` counts the rests, the moves and the
get-ups where the body lay, with the longest distance.

Cost: nothing resident; for each knocked actor in a fight, while its knock group plays, one lookup a frame, and only
when its drawn frame changes and its root has moved half a unit or more since the last step (about 11 steps for a
person's knockout: the fall, then the get-up; none while it lies in its loop), two poses of the root and the walk of a
body (at most 14 box traces and one point trace); one more at the get-up's end.

While the actor lies, its box (what blows, shots and the use key meet) stays where it was knocked, as a body's box
stays where the actor fell: only its height follows the ground under the drawn root, and when a wall or a person stopped
the fall it moves back by the distance the fall could not go, so the drawn body stays at what stopped it.

## An actor that cannot fight (v0.0.72)

Some actors of the game cannot fight at all. The Heart of Lorkhan is one: a creature with Fight 0, every attack value
0 and no means of moving, whose own script sets its health to 5000 every frame and counts the blows of Sunder and
Keening. Before v0.0.72 a struck Heart was run as an ordinary fighter: it swung at the player in reach (the swing
sound, a blow of no damage, an attack line on the console), counted as a hostile (battle music, no waiting) and could
be beaten down.

The rule, as OpenMW 0.51 has it (an actor that cannot move is never aggressive; a totally static creature takes no
combat action): a four-legged creature that holds no weapon and whose six attack values are all 0, with Fight 0 or no
means of moving, cannot fight. Such an actor never starts a fight on sight, and when it is struck, shot, hit by a
harmful spell, or put into a fight by a script or the console, its fight slot only takes the blows: the health bar,
the script's HitOnMe and OnPCHitMe, its death if one comes. It picks no target, has no attack timer, swings, casts,
blocks, dodges, flinches or falls to no blow, gives no battle cry, and is no hostile of the player (no battle music,
waiting is not refused). Its script runs as before, so the Heart's SetHealth keeps its health and its bar full, and its
scripted animations and sounds (the heartbeat, Idle2 to Idle5, Death1) play as the script asks.

A creature that cannot move but has attack values (the Kwama Queens) still strikes what comes within its reach, and a
person always fights with the fists at least.

With `dbg combat readout on` every move into combat prints one line: the actor, its level, whether it attacks or
cannot fight, the edict, what started it (the player's blow, shot or spell, on sight with its Fight and rating, a
script's StartCombat with the script's name and the references, a kept order, a crime, an ally's fight, a
conversation, a direct engage) and its target. `dbg combat` counts the actors that cannot fight in a slot now, those
taken in, the combat states and fights on sight refused to them, and the fight frames they stood through.

## Two-handed weapons

As in the original, the weapon's type decides: two-handed long blades, two-handed close and wide blunt weapons
(staffs, warhammers), spears and two-handed axes are two-handed, and bows and crossbows take both hands too. Such a
weapon plays the two-handed groups on the player's body and takes the shield off when it is equipped (a shield worn
again later takes the two-handed weapon off). The list below is made from the game data by
`tools/two_handed_weapons.py` (names and numbers only).

<!-- two-handed weapons: generated by tools/two_handed_weapons.py, do not edit by hand -->

| Type | Body group | Weapons | Chop | Slash | Thrust |
| --- | --- | --- | --- | --- | --- |
| Long blade, two-handed | `weapontwohand` | 35 | 1-70 | 1-60 | 1-40 |
| Blunt, two-handed close | `weapontwohand` | 21 | 1-70 | 1-60 | 1-4 |
| Blunt, two-handed wide (staffs, warhammers) | `weapontwowide` | 41 | 2-16 | 1-16 | 1-15 |
| Spear | `weapontwowide` | 48 | 1-18 | 1-15 | 5-60 |
| Axe, two-handed | `weapontwohand` | 18 | 1-80 | 1-60 | 0-16 |
| Bow | `bowandarrow` | 14 | 1-50 | - | - |
| Crossbow | `crossbow` | 2 | 20-30 | - | - |

Bows and crossbows: the Chop column is their damage. The names, by type:

- **Long blade, two-handed** (35): Chrysamere, Daedric Claymore, Daedric Crescent, Daedric Dai-katana, Dwarven Claymore, Foeburner, Fury, Glass Claymore, Ice Blade of the Monarch, Iron Claymore, Iron Flameslayer, Iron Shardslayer, Iron Sparkslayer, Iron Viperslayer, Magebane, Nordic Claymore, Silver Claymore, Silver Flameslayer, Silver Shardslayer, Silver Sparkslayer, Silver Viperslayer, Steel Claymore, Steel Claymore of Hewing, Steel Dai-katana, Steel Flamescythe, Steel Flameslayer, Steel Shardscythe, Steel Shardslayer, Steel Sparkscythe, Steel Sparkslayer, Steel Viperscythe, Steel Viperslayer, Sword of Agustas, Temreki, Shackler of Souls, Umbra Sword
- **Blunt, two-handed close** (21): * Sunder *, BanHammer, Daedric Warhammer, Dwarven Warhammer, Iron Flamemauler, Iron Shardmauler, Iron Sparkmauler, Iron Vipermauler, Iron Warhammer, Orc Warhammer, Shockbite Warhammer, Sixth House Bell Hammer, Steel Flamemauler, Steel Shardmauler, Steel Sparkmauler, Steel Vipermauler, Steel Warhammer, Steel Warhammer of Smiting, Veloth's Judgement, Volendrung, Warhammer of Wounds
- **Blunt, two-handed wide (staffs, warhammers)** (41): Ancestral Wisdom Staff, Boethiah's Walking Stick, Crosier of St. Llothis, Daedric Staff, Divine Judgement Silver Staff, Dreugh Staff, Ebony Staff, Felen's Ebony Staff, Glass Staff, Hellfire Staff, Herder's Crook, Light Staff, Maryon's Staff, Peacemaker, Silver Staff, Silver Staff, Silver Staff of Chastening, Silver Staff of Hunger, Silver Staff of Peace, Silver Staff of Reckoning, Silver Staff of Shaming, Silver Staff of War, Staff of Hasedoki, Staff of Llevule, Staff of Magnus, Staff of the Forefathers, Steel Staff, Steel Staff of Chastening, Steel Staff of Divine Judgement, Steel Staff of Peace, Steel Staff of Shaming, Steel Staff of the Ancestors, Steel Staff of War, Trebonius' Staff, Wizard's Staff, Wooden Staff, Wooden Staff of Chastening, Wooden Staff of Judgement, Wooden Staff of Peace, Wooden Staff of Shaming, Wooden Staff of War
- **Spear** (48): Airan-Ahhe's Spirit Spear, Bound Spear, Bthuangth's Harvester, Chitin Spear, Daedric Spear, Devil Spear, Dwarven Halberd, Dwarven Spear, Ebony Spear, Ebony Spear, Erud-Dan's Spear, Fiend Spear, Fiend Spear, Glass Halberd, Greed, Illkurok, Iron Flamecleaver, Iron Flameskewer, Iron Halberd, Iron Shardcleaver, Iron Shardskewer, Iron Sparkcleaver, Iron Sparkskewer, Iron Spear, Iron Spear, Iron Vipercleaver, Iron Viperskewer, Shockbite Halberd, Silver Flameskewer, Silver Flameskewer, Silver Sparkskewer, Silver Spear, Silver Viperskewer, Spear of Bitter Mercy, Spear of Light, Steel Flamecleaver, Steel Flameskewer, Steel Halberd, Steel Shardcleaver, Steel Shardskewer, Steel Sparkcleaver, Steel Sparkskewer, Steel Spear, Steel Spear of Impaling Thrust, Steel Vipercleaver, Steel Viperskewer, Stormforge, Water Spear
- **Axe, two-handed** (18): Battle Axe of Wounds, Bound Battle Axe, Cloudcleaver, Daedric Battle Axe, Dwarven Battle Axe, Dwemer Pneuma-Trap, Fiend Battle Axe, Iron Battle Axe, Iron Shardaxe, Last Rites, Miner's Pick, Nordic Battle Axe, Orcish Battle Axe, Shockbite Battle Axe, Steel Battle Axe, Stormkiss, Widowmaker, Wings of the Queen of Bats
- **Bow** (14): Auriel's Bow, Bonebiter Bow of Sul-Senipul, Bonemold Long Bow, Bound Longbow, Bow of Shadows, Chitin Short Bow, Daedric Long Bow, Demon Longbow, Devil Longbow, Fiend Longbow, Long Bow, Short Bow, Shortbow of Sanguine Sureflight, Steel Longbow
- **Crossbow** (2): Dwarven Crossbow, Steel Crossbow

<!-- two-handed weapons end -->

## Automated fights (v0.0.73)

Four debug console commands play a fight for a scripted play test the way a player would, through the player's own
controls. They never set a health value, a hit or a death: every swing lands, misses or is blocked by the combat
rules above, the enemy's blows land on the player as in play (armour wear, diseases, death), and a fight the player
loses says so. Added in v0.0.73 and checked by the engine's own tests; not yet seen in a running game.

- `dbg npcattack <ID / REF> [take ITEM ... / noloot] [limit S]` fights the nearest living actor of that record id (or
  that reference) in the place the player stands in, until it dies or the limit runs out (120 s by default, 5 to
  3600). Then it walks to the body, opens it with the use key and empties it in the body's own window (Take All), or
  takes only the named items (up to four; `take ring_keley`). `noloot` leaves the body alone.
- `dbg npcloot <ID / REF> [ITEM / count N ITEM ...] [dispose]` does only the second half: a dead actor's body, walked
  to and searched the same way (60 s by default). Since v0.0.76 `count N ITEM` takes N of a stack through the window's
  count box (Enter, N typed, Enter; a line says the box's number before the OK), and `dispose` ends with the body's
  Dispose of Corpse key (X) in place of Esc: what is left on the body is taken as Take All takes it and the body goes,
  ending `looted and its body disposed of`, or `its body must stay` for a body the game keeps
  ([the container strip](INVENTORY.md#the-container-strip)). The body is searched as the player searches it (**The
  body's search** below).
- `dbg fightallhostiles [once / on] [RADIUS] [LIMIT]` fights every actor that is in combat with the player by the
  combat layer's own state (alive, its target the player, not passive), nearest first, within RADIUS map units (2048
  by default, 64 to 16384). `once` (the default) ends when none is left or after LIMIT seconds (300 by default);
  `on` keeps watching for newcomers until `dbg fightallhostiles off`.
- `dbg autoheal <PERCENT> [potion / spell / any]` heals the player when health falls to PERCENT of its maximum or
  below: by drinking a carried Restore Health potion with the inventory window's own keys, as `dbg inventory use`
  drinks it (the potion with the smallest total that still covers the missing health, else the strongest one carried;
  since v0.0.75 the window is opened with the key the player bound to it and the potion's row used with its use key,
  so a drink asks what the player's opening asks, and the window's lines are logged as autoheal's), or by casting a
  known spell with a Self Restore Health effect that the magicka pays for (raised with the magic stance and cast with
  the attack button, then the stance and the selected spell or item put back). `potion` is the default; `any` tries a
  potion first. A second heal waits a second, and none is taken while a Restore Health effect is still running unless
  health keeps falling. With nothing left to use it says so once, then looks again only when the carried items or the
  magicka change, and says so when it finds something again; a window that could not be worked at that moment
  (another window or the console had the keys) is tried again at the next heal due. The window's opening lets go of
  the held keys, as the player's own does, and a fight presses what it wants again at its next step. `dbg autoheal off`
  ends it; `dbg autoheal` alone or `status` lists the potions held.

Every one of them takes `off` and `status` as well. A new command stops the run going; New Game ends every run and
switches autoheal off.

**The player's controls.** The controller presses and releases the commands the keys are bound to: forward, back,
the two strafes, attack, Block, the Hands key (the weapon stance), the magic stance and the use key. The weapon stance
is reached through the stance function below and confirmed (the hands up and ready, the magic down) before any
strike.

**The weapon it readies (v0.0.76).** With a weapon in the right hand the fight readies that one. With nothing in the
right hand it rates the melee weapons the player carries as the original rates an actor's weapons for a fight
(OpenMW's `weaponpriority.cpp` rateWeapon, through the combat layer's own port of it, `AW_CombatRateWeapon`): the
weapon's mean damage, the condition of the copy an equip would take, the player's hit chance with its skill (his
skill, Agility, Luck and fatigue), his Strength and the weapon's speed, against no enemy in particular. A weapon with
no skill in it or broken rates nothing, and a bow, crossbow, thrown weapon or ammunition is left out: the fight
strikes in melee reach. The best one is equipped with the inventory window's own equip (its script and sound around
it), then the Hands key readies it. One line says the choice before the hands move:

```
dbg fightallhostiles: weapon: nothing in the right hand; Dagger (chargen dagger), the best of 2 weapons carried by the original's rating (4.8, Short Blade 30; the next spiked club at 1.6): equipped from the inventory, then readied
```

With no weapon carried, or none that rates above nothing, it fights with the fists (hand to hand, as the original
does) and the line says so. If the equip is refused (the inventory's rules, or the item's script takes the equipping or
takes the weapon off again), the line before the result says why and the run ends at once as `its best carried weapon
could not be equipped`, with the place. Up to v0.0.76-dev4 the weapon stance with nothing in hand was the fists
whatever was carried: on the opening's road (Ascadian Isles, cell -1,-6) a player carrying the character creation's
dagger fought a rat bare-handed, dealt no health in 25 swings and died after 63.5 seconds.

Every frame the aim point is worked out again from where the target stands at that moment, by the one aim
rule every automated aim uses (`dbg interact`, `dbg aim actor` and `dbg aim follow`, and through it the stats gym's
ring; `engine/aga/src/aw_aimpoint.h`): a person at three quarters of its drawn height above its feet, a creature at
the middle of its drawn body. A person's drawn height is 33.25 units (the original's 133) times its race and sex's
height times the reference's own scale, never its collision box, which is 33.25 units tall for every race: a male
wood elf (0.90) is aimed at 22.4 units up, a person of height 1 at 24.9, a high elf (1.10) at 27.4. A creature's
body middle is the middle of its drawn frame, the box the crosshair's pick tests (else the middle of its own box,
else of its box): a mudcrab, a low body in a box as tall as a person's, is looked down at, and a cliff racer in
flight is looked up at. Up to v0.0.74-dev5 the fight aimed at 70 % of a person's box, 23.3 units up for every race.
In the play view (the 90-degree field of view over the 3D view of 320 by 152 pixels: 25.4 degrees above and below
its middle) a person's head and upper body stay in view while the two bodies' middles are about 20 units or more
apart. The controller strikes from within 85 % of the reach (about 25 units between the bodies, some 40 between
their middles); from 30 to 45 units between the middles a person's head top is 9 to 17 degrees above the view's
middle and its waist 9 to 16 below it. Only a tall person pressed right up against the player (under about 20 units
between the middles) has the top of its head out of the view. The view turns
and tilts toward that point as the mouse turns it, at most 360 degrees a second. A swing starts only within reach, turned to the aim point (12 degrees across,
24 up or down) and with the crosshair on the target by the same pick the inspect HUD uses (`dbg hud on`), here from the
player's own eye along his view, as his blow takes them, whatever camera draws the picture (up to v0.0.79-dev2 it was
the drawn view's: under [`dbg cam fight`](CAMERA_MARKS.md#fight) a thin enemy was met only by chance); when the
crosshair holds something else (a post, another actor) the player waits two seconds, then walks round the target at
its striking reach, as a player walks round a companion standing in front: the view held on the target, a step to one
side (first away from what holds the line), walking in when the gap is over 70 % of the reach and stepping back under
35 %, the line read every frame and a swing the moment it is clear. When a way gets no further round for 0.6 seconds of
play (a wall, a table, the companion's own body) or has gone 150 degrees round with the line still blocked (a companion
that keeps walking back into it), the walk turns back the other way. After three turns, 15 seconds of play walking
round, or 60 seconds of real time with the line blocked, the run ends with one line naming what held it last, the walk
round (its last way, its turns, its seconds of play) and the place (the map, the fighter's and the target's local
position, the facing): `dbg fightallhostiles: the line to NAME (entity N) stayed blocked S s of real time, last by NAME
(entity M); the walk round it went left last, turned back 3 times, 6.1 s of play; at map ...`. The companion is never
moved or told anything: the player walks round. Up to v0.0.75-dev2 the player sidestepped one way only and ended after
10 seconds: with that way closed (a wall beside the target) or a companion walking back into the line, it stood in
front of the target and never swung. A body never holds the line: the pick
looks through every dead actor but the target, as the original's blow passes the dead (it skips them, and its line of
sight tests only the world, the ground and doors). Up to v0.0.74 a body lying on the floor in front of the target held
the crosshair, and the fight stood ten seconds without a swing and ended failed; the inspect HUD's own pin still names
a body, to search it. The 60 seconds are counted on the
clock, however long the frames take, and the fight's own walk round, which can take the target out of the
strike's reach for a moment, does not start them again. They add up over every stretch the line is blocked, and the
walk round keeps its way and its turns from one stretch to the next, until the target is hurt (its health goes down,
by the player's blow or anyone's): a line that clears for a moment (a companion's drawn frame swaying in and out of
it, a swing that misses) or a target that steps about no longer starts the count again. Up to v0.0.75-dev2 each of
those started it all again, and a fight with the line blocked most of the time stood until its 300-second limit. The
walk round's own measures (its 0.6 seconds, its 15 seconds) are seconds of play, the movement's
own time, which a long frame does not stretch. Up to v0.0.74-dev7 they were counted in game time, at most 0.1 s a frame, started again by any such
moment, and the sidestep went left and right in turn: a fight stood almost a minute in front of an enemy with a
companion in the line, never swinging and never ending.
An enemy of the player in the line is fought, never walked round: when the blow would take, or the crosshair holds,
another living actor that fights the player (the combat layer's own state, as `dbg fightallhostiles` chooses its
enemies), `dbg fightallhostiles` takes that enemy on first, as the player's own blow would take it, and sets the
target aside, neither killed nor failed (`dbg fightallhostiles: enemy 1: NAME (reference R) set aside after S s:
NAME (reference R), who fights the player too, holds the line to it; fought first`, then that enemy's own `enemy 2:`
line); the target set aside is chosen again when it is the nearest, under its own number, and the summary counts each
enemy once. `dbg npcattack` strikes such an enemy on the way to its own target (`...: it fights the player too; struck
on the way`). A companion or a bystander in the line is still never struck. Up to v0.0.75-dev2 an enemy pressed
against the player in the line was handled as a companion is: a fight stood 300 seconds walking round its target in
the Black Shalk Cornerclub while another thug held the line.
The game decides a blow when it lands, at the swing's hit key (about two thirds of the way through the swing), so an
actor who steps into the crosshair's column after a swing has begun takes it, as in the original. The automated fights
never strike a companion or a bystander, so they look ahead: no swing starts while such an actor is in the column or
near it, within the reach plus how far she can move (her own speed, measured frame to frame) before the hit key
(`dbg <command>: no swing: NAME (entity N), whom the fight never strikes, is near the blow's way (gap G) and could step
into it before the hit; a step aside`, then the step aside and the walk round as for her in the line). One who comes
near after a swing has begun gets the view turned off where she will be at the hit, out of the hit cone, until the
hit lands (`... comes near the blow's way T s before its hit (gap G): the view turned off her`); that blow then finds
no one. The game's hit rule and the hands are as they are. Up to v0.0.75-dev2 a swing started on the one frame whose
blow read clear, and a companion at the column's edge was struck once in the Black Shalk Cornerclub.
One who stands behind the enemy does not hold the swing: the blow takes the nearest body in its way, so it cannot meet
him unless he comes nearer than the enemy before the hit (his gap less his own way in that time, against the enemy's
gap and the way the enemy can fall back, with 8 units to spare, so that two who stand side by side still count). When
another's blow fells the enemy in the middle of a swing, the view turns off the one behind until the hit. Up to
v0.0.79-dev2 anyone within the reach and the column counted: in the same club a guest at a gap of 31 behind the thugs
(gap 11 to 18) held every swing for 14 seconds and then for 30.
While the swing waits for a clear line, the trace's first words name who holds it: `aiming (NAME, entity N, holds the
swing)`, `walking round it (NAME, entity N, holds the swing)`, or `(the blow finds no one)`; `aiming (the crosshair is
not on it)` is left for a wall, an object or nothing under the crosshair. `dbg fightallhostiles status` says the same.
The blow's own rule must take the target too: before a swing the fight asks
which actor the swing's hit would take now, by the hit mode the swing uses (the crosshair's column, its ray, the hit
cone, or the original's cone), and when that is another actor (a companion standing nearer in the crosshair's column)
or no one, it does not swing and walks round the target the same way, with one line naming the actor the blow would find (`dbg
npcattack: no swing: the blow would find NAME (entity N) first, by the crosshair's column (gap G), not TARGET (entity
M); a step aside`, or "would find no one"). With `developer 1` the debug log adds the place in that frame: `dbg
npcattack: no swing at: map MAP, the fighter local X Y Z, facing W 270 P:0; the target local X Y Z; in the way
entity N, local X Y Z` ("in the way no one" when the blow finds no one). Before, a swing started on the crosshair
alone, and a blow meant for an enemy could land on a companion beside it.
The attack button is held through the swing, as a full-strength blow is
held. While a fight or autoheal plays the attack button, the inspect HUD passes it on to the hands instead of pinning
what is under the crosshair (its hint says so); up to v0.0.73-dev7 every press became a pin with the HUD on, and a
run with the HUD on never swung. Each player of the button (a fight, autoheal, the stats gym's strike ring) takes and
lets go of its own hold only, so one that ends, or a stance request, never takes the button from another (up to
v0.0.74-dev2 the strike ring's own `dbg ready` did). The swings come
in turn as the three attacks by the player's movement rule (standing: chop; strafing, left and right in turn: slash;
moving forward: thrust), unless "always use the best attack" is on. With hold to block chosen (`aw_combat_block 1`), a
shield and a one-handed weapon, Block is held while the enemy winds up a blow. With bare hands or a two-handed weapon the
button raises no shield, so the swing goes on (up to v0.0.79-dev2 it was held back for a block that could not come).
With the automatic block, the default, the shield blocks by
itself and the swing goes on, and so it does under a shot or a spell, which no shield blocks (before v0.0.79-dev2 the
blow was held back in both cases). After every third swing the player steps back out of reach for half a second. A walk
that does not close in sidesteps, left and right in turn; after 10 seconds without getting nearer the target counts as not
reached. A fleeing target is followed for up to 15 seconds without getting nearer. A readied bow or thrown weapon ends
the run (the controller plays melee only).

**A foe that acts from afar is run at.** The fight walks up to its target; one whose next action works from afar (a bow,
a crossbow, something thrown, a spell or a magic item cast at a distance) is run at with the player's own run key
(since v0.0.79), until the gap is within 16 map units of the weapon's reach. A foe with a blade comes by itself and is
walked at, since running costs the fatigue the blows need. Nobody runs at an edge or while stepping aside. Up to
v0.0.78 it walked at everyone: in Andrano Ancestral Tomb a skeleton archer 174 map units away shot twice before
the player had reached it. The trace line says `held forward run`.

**Ledges.** The fight's walk never leaves the floor it stands on (since v0.0.79). Before a step toward the target, back
or aside is held, the floor that way is looked at, from the next step to the distance the player still needs to stop: a
place with no floor within 64 map units under it, or one too steep to stand on with no floor beside it, is a ledge, and
the step is not taken. Nor is a step down that he could not climb back up (more than a step and the steepest slope he can
stand on), unless the foe is down there, at most 64 below him. A foe on a floor below is waited for at the edge; when it comes no nearer for 3 seconds it counts
as not reached, and the walk (`dbg goto`), which knows the way down, goes on. While the edge holds him he stands: the
step aside of a stuck player is not taken, since it would only lead him along the edge and down its steep side. A slope
down to a floor, a step and a stair are walked as before. Up to v0.0.78 the fight went straight at the foe: in
Arkngthand's Hall of Centrifuge it stepped off the landing about 180 map units down, which cost more health than the
blows. A fighter the walk could not reach and no longer fights back is not taken up again by the walk's next fight on
the same walk. The line:

```
dbg fightallhostiles: no floor within 64 under the next step (L ahead): not stepped off toward NAME; at PLACE
dbg fightallhostiles: a floor N down he could not climb back from under the next step (L ahead): not stepped off toward NAME; at PLACE
```

**The body's search.** npcattack after its kill and npcloot search a lying body as the player does. The view is turned
and tilted onto the middle of the box the use key meets the body in (its drawn frame, lowered to its lying height), the
player walks in until the use key's own focus (the one the "Search" hint shows) holds the body, and the use key is
pressed only then, with the view settled on it. Nothing moves the body or the player to it, and nothing picks it for the
use key. The use key reaches a person or creature 72 units from the eye, so a body is often searched from where the
player stands. A walk that gets no nearer for two seconds (someone in the straight line, such as a companion, or a
counter's corner) walks round with the view held on the body: first away from what stands in the way, the other way when
that way gets no further, three turns at most. Standing over the body with the focus on something else (an item lying
on it) waits two seconds, then walks round the same way. Up to v0.0.76-dev4 the walk held forward until the eye was 41
units from the body, so a body in the use key's reach that the player could not walk nearer to (the companion in the
line) was walked into until the limit, and after four seconds near a body the use key was pressed whatever the focus
held. While the combat readout is on (`aw_combat_readout`), a trace line a second says the step, what the focus holds
and how far the view is off. Checked by the engine's own tests; not yet seen in a running game.

**What it prints.** A line when it starts (the target, its reference, the distance and the limit), one when the target
dies, one when the body opens (the items on it), and the result:

```
dbg npcattack: OK: Mudcrab (reference 1234) looted after 23.4 s: 9 swings, 6 hits, 3 misses, 30 health dealt, 7 taken, 0 blocked, 1 heals; looted 2 items (1 kind); normal play
dbg npcattack: at map ..., Exterior, cell -2,-9 (Bitter Coast Region), local ..., global ..., facing W 270 P:19; Mudcrab at ...
```

A run that does not succeed says `FAILED` and why: not found here, not dead (npcloot), not reached, fled, player died,
stopped at the limit, stopped (off), the place changed, the game never got the keys (the console or a window stayed
open for a minute), its body was not reached, the use key's focus never came onto its body, its body did not open
(three tries with the use key, or the use key found something else: a dialogue, another's strip, another window), an
item is not on the body, its body must stay (npcloot's dispose refused), gone from the place, a ranged weapon readied, the attack button gave no swing (three presses over two seconds without the hands
going into the punch; a line before it says what held the button back: fighting switched off by the story or a
script, or the inspect HUD), the weapon stance did not come (the stance function's line says
why), its best carried weapon could not be equipped (the line before it says why), or the crosshair never came onto it. While the player is knocked down or paralysed the fight holds nothing and
waits for him to get up (the trace says `knocked down (waiting to get up)`), and its count of presses without a swing
starts again from nothing; up to v0.0.75-dev2 it pressed on while he lay down and gave the target up after two
seconds as "the attack button gave no swing", three times in a row in a fight with three foes who knocked him down
often, and npcattack gave its one target up the same way. A wait of 30 seconds of real time without getting up (a
lasting paralysis) ends the run as `the player stayed knocked down or paralysed`, after a line that says how long. The counts are the combat layer's own (its swings, hits, misses, blocks, health
dealt and taken), added up across its encounters, and the heals are the ones autoheal used during the run. The last
word is the run mode: `normal play`, or `assisted:` with each aid that was on (vanish, god mode, notarget, noclip,
and since v0.0.77 smite, below).
fightallhostiles writes one such line per enemy (`dbg fightallhostiles: enemy 2: OK: ...`) and a summary line with
the enemies, kills and failures.

Every failure of the body's search, and a limit reached during it, writes a line before the result that starts with
the body's name and reference and says why, then where, in the same words as the walk's own place lines (`dbg goto`
and `dbg events`): the map, Interior or Exterior, the cell (and region outdoors), the local position (and the global
one outdoors) and the facing; then the aim point (the middle of the body's use box), its distance from the eye and
along the floor, the use key's reach, and the walk round in the same words as the fight's blocked line (its last way,
its turns, its seconds). What stood in the way and what the focus held are named by entity, reference and record id,
marked when it is the player's companion or one who follows him, or named as the world (a wall, a counter, a post)
with the point it was met at. At a limit the line says what the step was doing; what the focus held is in the trace line of each second before it, and what stood in the way in the walk round's line:

```
dbg npcloot: Ethys Savil (reference 217853): no aim on the body: in the use key's reach the walk round used its tries and the use key's focus stayed on another person or creature: ...; the player at map vqi005, Interior, cell "Vivec, Black Shalk Cornerclub", local ..., facing ...; the aim point (the middle of the body's use box) ..., 58 units from the eye (54 flat), the use key's reach 72; the walk round it went left last, turned back 3 times, ... s of play
```

Autoheal writes each heal with the health before it, the line, the potion or spell, the count carried before and
after, the effect's magnitude and seconds, and the health after; a cast names its cost and the magicka before and
after, and whether the Restore Health effect landed.

**Smite: debug help for a route walk (v0.0.77).** `dbg smite on [RADIUS]` is no fight played: while it is on, every
actor that fights the player (the same combat-layer state `dbg fightallhostiles` reads: alive, its target the player,
not passive) within RADIUS map units of him (the flat distance between the two bodies' sides; 2048 by default, 64 to
16384) dies at once by the game's own death, as by the player's killing blow (`AW_CombatSpellHit` in
`engine/aga/src/aw_combat.c`, the path a spell that kills takes): the body lies down with what it carries, the fall
and the death voice play, its script's OnDeath and the dead count follow, an essential character's message shows, and
the crime rules judge the kill as the player's. Nothing of the body, its loot or the crime rules is its own. It is
looked at once a frame while the world runs (not while the game is paused or a window holds the world), before the
fights' own frame, so an enemy in its radius never reaches `dbg fightallhostiles`. Each death writes one line with
who, the record id and the reference, how far away it fought, and where, in the debug HUD's words (the map, Interior
or Exterior, the cell and region, the player's local and global position and facing, the body's local position):

```
dbg smite: NAME (RECORD ID, reference R) fought the player G away: dead by the game's own death (N since on); at map MAP, Exterior, cell X,Y (REGION), the player at local X Y Z, global X Y Z, facing VIEW; it at local X Y Z
```

`dbg smite off` ends it and says how many it killed, `dbg smite` alone or `status` says whether it is on, its radius
and the count, and New Game turns it off. Each death marks the save as one a debug command changed the world in, as
`dbg kill` does. It stands in for the fight: the macro checker counts `dbg smite on` as the kill-hostiles shortcut,
a fight's result line says `assisted: smite` while it is on, and the main quest's played runs never use it. Its use is
the route walks' declared debug help ([From a drawn route to a verified one](WAYPOINT_PATHS.md#from-a-drawn-route-to-a-verified-one)): a walk run
with it verifies that the path can be walked, never the play along it. Added in v0.0.77 and checked by the engine's own
tests (its words and who it kills, `tests/aga_fight_test.c`); not yet seen in a running game.

**A rest after each fight (v0.0.77).** `dbg autorest on` rests until healed after each fight of the player's, by the
rest window's own Until Healed and its rules, never by setting health or magicka
([Resting after a fight](RESTING.md#resting-after-a-fight)). A fight is the combat layer's own state (an actor alive
and fighting the player within the actors processing range, as the rest window counts it) or a fight of the controller
running; it is over once neither has held for a second. A rest cut by the wilderness roll's creature is a fight again,
then the rest is asked again. Healed is the player's health at its maximum after the rest, never its hours alone (an
Endurance of 0 restores no health an hour: `no progress`). One line a step (`dbg autorest: a fight: ...`, `the fight
is over: ...`, `resting N hours ...`, `healed: ...`, `no progress: ...`), `dbg autorest status` and `off`; off by
default and after New Game. The macro checker counts
it as the game's own rules run without the window, as `dbg rest`, so a run that uses it is still played.

**Fighting back on a walk (v0.0.77).** A `dbg goto` or `dbg interact` walk that is attacked holds and starts `dbg
fightallhostiles once` itself (the same fight, the same lines and result), then with `dbg autorest on` the rest, then
goes on from where the player stands, never hurt after a rest that could not heal him: then the walk ends `failed:
interrupted` with the reason, before any key or teleport of its way is sent (his own Levitate and a door's use
included), and a walk started again ends the same way while a recovery a walk gave up on stands; a way typed while the
recovery is still to come waits for it, then is chosen again; a way typed while an actor fights the player waits for
the fight back first, then is chosen again; a ninth fighter it cannot keep beside eight ends the walk too, named. It
goes on hurt only while every fighter at him is one it keeps
([Attacked on the way](WAYPOINT_PATHS.md#attacked-on-the-way-v0077)). A
fightallhostiles or another fight already running takes the attacker; the walk waits for it to end. The fight the walk
started is the walk's own and never outlives it: `dbg goto stop`, `dbg interact stop` or any other end of the walk ends
that fight with its held keys let go, while a fightallhostiles run that was going already, or one typed since, goes
on. Checked by the engine's own tests (the rule that starts it and the hold's frames beside the rest's rules,
`tests/aga_goto_test.c`; the switch's steps, `tests/aga_fight_test.c`; the rest, `tests/aga_wait_test.c`; the step
executor's clocks during the hold, `tests/aga_exec_test.c`; the walk's fight ending with the walk, on the fight's own
engine code, `tests/aga_fightback_glue_test.c`; the walk and the rest together, typed as commands on their own engine
code, `tests/aga_walkhurt_glue_test.c`); not yet seen in a running game.

**Spells on the player.** While the combat readout is on, a fighter's cast says how it went (`Combat: NAME's SPELL
is cast (roll R, chance C %)`, `... fails (...)` or `... is cast but leaves for no one`), a touch spell out of reach
says so (`Combat: NAME's touch spell misses you: gap G, its reach R`), and a spell that lands on the player names each
of its effects (`Combat: NAME's SPELL on you: Poison lands, magnitude 14.0 for 10 s (resisted 0 %)`, or absorbed, or
resisted in full) and the health before and after. The health a damage effect takes from the player (Damage Health,
Poison, Fire, Frost and Shock Damage, Absorb Health, Sun Damage), at once or over its seconds, is taken as a blow's
is: counted in the fight's result and summary lines and in `dbg combat`, and, while an enemy fights the player, said
once a second of play by effect (`Combat: Poison took 4.0 health from you in 1.0 s (health 31.2 left)`). Up to v0.0.74-dev7 a cast said only its
start and a spell's damage counted nothing: a fight lost to an enemy's spells showed almost nothing taken.

While the combat readout is on (`dbg combat readout on`, the default), a fight writes one trace line a second, so a
run that fails says why:

```
dbg npcattack: trace 3.0 s: striking; gap 12.4, reach 30.1; target at -947.0 339.0 18.0, aim -947.0 339.0 21.5 (creature, the middle of its drawn body, 3.5 above its position); yaw error 2.1, pitch error -0.8; crosshair on it (entity 6); hands ready, goal up, magic down; held attack; swings 1, presses without a swing 0
dbg npcattack: trace 2.0 s: striking; gap 21.0, reach 30.1; target at -512.0 88.0 0.0, aim -512.0 88.0 22.4 (person, 3/4 of its height: 22.4 of 29.9 above its feet (Wood Elf male, race height 0.90, scale 1.00)); yaw error 0.4, pitch error 0.2; crosshair on it (entity 9); hands ready, goal up, magic down; held attack; swings 2, presses without a swing 0
```

The phase, the gap between the two bodies and the weapon's reach, the target's position this frame and the point
aimed at with how it was found (a person: three quarters of its height, with its race, its race's height and its own
scale, or "race not known" when its record names none; a creature: the middle of its drawn body, or of its own box or
its box when its drawn body is not known), what the view still has to turn and tilt, what the crosshair holds (on the
target: "but the blow finds entity N first" or "but the blow finds no one" when the blow's rule takes another actor
or none), the hands (down, drawing, ready, swinging, lowering) with the stance
wanted and the magic, the controls held, the swings and the attack presses still without a swing.

### The stance (v0.0.73)

One stance function readies the player's hands as the player readies them, and `dbg ready`, the fights and autoheal
all use it (`stance_ask` and `stance_frame` in `engine/aga/src/aw_fight.c`, its rules `AW_StanceStep` in
`aw_fight_rules.c`). It presses the Hands key (F) and the Magic key (R) as the keys send them and takes the weapon off
or puts it back on as the inventory window's equip does (the item's script around it and its sound); it never writes
the hands' state itself. It presses only while the hands are still (down, or up and ready), never while they draw,
swing or lower, gives each press half a second to show, and confirms the stance once the hands are still in it. After
5 seconds of play or 4 presses it gives up and says why (fighting or magic switched off by a script, the player
knocked down, magic in werewolf form, the hands still moving).

- `dbg ready weapon` draws the equipped weapon; with none equipped it raises the fists and says so. A weapon that
  `dbg ready fists` took off goes back on first, and so does the weapon a fight chose (above); an equip that is
  refused fails the request at once with its reason.
- `dbg ready fists` raises the empty hands even with a weapon equipped: the weapon is taken off first (and remembered
  for `dbg ready weapon`).
- `dbg ready magic` readies the selected spell or enchanted item; with nothing selected the stance still comes up and
  the line says "nothing selected".
- `dbg ready none` puts everything away. Readying one stance from another swaps them, as F and R do.
- `dbg ready status` says the stance now, what is readied, what each hand holds and the magic selected.
- `dbg readycombat on` / `off` is `dbg ready weapon` / `none`; `dbg readymagic on` / `off` is `dbg ready magic` /
  `none`.

Each command is idempotent: asking for the stance the hands are already in changes nothing and says OK at once, so a
macro need not know where the hands are. Its result is one line, `dbg ready: weapon: OK in 0.6 s (1 step): weapon
Iron Saber (iron saber)` or `dbg ready: weapon: FAILED: ...`.

**The stance lines.** Every stance change writes one line:

```
Stance: none -> weapon at 812.4 s, by dbg ready; readied: weapon Iron Saber (iron saber); right hand: weapon Iron Saber (iron saber); left hand: nothing; magic selected: nothing selected
```

From, to, when, who made it (the command or fight that asked, the player's own F or R, or the game or a script: a
change of form, a bound weapon), what the stance readies, what each hand holds (weapon, shield, light, lockpick or
probe, by name and record id) and the magic selected (a spell by name and record id, a made spell by name, an
enchanted item by name and record id, or nothing selected). The same goes to `stance.csv` with the other diagnostic
logs (written as it happens with `dbg logs live on`, else at Exit game or `dbg savelogs`). The lines are written for
the commands' and the fights' own changes, and for every change once a `dbg ready` command was used, while
`dbg ready log on` is set, or while `dbg logs live` is on; `dbg ready log off` returns to the commands' own. Normal
play writes none.

**Cost.** Nothing while every command is off: the executor's frame tests one pointer, and the hands compare their
stance with the last one once a frame. On, one pass a frame over the 16 fight slots and the player's numbers, the
aim point from the target's box, and the crosshair's pick (one trace and one pass over the drawn actors) only while
turned to the target in reach; autoheal compares the health with its line every frame and reads the carried
potions only when a heal is due. A stance request: one step a frame while it goes; a stance line reads the two hands'
items (kept by id) and the magic selected. Under a kilobyte of static state, nothing allocated; the frame time on is not
measured yet ([the debug cost list](performance/DEBUG_COST.md)).

Not in this first slice: saved profiles of moves, recording a fight, choosing the weapon or spell to fight with, and
a ranged fight.

## Cost on a 68040

Up to sixteen actors fight at a time since v0.0.68 (four before: a script that started a fifth fight lost it, and the
game's scripts start six at the player at once and fifteen against each other in the Skaal village attack). The
original has no such limit. Each fighter has one fixed slot of 1,946 bytes (its sheet, its path and the spells it
knows, read once when the fight starts), no allocation; the sixteen slots and their rows for the quick retry are about
34 KB of resident memory, 26 KB more than the four had. `dbg combat` prints the slots in use and the starts refused
for no slot.

Every map keeps edicts free for the held weapon and shield of four fighters. A fifth armed fighter draws its weapon
and shield only while the map has 76 or more edicts to spare; on a map that full it fights with the same rules and
nothing drawn in its hands, and `dbg combat` counts it ("held items left out").

**Held items and the swing's clock (v0.0.69-dev7).** Each actor holds the weapon and shield its own record has equipped,
through the held model path in its row of the actor table; a ranged fighter holds its bow, crossbow or thrown
weapon, since v0.0.70 also one whose model was built with no item tag (it hangs on the right hand's weapon bone)
(ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69, ACTOR-RANGED-WEAPON-NOT-HELD-69), and every one of the 58 armed
creature records gets a tag of bones and scale on its model and holds its weapon and shield (CREATURE-COMBAT-WEAPON-54);
since v0.0.69 this includes the rieklings and Barilzar (`lich_barilzar`), whose animation tables of their own now keep
the weapon and shield bones of their skeletons (CREATURE-OWN-TABLE-NO-ITEM-BONES-69, [actor records](ACTOR_RECORDS.md)).
A creature that is not two-legged plays only its own animation files, as in the original, which gives the shared
humanoid animations to two-legged creatures alone: it has no weapon stance, draw or weapon swing unless its own files
have them, and attacks with a random one of its own attacks, also with a weapon in its hand
(CREATURE-NIXHOUND-HUMAN-MOVES-67). Since v0.0.70-dev6 that one roll gives both the attack shown and the blow's type
(attack1 a chop, attack2 a slash, attack3 a thrust: its damage range, or its weapon's for that type), among the attack
groups its table has, and the swing takes that group's own time, its blow at the group's hit key; before, the picture
and the damage were rolled apart, so a creature with two attack groups still dealt its third attack's damage, and every
attack took the first one's time (reference: `character.cpp` chooseRandomAttackAnimation and handleTextKey; `dbg
combat` counts these swings).
Before, a creature on the humanoid skeleton found the humanoid groups too: the goblins and Almalexia swung the
humanoid one-handed chop, and ash zombies, daedroths and nix-hounds punched and walked with raised fists. Two-legged
creatures (the skeletons, the dremora, the golden saints, the liches, Barilzar) play their weapon's humanoid groups as
before. The item tag tables hold 64 armed models in all; when they are full, the next armed
model takes the entry of a model no live actor uses, so every armed person draws its weapon (HELD-ITEM-TABLE-FULL-69).
A skeletal fighter's swing or shot lasts its own weapon group's keys at the weapon's speed and lands on the shown hit or
release key; the hit recovery lasts the shown hit group; the AmiWind dodge and block on a miss stay the default
(ACTOR-ATTACK-ONE-CLOCK-69). The weapon and shield appear at the draw's attach key and go at the put-away's detach key, no
swing starts under the draw, and a draw while moving plays on the torso so the legs keep walking
(ACTOR-WEAPON-SHOWN-BEFORE-DRAW-69, ACTOR-DRAW-STOPS-LEGS-69). A creature collides only up to its drawn height
(ACTOR-CLIP-ABOVE-DRAWN-BODY-69). Since v0.0.70 the animation picks an actor keeps (its stance, whether it fights) belong
to that actor alone and start afresh at every map and spawn, so a skeleton champion with an axe and a shield holds them
on its right hand and its shield arm and swings the axe, whatever fought on the pit before it
([the animation kit](ANIMKIT.md); CREATURE-SHIELD-ON-STRIKING-HAND-69, CREATURE-ARMED-SWINGS-HANDTOHAND-69). Since
v0.0.70-dev6 a melee swing shows its strength as the original does: the wind-up stops at the strength's point between
the group's "min attack" and "max attack" keys, the release from "max attack" skips more of its way to "min hit" for a
weaker blow, the blow lands at "hit", and the follow-through is the small, medium or large one by the strength (under
0.33, under 0.66, above); the swing's time and the moment of its blow come from the same three sections, so a weak
one-handed chop takes 0.5 s with its blow after 0.25 s, a full one 1.25 s with its blow after 0.88 s
(ACTOR-SWING-STRENGTH-NOT-SHOWN-69; OpenMW `character.cpp` updateWeaponState, `aicombat.cpp` updateAttack). Shots keep
their one span. Open: the rest of the original's weapon use.

Per fighter: one
think every 0.1 s using the companion's navigation (at most two search traces
plus the step's own moves; a walking fighter beyond the collision none, two ground
lookups, one chunk range and one terrain layer sample instead, since v0.0.76) and per frame only the animation frame. Nothing
runs while nobody is hostile except the player's fatigue return; the punch is
followed only from the moment the attack button is pressed. `dbg combat`
prints the measured thinks, traces, time per think and bytes. The player's
melee blow looks for its target once, at the blow's hit key: in Exact over
the actors within 48 units plus their size along the ground (a box test and
one sight trace for each the crosshair's column meets), in Morrowind cone
over the living actors on the map (a sight trace for those in the cone). The
setting is one saved number and adds no memory per actor.

Measured in the game with six fighters a greeting starts at the player at once (v0.0.68-dev8, the 68040 preset, 32 MB
Fast RAM): 40 to 45 thinks a second, 0.3 to 0.5 ms a think on average, single thinks of 80 and 111 ms, and one frame
that spent 297 ms in the combat layer during the fight, most of it outside the thinks. The frame the six started in
stayed under half a second. To name such a frame, `dbg combat` prints since v0.0.68 the worst frame of the encounter
with its parts (the thinks, the blows landing, the casts leaving, the player's own part, the music's switch, and the
animation with the held items), the worst think with its fighter, and the worst frame of fight starts (the sheets read
and the fighters engaged), each with the time it waited for the disk.

Fighters started in the same moment think in the same frame from then on. The setting `aw_combat_think_cap` N (not
saved; 0, the default, is off) lets at most N fighters think in one frame, in turn; the share grows when a fighter
would otherwise wait longer than the original's reaction time of a quarter of a second, and the swings, the casts and
the animation run every frame either way. It stays off until the comparison in the game is recorded here.

What a blow reads from disk is read before the blows. A blow asks for about seven magic effects of each of its two
fighters (the hit chance and the resistance to normal weapons), and each answer includes the fighter's always-acting
abilities, which are read from the actor table. Each actor's list is read once and kept (24 actors, about 2.2 KiB;
read again when a script changes the list or a game loads), and a fight's start reads its fighter's and the player's
list, so no blow reads them. The fight's own sounds (the ten of `combat/settings.txt`) are loaded with the area's first
fighter sheet, during the area load, and looked at again at every fight's start. A voice line found in the voice pool
once is not looked up on disk again. `dbg combat` prints a "Before the blows" line with these counts. Measured before
the change (v0.0.68-dev9, six fighters attacking the player, 32 MB Fast RAM, the default emulator preset): the worst
fight frames were 219 ms and 296 ms, nearly all of it disk wait inside the blows. Still read in the frame it is first
said: a fighter's voice line (one file).

Disk: combat/actors.txt (about 490 KB, every NPC record, read one letter's
rows per lookup), combat/settings.txt, ten sounds (about 40 KB), the creatures'
sound generators (combat/sndg.txt, about 30 KB, and 147 sounds, about 1.7 MB) and
the four fighters (about 0.3 MB each).

## Known limits

- A walking fighter beyond the collision where the area has no distant terrain layer (Solstheim) knows only the lowest
  and highest ground of the chunk it crosses: its height out there is an estimate within that range (it is not drawn
  there, beyond the view distance), and water stops it only where the whole chunk is water, so it may cross a narrow
  stream or a pond out there. It is set on the real floor when it reaches the held ground.
- A walking fighter who stands on a bridge or a rock beyond the collision does not follow you while you keep away from
  him; one who starts on open ground takes the terrain's way also where a bridge would carry him.
- A saved game keeps who is dead, who was fighting and every fight order with its target (the actors' rows of the
  world change list and the actor records), and the fights start again after loading. It does not keep a fight's
  moment: a swing or a spell under way, a knockdown, the recovery timers and the fighters' paths start fresh.
- Fighters hold the weapon and shield the rules use. Arena fighters have them
  baked into their model (weapon on the weapon bone, shield on the shield
  bone). Town residents draw them only while fighting: each item is its own
  small model, stored once per mesh (items/), placed every frame on the hand
  bone's position from a tag table beside the resident's model (<model>.tag,
  tools/npc_items.py, engine/aga/src/aw_items.c). The item keeps its own size
  (the original also stretches it with the actor's race width and height).
  A skeletal actor's items follow the animation frame it is drawn at: the
  fight sets its frame inside the engine groups, and just before every send
  the frame is moved into the group of its weapon class (the stance, the
  attack, the walk and the run of one-handed, two-handed and wide weapons,
  bows, crossbows and thrown weapons), so the items are placed again at that
  frame before it goes out. Before v0.0.69-dev6 they stayed at the engine
  group's frame, and the weapon hung away from the drawn hand for every
  weapon class (NPC-WEAPON-GRIP-WRONG-69). `dbg animkit pick` prints how many
  item sets and carried lights were placed again and the largest move. An
  actor in a weapon stance does not shield its eyes in a storm, as in the
  original.
- First-person weapon views: since v0.0.59 an equipped melee weapon is drawn in the hands in the original's three
  stances (one-handed, two-handed close, two-handed wide; see [FIRST_PERSON_HANDS.md](FIRST_PERSON_HANDS.md)), and
  v0.0.61-dev2 adds the bow, crossbow and thrown stances (not yet seen in game as stills). Since v0.0.70 the player
  shoots too: the swing of a bow, crossbow or thrown weapon looses a round from the eye along the view,
  as fast as the draw was long (the attack button held), with the original's draw and release sounds. Since
  v0.0.70-dev7 the round leaves as the hands show the weapon group's own "shoot release" key (the original's: 0.7 of the
  swing for a bow, 0.2 for a crossbow, 0.3 for a throw, read from the common animation table's keys while it is in
  memory; reference: `character.cpp` handleTextKey); before, every shot left at the punch's hit moment (0.71), well
  after the crossbow and the throw are seen to let go. `dbg combat` says which moment each shot took. The round comes
  from the ammunition slot (a thrown weapon is its own round, one off its stack) and leaves it; with none of the
  weapon's kind there the attack shoots nothing, as in the original. The round falls with the original's projectile
  gravity and strikes the first body on its path as the player's blow does (a resident not fighting starts its fight,
  the hit roll by Marksman, the weapon's and the round's damage, Marksman's skill use on every shot past the hit
  chance, one of no effect too since v0.0.74-dev2); `dbg combat` counts
  the player's shots. Since v0.0.70-dev7 a round of the player's that is not enchanted turns up in the inventory of the
  person or creature it hits in a quarter of the hits (fProjectileThrownStoreChance, 25), as the rounds of an actor's
  shots do and as in the original (reference: `combat.cpp` projectileHit); before, the player's rounds were never
  kept. The round goes onto the actor's record (what its scripts read; kept as Companion Share keeps a thing); a body's
  search does not list a record's changes yet (BODY-SEARCH-NOT-ACTOR-RECORD-70). `dbg combat` counts the rounds kept.
  Since v0.0.66 people and creatures shoot theirs (bows, crossbows, thrown
  weapons with their ammunition; the rules and the budget in [ACTOR_RECORDS.md](ACTOR_RECORDS.md#ranged-fighters),
  not yet checked in a running game), and since v0.0.70 at the actor they fight as well as at the player. Since
  v0.0.70-dev6 an actor's shot strikes only the one it fights and flies on through every other actor on its path (the
  player when it fights someone else, other fighters, people and creatures in no fight), as the original's projectiles
  of a person or creature do (reference: `projectilemanager.cpp` moveProjectiles, `projectileconvexcallback.cpp`);
  the player's own shots strike any actor they meet. A thrown weapon flies at 300 to 1,000 units a second by the draw
  (fThrownWeaponMinSpeed, fThrownWeaponMaxSpeed; a bow's or crossbow's round at 400 to 3,000), an actor aims straight
  at its target, so a weak shot falls short of a far one (`dbg combat shotaim raised`, not saved: the earlier aim above
  the target by the drop), and a shot flies until it meets a body or the world (one far from you is cleared), as in the
  original; before v0.0.70-dev6 thrown weapons flew at the bow's speeds and a shot ended after 5 s (reference:
  `weaponanimation.cpp` releaseArrow, `worldimp.cpp` aimToTarget, `projectilemanager.cpp` periodicCleanup).
  `dbg combat shotpass off` (not saved) brings back the earlier
  rule, where an actor's shot stopped at the first body on its path and hurt a person or creature in no fight that
  stood in its way (the health it lost stayed on its record, it counted as attacked for the scripts and said a hit
  line, and it did not take up the fight; its hit recovery and knockdown are not shown); `dbg combat` counts the
  actors shots passed through. A weapon loadout (`dbgmode arenapit loadout sword_shield`, config/arena_player.json)
  fights with the weapon's rules.
- The world's NPCs do not yet start fights on their own, other than the witnesses of a theft (their disposition toward the player is not modelled);
  creatures that wander do since v0.0.57, at most sixteen at once since v0.0.68 (four before); in a larger pack the next one joins as soon as one
  falls (a fallen fighter's slot is reused and its death kept, COMBAT-PACK-SLOTS-57). Alarms are not in. Fleeing by the Flee rating is in, on by default since v0.0.66 (`dbg combat flee off` for the earlier rule).
- Sounds play at the listener, not from the fighter's position. Creatures do not yet play their own sound
  generators from their animations' sound keys; the table is built and the `sounds` mode plays it.
- Creatures: combat/actors.txt holds NPC records only, so until v0.0.54 a creature had no sheet and a blow passed
  through it. A creature's sheet now comes from the actor record ([ACTOR_STATE.md](ACTOR_STATE.md)), by OpenMW's
  rules (`mwclass/creature.cpp` hit, getSkill, getArmorRating): its level, attributes, health, fatigue, Fight and
  Flee; its combat value in every combat skill; no armour; its own chop, slash and thrust attacks as health damage
  (minimum + (maximum - minimum) x swing, no Strength modifier, no condition); a bipedal creature punches hand to
  hand. Hit one in the world, or name its record ID in the arena (`dbgmode arenapit daedroth`). Since v0.0.62 the arena
  draws a creature named by its record ID with the model the outdoor world draws it with (its base in the actor table,
  `maps/chim-actors.cca`: the creature's own standing model with its mover for the run and attack frames), so the
  `group` and `aggro` modes show a cliff racer as a cliff racer; a record with no model in the build still gets a
  stand-in.
  Not yet: weapons a creature carries (it fights with its own attacks) and its sound generators from its animations.
  A creature that starts a fight while walking its route now fights with its own run and attack frames (v0.0.61-dev3).
