/* SPDX-License-Identifier: GPL-2.0-or-later
 * The gym kits' rules (DBG-GYM-KITS-73; docs/STATS_GYM.md "Kits"), pure: the kits file read into a table, the search
 * over the kits, which catalogue rows a kit takes and the armour set a class kit gives. The kits themselves (by training
 * type: their names, what they hold, the skill each serves, where its items come from) are the builder's file
 * id1/gym-kits.txt (config/gym-kits.txt, checked by tools/gym_kits.py as this file reads it), which aw_gym.c reads when
 * a kit command runs and frees when it ends, as it reads the item catalogue and the builder's weapon kit file
 * (inventory/weapon-kit.txt); nothing of the kits is resident (the maintainer, 12 December 2026: tables used rarely
 * are read from the disk when needed). Host tested by tests/aga_gym_kits_test.c. Included by .c files only (the CHIM
 * world stage keys read the header tree that quakedef.h includes). */
#ifndef AW_GYM_KITS_H
#define AW_GYM_KITS_H
#include "aw_inventory.h"

/* where a kit's items come from: the catalogue's tools (one of every kind and quality), the catalogue's armour (the set
 * of one class), the builder's weapon kit (its rows of the kit's skill, or its shields), or nothing (the player's own
 * gear taken off: a strip kit); the file's words tools, set, weapons, strip */
enum {AW_GK_TOOLS,AW_GK_SET,AW_GK_WEAPONS,AW_GK_STRIP};
/* what a strip kit takes off: every armour piece (a shield in the left hand too; clothes stay on), or the right hand;
 * the file's words armour, hand (a set kit's class: light, medium, heavy, 0 to 2) */
enum {AW_GK_STRIP_ARMOUR,AW_GK_STRIP_HAND};
typedef struct {
    const char *name,*group,*holds,*words;   /* the console word, the training type, what it holds, more search words */
    int skill;                               /* the skill it serves (the original's index, aw_combat.h AW_SK_*) */
    int source,arg;                          /* AW_GK_*; the armour class (0 light, 1 medium, 2 heavy) or AW_GK_STRIP_* */
} aw_gym_kit_t;

/* THE KITS FILE (AWGK1): the first line AWGK1; then one kit a line, "name|training type|skill|source|class or
 * strip|what it holds|more search words", in the order they are listed; empty lines and lines starting with # skipped;
 * a line end may be \r\n. A kit's name: 1 to AW_GYM_KIT_NAME of a-z and 0-9, no two the same; its training type 1 to
 * AW_GYM_KIT_GROUP characters; its skill 0 to 26 (one or two digits); its source tools, set, weapons or strip; the next
 * field light, medium or heavy for a set, armour or hand for a strip, - for the others; what it holds at least one
 * character; its search words any. Every line printable ASCII (32 to 126) and at most AW_GYM_KITS_LINE characters; 1 to
 * AW_GYM_KITS_MAX kits; the file at most AW_GYM_KITS_BYTES. Anything else refuses the whole file. */
#define AW_GYM_KITS_FILE "gym-kits.txt"
#define AW_GYM_KITS_MAGIC "AWGK1"
#define AW_GYM_KITS_BYTES 8192
#define AW_GYM_KITS_LINE 255
#define AW_GYM_KITS_MAX 32
#define AW_GYM_KIT_NAME 15
#define AW_GYM_KIT_GROUP 31
typedef struct {int n;aw_gym_kit_t kit[AW_GYM_KITS_MAX];} aw_gym_kits_t;
/* the kits of TEXT (SIZE bytes of the file and one byte more after them, which the reading may overwrite; the text is
 * changed in place: the kits' fields point into it, each ended there) into KITS: how many, or -1 when the file is
 * refused (KITS->n 0; BAD_LINE, when not NULL: the line refused, 1 the first, 0 for the file as a whole: its size, or no
 * kit in it) */
int AW_GymKitsParse(char *text,long size,aw_gym_kits_t *kits,int *bad_line);

/* the kit named NAME (any case) in KITS, -1 none */
int AW_GymKitFind(const aw_gym_kits_t *kits,const char *name);
/* 1 when WORD (any case; NULL or empty: every kit) is part of the kit's name, its training type, what it holds, its
 * search words or SKILL_NAME (the name of the skill it serves, the game's; NULL: not asked) */
int AW_GymKitMatch(const aw_gym_kits_t *kits,int kit,const char *word,const char *skill_name);
/* the kit a word means: its name exactly, else the one kit whose name holds WORD, else the one kit WORD matches
 * (SKILL_NAMES: the game's 27 skill names, or NULL); -1 none, -2 more than one (MATCHES: how many matched, when not
 * NULL) */
int AW_GymKitResolve(const aw_gym_kits_t *kits,const char *word,const char *const *skill_names,int *matches);

/* a plain catalogue row: no enchantment, no script, worn by the game's equip rule (both equip flags), no "aw_" id */
int AW_GymKitPlain(const aw_inventory_item_t *it);
/* a tools kit's key for IT (security: the lockpick or probe kind, AW_TOOL_PICK or AW_TOOL_PROBE; armorer: AW_TOOL_REPAIR;
 * alchemy: 10 + the apparatus type, 0 mortar and pestle .. 3 retort), -1 when the kit (a row of the kits file, or one
 * made for the purpose: the security workouts' tools) does not take it; and its quality */
int AW_GymKitTool(const aw_gym_kit_t *kit,const aw_inventory_item_t *it);
float AW_GymKitToolQuality(const aw_inventory_item_t *it);
/* 1 when the weapon kit's row IT (the catalogue's row of its id) belongs to the kit: a weapon of the kit's skill
 * (marksman: bows, crossbows, thrown weapons, arrows and bolts), or a shield for block */
int AW_GymKitWeapon(const aw_gym_kit_t *kit,const aw_inventory_item_t *it);
/* the ammunition a held weapon shoots (the catalogue's weapon = the original's type + 1): bow 10 -> arrows 13,
 * crossbow 11 -> bolts 14; 0 for any other */
int AW_GymKitAmmo(int weapon);

/* THE ARMOUR SET of a class (a piece for every armour slot of one set): the catalogue's plain armour of that class (its
 * class by weight, OpenMW 0.53 mwclass/armor.cpp getEquipmentSkill 114-184, the catalogue's shield_class), grouped into
 * sets by the first word of the name that is not Left, Right, L or R ("Netch Leather Left Pauldron": netch); in each
 * set the cheapest piece for each of the nine slots (helmet, cuirass, left and right pauldron, greaves, boots, left and
 * right hand: gauntlet or bracer, shield), the id breaking a tie. The set given: the one that covers most slots, then
 * the lowest value of its pieces together, then its word. */
#define AW_GYM_SET_SLOTS 9
#define AW_GYM_SETS 48
#define AW_GYM_SET_KEY 24
typedef struct {
    char key[AW_GYM_SET_KEY];
    int covered;
    struct {char id[64];int value;} piece[AW_GYM_SET_SLOTS];
} aw_gym_set_t;
typedef struct {int n,dropped;aw_gym_set_t set[AW_GYM_SETS];} aw_gym_sets_t;
/* the set slot (0..8, in the order above) of an armour type (the original's ARMO type 0..10), -1 none */
int AW_GymKitSetSlot(int type);
/* the set's word of an item NAME into OUT (lower case); 0 when the name has none or it does not fit */
int AW_GymKitSetKey(const char *name,char *out,int size);
/* IT counted for the class kit of CLASS (0..2): 1 taken, 0 not (not plain armour of that class, no slot, no word, no
 * room: SETS->dropped counts a set past AW_GYM_SETS) */
int AW_GymKitSetAdd(aw_gym_sets_t *sets,const aw_inventory_item_t *it,int armour_class);
/* the set given (an index into SETS), -1 none; TOTAL: its pieces' value together, when not NULL */
int AW_GymKitSetBest(const aw_gym_sets_t *sets,long *total);
#endif
