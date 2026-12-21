/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_STATE_H
#define AW_STATE_H
#include <stdint.h>
#define AW_STATE_VALUES 32
/* INVENTORY-ORIGINAL-LIMITS-61 (ENCUMBRANCE-INCOMPLETE-61, COLLECT-CAPACITY-REJECTED-60): the kinds of item carried
 * have no fixed limit, as in the original, where only the weight limits what the player carries. The item table is
 * its own table, apart from the 32 global and 32 quest rows: rows of AW_ITEM_BLOCK in blocks from the game heap
 * (AW_TryMalloc), added as the kinds come; a row keeps the item's count, its condition and charge (each with its mark)
 * and its weight (from the item's record, AW_ItemsWeigh), so the carried weight is a running total (AW_ItemsBurden),
 * never summed per frame. A new kind takes a row whose count fell to 0 first, then a new row.
 * OWNERSHIP: aw_state_t is copied by value in places; the copy shares the item table. Only the state that owns the
 * table changes items (AW_ItemsClone makes a copy of its own, AW_ItemsFree gives the rows back); a saved game decoded
 * into an aw_save_t owns its table until AW_SaveRelease or until it becomes the game's state.
 * AW_ITEM_KINDS_MAX bounds a decoded count only (the item catalogue's own bound, 65,536 records): never reached. */
#define AW_ITEM_BLOCK 32
#define AW_ITEM_KINDS_MAX 65536
#define AW_ITEM_CONDITION 1U   /* row flags: condition recorded (below the record's health) */
#define AW_ITEM_CHARGE 2U      /* charge recorded (below full) */
#define AW_ITEM_WEIGHED 4U     /* weight read from the item's record */
/* One kind of item, 24 bytes: its id is kept once in the table's name pool (NAME: offset, low 24 bits; FLAGS: top 8
 * bits), its HASH (AW_ItemHash of the folded id) is what a search compares first. The weight stays in the row so a
 * count going down needs no record read. */
typedef struct {
    uint32_t hash;int32_t value;
    float condition,charge,weight;
    uint32_t name;
} aw_item_row_t;
#define AW_ITEM_FLAGS(row) ((row)->name>>24)
#define AW_ITEM_SET_FLAG(row,f) ((row)->name|=(uint32_t)(f)<<24)
#define AW_ITEM_CLEAR_FLAG(row,f) ((row)->name&=~((uint32_t)(f)<<24))
/* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66 (the save contract 5b; OpenMW keeps one reference per inventory item and merges
 * equal ones into a stack, components/esm3/inventorystate.cpp, read not copied): a kind's row holds the count of ALL
 * its copies and the state of the PLAIN ones; an INSTANCE is one copy, or COUNT equal copies, of ROW whose state
 * differs from the plain copies: its own condition and charge marks (the row's flag bits), or simply the copy a slot
 * wears or the magic selection names (FLAGS 0 then: which copy is worn is state). SERIAL comes from the drops'
 * allocator (aw_inventory_state_t next_serial: one identity space, so a dropped instance is the drop with that serial
 * and comes back as the same instance). The sum of a row's instance counts never passes the row's value; a row that
 * falls to 0 copies loses its instances; an instance whose state equals the plain copies' and that nothing names
 * merges back (goes). Instances live in the item table (OWNERSHIP as the rows: cloned and freed with them). */
#define AW_ITEM_INSTANCES_MAX 65536   /* a damaged-file guard; a game holds tens */
typedef struct {
    uint32_t serial;int32_t row,count;
    uint32_t flags;            /* AW_ITEM_CONDITION, AW_ITEM_CHARGE: the marks this copy carries of its own */
    float condition,charge;
} aw_item_inst_t;
typedef struct {
    int count,blocks;          /* rows in use (rows at 0 included); blocks allocated */
    aw_item_row_t **block;     /* the blocks (heap); NULL with no rows */
    char *names;               /* the name pool: every row's id, 0-terminated (heap) */
    uint32_t names_used,names_size;
    float burden;              /* sum of count x weight over the weighed rows */
    aw_item_inst_t *inst;      /* the instances (heap, grows by doubling); NULL with none */
    int inst_count,inst_capacity;
} aw_items_t;
#define AW_ITEM_ROW(state,i) (&(state)->items.block[(i)/AW_ITEM_BLOCK][(i)%AW_ITEM_BLOCK])
#define AW_ITEM_ID(state,i) ((const char *)(state)->items.names+(AW_ITEM_ROW(state,i)->name&0xffffffU))
/* row I's condition or charge mark (AW_ITEM_CONDITION / AW_ITEM_CHARGE): Has (I may be -1), Mark (set with VALUE),
 * Unmark (cleared, value 0) */
#define AW_ITEM_HAS(state,i,f) ((i)>=0 && (AW_ITEM_FLAGS(AW_ITEM_ROW(state,i))&(f)))
#define AW_JOURNAL_ENTRIES 256
/* Dedicated placement facts, not quest/global slots. A catalogue digest binds
 * dense indices to full original identities; no respawn in the first stage. */
#define AW_HARVEST_SLOTS 4096
typedef struct {
    uint32_t slots;unsigned char catalogue[32];
    uint32_t facts[AW_HARVEST_SLOTS];
} aw_harvest_state_t;
/* Runtime equipment and placed drops retain original item identity. Slots use
 * original inventory semantics, independent of the ready-hand animation. */
#define AW_INVENTORY_SLOTS 19
#define AW_INVENTORY_DROPS 32
typedef struct {
    uint32_t serial;
    char id[64],scene[16];
    int32_t count;
    float position[3],yaw,condition;
    uint32_t condition_known;
} aw_dropped_item_t;
typedef struct {
    char equipped[AW_INVENTORY_SLOTS][64];
    uint32_t next_serial,initialized;
    aw_dropped_item_t dropped[AW_INVENTORY_DROPS];
    /* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66: the instance a slot wears (its serial; 0: a plain copy of EQUIPPED's kind) */
    uint32_t equipped_serial[AW_INVENTORY_SLOTS];
} aw_inventory_state_t;
/* The selected magic item (the original magic menu's item selection; OpenMW
 * InventoryStore::mSelectedEnchantItem). The current enchantment charge of an owned item is in its item row
 * (AW_ITEM_CHARGE); no mark means full charge (OpenMW CellRef charge -1). */
typedef struct {
    char selected[64];
    uint32_t selected_serial;   /* the instance selected (0: a plain copy of SELECTED's kind), SAVE-ITEM-INSTANCES-ONE-PER-KIND-66 */
} aw_magic_state_t;
enum aw_value_kind { AW_GLOBAL, AW_JOURNAL, AW_ITEM };
enum aw_compare { AW_EQ, AW_NE, AW_GT, AW_GE, AW_LT, AW_LE };
typedef struct {char id[64];int32_t value;} aw_value_t;
typedef struct {int quest;int32_t stage,days,milliseconds;} aw_journal_entry_t;
typedef struct {
    /* the globals (AW_GLOBAL) and quest stages (AW_JOURNAL), 32 rows each; the items are in their own table */
    int count[2];aw_value_t values[2][AW_STATE_VALUES];
    aw_items_t items;
    int journal_count;aw_journal_entry_t journal[AW_JOURNAL_ENTRIES];
    aw_harvest_state_t harvest;
    aw_inventory_state_t inventory;
    aw_magic_state_t magic;
} aw_state_t;
extern aw_state_t aw_state;
/* CELL-CHANGES-59 slice 4 (AW-STATE-32-SLOTS-48): the named globals (the engine's "amiwind:..." facts) past the 32
 * AW_GLOBAL slots live in the world change list's named facts (aw_ledger.h), saved with it; aw_save.c sets these
 * (NULL, as in the native tests: a 33rd is refused as before). A fact already there stays there. */
extern int (*aw_state_fact_get)(const char *id,int32_t *out);
extern int (*aw_state_fact_set)(const char *id,int32_t value);
void AW_StateReset(void);
int32_t AW_StateGet(const aw_state_t *state,int kind,const char *id);
int AW_StateSet(aw_state_t *state,int kind,const char *id,int32_t value);
int AW_StateTest(const aw_state_t *state,int kind,const char *id,int comparison,int32_t value);
int AW_JournalAdd(aw_state_t *state,const char *id,int32_t index);
unsigned AW_JournalNotices(void);   /* sJournalEntry notices owed so far (a rising quest index each) */
int AW_ItemAdd(aw_state_t *state,const char *id,int32_t count);
extern void (*aw_item_added)(const char *id,int32_t count);   /* the player's inventory gained ID (aw_mwhost.c) */
extern void (*aw_item_removed)(const char *id);   /* the last ID left the player's inventory (aw_mwhost.c) */
/* DBG-GAME-EVENT-LINES-73 (aw_events.h): the player's count of ID (folded) changed from BEFORE to AFTER, at the one
 * place every count change of the player's items passes (item_set); NULL while dbg events is off (the native tests) */
extern void (*aw_item_count_changed)(const char *id,int32_t before,int32_t after);
/* The item table (INVENTORY-ORIGINAL-LIMITS-61). Count: rows in use; Index: the row of ID (any case), -1 none;
 * Reserve: room for N new kinds made now (rows at 0 count; blocks allocated), so the adds after it cannot fail for
 * room, 0 when memory says no (nothing changed); Append: a raw row at the end (the save decoder; 0 refused);
 * Free: the rows given back (the table empty); Clone: OUT a copy of IN with rows of its own (0 when memory says no:
 * OUT empty). */
int AW_ItemCount(const aw_state_t *state);
int AW_ItemIndex(const aw_state_t *state,const char *id);
int AW_ItemReserve(aw_state_t *state,int kinds);
int AW_ItemAppend(aw_state_t *state,const char *id,int32_t value);
void AW_ItemsFree(aw_state_t *state);
void AW_ItemMark(aw_state_t *state,int i,unsigned flag,float value);
void AW_ItemUnmark(aw_state_t *state,int i,unsigned flag);
int AW_ItemsClone(aw_items_t *out,const aw_items_t *in);
/* The item instances (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66, above). Count and instance I (NULL past the end); Find: the
 * index of SERIAL (-1 none); Copies: how many copies of ROW are instances; Plain: ROW's copies that are not (its value
 * less the instances). Make: an instance of ROW with COUNT copies and the marks FLAGS (its condition and charge), under
 * SERIAL (0: the next serial of the drops' allocator): its index, -1 when ROW or COUNT is bad (more than the plain
 * copies), the serial is taken, or memory says no. Set: mark FLAG on instance I with VALUE; Unmark: clear it; both
 * merge the instance away when no mark is left and nothing (a slot, the selection) names its serial: 1 kept, 2 merged
 * away, 0 bad. Remove: instance I goes (its copies are plain again; the slots and the selection that named it are
 * cleared). Append: a raw instance (the save decoder; 0 refused). Named: 1 when a slot or the selection names SERIAL. */
int AW_ItemInstCount(const aw_state_t *state);
const aw_item_inst_t *AW_ItemInst(const aw_state_t *state,int i);
int AW_ItemInstFind(const aw_state_t *state,uint32_t serial);
int32_t AW_ItemInstCopies(const aw_state_t *state,int row);
int32_t AW_ItemPlain(const aw_state_t *state,int row);
int AW_ItemInstMake(aw_state_t *state,int row,int32_t count,unsigned flags,float condition,float charge,uint32_t serial);
int AW_ItemInstSet(aw_state_t *state,int i,unsigned flag,float value);
int AW_ItemInstUnmark(aw_state_t *state,int i,unsigned flag);
void AW_ItemInstRemove(aw_state_t *state,int i);
int AW_ItemInstAppend(aw_state_t *state,const aw_item_inst_t *inst);
int AW_ItemInstNamed(const aw_state_t *state,uint32_t serial);
void AW_ItemInstSweep(aw_state_t *state);   /* every instance that is a plain copy again (and unnamed) goes */
/* The carried weight (ENCUMBRANCE-INCOMPLETE-61): the running total of count x weight over the weighed rows,
 * changed by every count change (no per-frame sum). aw_item_weight (aw_inventory.c sets it: the item's record, read
 * from memory where it already is; NULL in the native tests: rows stay unweighed) gives a new row its weight;
 * AW_ItemsWeigh weighs every unweighed row and sums the total again exactly (the area load, after the carried
 * items' records were read; a loaded save). */
extern int (*aw_item_weight)(const char *id,float *weight);
/* a loaded save's item table taken over by the game (aw_save.c AW_SaveSpawn): its rows weighed at once (aw_inventory.c
 * sets it: one pass over the item file for many kinds; NULL in the native tests) */
extern void (*aw_save_items_loaded)(void);
float AW_ItemsBurden(const aw_state_t *state);
void AW_ItemsWeigh(aw_state_t *state);
/* why an AW_ItemAdd(state,id,count) would refuse: AW_ITEM_OK, AW_ITEM_FULL (no memory for a row for a new kind),
 * AW_ITEM_TOO_MANY (the count would pass INT32_MAX or below 0), AW_ITEM_BAD_ID. AW_ItemRefusalText: that reason in a
 * few plain words. AW_ItemRoom: 1 when a new kind can be taken now (a row at 0, a free row, or memory for a block). */
enum { AW_ITEM_OK, AW_ITEM_FULL, AW_ITEM_TOO_MANY, AW_ITEM_BAD_ID };
int AW_ItemRoom(const aw_state_t *state);
int AW_ItemRefusal(const aw_state_t *state,const char *id,int32_t count);
/* DBG-GIVE-MONEY-62: the player's gold (the item count of gold_001) never goes past AW_GOLD_MAX. The original and
 * OpenMW 0.51 keep an item count as a signed 32-bit number (components/esm3/cellref.hpp mCount, int32_t), so
 * 2,147,483,647 is the hard limit there; here a gain is added in 32-bit arithmetic on the 68040 (aw_mwhost.c
 * AW_MwscriptPlayerGold: gold + price), so a sale near that limit would wrap below 0 and lose the purse. The cap of
 * 999,999,999 (nine digits) leaves more than a thousand million of headroom for any single gain (a script's AddItem
 * adds at most 65,535 at once, a sale one item's price) and is shown as "999m" in the inventory's count column
 * (AW_InventoryCountText). Every count set on gold_001 (a pick-up, a sale, a script, a save loaded, dbg give money) is
 * held at the cap: a gain past it is kept up to the cap, never refused. */
#define AW_GOLD_ID "gold_001"
#define AW_GOLD_MAX 999999999L
int32_t AW_GoldCap(const char *folded_id,int32_t value);
/* DBG-GOLD-TRANSACTION-LOG-75 (aw_goldlog.c, dbg transactionlog): told every change of the count of a thing the player
 * carries (aw_state's item table, gold_001 among them), at item_set: the one place where such a count changes, which
 * every path's AW_ItemAdd and AW_StateSet passes. ID the thing's (folded) id; BEFORE and AFTER its count; CAUSE the
 * words the path that made the change gave (AW_TX_CAUSE): what happened and the other side where the game knows it (the
 * merchant, the container, the plant, the script), NULL when it gave none; CALLER the address that asked for the change
 * (the caller of AW_ItemAdd, of AW_StateSet or of aw_mwhost.c AW_MwscriptPlayerGold, the first of them on the way;
 * tools/map_pc.py names its function from the build's link map). NULL while the log is off, the default: then no words
 * are made and the game runs as without it (one pointer test per change of an item count, nothing a frame). A load,
 * New Game and the save decoder's rows (AW_ItemAppend) set the count without item_set, as for dbg events: no line. */
extern void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
/* A deal: the changes between the outermost AW_TX_DEAL_OPEN and its AW_TX_DEAL_CLOSE are one exchange (a barter offer,
 * a service paid, a dialogue result's rewards and hand-overs, a potion brewed): aw_tx_deal is told when it opens
 * (OPEN 1, WORDS NULL) and when it closes (OPEN 0, WORDS the close's words: what the deal was and with whom), and the
 * log sums the changes in between up in one line, what the player gave and what he received. A deal opened inside an
 * open one is part of it (its close only counts down). Set by aw_goldlog.c with aw_tx_item; NULL while the log is off. */
extern void (*aw_tx_deal)(int open,const char *words);
/* The path's words for the changes of the player's things it is about to make (a printf format, at most
 * AW_TX_CAUSE_TEXT bytes kept), held until AW_TX_CAUSE_END: every change in between carries them (a take that
 * gives back what did not fit makes two). Used through the macros only, so nothing is formatted while the log is off:
 * AW_TX_CAUSE(("format",values...)); the change; AW_TX_CAUSE_END();, exactly one end for each cause on every way.
 * A cause given inside another (a barter's sale inside the offer, the enchanting inside its service) adds its words
 * after the outer ones ("outer; inner") and its end gives the outer words back. AW_TxFrom: CALLER kept for the next
 * change when no caller is kept yet (AW_MwscriptPlayerGold's own caller), dropped once AW_StateSet has set an item
 * count. AW_TxReset: no words, no deal, no caller (the log switched on).
 * AW_TX_DEAL_OPEN(); the changes; AW_TX_DEAL_CLOSE(("format",values...)); on every way out once opened.
 * tests/test_goldlog.py walks every caller that changes an item count of the player and fails on one that names no
 * cause (or that is not a wrapper whose callers do). */
#define AW_TX_CAUSE_TEXT 256
void AW_TxCause(const char *fmt,...) __attribute__((format(printf,1,2)));
void AW_TxCauseEnd(void);
void AW_TxReset(void);
void AW_TxFrom(unsigned long caller);
void AW_TxDealOpen(void);
void AW_TxDealClose(const char *fmt,...) __attribute__((format(printf,1,2)));
/* a service (a fare, training, a spell, a repair, an enchantment): the deal opened with its cause, closed with the
 * cause's own words (AW_TX_DEAL_OPEN(); AW_TX_CAUSE((...)); the changes; AW_TX_SERVICE_END();) */
void AW_TxDealCloseAsCause(void);
#define AW_TX_CAUSE(words) do{if(aw_tx_item)AW_TxCause words;}while(0)
#define AW_TX_CAUSE_END() do{if(aw_tx_item)AW_TxCauseEnd();}while(0)
#define AW_TX_DEAL_OPEN() do{if(aw_tx_item)AW_TxDealOpen();}while(0)
#define AW_TX_DEAL_CLOSE(words) do{if(aw_tx_item)AW_TxDealClose words;}while(0)
#define AW_TX_SERVICE_END() do{if(aw_tx_item){AW_TxDealCloseAsCause();AW_TxCauseEnd();}}while(0)
const char *AW_ItemRefusalText(const aw_state_t *state,int reason);
/* Enchantment recharge for unpaused or waited seconds (aw_inventory.c sets it). */
extern void (*aw_magic_frame)(float seconds);
/* TORCH-FUEL-29: the held light's burn for unpaused seconds only, never for waited ones (aw_inventory.c sets it). */
extern void (*aw_light_frame)(float seconds);
int AW_CaptainDuties(void);
int AW_CourtyardRingAvailable(void);
int AW_CourtyardTakeRing(void);
#define AW_Papers() AW_StateGet(&aw_state,AW_ITEM,"chargen statssheet")
#define AW_Ring() AW_StateGet(&aw_state,AW_ITEM,"ring_keley")
#define AW_Package() AW_StateGet(&aw_state,AW_ITEM,"bk_a1_1_caiuspackage")
#endif
