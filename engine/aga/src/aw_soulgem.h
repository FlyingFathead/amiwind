/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_soulgem.h: soul gems (ENCHANTING-61; docs/GAME_FORMULAS.md "Enchanting, alchemy, repair and soul gems"): the soul a
 * creature leaves in its trapper's gem when it dies under Soultrap, and what a filled gem shows. The rules are the
 * original's as OpenMW 0.53 reads them (mwmechanics/actors.cpp soulTrap 166-230, called at the death 1831-1833;
 * spelleffects.cpp 621-629, the invalid target; mwclass/misc.cpp getValue 75-107 and isSoulGem; mwgui/tooltips.cpp
 * getSoulString), read, not copied; the lines, settings and sounds are the game's own (id1/enchant/settings.txt, written
 * by tools/prepare_enchant.py from the masters).
 *
 * A filled gem is one copy of a soul gem item in the inventory plus one entry of the filled-gem list (aw_actorstate.h
 * AW_Gem*: the gem's item id and the soul's creature row, saved as AWSG): the empty copies of an item are its count less
 * its entries. */
#ifndef AW_SOULGEM_H
#define AW_SOULGEM_H
#include "aw_actorstate.h"

/* ---- the rules (aw_soulgem_rules.c: pure, no engine) ---- */
/* The game settings read: fSoulgemMult (a gem's capacity is its value times it), fFatigueBase and fFatigueMult (the
 * fatigue term of the recharge and the self-enchant). Defaults: the masters' values (3, 1.25, 0.5). */
typedef struct {float soulgem_mult,fatigue_base,fatigue_mult;} aw_soulgem_settings_t;
void AW_SoulGemDefaults(aw_soulgem_settings_t *s);
/* NAME's value set (one of the names above, any case): 1, else 0 (unknown name, or a value that is no number). */
int AW_SoulGemSetting(aw_soulgem_settings_t *s,const char *name,float value);
/* 1 when ID is a soul gem: its id starts with "misc_soulgem", any case (OpenMW mwclass/misc.cpp isSoulGem). */
int AW_SoulGemIs(const char *id);
/* One kind of soul gem carried: its value (the item record's) and its empty copies. */
typedef struct {int value,empty;} aw_soulgem_slot_t;
/* The gem a soul of SOUL goes into: the kind with an empty copy whose capacity (value x MULT) holds it (at least SOUL)
 * and is the smallest such; among equal capacities the first (OpenMW actors.cpp 187-204: a strictly smaller capacity
 * replaces the one found). Its index in GEMS, -1 when none holds it or SOUL is not above 0. */
int AW_SoulGemPick(const aw_soulgem_slot_t *gems,int n,int soul,float mult);
/* A filled gem's value: the gem's value times the soul (OpenMW misc.cpp getValue, the classic rule; the "rebalance"
 * setting is off by default), held at 2,147,483,647; the gem's own value when SOUL is not above 0. */
long AW_SoulGemValue(int value,int soul);
/* The fatigue term (OpenMW CreatureStats::getFatigueTerm: fFatigueBase - fFatigueMult x (1 - current / maximum), the
 * maximum 0: 1 - ... with the share 1). */
float AW_SoulGemFatigueTerm(const aw_soulgem_settings_t *s,float current,float maximum);
/* A recharge's chance (OpenMW mwmechanics/recharge.cpp rechargeItem): (Enchant + the Intelligence term + the Luck term)
 * x the fatigue term; the Intelligence term 0.2 x Intelligence held to 1..20, the Luck term 0.1 x Luck, 1 when it is
 * below 1 or above 10 (the original's rule as written). Every number the player's modified one. */
float AW_SoulGemRechargeChance(float enchant,float intelligence,float luck,float fatigue_term);
/* The charge after a recharge with ROLL (0..99) against CHANCE: -1 when the roll is not below the chance (it fails);
 * else CHARGE + SOUL x (ROLL / CHANCE), held at MAXIMUM. */
float AW_SoulGemRecharged(float charge,float maximum,int soul,int roll,float chance);
/* A self-enchant's roll (OpenMW mwmechanics/enchanting.cpp Enchanting::create: it fails when the chance is not above
 * the roll 0..99): 1 when ROLL is below CHANCE. */
int AW_SoulGemSelfSucceeds(int chance,int roll);

/* ---- the engine glue (aw_soulgem.c) ---- */
/* The hooks and the settings file's first read (aw_mwhost.c at its start). */
void AW_SoulGemSetup(void);
/* A Soultrap lands on TARGET (NULL: the player), cast by the player when BY_PLAYER: 1 when it is invalid there and does
 * not land (OpenMW spelleffects.cpp 621-629: a person, the player too, or a creature whose soul is 0), the player's
 * caster told sMagicInvalidTarget; 0 when it lands. */
int AW_SoulGemTrapInvalid(const aw_actor_t *target,int by_player);
/* A creature A died (aw_actorstate.c AW_ActorKill through aw_mwhost.c actor_killed, whatever killed it): when an active
 * Soultrap the player cast is on it (aw_effects.h AW_EffectsTrapCasters) and its soul is above 0, the player's smallest
 * empty soul gem that holds it takes it (AW_SoulGemPick, an entry on the filled-gem list), the player is told
 * sSoultrapSuccess and "conjuration hit" plays at ORIGIN (NULL: at the player). One gem, the first caster's that has
 * room (OpenMW returns after the first; the original filled one per effect). A caster that is not the player fills
 * nothing here (counted). 1 a gem filled, 0 none. */
int AW_SoulGemTrap(const aw_actor_t *a,const float *origin);
/* the counts for the debug readout: traps done, deaths under a Soultrap with no gem that held the soul, invalid
 * targets refused, Soultraps of a caster other than the player that filled nothing */
void AW_SoulGemCounts(unsigned long out[4]);
/* The creature's name of the soul of ROW (its record's name, else its record id) into OUT; 1 when one was found. */
int AW_SoulGemSoulName(int row,char *out,int size);
/* A filled gem used (the inventory's Use, the console's aw_inventory use / soulgem) asks what to do with its soul in a
 * box with two buttons (OpenMW mwgui/soulgemdialog.cpp); every frame of play (aw_mwhost.c AW_MwscriptTick) this takes
 * the answer once the box has closed: "Recharge" opens the recharge list of that gem and soul, "Make an Enchanted Item"
 * the enchant page with the player as the enchanter (aw_dial.h AW_DialEnchantSelfOpen). Nothing per frame while no such
 * box was shown. */
void AW_SoulGemTick(void);
/* For the self-enchant page (aw_dialwin.c): the game's sounds (the SOUN records "conjuration hit", "Enchant Success",
 * "Enchant Fail", "Menu Click"), its words (sCreate, sNotifyMessage34, sEnchantmentMenu12), the entry of a filled gem of
 * GEM with the soul of CREATURE (-1 any; -1 none), a filled gem's entry spent (its copy gone, Azura's Star kept, emptied:
 * OpenMW Enchanting::create and rechargeItem) and the player's Enchant, Intelligence and Luck. */
enum {AW_SOULGEM_SOUND_SOUL_TRAP,AW_SOULGEM_SOUND_SUCCESS,AW_SOULGEM_SOUND_FAIL,AW_SOULGEM_SOUND_CLICK,AW_SOULGEM_SOUNDS};
void AW_SoulGemPlay(int sound);
/* ENCHANT-WINDOW-73, the Enchanting window's: sSoulGemsWithSouls, sNotifyMessage28 (an eighth effect), sOnetypeEffectMessage
 * (the same effect twice), sEnchantItems, sMagicEffects, sCancel, sOK, sDelete */
enum {AW_SOULGEM_WORD_CREATE,AW_SOULGEM_WORD_FAILED,AW_SOULGEM_WORD_DONE,AW_SOULGEM_WORD_WITH_SOULS,
      AW_SOULGEM_WORD_TOO_MANY,AW_SOULGEM_WORD_ONE_TYPE,AW_SOULGEM_WORD_SELECT_ITEM,AW_SOULGEM_WORD_MAGIC_EFFECTS,
      AW_SOULGEM_WORD_CANCEL,AW_SOULGEM_WORD_OK,AW_SOULGEM_WORD_DELETE,AW_SOULGEM_WORDS};
const char *AW_SoulGemWord(int word);
int AW_SoulGemEntry(const char *gem,int creature);
void AW_SoulGemSpend(int entry);
void AW_SoulGemPlayerStats(float *enchant,float *intelligence,float *luck);
#endif
