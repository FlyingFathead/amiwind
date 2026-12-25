/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef AW_INVENTORY_H
#define AW_INVENTORY_H
/* Dropped items' world models a scene may add to the model table (ITEM-WORLD-MODELS-58): up to
 * AW_INVENTORY_MODELS distinct models, each only while a free slot stays below MAX_MODELS less
 * AW_INVENTORY_KEEP_MODELS (the arena opponent's slot). Every map is built with room for
 * AW_INVENTORY_MODELS_GUARANTEED of them (tools/map_engine_limits.py RUNTIME_MODELS); past that a drop
 * takes what the map leaves free and refuses with "World model table full; kept." when nothing is. */
#define AW_INVENTORY_MODELS 64
#define AW_INVENTORY_MODELS_GUARANTEED 16
#define AW_INVENTORY_KEEP_MODELS 1
/* Placed items (WORLD-OBJECT-PLACEMENT-59, progs/items/placed.awp): the distinct item models a level may load for
 * the items the original placed in its room or its exterior cells (the shared item model table; every row is a
 * reference to one of them, never a copy). Every map is built with this room (tools/map_engine_limits.py
 * RUNTIME_MODELS) and the item-models stage refuses a room or exterior neighbourhood that names more
 * (tools/prepare_item_models.py PLACED_MODELS). */
#define AW_PLACED_MODELS 96
#include "aw_state.h"
enum {AW_INV_ALL,AW_INV_WEAPON,AW_INV_ARMOUR,AW_INV_CLOTHING,AW_INV_POTION,
      AW_INV_INGREDIENT,AW_INV_BOOK,AW_INV_MISC};
enum {AW_SLOT_HELMET,AW_SLOT_CUIRASS,AW_SLOT_GREAVES,AW_SLOT_LPAULDRON,
      AW_SLOT_RPAULDRON,AW_SLOT_LGAUNTLET,AW_SLOT_RGAUNTLET,AW_SLOT_BOOTS,
      AW_SLOT_SHIRT,AW_SLOT_PANTS,AW_SLOT_SKIRT,AW_SLOT_ROBE,AW_SLOT_LRING,
      AW_SLOT_RRING,AW_SLOT_AMULET,AW_SLOT_BELT,AW_SLOT_RIGHT,AW_SLOT_LEFT,
      AW_SLOT_AMMUNITION};
#define AW_INV_EQUIP 1U
#define AW_INV_DROP 2U
#define AW_INV_EQUIP_SUPPORTED 4U
#define AW_INV_SCRIPTED 8U
/* EQUIP-ACTION-REGRESSION-62 (OpenMW 0.51 mwclass/armor.cpp, clothing.cpp canBeEquipped): a piece with a Head part,
 * a piece with a foot part: a beast race cannot wear either (tools/prepare_inventory.py FLAG_BEAST_*) */
#define AW_INV_BEAST_HEAD 128U
#define AW_INV_BEAST_FEET 256U
#define AW_INV_CONSTANT_EFFECT 16U
/* A carried light (catalogue bytes 504..510: burn time, colour; subtype = radius). */
#define AW_INV_LIGHT 32U
/* ALCHEMY-61 (docs/ALCHEMY.md): an ingredient, potion or apparatus row; catalogue bytes 440..495 hold its alchemy block
 * (tools/prepare_alchemy.py) in place of the weapon and armour numbers: u8 kind (AW_ALCHEMY_*), u8 count, u16 0,
 * f32 the apparatus quality, then 8 x (u8 effect, u8 argument, u16 duration, u16 magnitude), little-endian. */
#define AW_INV_ALCHEMY 64U
/* LOCKPICK-OPEN-67, REPAIR-WITH-TOOLS-70 (tools/prepare_security.py): a lockpick, probe or repair tool row. Its subtype
 * is the kind (0 lockpick, 1 probe, 2 repair tool), its health its uses, its armor its quality; read into tool_kind
 * (AW_TOOL_*: the subtype + 1, AW_TOOL_NONE for every other row) and tool_quality (armor 0). A lockpick and a probe are
 * held in the right hand, a repair tool is used from the inventory. */
#define AW_INV_TOOL 512U
enum {AW_TOOL_NONE=0,AW_TOOL_PICK=1,AW_TOOL_PROBE=2,AW_TOOL_REPAIR=3};
/* NIGHT-EYE-DETECT-NO-EFFECT-71 (v0.0.72, tools/prepare_inventory.py FLAG_KEY): a key, as Detect Key finds it (OpenMW
 * mwclass/misc.cpp isKey): a misc item whose record has the key flag (MCDT flags & 1), or one a placed lock in the
 * master the catalogue is made from names as its key (the game's loader sets the flag on those, mwworld/esmstore.cpp
 * 599-605). A misc row only. */
#define AW_INV_KEY 1024U
/* ENCHANTING-61: a soul gem (OpenMW 0.53 mwclass/misc.cpp isSoulGem: a misc item whose id starts with "misc_soulgem",
 * any case). Never in the catalogue: aw_inventory.c sets it on the row it reads, from the id (an older catalogue reads
 * the same). A soul gem is used from the inventory (AW_INV_USABLE_KIND): aw_soulgem.c. */
#define AW_INV_SOUL_GEM 2048U
#define AW_INV_ALCHEMY_EFFECTS 8
#define AW_ALCHEMY_NO_EFFECT 0xFF
enum {AW_ALCHEMY_NOT=0,AW_ALCHEMY_INGREDIENT=1,AW_ALCHEMY_POTION=2,AW_ALCHEMY_APPARATUS=3};
/* one effect of an ingredient or a potion: the effect number (AW_ALCHEMY_NO_EFFECT: an empty ingredient slot), the
 * attribute or skill it names (0xFF none), a potion's duration and magnitude (0 for an ingredient's) */
typedef struct {unsigned char effect,arg;unsigned short duration,magnitude;} aw_alchemy_effect_t;
/* The debug torch (test only), the maintainer's preview-stage request (17 October 2026): the
 * original torch (LIGH "torch") as one catalogue row that never burns out; given once when the
 * player leaves the census office while aw_debug_torch is 1 (the builder's game config, on until
 * the final game). Not an original item. */
#define AW_DEBUG_TORCH_ID "aw_debug_torch"
#define AW_DEBUG_TORCH_GRANTED "amiwind:debug_torch:granted"
/* The light burn time that never runs out: -1, as OpenMW 0.51 apps/openmw/mwmechanics/actors.cpp
 * ("-1 is infinite light source") treats a held light's remaining time. */
#define AW_LIGHT_INFINITE (-1)
typedef struct {
    char id[64],name[96],model[64],icon[64],enchantment[64],script[64];
    uint32_t slots,flags;
    int category,subtype,value;
    float weight;
    int weapon,weapon_skill,damage[6],shield_class,armor_skill_base;
    float reach,speed,health,armor;
    /* Catalogue bytes 496..: 0 none, else the ENDT type + 1 (AW_ENCH_*), and the
     * maximum charge (OpenMW getEnchantmentCharge, computed by the builder). */
    int enchant_kind;
    float charge_max;
    /* AW_INV_LIGHT rows: burn time in seconds (AW_LIGHT_INFINITE = never runs out; 0 = a light already burnt out,
     * LIGHT-TIME-ZERO-BURNT-OUT-73), radius, colour. */
    int light_time,light_radius;
    /* the record's enchantment points (bytes 504..505 of a row that is not a light): what Enchanting can put on it */
    int enchant_capacity;
    /* a weapon's WPDT flags (catalogue byte 506, RESIST-NORMAL-WEAPONS-61): 1 magical, 2 silver; 0 in older catalogues */
    int weapon_flags;
    unsigned char light_colour[3];
    /* AW_INV_LIGHT rows, catalogue byte 511 (v0.0.61, HELD-LIGHT-OWN-MODEL-61): 0 in older catalogues, else
     * AW_LIGHT_FLAGS_SET with AW_LIGHT_FLICKER (the record flickers or pulses) and AW_LIGHT_FIRE (a flame) */
    int light_flags;
    /* AW_INV_ALCHEMY rows (ALCHEMY-61): the kind (AW_ALCHEMY_*), the effects (an ingredient's 4 slots, a potion's
     * list) and an apparatus' quality (its type is SUBTYPE: 0 mortar and pestle, 1 alembic, 2 calcinator, 3 retort);
     * a made potion (aw_made_N, Alchemy) has up to 8 effects */
    unsigned char alchemy_kind,alchemy_count;
    aw_alchemy_effect_t alchemy[AW_INV_ALCHEMY_EFFECTS];
    float apparatus_quality;
    /* AW_INV_TOOL rows: AW_TOOL_* (AW_TOOL_NONE for any other row) and the tool's quality; its uses are HEALTH (a
     * copy's uses left: its condition share of them, as a weapon's condition) */
    int tool_kind;
    float tool_quality;
} aw_inventory_item_t;
#define AW_LIGHT_FLAGS_SET 0x80
#define AW_LIGHT_FLICKER 1
#define AW_LIGHT_FIRE 2
enum {AW_ENCH_NONE,AW_ENCH_ONCE,AW_ENCH_STRIKES,AW_ENCH_USED,AW_ENCH_CONSTANT};
/* Selected magic item and enchantment charge (aw_magic_state_t). Pure rules:
 * select only an owned Cast Once / Cast When Used item (OpenMW SpellModel);
 * charge is full unless recorded; recharge only When Used / When Strikes
 * items, by fMagicItemRechargePerSecond per second (OpenMW recharge.cpp). */
int AW_MagicSelectable(const aw_inventory_item_t *);
int AW_MagicSelect(aw_state_t *,const aw_inventory_item_t *);
void AW_MagicClear(aw_state_t *);
float AW_MagicCharge(const aw_state_t *,const aw_inventory_item_t *);
int AW_MagicSetCharge(aw_state_t *,const aw_inventory_item_t *,float);
int AW_MagicRecharge(aw_state_t *,const aw_inventory_item_t *,float seconds,float rate);
float AW_InventoryCondition(const char *id);
int AW_InventorySetCondition(const char *id,float condition);
/* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66 (aw_state.h, the item instances): the condition of the copy SLOT wears (its
 * instance's, else its kind's plain copies'; 1 when the slot is empty), and that copy's condition set (a blow, a
 * repair): on its own instance when the kind has more copies, so the others keep theirs; on the kind when it is the one
 * copy. 1 done, 0 nothing worn or a bad value. Pure (a state pointer, no catalogue read). */
float AW_InventorySlotCondition(const aw_state_t *,int slot);
int AW_InventorySlotSetCondition(aw_state_t *,int slot,float condition);
/* REPAIR-ROW-CONDITION-POINT-LOST-73: a copy's condition in whole points, SHARE (0..1) of HEALTH, rounded as the item's
 * information shows it (the share is a float: 0.9 x 2000 reads 1799.99998, which is 1800); 0 for a bad share or health.
 * The original keeps whole points on the item (OpenMW's CellRef health). Pure. */
int AW_InventoryConditionPoints(float share,float health);
/* Pure rules (debug torch): the remaining burn time of a carried light after seconds of use
 * (AW_LIGHT_INFINITE stays infinite; else it counts down to 0, as OpenMW's held light); and the
 * one-time grant: 1 = given now, 0 = switched off, given before, or no room (state unchanged). */
float AW_LightBurn(const aw_inventory_item_t *,float remaining,float seconds);
/* TORCH-FUEL-29: the light held in the left hand burns down while it is lit, as the original's (OpenMW 0.53
 * apps/openmw/mwmechanics/actors.cpp updateEquippedLight: the player's light only, while it is shown in the hand and the
 * game is not paused; at 0 one is taken from the inventory and the hand is empty; a time of -1 never runs out). Its time
 * left is the worn copy's condition mark as a share of the record's burn time (OpenMW keeps it in the same field as a
 * weapon's health, CellRef charge; no mark = the record's full time), so it is saved, dropped and picked up with the
 * light, and the kind's other copies keep theirs (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66). Pure (a state pointer, the
 * catalogue row given).
 * AW_InventoryLightLeft: the seconds ITEM, held in the left hand, has left (AW_LIGHT_INFINITE when it never runs out),
 * 0 when it is not the light held there.
 * AW_InventoryLightBurn: SECONDS of it burnt: 1 it still burns (or never runs out), 0 it burnt out now (that copy
 * taken from the inventory, the left hand emptied, its script told as an unequip), -1 it is not the light held there.
 * A record time of 0 is a light already burnt out (LIGHT-TIME-ZERO-BURNT-OUT-73; UESP Morrowind:Lights, OpenMW: only -1
 * never runs out): it has 0 left and goes at its first burn.
 * AW_InventoryLightOut (PLAYER-LIGHT-WATER-NOT-OUT-73): ITEM, held in the left hand, goes out now (the water, or burnt
 * out): its copy taken from the inventory and the left hand emptied as above, whatever its time (a light of -1 too: the
 * original's water check is outside the time's); 0 done, -1 it is not the light held there, 1 it is the debug torch,
 * which never goes out (DEBUG-TORCH-OUT-IN-WATER-73: not by its time, not in the water; nothing changed). */
float AW_InventoryLightLeft(const aw_state_t *,const aw_inventory_item_t *item);
int AW_InventoryLightBurn(aw_state_t *,const aw_inventory_item_t *item,float seconds);
int AW_InventoryLightOut(aw_state_t *,const aw_inventory_item_t *item);
/* aw_debug_torch.c: 1 while the light held in the left hand is lit now (aw_torch.c AW_TorchHeldLit: shown in the hand,
 * not put out with V, not put away by magic or a two-handed weapon); NULL in fixtures */
extern int (*aw_inventory_light_lit)(void);
int AW_DebugTorchGrant(aw_state_t *,int enabled);
/* aw_debug_torch.c: the aw_debug_torch switch, the census-exit grant and the lit torch. */
void AW_DebugTorchInit(void);
/* dbg torch / dbg give dbgtorch / dbg give debugtorch (TORCH-HIDES-HELM-62): one more debug torch, with a message */
void AW_DebugTorchGive(void);
int AW_MagicSelectedItem(aw_inventory_item_t *out);
void AW_MagicFrame(float seconds);
float AW_MagicRechargeRate(void);
/* Pure transactional rules. A failed operation leaves all state unchanged.
 * Placement must already have passed the world's trace/model admission. */
/* Equipment rules (pure; aw_inventory.c): an armour type's slot (-1 unknown); the slot a new item clears (a two-handed
 * weapon and a shield exclude each other; -1 none); an equipment slot's armour hit slot (aw_combat.h order; -1 none).
 * Weapon = 1 + the original type, two-handed: 2 long blade, 4 blunt, 5 staff, 6 spear, 8 axe (OpenMW weapontype.hpp). */
#define AW_INV_TWO_HANDED(weapon) ((weapon)==3 || (weapon)==5 || (weapon)==6 || (weapon)==7 || (weapon)==9 || \
                                   (weapon)==10 || (weapon)==11)
/* Ranged weapons (FIRST-PERSON-WEAPONS-56): weapon = 1 + the type, bow 10, crossbow 11, thrown 12. Held, drawn and shown
 * in both views; their shot waits for ranged combat (no melee strike with them). */
#define AW_INV_RANGED(weapon) ((weapon)>=10 && (weapon)<=12)
int AW_InventoryArmourSlot(int type);
int AW_InventoryEquipConflict(const aw_inventory_item_t *item,const aw_inventory_item_t *right,const aw_inventory_item_t *left);
int AW_InventoryHitSlot(int slot);
/* The equipped right-hand weapon's original type (WPDT 0..8: short blade, long blade one- and two-handed, blunt one-
 * and two-handed (close and wide), spear, axe one- and two-handed), -1 when the hand is empty (hand to hand). For the
 * hand driver and the player body's group picker (v054-animcover). */
int AW_InventoryEquippedWeaponType(void);
/* The catalogue row of what a hand (AW_SLOT_RIGHT / AW_SLOT_LEFT) of the player holds, for AW_InventoryEquip's conflict
 * rule (set by AW_InventoryInit to AW_InventoryEquippedItem; NULL: no conflict rule, the pure fixtures). */
extern int (*aw_inventory_hand_item)(int slot,aw_inventory_item_t *out);
/* dbg give weapons (DBG-GIVE-WEAPONS-59): the weapon kit the builder chose from the game's records
 * (inventory/weapon-kit.txt, tools/prepare_weapon_kit.py), read on the command only, nothing resident. A row: the
 * item's catalogue id, how many, its kind (W melee, R bow or crossbow, T thrown, A arrows or bolts, S shield), a type
 * label, its name and ten stats as the builder wrote them ("-": not for this kind): chop, slash, thrust (bow,
 * crossbow, thrown and ammunition: chop = their damage), speed, reach, weight, value, health, enchantment points,
 * armour. Pure rules: parse the file (rows, -1 when malformed); the new item kinds the kit needs (-1 when a count
 * would overflow); give it all or nothing (1 given, 0 refused with the state unchanged); one row's console lines,
 * "label value" tokens wrapped so no line is longer than WIDTH (a single token longer than WIDTH stands alone), the
 * last token `equip "ID"` (equippable now) or `carry "ID"` (the lines, -1 when OUT is too small). AW_ConsoleWidth
 * (aw_console.c): the console's characters per line. */
int AW_ConsoleWidth(void);
#define AW_WEAPON_KIT_ROWS 20
#define AW_WEAPON_KIT_STATS 10
typedef struct {
    char id[64],type[24],name[48],stat[AW_WEAPON_KIT_STATS][12];
    int count;char kind;
} aw_kit_row_t;
int AW_WeaponKitParse(const char *text,int length,aw_kit_row_t *rows,int max);
int AW_WeaponKitNeeds(const aw_state_t *,const aw_kit_row_t *rows,int n);
int AW_WeaponKitGrant(aw_state_t *,const aw_kit_row_t *rows,int n);
int AW_WeaponKitLines(const aw_kit_row_t *row,int equippable,int width,char *out,int size);
/* dbg weapon / dbg gear (WEAPONS-57, aw_gearbox.c): the console-font list box over the item catalogue, read when it
 * opens and freed when it closes. Pure rules: the box a row belongs in (weapons and shields; armour and clothing), its
 * order (by type, then the name) and its line ("Long blade 2H     Steel Claymore", "(carry only)" when this engine
 * does not equip it yet); -1 for a row of neither box. */
enum {AW_GEARBOX_NONE,AW_GEARBOX_WEAPON,AW_GEARBOX_GEAR};
int AW_GearBoxKind(const aw_inventory_item_t *it);
int AW_GearBoxOrder(const aw_inventory_item_t *it);
int AW_GearBoxLabel(const aw_inventory_item_t *it,char *out,int size);
/* DBG-GIVE-MONEY-62: COUNT in at most four characters for the inventory's count column (OpenMW getCountString, small
 * text: 9999, then 10k, 1m, 1b); the length, -1 when OUT holds fewer than 6 bytes */
int AW_InventoryCountText(long count,char *out,int size);
/* INVENTORY-DOUBLECLICK-62: the inventory window's double-click on a row and its count box (pure). The original and
 * OpenMW 0.51 equip or use an item dropped on the character picture (mwgui/inventorywindow.cpp onAvatarClicked,
 * useItem) and ask the count of a stack in a box with a slider and a number field (countdialog.cpp: 1 to the stack,
 * OK and Cancel); here a double-click does the use key's action at once on one item (INVENTORY-USE-NO-RESULT-NOTICE-72:
 * equips or takes off what can be worn, drinks a potion, eats an ingredient, reads a book, casts a Cast Once scroll,
 * opens the alchemy window for an apparatus), and the right button's "Drink..." / "Eat..." asks how many of a stack in
 * a box with OK and Cancel, the slider and the number field (from 1; OpenMW starts its count box at the whole stack,
 * this one starts at one so a stack is never used up by accident). DoubleClick: 1 when ROW was clicked at NOW
 * within AW_INV_DOUBLE_CLICK_SECONDS of the click on LAST_ROW at LAST_TIME. SliderCount: the count (1..MAX) at X on a
 * rail from RAIL_X, RAIL_W pixels wide; SliderX: where COUNT sits on it. CountType: the number field after KEY (a
 * digit, or '\b' Backspace) from COUNT; FRESH: the field is still the opening value, which a digit replaces; 0 =
 * empty, at most MAX. */
#define AW_INV_DOUBLE_CLICK_SECONDS 0.5
int AW_InventoryDoubleClick(int last_row,double last_time,int row,double now);
int AW_InventorySliderCount(int x,int rail_x,int rail_w,int max);
int AW_InventorySliderX(int count,int rail_x,int rail_w,int max);
int AW_InventoryCountType(int count,int fresh,int key,int max);
/* Every catalogue row in file order through EACH (CTX); the rows read, -1 when the catalogue cannot be read. */
int AW_InventoryScan(void (*each)(void *ctx,const aw_inventory_item_t *it),void *ctx);
/* dbg weapon / dbg gear: open the box (KIND AW_GEARBOX_*); 0 when it cannot open now. */
int AW_GearBoxOpen(int kind);
/* DBG-GIVE-MONEY-62 (aw_gearbox.c): dbg give alone, the box of every catalogue item (name, id dimmer, kinds as groups),
 * then the count box for the item chosen; 0 when it cannot open now. AW_InventoryGive (aw_inventory.c): COUNT of
 * catalogue item ID to the player with a message (gold held at AW_GOLD_MAX); 1 given. dbg give money|coin|rich [N]: N
 * gold, default AW_GIVE_MONEY_DEFAULT. */
#define AW_GIVE_MONEY_DEFAULT 1000000L
#define AW_GIVE_ITEMS_MAX 99999L
int AW_GiveBoxOpen(void);
int AW_GiveCountBoxOpen(void);
int AW_InventoryGive(const char *id,long count);
int AW_InventoryEquipped(const aw_state_t *,const char *id);
int AW_InventoryEquipSlot(aw_state_t *,const aw_inventory_item_t *,int slot);
int AW_InventoryEquip(aw_state_t *,const aw_inventory_item_t *);
int AW_InventoryUnequip(aw_state_t *,const char *id);
int AW_InventoryDrop(aw_state_t *,const aw_inventory_item_t *,int32_t count,
                     const char *scene,const float position[3],float yaw);
int AW_InventoryPickup(aw_state_t *,int drop);
/* the subtitle of a refused pickup, naming the limit that refused it (COLLECT-CAPACITY-REJECTED-60) */
void AW_InventoryRefused(const char *name,const char *id,int32_t count);
/* CELL-CHANGES-59 (aw_ledger_drops.c): the same rules on the world change list (aw_ledger.h). A drop: COUNT leaves
 * the inventory and a row (key bit 30 + the next serial, DROPPED) lies at AT / WHERE, POSITION (the place's units,
 * aw_ledger.h), YAW; the row's key, 0 when refused (nothing changed). A pickup: the row's items come back and the row
 * goes; 0 when refused. An older save's dropped[] (keyed by map name) moves onto the list as SCENE rows; returns how
 * many moved. */
struct aw_ledger_s;
uint32_t AW_LedgerDrop(aw_state_t *,struct aw_ledger_s *,const aw_inventory_item_t *,int32_t count,
                       int at,int32_t where,const float position[3],float yaw);
int AW_LedgerPickup(aw_state_t *,struct aw_ledger_s *,uint32_t key);
int AW_LedgerAdoptDrops(aw_state_t *,struct aw_ledger_s *);
/* v0.0.62 (MWSCRIPT-PLACE-OBJECTS-62): an item a script placed: a drop row of ID (COUNT, at AT / WHERE, POSITION, YAW)
 * with the next serial and nothing taken from the inventory; its key, 0 when refused. */
uint32_t AW_LedgerPlaceItem(aw_state_t *,struct aw_ledger_s *,const char *id,int32_t count,
                            int at,int32_t where,const float position[3],float yaw);
/* The same from the engine (aw_inventory.c): ID must be a carried item of the catalogue with a model; the row is shown
 * at once when its place is on this map. 1 placed, 0 refused (no world change list, an unknown item, no room). */
int AW_InventoryPlace(const char *id,int at,int32_t where,const float game[3],float yaw);
/* Declarations remain visible to pure-rule/UI fixtures; the implementation
 * switch changes linked code, never the callable ABI. */
/* Ordered ASCII case-insensitive comparison; unlike Quake equality helpers. */
int AW_InventoryCompare(const char *,const char *);
int AW_InventoryRead(const char *,aw_inventory_item_t *);
/* INVENTORY-ORIGINAL-LIMITS-61: every carried kind's record (count above 0) to ROW with its item row and its row in
 * the item file (NULL record when none; file row -1 when it did not come from the pass): for more than 8 kinds one
 * pass over the item file (ids compared before a row is parsed), else the records in memory or one search each; the
 * number handed over, -1 when memory says no. ReadRow: one record by its file row (no search). The hooks: the same for
 * the inventory window (NULL in the window's native fixtures: one read per kind). */
int AW_InventoryCarried(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx);
int AW_InventoryReadRow(int file_row,aw_inventory_item_t *out);
extern int (*aw_inventory_carried)(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx);
extern int (*aw_inventory_read_row)(int file_row,aw_inventory_item_t *out);
/* several reads in a row share one open of the item file (TRADEHOUSE-LONG-FRAME-59): Begin, the reads, End */
void AW_InventoryBatchBegin(void);
void AW_InventoryBatchEnd(void);
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out);
/* STEAL-WITNESSED-NO-CRIME-61: COUNT of ID (VALUE each) taken from OWNER (a faction when FACTION): an owned placed
 * item or an owned container's content; set by aw_crime.c (NULL: no crime layer) */
extern void (*aw_inventory_theft)(const char *owner,int faction,const char *id,int count,int value);
/* OWNED-FACTION-RANK-GLOBAL-IGNORED-67 (aw_crime.c sets it; NULL, the tools' tests: every owner holds): 1 while OWNER (a
 * faction when FACTION) holds what it owns against the player, 0 when it is the player's to take, open or pick (OpenMW
 * 0.53 isOwned): a member at or above RANK (the rank the placement asks, 0 any member), or GLOBAL ("" none) non-zero.
 * Asked by the takes, the aim's red hint (an owned row in a loaded area only, no file read) and the door owners. */
extern int (*aw_owner_holds)(const char *owner,int faction,int rank,const char *global);
int AW_InventoryCanEquip(const aw_inventory_item_t *item);
void AW_InventoryInit(void);
void AW_InventoryGrantCommand(void);
const char *AW_InventoryDropReason(void);
int AW_InventoryBootstrap(void);
int AW_InventoryDropHere(const aw_inventory_item_t *,int32_t count);
int AW_InventoryUse(void);
const char *AW_InventoryHint(void);
/* ALCHEMY-61 (aw_alchemy.c sets them; NULL in the fixtures: nothing to use): a carried potion is drunk, an ingredient
 * eaten, an apparatus opens the alchemy window, from the inventory window's use or "aw_inventory use ID"; the result
 * 1 done, 2 the alchemy window opens once the inventory window has closed (aw_worldui_alchemy_open), 0 not usable now.
 * aw_inventory_command: the inventory command's alchemy words first (1 handled). */
extern int (*aw_inventory_use)(const aw_inventory_item_t *it);
extern int (*aw_inventory_command)(void);
/* the same two for the inventory window (aw_worldui.c defines them, so its fixtures link without aw_inventory.c) */
extern int (*aw_worldui_use)(const aw_inventory_item_t *it);
/* MWSCRIPT-GAP-FUNCTIONS-62: the item's script around its equipping (aw_mwhost.c; phase 0 before: 1 = its
 * PCSkipEquip takes the equipping; phase 1 after it was worn: OnPCEquip set; phase 2 after it was taken off: OnPCEquip
 * 0, as OpenMW 0.51 InventoryStore::unequipSlot). SCRIPTED-ITEMS-IN-PLAY-70: phase 3 (AW_EQUIP_SCRIPT_BOOK), a book or
 * scroll used from the window (Read, or a Cast Once scroll's Use) before it is read or cast: 1 = its PCSkipEquip takes
 * the use (OnPCEquip set, nothing read or cast, the window stays), 0 = it is read or cast (OnPCEquip 0, then PCSkipEquip
 * 1: OpenMW 0.53 mwgui/inventorywindow.cpp useItem, a book's OnPCEquip is never set by its use) */
#define AW_EQUIP_SCRIPT_BOOK 3
extern int (*aw_worldui_equip_script)(const aw_inventory_item_t *it,int phase);
/* the same hook for the console's aw_inventory equip / unequip (aw_inventory.c defines it, aw_mwhost.c sets it;
 * MWSCRIPT-UNPLACED-RECORD-SCRIPTS-61) */
extern int (*aw_inventory_equip_script)(const aw_inventory_item_t *it,int phase);
/* SCRIPTED-ITEMS-IN-PLAY-70 (aw_inventory.c defines it, aw_mwhost.c sets it; NULL in the fixtures): item ID left an
 * equipment slot of S with its copies still carried, whatever took it off: another item into the slot, the two-handed
 * weapon and the shield, the rings' turn, Unequip, a drop of the worn copy. Its script's OnPCEquip reads 0 from then on
 * (OpenMW 0.53 mwworld/inventorystore.cpp unequipSlot, which every one of those routes goes through). A script's
 * RemoveItem of the last copy does not call it (remove() empties the slot with no copy left: unequipSlot skips the
 * script then). */
extern void (*aw_inventory_slot_left)(aw_state_t *s,const char *id);
extern void (*aw_worldui_alchemy_open)(void);
/* MADE-ITEM-NO-PICTURE-62: the id whose picture the inventory row shows (a made item's base item; aw_alchemy.c) */
extern const char *(*aw_worldui_icon_id)(const char *id);
/* a row that can be used: a potion, an ingredient or an apparatus, and (REPAIR-WITH-TOOLS-70) a repair tool, whose use
 * opens the repair list (OpenMW 0.53 mwclass/repair.cpp use: ActionRepair), and (ENCHANTING-61) a soul gem, whose use
 * asks what to do with its soul (mwclass/misc.cpp use: ActionSoulgem; aw_soulgem.c) */
#define AW_INV_USABLE_KIND(it) ((((it)->flags&AW_INV_ALCHEMY) && (it)->alchemy_kind>=AW_ALCHEMY_INGREDIENT && \
                                 (it)->alchemy_kind<=AW_ALCHEMY_APPARATUS) || \
                                (((it)->flags&AW_INV_TOOL) && (it)->tool_kind==AW_TOOL_REPAIR) || \
                                ((it)->flags&AW_INV_SOUL_GEM))
/* the carried row's use: 1 when IT is a usable kind and aw_inventory_use is set */
int AW_InventoryUsable(const aw_inventory_item_t *it);
/* INVENTORY-EQUIP-HINTS-67 (EQUIP-ACTION-REGRESSION-62, SCROLL-CAST-64): the one action the inventory window offers for
 * a carried item, from its catalogue row (pure): Equip or Unequip (WORN) for every class that is worn, wielded or held
 * (the catalogue's flag 1: weapons, armour, clothing, rings and amulets, carried lights), Cast for a Cast Once item (a
 * scroll: the cast uses it up), Use for a potion, an ingredient or an apparatus, Read for any other book; NONE for the
 * rest. The use key, the double-click, the key line and the information box all take it from here. Word: the label the
 * window shows (the original's sEquip, sUnequip, sUse), NULL for NONE. */
enum {AW_INV_ACT_NONE,AW_INV_ACT_EQUIP,AW_INV_ACT_UNEQUIP,AW_INV_ACT_USE,AW_INV_ACT_CAST,AW_INV_ACT_READ};
int AW_InventoryItemAction(const aw_inventory_item_t *it,int worn);
const char *AW_InventoryActionWord(int action);
/* SCROLL-CAST-64: the inventory window's Use on a Cast Once item (aw_cast.c sets it; aw_worldui.c defines it, NULL in
 * the fixtures: not cast): the enchantment cast as the original casts a magic item (no roll, the item used up, Self on
 * the player, Touch on the actor in reach, Target as a bolt); 1 cast, 0 refused with its own message */
extern int (*aw_worldui_cast)(const aw_inventory_item_t *it);
/* DBG-GIVE-SPELL-67: dbg give spell [ID / all / list [N]] (aw_cast.c sets it; aw_inventory.c defines it and routes the
 * words to it): FIRST is the console argument after "spell". No argument: the list box of the game's spells and
 * powers (Enter: learn one); ID: that one; all: every one; list [N]: page N of the list on the console. */
extern void (*aw_inventory_give_spell)(int first);
/* The focus box (FOCUS-BOX-58): the aimed ground item within the activation distance, its name and the box's
 * "Weight: x" and "Value: y" lines; owned 1 when taking it would be theft. 0 when no item is aimed at. */
int AW_InventoryFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned);
/* LOOT-WINDOW-ITEM-PROPERTIES-60: "Long blade  Weight 4  Value 1  Condition 300" for item ID within COLUMNS characters
 * (the short words when the full ones do not fit); one catalogue read per new ID. 0 when the item is unknown. */
int AW_InventoryPropertiesLine(const char *id,int columns,char *out,int size);
float AW_ActivateDistance(void);
/* FOCUS-NPC-OVERRIDES-ITEM-62: how far along the view ray (map units from the eye) the item the use key would take or
 * open lies: a drop, a placed item or a container within the activation distance; -1 when none */
float AW_InventoryAimDistance(void);
/* PLANT-BOX-AIM-69: 1 when what the last AW_InventoryAimDistance aimed at is a container aimed by its measured box (a
 * plant's box is far coarser than its leaves) and the view-ray point DISTANCE map units from the eye lies inside that
 * box: what the ray meets there (a person, a door, a plant to pick) stands in it, and the box gives way to it
 * (aw_scene.c focus_kind, aw_activate.h AW_PlantFirst) */
int AW_PlacedAimHolds(float distance);
/* The same for things placed in the loaded room (id1/focus.awf): items with weight and value, actors and doors with
 * their name only (empty lines). */
int AW_PlacedFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned);
/* FOCUS-BOX-NO-TRAPPED-WORD-75: the lock and trap of the container of AW_PlacedFocus's last answer: bit 1 locked
 * (*LEVEL its level), bit 2 its trap armed; 0 after an item, a door, an unlocked untrapped container or a 0 answer. The
 * AmiWind name-label style shows them below the view (aw_scene.c AW_SceneDraw). */
int AW_PlacedFocusState(int *level);
/* and its status line of FLAGS (bit 1 locked at LEVEL, bit 2 trapped; a door's as aw_hinged_door.c AW_DoorFocus gives
 * them): "Locked, level 50", "Trapped", "Locked, level 50, trapped" (GMST sLocked, sTrapped; "Locked" alone for a lock
 * of no level); 1 when LINE holds something */
int AW_FocusStateLine(int flags,int level,char *line,int size);
/* STEAL-PROMPT-58: "E: Take" or "E: Steal" (*steal 1) for the aimed takeable item; 0 for none. */
int AW_ItemPrompt(char *line,int size,int *steal);
/* CORPSE-LOOT-60 (aw_corpse.c): a dead actor in reach under the crosshair: "E: Search" in LINE and its name; E opens
 * its inventory in the container strip (1 when used). Hooks, set by AW_CorpseInit (NULL in the tools' tests). */
extern int (*aw_corpse_prompt)(char *line,int size,const char **name);
extern int (*aw_corpse_use)(void);
void AW_CorpseInit(void);
/* aw_placed body: the nearest dead actor in this place: the view turned onto it from where the player stands, then
 * opened as E would (the prompt's aim test first); for in-game checks */
void AW_CorpseCommand(void);
/* CONTAINER-LEVELLED-CONTENTS-60: the list code the levelled entries are rolled with (AW_CorpseInit sets the CHIM
 * actor table's), the player's level for it, the session seed (0: from the clock), the rolls and items given. */
extern int (*aw_levelled_valid)(const unsigned char *s,unsigned long bytes,unsigned items);
extern int (*aw_levelled_pick)(const unsigned char *s,unsigned index,int level,unsigned *state);
extern int (*aw_levelled_level)(void);
extern unsigned aw_levelled_seed;
extern unsigned long aw_levelled_rolls,aw_levelled_items;
/* The book reader's entry (NULL until it exists): opens the readable book placed as REFERENCE; 1 when it opened. */
extern int (*aw_book_reader)(unsigned reference);
/* EQUIP-ACTION-REGRESSION-62: NULL when the player's race may wear IT; else the game's message key (sNotifyMessage13
 * a piece over the head, 14 armour on the feet, 15 clothing on the feet). BEAST: a beast race. Pure. */
const char *AW_InventoryBeastRefusal(const aw_inventory_item_t *it,int beast);
/* "is the player a beast race" (set by the engine; NULL in the fixtures: not a beast) */
extern int (*aw_inventory_player_beast)(void);
/* the game text key of the last AW_InventoryCanEquip refusal with a message of the original (NULL none) */
const char *AW_InventoryEquipRefusal(void);
/* EQUIP-ACTION-REGRESSION-62 (item classes): a carried book or scroll read from the inventory window (aw_reader.c sets
 * it; aw_worldui.c defines it, NULL in the fixtures: no Read). 1 when the reader opened. */
extern int (*aw_worldui_read)(const char *id);
/* BOOK-READ-IN-COMBAT-70 (v0.0.70): 1 while the player is in a fight (aw_reader.c sets it to aw_combat.c
 * AW_PlayerInCombat; aw_worldui.c defines it, NULL in the fixtures: never in a fight). A carried book or scroll is not
 * read then: the window says the game's sInventoryMessage4 and stays open (OpenMW 0.53 mwworld/actionread.cpp 30-38);
 * a book that lies in the world is still read (its reader is aw_reader.c book_open, which does not ask). */
extern int (*aw_worldui_in_combat)(void);
/* SOUND PARITY (DBG-WINDOW-TARGETS-73, v0.0.73): IT's up (UP 1) or down (UP 0) sound, the SOUN record id OpenMW 0.51
 * plays for it (mwclass/<kind>.cpp getUpSoundId and getDownSoundId; aw_inventory.c names the lines); NULL when the row
 * says too little (a weapon row without its type). Pure. */
const char *AW_InventoryItemSound(const aw_inventory_item_t *it,int up);
/* the inventory window's sound by its SOUN id, as OpenMW's WindowManager::playSound (aw_mwhost.c sets it: the row the
 * script stage interned, tools/mwscript/objectsound.py ENGINE_SOUNDS; aw_worldui.c defines it, NULL in the fixtures):
 * 1 played, 0 not (no such row in this build's table, no converted file, the scripts not loaded) */
extern int (*aw_worldui_sound)(const char *id);
/* BOOK-READER-58: the placed book's record id (FOCUS id, 33 bytes) and ownership; 1 when it is in the focus table. */
int AW_PlacedBook(unsigned reference,char *id,int *owned);
/* BOOK-READER-58: take the placed item REFERENCE as E on it would (owned: stolen); 1 when taken or refused. */
int AW_PlacedTake(unsigned reference);
/* aw_placed aim (PLACED-PIT-AXE-NO-FOCUS-61): the focus rows near the eye and what the aim test makes of each. */
void AW_PlacedAimReport(void);
/* WANDER-DOOR-RULE-66 (the residents' door rule, aw_ambient.c): the load doors of the place the focus table holds (the
 * room, or the 3 x 3 exterior cells around the player), at their references' positions as the original places them.
 * AW_PlacedDoors: how many (0 while the table is not this map's) and in SHIFT what to add to each position (a room's
 * shift; 0 outdoors); AW_PlacedDoorAt: door I's position (this map's units, before SHIFT) and its reference, NULL when
 * I is out of range. A list of indices kept with the rows, so a check passes over the doors alone. */
int AW_PlacedDoors(float shift[3]);
const float *AW_PlacedDoorAt(int i,unsigned *reference);
/* WORLD-OBJECT-PLACEMENT-59: the placed item list (progs/items/placed.awp) is read with the focus rows; each row the
 * map does not draw itself is offered to aw_placed_admit (aw_placed.c: returns its drawn index + 1, 0 when it is not
 * drawn); aw_placed_begin forgets the drawn set and returns 0 when nothing is to be drawn. NULL: nothing is. */
extern int (*aw_placed_begin)(void);
extern int (*aw_placed_admit)(unsigned reference,const char *stem,const float local[3],const float angles[3],float scale);
/* PLACED-PIT-AXE-NO-FOCUS-61 (aw_placed.c): where the view ray from EYE along the unit vector DIR meets the model of
 * the drawn placed row DRAWN (its admit number), as a distance along the ray; -1 when it misses. NULL: not asked. */
extern float (*aw_placed_ray)(int drawn,const float *eye,const float *dir);
/* ROOM-OBJECTS-MISSING-62 (aw_placed.c: chim_room.c ChimRoom_RayRef): where the view ray meets the drawn placement box
 * of a room's container REFERENCE, a distance along the ray; -1 when it misses. NULL: the reference point test only. */
extern float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir);
/* Once per client frame (aw_placed.c): read the focus table again when the map or exterior cell changed; 1 outdoors. */
int AW_PlacedRefresh(void);
/* What the last read of the placed list saw: keys read (negative outdoors), rows, rows with no item row in the focus
 * table, rows the map draws itself, rows outside this map, rows offered. */
void AW_PlacedReadStats(int out[6]);
void AW_InventorySpawn(void);
void AW_InventoryOpen(void);
/* CELL-CHANGES-59 slice 3: placed containers (focus.awf 'C' rows and its AWC1 contents list, read on demand) and the
 * world change list's deltas. Contents: the data's list with the deltas, -1 for no container; Count: one id's (-1 no
 * container); Change: COUNT in (> 0) or out (< 0) on the list, what moved (OWNER_MARK: a take is stolen from the
 * owner); Command: aw_placed container ... */
#define AW_CONTAINER_ITEMS 64
typedef struct {char id[33];int count;} aw_container_item_t;
int AW_ContainerContents(unsigned reference,aw_container_item_t *out,int max,int *flags);
int AW_ContainerCount(unsigned reference,const char *id);
/* CONTAINER-STRIP-TAKE-STALL-59: the open strip holds its container: the data's contents and owner read once and
 * kept until Release (or a new place); 0 when there was no room (the reads then stay per call). FileReads: how many
 * focus.awf container reads ran (for the native test). */
int AW_ContainerHold(unsigned reference);
void AW_ContainerRelease(void);
unsigned long AW_ContainerFileReads(void);
/* NIGHT-EYE-DETECT-NO-EFFECT-71 (v0.0.72, aw_detect.c): Detect Key and Detect Enchantment over what this file holds in
 * the loaded place, for a player at AT (engine units) whose detection reaches RANGE engine units: every placed item,
 * container and item the player dropped that is in the world and nearer than RANGE, and whose bits (aw_detect.h
 * AW_DETECT_HAS_*: a placed or dropped item's own record, a container's of its contents now, OpenMW 0.53 worldimp.cpp
 * 3371-3417) meet WANT, goes to VISIT with its place (engine units), its reference (0 a dropped item) and its bits.
 * SEEN: [0] placed items, [1] containers, [2] dropped items looked at, [3] placed items whose record was not read yet
 * (more than AW_INVENTORY_DETECT_READS new ones in one call: the next call goes on). The number visited. */
#define AW_INVENTORY_DETECT_READS 16
int AW_InventoryDetect(const float at[3],float range,int want,
                       void (*visit)(void *context,const float place[3],unsigned reference,int has),void *context,
                       unsigned long seen[4]);
/* an item id's bits for the two (aw_detect.h AW_DETECT_HAS_*): an enchantment on its record (an item the player
 * enchanted too) and the catalogue's key flag (AW_INV_KEY); 0 for an id the catalogue lacks. Kept once read
 * (AW_INVENTORY_DETECT_KEPT ids, allocated at the first ask). */
#define AW_INVENTORY_DETECT_KEPT 128
int AW_InventoryDetectBits(const char *id);
/* AREA-TABLES-59: the per-area lookup tables (id1/areas.awa, tools/prepare_area_tables.py), loaded with the room or
 * the exterior cells. An item's strip picture ("item:<id>") from them (1 found, -1 the item is there without a
 * picture, 0 not known: search the icon table); the icon search's miss counted;
 * a container record's flags (8 trapped, 16 its record respawns; -1 none loaded); aw_placed areas; the fallback
 * searches of the island-wide files in play since start. */
int AW_AreaIcon(const char *key,int *w,int *h,unsigned char *pixels,int maxw,int maxh);
void AW_AreaIconFallback(const char *key);
int AW_AreaContainerFlags(unsigned reference);
/* LOCKED-CONTAINERS-NEVER-OPEN-67: container REFERENCE's key record id from its area record into ID (SIZE bytes with
 * its NUL): 1 found, 0 none (no key, no loaded area, an older areas.awa) */
int AW_AreaContainerKey(unsigned reference,char *id,int size);
/* PRISON-SHIP-ITEMS-TAKEABLE-65: the Inventory window allowed (aw_debug.c sets it to aw_story.c
 * AW_StoryInventoryAllowed; NULL in the tools' tests: allowed). While it is not, the original takes no placed item and
 * opens no container, a plant included (OpenMW 0.53 mwclass/container.cpp Container::activate, mwworld/class.cpp
 * Class::defaultItemActivate, mwclass/light.cpp for a carryable light: a NullAction): the use key does nothing then and
 * no action line shows; a book is still read, and a script that takes an object's activation still has it. */
extern int (*aw_inventory_allowed)(void);
/* WEREWOLF-BODY-63 (v0.0.68): 1 while the player is a werewolf (aw_mwhost.c sets it; aw_worldui.c defines it, NULL in
 * the fixtures: never). While it holds the inventory and magic windows do not open (OpenMW 0.51 mwmechanics/
 * mechanicsmanagerimp.cpp setWerewolf 1926-1927 and 1932-1933 force-hide them, windowmanagerimp.cpp updatePlayer
 * 1911-1914 again after a load; read not copied). */
extern int (*aw_worldui_werewolf)(void);
/* PRISON-SHIP-ITEMS-TAKEABLE-65: placed objects' text overlays allowed (aw_debug.c sets it to aw_story.c
 * AW_StoryObjectLabels; NULL in the tools' tests: allowed). While they are not, an aimed item, carryable light, book,
 * container or named piece of furniture (a hammock) shows no name and no action line (AW_PlacedFocus, AW_ItemPrompt);
 * doors and people keep theirs, and a book is still read with the use key. */
extern int (*aw_object_labels)(void);
/* the icon pack's reader (aw_icons.c sets it in AW_IconsInit): the carried items' pictures are read with an area load */
extern int (*aw_area_picture_read)(const char *key,int *w,int *h,unsigned char *pixels,int maxw,int maxh);
void AW_AreaStatus(void);
unsigned long AW_AreaFallbacks(void);
/* loads, areas kept on leaving, taken back from the cache, narrow loads, bytes read, areas of the place now */
void AW_AreaStats(unsigned long out[6]);
/* the narrow loads' time in seconds since the start (BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75) */
double AW_AreaNarrowSeconds(void);
/* CHIM-CROSSING-SLUGGISH-43: outdoors the cells a crossing joins are read before it (aw_placed areas ahead 0|1, 1 by
 * default, not saved); the counts: areas, placed cells and pictures read ahead, carried passes a crossing left out,
 * placed cells a load had to read */
extern int aw_area_ahead;
void AW_AreaAheadStats(unsigned long out[5]);
/* ACTOR-STATS-ALL-61 (aw_stats.h): a being's stat block from the loaded areas, by its placed REFERENCE's row (direct)
 * or by its id HASH; 1 found. The counts: direct, by hash, not found. */
#include "aw_stats.h"
int AW_AreaActorStats(unsigned reference,unsigned long hash,aw_stat_block_t *out);
void AW_AreaActorStatsCounts(unsigned long out[3]);
void AW_AreaActorFill(int *made,int *blocks,float *ms);
float AW_AreaActorFillWorstFrame(void);
/* the shared stats record's section (the race, class and birthsign rows), NULL none */
const unsigned char *AW_AreaStatsShared(long *bytes);
/* the memory policy's call: cached area tables (areas left, narrow loads) freed, least recently used first, until
 * WANTED bytes are free; the bytes freed (the world change list is never touched) */
long AW_AreaCacheTrim(long wanted);
/* AMBIENT-WALK-PER-AREA-60: the place's area keys (at most MAX) into KEYS and its generation (moves with every place
 * read); -1 while this map's place has not been read yet */
int AW_AreaPlaceKeys(unsigned long *keys,int max,unsigned long *generation);
int AW_ContainerChange(unsigned reference,const char *id,int count,int owner_mark);
void AW_ContainerCommand(void);
/* CONTAINER-WINDOW-59: COUNT of ID out of container REFERENCE into the inventory (OWNED: stolen from its owner) or
 * from the inventory into it, through the deltas above; what moved, 0 refused with nothing changed (*WHY a word). */
int AW_ContainerTake(unsigned reference,const char *id,int count,int owned,const char **why);
int AW_ContainerPut(unsigned reference,const char *id,int count,const char **why);
/* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: what a merchant sells from the place it stands in, as the original's trade
 * window lists it beside the merchant's own things (OpenMW 0.53 mwgui/tradewindow.cpp setPtr 208-217;
 * mwworld/worldimp.cpp getContainersOwnedBy 2488-2522, getItemsOwnedBy 2524-2534; mwgui/containeritemmodel.cpp update
 * 163-216 and removeItem 122-161): the contents of every container among this place's rows (the room, or the 3 x 3
 * exterior cells) that OWNER owns by its record id (a faction's are not its own), never an organic one (the original
 * sells nothing out of a container without capacity: the flora), and every placed item OWNER owns that is still in the
 * world. OwnedWares: one entry per thing and the container or item it lies in (SOURCE its reference, LOOSE 1 a placed
 * item), at most MAX into OUT; how many. OwnedTake: one ID bought out of them, the containers first and then the loose
 * ones, as the original's model takes it (a container's on the world change list, a placed item taken from the world:
 * both saved), never marked stolen; 1 done, 0 none there. MERCHANT-RESTOCK-WARES-RUN-OUT-75: a container's restocking
 * things are left alone (removeItem 133-138), 2 then; PAST: how many of them this offer has had already, so an offer for
 * more than they hold takes the rest out of the next place, as removeItem's one count over all the sources does. */
typedef struct {char id[33];int count;unsigned source;int loose;} aw_owned_ware_t;
int AW_InventoryOwnedWares(const char *owner,aw_owned_ware_t *out,int max);
int AW_InventoryOwnedTake(const char *owner,const char *id,int past);
/* The strip's hooks (aw_cstrip.c sets them; NULL: E opens nothing, the data's lock stands): open the strip on an
 * aimed, unlocked container (1 opened); the lock level now from the data's (AW_ObjectLockLevel). */
extern int (*aw_container_open)(unsigned reference,const char *name,int owned);
extern int (*aw_container_lock)(unsigned reference,int original);
/* CONTAINER-KEY-ONLY-LOCK-OPENS-75: the lock level now of the container REFERENCE among this place's rows (its data's,
 * 1 for one locked by its key alone, a script's or a pick's change); -1 when it is not among them */
int AW_PlacedContainerLock(unsigned reference);
/* BODY-SEARCH-NOT-ACTOR-RECORD-70 (aw_cstrip.c sets it; NULL: nothing opens): the strip on the body of the dead actor
 * REFERENCE, NAME its title, over what its actor record holds (aw_cstrip.h); 1 opened. */
extern int (*aw_body_open)(unsigned reference,const char *name);
/* CELL-CHANGES-59 slice 7 (aw_ledger.h): a save's record hashes and content files from the build's reference identity
 * table; a save of other game data migrated (-1: no table, refused; else the changes dropped, by part in OUT); a placed
 * reference's flags (AW_REFS_RESPAWN, AW_REFS_LEVELLED; 0 none or no table). */
struct aw_ledger_s;
int AW_PlacedIdentRefresh(struct aw_ledger_s *l);
long AW_PlacedMigrate(struct aw_ledger_s *l,void *dropped);
uint32_t AW_PlacedRefFlags(uint32_t key);
#endif
