/* SPDX-License-Identifier: GPL-2.0-or-later
 * Player casting (PLAYER-CASTING-59; docs/MAGIC_EFFECTS.md "Casting"): the rules, pure (aw_cast_rules.c,
 * native tests tests/test_mwscript.py CastRuleTests), and the engine glue (aw_cast.c): ready a spell, pay its
 * magicka, roll for success and deliver its effects on Self, Touch or Target through the active effects
 * (aw_effects.h).
 *
 * Rules from OpenMW 0.51, written independently: apps/openmw/mwmechanics/spellutil.cpp (calcSpellBaseSuccessChance,
 * getSpellSuccessChance), mwworld/worldimp.cpp (startSpellCast: the magicka is paid when the cast starts, "not enough
 * magicka" refuses it; castSpell: the touch target by melee hit contact within fCombatDistance),
 * mwmechanics/spellcasting.cpp (CastSpell::cast: the roll 0..99 below the chance succeeds, a failure plays the school's
 * failure sound; inflict: each effect lands with its range; the bolt carries the target effects). */
#ifndef AW_CAST_H
#define AW_CAST_H
#include "aw_actorstate.h"

#define AW_CAST_SCHOOLS 6
enum {AW_RANGE_SELF=0,AW_RANGE_TOUCH=1,AW_RANGE_TARGET=2};
#define AW_MGEF_NO_DURATION 0x4
#define AW_MGEF_NO_MAGNITUDE 0x8
#define AW_MGEF_HARMFUL 0x10
#define AW_SPELL_TYPE_SPELL 0
#define AW_SPELL_TYPE_POWER 5

/* The skill (0..26) of a magic school (the MGEF record's school: 0 Alteration .. 5 Restoration). */
int AW_CastSchoolSkill(int school);
/* The base chance (OpenMW calcSpellBaseSuccessChance): over the spell's N effects (E, and each effect's record M),
 * the effect whose 2 x school skill (SKILL by skill index) minus its cost term is lowest gives the skill; then
 * skill - COST + 0.2 Willpower + 0.1 Luck. *SCHOOL: that effect's school (0 when N is 0). */
float AW_CastBaseChance(const aw_spell_effect_t *e,const aw_mgef_t *m,int n,const float skills[27],float willpower,
                        float luck,int cost,float effect_cost_mult,int *school);
/* The chance (OpenMW getSpellSuccessChance, capped 0..100): a power 100 when READY else 0; silenced 0; any other type
 * but a spell 100; not enough MAGICKA for COST 0 (CHECK_MAGICKA); ALWAYS (the spell's always-succeeds flag) 100; else
 * (BASE - SOUND magnitude) x FATIGUE_TERM. */
float AW_CastChance(float base,int type,int power_ready,int always,float silence,float sound,float fatigue_term,
                    float magicka,int cost,int check_magicka);
/* The fatigue term (OpenMW CreatureStats::getFatigueTerm): BASE - MULT x (1 - current / maximum), 1 at a 0 maximum. */
float AW_CastFatigueTerm(float base,float mult,float current,float maximum);
/* A rolled magnitude between LO and HI for a draw R in [0, 1): LO + floor(R x (HI - LO + 1)), at most HI. */
float AW_CastMagnitude(int lo,int hi,float r);
/* RACE-RESIST-NOT-ON-SPELL-DAMAGE-64: the effects that resist EFFECT (aw_cast_rules.c) and the resistance in percent */
int AW_CastResistEffects(int effect,int *resist,int *weakness,int *shield);
float AW_CastResistance(float attr,float willpower,float luck,float fatigue_term,float cast_chance,float roll,int no_magnitude);
void AW_MwscriptResistReport(void);   /* aw_mwhost.c: the landings' resistance counts (dbg cast spell prints them) */
/* The seconds an effect lasts once landed: its duration, 1 for an effect without one (OpenMW inflict). */
float AW_CastDuration(const aw_spell_effect_t *e,const aw_mgef_t *m);
/* The ranges among the N effects, a bit per AW_RANGE_*. */
int AW_CastRanges(const aw_spell_effect_t *e,int n);
/* SPELL-ABSORPTION-NOT-IN-ENGINE-72, SPELL-EFFECTS-57 (OpenMW 0.53 spelleffects.cpp applyProtections 330-363,
 * absorbSpell 291-321): an effect of a cast spell, scroll or item landing on someone other than its caster meets the
 * target's Spell Absorption and Reflect effects in turn (MAGNITUDE and KIND, AW_PROTECT_ABSORB or AW_PROTECT_REFLECT,
 * of N: the sums of its always-active spells, then its active effects in their order); a Reflect one rolls 0..99 (ROLL)
 * below its magnitude only when CAN_REFLECT (the caster known, the effect reflectable: AW_CastUnreflectable; never an
 * effect reflected already), an absorbing one only when CAN_ABSORB (never a reflected effect); the first that does
 * decides: AW_PROTECT_REFLECT, else AW_PROTECT_ABSORB, else AW_PROTECT_NONE. A magnitude of 0 or less draws no roll (it
 * can never be below it). An absorbed effect does not land, and the target's magicka rises by the spell's cost:
 * AW_CastRaiseCurrent, the original's raise of a current value (stat.cpp DynamicStat::setCurrent): CURRENT + AMOUNT up
 * to MAXIMUM, a CURRENT already above the maximum kept.
 * Unreflectable: the effects whose fixed flags say so (OpenMW components/esm3/loadmgef.cpp HardcodedFlags, bit
 * 0x10000, MagicEffect::Unreflectable): Lock, Open, Calm, Frenzy, Demoralize and Rally (49 to 56), Soultrap and Turn
 * Undead. A reflected effect lands on its caster with its own magnitude and duration and the caster's resistances, as
 * cast by the caster itself (the game setting "classic reflected absorb spells behavior", on by default: a reflected
 * Absorb gives nothing). */
#define AW_PROTECT_NONE 0
#define AW_PROTECT_REFLECT 1
#define AW_PROTECT_ABSORB 2
int AW_CastUnreflectable(int effect);
int AW_CastProtection(const float *magnitude,const unsigned char *kind,int n,int can_reflect,int can_absorb,
                      int (*roll)(void));
float AW_CastRaiseCurrent(float current,float maximum,float amount);
/* SPELL-EFFECTS-57: Command Creature (118) and Command Humanoid (119) as they land (OpenMW 0.53 mwmechanics/
 * spelleffects.cpp 537-548, read, not copied): -1 the effect is not valid there and does not land (its caster no
 * person or creature, CASTER_ACTOR 0: an object's, a trap's; the target the player; Command Creature on a person or
 * Command Humanoid on a creature, TARGET_NPC 1 a person), 0 it lands and commands nothing (MAGNITUDE below the target's
 * LEVEL), 1 it lands and the target follows its caster while it lasts (an AiFollow of the caster that cancels no other
 * package: aifollow.cpp 65-78). */
#define AW_EFFECT_COMMAND_CREATURE 118
#define AW_EFFECT_COMMAND_HUMANOID 119
int AW_CastCommandRule(int effect,int caster_actor,int target_player,int target_npc,float magnitude,int level);
/* COMBAT-BLOW-PASSES-NO-DISEASE-69 (OpenMW 0.53 mwmechanics/disease.hpp diseaseContact 26-86): at a contact with a
 * carrier (its blow that gets past the hit chance, blocked or not; the player opening its body or its container), each
 * disease of the carrier's list the one in contact does not have passes on when a roll of 0..9999 is below the
 * threshold fDiseaseXferChance (XFER, 2.5 in Morrowind.esm) x 100 x (1 - (RESIST - WEAKNESS) / 100), cut to a whole
 * number; RESIST and WEAKNESS the contact's Resist and Weakness to the disease's kind: a spell with the Corprus effect
 * (aw_spellstore.h AW_EFFECT_CORPRUS) Corprus Disease, else by its type (aw_spellstore.h: 3 a common disease, 2 a
 * blight); any other spell never passes on. The kind's resist and weakness effects: AW_CastDiseaseEffects (1 when SPELL_TYPE
 * with CORPRUS is a disease). Pure. */
#define AW_DISEASE_XFER_CHANCE 2.5f
int AW_CastDiseaseEffects(int spell_type,int corprus,int *resist,int *weakness);
int AW_CastDiseaseThreshold(float xfer,float resist,float weakness);
/* Magic items (v0.0.61; OpenMW spellutil.cpp getEffectiveEnchantmentCastCost, spellcasting.cpp CastSpell::cast): the
 * charge one use of a Cast When Used or Cast When Strikes item takes, by the caster's Enchant skill (COST - COST / 100
 * x (skill - 10), at least 1); the charge left after it, -1 when CHARGE is too little (the use is refused). An item's
 * use never rolls for success. */
int AW_CastItemCost(float cast_cost,float enchant_skill);
float AW_CastItemCharge(float charge,int cost);
/* The starting spells of a new character (OpenMW 0.51 autocalcspell.cpp autoCalcPlayerSpells): over the spells
 * flagged as starting spells, in the masters' order (S, COUNT: each one's ASPT ROW, price COST, SPDT FLAGS and
 * effects), with the character's base SKILLS and ATTRIBUTES: not one of the RACE's spells, the magicka (fPCbaseMagicka
 * Mult x Intelligence) at least the cost, the chance (AW_CastStartChance) at least fAutoPCSpellChance, every skill or
 * attribute an effect names at least iAutoSpellAttSkillMin; at most iAutoPCSpellMax, past it the cheapest gives way.
 * The chosen ASPT rows into OUT; how many. */
typedef struct {int row,cost,flags,n;aw_spell_effect_t e[AW_MADE_EFFECTS];aw_mgef_t m[AW_MADE_EFFECTS];} aw_start_spell_t;
float AW_CastStartChance(const aw_start_spell_t *s,const float skills[27],const float attributes[8],float cost_mult);
int AW_CastStartSpells(const aw_start_spell_t *s,int count,const aw_start_settings_t *set,const float skills[27],
                       const float attributes[8],const int *race,int nrace,int *out,int max);

/* NPC-NO-SPELLCASTING-65: a fighter's choice between its weapon and its spells, rules from OpenMW 0.51
 * mwmechanics/aicombataction.cpp prepareNextAction, spellpriority.cpp rateSpell / rateEffect / rateEffects,
 * weaponpriority.cpp rateWeapon, spellutil.cpp calcEffectCost (written independently). The caster's and its enemy's
 * state the rating reads; HAS: the summed magnitude of an effect now active on the caster (WHO 0) or the enemy (1);
 * RESIST: the enemy's resistance in percent to an effect; ACTIVE: 1 when a spell (ASPT row) is still active on WHO.
 * The game settings: fAIMagicSpellMult, fAIRangeMagicSpellMult (3 and 5 in the masters), fEffectCostMult (0.5),
 * fCombatInvisoMult (0.2). */
typedef struct {
    int npc,beast;                       /* the caster: an NPC (else a creature), of a beast race */
    float health,health_max,fatigue,fatigue_max;
    float skills[27];
    int underwater;
    int enemy;                           /* 1: there is an enemy (else every Touch or Target effect rates 0) */
    int enemy_npc,enemy_ready,enemy_down,enemy_underwater;   /* ready: 0 nothing, 1 a weapon, 2 magic */
    int enemy_armor,enemy_weapon;        /* the enemy wears armour / holds a weapon */
    float enemy_attributes[8],enemy_skills[27],enemy_magicka;
    float (*has)(void *ctx,int who,int effect);
    float (*resist)(void *ctx,int effect);
    int (*active)(void *ctx,int who,int spell);
    void *ctx;
    float spell_mult,range_spell_mult,effect_cost_mult,inviso_mult;
    /* (v0.0.66) the inputs of the kinds rated since: MAGICKA_NEED getRestoreMagickaPriority (2 when a spell it knows
     * costs more than its magicka now but less than its full magicka, else 0) for Restore Magicka and Absorb Magicka;
     * MAGICKA and MAGICKA_MAX for Restore Magicka; the carried weight and capacity of the caster (Feather) and the
     * enemy (Burden), INVENTORY / ENEMY_INVENTORY 1 when it has one; AMMO 1 when the caster carries arrows (the bound
     * longbow); DISPEL: how many effects on WHO (0 caster, 1 enemy) a Dispel or a cure would remove, of EFFECT (-1: the
     * effects of spells), harmful ones (NEGATIVE 1) or helpful ones (0), lasting over 3 s more (numEffectsToDispel). */
    float magicka_need,magicka,magicka_max;
    float encumbrance,capacity,enemy_encumbrance,enemy_capacity;
    int inventory,enemy_inventory,ammo;
    int (*dispel)(void *ctx,int who,int effect,int negative);
} aw_spell_ai_t;
/* calcEffectCost (the game's spell method): the effect's cost from its magnitudes, duration, area and base cost */
float AW_SpellAiEffectCost(const aw_spell_effect_t *e,const aw_mgef_t *m,float cost_mult);
/* rateEffect: the use of one effect of a spell to the caster in this fight (> 0 worth casting; harmful effects on the
 * enemy and helpful ones on itself rate above 0). M's flags: the data's, with AW_MGEF_HARMFUL set from the game's
 * hardcoded list (AW_EffectHarmful). Effects whose rating needs state this table does not carry rate 0 (see
 * docs/MAGIC_EFFECTS.md "Characters cast too"). */
float AW_SpellAiRateEffect(const aw_spell_ai_t *c,const aw_spell_effect_t *e,const aw_mgef_t *m);
/* rateSpell: 0 for a chance of 0, a type other than a castable spell, or a spell still active on its target; else the
 * effects' ratings (each times fAIRangeMagicSpellMult on Target, fAIMagicSpellMult otherwise) summed, times the chance
 * (0..100) / 100. ROW the spell's ASPT row (the ACTIVE test). */
float AW_SpellAiRateSpell(const aw_spell_ai_t *c,int row,int type,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,
                          float chance);
/* rateWeapon for a melee weapon: DAMAGE chop, slash, thrust (min, max) to (s^2 + t^2 + c^2) / (s + t + c) of their
 * means, times the strength factor (fDamageStrengthBase + fDamageStrengthMult x Strength / 10), the condition share
 * (CONDITION 0..1), the hit chance (percent, clamped to 0.01 .. 1), the weapon's SPEED and fAIMeleeWeaponMult; 0 at a
 * weapon SKILL of 0. Hand to hand rates 0 (OpenMW's default action). */
float AW_SpellAiRateWeapon(const unsigned char damage[3][2],float strength_factor,float condition,float hit_chance,
                           float speed,int skill,float melee_mult);
/* suggestCombatRange: the distance (game units) from which the caster casts a spell of RANGES (AW_CastRanges bits):
 * fCombatDistance for a Touch spell, else 4 x fCombatDistance x max(2, fHandToHandReach) */
float AW_SpellAiCombatRange(int ranges,float combat_distance,float h2h_reach);
/* NPC-DRINK-POTIONS-74: ratePotion (OpenMW 0.53 spellpriority.cpp 132-139): a potion's N effects rated as rateEffects
 * does with no enemy (every effect aimed at an enemy, harmful or not Self, rates 0), each times fAIRangeMagicSpellMult on
 * Target, fAIMagicSpellMult otherwise (rateEffects 712-737, useSpellMult), summed; no chance (a potion always works).
 * prepareNextAction (aicombataction.cpp 178-189) takes the best potion over 0 before the magic items, the weapons and the
 * spells, which must rate above it. */
float AW_SpellAiRatePotion(const aw_spell_ai_t *c,const aw_spell_effect_t *e,const aw_mgef_t *m,int n);
/* NPC-USE-MAGIC-ITEMS-74: rateMagicItem (OpenMW 0.53 spellpriority.cpp 169-208) of an item whose enchantment is TYPE
 * (AENC: 0 cast once, 1 when strikes, 2 when used, 3 constant) with N effects: 0 when it has a Self effect and
 * SELF_ACTIVE (its spell still on the fighter), or a Touch or Target effect and ENEMY_LASTS (its spell on the enemy for
 * over 3 s more); a scroll (cast once) rates as rateEffects against the enemy; a When Used item only WORN (an NPC's
 * equipped item; a creature's any) and CHARGED (its charge covers one cast at the fighter's cost,
 * getEffectiveEnchantmentCastCost), rateEffects x 1.25; the other types 0. No chance (an item always casts).
 * prepareNextAction (aicombataction.cpp 190-198) weighs the items with the potions, before the weapons and spells. */
enum {AW_SPELL_AI_CAST_ONCE=0,AW_SPELL_AI_WHEN_STRIKES=1,AW_SPELL_AI_WHEN_USED=2,AW_SPELL_AI_CONSTANT=3};
float AW_SpellAiRateMagicItem(const aw_spell_ai_t *c,int type,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,
                              int self_active,int enemy_lasts,int worn,int charged);

/* ---- engine glue (aw_cast.c; the landing in aw_mwhost.c) ---- */
struct edict_s;
/* The effects of RANGE among N (E, records M) land on TARGET (NULL: the player); how many, -1 no actor record. */
int AW_MwscriptLand(struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source);
/* SPELL-ABSORPTION-NOT-IN-ENGINE-72: the same with COST, the magicka a Spell Absorption on the target gains from each
 * effect it absorbs (OpenMW absorbSpell: the spell's cost, an item's cast cost by its user's Enchant skill); -1 (what
 * AW_MwscriptLand passes): the cost of SOURCE's spell row, 0 for any other source */
int AW_MwscriptLandCost(struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source,
                        int cost);
/* MAGIC-ABSORB-CASTER-GAINS-NOTHING-72: the same, cast by CASTER (the player's edict, an actor's, an object's; NULL not
 * known): an Absorb that lands keeps its caster, who gains what the target loses (aw_effects.h AW_EffectsLandBy). */
int AW_MwscriptLandFrom(struct edict_s *caster,struct edict_s *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,
                        int range,int source,int cost);
/* The player's record (its stats from the character sheet when there is one) and its changes stored back. */
aw_actor_t *AW_MwscriptPlayerRecord(void);
void AW_MwscriptPlayerStore(aw_actor_t *a);
/* GODMODE-LAVA-DEATH-62: how many script or spell losses of the player's health god mode kept back (aw_mwhost.c) */
unsigned long AW_MwscriptGodHealthHeld(void);
/* An actor edict's record (made from its base when it has none yet; NULL for objects without one) and its ACTB row. */
aw_actor_t *AW_MwscriptActorOf(struct edict_s *e,int *row);
/* dbg cast start: the starting spells the class and the skills gave the character made in this session */
void AW_MwscriptStartSpellsReport(void);
/* aw_dialwin.c: the game's fEffectCostMult (0 when the build has no dialogue table) and a made spell's magicka cost by
 * the Spellmaking rule (-1 without the table) */
float AW_DialwinEffectCostMult(void);
int AW_DialwinMadeSpellCost(const aw_spell_effect_t *e,int count);
float AW_DialwinMadeItemCost(const aw_spell_effect_t *e,int count,int constant);
/* aw_magic.c: the look and sounds of a cast of effect MGEF on RANGE (FAIL: the failure's sound only); 0 when the
 * look is off (aw_magic_fx 0) or the effect has none */
int AW_MagicCastLook(int mgef,int range,int fail,float area);
/* POISON-HIT-VISUAL-69: the hit look of effect MGEF on ON (NULL: the player), the one it landed on by any route (a
 * spell, a trap, a potion, a strike, a script's Cast; aw_mwhost.c AW_MwscriptLand calls it for every effect that
 * lands): the effect record's own hit and sound, its shell held SECONDS for an effect that keeps its hit model for the
 * duration; nothing when the cast's own look already shows it or the looks are off. Its handle, 0 when nothing plays. */
int AW_MagicHitLook(struct edict_s *on,int mgef,float seconds);
/* ENCHANTING-61: the soul trap's look (the masters' VFX_Soul_Trap, OpenMW actors.cpp soulTrap) at ORIGIN, where a soul
 * was trapped (aw_soulgem.c AW_SoulGemTrap); no sound of its own. Its handle, 0 when nothing plays (the looks off, no
 * such look in the table, no slot free). */
int AW_MagicSoulTrapLook(const float origin[3]);
/* MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76: the area burst's look of effect MGEF with an area of FEET at AT, where a strike, a
 * round, a Touch or a landing at once reached (aw_cast.c): its area look scaled by the area and its area sound. Its
 * handle, 0 when nothing plays (the looks off, no area, no such look in the table, no slot free). */
int AW_MagicAreaLook(const float at[3],int mgef,float feet);
/* TELEKINESIS-EFFECT-73: the glow in effect MGEF's colour over the box MINS..MAXS (the running map's units) for SECONDS:
 * a door used through Telekinesis (OpenMW 0.53 mwclass/door.cpp 125-139: the effect's colour for 1 second). How many
 * particles started; 0 when the looks are off or the effect has no colour in the table. */
int AW_MagicGlow(const float mins[3],const float maxs[3],int mgef,float seconds);
/* CAST-EGG-SYNC-62: the look of a cast that plays the cast animation: started on the animation's frame by CASTER (0 the
 * player, else an actor's edict casting at the player), the hand glow, the cast sound and the shell with it; it waits
 * for AW_MagicCastLookRelease on the frame the spell leaves (OK 1), fails (0, the failure sound) or is dropped (-1).
 * Handle 0: no look (off, or no effect). */
int AW_MagicCastLookStart(int caster,int mgef,int range,float area);
void AW_MagicCastLookRelease(int handle,int ok);
int AW_CastCommand(void);      /* aw_magicfx's casting words (ready, spell, now, casting); 1 when handled */
void AW_CastFrame(void);       /* the server frame: the ready state, the cast key, the release */
int AW_CastReady(void);        /* 1 while the player's magic is readied */
float AW_CastChanceNow(void);  /* the selected spell's chance now, 0..100 */
/* STATS-GYM-73: the magicka the selected spell still lacks (0 or below: enough); AW_CAST_NO_SPELL without one */
#define AW_CAST_NO_SPELL (-100000.0f)
float AW_CastMagickaShort(void);
/* The selected spell: an ASPT row (KIND 0) or a made spell (KIND 1), INDEX; -1 none. */
int AW_CastSelected(int *kind);
void AW_CastSelect(int kind,int index);
/* SAVE-STATE-PARITY-73: the selected spell and the powers used, kept in the saved game as the engine's named facts
 * (aw_state.h aw_state_fact_get / aw_state_fact_set: the world change list's facts, saved and loaded with it), as
 * OpenMW 0.53 keeps them (components/esm3/spellstate.cpp save 96-109: SLCT the selected spell, USED and TIME each used
 * power and the game time of its use; apps/openmw/mwmechanics/spells.cpp canUsePower 200-205 and usePower 207-217: a
 * power is ready again 24 game hours after its last use). A spell or power by its record id (AW_LedgerNameHash), never
 * by its row in the table, so a rebuilt table keeps them; a made spell by its place among the made spells (saved in
 * that order, AWMD). An older save has none of these facts: no spell selected and no power used, as a new game.
 * Before, both lived in aw_cast.c only: a load kept the session's selection (a row of another character's list) and
 * every power was ready again; New Game reset neither. The rules, pure (aw_cast_rules.c, tests/test_cast_keep_native.py). */
#define AW_CAST_KEEP_POWERS 8              /* used powers kept at once; the oldest use gives way to a ninth */
#define AW_CAST_KEEP_FACTS (2+2*AW_CAST_KEEP_POWERS)
#define AW_CAST_KEEP_MADE_MAX 65535        /* a made spell's place at most (a damaged fact beyond it reads as none) */
enum {AW_CAST_KEEP_NONE=0,AW_CAST_KEEP_SPELL=1,AW_CAST_KEEP_MADE=2};
typedef struct {
    int kind;                              /* AW_CAST_KEEP_NONE, _SPELL (a spell or power of the table) or _MADE */
    uint32_t id;                           /* _SPELL: its record id's name hash (never 0); _MADE: its place; else 0 */
    uint32_t power[AW_CAST_KEEP_POWERS];   /* a used power's record id name hash; 0 an empty slot */
    float hours[AW_CAST_KEEP_POWERS];      /* the game hours (days x 24 + hour) of that power's last use */
} aw_cast_keep_t;
/* The named fact I (0 .. AW_CAST_KEEP_FACTS-1): "amiwind:castsel" (the kind), "amiwind:castselid" (the id), then per
 * slot S "amiwind:powerS" (the hash) and "amiwind:poweratS" (the hours' float bits); "" past them. */
const char *AW_CastKeepFactName(int i);
/* K into the facts' values V (0 for everything not kept: a fact of 0 is not made) */
void AW_CastKeepPack(const aw_cast_keep_t *k,int32_t v[AW_CAST_KEEP_FACTS]);
/* V into K: 1 something kept, 0 nothing (an older save), -1 damaged (a kind, an id, a time or a power twice that
 * cannot be: K is then all none, as an older save) */
int AW_CastKeepUnpack(const int32_t v[AW_CAST_KEEP_FACTS],aw_cast_keep_t *k);
/* 1 when the power POWER (its record id hash; 0: no power, ready) may be used at the game hours NOW: never used, or
 * its last use at least 24 game hours before NOW */
int AW_CastKeepPowerReady(const aw_cast_keep_t *k,uint32_t power,float now);
/* POWER used at NOW: its own slot, else an empty one, else the oldest use's */
void AW_CastKeepPowerUse(aw_cast_keep_t *k,uint32_t power,float now);
/* aw_save.c's load (aw_save_cast_loaded, set by aw_magic.c AW_MagicInit): the loaded game's selection and powers from
 * its facts; a spell the player no longer knows is not selected */
void AW_CastLoaded(void);
/* ExplodeSpell (v0.0.63, MWSCRIPT-GAPS-63; OpenMW miscextensions.cpp OpExplodeSpell, spellcasting.cpp inflict,
 * worldimp.cpp explodeSpell): the object casts the ASPT spell SPELL on itself, always succeeding; an object is no
 * actor, so its Self and Touch effects land only through their area: on every actor within each effect's area (feet)
 * of AT (map units), the player included. How many actors it reached; -1 when the spell has no effects here. */
int AW_CastExplode(const float at[3],int spell);
/* Cast SPELL TARGET of a script whose caster is not the player (v0.0.64, MWSCRIPT-GAPS-63; OpenMW 0.53
 * miscextensions.cpp OpCast, spellcasting.cpp CastSpell::cast, always succeeding): the ASPT spell's Self effects on
 * CASTER when it is an actor (the player's edict included), its Touch and Target effects on TARGET (NULL: the player),
 * at once. How many ranges landed; -1 when the spell has no effects here. */
int AW_CastOn(struct edict_s *caster,struct edict_s *target,int spell);
/* MWSCRIPT-CAST-PARTIAL-68 (v0.0.70; OpenMW 0.53 miscextensions.cpp OpCast 1287-1305, aicast.cpp 37-95,
 * spellcasting.cpp CastSpell::cast): a script's Cast of the ASPT SPELL by CASTER on TARGET (NULL: the player), always
 * succeeding. An actor casts it as its own cast goes (AiCast, scripted: no walk to the target): its Self effects on
 * itself, its Touch ones on the target within reach, its Target ones as a bolt to the target; cast on itself, its Self
 * ones only (aicast.cpp 41-45). An object (a shrine, a trapped door) is no actor: nothing of Self lands, the Touch
 * effects land on the target and the Target ones fly as a bolt from the object to the target (OpCast's hit position
 * is the target's). No object (CASTER NULL): as AW_CastOn. The player as the caster selects the spell instead (the
 * host). How many ranges went out; -1 when the spell has no effects here. */
int AW_CastScripted(struct edict_s *caster,struct edict_s *target,int spell);
/* MWSCRIPT-CAST-PARTIAL-68: ExplodeSpell by the object E at AT (OpenMW 0.53 OpExplodeSpell 1344-1347: the object casts
 * at itself): AW_CastExplode's area effects, and the spell's Target effects as a bolt along E's facing (E NULL: none).
 * As AW_CastExplode. */
int AW_CastExplodeFrom(struct edict_s *e,const float at[3],int spell);
/* the scripts' casts by an actor or an object, and the bolts they sent (dbg cast resist prints them) */
void AW_CastScriptedCounts(unsigned long out[2]);
/* NPC-NO-SPELLCASTING-65: CASTER (an actor's edict) casts the ASPT spell ROW at TARGET (NULL: the player) as the
 * player's casts go: its Self effects on itself, its Touch effects on the target when it is within REACH (map units)
 * at the release, its Target effects as a bolt from its eye that lands on the target when it reaches it (the world
 * stops it first). Called on the spellcast group's release. How many ranges went out; -1 when the spell has no
 * effects here. */
int AW_CastActorRelease(struct edict_s *caster,struct edict_s *target,int row,float reach);
unsigned long AW_CastActorCasts(void);   /* how many actor casts went out this session (dbg combat) */
#endif
