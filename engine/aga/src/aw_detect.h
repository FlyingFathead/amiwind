/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_DETECT_H
#define AW_DETECT_H
/* NIGHT-EYE-DETECT-NO-EFFECT-71 (v0.0.72): Detect Animal, Detect Key and Detect Enchantment on the player mark what they
 * detect on the map, as the original does (OpenMW 0.53 mwworld/worldimp.cpp listDetectedReferences 3445-3467 and its
 * visitor 3354-3443, mwgui/mapwindow.cpp addDetectionMarkers 547-582 and 723-725, the list made again every 0.25 s
 * 592-598; read, not copied):
 * - the range is the summed magnitude of the player's active effect of that kind, in feet, times 22 units (the
 *   original rounds the 21.33 units of a foot up: worldimp.cpp feetToGameUnits 3469-3474); none at magnitude 0;
 * - anything marked is nearer than the range (in three dimensions, from the player) and enabled (a placed item the
 *   player took is no longer in the world);
 * - Detect Animal: an actor alive; a creature, or, while the player is a werewolf, a person instead; alive as the
 *   original's isDead() reads it (worldimp.cpp 3434-3435: health below 1 is dead): not a fight's body, a body laid or
 *   placed dead, or a record marked dead (aw_detect.c; DETECT-ANIMAL-DEAD-STILL-MARKED-72);
 * - Detect Key: a key (OpenMW mwclass/misc.cpp isKey: a misc item whose record has the key flag, MCDT flags & 1, which
 *   the game's loader also sets on every misc item a placed lock names as its key, mwworld/esmstore.cpp 599-605);
 *   Detect Enchantment: an item with an enchantment (getEnchantment: a weapon, armour, clothing or book that names
 *   one; an item the player enchanted). A placed item by its own record; a container, a person or a creature, alive or
 *   dead, by what it holds now (worldimp.cpp 3371-3413: its contents, then itself); the kinds' marks drawn in the
 *   original's order: creatures, keys, enchantments (mapwindow.cpp 723-725), each its own colour;
 * - the marks are drawn above the map's fog, at the thing's place when the list was made.
 * Pure: the rules (AW_DetectCreature, AW_DetectItem) take the facts; the engine's part (aw_detect.c, not in the fixtures
 * that define AW_DETECT_RULES_ONLY) gathers the loaded actors and, through aw_inventory.c AW_InventoryDetect, the placed
 * items, containers and dropped items, and hands the marks to the map (aw_worldui.c). */
#define AW_EFFECT_DETECT_ANIMAL 64
#define AW_EFFECT_DETECT_ENCHANTMENT 65
#define AW_EFFECT_DETECT_KEY 66
#define AW_DETECT_UNITS_PER_FOOT 22.0f   /* ceil(64 x 1/3 units a foot) */
/* the kinds of marks, in the order the original adds them to the map */
enum {AW_DETECT_ANIMAL,AW_DETECT_KEY,AW_DETECT_ENCHANTMENT,AW_DETECT_KINDS};
/* what an item, or a container or an actor by what it holds, has for the two item kinds */
#define AW_DETECT_HAS_ENCHANTMENT 1
#define AW_DETECT_HAS_KEY 2
typedef struct {
    float position[3];        /* original units */
    unsigned char creature;   /* 1 a creature, 0 a person */
    unsigned char dead,disabled;
} aw_detect_actor_t;
/* the range of MAGNITUDE feet in original units (0 for none) */
float AW_DetectRange(float magnitude);
/* 1 when A is marked for a player at AT (original units) whose Detect Animal sums to MAGNITUDE feet; WEREWOLF 1 while
 * the player is a werewolf (people marked, not creatures) */
int AW_DetectCreature(const float at[3],float magnitude,int werewolf,const aw_detect_actor_t *a);
/* 1 when a thing at POSITION (original units; DISABLED 1 when it is not in the world) whose bits are HAS (an item's
 * own, a container's or an actor's of what it holds) is marked for a player at AT whose effect of the kind that asks
 * WANT (AW_DETECT_HAS_KEY for Detect Key, AW_DETECT_HAS_ENCHANTMENT for Detect Enchantment) sums to MAGNITUDE feet */
int AW_DetectItem(const float at[3],float magnitude,const float position[3],int disabled,int has,int want);
/* 1 when a loaded person or creature is a creature: by its live record's kind when it has one (RECORD 1 a creature, 0 a
 * person, -1 no record; the record's kind is its base's, aw_actorstate.c), else by its ambient slot (SLOT the same
 * values, aw_scene.c aw_actor_creature), else by its model (MODEL: a creature of the creature library is progs/c_*,
 * tools/creature_library.py). Never by the entity's class: the builder writes every placed person and creature as
 * aw_npc (tools/creature_library.py, tools/npc_library.py, tools/prepare_area.py), so a class test marked none (the
 * session of 8 December 2026: 71 looked at, 0 marked, two scribs beside the player). */
int AW_DetectKindCreature(int record,int slot,const char *model);
#ifndef AW_DETECT_RULES_ONLY
/* the engine: the marks for the player now, up to MAX positions in engine units with each one's kind (AW_DETECT_*;
 * KIND may be NULL) for the map (aw_worldui.c draws them): Detect Animal's first, then Detect Key's, then Detect
 * Enchantment's. The player's magnitudes, the loaded actors, the werewolf form read here. The two item kinds' list is
 * made again only when the world moved (the server's time, the map, the player's place or a magnitude changed): the
 * map window holds the game still, and a list over every container and every actor's inventory each 0.25 s would read
 * the same things again. */
int AW_DetectMarks(float (*out)[3],unsigned char *kind,int max);
/* the lists made, and the last list's people and creatures looked at, the creatures among them and the marked ones */
void AW_DetectCounts(unsigned long out[4]);
/* the two item kinds: [0] lists made, [1] lists kept while the world stood still, [2] placed items, [3] containers,
 * [4] people and creatures, [5] dropped items looked at in the last list, [6] its keys, [7] its enchanted things marked,
 * [8] placed items whose record it could not read yet, [9] people and creatures without a live record (not looked in),
 * [10] marks past the list's room */
#define AW_DETECT_ITEM_COUNTS 11
void AW_DetectItemCounts(unsigned long out[AW_DETECT_ITEM_COUNTS]);
/* "dbg cast spell list": those numbers and the last lists' first AW_DETECT_REPORTED marks of each kind, each by its
 * reference and its place in engine units (the HUD's local XYZ) */
#define AW_DETECT_REPORTED 8
void AW_DetectReport(void);
#endif
#endif
