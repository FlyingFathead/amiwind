# Mechanics parity: every actor by its own stats

_Last updated with AmiWind v0.0.76-dev4 (24 December 2026)._

Every character, creature and NPC fights, moves, talks and reacts by its own attributes, skills, Fight, Flee,
disposition and gear. The reference for each rule is the OpenMW engine (0.51 source), which keeps the original
game's formulas and fixes a few of its bugs. This table lists each mechanic that should read an actor's stats, the
reference function, our function, and whether they agree.

- SAME: our function computes what the reference computes, with the same game settings.
- DIFFERENT: it reads the stats but the formula or a default differs; the column "Since" says when it was put right.
- MISSING: the stat or the step is not counted at all.

Line numbers are those of the files at the time of writing (OpenMW 0.51 `apps/openmw/`, our
`engine/aga/src/`). The game settings (fFatigueBase and the like) come from the player's own master file at build
time.

## Counts (v0.0.66-dev1, 13 November 2026)

25 rows: 16 SAME, 7 DIFFERENT (rows 4, 9, 10, 16, 20 and 25 put right in v0.0.66, row 21 in part), 1 MISSING put
right in v0.0.66 (row 23), and row 24 not audited yet. Since v0.0.76-dev3: 26 rows; rows 10, 16 and 23 put right
further and row 26 (the weapon at each decision) put right in source. Since v0.0.76-dev4: 28 rows; rows 3 and 6 put
right in source, and rows 27 (ordinary weapons) and 28 (a broken weapon or shield) added, put right in source.

## The table

| # | Mechanic | Reference (OpenMW) | Ours | Verdict | Stats it reads |
|---|----------|--------------------|------|---------|----------------|
| 1 | Hit chance | `mwmechanics/combat.cpp:316` getHitChance, `creaturestats.cpp` getFatigueTerm, getEvasion | `aw_combat_rules.c:73` AW_CombatHitChance | SAME | weapon skill (a creature's combat value), Agility, Luck, fatigue; Fortify Attack, Blind, Sanctuary, Chameleon, Invisibility |
| 2 | Weapon damage | `mwclass/npc.cpp:573` Npc::hit, `combat.cpp:452` adjustWeaponDamage | `aw_combat_rules.c:227` AW_CombatSwing | SAME | the weapon's chop/slash/thrust, its condition, Strength, swing strength |
| 3 | Weapon wear | `combat.cpp:416` reduceWeaponCondition, `:150` blockMeleeAttack (the shield) | `aw_combat_rules.c` wear, `aw_combat.c` parse_actor | DIFFERENT, put right in source in v0.0.76 | damage dealt, the weapon's and the shield's condition: from v0.0.54 to v0.0.76 a person's sheet never read the condition the builder wrote for its weapon and shield, so they never wore or broke (and every shield blocked with the light armour sound) |
| 4 | Hand to hand | `combat.cpp:478` getHandToHandDamage, `:331` getHitChance, `:80` blockMeleeAttack | `aw_combat_rules.c:227` AW_CombatSwing | DIFFERENT, put right in v0.0.66 | Hand-to-hand skill, swing strength; a paralysed victim took fatigue damage only (the reference: health damage, no evasion and no block, as when knocked down) |
| 5 | A creature's own attack | `mwclass/creature.cpp:258` Creature::hit | `aw_combat_rules.c:227` AW_CombatSwing, `:350` AW_CombatCreatureSheet | SAME | the record's attack ranges, swing strength |
| 6 | A creature's melee weapon | `creature.cpp:258` Creature::hit with a weapon; `mwworld/store.cpp:919` the thrown type has no condition | `aw_combat_rules.c` AW_CombatCreatureWeapon | DIFFERENT, put right in source in v0.0.76 | the weapon's damage and condition, Strength, the creature's combat value: until v0.0.76 a thrown weapon taken up in a fight kept its record's condition, so its shots wore it and its damage fell |
| 7 | Armour | `files/data-mw/scripts/omw/combat/local.lua` adjustDamageForArmor; `npc.cpp:1025` getArmorRating | `aw_combat_rules.c:227` (armour step), `:125` AW_CombatUnarmoredRating | SAME | armour rating (worn pieces and their skills, Unarmored) |
| 8 | Block chance | `combat.cpp:71` blockMeleeAttack | `aw_combat_rules.c:158` blocks | SAME | Block, Agility, Luck, fatigue of both; the attacker's weapon skill; swing strength; standing still |
| 9 | Block fatigue cost | `combat.cpp:157-168` blockMeleeAttack | `aw_combat_rules.c:158` blocks | DIFFERENT, put right in v0.0.66 | the load over the capacity (at most 1) x fFatigueBlockMult was not counted |
| 10 | Swing fatigue cost | `combat.cpp:532` applyFatigueLoss | `aw_combat_rules.c` AW_CombatAttackFatigue | DIFFERENT, put right in v0.0.66 and v0.0.76 | the load over the capacity x fFatigueAttackMult was not counted; until v0.0.76 the swings that reached no one and the shots still left it out, and the player's swing in the air cost the base alone |
| 11 | Fatigue return | `mwmechanics/actors.cpp:939` calculateRestoration | `aw_combat_rules.c:339` AW_CombatRecover | SAME | Endurance |
| 12 | Knockdown | `local.lua` applyStagger; `npc.cpp:679` onHit | `aw_combat_rules.c:227` AW_CombatSwing | SAME | Agility, health damage |
| 13 | Knockout | `creaturestats.cpp` (fatigue below 0) | `aw_combat_rules.c:227`, `:339` | SAME | fatigue |
| 14 | Critical strike, damage to a fallen victim | `npc.cpp:573` Npc::hit | `aw_combat_rules.c:227` | SAME | awareness, knocked down |
| 15 | Attack on sight | `combat.cpp:623` isAggressive, `:556` getFightTerm, `:577` getFightDistanceBias | `aw_combat_rules.c:311` AW_CombatFightRating | SAME | Fight, disposition (an NPC's derived one, 50 for a creature), distance |
| 16 | Flee | `aicombataction.cpp:457` vanillaRateFlee, `:490` makeFleeDecision, `:160` prepareNextAction, `weaponpriority.cpp:173`, `spellpriority.cpp` vanillaRateSpell | `aw_combat_rules.c` AW_CombatFleeRatingVs, AW_CombatWerewolfFleeMod, AW_CombatSpellAntiFlee, AW_CombatFleeDecisionVs | DIFFERENT, put right in v0.0.66 | Flee, health, level; the rule was off by default, the werewolf case (iWereWolfFleeMod below iWereWolfLevelToAttack) and a spell as the best action were not counted; until v0.0.76 a ranged weapon rated against fleeing as a melee one (no round, the melee multiplier), and a fleeing fighter ran again by its own reach with no sight test (the reference: its pursuer's greatest attack distance, in sight) |
| 17 | Disposition | `mechanicsmanagerimp.cpp` getDerivedDisposition | `aw_dial.c` AW_DialDisposition, `tools/dialogue_lut.py` | SAME (by `tests/aga_dial_rules_test.c`) | base disposition, race, Personality, faction rank and reaction, crime, disease, drawn weapon, Charm |
| 18 | Spell success | `spellutil.cpp:225` calcSpellBaseSuccessChance, `:272` getSpellSuccessChance | `aw_cast_rules.c:13` AW_CastBaseChance, `:31` AW_CastChance | SAME | the school's skill, Willpower, Luck, fatigue, Sound, Silence |
| 19 | Spell resistance | `spellresistance.cpp:29` getEffectResistance | `aw_cast_rules.c:78` AW_CastResistance | SAME | resist and weakness effects, Willpower, Luck, fatigue |
| 20 | Chase, flee and flight speed in a fight | `npc.cpp:864` / `creature.cpp:493` getMaxSpeed, `npc.cpp:1370`/`:1388`, `creature.cpp:866`/`:876` | `aw_move_rules.c:97` AW_MoveActorSpeed, `aw_combat.c` fighter_speed | DIFFERENT, put right in v0.0.66 | Speed, Athletics; every fighter used one fixed 200 game units a second |
| 21 | Wandering speed | the same getWalkSpeed | `aw_ambient.c` walk_speed | DIFFERENT: creatures put right in v0.0.66; an NPC on ForceRun still walks (open) | Speed (Athletics for the run) |
| 22 | The player's walk, run, swim, flight, jump, movement fatigue, encumbrance | `npc.cpp:864`, `actor.hpp` getSwimSpeedImpl, `character.cpp` | `aw_move_rules.c:58-180` | SAME | Speed, Athletics, Acrobatics, Strength, load, Burden, Feather, Levitate, Jump |
| 23 | An NPC's or creature's own load | `mwworld/class.cpp` getNormalizedEncumbrance, `npc.cpp:864` / `creature.cpp:493` getMaxSpeed | `aw_actorstate.c` AW_ActorCarriedWeight, `aw_combat.c` actor_load, `aw_move_rules.c` AW_MoveActorLoaded | MISSING, put right in v0.0.66 | the carried weight, Burden and Feather over Strength x fEncumbranceStrMult: in the fatigue of swings and blocks and in the fight's speed (over the limit: no movement; an NPC and a flyer slowed by fEncumberedMoveEffect); until v0.0.76 read once when the fight began |
| 26 | The weapon at each decision | `aicombataction.cpp:202-229` prepareNextAction, `weaponpriority.cpp:22` rateWeapon (`:55` the enemy's getMaxAttackDistance, `aicombataction.cpp:265`), `:146` rateAmmo | `aw_combat.c` weapons_weigh, weapons_take, next_action; `aw_combat_rules.c` AW_CombatRateWeapon, AW_CombatMaxAttackDistance | DIFFERENT, put right in source in v0.0.76 | every weapon carried with its best round, the weapon skills, Strength, the enemy's greatest attack distance: until v0.0.76 only the weapon in the hand was rated at a decision (the others only when the rounds ran out), and "beyond the enemy's reach" was its melee reach |
| 24 | Alarm and reporting a crime | `mechanicsmanagerimp.cpp` commitCrime, reportCrime | `aw_crime_rules.c` | not audited yet | Alarm, disposition, distance, sight |
| 25 | The weapon taken into a fight | `weaponpriority.cpp:23` rateWeapon, rateAmmo; `combat.cpp` getHitChance; `creature.cpp` getSkill | `tools/prepare_combat.py` equipment, best_weapon, combat_rating | DIFFERENT, put right in v0.0.66 | the weapon skills (a creature's Combat, Magic or Stealth), Agility, Luck: the melee weapon was the one of the highest maximum damage whatever the skill, a weapon of skill 0 was still taken |
| 27 | Ordinary weapons against Resist Normal Weapons | `combat.cpp:180` isNormalWeapon, `:193` resistNormalWeapon, `:268` projectileHit; `npc.cpp:604`/`:624` and `creature.cpp:331` hit; `weaponpriority.cpp:82` rateWeapon | `aw_combat.c` blow_normal, item_normal, shot_normal, weigh_resist; `aw_combat_rules.c` AW_CombatNormalWeaponFactor | DIFFERENT, put right in source in v0.0.76 | the weapon's and the round's silver and magical flags (the item catalogue) and enchantment, the target's resistance now: until v0.0.76 a person's or creature's weapon and round always counted as ordinary, the player's shot was judged by his bow alone, and a fighter weighed its weapons by the resistance the last blow on its enemy had met |
| 28 | A weapon or shield that breaks | `combat.cpp:446` reduceWeaponCondition (unequipped), `:155` blockMeleeAttack (unequipped); `weaponpriority.cpp:28` rateWeapon (0 health rates 0) | `aw_combat.c` weapon_broke, shield_broke, weapons_weigh | MISSING, put right in source in v0.0.76 | the condition at 0: the broken weapon stayed drawn in the hand with its stance and was weighed as whole again; a broken shield stayed on the arm |

## What changed in v0.0.66

- Every fighter chases, flees and flies at its own speed (row 20). An NPC runs at walk x (fBaseRunMultiplier +
  Athletics / 100 x fAthleticsRunBonus), its walk being fMinWalkSpeed + Speed / 100 x (fMaxWalkSpeed - fMinWalkSpeed);
  a creature moves at fMinWalkSpeedCreature + Speed / 100 x (fMaxWalkSpeedCreature - fMinWalkSpeedCreature) and does
  not run faster; a flyer by fMinFlySpeed..fMaxFlySpeed; a swimmer at its speed x (fSwimRunBase + Athletics / 100 x
  fSwimRunAthleticsMult). Example sheets (original units a second): an NPC at Speed 50 and Athletics 45 runs 330, a
  creature at Speed 25 moves 78.75, one at Speed 100 moves 300; the old fixed chase was 800. `aw_combat_speed` above
  0 still sets one fixed speed for everyone. Native tests: `tests/aga_move_rules_test.c`.
- The load counts in the fatigue cost of a swing and of a block (rows 9 and 10). The original masters set both
  factors to 0, so the original game plays as before; a mod that sets them is followed. Native tests:
  `tests/aga_combat_rules_test.c`.
- A wandering creature walks by the creature speeds (row 21).
- A paralysed victim takes a punch to health, has no evasion and cannot block (row 4; the knockdown's extra damage is
  not counted for it, as in the reference). Native tests: `tests/aga_combat_rules_test.c`.
- Fleeing follows the original's rule by default (row 16; `dbg combat flee off` keeps the earlier one, where a fighter
  runs only when it cannot reach the player). An NPC below iWereWolfLevelToAttack runs from a werewolf by
  iWereWolfFleeMod (both from the expansions' masters); when a spell is a fighter's best action, its success chance x
  fAIRangeMagicSpellMult (a Target effect) or fAIMagicSpellMult rates against fleeing in place of the weapon's rating.
  With the original settings only fighters of a very high Flee, or badly hurt ones with some Flee, ever run.
- A fighter's own load counts (row 23): what its record carries, with Burden and Feather, over Strength x
  fEncumbranceStrMult, read once when it engages; it enters the fatigue of its swings and blocks and its speed in the
  fight. Native tests: `tests/aga_move_rules_test.c`.
- The weapon a fighter takes into a fight is weighed by its own skills (row 25; the table in
  [ACTOR_RECORDS.md](ACTOR_RECORDS.md#combat-styles)).

## What changed in v0.0.76 (in source)

- At each decision a fighter rates every weapon it carries with its best round against its enemy and takes up the
  winner (row 26): an archer that starts with its blade at range takes up its bow, and an opening choice of the
  builder is weighed again in the fight. A ranged weapon rates with fAIRangeMeleeWeaponMult only beyond the
  enemy's greatest attack distance: fProjectileMaxSpeed for an enemy with a bow, 1000 for an actor casting, else
  its reach. The player's readied magic is not counted there yet. Native tests: `tests/aga_combat_test.c`,
  `tests/aga_combat_rules_test.c`.
- A ranged weapon rates against fleeing with its round and fAIRangeMeleeWeaponMult, 0 for the chop without a round
  or against a swimming enemy (row 16).
- A fleeing fighter that stopped runs again when its pursuer is in sight and within the pursuer's greatest attack
  distance, or always in sight when that distance is 1000 or more (row 16).
- Every attack pays its fatigue by the one rule, the load included: a swing that reaches no one, a shot, the
  player's swing in the air (row 10; with the original masters the load factor is 0, the player's swing in the air
  now also pays the weapon's weight x the swing x fWeaponFatigueMult).
- A fighter's load is read again when Burden or Feather on it, its Strength or its items change (row 23).
- With the fight readout on (`dbg combat readout on`, the default), a weapon taken up at a decision is named
  ("Combat: NAME weighs its weapons and takes up its ID to shoot (rating R)"), and so is a load that changed in the
  fight ("Combat: NAME carries a load of L now (Burden less Feather B, Strength S)").
- A person's or creature's silver, magical or enchanted weapon hurts a target that resists ordinary weapons, as the
  original's does (row 27): ghosts, atronachs, daedra and vampires meet such a fighter as they meet the player. A shot
  is resisted only when both the bow or crossbow and the round are ordinary (a thrown weapon by itself), for the
  player too: a silver arrow from a plain bow now hurts a ghost. The flags come from the item catalogue, read only for a
  target that resists or is weak to ordinary weapons and kept for the last 32 weapons looked up. A fighter weighs its weapons by its
  enemy's resistance now, so an archer with only plain arrows against a ghost puts its bow away. `dbg combat` counts
  the weapons looked up. Native tests: `tests/aga_combat_test.c`, `tests/aga_ammo_slot_test.c`.
- A person's weapon and shield fight with the condition the builder wrote on its sheet again (row 3), so they wear
  and their damage falls with it; a thrown weapon has no condition (row 6). Native tests: `tests/aga_combat_test.c`,
  `tests/aga_combat_rules_test.c`.
- A weapon that breaks leaves the hand at once (no put-away), the fighter goes on with its fists and at its next
  think takes up its best weapon left, the broken one never again in that fight; a shield that breaks leaves the arm
  (row 28). `dbg combat` counts both. The broken item's condition is not kept after the fight yet. Native tests:
  `tests/aga_combat_test.c`.

## Open

- Row 21: an NPC on ForceRun while wandering.
- Row 24: the crime rules' audit.
- Row 16, the rest: potions and magic items as the best action are weighed since v0.0.74; the flight's run to a
  path grid point (updateFleeing RunToDestination) is not followed yet.
- Row 26, the rest: the player's readied magic in the enemy's attack distance; a Cast When Strikes enchantment and
  the werewolf's silver multiplier in a weapon's rating.
- A character under Paralyze that is in no fight still walks its route (tracked; the walkers are another part).
- Row 28, the rest: the condition a person's or creature's weapon, shield and armour lose in a fight is not kept on
  its record after the fight, so the items looted from it are whole (tracked).
