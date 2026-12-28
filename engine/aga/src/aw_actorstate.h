/* SPDX-License-Identifier: GPL-2.0-or-later
 * The actor record: one per NPC and creature the game touches, owned by the engine from load (docs/ACTOR_STATE.md).
 *
 * The base of every actor is a row of the actor table the builder writes into id1/mwscript.awm (tools/mwscript/
 * actors.py: ACTB, AINV, AITM, ASPT, ASPL, OACT); the rows stay on disk and are read through the host's read
 * function when an actor is first needed. What play changes lives in a live record per placed reference (a pool of
 * blocks that grows only while every record in it is changed, below), saved with the game (the dead counts in the
 * actor block, the changed records in the world change list: AW_ActorStateExportCounts/Records) and found again by
 * the reference. Combat, behaviour and the scripts all read and write the same record through these calls; the scripts'
 * semantics are OpenMW's (apps/openmw/mwscript/statsextensions.cpp, aiextensions.cpp, containerextensions.cpp),
 * written independently.
 *
 * Pure C, no engine headers (native tests: tests/test_actorstate.py). */
#ifndef AW_ACTORSTATE_H
#define AW_ACTORSTATE_H
#include <stdint.h>

#define AW_ACTOR_NONE 0xFFFF
/* ACTOR-STATE-POOL-LIMITS-54 (CELL-CHANGES-59 slice 6): the live records come in blocks of AW_ACTOR_POOL; an unchanged
 * record gives its place to a new one, a changed one is never dropped: when every record is changed a new block is
 * taken, up to AW_ACTOR_POOL_MAX records (the game's actor table has 3,437 bases; it places 2,673 NPCs). The change
 * lists of one actor grow on demand up to AW_ACTOR_ITEMS / AW_ACTOR_SPELLS (were 12 and 8). */
#define AW_ACTOR_POOL 128          /* live records per block */
#define AW_ACTOR_POOL_MAX 8192     /* live records at most */
#define AW_ACTOR_ITEMS 255         /* inventory changes kept per actor (item, count change) */
#define AW_ACTOR_SPELLS 255        /* spell changes kept per actor (spell, added or removed) */
#define AW_ACTOR_PLAYER_REF 0xFFFFFFFFu   /* the player's own record (its sheet: aw_character, by the host) */

/* Stats (the STAT of the calls below and of the scripts' ACTOR opcode). */
enum {
    AWA_ATTRIBUTE=0,               /* + 0..7: Strength .. Luck (the original's order) */
    AWA_SKILL=8,                   /* + 0..26: Block .. Hand-to-hand */
    AWA_HEALTH=35,AWA_MAGICKA=36,AWA_FATIGUE=37,  /* dynamic: current (get), base and current (set, mod) */
    AWA_LEVEL=38,
    AWA_HELLO=39,AWA_FIGHT=40,AWA_FLEE=41,AWA_ALARM=42,  /* the behaviour ratings (AIDT) */
    AWA_DISPOSITION=43,            /* base disposition (NPCs; get: as stored, see docs) */
    AWA_ONDEATH=44,                /* get: 1 once after the actor died (OnDeath), then 0 */
    AWA_DEAD=45,                   /* get: 1 while dead */
    AWA_STATS=46
};
/* Verbs (the scripts' ACTOR opcode). */
enum {AWV_GET=0,AWV_SET=1,AWV_MOD=2,AWV_MODCURRENT=3,AWV_RATIO=4};

/* Record flags (the actor table's ACTB flags). */
#define AWR_FEMALE 1
#define AWR_ESSENTIAL 2
#define AWR_RESPAWN 4
#define AWR_AUTOCALC 8
#define AWR_WALKS 16
#define AWR_SWIMS 32
#define AWR_FLIES 64
#define AWR_BIPEDAL 128
/* A creature record (KIND 1) that can move by no means (OpenMW 0.51 creature.cpp canWalk/canSwim/canFly/isBipedal all
 * false): it stays where it stands (HEART-OF-LORKHAN-FOLLOWS-DAGOTH-65) */
#define AW_ActorBaseStationary(kind,flags) ((kind)==1 && !((flags)&(AWR_WALKS|AWR_SWIMS|AWR_FLIES|AWR_BIPEDAL)))
/* Live flags. */
#define AWL_USED 1
#define AWL_CHANGED 2              /* differs from its base: kept and saved */
#define AWL_DEAD 4
#define AWL_DIED 8                 /* died and OnDeath has not read it yet */
/* a fight order (MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68): a StartCombat of a script or a conversation, a crime's attack
 * or an ally's join told this actor to fight fight_ref. It stays until StopCombat, a paid fine, the actor's death, its
 * target's death or a Resurrect of the actor (OpenMW 0.51: the AiCombat package stacked on the actor), whether or not
 * a fight slot holds the actor now: the script host takes a waiting order up (aw_mwhost.c fight_orders) */
#define AWL_COMBAT 16
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70; aw_spellstore.h AW_SpellStoreSpawn): the always-active spells of the
 * record's own list in the game data (its NPCS, and an NPC's race's) act on it: set when the record was made with them
 * applied, so a RemoveSpell or a cure of one of them undoes it and an AddSpell of one back applies it again. Saved with
 * the record; a record saved before it (or made without the host's hook) has its base list's spells unapplied, and
 * nothing is undone for it. */
#define AWL_BASE_SPELLS 32
/* CORPSE-WEAPON-GONE-AFTER-FIGHT-69 (v0.0.72): the actor died in a fight with its held set (its weapon, its shield) in
 * its hands. Its body keeps what it held there, after its fight slot goes and when its place is loaded again, until
 * the items are taken (OpenMW 0.51 mwmechanics/weapontype.cpp getActiveWeapon: a weapon is shown only while the draw
 * state is Weapon, and character.cpp 922-943 shows it again for an actor that is set up dead; read, not copied). Saved
 * with the record; a record saved before it has the bit clear (its body holds nothing, as before). */
#define AWL_DIED_ARMED 64
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): the record wears another set than its base list's worn entries (its worn
 * record, AW_ActorWornSlots). Not saved as a flag: a saved record carries the worn record itself (AWAR version 3). */
#define AWL_WORN 128
/* Inventory entry flags (AINV). */
#define AWI_INV_EQUIPPED 1
#define AWI_INV_LEVELLED 2
#define AWI_INV_RESTOCKS 4
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): AWI_INV_EQUIPPED marks what the actor starts wearing and holding (a person's:
 * the original's autoEquip of its list, the slot in the entry's last byte); AWI_INV_SHEET the pieces its fight sheet
 * was made with (tools/prepare_combat.py equipment), drawn held. A table before it marks one set with AWI_INV_EQUIPPED
 * (tools/mwscript/actors.py INV_SHEET). */
#define AWI_INV_SHEET 8
/* Item kinds (AITM). */
enum {AWK_UNKNOWN,AWK_WEAPON,AWK_ARMOR,AWK_CLOTHING,AWK_OTHER,AWK_LEVELLED};

/* One row of the actor table, decoded (aw_actorstate_base). */
typedef struct {
    uint16_t id,race,clas,faction;       /* string indexes of the file's STRS (AW_ACTOR_NONE: none) */
    unsigned char kind,flags;            /* kind 0 NPC, 1 creature; AWR_* */
    short level,rank;
    unsigned short attributes[8];
    unsigned char skills[27];
    unsigned short hello;                /* 0..65535, the record's AIDT (ACTOR-HELLO-CLAMPED-61; a byte, cut at 255, in a
                                          * table before v0.0.76) */
    unsigned char fight,flee,alarm,disposition,reputation;
    unsigned short health,magicka,fatigue;
    uint32_t gold;
    uint16_t inv_first,inv_count,spell_first,spell_count;
    unsigned char weapon,type;           /* weapon: its inventory entry (0xFF none); creature type */
    unsigned short attack[6],soul;       /* creatures: chop/slash/thrust min,max; soul value */
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.72): 1 when the actor has an inventory store (OpenMW hasInventoryStore): an
     * NPC, or a creature whose record has the weapon and shield flag (bit 7 of the row's creature type byte; 0 in a
     * table written before it) */
    unsigned char holds;
    /* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): 1 for a person of a beast race (bit 6 of its row's type byte; 0 in a table
     * written before it), which wears nothing with a head or a foot part */
    unsigned char beast;
    /* (v0.0.74) 1 for a person whose start set puts other armour on than its fight sheet's pieces (bit 5 of its row's
     * type byte, tools/mwscript/actors.py ACTOR_SHEET_APART): a fight weighs the change from its start */
    unsigned char sheet_apart;
} aw_actor_base_t;
/* A shared item (AITM). */
typedef struct {
    uint16_t id;unsigned char kind,type;unsigned short health,rating;unsigned char damage[6];unsigned short flags;
    float weight,speed,reach;
    uint16_t enchant;                    /* its enchantment's AENC row (AW_ActorEnchant), AW_ACTOR_NONE none (v0.0.61) */
} aw_item_t;

/* The live record. Attributes and skills: modified = base + mod (mod: fortify minus damage, OpenMW's modStat). */
typedef struct {
    uint32_t reference;                  /* the placed reference; AW_ACTOR_PLAYER_REF the player */
    uint16_t base,flags;                 /* the ACTB row; AWL_* */
    short level;
    short attr_base[8],attr_mod[8];
    short skill_base[27],skill_mod[27];
    float dyn_base[3],dyn_cur[3];        /* health, magicka, fatigue */
    /* ACTOR-HELLO-CLAMPED-61 (v0.0.76): Hello whole, 0..65535, as the record's AIDT holds it (OpenMW 0.53 esm3
     * aipackage.hpp mHello; the game data reaches 300); before it all four were bytes and Hello was cut at 255 */
    unsigned short hello;
    unsigned char fight,flee,alarm;      /* the other behaviour ratings, bytes as the record's AIDT */
    short disposition;
    unsigned char kind,record_flags;
    unsigned char nitems,nspells,items_capacity,spells_capacity;
    uint32_t fight_ref;                  /* AWL_COMBAT: whom to fight (AW_ACTOR_PLAYER_REF the player); else 0 */
    struct aw_actor_item_s {uint16_t item;int16_t change;} *items;      /* grown on demand (NULL: none) */
    struct aw_actor_spell_s {uint16_t spell;int16_t change;} *spells;   /* change: +1 added, -1 removed */
} aw_actor_t;

/* The host: READ the bytes at OFFSET of id1/mwscript.awm (0 on success). */
typedef struct {
    int (*read)(void *context,uint32_t offset,void *out,uint32_t bytes);
    void *context;
} aw_actorstate_io_t;

typedef struct {
    unsigned long reads,finds,created,evicted,full,changed;
} aw_actorstate_stats_t;

/* Open the actor table: HEAD the file's first bytes (header and directory, at least 16 + 16 * sections); the pool
 * is cleared. 1 ready, 0 no actor table in this file. */
int AW_ActorStateOpen(const unsigned char *head,uint32_t head_bytes,const aw_actorstate_io_t *io);
void AW_ActorStateClose(void);
int AW_ActorStateReady(void);
int AW_ActorCount(void);
/* The ACTB row of an actor id (folded; binary search on disk), AW_ACTOR_NONE if none. */
int AW_ActorFind(const char *id);
void AW_ActorFindForget(void);   /* the kept finds go (ARRIVAL-LONG-FRAME-DEV6-59; the table closes) */
/* The ACTB row the scripts' object OBJECT names (the resident OACT table), AW_ACTOR_NONE if none. */
int AW_ActorOfObject(int object,const uint16_t *oact,int count);
int AW_ActorBase(int row,aw_actor_base_t *out);
int AW_ActorItem(int item,aw_item_t *out);
/* The live record of a placed REFERENCE whose base is ROW; CREATE 1 makes it from the base when it does not exist
 * (an unchanged record may be dropped for a new one when the pool is full; a changed one never). */
aw_actor_t *AW_ActorGet(uint32_t reference,int row,int create);
/* The player's record (base: the "player" row); the host fills it from its character sheet (AW_ActorPlayerSet). */
aw_actor_t *AW_ActorPlayer(void);
/* ACTOR-STATS-ALL-61 (aw_stats.h, docs/ACTOR_STATS.md): the live record of a placed REFERENCE whose base is ROW, made
 * from its area's stat block B when it has none yet (the area load fills every placed actor's record this way, before
 * play; a record that exists is returned as it is). A record made from the base row without a block asks
 * aw_actor_stats_source (the host: the loaded areas' block of a placed reference; NULL or 0: the actor table's row,
 * the previous method, counted). AW_ActorStatsSwitch(-1) reads, 0 / 1 sets the area stats on (1, the default) or off
 * (the actor table's rows only); the value before. */
struct aw_stat_block_s;
aw_actor_t *AW_ActorFromStats(uint32_t reference,int row,const struct aw_stat_block_s *b);
extern int (*aw_actor_stats_source)(uint32_t reference,struct aw_stat_block_s *out);
int AW_ActorStatsSwitch(int on);
/* records made from area blocks, from the actor table's rows */
void AW_ActorStatsCounts(unsigned long out[2]);
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70 (v0.0.70): called once each time a record other than the player's is made from
 * its base (a new record, one made again after it gave its place, a respawn), after its stats are set: SPELLS the
 * record's own list and its race's as its area's stat block holds them (N of them; AWS_NO_SPELL rows among them), or
 * NULL with N -1 for a record made from the actor table's row (the hook reads the base list itself,
 * AW_ActorBaseSpells). NULL (the default, the fixtures): nothing (aw_mwhost.c binds aw_spellstore.c
 * AW_SpellStoreSpawn). */
extern void (*aw_actor_made)(aw_actor_t *a,const uint16_t *spells,int n);
/* The record's changes are to be kept and saved (an effect changed its stats outside the calls above: Corprus'
 * worsening, aw_spellstore.c). */
void AW_ActorMarkChanged(aw_actor_t *a);
/* OWN-LIST-REGEN-NOT-ACTING-70: the live records one by one (a load's rebuild of what their own lists give,
 * aw_spellstore.c AW_SpellStoreRegenRebuild): Slots the pool's places now, At the I-th place's record, NULL when free. */
int AW_ActorRecordSlots(void);
aw_actor_t *AW_ActorRecordAt(int i);

/* Stats with OpenMW's semantics (docs/ACTOR_STATE.md "The calls"). */
float AW_ActorStat(const aw_actor_t *a,int stat);                 /* GET: modified value, current dynamic */
void AW_ActorSetStat(aw_actor_t *a,int stat,float value);         /* SET: the base (dynamics: base, current to it) */
void AW_ActorModStat(aw_actor_t *a,int stat,float value);         /* MOD: base and current change by VALUE */
void AW_ActorModCurrent(aw_actor_t *a,int dynamic,float value);   /* MODCURRENT: current only, capped at the base */
float AW_ActorRatio(const aw_actor_t *a,int dynamic);             /* current / base (1 when base is 0) */
int AW_ActorOnDeath(aw_actor_t *a);                               /* 1 once after it died */
void AW_ActorKill(aw_actor_t *a);                                 /* dead; OnDeath reads 1 once; dead count + 1 */
/* MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76: a death the save or the change list already holds, put on a record that does
 * not hold it (a save of other game data leaves the actor records and dead counts out, aw_save.c): dead as AW_ActorKill
 * leaves it and counted as there, but no OnDeath mark and no death report (aw_actor_killed, aw_actor_died): it is no
 * death now. OpenMW 0.51 sets the died mark only when a death's animation has just finished (actors.cpp killDeadActors
 * 1838-1841, character.cpp kill 2825-2828) and keeps it with the actor in the save (creaturestats.cpp writeState
 * 517-519, readState 576-578), so a body loaded dead never reads OnDeath 1 again. 1 marked now; 0 already dead (its
 * own mark kept as it was saved: one saved before its OnDeath was read still reads 1 once) or no record */
int AW_ActorKillSaved(aw_actor_t *a);
/* MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66, the death rule of every path (a blow, a spell, a fall, a script): a current
 * health under 1 is death, whatever the base (OpenMW 0.51 creaturestats.cpp CreatureStats::setDynamic). FELL: a
 * change of the current health from BEFORE to NOW that crosses it; an actor already under 1 died no second time. */
#define AW_ACTOR_HEALTH_DEAD(health) ((health)<1.0f)
#define AW_ACTOR_HEALTH_FELL(before,now) (!AW_ACTOR_HEALTH_DEAD(before) && AW_ACTOR_HEALTH_DEAD(now))
/* the record's death of a change of its health from BEFORE (WAS_DEAD: dead before it): 1 when this change killed it */
int AW_ActorHealthDeath(aw_actor_t *a,int was_dead,float before);
/* ESSENTIAL-DEATH-MESSAGE-66: called once per death by AW_ActorKill (NULL: none; aw_mwhost.c binds it: the
 * essential death box for a record flagged AWR_ESSENTIAL, OpenMW 0.51 actors.cpp sKilledEssential on any death) */
extern void (*aw_actor_killed)(const aw_actor_t *a);
/* DBG-GAME-EVENT-LINES-73 (aw_events.h): once per death, after the one above (AW_ActorKill, every path), and a real
 * change of an actor's spell list (AddSpell, RemoveSpell, a cure: SPELL an ASPT row, HAS its new state); NULL while dbg
 * events is off (the native tests) */
extern void (*aw_actor_died)(const aw_actor_t *a);
extern void (*aw_actor_spell_changed)(const aw_actor_t *a,int spell,int has);
int AW_ActorDeadCount(int row);                                   /* GetDeadCount of an actor id */
/* The fight orders (AWL_COMBAT above). Order: A is to fight TARGET (a placed reference, AW_ACTOR_PLAYER_REF the
 * player); the record counts as changed, so it is kept and saved. TARGET 0: the order ends. Orders: the living records
 * that hold an order, from record *CURSOR on, up to MAX (their references and targets); *CURSOR is where the next call
 * goes on, 0 once the last record was passed. OrderCount: all of them. OrdersEnd: every order ends (how many).
 * OrdersAgainst (DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74): every order against TARGET ends, its reference gone for good (a
 * script-made key that comes free: the next actor given the key is not the one they were told to fight; OpenMW's
 * AiCombat ends when its target is no longer there); never the player; how many. */
void AW_ActorOrder(aw_actor_t *a,uint32_t target);
int AW_ActorOrders(int *cursor,uint32_t *refs,uint32_t *targets,int max);
int AW_ActorOrderCount(void);
int AW_ActorOrdersEnd(void);
int AW_ActorOrdersAgainst(uint32_t target);
/* Inventory: the base list plus the changes; ITEM an AITM row. */
int AW_ActorItemCount(const aw_actor_t *a,int item);
int AW_ActorAddItem(aw_actor_t *a,int item,int count);            /* 0 when the change list is full */
int AW_ActorRemoveItem(aw_actor_t *a,int item,int count);         /* removes up to what it has; returns how many */
/* The same for a copy the player takes by choice (a merchant's ware, a companion's share): spare copies before worn
 * ones (MWSCRIPT-ADDITEM-NO-EQUIP-68, below at AW_ActorWearsItem) */
int AW_ActorRemoveSpare(aw_actor_t *a,int item,int count);
/* TRANSACTIONS-AS-ORIGINAL-75: 1 when A's record lists ITEM with a restocking count (a negative count in the
 * original's list, AWI_INV_RESTOCKS): a merchant's restocking ware is never used up by a purchase (OpenMW 0.53
 * mwgui/containeritemmodel.cpp removeItem 133-138) */
int AW_ActorItemRestocks(const aw_actor_t *a,int item);
/* TRANSACTIONS-AS-ORIGINAL-75: GOLD (above 0) into A's own things, beside its barter gold (a bribe it took: OpenMW 0.53
 * mwdialogue/dialoguemanagerimp.cpp persuade 549-563, the actor's container); 0 when its change list is full */
int AW_ActorGiveGold(aw_actor_t *a,int gold);
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the gold among A's own things (its record's list with the changes, a bribe it took
 * included; not its barter gold), read only */
int AW_ActorGold(const aw_actor_t *a);
int AW_ActorEquipped(const aw_actor_t *a,int entry);              /* 1: base entry ENTRY is worn or held */
/* 1 when a worn or held entry of A's base list is the AITM row ITEM, still carried (HasItemEquipped, v0.0.63); and
 * (v0.0.74) a bound item A carries, which then holds its slot instead of its own entry there (AW_ActorBoundSlots) */
int AW_ActorWearsItem(const aw_actor_t *a,int item);
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74): what a person wears and holds, by the original's rule (OpenMW 0.53
 * apps/openmw/mwworld/inventorystore.cpp; read, not copied).
 * THE START SET: its base list's worn entries (AWI_INV_EQUIPPED), each in its slot, while still carried. The builder
 * chooses them by the same rule as PUT ON below, from empty slots (mwclass/npc.cpp 383-389: the store's autoEquip when a
 * person is made), and writes each one's slot (tools/mwscript/actors.py start_slots_of); a table before it marks the
 * fight sheet's pieces as the start set.
 * PUT ON (inventorystore.cpp add 139-160, autoEquip 506-537): when armour or clothing is added to a person other than the
 * player (and not one a werewolf now, aw_actor_werewolf), the whole set is chosen again from what it carries: the
 * weapon of its best weapon skill (autoEquipWeapon 233-388; a bow or crossbow only with its rounds), then each armour
 * piece rated above its unarmoured rating and better than the slot's piece, then clothing by value
 * (autoEquipArmor 390-504). A bound item keeps its slot over it (AW_ActorBoundSlots).
 * TAKEN OFF (InventoryStore::remove 567-600, a script's RemoveItem): a removal takes worn copies first; the slot a
 * removed piece held stays empty, nothing is put on in its place. When a bound item a person held goes, the set is
 * chosen again (spelleffects.cpp removeBoundItem).
 * The record keeps the set only where it differs from the start set (AWL_WORN; AWAR version 3 in a saved game; a record
 * saved before it wears its start set, as it did). WornSlots: the set (an AITM row per AW_ACTOR_SLOT_*, -1 empty;
 * bound items not in it), 1 when A wears another set than its start set. ItemArmor: one armour piece's rating for A
 * (armor.cpp getSkillAdjustedArmorRating 314-345: its armour x the skill it is worn with / iBaseArmorSkill, a piece
 * that weighs nothing its armour; 0 for anything else); UnarmoredRating: A's rating of an empty slot
 * ((fUnarmoredBase1 x Unarmored) x (fUnarmoredBase2 x Unarmored)); ArmorRating: npc.cpp getArmorRating 1025-1070 over
 * the slots of SLOTS at full condition (cuirass 0.3; shield, helmet, greaves, boots and each pauldron 0.1; each gauntlet
 * 0.05; an empty slot or one without armour its unarmoured rating). The rule's settings come from the table (row 0 of
 * AITM; Morrowind's values when it has none). The prototypes follow the slots below. */
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72 (v0.0.74): what a bound item puts on. The equipment slots, OpenMW's order
 * (apps/openmw/mwworld/inventorystore.hpp Slot_Helmet .. Slot_Ammunition; aw_inventory.h AW_SLOT_* are the same
 * numbers, tests/test_actorstate.py keeps them equal). ItemSlot: an item's first slot (OpenMW getEquipmentSlots: an
 * arrow or a bolt the ammunition, any other weapon the right hand; each armour and clothing type its slot, a shield
 * the left hand, a bracer or a glove a gauntlet's, shoes the boots', a ring the left ring), -1 none.
 * A person or creature other than the player that carries a bound item wears or holds it in its slot (OpenMW 0.53
 * spelleffects.cpp addBoundItem 184-217: added, then equipped at once with ActionEquip, actionequip.cpp 19-111, which
 * for a non-player refuses only what canBeEquipped refuses), and what its own list wore or held there gives way; when
 * the bound item goes, its own piece is worn again (removeBoundItem 219-276: autoEquip, which for such an actor puts on
 * what its own list's choice is; the builder made that choice by the same rule, tools/prepare_combat.py equipment).
 * BoundItem: the host names a bound item's row (aw_mwhost.c bound_row, kept for the run, at most 16);
 * IsBoundItem: 1 for such a row; BoundSlots: the slots (bit per AW_ACTOR_SLOT_*) the bound items A carries take, 0 for
 * the player's record (its equipment is the inventory's, aw_bound.c) and with nothing bound, without a read. Two bound
 * items of one slot (two bound weapons): the later one in its change list holds it. The equipped marks of
 * AW_ActorItems, AW_ActorEquipped and AW_ActorWearsItem follow it.
 * BoundEffects: bit k when a castable spell of A's list has the effect AW_ACTOR_BOUND_FIRST+k (120 Bound Dagger ..
 * 131 Bound Gloves), each spell's effects read once in the table's life (one u16 per spell row). */
enum {AW_ACTOR_SLOT_HELMET,AW_ACTOR_SLOT_CUIRASS,AW_ACTOR_SLOT_GREAVES,AW_ACTOR_SLOT_LPAULDRON,AW_ACTOR_SLOT_RPAULDRON,
      AW_ACTOR_SLOT_LGAUNTLET,AW_ACTOR_SLOT_RGAUNTLET,AW_ACTOR_SLOT_BOOTS,AW_ACTOR_SLOT_SHIRT,AW_ACTOR_SLOT_PANTS,
      AW_ACTOR_SLOT_SKIRT,AW_ACTOR_SLOT_ROBE,AW_ACTOR_SLOT_LRING,AW_ACTOR_SLOT_RRING,AW_ACTOR_SLOT_AMULET,
      AW_ACTOR_SLOT_BELT,AW_ACTOR_SLOT_RIGHT,AW_ACTOR_SLOT_LEFT,AW_ACTOR_SLOT_AMMUNITION};
#define AW_ACTOR_BOUND_FIRST 120
#define AW_ACTOR_BOUND_LAST 131
#define AW_ACTOR_SLOTS 19
int AW_ActorItemSlot(const aw_item_t *it);
void AW_ActorBoundItem(int item);
int AW_ActorIsBoundItem(int item);
unsigned long AW_ActorBoundSlots(const aw_actor_t *a);
int AW_ActorBoundEffects(const aw_actor_t *a);
/* MWSCRIPT-ADDITEM-NO-EQUIP-68 (v0.0.74, above at AW_ActorWearsItem) */
extern int (*aw_actor_werewolf)(uint32_t reference);
int AW_ActorWornSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]);
float AW_ActorItemArmor(const aw_actor_t *a,const aw_item_t *it);
float AW_ActorUnarmoredRating(const aw_actor_t *a);
float AW_ActorArmorRating(const aw_actor_t *a,const int slots[AW_ACTOR_SLOTS]);
/* For a fight sheet: ArmorSkills, one armour piece's rating for a fighter's 27 SKILLS (the same rule; *KLASS 0 light,
 * 1 medium, 2 heavy, a piece that weighs nothing light); SheetSlots, the pieces A's sheet was made with (the base list's
 * worn entries in their slots, carried or not: tools/prepare_combat.py equipment). */
float AW_ActorArmorSkills(const aw_item_t *it,const unsigned char *skills,int *klass);
int AW_ActorSheetSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]);
/* SheetApart: 1 when A's sheet and its start set differ in armour (aw_actor_base_t sheet_apart), so a fight weighs it
 * from its start; AutoSlots: the set the original's rule puts on A from what it carries now (a person's rule, the one
 * the builder starts it with and AddItem puts on), nothing changed; 0 when there is no table, record or memory. */
int AW_ActorSheetApart(const aw_actor_t *a);
int AW_ActorAutoSlots(const aw_actor_t *a,int slots[AW_ACTOR_SLOTS]);
/* WornChange: what A's fight sheet (made with AW_ActorSheetSlots) gains from the set A wears now, its bound pieces on
 * top, for the sheet's 27 SKILLS and UNARMORED rating: per armour slot whose piece differs (the shield's only while the
 * sheet's weapon takes ONE_HAND, a bound shield always), the slot's weight x (now less before), a piece's rating by
 * RATE (NULL or -1: the table's rule, ArmorSkills; such a piece counted UNKNOWN when RATE was given), an empty or
 * clothed slot the unarmoured rating. 0 when there is no table or record (OUT all none). Reads its base list and one
 * item row per changed slot: once per change, at the fighter's next think (aw_combat.c worn_bound). */
typedef struct {
    float armor;             /* the change of the sheet's armour rating */
    unsigned int mask,hits;  /* 2 bits per hit slot (aw_combat.h AW_CombatArmorHitSlot): the slots that changed, and
                              * their class now (0 none, 1 light, 2 medium, 3 heavy) */
    int shield;              /* the left hand: -2 as the sheet has it, -1 empty, else the row of the shield worn now */
    int shield_class;        /* that shield's class (0 light, 1 medium, 2 heavy) */
    int unknown;             /* pieces RATE did not know */
} aw_actor_worn_change_t;
int AW_ActorWornChange(const aw_actor_t *a,const unsigned char *skills,float unarmored,int one_hand,
                       float (*rate)(int item,const unsigned char *skills,int *klass),aw_actor_worn_change_t *out);
/* The type of the weapon the record of ROW holds (its weapon entry: the WPDT type, OpenMW's weapon type 0..13), -1
 * none (the animation's stance, aw_animkit.c). */
int AW_ActorWeaponType(int row);
/* The weight A carries (its base inventory and changes, count x weight; ACTOR-MECHANICS-USE-STATS-66 row 23). */
float AW_ActorCarriedWeight(const aw_actor_t *a);
/* The AENC row of the enchantment on the weapon the record of ROW holds (AW_ACTOR_NONE: none, or no weapon); *ITEM its
 * AITM row (-1 none). v0.0.61, an NPC's Cast When Strikes weapon. */
int AW_ActorWeaponEnchant(int row,int *item);
/* Spells: the base list plus the changes; SPELL an ASPT row. */
int AW_ActorHasSpell(const aw_actor_t *a,int spell);
/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: the record's base list alone (its ACTB row's ASPL run, read in one piece), up to
 * MAX rows into OUT, the count; and 1 when SPELL is in it (whether a change removed it or not). */
int AW_ActorBaseSpells(const aw_actor_t *a,int *out,int max);
int AW_ActorBaseSpell(const aw_actor_t *a,int spell);
/* Any spell of an ASPT type (2 blight, 3 disease) in the base list and the changes (GetBlightDisease,
 * GetCommonDisease). */
int AW_ActorHasSpellType(const aw_actor_t *a,int type);
/* 1 when SPELL is in A's list afterwards; a spell already there stays as it is (its applied mark too). */
int AW_ActorAddSpell(aw_actor_t *a,int spell);
/* A cure: every spell of an ASPT TYPE (2 blight, 3 disease) leaves the actor's list; how many were removed. */
int AW_ActorRemoveSpellType(aw_actor_t *a,int type);
int AW_ActorRemoveSpell(aw_actor_t *a,int spell);
/* MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68 (aw_spellstore.h): an added spell's change is AW_ACTOR_SPELL_APPLIED once the
 * effects of the always-active spell act on the record (kept and saved with it). Mark: APPLIED 1 sets it, 0 clears it,
 * on a spell A's change list adds (1 when there is one); Applied: 1 when it is set. */
#define AW_ACTOR_SPELL_APPLIED 2
int AW_ActorSpellMark(aw_actor_t *a,int spell,int applied);
int AW_ActorSpellApplied(const aw_actor_t *a,int spell);
/* SPELL-EFFECTS-57 (aw_spellstore.h AW_SpellStoreCureCorprus): a spell of A's list whose effects a Cure Corprus Disease
 * took away stays in the list (GetSpell, GetSpellEffects still 1) with nothing of it acting, as OpenMW 0.53 keeps its
 * active spell with no effects (spelleffects.cpp 1223-1227): its change is AW_ACTOR_SPELL_SPENT, kept and saved with
 * the record (the player's in AWPL; a save before v0.0.76 holds none, and loads as before). Spend: SPELL, in A's list
 * (its base list's too: a change is added for it), becomes spent, 1 when it is in the list; Spent: 1 when it is. A
 * RemoveSpell takes it out as any other; an AddSpell of it while it is in the list changes nothing. */
#define AW_ACTOR_SPELL_SPENT 3
int AW_ActorSpellSpend(aw_actor_t *a,int spell);
int AW_ActorSpellSpent(const aw_actor_t *a,int spell);
/* PLAYER-SPELLS-NOT-SAVED-70: the player's spell changes (bought, given by a script, a disease caught; the race's and
 * the birthsign's too) as a block of the saved game: "AWPL" u8 version 1, u8 0, u16 changes, then u16 spell (ASPT row)
 * i16 change each, big-endian. Before, the player's record was not in any block, so a load (and a New Game) left only
 * the spells character creation gives again. Export: bytes, 0 none, -1 too small; Bytes: the block's length at DATA
 * (AVAILABLE bytes), -1 not one or cut; Import: the changes onto the player's record (after the pool was emptied by
 * the load), 1 good, 0 a bad block (nothing added). */
int AW_ActorPlayerSpellsExport(unsigned char *out,int capacity);
int AW_ActorPlayerSpellsBytes(const unsigned char *data,unsigned long available);
int AW_ActorPlayerSpellsImport(const unsigned char *data,int bytes);
/* A spell's type (ASPT), name and price cost (ASPC, the game's rule: tools/mwscript/actors.py spell_cost); 0 when
 * the table has no ASPC (before v0.0.58) or SPELL is out of range. */
int AW_ActorSpellInfo(int spell,int *type,char *name,int capacity,int *cost);
/* DBG-GIVE-SPELL-67: how many ASPT rows the table holds (every spell an actor, a script, the starting rule or a trap
 * names), and row SPELL's record id into OUT (1 when read) */
int AW_ActorSpellCount(void);
int AW_ActorSpellId(int spell,char *out,int capacity);
/* The spells A holds now (its base list with the changes), up to MAX; the count. */
int AW_ActorSpells(const aw_actor_t *a,int *out,int max);
/* The items A holds now (gold aside) with counts and whether equipped, up to MAX; and an item's id (folded). */
int AW_ActorItems(const aw_actor_t *a,int *items,int *counts,int *equipped,int max);
int AW_ActorItemId(int item,char *out,int capacity);
/* DBG-SPAWN-MENU-67: string INDEX of the table (a base's race, class or faction) as the game data writes it; 1 read */
int AW_ActorString(int index,char *out,int capacity);
/* The models the actor of ROW is drawn holding (its record's equipped weapon and shield; "" none): bit 0 a weapon
 * path, bit 1 a shield path; -1 when the table cannot say (no such row, or a table without the items' held models). */
#define AW_ACTOR_HELD_PATH 64
int AW_ActorHeldModels(int row,char weapon[AW_ACTOR_HELD_PATH],char shield[AW_ACTOR_HELD_PATH]);
/* ACTOR-HELD-ITEMS-NOT-LIVE-INVENTORY-69 (v0.0.72): the item rows (AITM) of the same two, ROWS[0] the weapon and
 * ROWS[1] the shield, -1 none: the rows whose count in the live record says whether the actor still has them (a take
 * from its body, a steal, a script's RemoveItem). The same return as AW_ActorHeldModels. */
int AW_ActorHeldRows(int row,int rows[2]);
/* Called after every change of a live record's count of an item (AW_ActorAddItem, AW_ActorRemoveItem and what calls
 * them: a take from a body, a trade, a script, a shot spent), with the record and the item row; NULL (the default, the
 * fixtures): nobody is told. The engine binds it so a held weapon, shield or light that leaves the record leaves the
 * hand at once (aw_mwhost.c, aw_items.c). */
extern void (*aw_actor_item_changed)(const aw_actor_t *a,int item);
/* NPC-PARTS-RUNTIME-59 (v0.0.72, method 2 of the body): the items of IDS (N of them, up to 32: a character's worn items
 * as its recipe names them, '|' for a space, any case) that A's own changes took: a negative change of the item and none
 * of it left (a take from its body, a theft, a script's RemoveItem). An item its base never had is never taken, so a worn
 * item the bake gave it and its record lacks stays drawn. Bit j of *GONE for IDS[j]; the count. IDS NULL: 1 when A's
 * changes took any item so, else 0 (one look at its change list, no id read). */
int AW_ActorItemsTaken(const aw_actor_t *a,const char *const *ids,int n,unsigned long *gone);
/* NPC-CARRIED-LIGHTS-ONLY-GUARDS-69: the carriable light the actor of ROW carries, the one the original takes out (the
 * first of its inventory with a count above 0; A: its live record, NULL for the record alone): 1 with its held model
 * (its own mesh's item model) into MODEL, its record's radius, its flags (1 it flickers, 2 a fire), its item row and
 * how many it has; 0 when it carries none; -1 when the table cannot say (no such row, rows of the size before v0.0.61). */
int AW_ActorCarriedLight(const aw_actor_t *a,int row,char model[AW_ACTOR_HELD_PATH],int *radius,int *flags,int *item,
                         int *count);
/* Things sold to merchants that did not stock them (BARTER-SOLD-ITEM-LOST-58): per merchant REFERENCE and id, a
 * count; added (DELTA > 0) or bought back (< 0); carried in the saved game as an AWSL block. */
/* Magic effects (AMGE, the MGEF records: flags, base cost, school) and a spell's effects (ASPE/AEFF, its ENAM);
 * read from disk when a window or a cast asks. 0 / none when the table predates them (v0.0.58). */
typedef struct {uint32_t flags;float base_cost;int school;char name[32];} aw_mgef_t;   /* name: the game's word */
typedef struct {int16_t effect;signed char skill,attribute;unsigned char range;unsigned short area,duration,magnitude_min,magnitude_max;} aw_spell_effect_t;
int AW_ActorMagicEffect(int index,aw_mgef_t *out);
#define AW_MGEF_FLAG_NO_MAGNITUDE 0x8u   /* the MGEF NoMagnitude flag (as aw_cast.h AW_MGEF_NO_MAGNITUDE) */
int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max);
/* A spell's SPDT flags (ASPT byte 3, v0.0.61): AW_SPELL_AUTOCALC, AW_SPELL_PC_START, AW_SPELL_ALWAYS; 0 in older
 * tables. */
#define AW_SPELL_AUTOCALC 1
#define AW_SPELL_PC_START 2
#define AW_SPELL_ALWAYS 4
int AW_ActorSpellFlags(int spell);
/* RESIST-NORMAL-WEAPONS-61 (v0.0.62): the summed magnitude of EFFECT (0..142, every argument) among the spells of A's
 * list that act always: every type but a castable spell (0) and a power (5), i.e. abilities, blights, diseases and
 * curses (rule from OpenMW 0.51 apps/openmw/mwmechanics/activespells.cpp update: such spells of the actor's list are
 * kept active with no end). OpenMW rolls each such effect's magnitude once; here the middle of its range, the same
 * number for every ability of the game data (minimum = maximum in all of them). Reads the actor's list and those
 * spells' effects from disk: the caller keeps the answer. 0 none. */
float AW_ActorPassiveMagnitude(const aw_actor_t *a,int effect);
/* AMBIENT-SOUND-READ-IN-FRAME-68 (v0.0.68): a blow asks about seven effects of each of its two fighters, and each
 * question read the actor's whole list from disk again (the host kept only the last 8 answers: fewer than one blow
 * asks, so every blow of a fight waited 50 to 220 ms for the disk). AW_ActorPassiveSums: every always-acting effect
 * of A's list in ONE read of it: OUT[k] = an effect and its sum, the same number AW_ActorPassiveMagnitude gives; how
 * many kinds; MORE 1 when the list holds more kinds than MAX (those are not in OUT). AW_ActorPassiveKept: the answer
 * for EFFECT from the kept sums of the actor REFERENCE (read once, read again when its list, GENERATION, the pool's
 * epoch or the table changes). AW_ActorPassiveCounts: lists read, answers from a kept list, asked one by one. */
typedef struct {int16_t effect;float value;} aw_passive_sum_t;
int AW_ActorPassiveSums(const aw_actor_t *a,aw_passive_sum_t *out,int max,int *more);
float AW_ActorPassiveKept(const aw_actor_t *a,uint32_t reference,int effect,unsigned long generation);
void AW_ActorPassiveCounts(unsigned long out[3]);
/* Things the player made (bounded, saved: AWMD, AWEN): spells and enchanted items, up to 8 effects each. */
#define AW_MADE_EFFECTS 8
/* The game's enchantments (AENC, v0.0.61; tools/mwscript/actors.py): TYPE 0 cast once, 1 when strikes, 2 when used,
 * 3 constant effect; FLAGS 1 autocalc; COST the cast cost before the caster's Enchant skill; CHARGE the full charge;
 * the effects (the masters have at most 8). Find: the row of an enchantment id (folded; a binary search on disk, the
 * last 16 answers kept), AW_ACTOR_NONE none. */
typedef struct {int type,flags,n;float cost,charge;aw_spell_effect_t effect[AW_MADE_EFFECTS];} aw_enchant_t;
int AW_ActorEnchantCount(void);
int AW_ActorEnchantFind(const char *id);
int AW_ActorEnchant(int row,aw_enchant_t *out);
/* The starting spells of a new character (APCS, v0.0.61): the rule's game settings and the ASPT rows of the spells
 * flagged as starting spells, in the masters' record order; how many (0: an older table). */
typedef struct {float magicka_mult,chance,cost_mult;int max,skill_min;} aw_start_settings_t;
int AW_ActorStartSpells(aw_start_settings_t *set,int *rows,int max);
#define AW_MADE_ITEM_PREFIX "aw_made_"   /* the inventory id of made item N: aw_made_N */
/* ALCHEMY-61: a made potion is a made item whose cast type is AW_MADE_POTION: BASE the potion of the masters whose
 * bottle it borrows (model, picture), NAME its name, CHARGE its weight, CHARGE_MAX its value, the effects its own
 * (range Self, magnitude min = max); kept and saved with the enchanted items (AWEN, no new block) */
#define AW_MADE_POTION 4
#define AW_MADE_SPELL_BYTES 152
#define AW_MADE_ITEM_BYTES 200
typedef struct {char name[32];int effects;aw_spell_effect_t effect[AW_MADE_EFFECTS];} aw_made_spell_t;
typedef struct {char base[40],name[32];float charge,charge_max;unsigned char cast_type;int effects;
                aw_spell_effect_t effect[AW_MADE_EFFECTS];} aw_made_item_t;
void AW_MadeReset(void);
int AW_MadeSpellCount(void);
int AW_ActorPresetSpells(const unsigned char *data,int bytes,int (*lookup)(const char *));
int AW_MadeItemCount(void);
const aw_made_spell_t *AW_MadeSpellAt(int i);
const aw_made_item_t *AW_MadeItemAt(int i);
int AW_MadeSpellAdd(const aw_made_spell_t *s);     /* its index, -1 full, not valid or no memory */
int AW_MadeItemAdd(const aw_made_item_t *m);
/* the inventory's way to the made items (aw_inventory.c; set to AW_MadeItemAt by the script host) */
extern const aw_made_item_t *(*aw_inventory_made_item)(int index);
int AW_MadeExport(unsigned char *out,int capacity);
int AW_MadeImport(const unsigned char *p,int bytes);
/* SAVE-MADE-RECORDS-64-CAP-66: the lists grow from the heap to AW_MADE_MAX / AW_GEMS_MAX (guards, were 64 fixed). The
 * AWMD, AWEN and AWSG blocks keep their one-byte counts and hold the first 255 of each, so every save of up to 255 is
 * written as before; the rest ride in blocks of their own after them ("AWM2" u16 spells, "AWE2" u16 items, "AWG2" u16
 * gems, the records as in the first blocks). ExportMore: the bytes written (0 none past 255, -1 no room); ImportMore:
 * the bytes read (-1 a bad block: what the first blocks gave stays). */
int AW_MadeExportMore(unsigned char *out,int capacity);
int AW_MadeImportMore(const unsigned char *p,int bytes);
int AW_GemsExportMore(unsigned char *out,int capacity);
int AW_GemsImportMore(const unsigned char *p,int bytes);
/* Filled soul gems (bounded, saved: AWSG): the gem id and the soul's creature (ACTB row); its soul value. */
void AW_GemsReset(void);
int AW_GemCount(void);
int AW_GemAdd(const char *gem,int creature);
int AW_GemAt(int i,char *gem,int capacity,int *creature);
int AW_GemRemove(int i);
int AW_GemSoul(int i);
int AW_GemsExport(unsigned char *out,int capacity);
int AW_GemsImport(const unsigned char *p,int bytes);
/* ENCHANTING-61: the charge of an enchanted item an actor other than the player holds (its Cast When Strikes weapon),
 * kept once a use spent some (OpenMW 0.53: the item's CellRef enchantment charge, -1 until the first use spends it,
 * spellcasting.cpp CastSpell::cast(item) 248-281; it recharges at fMagicItemRechargePerSecond, recharge.cpp rechargeItem
 * 23-37, and a full one is no longer kept apart, containerstore.cpp rechargeItems 606-622; read, not copied). By the
 * actor's placed REFERENCE and the item's AITM row; FULL its enchantment's whole charge. Charge: what is left (FULL
 * when nothing is kept). ChargeSet: keep VALUE (at or above FULL: kept no longer; 0 the list is full, the item's charge
 * is not kept). Recharge: every kept charge by SECONDS at RATE a second. Forget: a respawned actor's (its items new).
 * Saved: "AWNC" u16 count, each u32 reference, u16 item, f32 charge, f32 full (big-endian bits); Export: bytes written,
 * 0 none kept (no block), -1 no room; Import: bytes read, -1 a bad block (nothing kept). Reset: a load or a New Game. */
#define AW_CHARGES_MAX 256
#define AW_CHARGE_BYTES 14
void AW_ChargesReset(void);
int AW_ChargeCount(void);
float AW_ActorCharge(uint32_t reference,int item,float full);
int AW_ActorChargeSet(uint32_t reference,int item,float full,float value);
int AW_ActorChargeAt(int i,uint32_t *reference,int *item,float *charge,float *full);
void AW_ChargesRecharge(float seconds,float rate);
int AW_ChargesForget(uint32_t reference);
int AW_ChargesExport(unsigned char *out,int capacity);
int AW_ChargesImport(const unsigned char *p,int bytes);
/* Places a script revealed on the map (ShowMap TEXT: the exterior cells whose name starts with it; saved: AWMP the first
 * 255, "AWP2" u16 the rest, SAVE-REVEALED-PLACES-128-CAP-66), kept for the map's place markers. The list grows from the
 * heap to a guard of 1,024 (was 128 fixed). ExportMore / ImportMore as the made things' above. */
void AW_RevealedReset(void);
int AW_RevealedCount(void);
const char *AW_RevealedAt(int i);
int AW_RevealedAdd(const char *text);
int AW_RevealedExport(unsigned char *out,int capacity);
int AW_RevealedImport(const unsigned char *p,int bytes);
int AW_RevealedExportMore(unsigned char *out,int capacity);
int AW_RevealedImportMore(const unsigned char *p,int bytes);
void AW_SoldReset(void);
int AW_SoldCount(void);
int AW_SoldMax(void);
int AW_SoldAt(int i,uint32_t *reference,char *id,int capacity,int *count);
int AW_SoldAdd(uint32_t reference,const char *id,int delta);
/* DBG-SPAWN-SLOT-REUSE-KEEPS-HEALTH-74: what was sold to REFERENCE goes (a script-made key that comes free); how many */
int AW_SoldForget(uint32_t reference);
int AW_SoldExport(unsigned char *out,int capacity);
int AW_SoldImport(const unsigned char *p,int bytes);
/* TRANSACTIONS-AS-ORIGINAL-75 (BARTER-TRADE-WINDOW-MISSING-67): the merchants' gold (OpenMW 0.53
 * mwmechanics/creaturestats.cpp mGoldPool and mLastRestock, saved with the actor; set from the record's gold,
 * mwclass/npc.cpp line 376 and creature.cpp line 166). A merchant pays the player out of it (mwgui/tradewindow.cpp
 * lines 421-424: sBarterDialog2 when it cannot; line 473: the pool less the balance), every price paid to it goes into
 * it (the trade; training, travel, spells, spellmaking, enchanting, repair), and a conversation that opens a day after
 * the last restock puts it back to the record's gold (mwgui/dialogue.cpp restock, lines 525-541: fBarterGoldResetDelay).
 * Kept by reference: a merchant's row from its first conversation (the minute of its restock; its gold -1 while it is
 * the record's), another actor's from the first price paid to it; no row: the record's gold, restocked long ago.
 * Times are game minutes since the start (aw_clock.h AW_ClockDays). Saved with the game ("AWGP"). */
/* the three masters place 686 references of actors that can hold one (a barter or paid service, travel, or record gold
 * above 0; 696 records), the bound rounded up to a power of two; a full table lets the row restocked longest ago go
 * (its next conversation would put it back to the record's gold), so neither a trade nor a save is ever refused */
#define AW_GOLDPOOL_MAX 1024
#define AW_GOLDPOOL_BYTES 12        /* one row: u32 reference, i32 gold, i32 the minute of its last restock */
void AW_GoldPoolReset(void);
int AW_GoldPoolCount(void);
/* a conversation with REFERENCE opens at minute NOW: its gold is the record's BASE again when NOW is at least DELAY
 * minutes past its last restock, NOW its restock; KEEP (a merchant that buys) keeps that minute in its row, else the
 * row goes. The gold it has now. */
int AW_GoldPoolRestock(uint32_t reference,int base,long now,long delay,int keep);
/* the gold REFERENCE has to pay with (BASE, its record's, when it has no row) */
int AW_GoldPool(uint32_t reference,int base);
/* DELTA gold into (more than 0) or out of (less than 0) REFERENCE's gold; a row made now takes OPENED as its last
 * restock (the minute its conversation opened). 1 done; 0 when it cannot pay (its gold below -DELTA; nothing changed)
 * or no memory. Its gold is held at 0x7FFFFFFF. */
int AW_GoldPoolAdd(uint32_t reference,int base,int delta,long opened);
int AW_GoldPoolForget(uint32_t reference);
/* "AWGP" u16 rows, then per row u32 reference, i32 gold (-1: the record's), i32 restock minute; nothing (0 bytes)
 * with no row; -1 no room. Import: the block above, replacing what is kept; the bytes read, -1 unreadable (then none
 * kept). */
int AW_GoldPoolExport(unsigned char *out,int capacity);
int AW_GoldPoolImport(const unsigned char *p,int bytes);
/* DIALOGUE-COMPANION-SHARE-MISSING-68 (v0.0.70): the Companion Share window's view of a companion (OpenMW 0.53
 * mwgui/companionitemmodel.cpp over inventoryitemmodel.cpp: the actor's own inventory, the worn things too; the barter
 * gold pool is not in it, npc.cpp 376 setGoldPool). Its things are A's record (its base list and changes, what its
 * scripts' AddItem, RemoveItem and GetItemCount use; gold: what it carries beyond its record's pool; levelled lists and
 * unknown names left out) and the things kept for its REFERENCE that no row of its record names (the kept list of the
 * merchants above: a thing no actor and no script names has no item row), all saved with the game as those are.
 * Items: up to MAX (at most AW_SHARE_MAX) into OUT, the count. Count: how many of ID it holds. Take: COUNT of ID out of it
 * (up to what it holds), how many left. Give: COUNT of ID into it (gold onto its gold row, a thing a row of its record
 * names onto that row, else kept for it), COUNT or 0. */
#define AW_SHARE_MAX 64
#define AW_SHARE_KEPT (-2)
typedef struct {char id[40];int count,row,equipped;} aw_share_item_t;   /* ROW: its item row, AW_SHARE_KEPT kept */
int AW_ActorShareItems(const aw_actor_t *a,uint32_t reference,aw_share_item_t *out,int max);
int AW_ActorShareCount(const aw_actor_t *a,uint32_t reference,const char *id);
int AW_ActorShareTake(aw_actor_t *a,uint32_t reference,const char *id,int count);
int AW_ActorShareGive(aw_actor_t *a,uint32_t reference,const char *id,int count);
/* BODY-SEARCH-NOT-ACTOR-RECORD-70 (v0.0.71): a body's things are its record's, read and changed through the calls above
 * (aw_cstrip.h). Up to v0.0.70 a body's search kept what was taken from it or put into it apart, on the world change
 * list under its REFERENCE, beside the rolls of its levelled entries; a save of then still holds them. Merge moves them
 * onto A once (the caller drops them there then): when ROLLED (the old search had rolled its levelled entries) the
 * record's own picks of those entries (its base list's levelled rows) leave it, then each of the N CHANGES (ID, COUNT: > 0
 * put in or rolled, < 0 taken) is given or taken as Companion Share does it. The record then holds what the body showed
 * and every change of its own (a script's AddItem, the share). How many changes were made. */
int AW_ActorBodyMerge(aw_actor_t *a,uint32_t reference,const aw_share_item_t *changes,int n,int rolled);

/* Saved games: the changed records and the dead counts (a byte block, AWAS1). Export returns the bytes written
 * (0 nothing to save, -1 too small); Import returns 1, or 0 for a bad block (the pool is left empty). */
int AW_ActorStateExport(unsigned char *out,int capacity);
int AW_ActorStateImport(const unsigned char *data,int bytes);
/* Slice 6 (the save's world change list, aw_ledger.h RECORDS): the dead counts alone as an AWAS1 block (records 0), and
 * the changed records alone as "AWAR": u8 version u8 0 u16 0 u32 records, then each record: version 1 as in AWAS1;
 * version 2 (v0.0.68) with the fight order's target, a u32, after its fixed part. A block is written as version 2
 * only when a record's order names another actor (an order against the player is the flag alone, as before), so a
 * game without such an order saves the bytes it always did; both versions are read. Version 3 (v0.0.74) adds the worn
 * record; version 4 (v0.0.76, ACTOR-HELLO-CLAMPED-61) keeps Hello in 16 bits (one byte a record more), written only when
 * a changed record's Hello is above 255, so every other game saves the bytes it did before; all four are read. Export
 * returns the bytes (OUT NULL: the bytes needed; 0 nothing; -1 too small). ImportRecords adds the records to the pool
 * after an Import (a reference already there is replaced); 1 good (also for 0 bytes), 0 a bad block (nothing added). */
int AW_ActorStateExportCounts(unsigned char *out,int capacity);
int AW_ActorStateExportRecords(unsigned char *out,int capacity);
int AW_ActorStateImportRecords(const unsigned char *data,int bytes);
/* SAVE-EXPORT-FAILURE-ACCEPTED-65: the changed records as one AWAR copy for a save: *OUT a block from ALLOC (the caller
 * frees it; NULL with *BYTES 0 when nothing changed or the table is not open). 1 good, 0 the save must not be written:
 * more than MAX bytes, ALLOC said no, or the export did not give the bytes it promised (*OUT NULL then). */
int AW_ActorStateRecordsCopy(void *(*alloc)(unsigned long),unsigned long max,unsigned char **out,int *bytes);
/* CELL-CHANGES-59 slice 7: a respawned actor's live record goes (1 when there was one); after a load of another build's
 * save that has no ids (below: one written before v0.0.76), every changed record and dead count goes (how many). */
int AW_ActorForget(uint32_t reference);
int AW_ActorStateDropAll(void);
/* SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76 (v0.0.76): a save's records name this table's rows (a base, an item, a spell),
 * which another build's table holds in another order. Up to v0.0.76-dev4 every changed record and every dead count of
 * a save of another build was dropped at its load (AW_ActorStateDropAll), while OpenMW keeps each actor's state by its
 * reference and record id (mwworld/cellstore.cpp readReferenceCollection: a saved state goes to the reference with the
 * same RefNum AND the same RefId, anything else is dropped; mwmechanics/actors.cpp: the death counts by record id).
 * IDS: the record ids of the rows the save names, a block of the actor block's tail read from its end: u8 version (1),
 * u8 0, u16 actors, u16 items, u16 spells (the entries), u32 this table's file bytes, u16 its ACTB, AITM and ASPT rows;
 * then each entry, actors first (row order), then items, then spells: u16 the row, u8 length (1..63), the folded id;
 * then u32 the bytes from the version byte to here, "AWID". Named: the base, item changes, spell changes and worn
 * items of every kept record, the rows with a dead count, the player's spell changes and the EXTRA actor rows the host
 * names (the world change list's levelled picks); never the gold row (AITM row 0 in every table). Export: the bytes, 0
 * nothing named, -1 too small, -2 no memory for the marks. Bytes: the block ending at END (its last byte + 1), -1 none.
 * Same: 1 when the block's table counts and file bytes are this table's (a load of the same game data, the rows read
 * as they are), 0 when they are not (the table changed under the same content: the remap runs), -1 not a block. */
#define AW_ACTOR_IDS_HEAD 18
int AW_ActorStateIdsExport(unsigned char *out,int capacity,const int *extra,int nextra);
int AW_ActorStateIdsBytes(const unsigned char *data,int bytes);
int AW_ActorStateIdsSame(const unsigned char *block,int bytes);
/* The remap of a load (the same commit): opened from a save's IDS block (Begin copies it: the save's buffers may go),
 * each saved row to this table's row of the same id (actors by AW_ActorFind, items and spells by the host's lookups:
 * aw_mwhost.c, the build's sorted id indexes). A saved row named twice, or two saved rows of one id, match nothing
 * (ambiguous). While it is open, AW_ActorStateImport maps the dead counts, AW_ActorStateImportRecords maps each record
 * and keeps it only when (1) its base id is in this table, (2) REFERENCE_OK says the reference is in this game and is
 * still that record (the identity table's record hash, or a levelled list's reference whose rolled base is here), and
 * (3) no other record of the block has the same reference and base; its item, spell and worn changes of ids this table
 * lacks are left out one by one (OpenMW drops an inventory record that is gone). AW_ActorPlayerSpellsImport maps the
 * player's spell changes the same way. Row: this table's actor row of a saved one, -1 none; Pick: a world change list's
 * levelled pick (0 none, 1 nothing rolled, 2 + a saved actor row) as this table's (0: left out). End: the remap closed
 * and freed; LINE (SIZE bytes) the report, the counts kept and left out and the first names left out; how many were
 * left out. Without an open remap End says nothing and returns 0. Begin: 1 open, 0 a bad block or no memory (nothing
 * mapped: the caller drops as before). */
typedef struct {
    int (*item_row)(void *context,const char *id);      /* this table's AITM row of ID, -1 none */
    int (*spell_row)(void *context,const char *id);     /* this table's ASPT row of ID, -1 none */
    int (*reference_ok)(void *context,uint32_t reference,const char *base_id);
    void *context;
} aw_actor_remap_io_t;
int AW_ActorStateRemapBegin(const unsigned char *block,int bytes,const aw_actor_remap_io_t *io);
int AW_ActorStateRemapOpen(void);
/* 1 when the open remap changes nothing: this table has the saved table's row counts and every row the save names is
 * the same row here (the same game data, a build whose scripts changed and whose actor table did not) */
int AW_ActorStateRemapIdentity(void);
int AW_ActorStateRemapRow(int saved_row);
int AW_ActorStateRemapPick(int pick);
unsigned long AW_ActorStateRemapEnd(char *line,int size);
/* UNDERWATER-BREATH-62: how many times the pool (the player's record included) was emptied; a change = the
 * character's spells must be applied again */
unsigned long AW_ActorStateEpoch(void);
/* Live records now and changed ones (for the status line and the tests). */
int AW_ActorStateLive(int *changed);
const aw_actorstate_stats_t *AW_ActorStateStats(void);
/* Bytes held while open (the pool, the dead counts, the directory). */
unsigned long AW_ActorStateResident(void);
#endif
