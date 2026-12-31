/* SPDX-License-Identifier: GPL-2.0-or-later
 * Original item identities and bounded persistent equipment/drop transactions.
 * UI selection never fabricates inventory and never directly deletes an item. */
#ifndef AW_INVENTORY_RULES_ONLY
#include "quakedef.h"
#include "aw_links.h"
#include "aw_combat.h"
#include "aw_activate.h"
#include "aw_character.h"
#include "aw_story.h"
#include "aw_activated.h"
#include "chim/chim.h"
extern int AW_SceneryCount(void);
#endif
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <limits.h>
#include "aw_inventory.h"
#include "aw_debuguse.h"
#include "aw_security.h"
#include "aw_textdef.h"     /* AW_TextUsePrompt: the prompts name the bound use key (PROMPT-KEYS-BOUND-75) */
#include "aw_tryalloc.h"
#include "aw_blockfile.h"   /* aw_packed_whole: the packed records of areas.awa */
#include "aw_actorstate.h"
#include "aw_move.h"
#include "aw_fastrelease.h"
#include "aw_detect.h"      /* AW_DETECT_HAS_*: Detect Key and Detect Enchantment (AW_InventoryDetect) */
#include "aw_hand_models.h" /* AW_HAND_PICKPROBE_ITEM: a lockpick or probe held (inv_weapon_item) */
/* INVENTORY-EQUIP-KINDS-NOT-YET-67: an arrow (weapon 13 = 1 + the original type 12) or a bolt (14) row, equipped in
 * the ammunition slot as its stack (tools/prepare_inventory.py AMMO_WEAPONS) */
#define INV_AMMO(weapon) ((weapon)==13 || (weapon)==14)
/* the inventory window's records of every carried kind (AW_InventoryCarried, set by AW_InventoryInit; NULL in the
 * rules-only fixtures: the window reads one record per kind) */
int (*aw_inventory_carried)(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx);
int (*aw_inventory_read_row)(int file_row,aw_inventory_item_t *out);
/* aw_world.h (its other prototypes need the full server headers, which the native tests replace) */
int AW_WorldToSource(const char *,const float *,float *);
int AW_SourceToWorld(const char *,const float *,float *);
/* PLACED-ITEMS-OUTDOORS-FIRST-FRAME-59: a CHIM frame map (Seyda Neen, the towns, the regions) has no entry in the
 * open-world region table, so the region table alone said no there and its focus rows and placed items were never
 * read outdoors. Since CHIM-FRAME-SOURCE-CONVERSION-59 AW_WorldToSource / AW_SourceToWorld themselves ask the loaded
 * CHIM frame after the region table (aw_world.c), for every caller; this file's own frame hooks went into that. */
/* Catalogue binary search and UI sorting need ordering, while AmiQuake's
 * Q_strcasecmp deliberately returns -1 for every unequal pair. Catalogue IDs
 * are original case-folded IDs; compare ASCII letters without changing Quake. */
int AW_InventoryCompare(const char *a,const char *b){
    unsigned int x,y;
    do{
        x=(unsigned char)*a++;y=(unsigned char)*b++;
        if(x>='A' && x<='Z')x+='a'-'A';
        if(y>='A' && y<='Z')y+='a'-'A';
        if(x!=y)return x<y?-1:1;
    }while(x);
    return 0;
}
static int inv_id(const char *s,int limit){
    int n=0;if(!s)return 0;
    while(*s){if((unsigned char)*s<32 || ++n>=limit)return 0;s++;}
    return n>0;
}
float AW_LightBurn(const aw_inventory_item_t *item,float remaining,float seconds){
    if(!item || !(item->flags&AW_INV_LIGHT))return 0;
    if(item->light_time==AW_LIGHT_INFINITE)return AW_LIGHT_INFINITE;
    if(!(remaining>0))return 0;
    if(!(seconds>0))return remaining;
    remaining-=seconds;return remaining>0?remaining:0;
}
int AW_DebugTorchGrant(aw_state_t *s,int enabled){
    aw_state_t next;
    if(!s || !enabled || AW_StateGet(s,AW_GLOBAL,AW_DEBUG_TORCH_GRANTED))return 0;
    /* One transaction: the item and the "given" mark together, or nothing. The mark is a saved
     * global, so a reload or a second census exit never gives it again. */
    /* the copy carries the global only: the item table is shared (aw_state.h OWNERSHIP), so the item comes last,
     * after its room was made */
    if(AW_ItemRefusal(s,AW_DEBUG_TORCH_ID,1)!=AW_ITEM_OK || !AW_ItemReserve(s,1))return 0;
    next=*s;
    if(!AW_StateSet(&next,AW_GLOBAL,AW_DEBUG_TORCH_GRANTED,1))return 0;
    *s=next;
    AW_TX_CAUSE(("the debug torch (test only), given at the census exit"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    AW_ItemAdd(s,AW_DEBUG_TORCH_ID,1);
    AW_TX_CAUSE_END();
    return 1;
}
/* An armour type's slot (OpenMW mwclass/armor.cpp getEquipmentSlots), -1 for an unknown type. */
int AW_InventoryArmourSlot(int type){
    static const signed char slot[11]={AW_SLOT_HELMET,AW_SLOT_CUIRASS,AW_SLOT_LPAULDRON,AW_SLOT_RPAULDRON,AW_SLOT_GREAVES,
        AW_SLOT_BOOTS,AW_SLOT_LGAUNTLET,AW_SLOT_RGAUNTLET,AW_SLOT_LEFT,AW_SLOT_LGAUNTLET,AW_SLOT_RGAUNTLET};
    return type>=0 && type<11?slot[type]:-1;
}
/* SOUND PARITY (DBG-WINDOW-TARGETS-73, v0.0.73): IT's up (UP 1) or down (UP 0) sound, the SOUN record id OpenMW 0.51
 * names for it (read, not copied): a weapon's by its type (mwclass/weapon.cpp 123-135, getWeaponType()->mSoundIdUp and
 * mSoundIdDown; the names mwworld/store.cpp 896-922 with components/esm3/loadweap.hpp 129-130, " Up" / " Down"; the
 * catalogue's weapon is the type + 1), an armour piece's by its class (armor.cpp 193-220 with getEquipmentSkill 140-184;
 * the catalogue's shield_class, tools/prepare_inventory.py: 0 light, 1 medium, 2 heavy), clothing a ring's (type 8) or
 * the clothes' (clothing.cpp 118-140), a misc item the gold's for the five coin ids (misc.cpp 37-42, 109-126) else Item
 * Misc, a light Item Misc (light.cpp 130-140), the apparatus, lockpick, probe and repair tool their own (apparatus.cpp
 * 68-78, lockpick.cpp 80-90, probe.cpp 79-89, repair.cpp 69-79), books, potions and ingredients theirs (book.cpp 78-88,
 * potion.cpp 70-80, ingredient.cpp 83-93). Every id is a Morrowind.esm SOUN record (its file in Fx\item). NULL when the row
 * says too little (a weapon row without its type). Pure. */
enum {IS_SHORTBLADE,IS_LONGBLADE,IS_BLUNT,IS_SPEAR,IS_BOW,IS_CROSSBOW,IS_AMMO,IS_ARMOR_LIGHT,IS_ARMOR_MEDIUM,
      IS_ARMOR_HEAVY,IS_CLOTHES,IS_RING,IS_GOLD,IS_MISC,IS_BOOK,IS_POTION,IS_INGREDIENT,IS_APPARATUS,IS_LOCKPICK,
      IS_PROBE,IS_REPAIR,IS_KINDS};
static const char *const item_sounds[IS_KINDS][2]={
    {"Item Weapon Shortblade Down","Item Weapon Shortblade Up"},{"Item Weapon Longblade Down","Item Weapon Longblade Up"},
    {"Item Weapon Blunt Down","Item Weapon Blunt Up"},{"Item Weapon Spear Down","Item Weapon Spear Up"},
    {"Item Weapon Bow Down","Item Weapon Bow Up"},{"Item Weapon Crossbow Down","Item Weapon Crossbow Up"},
    {"Item Ammo Down","Item Ammo Up"},{"Item Armor Light Down","Item Armor Light Up"},
    {"Item Armor Medium Down","Item Armor Medium Up"},{"Item Armor Heavy Down","Item Armor Heavy Up"},
    {"Item Clothes Down","Item Clothes Up"},{"Item Ring Down","Item Ring Up"},{"Item Gold Down","Item Gold Up"},
    {"Item Misc Down","Item Misc Up"},{"Item Book Down","Item Book Up"},{"Item Potion Down","Item Potion Up"},
    {"Item Ingredient Down","Item Ingredient Up"},{"Item Apparatus Down","Item Apparatus Up"},
    {"Item Lockpick Down","Item Lockpick Up"},{"Item Probe Down","Item Probe Up"},{"Item Repair Down","Item Repair Up"}};
const char *AW_InventoryItemSound(const aw_inventory_item_t *it,int up){
    /* the original weapon types 0..13 (short blade, long blade one and two hands, blunt one hand, two close, two wide,
     * spear, axe one and two hands, bow, crossbow, thrown, arrow, bolt) */
    static const signed char weapon[14]={IS_SHORTBLADE,IS_LONGBLADE,IS_LONGBLADE,IS_BLUNT,IS_BLUNT,IS_BLUNT,IS_SPEAR,
        IS_BLUNT,IS_BLUNT,IS_BOW,IS_CROSSBOW,IS_BLUNT,IS_AMMO,IS_AMMO};
    static const char *const gold[5]={"gold_001","gold_005","gold_010","gold_025","gold_100"};
    int kind=-1,i;
    if(!it)return NULL;
    switch(it->category){
    case AW_INV_WEAPON:if(it->weapon>=1 && it->weapon<=14)kind=weapon[it->weapon-1];break;
    case AW_INV_ARMOUR:if(it->shield_class>=0 && it->shield_class<=2)kind=IS_ARMOR_LIGHT+it->shield_class;break;
    case AW_INV_CLOTHING:kind=it->subtype==8?IS_RING:IS_CLOTHES;break;
    case AW_INV_POTION:kind=IS_POTION;break;
    case AW_INV_INGREDIENT:kind=IS_INGREDIENT;break;
    case AW_INV_BOOK:kind=IS_BOOK;break;
    case AW_INV_MISC:
        if(it->tool_kind==AW_TOOL_PICK)kind=IS_LOCKPICK;
        else if(it->tool_kind==AW_TOOL_PROBE)kind=IS_PROBE;
        else if(it->tool_kind==AW_TOOL_REPAIR)kind=IS_REPAIR;
        else if(it->alchemy_kind==AW_ALCHEMY_APPARATUS)kind=IS_APPARATUS;
        else{kind=IS_MISC;for(i=0;i<5;i++)if(!AW_InventoryCompare(it->id,gold[i]))kind=IS_GOLD;}
        break;
    default:break;
    }
    return kind<0?NULL:item_sounds[kind][up?1:0];
}
/* PICKPROBE-HELD-MODEL-70: the up (UP 1) or down sound of IT readied or put away in the right hand: a weapon's (not
 * ammunition) or a lockpick's or probe's, the same ids as above; NULL for anything else (OpenMW 0.51 character.cpp
 * updateWeaponState plays getUpSoundId / getDownSoundId only for isWeaponOrToolType; the fists and a spell none; read,
 * not copied). Declared here and by its callers (aw_mwhost.c), not in aw_inventory.h: a stage keys that header. Pure. */
const char *AW_InventoryReadySound(const aw_inventory_item_t *it,int up);
const char *AW_InventoryReadySound(const aw_inventory_item_t *it,int up){
    if(!it)return NULL;
    if(it->category==AW_INV_WEAPON)return it->weapon>=1 && it->weapon<=12?AW_InventoryItemSound(it,up):NULL;
    if((it->flags&AW_INV_TOOL) && (it->tool_kind==AW_TOOL_PICK || it->tool_kind==AW_TOOL_PROBE))
        return AW_InventoryItemSound(it,up);
    return NULL;
}
/* The slot a new item clears (OpenMW mwclass/weapon.cpp and armor.cpp canBeEquipped with mwworld/actionequip.cpp):
 * a two-handed weapon takes the shield off the left hand; a shield takes a two-handed weapon out of the right hand.
 * RIGHT and LEFT: what those hands hold (NULL empty). -1 when nothing has to go. */
int AW_InventoryEquipConflict(const aw_inventory_item_t *item,const aw_inventory_item_t *right,
                              const aw_inventory_item_t *left){
    if(!item)return -1;
    if(item->category==AW_INV_WEAPON && item->weapon>0 && AW_INV_TWO_HANDED(item->weapon) &&
       left && left->category==AW_INV_ARMOUR && left->subtype==8)return AW_SLOT_LEFT;
    if(item->category==AW_INV_ARMOUR && item->subtype==8 && right && right->category==AW_INV_WEAPON &&
       right->weapon>0 && AW_INV_TWO_HANDED(right->weapon))return AW_SLOT_RIGHT;
    return -1;
}
/* The armour slot a blow can land on (aw_combat.h AW_CombatArmorHitSlot order: cuirass, helmet, greaves, boots, left
 * and right pauldron, left and right gauntlet, shield) of an equipment slot, -1 for the others. */
int AW_InventoryHitSlot(int slot){
    switch(slot){
    case AW_SLOT_CUIRASS:return 0;case AW_SLOT_HELMET:return 1;case AW_SLOT_GREAVES:return 2;case AW_SLOT_BOOTS:return 3;
    case AW_SLOT_LPAULDRON:return 4;case AW_SLOT_RPAULDRON:return 5;case AW_SLOT_LGAUNTLET:return 6;
    case AW_SLOT_RGAUNTLET:return 7;case AW_SLOT_LEFT:return 8;
    }
    return -1;
}
int AW_InventoryEquipped(const aw_state_t *s,const char *id){
    int i,n=0;if(!s || !inv_id(id,64))return 0;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(!strcmp(s->inventory.equipped[i],id))n++;
    return n;
}
/* EQUIP-ACTION-REGRESSION-62 (aw_inventory.h): the beast races' rules, pure, beside the slot rules */
int (*aw_inventory_player_beast)(void);
int (*aw_inventory_equip_script)(const aw_inventory_item_t *it,int phase);   /* aw_inventory.h; aw_mwhost.c sets it */
void (*aw_inventory_slot_left)(aw_state_t *s,const char *id);              /* SCRIPTED-ITEMS-IN-PLAY-70, aw_inventory.h */
/* INVISIBILITY-NEVER-BROKEN-75 (gamerules75): the player's slot SLOT was emptied, its item ID taken off by any route
 * through slot_clear; aw_cast.c sets it (worn_slot_emptied), NULL in a fixture. Declared here and where it is set, not
 * in aw_inventory.h (stages key it). */
void (*aw_inventory_slot_emptied)(int slot,const char *id);
static const char *equip_refusal;
const char *AW_InventoryEquipRefusal(void){return equip_refusal;}
const char *AW_InventoryBeastRefusal(const aw_inventory_item_t *it,int beast){
    if(!it || !beast)return NULL;
    if(it->flags&AW_INV_BEAST_HEAD)return "sNotifyMessage13";
    if(it->flags&AW_INV_BEAST_FEET)return it->category==AW_INV_ARMOUR?"sNotifyMessage14":"sNotifyMessage15";
    return NULL;
}
/* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66: the copy a slot takes of kind ID: the one copy itself (serial 0) when the kind has
 * one and it is plain; else a plain copy made its own instance (so a blow lands on it, not on the kind), or, with no
 * plain copy left, the first instance no slot wears (0 when memory says no: the kind's marks then, as before the
 * instances). GYM-PICK-COPY-SWITCH-UNCHECKED-74: a kind down to one copy that is its own instance (a pick put away
 * partly used, the others used up) is taken as that instance with its own uses or condition; before, it was taken as
 * the kind (serial 0) and read the kind's marks, whole, its own state lost (OpenMW 0.53 mwworld/containerstore.cpp
 * 397-400: a partly used item never stacks; the copy keeps its state) */
static uint32_t slot_wear(aw_state_t *s,const char *id){
    int index=AW_ItemIndex(s,id),k;
    if(index<0)return 0;
    if(AW_ItemPlain(s,index)>0){
        if(AW_ITEM_ROW(s,index)->value<=1)return 0;
        k=AW_ItemInstMake(s,index,1,0,0,0,0);return k>=0?AW_ItemInst(s,k)->serial:0;
    }
    for(k=0;k<AW_ItemInstCount(s);k++){
        const aw_item_inst_t *x=AW_ItemInst(s,k);
        if(x->row==index && !AW_ItemInstNamed(s,x->serial))return x->serial;
    }
    return 0;
}
/* a slot emptied: its instance, a plain copy again when nothing else tells it apart, goes. SCRIPTED-ITEMS-IN-PLAY-70:
 * the item that wore it left it with its copies still carried, so its script is told (aw_inventory_slot_left: OnPCEquip
 * 0), whatever emptied the slot; OpenMW 0.53 mwworld/inventorystore.cpp unequipSlot sets it there for every route,
 * when the item still has a count */
static void slot_clear(aw_state_t *s,int slot){
    char id[64];
    memcpy(id,s->inventory.equipped[slot],sizeof(id));id[sizeof(id)-1]=0;
    memset(s->inventory.equipped[slot],0,64);s->inventory.equipped_serial[slot]=0;
    AW_ItemInstSweep(s);
    if(id[0] && aw_inventory_slot_left && AW_StateGet(s,AW_ITEM,id)>0)aw_inventory_slot_left(s,id);
    /* INVISIBILITY-NEVER-BROKEN-75 (gamerules75): the worn item's constant effects are put on anew when an item is worn
     * there next, its broken ones back (aw_cast.c worn_slot_emptied), even while the game is paused */
    if(id[0] && s==&aw_state && aw_inventory_slot_emptied)aw_inventory_slot_emptied(slot,id);
}
int AW_InventoryEquipSlot(aw_state_t *s,const aw_inventory_item_t *item,int slot){
    int i,used=0;
    if(!s || !item || !inv_id(item->id,64) || slot<0 || slot>=AW_INVENTORY_SLOTS ||
       !(item->slots&(1U<<slot)) || (item->flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))!=(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED) ||
       AW_StateGet(s,AW_ITEM,item->id)<1)return 0;
    if(!strcmp(s->inventory.equipped[slot],item->id))return 1;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(i!=slot && !strcmp(s->inventory.equipped[i],item->id))used++;
    if(used>=AW_StateGet(s,AW_ITEM,item->id))return 0;
    if(s->inventory.equipped[slot][0])slot_clear(s,slot);
    strcpy(s->inventory.equipped[slot],item->id);
    /* INVENTORY-EQUIP-KINDS-NOT-YET-67: the ammunition slot holds the whole stack, never one copy of it made its own
     * instance (OpenMW 0.53 mwclass/weapon.cpp getEquipmentSlots 92-96: stacked) */
    if(slot==AW_SLOT_AMMUNITION){s->inventory.equipped_serial[slot]=0;s->inventory.initialized=1;return 1;}
    s->inventory.equipped_serial[slot]=slot_wear(s,item->id);
    s->inventory.initialized=1;return 1;
}
int (*aw_inventory_hand_item)(int slot,aw_inventory_item_t *out);
static int equip_into(aw_state_t *s,const aw_inventory_item_t *item);
int AW_InventoryEquip(aw_state_t *s,const aw_inventory_item_t *item){
    aw_inventory_item_t right,left;int clear=-1;
    if(!s || !item || !inv_id(item->id,64))return 0;
    if(AW_InventoryEquipped(s,item->id))return 1;
    if(aw_inventory_hand_item)
        clear=AW_InventoryEquipConflict(item,aw_inventory_hand_item(AW_SLOT_RIGHT,&right)?&right:NULL,
                                        aw_inventory_hand_item(AW_SLOT_LEFT,&left)?&left:NULL);
    if(!equip_into(s,item))return 0;
    /* actionequip.cpp: the new item is worn, then the hand it conflicts with is emptied (back to the pack) */
    if(clear>=0 && strcmp(s->inventory.equipped[clear],item->id))slot_clear(s,clear);
    return 1;
}
static int equip_into(aw_state_t *s,const aw_inventory_item_t *item){
    int i,first=-1;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(item->slots&(1U<<i)){
        if(first<0)first=i;
        if(!s->inventory.equipped[i][0])return AW_InventoryEquipSlot(s,item,i);
    }
    /* Ring rotation matches ActionEquip: old right moves left, new goes right. */
    if(item->slots==((1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING))){
        char right[64];
        strcpy(right,s->inventory.equipped[AW_SLOT_RRING]);
        if((item->flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))!=(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED) ||
           AW_StateGet(s,AW_ITEM,item->id)<1 || !inv_id(item->id,64))return 0;
        if(s->inventory.equipped[AW_SLOT_LRING][0])slot_clear(s,AW_SLOT_LRING);
        strcpy(s->inventory.equipped[AW_SLOT_LRING],right);
        s->inventory.equipped_serial[AW_SLOT_LRING]=s->inventory.equipped_serial[AW_SLOT_RRING];   /* the worn copy moves with its ring */
        strcpy(s->inventory.equipped[AW_SLOT_RRING],item->id);
        s->inventory.equipped_serial[AW_SLOT_RRING]=slot_wear(s,item->id);
        s->inventory.initialized=1;
        /* SCRIPTED-ITEMS-IN-PLAY-70: the ring that moved to the left hand left the right one first (OpenMW 0.53
         * mwworld/actionequip.cpp 88-98: each slot of the turn is unequipped, then given the next one's item) */
        if(right[0] && aw_inventory_slot_left)aw_inventory_slot_left(s,right);
        return 1;
    }
    return first>=0?AW_InventoryEquipSlot(s,item,first):0;
}
int AW_InventoryUnequip(aw_state_t *s,const char *id){
    int i,n=0;if(!s || !inv_id(id,64))return 0;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(!strcmp(s->inventory.equipped[i],id)){
        slot_clear(s,i);n++;
    }
    return n;
}
#define inv_item_index AW_ItemIndex
#define COND(s,i) (AW_ITEM_ROW(s,i)->condition)
#define CHARGE(s,i) (AW_ITEM_ROW(s,i)->charge)
/* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66 (aw_inventory.h): the worn copy's condition, read and set */
float AW_InventorySlotCondition(const aw_state_t *s,int slot){
    int k,index;
    if(!s || slot<0 || slot>=AW_INVENTORY_SLOTS || !s->inventory.equipped[slot][0])return 1;
    k=AW_ItemInstFind(s,s->inventory.equipped_serial[slot]);
    if(k>=0 && (AW_ItemInst(s,k)->flags&AW_ITEM_CONDITION))return AW_ItemInst(s,k)->condition;
    index=inv_item_index(s,s->inventory.equipped[slot]);
    return AW_ITEM_HAS(s,index,AW_ITEM_CONDITION)?COND(s,index):1;
}
int AW_InventorySlotSetCondition(aw_state_t *s,int slot,float value){
    int k,index;
    if(!s || slot<0 || slot>=AW_INVENTORY_SLOTS || !s->inventory.equipped[slot][0] || !(value>=0 && value<=1))return 0;
    index=inv_item_index(s,s->inventory.equipped[slot]);if(index<0)return 0;
    k=AW_ItemInstFind(s,s->inventory.equipped_serial[slot]);
    if(k<0 && AW_ITEM_ROW(s,index)->value>1 && AW_ItemPlain(s,index)>0){
        /* the worn copy becomes its own instance, so the kind's other copies keep their state */
        if((k=AW_ItemInstMake(s,index,1,0,0,0,0))>=0)s->inventory.equipped_serial[slot]=AW_ItemInst(s,k)->serial;
    }
    if(k>=0){
        if(AW_ItemInstSet(s,k,AW_ITEM_CONDITION,value)==2)return 1;   /* merged: it is a plain copy again */
        return 1;
    }
    if(value>=1)AW_ItemUnmark(s,index,AW_ITEM_CONDITION);else AW_ItemMark(s,index,AW_ITEM_CONDITION,value);
    return 1;
}
/* BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the player's worn copies as the original's trade lists them, an equipped stack
 * apart (OpenMW 0.53 mwgui/inventoryitemmodel.cpp update: Type_Equipped), taken off as one is offered
 * (inventorywindow.cpp sellItem 430-432, ensureSelectedItemUnequipped 383-414: unequipItemQuantity) and that very copy
 * sold. Pure (a state pointer). Declared where they are used (aw_mwhost.c, aw_dialwin.c), not in aw_inventory.h (stages
 * key it):
 *   AW_InventoryWornCopies: the copies of ID worn now (the ammunition slot's whole stack: *STACK 1; any other slot one
 *     copy), never more than carried; *CONDITION the first worn copy's (1 when none)
 *   AW_InventoryTakeOffOne: one worn copy taken off (the last slot holding it emptied); *SERIAL that copy's instance
 *     when it is still one (0: a plain copy again); 1 done, 0 none worn
 *   AW_InventoryRemoveCopy: one copy out of the inventory, SERIAL's own while it is still an instance nothing names,
 *     else a plain one as AW_ItemAdd takes them; 1 done */
int AW_InventoryWornCopies(const aw_state_t *s,const char *id,float *condition,int *stack);
int AW_InventoryTakeOffOne(aw_state_t *s,const char *id,uint32_t *serial);
int AW_InventoryRemoveCopy(aw_state_t *s,const char *id,uint32_t serial);
int AW_InventoryWornCopies(const aw_state_t *s,const char *id,float *condition,int *stack){
    int i,n=0,first=-1;int32_t carried;
    if(condition)*condition=1;
    if(stack)*stack=0;
    if(!s || !inv_id(id,64) || (carried=AW_StateGet(s,AW_ITEM,id))<1)return 0;
    for(i=0;i<AW_INVENTORY_SLOTS;i++)if(!strcmp(s->inventory.equipped[i],id)){
        if(first<0)first=i;
        /* the ammunition slot holds the whole stack (getEquipmentSlots: the Ammo class stacked) */
        if(i==AW_SLOT_AMMUNITION){if(stack)*stack=1;n=carried;break;}
        n++;
    }
    if(first>=0 && condition)*condition=AW_InventorySlotCondition(s,first);
    return n>carried?(int)carried:n;
}
int AW_InventoryTakeOffOne(aw_state_t *s,const char *id,uint32_t *serial){
    int i;uint32_t worn;
    if(serial)*serial=0;
    if(!s || !inv_id(id,64))return 0;
    for(i=AW_INVENTORY_SLOTS-1;i>=0 && strcmp(s->inventory.equipped[i],id);i--);
    if(i<0)return 0;
    worn=s->inventory.equipped_serial[i];
    slot_clear(s,i);   /* its script told (OnPCEquip 0), its constant effects off, as every taking off */
    /* still an instance of its own after the sweep: its state differs from the plain copies' (a worn blade) */
    if(serial && worn && AW_ItemInstFind(s,worn)>=0)*serial=worn;
    return 1;
}
int AW_InventoryRemoveCopy(aw_state_t *s,const char *id,uint32_t serial){
    int k,index;
    if(!s || !inv_id(id,64) || AW_StateGet(s,AW_ITEM,id)<1)return 0;
    index=AW_ItemIndex(s,id);
    /* SERIAL's copy made a plain one first (its own condition and charge with it), so the plain copy AW_ItemAdd takes
     * first is that copy; never a copy something still names (worn, the selected magic item) */
    if(serial && (k=AW_ItemInstFind(s,serial))>=0 && AW_ItemInst(s,k)->row==index && !AW_ItemInstNamed(s,serial)){
        if(AW_ItemInst(s,k)->count>1)s->items.inst[k].count--;
        else AW_ItemInstRemove(s,k);
    }
    return AW_ItemAdd(s,id,-1);
}
/* ARMOUR-PIECE-NO-WEAR-73: the copy worn in SLOT, of HEALTH points at its best (its record's), loses POINTS of its
 * condition (below 0: all of it), never below 0 (OpenMW 0.53 data/scripts/omw/mechanics/globalcontroller.lua
 * onModifyItemCondition 25-33: min(health, max(0, condition + amount))); at 0 it is taken off (the 'Unequip' there) and
 * the copy is kept at 0, to be repaired. The worn copy alone: a kind carried twice keeps its other copy as it was. -1 when
 * nothing is worn there or it has no health, 1 when it broke, else 0. Rules only (AW_InventoryGearWear reads the piece).
 * Declared where it is used. The points before the blow are the whole points the information shows
 * (AW_InventoryConditionPoints), so a piece at its last points reaches 0 exactly. */
int AW_InventorySlotWear(aw_state_t *s,int slot,float health,int points);
int AW_InventoryConditionPoints(float share,float health){
    if(!(share>0) || !(health>0))return 0;
    if(share>1)share=1;
    return (int)(share*health+.5f);
}
int AW_InventorySlotWear(aw_state_t *s,int slot,float health,int points){
    float left;char id[64];
    if(!s || slot<0 || slot>=AW_INVENTORY_SLOTS || !s->inventory.equipped[slot][0] || !(health>0))return -1;
    left=points<0?0:(float)AW_InventoryConditionPoints(AW_InventorySlotCondition(s,slot),health)-(float)points;
    if(left<0)left=0;
    if(left>health)left=health;
    if(!AW_InventorySlotSetCondition(s,slot,left/health))return -1;
    if(left>0)return 0;
    memcpy(id,s->inventory.equipped[slot],sizeof(id));id[sizeof(id)-1]=0;
    AW_InventoryUnequip(s,id);
    return 1;
}
/* ARMOUR-PIECE-NO-WEAR-73: the condition share of the copy of kind ID that an equip would wear (slot_wear's choice: a
 * plain copy first, with the kind's own mark, then the first instance no slot wears); 1 when nothing tells. A broken
 * piece (0) is refused (AW_InventoryCanEquip: OpenMW 0.53 mwclass/armor.cpp canBeEquipped 351-352, weapon.cpp 293-294,
 * sInventoryMessage1). Declared where it is used. */
float AW_InventoryNextCopyCondition(aw_state_t *s,const char *id);
float AW_InventoryNextCopyCondition(aw_state_t *s,const char *id){
    int index,k;
    if(!s || !id || (index=AW_ItemIndex(s,id))<0)return 1;
    if(AW_ItemPlain(s,index)<=0)for(k=0;k<AW_ItemInstCount(s);k++){
        const aw_item_inst_t *x=AW_ItemInst(s,k);
        if(x->row==index && !AW_ItemInstNamed(s,x->serial))return (x->flags&AW_ITEM_CONDITION)?x->condition:1;
    }
    return AW_ITEM_HAS(s,index,AW_ITEM_CONDITION)?COND(s,index):1;
}
/* TORCH-FUEL-29 (aw_inventory.h): the held light's time left, the worn copy's condition share of its burn time */
float AW_InventoryLightLeft(const aw_state_t *s,const aw_inventory_item_t *item){
    if(!s || !item || !(item->flags&AW_INV_LIGHT) || !inv_id(item->id,64) ||
       strcmp(s->inventory.equipped[AW_SLOT_LEFT],item->id))return 0;
    if(item->light_time==AW_LIGHT_INFINITE)return AW_LIGHT_INFINITE;
    if(item->light_time<1)return 0;
    return AW_InventorySlotCondition(s,AW_SLOT_LEFT)*(float)item->light_time;
}
/* PLAYER-LIGHT-WATER-NOT-OUT-73 (aw_inventory.h): the held light goes out now, burnt out or in the water (OpenMW 0.53
 * actors.cpp updateEquippedLight: inventoryStore.remove(*heldIter, 1) in both places): the worn copy itself goes, then
 * one of the kind */
int AW_InventoryLightOut(aw_state_t *s,const aw_inventory_item_t *item){
    int index,k;int32_t old;
    if(!s || !item || !(item->flags&AW_INV_LIGHT) || !inv_id(item->id,64) ||
       strcmp(s->inventory.equipped[AW_SLOT_LEFT],item->id))return -1;
    if(!strcmp(item->id,AW_DEBUG_TORCH_ID))return 1;   /* DEBUG-TORCH-OUT-IN-WATER-73: the debug torch never goes out */
    index=inv_item_index(s,item->id);old=AW_StateGet(s,AW_ITEM,item->id);
    if(index<0 || old<1)return -1;
    k=AW_ItemInstFind(s,s->inventory.equipped_serial[AW_SLOT_LEFT]);
    if(k>=0)AW_ItemInstRemove(s,k);
    /* DBG-GOLD-TRANSACTION-LOG-75: the callers say why (burnt out, in the water); this names the rule */
    AW_TX_CAUSE(("the held light gone (OpenMW actors.cpp updateEquippedLight)"));
    if(!AW_ItemAdd(s,item->id,-1)){AW_TX_CAUSE_END();return -1;}
    AW_TX_CAUSE_END();
    /* the hand is empty, as unequipSlot leaves it (no other copy is taken up: the player's slots are never refilled);
     * the last copy's slot went with it, and its script is told as a drop tells it (AW_InventoryDrop) */
    if(!strcmp(s->inventory.equipped[AW_SLOT_LEFT],item->id))slot_clear(s,AW_SLOT_LEFT);
    else if(old==1 && aw_inventory_slot_left)aw_inventory_slot_left(s,item->id);
    s->inventory.initialized=1;
    return 0;
}
int AW_InventoryLightBurn(aw_state_t *s,const aw_inventory_item_t *item,float seconds){
    float left;
    if(!s || !item || !(item->flags&AW_INV_LIGHT) || !inv_id(item->id,64) ||
       strcmp(s->inventory.equipped[AW_SLOT_LEFT],item->id))return -1;
    if(item->light_time==AW_LIGHT_INFINITE || !(seconds>0))return 1;
    left=AW_LightBurn(item,AW_InventoryLightLeft(s,item),seconds);
    if(left>0 && item->light_time>=1){
        float share=left/(float)item->light_time;
        AW_InventorySlotSetCondition(s,AW_SLOT_LEFT,share>1?1:share);return 1;
    }
    /* burnt out (OpenMW: inventoryStore.remove(*heldIter, 1)); LIGHT-TIME-ZERO-BURNT-OUT-73: a light whose record time
     * is 0 has nothing left (AW_InventoryLightLeft) and goes at its first burn */
    {
        int out;
        AW_TX_CAUSE(("a light burnt out"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        out=AW_InventoryLightOut(s,item);
        AW_TX_CAUSE_END();
        return out;
    }
}
int AW_InventoryDrop(aw_state_t *s,const aw_inventory_item_t *item,int32_t count,
                     const char *scene,const float position[3],float yaw){
    aw_dropped_item_t drop;int i,j,item_index,worn;int32_t old;
    if(!s || !item || !position || !inv_id(item->id,64) || !inv_id(scene,16) ||
       !(item->flags&AW_INV_DROP) || !item->model[0] || count<1)return -1;
    old=AW_StateGet(s,AW_ITEM,item->id);if(count>old || s->inventory.next_serial==UINT32_MAX)return -1;
    /* Placed items carry condition but no charge yet: never refill a spent item by dropping it. */
    item_index=inv_item_index(s,item->id);
    if(count==old && AW_ITEM_HAS(s,item_index,AW_ITEM_CHARGE))return -1;
    for(j=0;j<3;j++)if(!(position[j]>=-32767 && position[j]<=32767))return -1;
    if(!(yaw>=-360 && yaw<=360))return -1;
    for(i=0;i<AW_INVENTORY_DROPS && s->inventory.dropped[i].count;i++);
    if(i==AW_INVENTORY_DROPS)return -1;
    memset(&drop,0,sizeof(drop));strcpy(drop.id,item->id);strcpy(drop.scene,scene);
    drop.count=count;drop.serial=s->inventory.next_serial+1;drop.yaw=yaw;
    item_index=inv_item_index(s,item->id);
    if(AW_ITEM_HAS(s,item_index,AW_ITEM_CONDITION)){
        drop.condition_known=1;drop.condition=COND(s,item_index);
    }
    memcpy(drop.position,position,sizeof(drop.position));
    /* AW_ItemAdd is the only fallible mutation. All placement/admission checks
     * precede it; inventory and world ownership commit together afterwards. */
    worn=AW_InventoryEquipped(s,item->id);
    AW_TX_CAUSE(("drop: %ld %s in %s",(long)count,item->id,scene));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    if(!AW_ItemAdd(s,item->id,-count)){AW_TX_CAUSE_END();return -1;}
    AW_TX_CAUSE_END();
    if(AW_InventoryEquipped(s,item->id)>old-count)AW_InventoryUnequip(s,item->id);
    /* SCRIPTED-ITEMS-IN-PLAY-70: the last copy, worn, was taken off on its way out (its slots emptied by AW_ItemAdd):
     * its script is told as the window's drop and OpDrop tell it, by unequipping first (OpenMW 0.53
     * mwgui/inventorywindow.cpp dropItem / ensureSelectedItemUnequipped, mwscript/miscextensions.cpp OpDrop) */
    if(worn && old==count && aw_inventory_slot_left)aw_inventory_slot_left(s,item->id);
    if(old==count)AW_ItemUnmark(s,item_index,AW_ITEM_CONDITION);
    s->inventory.initialized=1;
    s->inventory.dropped[i]=drop;s->inventory.next_serial=drop.serial;return i;
}
int AW_MagicSelectable(const aw_inventory_item_t *item){
    /* SCROLL-CAST-64: a Cast Once scroll needs no charge (OpenMW 0.51 spellcasting.cpp cast(item): the charge is
     * paid for When Used and When Strikes only; spellmodel.cpp shows a Cast Once item as 100/100), so a scroll whose
     * enchantment has charge 0 in the masters can be selected and cast too */
    return item && ((item->enchant_kind==AW_ENCH_ONCE && item->enchantment[0]) ||
                    (item->enchant_kind==AW_ENCH_USED && item->charge_max>0));
}
int AW_MagicSelect(aw_state_t *s,const aw_inventory_item_t *item){
    if(!s || !AW_MagicSelectable(item) || !inv_id(item->id,64) || AW_StateGet(s,AW_ITEM,item->id)<1)return 0;
    if(strcmp(s->magic.selected,item->id)){s->magic.selected_serial=0;AW_ItemInstSweep(s);}   /* a plain copy of the new kind */
    memset(s->magic.selected,0,64);strcpy(s->magic.selected,item->id);return 1;
}
void AW_MagicClear(aw_state_t *s){if(s){memset(s->magic.selected,0,64);s->magic.selected_serial=0;AW_ItemInstSweep(s);}}
/* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66: the selected copy's charge is its instance's when the selection names one */
static int magic_selected_inst(const aw_state_t *s,const aw_inventory_item_t *item){
    return strcmp(s->magic.selected,item->id)?-1:AW_ItemInstFind(s,s->magic.selected_serial);
}
float AW_MagicCharge(const aw_state_t *s,const aw_inventory_item_t *item){
    int index,k;
    if(!s || !item || item->enchant_kind==AW_ENCH_NONE || !(item->charge_max>0))return 0;
    if((k=magic_selected_inst(s,item))>=0 && (AW_ItemInst(s,k)->flags&AW_ITEM_CHARGE))return AW_ItemInst(s,k)->charge;
    index=inv_item_index(s,item->id);
    if(AW_ITEM_HAS(s,index,AW_ITEM_CHARGE))return CHARGE(s,index);
    return item->charge_max;
}
int AW_MagicSetCharge(aw_state_t *s,const aw_inventory_item_t *item,float value){
    int index,k;
    if(!s || !item || item->enchant_kind==AW_ENCH_NONE || !(item->charge_max>0) ||
       !(value>=0) || AW_StateGet(s,AW_ITEM,item->id)<1)return 0;
    index=inv_item_index(s,item->id);if(index<0)return 0;
    /* the selected copy of a kind with more copies spends its own charge: its own instance */
    k=magic_selected_inst(s,item);
    if(k<0 && !strcmp(s->magic.selected,item->id) && AW_ITEM_ROW(s,index)->value>1 && AW_ItemPlain(s,index)>0){
        if((k=AW_ItemInstMake(s,index,1,0,0,0,0))>=0)s->magic.selected_serial=AW_ItemInst(s,k)->serial;
    }
    if(k>=0){
        if(value>=item->charge_max)AW_ItemInstUnmark(s,k,AW_ITEM_CHARGE);
        else AW_ItemInstSet(s,k,AW_ITEM_CHARGE,value);
        return 1;
    }
    if(value>=item->charge_max)AW_ItemUnmark(s,index,AW_ITEM_CHARGE);
    else AW_ItemMark(s,index,AW_ITEM_CHARGE,value);
    return 1;
}
/* MWMechanics::rechargeItem: min(charge + rate * seconds, maximum); full stays full. */
int AW_MagicRecharge(aw_state_t *s,const aw_inventory_item_t *item,float seconds,float rate){
    int index;
    if(!s || !item || !(seconds>0) || !(rate>=0) ||
       (item->enchant_kind!=AW_ENCH_USED && item->enchant_kind!=AW_ENCH_STRIKES))return 0;
    index=inv_item_index(s,item->id);
    if(!AW_ITEM_HAS(s,index,AW_ITEM_CHARGE))return 0;
    return AW_MagicSetCharge(s,item,CHARGE(s,index)+rate*seconds);
}
int AW_InventoryPickup(aw_state_t *s,int index){
    aw_dropped_item_t *d;int item_index;int32_t old;float current,incoming;
    if(!s || index<0 || index>=AW_INVENTORY_DROPS)return 0;
    d=&s->inventory.dropped[index];
    if(d->count<1 || !d->serial || !inv_id(d->id,64))return 0;
    item_index=inv_item_index(s,d->id);old=AW_StateGet(s,AW_ITEM,d->id);
    current=AW_ITEM_HAS(s,item_index,AW_ITEM_CONDITION)?COND(s,item_index):1;
    incoming=d->condition_known?d->condition:1;
    if(!(incoming>=0 && incoming<=1))return 0;
    /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words */
    AW_TX_CAUSE(("pick-up of a drop: %ld %s, drop %lu",(long)d->count,d->id,(unsigned long)d->serial));
    if(!AW_ItemAdd(s,d->id,d->count)){AW_TX_CAUSE_END();return 0;}
    AW_TX_CAUSE_END();
    item_index=inv_item_index(s,d->id);
    /* SAVE-ITEM-INSTANCES-ONE-PER-KIND-66: a copy whose condition differs from the carried plain ones is its own
     * instance (under the drop's serial: the same thing it was); the one copy of a kind marks the kind, as before */
    if(old>0 && current!=incoming){
        if(AW_ItemInstMake(s,item_index,d->count,AW_ITEM_CONDITION,incoming,0,d->serial)<0)
            AW_ItemInstMake(s,item_index,d->count,AW_ITEM_CONDITION,incoming,0,0);
    }else if(d->condition_known)AW_ItemMark(s,item_index,AW_ITEM_CONDITION,incoming);
    s->inventory.initialized=1;memset(d,0,sizeof(*d));return 1;
}
/* dbg give weapons (DBG-GIVE-WEAPONS-59): the builder's weapon kit table (aw_inventory.h). Text the builder wrote,
 * checked field by field; the engine formats nothing of its own, it only lines the fields up for the console. */
static int kit_field(char *out,const char *s,int n,int size,int spaces){
    int i;unsigned char c;
    if(n<1 || n>=size)return 0;
    for(i=0;i<n;i++){
        c=(unsigned char)s[i];
        if(c<32 || c>126 || c=='|' || c=='"' || (!spaces && c==' '))return 0;
    }
    memcpy(out,s,n);out[n]=0;return 1;
}
int AW_WeaponKitParse(const char *text,int length,aw_kit_row_t *rows,int max){
    const char *p,*end,*line,*eol,*q,*f[15];int k,i,j,n=0,header=0,len[15];aw_kit_row_t *r;
    if(!text || length<6 || !rows || max<1)return -1;
    for(p=text,end=text+length;p<end;){
        line=p;eol=(const char *)memchr(p,'\n',end-p);if(!eol)eol=end;
        p=eol<end?eol+1:end;k=(int)(eol-line);if(k>0 && line[k-1]=='\r')k--;
        if(!header){if(k!=6 || memcmp(line,"AWKIT1",6))return -1;header=1;continue;}
        if(!k || line[0]=='#')continue;
        if(n>=max)return -1;
        f[0]=line;i=1;
        for(q=line;q<line+k;q++)if(*q=='|'){if(i>=15)return -1;f[i++]=q+1;}
        if(i!=15)return -1;
        for(j=0;j<15;j++)len[j]=(int)((j<14?f[j+1]-1:line+k)-f[j]);
        r=&rows[n];memset(r,0,sizeof(*r));
        if(!kit_field(r->id,f[0],len[0],64,1) || !kit_field(r->type,f[3],len[3],sizeof(r->type),1) ||
           !kit_field(r->name,f[4],len[4],sizeof(r->name),1))return -1;
        for(j=0;r->id[j];j++)if(r->id[j]>='A' && r->id[j]<='Z')return -1;   /* catalogue ids are lower case */
        if(len[1]<1 || len[1]>3)return -1;
        for(j=0;j<len[1];j++){if(f[1][j]<'0' || f[1][j]>'9')return -1;r->count=r->count*10+f[1][j]-'0';}
        if(r->count<1 || len[2]!=1 || !strchr("WRTAS",f[2][0]))return -1;
        r->kind=f[2][0];
        for(j=0;j<AW_WEAPON_KIT_STATS;j++)if(!kit_field(r->stat[j],f[5+j],len[5+j],12,0))return -1;
        for(j=0;j<n;j++)if(!strcmp(rows[j].id,r->id))return -1;
        n++;
    }
    return header && n>0?n:-1;
}
/* how many new item kinds (AW_ITEM entries) the kit needs; -1 when a count would overflow */
int AW_WeaponKitNeeds(const aw_state_t *s,const aw_kit_row_t *rows,int n){
    int i,need=0;
    if(!s || !rows || n<1)return -1;
    for(i=0;i<n;i++){
        if(AW_StateGet(s,AW_ITEM,rows[i].id)>INT32_MAX-rows[i].count)return -1;
        if(inv_item_index(s,rows[i].id)<0)need++;
    }
    return need;
}
/* The whole kit or nothing: the room is made first (AW_ItemReserve: rows for the new kinds), then every row is added as
 * dbg inventory grant adds one; saved like any grant (the AW_ITEM counts are the save's). */
int AW_WeaponKitGrant(aw_state_t *s,const aw_kit_row_t *rows,int n){
    int i,need=AW_WeaponKitNeeds(s,rows,n);
    if(need<0 || !AW_ItemReserve(s,need))return 0;
    AW_DebugUse(AW_DEBUG_USE_ITEMS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    AW_TX_CAUSE(("dbg give weapons: the weapon kit"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    for(i=0;i<n;i++)if(!AW_ItemAdd(s,rows[i].id,rows[i].count)){
        while(--i>=0)AW_ItemAdd(s,rows[i].id,-rows[i].count);   /* not reached after the room check */
        AW_TX_CAUSE_END();
        return 0;
    }
    AW_TX_CAUSE_END();
    return 1;
}
/* one "label value" token onto the row's lines: a new line (indented two) when it would pass WIDTH */
static int kit_token(char *out,int size,int *used,int *column,int width,const char *a,const char *b){
    int na=(int)strlen(a),nb=b?(int)strlen(b):0,n=na+(nb?nb+1:0),gap=*column>0;
    if(gap && *column+1+n>width){
        if(*used+3>=size)return 0;
        out[(*used)++]='\n';out[(*used)++]=' ';out[(*used)++]=' ';*column=2;gap=0;
    }
    if(*used+gap+n>=size)return 0;
    if(gap)out[(*used)++]=' ';
    memcpy(out+*used,a,na);*used+=na;
    if(nb){out[(*used)++]=' ';memcpy(out+*used,b,nb);*used+=nb;}
    *column+=gap+n;out[*used]=0;return 1;
}
int AW_WeaponKitLines(const aw_kit_row_t *row,int equippable,int width,char *out,int size){
    static const char *labels[AW_WEAPON_KIT_STATS]={"chop","slash","thrust","speed","reach","weight","value","health",
        "ench","armour"};
    char head[64],type[28],id[68];int used=0,column=0,j,lines=1;
    if(!row || !out || size<2)return -1;
    if(width<20)width=20;
    out[0]=0;strcpy(head,row->name);
    if(row->count>1){
        int n=(int)strlen(head),c=row->count;char digits[4];int d=0;
        do{digits[d++]=(char)('0'+c%10);c/=10;}while(c && d<3);
        head[n++]=' ';head[n++]='x';while(d)head[n++]=digits[--d];head[n]=0;
    }
    strcpy(type,"(");strcat(type,row->type);strcat(type,")");
    strcpy(id,"\"");strcat(id,row->id);strcat(id,"\"");
    if(!kit_token(out,size,&used,&column,width,head,NULL) || !kit_token(out,size,&used,&column,width,type,NULL))return -1;
    for(j=0;j<AW_WEAPON_KIT_STATS;j++){
        if(!strcmp(row->stat[j],"-"))continue;
        if(!kit_token(out,size,&used,&column,width,!j && row->kind!='W'?"damage":labels[j],row->stat[j]))return -1;
    }
    if(!kit_token(out,size,&used,&column,width,equippable?"equip":"carry",id))return -1;
    for(j=0;out[j];j++)if(out[j]=='\n')lines++;
    return lines;
}

/* dbg weapon / dbg gear (WEAPONS-57): which box a catalogue row belongs in, its order there and its line. Weapons by
 * the original's type (WPDT, the row's subtype: 0 short blade .. 11 thrown, 12 arrow, 13 bolt), then the shields;
 * armour by its piece (ARMO type 0..10, the shield aside) and weight class, clothing by its piece (CLOT 0..9). */
static const char *const gear_weapons[14]={"Short blade","Long blade","Long blade 2H","Blunt","Blunt 2H","Staff",
    "Spear","Axe","Axe 2H","Bow","Crossbow","Thrown","Arrow","Bolt"};
static const char *const gear_armour[11]={"Helmet","Cuirass","Pauldron L","Pauldron R","Greaves","Boots",
    "Gauntlet L","Gauntlet R","Shield","Bracer L","Bracer R"};
static const char *const gear_clothes[10]={"Pants","Shoes","Shirt","Belt","Robe","Glove R","Glove L","Skirt","Ring",
    "Amulet"};
static const char *const gear_classes[3]={"light","medium","heavy"};
int AW_GearBoxKind(const aw_inventory_item_t *it){
    if(!it)return AW_GEARBOX_NONE;
    if(it->category==AW_INV_WEAPON)return it->subtype>=0 && it->subtype<14?AW_GEARBOX_WEAPON:AW_GEARBOX_NONE;
    if(it->category==AW_INV_ARMOUR){
        if(it->subtype==8)return AW_GEARBOX_WEAPON;
        return it->subtype>=0 && it->subtype<11?AW_GEARBOX_GEAR:AW_GEARBOX_NONE;
    }
    if(it->category==AW_INV_CLOTHING)return it->subtype>=0 && it->subtype<10?AW_GEARBOX_GEAR:AW_GEARBOX_NONE;
    return AW_GEARBOX_NONE;
}
int AW_GearBoxOrder(const aw_inventory_item_t *it){
    switch(AW_GearBoxKind(it)){
    case AW_GEARBOX_WEAPON:return it->category==AW_INV_WEAPON?it->subtype:14+(it->shield_class>=0 && it->shield_class<3?it->shield_class:0);
    case AW_GEARBOX_GEAR:
        if(it->category==AW_INV_ARMOUR)return it->subtype*3+(it->shield_class>=0 && it->shield_class<3?it->shield_class:0);
        return 40+it->subtype;
    default:return -1;
    }
}
int AW_GearBoxLabel(const aw_inventory_item_t *it,char *out,int size){
    char type[32];const char *head;int n,ok;
    if(!out || size<8 || AW_GearBoxKind(it)==AW_GEARBOX_NONE)return -1;
    ok=(it->flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))==(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED);
    if(it->category==AW_INV_WEAPON)head=gear_weapons[it->subtype];
    else if(it->category==AW_INV_CLOTHING)head=gear_clothes[it->subtype];
    else head=gear_armour[it->subtype];
    strcpy(type,head);
    if(it->category==AW_INV_ARMOUR && it->shield_class>=0 && it->shield_class<3){
        strcat(type," ");strcat(type,gear_classes[it->shield_class]);
    }
    n=snprintf(out,(size_t)size,"%-17s %s%s",type,it->name[0]?it->name:it->id,ok?"":" (carry only)");
    if(n<0)return -1;
    return n<size?n:size-1;
}
/* INVENTORY-DOUBLECLICK-62 (aw_inventory.h): the window's double-click and its count box, pure */
int AW_InventoryDoubleClick(int last_row,double last_time,int row,double now){
    return row>=0 && row==last_row && now>=last_time && now-last_time<=AW_INV_DOUBLE_CLICK_SECONDS;
}
int AW_InventorySliderCount(int x,int rail_x,int rail_w,int max){
    if(max<=1 || rail_w<2)return max<1?1:max;
    if(x<=rail_x)return 1;
    if(x>=rail_x+rail_w-1)return max;
    return 1+(int)(((long)(x-rail_x)*(long)(max-1)+(long)(rail_w-1)/2)/(long)(rail_w-1));
}
int AW_InventorySliderX(int count,int rail_x,int rail_w,int max){
    if(max<=1 || rail_w<2)return rail_x;
    if(count<1)count=1;
    if(count>max)count=max;
    return rail_x+(int)(((long)(count-1)*(long)(rail_w-1)+(long)(max-1)/2)/(long)(max-1));
}
int AW_InventoryCountType(int count,int fresh,int key,int max){
    if(key=='\b')return fresh?0:count/10;
    if(key<'0' || key>'9')return count;
    count=fresh?key-'0':count*10+(key-'0');
    return count>max?max:count;
}
/* DBG-GIVE-MONEY-62: a count in at most four characters, by OpenMW 0.51 mwgui/itemwidget.cpp getCountString (the small
 * text rule): up to 9999 as it is, then thousands "k", millions "m", thousands of millions "b", whole numbers only */
int AW_InventoryCountText(long count,char *out,int size){
    if(!out || size<6)return -1;
    if(count>999999999L)return snprintf(out,(size_t)size,"%ldb",count/1000000000L);
    if(count>999999L)return snprintf(out,(size_t)size,"%ldm",count/1000000L);
    if(count>9999L)return snprintf(out,(size_t)size,"%ldk",count/1000L);
    return snprintf(out,(size_t)size,"%ld",count);
}
/* INVENTORY-EQUIP-HINTS-67 (aw_inventory.h): one action per item kind, from the catalogue row alone (the builder's
 * class flag, the alchemy kind, the category, the enchantment's kind). The order matters: a worn or wieldable class is
 * Equip / Unequip whatever else it carries (a Cast When Used amulet is still worn first, as in the original); a Cast
 * Once item that is not worn is used up by its cast (SCROLL-CAST-64, the maintainer's decision of 18 November 2026:
 * a scroll is used, not read; its text is in the item's information box); a potion, an ingredient or an apparatus is
 * used; any other book or note is read. */
int AW_InventoryItemAction(const aw_inventory_item_t *it,int worn){
    if(!it)return AW_INV_ACT_NONE;
    if(it->flags&AW_INV_EQUIP)return worn?AW_INV_ACT_UNEQUIP:AW_INV_ACT_EQUIP;
    if(it->enchant_kind==AW_ENCH_ONCE && it->enchantment[0])return AW_INV_ACT_CAST;
    if(AW_INV_USABLE_KIND(it))return AW_INV_ACT_USE;
    if(it->category==AW_INV_BOOK)return AW_INV_ACT_READ;
    return AW_INV_ACT_NONE;
}
/* the original's words (Morrowind.esm sEquip, sUnequip, sUse; a book has no word of its own: "Read"), NULL for none */
const char *AW_InventoryActionWord(int action){
    switch(action){
    case AW_INV_ACT_EQUIP:return "Equip";
    case AW_INV_ACT_UNEQUIP:return "Unequip";
    case AW_INV_ACT_USE:case AW_INV_ACT_CAST:return "Use";
    case AW_INV_ACT_READ:return "Read";
    }
    return NULL;
}
/* GEAR-DURABILITY-REPAIR-PLAY-73: the words of IT's ACTION where the window shows them (the key line, the right
 * button's menu, the information box's button): a repair tool's Use says what it opens, "Use to repair items" (the
 * maintainer's wording of 9 December 2026), a lockpick's and a probe's Equip what they are held for, "Equip to pick
 * locks" and "Equip to disarm"; any other item, and a held tool's Unequip, AW_InventoryActionWord's. AmiWind's words:
 * the original names no action (an item is dropped on the character picture, OpenMW inventorywindow.cpp
 * onAvatarClicked). Each fits the key line after its keys "E/Enter " (20 characters at most: "Equip to disarm traps"
 * would not, and the key line leaves out a token that does not fit). Declared here and by its callers (aw_worldui.c),
 * not in aw_inventory.h.
 * INVENTORY-APPARATUS-ALCHEMY-WORD-74 (the maintainer's direction of 16 December 2026: the inventory says what the item
 * does, and every item that opens the alchemy window is tied to that action there): an alchemy row's Use says what it
 * does, "Drink" for a potion, "Eat" for an ingredient (the right button's menu had its own table for these two; the
 * key line and the information box said "Use") and "Alchemy" for a piece of apparatus, whose use opens the alchemy
 * window (OpenMW mwclass/apparatus.cpp use: ActionAlchemy; "Alchemy" is the game's own name of the skill,
 * sSkillAlchemy). This is the one word table of the window: the key line ("E/Enter drink", "E/Enter
 * eat", "E/Enter alchemy"), the right button's menu, the count box's question and the information box's button all
 * take it, and AW_InventoryItemDoneWord below is its past. Every word is measured in the box's button
 * (tests/aga_ui_layout_test.c action_words). */
const char *AW_InventoryItemActionWord(const aw_inventory_item_t *it,int action);
const char *AW_InventoryItemActionWord(const aw_inventory_item_t *it,int action){
    if(it && (it->flags&AW_INV_TOOL)){
        if(action==AW_INV_ACT_USE && it->tool_kind==AW_TOOL_REPAIR)return "Use to repair items";
        if(action==AW_INV_ACT_EQUIP && it->tool_kind==AW_TOOL_PICK)return "Equip to pick locks";
        if(action==AW_INV_ACT_EQUIP && it->tool_kind==AW_TOOL_PROBE)return "Equip to disarm";
    }
    if(it && (it->flags&AW_INV_ALCHEMY) && action==AW_INV_ACT_USE){
        if(it->alchemy_kind==AW_ALCHEMY_POTION)return "Drink";
        if(it->alchemy_kind==AW_ALCHEMY_INGREDIENT)return "Eat";
        if(it->alchemy_kind==AW_ALCHEMY_APPARATUS)return "Alchemy";
    }
    return AW_InventoryActionWord(action);
}
/* INVENTORY-APPARATUS-ALCHEMY-WORD-74: the word of what IT's Use did, for the notice box over the list
 * (INVENTORY-USE-NO-RESULT-NOTICE-72: "Drank <name>", "Ate <name>", "Drank 3 <name>"): a potion's "Drank", an
 * ingredient's "Ate", any other use "Used" (an apparatus and a repair tool open their windows and say nothing).
 * Declared here and by its callers (aw_worldui.c), as the word above. */
const char *AW_InventoryItemDoneWord(const aw_inventory_item_t *it);
const char *AW_InventoryItemDoneWord(const aw_inventory_item_t *it){
    if(it && (it->flags&AW_INV_ALCHEMY)){
        if(it->alchemy_kind==AW_ALCHEMY_POTION)return "Drank";
        if(it->alchemy_kind==AW_ALCHEMY_INGREDIENT)return "Ate";
    }
    return "Used";
}

#ifndef AW_INVENTORY_RULES_ONLY
#include "aw_ledger.h"
#include "aw_maps.h"
#include "aw_iteminfo.h"
/* STEAL-WITNESSED-NO-CRIME-61: COUNT of item ID (VALUE each) taken from OWNER (a faction when FACTION) is a theft:
 * the crime rules decide it (aw_crime.c sets the hook; NULL: no crime layer, the pure fixtures) */
void (*aw_inventory_theft)(const char *owner,int faction,const char *id,int count,int value);
static void theft(const char *owner,int faction,const char *id,int count,int value){
    if(aw_inventory_theft)aw_inventory_theft(owner,faction,id,count,value);
}
/* OWNED-FACTION-RANK-GLOBAL-IGNORED-67 (aw_inventory.h): whether an owner holds what it owns against the player now;
 * the rank its placement asks of a member and the global variable that frees it come with the owner (own_rule_t) */
int (*aw_owner_holds)(const char *owner,int faction,int rank,const char *global);
typedef struct {int rank;char global[AW_LEDGER_STOLEN_ID+1];} own_rule_t;
static int owner_holds(const char *owner,int faction,const own_rule_t *rule){
    return !aw_owner_holds || aw_owner_holds(owner,faction,rule->rank,rule->global);
}
#define INV_ROW 512
extern int com_fopen_buffer;   /* aw_fopenbuf.c: the buffer of the next COM_FOpenFile (0: 16 KiB) */
static edict_t *drop_entity[AW_INVENTORY_DROPS];
static char drop_label[AW_INVENTORY_DROPS][96];
static model_t *inventory_world;
static char model_names[AW_INVENTORY_MODELS][64];
static int model_names_used;
static const char *drop_reason="Cannot place item here; kept.";
const char *AW_InventoryDropReason(void){return drop_reason;}
/* CELL-CHANGES-59: the drops of the world change list this map shows (aw_ledger_drops.c keeps the rows, map-wide,
 * with no ceiling; these edicts are this map's: made at every map and again when the outdoor cell is read again).
 * One map shows at most AW_INVENTORY_DROPS of them at once: the edicts every map keeps for drops
 * (tools/map_engine_limits.py runtime_edicts). */
typedef struct {uint32_t key;edict_t *e;char label[96];} map_drop_t;
#define MAP_DROP_BYTES 104
AW_RESIDENT_GROWS("drops shown on the loaded map (CELL-CHANGES-59)",AW_INVENTORY_DROPS,MAP_DROP_BYTES);
static map_drop_t *map_drops;static int map_drop_count;
/* room for one more entry; 0 when the map's drop edicts are used up or memory says no */
static int map_drop_room(void){
    if(map_drop_count>=AW_INVENTORY_DROPS)return 0;
    if(!map_drops && !(map_drops=(map_drop_t *)AW_TryMalloc(AW_INVENTORY_DROPS*sizeof(map_drop_t))))return 0;
    return 1;
}
static void map_drop_add(uint32_t key,edict_t *e,const char *label){
    map_drop_t *d=&map_drops[map_drop_count++];
    d->key=key;d->e=e;Q_strcpy_bounded(d->label,label,sizeof(d->label));
}
static void ledger_drop_entity(edict_t *e,int model,const float *at,float yaw){
    e->v.classname=ED_NewString("aw_inventory_drop")-pr_strings;
    e->v.model=sv.model_precache[model]-pr_strings;e->v.modelindex=model;
    e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;
    VectorCopy(at,e->v.origin);VectorCopy(at,e->v.oldorigin);
    e->v.angles[0]=e->v.angles[2]=0;e->v.angles[1]=yaw;
    SV_LinkEdict(e,false);
}
static unsigned long inv_u32(const byte *p){return (unsigned long)p[0]|((unsigned long)p[1]<<8)|((unsigned long)p[2]<<16)|((unsigned long)p[3]<<24);}
static int inv_field(char *out,const byte *raw,int n){
    int i;if(!memchr(raw,0,n))return 0;
    for(i=0;raw[i];i++)if(raw[i]<32)return 0;
    memcpy(out,raw,n);return 1;
}
/* the made items' store (aw_actorstate.c AW_MadeItemAt), set by the script host when it starts; none in the tools' tests */
const aw_made_item_t *(*aw_inventory_made_item)(int index);
/* ALCHEMY-61 (aw_inventory.h): set by aw_alchemy.c; NULL in the fixtures */
int (*aw_inventory_use)(const aw_inventory_item_t *it);
int (*aw_inventory_command)(void);
int AW_InventoryUsable(const aw_inventory_item_t *it){return it && aw_inventory_use && AW_INV_USABLE_KIND(it);}
static FILE *inv_batch_file;static int inv_batch_size;static long inv_batch_base,inv_batch_wanted;   /* AW_InventoryBatchBegin */
/* ENCHANTING-61: a soul gem's id (OpenMW 0.53 mwclass/misc.cpp isSoulGem: it starts with "misc_soulgem", any case) */
static int inv_soul_gem(const char *id){
    static const char prefix[]="misc_soulgem";int i;
    for(i=0;prefix[i];i++){int c=(unsigned char)id[i];if(c>='A' && c<='Z')c+=32;if(c!=prefix[i])return 0;}
    return 1;
}
/* One items.awi row (512 bytes) into OUT; 0 when it is not a row this engine reads. Shared by the file's search and the
 * area tables' item records (AREA-TABLES-59, area_item). */
static int inv_parse_row(const byte *row,aw_inventory_item_t *out){
    aw_inventory_item_t value;uint32_t bits;
            if(!memchr(row,0,64))return 0;
            memset(&value,0,sizeof(value));
            if(!inv_field(value.id,row,64) || !inv_field(value.name,row+64,96) ||
               !inv_field(value.model,row+184,64) || !inv_field(value.icon,row+248,64) ||
               !inv_field(value.enchantment,row+312,64) || !inv_field(value.script,row+376,64))return 0;
            value.category=(int)inv_u32(row+160);value.subtype=(int)(int32_t)inv_u32(row+164);
            value.value=(int)inv_u32(row+168);bits=(uint32_t)inv_u32(row+172);memcpy(&value.weight,&bits,4);
            value.slots=(uint32_t)inv_u32(row+176);value.flags=(uint32_t)inv_u32(row+180);
            value.weapon=(int)inv_u32(row+440);value.weapon_skill=(int)inv_u32(row+444);
            {int n;for(n=0;n<6;n++)value.damage[n]=(int)inv_u32(row+448+n*4);}
            bits=(uint32_t)inv_u32(row+472);memcpy(&value.reach,&bits,4);
            bits=(uint32_t)inv_u32(row+476);memcpy(&value.speed,&bits,4);
            bits=(uint32_t)inv_u32(row+480);memcpy(&value.health,&bits,4);
            bits=(uint32_t)inv_u32(row+484);memcpy(&value.armor,&bits,4);
            value.shield_class=(int)inv_u32(row+488);value.armor_skill_base=(int)inv_u32(row+492);
            if(value.flags&AW_INV_ALCHEMY){
                /* ALCHEMY-61: the alchemy block in place of the weapon and armour numbers (aw_inventory.h) */
                int n,used;
                value.weapon=0;value.weapon_skill=26;memset(value.damage,0,sizeof(value.damage));
                value.reach=value.speed=value.health=value.armor=0;value.shield_class=value.armor_skill_base=0;
                value.alchemy_kind=row[440];value.alchemy_count=row[441];
                bits=(uint32_t)inv_u32(row+444);memcpy(&value.apparatus_quality,&bits,4);
                if(row[442] || row[443] || value.alchemy_count>AW_INV_ALCHEMY_EFFECTS ||
                   (value.alchemy_kind==AW_ALCHEMY_INGREDIENT && (value.category!=AW_INV_INGREDIENT || value.alchemy_count!=4)) ||
                   (value.alchemy_kind==AW_ALCHEMY_POTION && value.category!=AW_INV_POTION) ||
                   (value.alchemy_kind==AW_ALCHEMY_APPARATUS && (value.category!=AW_INV_MISC || value.subtype<0 ||
                    value.subtype>3 || value.alchemy_count || !(value.apparatus_quality>0 && value.apparatus_quality<=100))) ||
                   value.alchemy_kind<AW_ALCHEMY_INGREDIENT || value.alchemy_kind>AW_ALCHEMY_APPARATUS ||
                   (value.alchemy_kind!=AW_ALCHEMY_APPARATUS && value.apparatus_quality!=0))return 0;
                for(n=0;n<AW_INV_ALCHEMY_EFFECTS;n++){
                    const byte *e=row+448+n*6;aw_alchemy_effect_t *x=&value.alchemy[n];
                    used=n<value.alchemy_count;
                    x->effect=e[0];x->arg=e[1];x->duration=(unsigned short)(e[2]|(e[3]<<8));x->magnitude=(unsigned short)(e[4]|(e[5]<<8));
                    if(!used && (e[0] || e[1] || e[2] || e[3] || e[4] || e[5]))return 0;
                    if(used && (x->effect>142 && !(x->effect==AW_ALCHEMY_NO_EFFECT && value.alchemy_kind==AW_ALCHEMY_INGREDIENT)))return 0;
                }
            }
            value.enchant_kind=row[496];bits=(uint32_t)inv_u32(row+500);memcpy(&value.charge_max,&bits,4);
            if(value.enchant_kind>AW_ENCH_CONSTANT || row[497] || row[498] || row[499] ||
               !(value.charge_max>=0 && value.charge_max<=1000000) ||
               (!value.enchant_kind && value.charge_max!=0) || (value.enchant_kind && !value.enchantment[0]))return 0;
            if(value.flags&AW_INV_LIGHT){
                /* A carried light: burn time (AW_LIGHT_INFINITE, or 0..: 0 a light already burnt out,
                 * LIGHT-TIME-ZERO-BURNT-OUT-73), colour, radius in subtype. */
                value.light_time=(int)(int32_t)inv_u32(row+504);value.light_radius=value.subtype;
                memcpy(value.light_colour,row+508,3);
                /* byte 511 (HELD-LIGHT-OWN-MODEL-61): 0 an older catalogue, else AW_LIGHT_FLAGS_SET | flicker | fire */
                value.light_flags=row[511];
                if((row[511] && (!(row[511]&AW_LIGHT_FLAGS_SET) || (row[511]&~(AW_LIGHT_FLAGS_SET|AW_LIGHT_FLICKER|AW_LIGHT_FIRE)))) ||
                   value.category!=AW_INV_MISC || value.light_radius<1 || value.light_radius>65535 ||
                   (value.light_time!=AW_LIGHT_INFINITE && (value.light_time<0 || value.light_time>1000000)))return 0;
            }else{int n;value.enchant_capacity=row[504]|(row[505]<<8);   /* the record's enchantment points */
                  /* byte 506: a weapon's magical (1) and silver (2) flags (RESIST-NORMAL-WEAPONS-61) */
                  value.weapon_flags=row[506];
                  if(value.weapon_flags&~3 || (value.weapon_flags && value.category!=AW_INV_WEAPON))return 0;
                  for(n=507;n<512;n++)if(row[n])return 0;}
            if(value.flags&AW_INV_TOOL){
                /* LOCKPICK-OPEN-67, REPAIR-WITH-TOOLS-70: a lockpick, probe or repair tool (aw_inventory.h): its kind,
                 * its quality (the row's armor), its uses (health) */
                if(value.category!=AW_INV_MISC || value.subtype<0 || value.subtype>2 || (value.flags&(AW_INV_ALCHEMY|AW_INV_LIGHT)) ||
                   !(value.armor>0 && value.armor<=100) || !(value.health>=1 && value.health<=65535) || value.weapon ||
                   (value.subtype==AW_TOOL_REPAIR-1 && value.slots) ||
                   (value.subtype!=AW_TOOL_REPAIR-1 && value.slots && value.slots!=(1U<<AW_SLOT_RIGHT)))return 0;
                value.tool_kind=value.subtype+1;value.tool_quality=value.armor;value.armor=0;
            }
            if(value.category<1 || value.category>7 || value.value<0 ||
               !(value.weight>=0 && value.weight<=1000000) ||
               (value.slots&~((1U<<AW_INVENTORY_SLOTS)-1)) ||
               (value.flags&~(127U|AW_INV_BEAST_HEAD|AW_INV_BEAST_FEET|AW_INV_TOOL|AW_INV_KEY)) ||
               ((value.flags&AW_INV_KEY) && value.category!=AW_INV_MISC) ||
               value.weapon<0 || value.weapon>14 || (INV_AMMO(value.weapon) && value.category!=AW_INV_WEAPON) ||
               value.weapon_skill<0 || value.weapon_skill>=27 ||
               !(value.reach>=0 && value.reach<=100) ||
               !(value.speed>=0 && value.speed<=100) ||
               !(value.health>=0 && value.health<=65535) ||
               !(value.armor>=0 && value.armor<=65535) ||
               value.shield_class<0 || value.shield_class>2 ||
               value.armor_skill_base<0 || value.armor_skill_base>10000)return 0;
            {int n;for(n=0;n<6;n++)if(value.damage[n]<0 || value.damage[n]>255)return 0;}
            if(value.damage[0]>value.damage[1] || value.damage[2]>value.damage[3] ||
               value.damage[4]>value.damage[5])return 0;
            if(value.flags&AW_INV_EQUIP_SUPPORTED){
                if(!(value.flags&AW_INV_EQUIP) || !value.slots)return 0;
                /* INVENTORY-EQUIP-KINDS-NOT-YET-67: an arrow or a bolt goes to the ammunition slot alone (no condition,
                 * reach or speed of its own); every other weapon to the right hand */
                if(value.category==AW_INV_WEAPON && INV_AMMO(value.weapon) && value.slots!=(1U<<AW_SLOT_AMMUNITION))return 0;
                if(value.category==AW_INV_WEAPON && !INV_AMMO(value.weapon) &&
                   (value.slots!=(1U<<AW_SLOT_RIGHT) || value.weapon<1 ||
                    !(value.health>0 && value.reach>0 && value.speed>0)))return 0;
                if(value.category==AW_INV_ARMOUR &&
                   (AW_InventoryArmourSlot(value.subtype)<0 || value.slots!=(1U<<AW_InventoryArmourSlot(value.subtype)) ||
                    !(value.health>0) || value.armor_skill_base<1))return 0;
            }
            /* a world model from the item model table (progs/items/, ITEM-WORLD-MODELS-58) or a tool run's own (progs/inv/) */
            if((value.model[0] && ((strncmp(value.model,"progs/inv/",10) && strncmp(value.model,"progs/items/",12)) ||
                                   strstr(value.model,".."))) ||
               (value.icon[0] && (strncmp(value.icon,"gfx/inv/",8) || strstr(value.icon,".."))))return 0;
            /* ENCHANTING-61 (aw_inventory.h AW_INV_SOUL_GEM): from the id, after the catalogue's own flags were checked */
            if(value.category==AW_INV_MISC && !(value.flags&(AW_INV_TOOL|AW_INV_ALCHEMY|AW_INV_LIGHT)) &&
               inv_soul_gem(value.id))value.flags|=AW_INV_SOUL_GEM;
    *out=value;return 1;
}
/* AREA-TABLES-59: the item records already read (from the area tables, or from items.awi while an area loads): the
 * carried items and the area's, so the inventory, the strip and a take read no file in play. Kept across areas (the
 * records never change), the oldest replaced; INV_CACHE entries (about 520 bytes each). */
#define INV_CACHE 256
static aw_inventory_item_t *inv_cache;static int inv_cache_used,inv_cache_next;
static int inv_cache_find(const char *id,aw_inventory_item_t *out){
    int i;
    for(i=0;i<inv_cache_used;i++)if(!AW_InventoryCompare(inv_cache[i].id,id)){*out=inv_cache[i];return 1;}
    return 0;
}
static void inv_cache_put(const aw_inventory_item_t *item){
    if(!inv_cache && !(inv_cache=(aw_inventory_item_t *)AW_TryMalloc(INV_CACHE*sizeof(*inv_cache))))return;
    if(inv_cache_used<INV_CACHE)inv_cache[inv_cache_used++]=*item;
    else{inv_cache[inv_cache_next]=*item;inv_cache_next=(inv_cache_next+1)%INV_CACHE;}
}
static int area_item(const char *id,aw_inventory_item_t *out);
static int inv_batch_open(void);
#define WEIGHT_MEMO 8
static struct {char id[64];float weight;} weight_memo[WEIGHT_MEMO];static int weight_next;
static int area_loading;
static unsigned long area_fallback[4];     /* disk searches in play: items.awi, focus.awf contents/owner, placed id, icons */
/* STATS-GYM-73, DBG-GYM-KITS-73 (aw_gym.c sets it; NULL elsewhere): a gym copy (its id the base id after "aw_gym_"):
 * the base row with the gym's name and value, read by the gym; 0 when it is none */
int (*aw_inventory_gym_item)(const char *id,aw_inventory_item_t *out);
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    FILE *f=NULL;byte head[8],row[INV_ROW];int size,lo=0,hi,mid,cmp;long base;
    aw_inventory_item_t value;
    if(!out || !inv_id(id,64))return 0;
    if(aw_inventory_gym_item && !strncmp(id,"aw_gym_",7))return aw_inventory_gym_item(id,out);
    /* AREA-TABLES-59: the records in memory first, then the loaded areas' items; a miss searches items.awi */
    if(strncmp(id,AW_MADE_ITEM_PREFIX,sizeof(AW_MADE_ITEM_PREFIX)-1)){
        if(inv_cache && inv_cache_find(id,out))return 1;
        if(area_item(id,out)){inv_cache_put(out);return 1;}
        if(!area_loading)area_fallback[0]++;
    }
    if(!strncmp(id,AW_MADE_ITEM_PREFIX,sizeof(AW_MADE_ITEM_PREFIX)-1)){
        /* an item the player had enchanted (Enchanting; aw_actorstate.c): its base item with the made name, cast
         * type and charge; its effects are the made item's own */
        const aw_made_item_t *m=aw_inventory_made_item?aw_inventory_made_item(atoi(id+sizeof(AW_MADE_ITEM_PREFIX)-1)):NULL;
        if(!m || !strncmp(m->base,AW_MADE_ITEM_PREFIX,sizeof(AW_MADE_ITEM_PREFIX)-1) || !AW_InventoryRead(m->base,out))return 0;
        Q_snprintf(out->id,sizeof(out->id),"%s",id);Q_snprintf(out->name,sizeof(out->name),"%s",m->name);
        if(m->cast_type==AW_MADE_POTION){
            /* ALCHEMY-61: a made potion: the bottle of its base potion, its own name, weight, value and effects */
            int k;
            if(out->category!=AW_INV_POTION || out->alchemy_kind!=AW_ALCHEMY_POTION || m->effects<1 ||
               m->effects>AW_INV_ALCHEMY_EFFECTS || !(m->charge>=0 && m->charge<=1000000) ||
               !(m->charge_max>=0 && m->charge_max<=1000000))return 0;
            out->weight=m->charge;out->value=(int)m->charge_max;out->script[0]=0;out->flags&=~AW_INV_SCRIPTED;
            out->alchemy_count=(unsigned char)m->effects;memset(out->alchemy,0,sizeof(out->alchemy));
            for(k=0;k<m->effects;k++){
                const aw_spell_effect_t *e=&m->effect[k];
                if(e->effect<0 || e->effect>142)return 0;
                out->alchemy[k].effect=(unsigned char)e->effect;
                out->alchemy[k].arg=(unsigned char)(e->skill>=0?e->skill:e->attribute>=0?e->attribute:0xFF);
                out->alchemy[k].duration=e->duration;out->alchemy[k].magnitude=e->magnitude_max;
            }
            return 1;
        }
        Q_snprintf(out->enchantment,sizeof(out->enchantment),"%s",id);
        out->enchant_kind=m->cast_type+1;out->charge_max=m->charge_max;out->enchant_capacity=0;
        return 1;
    }
    /* a binary search of whole rows: one row per step through a row-sized buffer, not 16 KiB (TRADEHOUSE-LONG-FRAME-59:
     * the strip's names for one basket took about 1 s); inside AW_InventoryBatchBegin/End the file stays open */
    if(inv_batch_wanted)inv_batch_open();
    if(inv_batch_file){f=inv_batch_file;size=inv_batch_size;base=inv_batch_base;}
    else{
        com_fopen_buffer=INV_ROW;size=COM_FOpenFile("inventory/items.awi",&f);com_fopen_buffer=0;
        if(!f)return 0;
        base=ftell(f);
    }
    if(fseek(f,base,SEEK_SET))goto bad;
    if(size<8 || fread(head,1,8,f)!=8 || memcmp(head,"AWI2",4))goto bad;
    hi=(int)inv_u32(head+4);if(hi<1 || hi>65536 || size!=8+hi*INV_ROW)goto bad;
    hi--;
    while(lo<=hi){
        mid=lo+(hi-lo)/2;
        if(fseek(f,base+8+(long)mid*INV_ROW,SEEK_SET) || fread(row,1,INV_ROW,f)!=INV_ROW)goto bad;
        if(!memchr(row,0,64))goto bad;
        cmp=AW_InventoryCompare((char *)row,id);
        if(cmp<0)lo=mid+1;else if(cmp>0)hi=mid-1;else{
            if(!inv_parse_row(row,&value))goto bad;
            if(f!=inv_batch_file)fclose(f);
            if(area_loading)inv_cache_put(&value);   /* the carried items read with an area load */
            /* the weight of the last reads (ENCUMBRANCE-INCOMPLETE-61): a pickup reads the record, then the new row
             * asks for its weight (inv_weight) without a second search */
            Q_strcpy_bounded(weight_memo[weight_next].id,value.id,sizeof(weight_memo[0].id));
            weight_memo[weight_next].weight=value.weight;weight_next=(weight_next+1)%WEIGHT_MEMO;
            *out=value;return 1;
        }
        CDAudio_Update();S_ExtraUpdate();
    }
 bad: if(f!=inv_batch_file)fclose(f);
    return 0;
}
/* dbg weapon / dbg gear (WEAPONS-57): the whole catalogue read once in file order, 32 rows a read (16 KiB, freed after);
 * debug only, never in play. */
#define SCAN_ROWS 32
int AW_InventoryScan(void (*each)(void *ctx,const aw_inventory_item_t *it),void *ctx){
    FILE *f=NULL;byte head[8],*rows;int size,n,i,k,got,read=0;aw_inventory_item_t value;
    if(!each)return -1;
    size=COM_FOpenFile("inventory/items.awi",&f);
    if(!f)return -1;
    if(size<8 || fread(head,1,8,f)!=8 || memcmp(head,"AWI2",4)){fclose(f);return -1;}
    n=(int)inv_u32(head+4);
    if(n<1 || n>65536 || size!=8+n*INV_ROW || !(rows=(byte *)AW_TryMalloc(SCAN_ROWS*INV_ROW))){fclose(f);return -1;}
    for(i=0;i<n;i+=got){
        got=n-i<SCAN_ROWS?n-i:SCAN_ROWS;
        if(fread(rows,INV_ROW,(size_t)got,f)!=(size_t)got)break;
        for(k=0;k<got;k++){
            if(!memchr(rows+k*INV_ROW,0,64) || !inv_parse_row(rows+k*INV_ROW,&value))continue;
            each(ctx,&value);read++;
        }
        CDAudio_Update();S_ExtraUpdate();
    }
    free(rows);fclose(f);
    return read;
}
/* INVENTORY-ORIGINAL-LIMITS-61: the record of every carried kind (count above 0), each handed to ROW with its item
 * row (NULL record when the catalogue has none). The records in memory first (the records cache, the loaded areas);
 * the rest by one search each when there are few (at most CARRIED_SEARCHES), else in one pass over items.awi in file
 * order (AW_InventoryScan: 16 KiB reads, no seeks), merged against the missing ids sorted the same way: at 400 kinds
 * one pass instead of 400 binary searches (about 140 ms each on FS-UAE: a 55 s arrival in the v0.0.61 session).
 * Records read from the file go into the records cache. */
#define CARRIED_SEARCHES 8
static int carried_cmp(const void *a,const void *b){
    return AW_InventoryCompare(AW_ITEM_ID(&aw_state,*(const int *)a),AW_ITEM_ID(&aw_state,*(const int *)b));
}
/* a carried kind's record weighs its row (the total is summed again after, AW_ItemsWeigh) */
static void carried_warm(void *ctx,int r,const aw_inventory_item_t *it,int file_row){
    aw_item_row_t *row=AW_ITEM_ROW(&aw_state,r);(void)ctx;(void)file_row;
    if(it){row->weight=it->weight;AW_ITEM_SET_FLAG(row,AW_ITEM_WEIGHED);}
}
/* the pass: the file in 32-row reads, each row's id compared with the next carried id (both in the file's order);
 * only a matching row is parsed. Matched rows are handed over with their file row; DONE marks them. */
#define CARRIED_CHUNK 32
static int carried_pass(const int *order,int n,unsigned char *done,
                        void (*row)(void *,int,const aw_inventory_item_t *,int),void *ctx,int cache){
    FILE *f=NULL;byte head[8],*rows;int size,total,i,k,got,at=0,cmp,found=0;aw_inventory_item_t value;
    size=COM_FOpenFile("inventory/items.awi",&f);if(!f)return -1;
    if(size<8 || fread(head,1,8,f)!=8 || memcmp(head,"AWI2",4)){fclose(f);return -1;}
    total=(int)inv_u32(head+4);
    if(total<1 || total>65536 || size!=8+total*INV_ROW || !(rows=(byte *)AW_TryMalloc(CARRIED_CHUNK*INV_ROW))){fclose(f);return -1;}
    for(i=0;i<total && at<n;i+=got){
        got=total-i<CARRIED_CHUNK?total-i:CARRIED_CHUNK;
        if(fread(rows,INV_ROW,(size_t)got,f)!=(size_t)got)break;
        for(k=0;k<got && at<n;k++){
            const char *rid=(const char *)rows+k*INV_ROW;
            if(!memchr(rid,0,64))continue;
            while(at<n && (cmp=AW_InventoryCompare(AW_ITEM_ID(&aw_state,order[at]),rid))<0)at++;
            while(at<n && !AW_InventoryCompare(AW_ITEM_ID(&aw_state,order[at]),rid)){
                if(!done[at] && inv_parse_row(rows+k*INV_ROW,&value)){
                    if(cache)inv_cache_put(&value);
                    row(ctx,order[at],&value,i+k);done[at]=1;found++;
                }
                at++;
            }
        }
        CDAudio_Update();S_ExtraUpdate();
    }
    free(rows);fclose(f);return found;
}
/* a loaded save's rows weighed at once (aw_save.c AW_SaveSpawn; ENCUMBRANCE-INCOMPLETE-61) */
static void inv_items_loaded(void){AW_InventoryCarried(carried_warm,NULL);AW_ItemsWeigh(&aw_state);}
int AW_InventoryCarried(void (*row)(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row),void *ctx){
    int i,n=AW_ItemCount(&aw_state),m=0;int *order;unsigned char *done;aw_inventory_item_t item;
    if(!row || n<1)return 0;
    if(!(order=(int *)AW_TryMalloc(sizeof(int)*n)))return -1;
    for(i=0;i<n;i++)if(AW_ITEM_ROW(&aw_state,i)->value>0)order[m++]=i;
    /* many kinds: the one pass straight away (no per-kind look in the records cache: 400 kinds x 256 entries of string
     * compares took 4.7 s on FS-UAE); few: the records in memory, else one search each */
    if(m>CARRIED_SEARCHES && (done=(unsigned char *)AW_TryCalloc((unsigned long)m,1))!=NULL){
        qsort(order,m,sizeof(int),carried_cmp);
        carried_pass(order,m,done,row,ctx,m<=INV_CACHE);
        for(i=0;i<m;i++)if(!done[i]){   /* not in the file: an enchanted item, or none */
            char id[64];strcpy(id,AW_ITEM_ID(&aw_state,order[i]));
            row(ctx,order[i],AW_InventoryRead(id,&item)?&item:NULL,-1);
        }
        free(done);free(order);return m;
    }
    AW_InventoryBatchBegin();
    for(i=0;i<m;i++){
        char id[64];strcpy(id,AW_ITEM_ID(&aw_state,order[i]));
        row(ctx,order[i],AW_InventoryRead(id,&item)?&item:NULL,-1);
    }
    AW_InventoryBatchEnd();
    free(order);return m;
}
/* one record by its row in items.awi (the file row AW_InventoryCarried handed over): one seek and one read, no search;
 * inside AW_InventoryBatchBegin/End the file stays open */
int AW_InventoryReadRow(int file_row,aw_inventory_item_t *out){
    FILE *f=NULL;byte head[8],row[INV_ROW];int size,total,ok=0;long base;
    if(file_row<0 || !out)return 0;
    if(inv_batch_wanted)inv_batch_open();
    if(inv_batch_file){f=inv_batch_file;size=inv_batch_size;base=inv_batch_base;}
    else{com_fopen_buffer=INV_ROW;size=COM_FOpenFile("inventory/items.awi",&f);com_fopen_buffer=0;if(!f)return 0;base=ftell(f);}
    if(!fseek(f,base,SEEK_SET) && size>=8 && fread(head,1,8,f)==8 && !memcmp(head,"AWI2",4) &&
       (total=(int)inv_u32(head+4))>file_row && size==8+total*INV_ROW &&
       !fseek(f,base+8+(long)file_row*INV_ROW,SEEK_SET) && fread(row,1,INV_ROW,f)==INV_ROW && memchr(row,0,64))
        ok=inv_parse_row(row,out);
    if(f!=inv_batch_file)fclose(f);
    return ok;
}
/* TRADEHOUSE-LONG-FRAME-59: several item reads in a row (the strip's names) share one open of items.awi.
 * AREA-TABLES-59: the open happens only when a read needs the file (the area tables and the records in memory answer
 * most of them: then no open at all). */
static int inv_batch_open(void){
    FILE *f=NULL;int size;
    if(inv_batch_file)return 1;
    com_fopen_buffer=INV_ROW;size=COM_FOpenFile("inventory/items.awi",&f);com_fopen_buffer=0;
    if(!f)return 0;
    inv_batch_file=f;inv_batch_size=size;inv_batch_base=ftell(f);
    return 1;
}
void AW_InventoryBatchBegin(void){inv_batch_wanted=1;}
void AW_InventoryBatchEnd(void){
    inv_batch_wanted=0;
    if(inv_batch_file){fclose(inv_batch_file);inv_batch_file=NULL;}
}
/* CHARGEN-NO-STARTING-CLOTHES-60: the player record's outfit (inventory/initial.awi: shirt, pants, shoes) is granted
 * and worn once per game, at the first scene spawn (AW_InventorySpawn), as the original dresses the player from the
 * start (OpenMW: the player's inventory is auto-equipped at a new game). Its own once-flag in the saved global table
 * (no new save field): the old guard was inventory.initialized, which every take sets, so a take in the Census
 * Office before the first inventory open skipped the outfit for good and the player stayed in underwear. A save from
 * before this fix gets the outfit once, as far as it is missing (existing counts and worn items win). */
#define INV_OUTFIT_KEY "amiwind:inventory:outfit"
int AW_InventoryBootstrap(void){
    /* every row read and checked first, then the room made and the once-flag set, then the items given: nothing
     * changes when a row is refused (the item table is not copied, aw_state.h OWNERSHIP) */
    FILE *f=NULL;byte head[8],*rows;int size,n,i,j,slot,amount;
    if(AW_StateGet(&aw_state,AW_GLOBAL,INV_OUTFIT_KEY)>0)return 1;
    size=COM_FOpenFile("inventory/initial.awi",&f);if(!f)return 0;
    if(size<8 || fread(head,1,8,f)!=8 || memcmp(head,"AWST",4)){fclose(f);return 0;}
    n=(int)inv_u32(head+4);
    if(n<0 || n>AW_ITEM_KINDS_MAX || size!=8+n*72){fclose(f);return 0;}
    rows=(byte *)AW_TryMalloc(n*72+1);if(!rows){fclose(f);return 0;}
    if(n && fread(rows,1,n*72,f)!=(size_t)(n*72))goto failed;
    for(i=0;i<n;i++){
        aw_inventory_item_t item;byte *row=rows+i*72;
        if(!memchr(row,0,64))goto failed;
        amount=(int)inv_u32(row+64);slot=(int)(int32_t)inv_u32(row+68);
        if(amount<1 || amount>999 || slot< -1 || slot>=AW_INVENTORY_SLOTS ||
           !AW_InventoryRead((char *)row,&item) || AW_ItemRefusal(&aw_state,item.id,amount)!=AW_ITEM_OK)goto failed;
        memset(row,0,64);strcpy((char *)row,item.id);
    }
    if(!AW_ItemReserve(&aw_state,n) || !AW_StateSet(&aw_state,AW_GLOBAL,INV_OUTFIT_KEY,1))goto failed;
    for(i=0;i<n;i++){
        byte *row=rows+i*72;
        amount=(int)inv_u32(row+64);slot=(int)(int32_t)inv_u32(row+68);
        j=AW_StateGet(&aw_state,AW_ITEM,(char *)row);
        /* Builds before inventory retained the original NPC-player outfit in
         * the body bake but had no mutable clothing ownership. Reconstruct that
         * known initial possession once; never grant quest loot/gold or regrant
         * an item after its first persistent drop. Existing counts win. */
        if(j<amount){
            AW_TX_CAUSE(("the starting outfit"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
            AW_ItemAdd(&aw_state,(char *)row,amount-j);   /* cannot refuse after the checks and the room */
            AW_TX_CAUSE_END();
        }
        if(slot>=0 && !aw_state.inventory.equipped[slot][0] && !AW_InventoryEquipped(&aw_state,(char *)row))
            strcpy(aw_state.inventory.equipped[slot],(char *)row);
    }
    fclose(f);free(rows);aw_state.inventory.initialized=1;AW_CombatEquipmentChanged();return 1;
 failed:
    fclose(f);free(rows);return 0;
}
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){
    /* the hands' and the ammunition slot's rows are kept by id (the shot asks for its round: no catalogue read per
     * shot, INVENTORY-EQUIP-KINDS-NOT-YET-67) */
    static char ids[3][64];static aw_inventory_item_t values[3];int index;
    const char *id;
    if(!out || slot<0 || slot>=AW_INVENTORY_SLOTS)return 0;
    id=aw_state.inventory.equipped[slot];
    if(!id[0] || AW_StateGet(&aw_state,AW_ITEM,id)<1)return 0;
    index=slot==AW_SLOT_RIGHT?0:slot==AW_SLOT_LEFT?1:slot==AW_SLOT_AMMUNITION?2:-1;
    if(index<0)return AW_InventoryRead(id,out);
    if(strcmp(ids[index],id)){
        ids[index][0]=0;
        if(!AW_InventoryRead(id,&values[index]))return 0;
        strcpy(ids[index],id);
    }
    if((values[index].flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))!=(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED) ||
       !(values[index].slots&(1U<<slot)))return 0;
    *out=values[index];return 1;
}
int AW_InventoryEquippedWeaponType(void){
    aw_inventory_item_t item;
    if(!AW_InventoryEquippedItem(AW_SLOT_RIGHT,&item) || item.category!=AW_INV_WEAPON || item.weapon<1)return -1;
    return item.weapon-1;
}
int AW_InventoryCanEquip(const aw_inventory_item_t *item){
    equip_refusal=NULL;
    if(!item || (item->flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))!=(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))return 0;
    /* a beast race (OpenMW 0.51 armor.cpp / clothing.cpp canBeEquipped): no piece over the head, nothing on the feet */
    if((equip_refusal=AW_InventoryBeastRefusal(item,aw_inventory_player_beast && aw_inventory_player_beast())))return 0;
    /* INVENTORY-EQUIP-KINDS-NOT-YET-67: arrows and bolts go to the ammunition slot whatever the hands hold, carried
     * being enough: they have no condition and nothing is drawn for them (OpenMW 0.53 mwclass/weapon.cpp hasItemHealth
     * 62-68 and canBeEquipped 293-306: the Ammo class has no health) */
    if(item->category==AW_INV_WEAPON && INV_AMMO(item->weapon))return AW_StateGet(&aw_state,AW_ITEM,item->id)>0;
    if(item->category==AW_INV_WEAPON || (item->category==AW_INV_ARMOUR && item->subtype==8)){
        int count=AW_StateGet(&aw_state,AW_ITEM,item->id);
        /* one copy of the kind is worn (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66: it becomes its own instance when the kind
         * has more, so a blow lands on it alone; before, a weapon or shield could be equipped only when exactly one
         * was carried); thrown weapons are held as their stack (OpenMW: the stack is the equipped item). The copy it
         * would take broken (ARMOUR-PIECE-NO-WEAR-73: also when only a broken copy is left beside a worn one): refused
         * with the original's line (weapon.cpp 293-294, armor.cpp 351-352: sInventoryMessage1) */
        if(count<1 || item->health<=0)return 0;
        if(AW_InventoryNextCopyCondition(&aw_state,item->id)<=0){equip_refusal="sInventoryMessage1";return 0;}
        return AW_ViewEquipmentReady();
    }
    /* ARMOUR-PIECE-NO-WEAR-73: an armour piece at 0 now that pieces wear (armor.cpp canBeEquipped 351-352) */
    if(item->category==AW_INV_ARMOUR && item->health>0 && AW_InventoryNextCopyCondition(&aw_state,item->id)<=0){
        equip_refusal="sInventoryMessage1";return 0;
    }
    return 1;
}
/* ARENA-LOADOUT-WEAPON-LOST-78: a set fighter with a weapon loadout (config/arena_player.json; the Vivec Arena, dbg
 * combat loadout) fights with the loadout's own weapon and shield, which its sheet has (arena/player.txt). Before, the
 * fight read the character's hands into that sheet: the loadout's sword was gone, fists when he held nothing, and a
 * blow wore his own gear down. While one is on, the sheet stays as it is, nothing the character wears is read into the
 * fight, worn down or cast by a blow, and the hands show the loadout's items. His slots are never written. The fists
 * loadout is not in the table: with it he fights with what he holds. */
static const struct {const char *name,*weapon,*shield;} loadouts[]={
    {"sword_shield","steel longsword","steel_shield"},{"mace_shield","steel mace","iron_shield"},
    {"axe_shield","steel war axe","chitin_shield"},{"shortsword","steel shortsword",NULL},
    {"spear","steel spear",NULL},{"claymore","steel claymore",NULL}};
static struct {int on;aw_inventory_item_t hand[2];} loadout;   /* the right hand's, the left's; no id: nothing drawn */
void AW_InventoryLoadout(const char *name);   /* NULL or one without a weapon: the character's own hands again */
void AW_InventoryLoadout(const char *name){
    extern const char *aw_duel_weapon;        /* aw_ui.c: the weapon box of the HUD */
    int i;
    memset(&loadout,0,sizeof(loadout));aw_duel_weapon=NULL;
    for(i=0;name && i<(int)(sizeof(loadouts)/sizeof(loadouts[0]));i++){
        if(strcmp(name,loadouts[i].name))continue;
        loadout.on=1;
        if(AW_InventoryRead(loadouts[i].weapon,&loadout.hand[0]))aw_duel_weapon=loadouts[i].weapon;
        else loadout.hand[0].id[0]=0;
        if(!loadouts[i].shield || !AW_InventoryRead(loadouts[i].shield,&loadout.hand[1]))loadout.hand[1].id[0]=0;
    }
}
/* what a hand fights with: the loadout's item while one is on, else the character's */
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out){
    if(!loadout.on || (slot!=AW_SLOT_RIGHT && slot!=AW_SLOT_LEFT))return AW_InventoryEquippedItem(slot,out);
    if(!loadout.hand[slot==AW_SLOT_LEFT].id[0])return 0;
    *out=loadout.hand[slot==AW_SLOT_LEFT];return 1;
}
/* 1 while a loadout's weapon is fought with: nothing of the character's own is put on or taken off for a fight */
int AW_InventoryLoadoutOn(void);
int AW_InventoryLoadoutOn(void){return loadout.on;}
/* the id of what a hand fights with ("" none), and the right one's weapon type as AW_InventoryEquippedWeaponType
 * counts it: what the player's body shows in its hands (aw_view.c) */
const char *AW_InventoryHeldId(int slot);
const char *AW_InventoryHeldId(int slot){
    if(slot<0 || slot>=AW_INVENTORY_SLOTS)return "";
    if(!loadout.on || (slot!=AW_SLOT_RIGHT && slot!=AW_SLOT_LEFT))return aw_state.inventory.equipped[slot];
    return loadout.hand[slot==AW_SLOT_LEFT].id;
}
int AW_InventoryHeldWeaponType(void);
int AW_InventoryHeldWeaponType(void){
    aw_inventory_item_t item;
    if(!AW_InventoryHeldItem(AW_SLOT_RIGHT,&item) || item.category!=AW_INV_WEAPON || item.weapon<1)return -1;
    return item.weapon-1;
}
static int inv_block_item(char id[64],char model[64]){
    aw_inventory_item_t item;
    if(!AW_InventoryHeldItem(AW_SLOT_LEFT,&item) || item.category!=AW_INV_ARMOUR ||
       item.subtype!=8 || !item.model[0])return 0;
    strcpy(id,item.id);strcpy(model,item.model);return 1;
}
/* The right-hand weapon for the first-person arms (aw_hand_models.c, PLAYER-GEAR-VISUAL-59). PICKPROBE-HELD-MODEL-70: a
 * lockpick or probe in the right hand is held there too, as AW_HAND_PICKPROBE_ITEM (the original's PickProbe weapon
 * type, OpenMW 0.51 weapontype.cpp getActiveWeapon; the same item the strike key uses, aw_security.c tool_in_hand). */
static int inv_weapon_item(int *weapon,char model[64]){
    aw_inventory_item_t item;
    if(!AW_InventoryHeldItem(AW_SLOT_RIGHT,&item) || !item.model[0])return 0;
    if((item.flags&AW_INV_TOOL) && (item.tool_kind==AW_TOOL_PICK || item.tool_kind==AW_TOOL_PROBE)){
        *weapon=AW_HAND_PICKPROBE_ITEM;strcpy(model,item.model);return 1;
    }
    if(item.category!=AW_INV_WEAPON || item.weapon<=0)return 0;
    *weapon=item.weapon;strcpy(model,item.model);return 1;
}
/* the right hand holds a bow, crossbow or thrown weapon (aw_combat.c: no melee blow with it) */
static int inv_ranged(void){
    aw_inventory_item_t item;
    return AW_InventoryHeldItem(AW_SLOT_RIGHT,&item) && item.category==AW_INV_WEAPON && AW_INV_RANGED(item.weapon);
}
/* INVENTORY-EQUIP-KINDS-NOT-YET-67 (aw_combat.c aw_combat_player_round and aw_combat_player_spend_round, declared there):
 * the player's round for the right-hand weapon, as OpenMW 0.53 takes it (mwmechanics/character.cpp 1319-1329: a bow's
 * or a crossbow's round is the ammunition slot's when its type is the weapon's ammunition type, an arrow for a bow, a
 * bolt for a crossbow; else there is none) and spends it (mwrender/weaponanimation.cpp releaseArrow 121-172: a thrown
 * weapon is its own round, one of its stack; a bow or a crossbow takes one round of the slot; the stack's last one gone,
 * the slot is empty). *SLOT: the slot that holds the round. */
static int inv_round_item(aw_inventory_item_t *round,int *slot){
    aw_inventory_item_t weapon;
    if(!AW_InventoryEquippedItem(AW_SLOT_RIGHT,&weapon) || weapon.category!=AW_INV_WEAPON || !AW_INV_RANGED(weapon.weapon))
        return 0;
    if(weapon.weapon==12){*round=weapon;*slot=AW_SLOT_RIGHT;return 1;}          /* thrown: the weapon is the round */
    if(!AW_InventoryEquippedItem(AW_SLOT_AMMUNITION,round) || round->category!=AW_INV_WEAPON ||
       round->weapon!=(weapon.weapon==10?13:14))return 0;                       /* bow 10: arrows 13; crossbow 11: bolts 14 */
    *slot=AW_SLOT_AMMUNITION;return 1;
}
/* 1 when the player has a round: its chop (min, max), enchanted 1/0, and the rounds of its stack */
static int inv_round(unsigned char chop[2],int *enchanted,int *count){
    aw_inventory_item_t round;int slot;
    if(!inv_round_item(&round,&slot))return 0;
    if(chop){chop[0]=(unsigned char)round.damage[0];chop[1]=(unsigned char)round.damage[1];}
    if(enchanted)*enchanted=round.enchantment[0]!=0;
    if(count)*count=(int)AW_StateGet(&aw_state,AW_ITEM,aw_state.inventory.equipped[slot]);
    return 1;
}
/* one round taken off its stack (AW_ItemAdd -1, which empties the slot with the stack's last one, as the original's
 * inv.remove); 1 when done, 0 when there was no round */
static int inv_spend_round(void){
    aw_inventory_item_t round;int slot,spent;char id[64];
    if(!inv_round_item(&round,&slot))return 0;
    memcpy(id,aw_state.inventory.equipped[slot],sizeof(id));id[sizeof(id)-1]=0;
    /* DBG-GOLD-TRANSACTION-LOG-75 (a round a struck actor keeps comes back by its body's search, share_move) */
    AW_TX_CAUSE(("%s (OpenMW weaponanimation.cpp releaseArrow)",slot==AW_SLOT_RIGHT?"a weapon thrown":"a round shot"));
    spent=AW_ItemAdd(&aw_state,id,-1);
    AW_TX_CAUSE_END();
    return spent;
}
/* PLAYER-SHOT-ROUND-NOT-KEPT-70 (aw_combat.c aw_combat_player_round_id): the id of that round into ID, 1 when there is
 * one and it fits (the one a struck actor may keep) */
static int inv_round_id(char *id,int capacity){
    aw_inventory_item_t round;int slot;
    if(!id || capacity<2 || !inv_round_item(&round,&slot) || !round.id[0] || (int)strlen(round.id)>=capacity)return 0;
    strcpy(id,round.id);return 1;
}
/* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74 (aw_combat.c aw_combat_player_round_normal): 1 when that round counts as an
 * ordinary weapon (OpenMW isNormalWeapon: not silver, not magical, not enchanted, the default "enchanted weapons are
 * magical"; a thrown weapon is its own round), 1 when there is none */
static int inv_round_normal(void){
    aw_inventory_item_t round;int slot;
    if(!inv_round_item(&round,&slot))return 1;
    return !(round.weapon_flags&(AW_WEAPON_MAGICAL|AW_WEAPON_SILVER)) && !round.enchantment[0];   /* AW_CombatIsNormalWeapon */
}
/* the hooks bound (AW_InventoryInit; a fixture calls it alone) */
void AW_InventoryRoundsBind(void);
void AW_InventoryRoundsBind(void){
    extern int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
    extern int (*aw_combat_player_spend_round)(void);
    extern int (*aw_combat_player_round_id)(char *id,int capacity);
    extern int (*aw_combat_player_round_normal)(void);
    aw_combat_player_round=inv_round;aw_combat_player_spend_round=inv_spend_round;
    aw_combat_player_round_id=inv_round_id;aw_combat_player_round_normal=inv_round_normal;
}
/* RESIST-NORMAL-WEAPONS-61: the right-hand weapon is ordinary (OpenMW isNormalWeapon: not silver, not magical, not
 * enchanted, the default "enchanted weapons are magical") */
static int inv_weapon_normal(void){
    aw_inventory_item_t item;
    if(!AW_InventoryHeldItem(AW_SLOT_RIGHT,&item) || item.category!=AW_INV_WEAPON)return 1;
    return !(item.weapon_flags&(AW_WEAPON_MAGICAL|AW_WEAPON_SILVER)) && !item.enchantment[0];   /* AW_CombatIsNormalWeapon */
}
static float inv_condition(const char *id){
    int index=inv_item_index(&aw_state,id);
    return AW_ITEM_HAS(&aw_state,index,AW_ITEM_CONDITION)?COND(&aw_state,index):1;
}
float AW_InventoryCondition(const char *id){return inv_condition(id);}
/* DBG-GIVE-SPELL-67 (aw_inventory.h): dbg give spell's words, from the first word after "spell" (aw_cast.c sets it) */
void (*aw_inventory_give_spell)(int first);
/* INVENTORY-ITEM-INFO-67 (aw_iteminfo.h aw_worldui_condition): the carried copy's condition for its information box */
static int inv_condition_share(const char *id,float *share){*share=inv_condition(id);return 1;}
/* A carried thing's condition (0..1 of its record's health) set, the dialogue's Repair service; 0 when not carried */
int AW_InventorySetCondition(const char *id,float condition){
    int index=inv_item_index(&aw_state,id);
    if(index<0)return 0;
    AW_ItemMark(&aw_state,index,AW_ITEM_CONDITION,condition<0?0:condition>1?1:condition);
    return 1;
}
/* The selected magic item, read once per selection change (no per-frame I/O). */
int AW_MagicSelectedItem(aw_inventory_item_t *out){
    static char id[64];static aw_inventory_item_t value;static int ok;
    if(!out || !aw_state.magic.selected[0] || AW_StateGet(&aw_state,AW_ITEM,aw_state.magic.selected)<1)return 0;
    if(strcmp(id,aw_state.magic.selected)){
        strcpy(id,aw_state.magic.selected);ok=AW_InventoryRead(id,&value) && AW_MagicSelectable(&value);
    }
    if(ok)*out=value;
    return ok;
}
/* gfx/hud-settings.txt (tools/prepare_icons.py): the GMST, read once. */
static float recharge_rate=-1;
float AW_MagicRechargeRate(void){
    FILE *f=NULL;char text[256];int n;float value;
    if(recharge_rate>=0)return recharge_rate;
    recharge_rate=0;
    n=COM_FOpenFile("gfx/hud-settings.txt",&f);if(!f)return 0;
    if(n>0 && n<(int)sizeof(text) && fread(text,1,n,f)==(size_t)n){
        char *p;text[n]=0;p=strstr(text,"fMagicItemRechargePerSecond ");
        if(p){value=(float)Q_atof(p+28);if(value>=0 && value<=1000)recharge_rate=value;}
    }
    fclose(f);return recharge_rate;
}
/* Unpaused single-player time (SV_Physics) and waiting/resting: only items with
 * a recorded (below full) charge do any work; their catalogue rows are cached, MAGIC_CACHE of them (by item id,
 * the oldest replaced): a handful of partly spent items is the usual case; more re-read the catalogue in turn. */
#define MAGIC_CACHE 8
/* ENCHANTING-61: the charges other actors' items keep (aw_actorstate.c AW_ChargesRecharge; aw_cast.c sets it, NULL in a
 * fixture) recharge at the same rate in the same time: OpenMW 0.53 rechargeItems every frame for the actors in the
 * active cells (cellstore.cpp 1188-1225, worldimp.cpp 3307-3321) and for every loaded cell on a rest or a wait
 * (worldimp.cpp 802-813). Here every kept one, wherever its actor is (the engine keeps no other cells' items apart). */
void (*aw_magic_actor_recharge)(float seconds,float rate);
void AW_MagicFrame(float seconds){
    static char ids[MAGIC_CACHE][64];static aw_inventory_item_t rows[MAGIC_CACHE];static int ok[MAGIC_CACHE],next;
    int i,c,k,any=0;float rate;
    if(aw_magic_actor_recharge && seconds>0 && (rate=AW_MagicRechargeRate())>0)aw_magic_actor_recharge(seconds,rate);
    for(i=0;i<aw_state.items.count && !any;i++)any=AW_ITEM_HAS(&aw_state,i,AW_ITEM_CHARGE)!=0;
    for(k=0;k<AW_ItemInstCount(&aw_state) && !any;k++)any=(AW_ItemInst(&aw_state,k)->flags&AW_ITEM_CHARGE)!=0;
    if(!any || !(seconds>0) || (rate=AW_MagicRechargeRate())<=0)return;
    for(i=0;i<aw_state.items.count;i++){
        if(!AW_ITEM_HAS(&aw_state,i,AW_ITEM_CHARGE))continue;
        for(c=0;c<MAGIC_CACHE && strcmp(ids[c],AW_ITEM_ID(&aw_state,i));c++);
        if(c==MAGIC_CACHE){
            c=next;next=(next+1)%MAGIC_CACHE;
            strcpy(ids[c],AW_ITEM_ID(&aw_state,i));ok[c]=AW_InventoryRead(ids[c],&rows[c]);
        }
        if(ok[c])AW_MagicRecharge(&aw_state,&rows[c],seconds,rate);
    }
    /* the instances with a charge of their own (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66), the last first: a full one merges away */
    for(k=AW_ItemInstCount(&aw_state)-1;k>=0;k--){
        const aw_item_inst_t *x=AW_ItemInst(&aw_state,k);float value;
        if(!(x->flags&AW_ITEM_CHARGE))continue;
        for(c=0;c<MAGIC_CACHE && strcmp(ids[c],AW_ITEM_ID(&aw_state,x->row));c++);
        if(c==MAGIC_CACHE){
            c=next;next=(next+1)%MAGIC_CACHE;
            strcpy(ids[c],AW_ITEM_ID(&aw_state,x->row));ok[c]=AW_InventoryRead(ids[c],&rows[c]);
        }
        if(!ok[c] || (rows[c].enchant_kind!=AW_ENCH_USED && rows[c].enchant_kind!=AW_ENCH_STRIKES) || !(rows[c].charge_max>0))continue;
        value=x->charge+rate*seconds;
        if(value>=rows[c].charge_max)AW_ItemInstUnmark(&aw_state,k,AW_ITEM_CHARGE);else AW_ItemInstSet(&aw_state,k,AW_ITEM_CHARGE,value);
    }
}
static void inv_store(const aw_fighter_t *sheet){
    int kind,index,slot;float current,maximum,value;aw_inventory_item_t item;
    if(loadout.on)return;                 /* the wear is the loadout's, not his own sword's of the same kind */
    for(kind=0;kind<2;kind++){
        slot=kind?AW_SLOT_LEFT:AW_SLOT_RIGHT;
        if(!AW_InventoryEquippedItem(slot,&item))continue;
        if((!kind && (item.category!=AW_INV_WEAPON || sheet->weapon!=item.weapon)) ||
           (kind && (item.category!=AW_INV_ARMOUR || item.subtype!=8 || !sheet->shield)))continue;
        index=inv_item_index(&aw_state,item.id);if(index<0)continue;
        current=kind?sheet->shield_health:sheet->weapon_health;
        maximum=kind?sheet->shield_health_max:sheet->weapon_health_max;
        if(!(maximum>0 && current>=0))continue;
        value=current/maximum;if(value>1)value=1;
        AW_InventorySlotSetCondition(&aw_state,slot,value);   /* the worn copy's own condition (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66) */
    }
}
static void inv_combat(aw_fighter_t *sheet){
    aw_inventory_item_t item;int i;float base;
    if(!aw_state.inventory.initialized || loadout.on)return;   /* a loadout: the sheet has its weapon and shield */
    /* Replace the held fields with actual owned inventory. No passive ring
     * spell is applied: CastWhenUsed is not a wearing effect. */
    sheet->weapon=0;sheet->weapon_skill=AW_SK_H2H;sheet->shield=0;
    sheet->reach=sheet->speed=sheet->weight=0;
    sheet->weapon_health=sheet->weapon_health_max=sheet->shield_health=sheet->shield_health_max=0;
    memset(sheet->damage,0,sizeof(sheet->damage));
    base=AW_CombatUnarmoredRating(&aw_combat_settings,sheet);sheet->armor=base;
    /* GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the right hand's weapon, a melee one (1-9) or a bow (10), a crossbow (11) or a
     * thrown weapon (12), as the original's shot takes it (OpenMW 0.53 combat.cpp projectileHit 232-266: the hit chance
     * by the weapon's skill, Marksman; the weapon's chop plus the round's by the draw; adjustWeaponDamage 452-476 and
     * reduceWeaponCondition 416-444 by its condition; weaponanimation.cpp releaseArrow 119 its weight in the fatigue
     * loss). A thrown weapon keeps no condition (mwworld/store.cpp 919-920: no HasHealth; mwclass/weapon.cpp
     * hasItemHealth 62-68). Since the shot came (PLAYER-RANGED-SHOT-MISSING-70) a ranged weapon in the right hand is
     * loosed (aw_combat.c player_strike) before any reach, blow or fists' damage is read; before, only 1-9 reached the
     * sheet (the v0.0.61 rule, when a ranged weapon was held but nothing was shot), so the player's shot was rolled with
     * Hand-to-hand, did the fists' damage, played no draw and a throw's release, and wore no bow. */
    if(AW_InventoryEquippedItem(AW_SLOT_RIGHT,&item) && item.category==AW_INV_WEAPON &&
       item.weapon>=1 && item.weapon<=12 && item.weapon_skill>=0 && item.weapon_skill<27){
        sheet->weapon=(unsigned char)item.weapon;sheet->weapon_skill=(unsigned char)item.weapon_skill;
        for(i=0;i<6;i++)sheet->damage[i/2][i%2]=(unsigned char)item.damage[i];
        sheet->reach=item.reach;sheet->speed=item.speed;sheet->weight=item.weight;
        if(item.weapon!=12){
            sheet->weapon_health_max=item.health;sheet->weapon_health=item.health*AW_InventorySlotCondition(&aw_state,AW_SLOT_RIGHT);
        }
    }
    /* Every worn armour piece (OpenMW mwclass/npc.cpp getArmorRating): cuirass 0.3; shield, helmet, greaves, boots and
     * each pauldron 0.1; each gauntlet or bracer 0.05; an empty slot the unarmoured rating. A piece rates its armour x
     * its class's skill / iBaseArmorSkill (its own armour when it weighs nothing; armor.cpp getSkillAdjustedArmorRating)
     * x its condition. Its class is also the hit sound of a blow landing on it (hit_classes, local.lua applyArmor). */
    {
        static const int skills[3]={AW_SK_LIGHT,AW_SK_MEDIUM,AW_SK_HEAVY};
        static const struct {unsigned char slot;float weight;} worn[10]={{AW_SLOT_CUIRASS,.3f},{AW_SLOT_LEFT,.1f},
            {AW_SLOT_HELMET,.1f},{AW_SLOT_GREAVES,.1f},{AW_SLOT_BOOTS,.1f},{AW_SLOT_LPAULDRON,.1f},
            {AW_SLOT_RPAULDRON,.1f},{AW_SLOT_LGAUNTLET,.05f},{AW_SLOT_RGAUNTLET,.05f}};
        int k,hit;float rating;
        sheet->hit_classes=0;
        for(k=0;k<9;k++){
            if(!AW_InventoryEquippedItem(worn[k].slot,&item) || item.category!=AW_INV_ARMOUR ||
               AW_InventoryArmourSlot(item.subtype)!=worn[k].slot || item.shield_class<0 || item.shield_class>2 ||
               item.armor_skill_base<=0)continue;
            rating=item.weight>0?item.armor*sheet->skills[skills[item.shield_class]]/item.armor_skill_base:item.armor;
            rating*=AW_InventorySlotCondition(&aw_state,worn[k].slot);   /* the worn copy's own condition */
            sheet->armor+=worn[k].weight*(rating-base);
            hit=AW_InventoryHitSlot(worn[k].slot);
            if(hit>=0)sheet->hit_classes|=(unsigned int)(item.shield_class+1)<<(2*hit);
            if(worn[k].slot==AW_SLOT_LEFT){
                sheet->shield=1;sheet->shield_class=(unsigned char)item.shield_class;
                sheet->shield_health_max=item.health;sheet->shield_health=item.health*AW_InventorySlotCondition(&aw_state,AW_SLOT_LEFT);
            }
        }
    }
}
/* dbg give weapons [stats] (DBG-GIVE-WEAPONS-59): the builder's kit (inventory/weapon-kit.txt), read on the command
 * and freed after it; every row must be a catalogue item. GIVE: all of it at once or nothing, saved like any grant.
 * Then the table, from the records' own numbers, lined up to the console width. */
#define WEAPON_KIT_FILE "inventory/weapon-kit.txt"
#define WEAPON_KIT_BYTES 8192
static void weapon_kit(int give){
    FILE *f=NULL;char *text=NULL,lines[512];aw_kit_row_t *rows=NULL;aw_inventory_item_t item;
    /* one less than the console's width: a line that fills it exactly is followed by an empty one (Con_Print wraps
     * at the width, then the line's own new line) */
    int size,n,i,need,width=AW_ConsoleWidth()-1,equippable[AW_WEAPON_KIT_ROWS];
    size=COM_FOpenFile(WEAPON_KIT_FILE,&f);
    if(!f){Con_Printf("No weapon kit in this build's data (%s).\n",WEAPON_KIT_FILE);return;}
    if(size<6 || size>WEAPON_KIT_BYTES || !(text=(char *)AW_TryMalloc(size)) ||
       !(rows=(aw_kit_row_t *)AW_TryMalloc(AW_WEAPON_KIT_ROWS*sizeof(*rows))) || fread(text,1,size,f)!=(size_t)size){
        fclose(f);free(text);free(rows);Con_Printf("Weapon kit unreadable (%s); nothing given.\n",WEAPON_KIT_FILE);return;
    }
    fclose(f);n=AW_WeaponKitParse(text,size,rows,AW_WEAPON_KIT_ROWS);free(text);
    if(n<1){free(rows);Con_Printf("Weapon kit malformed (%s); nothing given.\n",WEAPON_KIT_FILE);return;}
    for(i=0;i<n;i++){
        if(!AW_InventoryRead(rows[i].id,&item)){
            Con_Printf("Weapon kit refused: \"%s\" is not in the item catalogue; nothing given.\n",rows[i].id);free(rows);return;
        }
        equippable[i]=(item.flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))==(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED);
    }
    if(give){
        if(!sv.active || svs.maxclients!=1){free(rows);Con_Printf("Weapon kit: start or load a game first.\n");return;}
        need=AW_WeaponKitNeeds(&aw_state,rows,n);
        if(!AW_WeaponKitGrant(&aw_state,rows,n)){
            Con_Printf("Weapon kit refused: not enough memory for %d more kinds of item (%d carried); nothing given.\n",
                       need,AW_ItemCount(&aw_state));
            free(rows);return;
        }
        Con_Printf("DIAGNOSTIC weapon kit given: %d items (dbg give weapons stats shows this again).\n",n);
    }
    Con_Printf("Weapon kit, stats from the game's records:\n");
    for(i=0;i<n;i++){
        if(AW_WeaponKitLines(&rows[i],equippable[i],width,lines,sizeof(lines))<1)continue;
        Con_Printf("%s\n",lines);
    }
    Con_Printf("equip: aw_inventory equip \"ID\" or I; carry: not equippable yet\n");
    free(rows);
}
/* DBG-GIVE-MONEY-62: COUNT of catalogue item ID to the player, saved like any grant; gold is held at the cap
 * (aw_state.h AW_GOLD_MAX). A console line and the same notice on screen as dbg torch. */
int AW_InventoryGive(const char *id,long count){
    aw_inventory_item_t item;char line[160];long before,after;
    if(!sv.active || svs.maxclients!=1){Con_Printf("Start or load a game first.\n");return 0;}
    if(!id || !AW_InventoryRead(id,&item)){Con_Printf("dbg give: \"%s\" is not in the item catalogue (dbg give alone lists them).\n",id?id:"");return 0;}
    if(count<1){Con_Printf("dbg give: a count of 1 or more.\n");return 0;}
    before=(long)AW_StateGet(&aw_state,AW_ITEM,item.id);
    if(!Q_strcasecmp(item.id,AW_GOLD_ID) && count>AW_GOLD_MAX-before)count=AW_GOLD_MAX-before;
    if(count<1){Con_Printf("dbg give: your gold is at its limit, %ld.\n",(long)AW_GOLD_MAX);return 0;}
    /* SAVE-ANCESTRY-75: the debug-use mark: dbg give, dbg soulgem, the console's AddItem */
    AW_DebugUse(AW_DEBUG_USE_ITEMS);
    AW_TX_CAUSE(("dbg give %s %ld",!Q_strcasecmp(item.id,AW_GOLD_ID)?"money":item.id,count));   /* dbg transactionlog */
    if(!AW_ItemAdd(&aw_state,item.id,(int32_t)count)){
        AW_TX_CAUSE_END();
        Con_Printf("dbg give refused: %s.\n",AW_ItemRefusalText(&aw_state,AW_ItemRefusal(&aw_state,item.id,(int32_t)count)));return 0;
    }
    AW_TX_CAUSE_END();
    after=(long)AW_StateGet(&aw_state,AW_ITEM,item.id);
    if(count==1)Q_snprintf(line,sizeof(line),"%s added to your inventory.",item.name[0]?item.name:item.id);
    else Q_snprintf(line,sizeof(line),"%ld %s added to your inventory.",count,item.name[0]?item.name:item.id);
    Con_Printf("DIAGNOSTIC %s Now %ld carried (%s).%s\n",line,after,item.id,
               !Q_strcasecmp(item.id,AW_GOLD_ID) && after>=AW_GOLD_MAX?" Gold limit reached.":"");
    AW_UISubtitle("",line,4);
    return 1;
}
static int give_number(const char *s,long maximum,long *out){
    long n=0;
    if(!s || !*s)return 0;
    for(;*s;s++){if(*s<'0' || *s>'9')return 0;n=n*10+(*s-'0');if(n>maximum)return 0;}
    *out=n;return n>0;
}
/* aw_inventory give [money|coin|rich [N] | ID [N]] (routed from dbg give and dbg additem, aw_console.c; no resident
 * command of its own): no word opens the picker; money gives N gold (default 1,000,000, at most the gold limit) */
static void give_command(void){
    long n;char *what;
    if(Cmd_Argc()==2){AW_GiveBoxOpen();return;}
    what=Cmd_Argv(2);
    if(!Q_strcasecmp(what,"money") || !Q_strcasecmp(what,"coin") || !Q_strcasecmp(what,"rich")){
        n=AW_GIVE_MONEY_DEFAULT;
        if(Cmd_Argc()==4 && !give_number(Cmd_Argv(3),AW_GOLD_MAX,&n)){
            Con_Printf("Usage: dbg give money [N] (1 to %ld; default %ld)\n",(long)AW_GOLD_MAX,AW_GIVE_MONEY_DEFAULT);return;}
        AW_InventoryGive(AW_GOLD_ID,n);return;
    }
    n=1;
    if(Cmd_Argc()==4 && !give_number(Cmd_Argv(3),AW_GIVE_ITEMS_MAX,&n)){
        Con_Printf("Usage: dbg give ID [N] (N 1 to %ld; dbg give alone lists the items)\n",AW_GIVE_ITEMS_MAX);return;}
    AW_InventoryGive(what,n);
}
/* DBG-NOBURDEN-62 (aw_move.h): the no-burden debug mode, through the inventory command (no resident command or setting
 * of its own); a console line and the notice on screen say which way it went */
static void noburden_command(void){
    char *w=Cmd_Argc()==3?Cmd_Argv(2):NULL;int on;
    if(!w)on=!AW_MoveNoBurdenOn();
    else if(!Q_strcasecmp(w,"on") || !Q_strcasecmp(w,"true") || !Q_strcasecmp(w,"yes") || !strcmp(w,"1"))on=1;
    else if(!Q_strcasecmp(w,"off") || !Q_strcasecmp(w,"false") || !Q_strcasecmp(w,"no") || !strcmp(w,"0"))on=0;
    else{Con_Printf("Usage: dbg noburden [on/off]; no word turns it the other way (not saved)\n");return;}
    AW_MoveNoBurdenSet(on);
    if(on)AW_DebugUse(AW_DEBUG_USE_STATS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    Con_Printf("No burden %s: %s (not saved; off at New Game).\n",on?"ON":"OFF",
               on?"the carried weight slows nothing and never stops you; the inventory shows the load over 999999":
                  "the original's carry weight again");
    AW_UISubtitle("",on?"No burden: on. Carry weight has no limit.":"No burden: off.",3);
}
/* MWSCRIPT-TRAY-SMOKE-58: what the last refused space check met (the map, or an entity's number and model), for
 * the test route's refusal line (aw_inventory drop) */
static char space_blocker[80];
static void drops_command(void);   /* aw_inventory drops [look N] (DROP-REFUSED-CENSUS-ROOM-67), below */
void AW_InventoryGrantCommand(void){
    aw_inventory_item_t item;int n;
    /* ALCHEMY-61: aw_inventory use "ID" and aw_inventory alchemy ... (aw_alchemy.c), no resident command of their own */
    if(aw_inventory_command && aw_inventory_command())return;
    /* dbg weapon / dbg gear (WEAPONS-57): the box of every weapon and shield, or of every armour and clothing piece */
    if(cmd_source==src_command && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(1),"box")){
        int kind=!Q_strcasecmp(Cmd_Argv(2),"weapon")?AW_GEARBOX_WEAPON:!Q_strcasecmp(Cmd_Argv(2),"gear")?AW_GEARBOX_GEAR:0;
        if(!kind){Con_Printf("dbg weapon | dbg gear\n");return;}
        if(!sv.active || svs.maxclients!=1){Con_Printf("Start or load a game first.\n");return;}
        AW_GearBoxOpen(kind);return;
    }
    /* dbg torch, dbg give dbgtorch / debugtorch (TORCH-HIDES-HELM-62, aw_debug_torch.c) */
    if(cmd_source==src_command && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(1),"give") &&
       !Q_strcasecmp(Cmd_Argv(2),"debugtorch")){AW_DebugTorchGive();return;}
    if(cmd_source==src_command && (Cmd_Argc()==3 || Cmd_Argc()==4) && !Q_strcasecmp(Cmd_Argv(1),"give") &&
       !Q_strcasecmp(Cmd_Argv(2),"weapons")){
        if(Cmd_Argc()==4 && Q_strcasecmp(Cmd_Argv(3),"stats")){Con_Printf("dbg give weapons [stats]\n");return;}
        weapon_kit(Cmd_Argc()==3);return;
    }
    /* DBG-GIVE-SPELL-67: dbg give spell [ID / all / list [N]] (aw_cast.c sets the hook) */
    if(cmd_source==src_command && Cmd_Argc()>=3 && Cmd_Argc()<=5 && !Q_strcasecmp(Cmd_Argv(1),"give") &&
       !Q_strcasecmp(Cmd_Argv(2),"spell")){
        /* SAVE-ANCESTRY-75: the debug-use mark */
        if(Cmd_Argc()>=4 && Q_strcasecmp(Cmd_Argv(3),"list"))AW_DebugUse(AW_DEBUG_USE_ITEMS);
        if(aw_inventory_give_spell)aw_inventory_give_spell(3);else Con_Printf("dbg give spell: no casting in this build.\n");
        return;
    }
    /* DBG-GIVE-MONEY-62: dbg give (the picker), dbg give money|coin|rich [N], dbg give ID [N], dbg additem the same */
    if(cmd_source==src_command && Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"givecount")){AW_GiveCountBoxOpen();return;}
    if(cmd_source==src_command && Cmd_Argc()>=2 && Cmd_Argc()<=4 && !Q_strcasecmp(Cmd_Argv(1),"give")){give_command();return;}
    /* DBG-NOBURDEN-62: dbg noburden / unburdened / noweight [on/off]; no word turns it the other way */
    if(cmd_source==src_command && Cmd_Argc()<=3 && Cmd_Argc()>=2 && !Q_strcasecmp(Cmd_Argv(1),"noburden")){noburden_command();return;}
    /* dbg inventory equip "<id>": equip a carried item as the inventory window's E does (tests of first- and
     * third-person gear, PLAYER-GEAR-VISUAL-59); the same rules, refused when the window would refuse it. */
    if(cmd_source==src_command && sv.active && svs.maxclients==1 && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(1),"equip")){
        if(!AW_InventoryRead(Cmd_Argv(2),&item) || AW_StateGet(&aw_state,AW_ITEM,item.id)<1 || !AW_InventoryCanEquip(&item)){
            Con_Printf("Diagnostic inventory equip refused.\n");return;
        }
        AW_CombatEquipmentStore();
        if(!AW_InventoryEquipped(&aw_state,item.id)){
            /* MWSCRIPT-UNPLACED-RECORD-SCRIPTS-61 (v0.0.63-dev3: Sunder equipped here never set its script's
             * OnPCEquip): the item's script around the equipping, as the window's E (PCSkipEquip, then OnPCEquip) */
            if(aw_inventory_equip_script && aw_inventory_equip_script(&item,0)){
                Con_Printf("DIAGNOSTIC inventory equip: %s taken by its script (PCSkipEquip).\n",item.id);return;
            }
            if(!AW_InventoryEquip(&aw_state,&item)){Con_Printf("Diagnostic inventory equip refused.\n");return;}
            if(aw_inventory_equip_script)aw_inventory_equip_script(&item,1);
        }
        AW_CombatEquipmentChanged();Con_Printf("DIAGNOSTIC inventory equip: %s.\n",item.id);return;
    }
    /* dbg inventory kinds (INVENTORY-ORIGINAL-LIMITS-61, ENCUMBRANCE-INCOMPLETE-61): the item table as it is (kinds
     * carried, rows, blocks, the name pool, the bytes it holds) and the load against the capacity */
    if(cmd_source==src_command && Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"kinds")){
        const aw_items_t *t=&aw_state.items;int i,carried=0;long bytes;
        for(i=0;i<t->count;i++)if(AW_ITEM_ROW(&aw_state,i)->value>0)carried++;
        bytes=(long)t->blocks*AW_ITEM_BLOCK*(long)sizeof(aw_item_row_t)+(long)t->names_size+(long)t->blocks*(long)sizeof(void *);
        Con_Printf("DIAGNOSTIC item table: %d kinds carried, %d rows, %d blocks of %d, names %lu of %lu bytes, %ld bytes; "
                   "load %.2f\n",carried,t->count,t->blocks,AW_ITEM_BLOCK,(unsigned long)t->names_used,
                   (unsigned long)t->names_size,bytes,AW_ItemsBurden(&aw_state));
        return;
    }
    /* dbg inventory unequip "<id>" | worn (ARRIVAL-LONG-FRAME-DEV6-59, the gear swap check of the cached body): take
     * off a worn item as the inventory window does; "worn" lists the clothing and armour slots */
    if(cmd_source==src_command && sv.active && svs.maxclients==1 && Cmd_Argc()==2 && !Q_strcasecmp(Cmd_Argv(1),"worn")){
        int s;
        for(s=AW_SLOT_HELMET;s<=AW_SLOT_ROBE;s++)if(aw_state.inventory.equipped[s][0])
            Con_Printf("  worn slot %d: %s\n",s,aw_state.inventory.equipped[s]);
        /* the hands too (WEAPONS-57: a two-handed weapon takes the shield off) */
        Con_Printf("  right hand: %s\n  left hand: %s\n",aw_state.inventory.equipped[AW_SLOT_RIGHT][0]?
            aw_state.inventory.equipped[AW_SLOT_RIGHT]:"-",aw_state.inventory.equipped[AW_SLOT_LEFT][0]?
            aw_state.inventory.equipped[AW_SLOT_LEFT]:"-");
        /* TORCH-FUEL-29: the held light's time left of its record's time, and whether it burns now (lit) */
        {
            aw_inventory_item_t light;
            if(AW_InventoryEquippedItem(AW_SLOT_LEFT,&light) && (light.flags&AW_INV_LIGHT)){
                if(light.light_time==AW_LIGHT_INFINITE)Con_Printf("  held light: never runs out\n");
                else Con_Printf("  held light: %.1f s of %d s left, %s\n",AW_InventoryLightLeft(&aw_state,&light),
                                light.light_time,aw_inventory_light_lit && aw_inventory_light_lit()?"burning":"not burning");
            }
        }
        /* INVENTORY-EQUIP-KINDS-NOT-YET-67: the ammunition slot, with its stack's count */
        if(aw_state.inventory.equipped[AW_SLOT_AMMUNITION][0])
            Con_Printf("  ammunition: %s, %ld carried\n",aw_state.inventory.equipped[AW_SLOT_AMMUNITION],
                       (long)AW_StateGet(&aw_state,AW_ITEM,aw_state.inventory.equipped[AW_SLOT_AMMUNITION]));
        else Con_Printf("  ammunition: -\n");
        return;
    }
    /* dbg inventory wear "<id>": one of it given (test only) and worn, as the window's E */
    if(cmd_source==src_command && sv.active && svs.maxclients==1 && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(1),"wear")){
        int32_t had;int given,worn;
        if(!AW_InventoryRead(Cmd_Argv(2),&item)){Con_Printf("Diagnostic inventory wear refused: not a catalogue item.\n");return;}
        /* DBG-GOLD-TRANSACTION-LOG-75; the words name it as its own reply does (Diagnostic inventory wear): with the
         * command's own spelling in them, tests/test_debug_help_coverage.py takes them for a command with no help row.
         * DBG-INVENTORY-WEAR-GIVES-FIRST-78: given before the window's rule is asked, which lets a weapon, a shield or
         * ammunition be put on only while one is carried; taken back when it still says no. The fight's wear is stored
         * after the yes: with the copy given for a moment beside a worn one, the store makes the worn one a copy of its
         * own (AW_InventorySlotSetCondition), which taking the count back would leave in the save */
        had=AW_StateGet(&aw_state,AW_ITEM,item.id);
        AW_TX_CAUSE(("the diagnostic inventory wear of %s (test only)",item.id));
        given=had<INT32_MAX && AW_StateSet(&aw_state,AW_ITEM,item.id,had+1);
        AW_TX_CAUSE_END();
        if(!given){Con_Printf("Diagnostic inventory wear refused: %s cannot be given.\n",item.id);return;}
        AW_DebugUse(AW_DEBUG_USE_ITEMS);   /* SAVE-ANCESTRY-75: the debug-use mark */
        worn=AW_InventoryCanEquip(&item);
        if(worn){AW_CombatEquipmentStore();worn=AW_InventoryEquipped(&aw_state,item.id) || AW_InventoryEquip(&aw_state,&item);}
        if(!worn){
            AW_TX_CAUSE(("the diagnostic inventory wear of %s refused: taken back (test only)",item.id));
            AW_StateSet(&aw_state,AW_ITEM,item.id,had);
            AW_TX_CAUSE_END();
            Con_Printf("Diagnostic inventory wear refused: %s cannot be put on now.\n",item.id);return;
        }
        AW_CombatEquipmentChanged();Con_Printf("DIAGNOSTIC inventory wear: %s at %.0f ms.\n",item.id,Sys_FloatTime()*1000);return;
    }
    if(cmd_source==src_command && sv.active && svs.maxclients==1 && Cmd_Argc()==3 && !Q_strcasecmp(Cmd_Argv(1),"unequip")){
        AW_CombatEquipmentStore();
        if(!AW_InventoryEquipped(&aw_state,Cmd_Argv(2)) || !AW_InventoryUnequip(&aw_state,Cmd_Argv(2))){
            Con_Printf("Diagnostic inventory unequip refused: not worn.\n");return;
        }
        if(aw_inventory_equip_script && AW_InventoryRead(Cmd_Argv(2),&item))aw_inventory_equip_script(&item,2);
        AW_CombatEquipmentChanged();Con_Printf("DIAGNOSTIC inventory unequip: %s.\n",Cmd_Argv(2));return;
    }
    /* aw_inventory drop "<id>" [N] (CELL-CHANGES-59 slice 2, test sessions): drop a carried item in front of the
     * player through the inventory window's own drop (AW_InventoryDropHere: its checks, the world change list) */
    if(cmd_source==src_command && sv.active && svs.maxclients==1 && (Cmd_Argc()==3 || Cmd_Argc()==4) &&
       !Q_strcasecmp(Cmd_Argv(1),"drop")){
        n=Cmd_Argc()==4?Q_atoi(Cmd_Argv(3)):1;
        if(n<1 || !AW_InventoryRead(Cmd_Argv(2),&item) || AW_StateGet(&aw_state,AW_ITEM,item.id)<n){
            Con_Printf("Diagnostic inventory drop refused: not carried.\n");return;
        }
        space_blocker[0]=0;
        if(!AW_InventoryDropHere(&item,n)){
            /* MWSCRIPT-TRAY-SMOKE-58: the window's own reason, and what the space check met */
            Con_Printf("Diagnostic inventory drop refused: %s%s%s\n",AW_InventoryDropReason(),
                       space_blocker[0]?" Met: ":"",space_blocker);
            return;
        }
        Con_Printf("DIAGNOSTIC inventory drop: %s -%d, now %ld.\n",item.id,n,(long)AW_StateGet(&aw_state,AW_ITEM,item.id));
        return;
    }
    if(cmd_source==src_command && sv.active && svs.maxclients==1 && (Cmd_Argc()==2 || Cmd_Argc()==4) &&
       !Q_strcasecmp(Cmd_Argv(1),"drops")){drops_command();return;}
    if(cmd_source!=src_command || !sv.active || svs.maxclients!=1 || Cmd_Argc()!=4 || Q_strcasecmp(Cmd_Argv(1),"grant"))return;
    n=Q_atoi(Cmd_Argv(3));
    if(n<1 || n>999 || !AW_InventoryRead(Cmd_Argv(2),&item)){Con_Printf("Diagnostic inventory grant refused: not a catalogue item, or a count outside 1 to 999.\n");return;}
    AW_DebugUse(AW_DEBUG_USE_ITEMS);   /* SAVE-ANCESTRY-75: the debug-use mark */
    AW_TX_CAUSE(("dbg inventory grant %s %d",item.id,n));   /* DBG-GOLD-TRANSACTION-LOG-75 */
    if(!AW_ItemAdd(&aw_state,item.id,n)){
        AW_TX_CAUSE_END();
        Con_Printf("Diagnostic inventory grant refused: %s.\n",AW_ItemRefusalText(&aw_state,AW_ItemRefusal(&aw_state,item.id,n)));return;
    }
    AW_TX_CAUSE_END();
    Con_Printf("DIAGNOSTIC inventory grant: %s +%d, now %ld.\n",item.id,n,(long)AW_StateGet(&aw_state,AW_ITEM,item.id));
}
/* ENCUMBRANCE-INCOMPLETE-61: a new kind's weight from its record (memory first: the records cache and the area
 * tables; a pickup's record was just read) */
static int inv_weight(const char *id,float *weight){
    aw_inventory_item_t item;int i;
    for(i=0;i<WEIGHT_MEMO;i++)if(weight_memo[i].id[0] && !AW_InventoryCompare(weight_memo[i].id,id)){*weight=weight_memo[i].weight;return 1;}
    if(!AW_InventoryRead(id,&item))return 0;
    *weight=item.weight;return 1;
}
/* TORCH-FUEL-29 (aw_inventory.h): the light held in the left hand burns with unpaused single-player time (SV_Physics,
 * aw_light_frame), only while it is lit; never while waiting or resting (OpenMW 0.53 Actors::rest runs no
 * updateEquippedLight) nor in a menu, the console or a window (the world is still then). Burnt out: a console line;
 * OpenMW says nothing on screen (its "torch out" sound is the water's alone). */
int (*aw_inventory_light_lit)(void);
/* PLAYER-LIGHT-WATER-NOT-OUT-73: a lit held light goes out when the player swims, as the original's (OpenMW 0.53
 * actors.cpp updateEquippedLight 1137-1146: the light shown in the hand, the player's and the people's alike, at its
 * once-a-second update, a light of -1 included): the swimming test is the people carriers' own (aw_items.c
 * AW_ItemsCarriedUpdate: waterlevel 2, or the point 16 units above the origin in water), looked at once a second
 * (sv.time; a new map's clock, which starts again, never holds it back more than that second). Its copy leaves the
 * inventory and the hand is empty, as a burnt-out one; a console line says so, and the original's "torch out" sound
 * plays (PLAYER-LIGHT-WATER-SOUND-73: the player's alone, as OpenMW's 1142-1145; aw_mwhost.c light_out_sound through
 * the hook below, kept out of aw_inventory.h). Cost: one compare a frame while a lit light is held, one point test a
 * second while not at waterlevel 2. */
void (*aw_inventory_light_out_sound)(void);
static double light_water_at;
static int inv_light_wet(void){
    edict_t *a;vec3_t torso;
    if(sv.time<light_water_at && light_water_at-sv.time<=1)return 0;
    light_water_at=sv.time+1;
    if(!svs.clients || !(a=svs.clients[0].edict))return 0;
    VectorCopy(a->v.origin,torso);torso[2]+=16;
    return a->v.waterlevel>=2 || SV_PointContents(torso)<=CONTENTS_WATER;
}
static void inv_light_frame(float seconds){
    aw_inventory_item_t item;
    if(!(seconds>0) || !aw_inventory_light_lit || !aw_state.inventory.equipped[AW_SLOT_LEFT][0] ||
       !aw_inventory_light_lit() || !AW_InventoryEquippedItem(AW_SLOT_LEFT,&item) || !(item.flags&AW_INV_LIGHT))return;
    /* DEBUG-TORCH-OUT-IN-WATER-73: the debug torch never goes out, in the water neither; the game's lights still do */
    if(!strcmp(item.id,AW_DEBUG_TORCH_ID))return;
    if(inv_light_wet()){
        int out;
        AW_CombatEquipmentStore();   /* the hand changes now: the gear's state kept first, as every unequip keeps it */
        AW_TX_CAUSE(("a light put out in the water"));   /* DBG-GOLD-TRANSACTION-LOG-75 */
        out=AW_InventoryLightOut(&aw_state,&item);
        AW_TX_CAUSE_END();
        if(!out){
            AW_CombatEquipmentChanged();
            Con_Printf("%s went out in the water.\n",item.name);
            if(aw_inventory_light_out_sound)aw_inventory_light_out_sound();   /* "torch out" (PLAYER-LIGHT-WATER-SOUND-73) */
        }
        return;
    }
    if(item.light_time==AW_LIGHT_INFINITE)return;
    if(AW_InventoryLightLeft(&aw_state,&item)>seconds){AW_InventoryLightBurn(&aw_state,&item,seconds);return;}
    AW_CombatEquipmentStore();   /* the hand changes now: the gear's state kept first, as every unequip keeps it */
    if(!AW_InventoryLightBurn(&aw_state,&item,seconds)){
        AW_CombatEquipmentChanged();
        Con_Printf("%s burnt out (%d s of light used up).\n",item.name,item.light_time);
    }
}
/* ARMOUR-PIECE-NO-WEAR-73 (aw_combat.c aw_combat_gear_wear, declared there): the player's worn piece of combat slot HIT
 * (aw_combat.h AW_CombatArmorHitSlot order: cuirass, helmet, greaves, boots, left and right pauldron, left and right
 * gauntlet, the shield; 9 the right hand's weapon) loses POINTS of its condition (below 0: all of it), never below 0
 * (OpenMW 0.53 data/scripts/omw/mechanics/globalcontroller.lua onModifyItemCondition 25-33); a piece at 0 is taken off,
 * the copy kept at 0 to be repaired (its 'Unequip' there; combat.cpp reduceWeaponCondition 446-448 for the weapon). The
 * worn copy's own condition (SAVE-ITEM-INSTANCES-ONE-PER-KIND-66). -1 when nothing with a condition is worn there, 1
 * when it broke, else 0. The caller keeps the fight's sheet first and reads it again after (AW_CombatEquipmentStore,
 * AW_CombatEquipmentChanged). */
int AW_InventoryGearWear(int hit,int points);
int AW_InventoryGearWear(int hit,int points){
    static const unsigned char equip[10]={AW_SLOT_CUIRASS,AW_SLOT_HELMET,AW_SLOT_GREAVES,AW_SLOT_BOOTS,AW_SLOT_LPAULDRON,
        AW_SLOT_RPAULDRON,AW_SLOT_LGAUNTLET,AW_SLOT_RGAUNTLET,AW_SLOT_LEFT,AW_SLOT_RIGHT};
    aw_inventory_item_t item;int slot;
    if(hit<0 || hit>9 || loadout.on)return -1;
    slot=equip[hit];
    if(!AW_InventoryEquippedItem(slot,&item) || !(item.health>0) ||
       (hit<9?item.category!=AW_INV_ARMOUR || AW_InventoryHitSlot(AW_InventoryArmourSlot(item.subtype))!=hit:
              item.category!=AW_INV_WEAPON))return -1;
    return AW_InventorySlotWear(&aw_state,slot,item.health,points);
}
/* the fight's view of the player's gear: his sheet's weapon, shield and armour, their condition kept, the right hand's
 * ranged test and its ordinary weapon (AW_InventoryInit; a fixture calls it alone, GYM-SHOOT-RANGED-WEAPON-UNSEEN-74) */
void AW_InventoryCombatBind(void);
void AW_InventoryCombatBind(void){
    aw_combat_equipment=inv_combat;aw_combat_equipment_store=inv_store;
    aw_combat_player_ranged=inv_ranged;aw_combat_player_weapon_normal=inv_weapon_normal;
}
static unsigned long area_cache_release(void);    /* the cached area tables' releaser (below, with the area cache) */
void AW_InventoryInit(void){
    AW_FastReleaseRegister("cached area tables",area_cache_release);
    AW_InventoryCombatBind();
    aw_hand_block_item=inv_block_item;aw_hand_weapon_item=inv_weapon_item;
    AW_InventoryRoundsBind();   /* INVENTORY-EQUIP-KINDS-NOT-YET-67: the shot's round */
    aw_inventory_hand_item=AW_InventoryEquippedItem;
    aw_magic_frame=AW_MagicFrame;aw_item_weight=inv_weight;aw_inventory_carried=AW_InventoryCarried;aw_inventory_read_row=AW_InventoryReadRow;
    aw_light_frame=inv_light_frame;     /* TORCH-FUEL-29 */
    aw_save_items_loaded=inv_items_loaded;
    aw_worldui_condition=inv_condition_share;   /* INVENTORY-ITEM-INFO-67 */
    {extern int (*aw_combat_gear_wear)(int slot,int points);aw_combat_gear_wear=AW_InventoryGearWear;}   /* ARMOUR-PIECE-NO-WEAR-73 */
    {extern void (*chim_slot_joined)(void);
     chim_slot_joined=AW_AreaEffectsApply;      /* CHIM-GONE-LIST-64-CAP-68: a window's joined frame gets its gone bits */}
}
static void inv_level(void){
    if(inventory_world!=sv.worldmodel){
        inventory_world=sv.worldmodel;model_names_used=0;
        memset(drop_entity,0,sizeof(drop_entity));memset(drop_label,0,sizeof(drop_label));
        map_drop_count=0;
    }
}
/* Inventory is local single-player only. AmiQuake's alias loader/cache and
 * existing precache tables are reused; the local client gets the identical
 * newly admitted model slot before its first entity update. No remote protocol
 * or late server-only model index is invented. */
static int inv_model(const aw_inventory_item_t *item){
    int i;model_t *m;
    inv_level();if(!item->model[0] || svs.maxclients!=1)return 0;
    for(i=1;i<MAX_MODELS && sv.model_precache[i];i++)if(!strcmp(sv.model_precache[i],item->model))return i;
    if(i>=MAX_MODELS-AW_INVENTORY_KEEP_MODELS){drop_reason="World model table full; kept.";return 0;}
    if(model_names_used>=AW_INVENTORY_MODELS){drop_reason="Scene item model limit reached; kept.";return 0;}
    m=Mod_ForName((char *)item->model,false);
    if(!m || m->type!=mod_alias || !Cache_Check(&m->cache)){
        drop_reason="Item model unavailable; kept.";return 0;
    }
    strcpy(model_names[model_names_used],item->model);
    sv.model_precache[i]=model_names[model_names_used++];sv.models[i]=m;
    if(cls.state==ca_connected)cl.model_precache[i]=m;
    return i;
}
static int inv_edict_available(void){
    int i;edict_t *e;
    for(i=svs.maxclients+1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);
        if(e->free && (e->freetime<2 || sv.time-e->freetime>.5))return 1;
    }
    return sv.num_edicts<MAX_EDICTS;
}
static void inv_entity(edict_t *e,int index,int model){
    aw_dropped_item_t *d=&aw_state.inventory.dropped[index];
    e->v.classname=ED_NewString("aw_inventory_drop")-pr_strings;
    e->v.model=sv.model_precache[model]-pr_strings;e->v.modelindex=model;
    e->v.movetype=MOVETYPE_NONE;e->v.solid=SOLID_NOT;
    VectorCopy(d->position,e->v.origin);VectorCopy(d->position,e->v.oldorigin);
    e->v.angles[0]=e->v.angles[2]=0;e->v.angles[1]=d->yaw;
    drop_entity[index]=e;SV_LinkEdict(e,false);
}
/* CELL-CHANGES-59: the list's drops this map shows and does not show yet (outdoors: any map that converts the drop's
 * game units to a spot inside its world, a CHIM frame or an open-world region; in a room: the room of its number). */
static void ledger_spawn(void){
    int i,j,model;aw_inventory_item_t item;vec3_t local;
    if(!aw_ledger_on || !sv.active || svs.maxclients!=1)return;
    for(i=AW_LedgerFrom(&aw_ledger,AW_LEDGER_PLAYER);i<aw_ledger.count && !(aw_ledger.row[i].key&AW_LEDGER_BUILDER);i++){
        aw_ledger_row_t *r=&aw_ledger.row[i];aw_ledger_extra_t *x=r->extra;edict_t *e;
        if(!(r->fields&AW_LEDGER_DROPPED) || !x)continue;
        for(j=0;j<map_drop_count && map_drops[j].key!=r->key;j++);
        if(j<map_drop_count || !AW_PlacedLocal(r->at,r->where,x->position,local))continue;
        if(!AW_InventoryRead(x->item,&item) || !(model=inv_model(&item)) || !inv_edict_available() || !map_drop_room()){
            Con_Printf("Inventory: dropped item %s kept in the world change list; model/entity unavailable.\n",x->item);continue;
        }
        e=ED_Alloc();map_drop_add(r->key,e,item.name);ledger_drop_entity(e,model,local,x->yaw);
    }
}
/* MWSCRIPT-PLACE-OBJECTS-62: a script placed item ID (aw_mwhost.c): a drop row of the list, shown at once when its place
 * is on this map (the same spawn the list's drops take at a map load) */
int AW_InventoryPlace(const char *id,int at,int32_t where,const float game[3],float yaw){
    aw_inventory_item_t item;
    if(!aw_ledger_on || !sv.active || svs.maxclients!=1 || !AW_InventoryRead(id,&item) || !(item.flags&AW_INV_DROP) ||
       !item.model[0])return 0;
    if(!AW_LedgerPlaceItem(&aw_state,&aw_ledger,item.id,1,at,where,game,yaw))return 0;
    ledger_spawn();
    return 1;
}
void AW_InventorySpawn(void){
    int i,model;aw_inventory_item_t item;
    /* Called after a fresh server/map restore. Old edict addresses can now
     * belong to unrelated actors, even when the cached worldmodel is equal. */
    inventory_world=sv.worldmodel;model_names_used=0;
    memset(drop_entity,0,sizeof(drop_entity));memset(drop_label,0,sizeof(drop_label));
    map_drop_count=0;
    /* the starting outfit, worn from the first scene on (CHARGEN-NO-STARTING-CLOTHES-60); once per game, during the
     * loading screen: one read of initial.awi and its three rows; later spawns cost one global lookup */
    if(!AW_InventoryBootstrap())Con_Printf("Inventory: starting outfit unavailable (inventory/initial.awi).\n");
    if(aw_ledger_on){
        /* an older save's drops (keyed by map name) join the list once; then the list's drops of this map */
        if((i=AW_LedgerAdoptDrops(&aw_state,&aw_ledger))>0)Con_Printf("Inventory: %d dropped items of the save moved to the world change list.\n",i);
        ledger_spawn();return;
    }
    for(i=0;i<AW_INVENTORY_DROPS;i++){
        aw_dropped_item_t *d=&aw_state.inventory.dropped[i];
        if(d->count<1 || strcmp(d->scene,sv.name))continue;
        if(!AW_InventoryRead(d->id,&item) || !(model=inv_model(&item)) || !inv_edict_available()){
            Con_Printf("Inventory: dropped item %s retained in state; model/entity unavailable.\n",d->id);continue;
        }
        strcpy(drop_label[i],item.name);inv_entity(ED_Alloc(),i,model);
    }
}
/* A placement-only conservative region query over AmiQuake's existing hull0
 * BSP planes. Every leaf reached by the box must have the requested contents.
 * An enclosing swept box may reject a clear diagonal path, but cannot accept a
 * thin solid missed by point/corner samples. Bounded stack/work; never per frame.
 * SV_Move itself remains unchanged and receives point traces only. */
static int inv_hull_region(model_t *model,const float low[3],const float high[3],int wanted){
    hull_t *h;dclipnode_t *node;mplane_t *plane;
    int pending[128],top=1,work=8192,n,k;float near,far,a,b;
    if(!model || model->type!=mod_brush)return 0;
    h=&model->hulls[0];
    if(!h->clipnodes || !h->planes || h->firstclipnode<0 || h->lastclipnode<h->firstclipnode)return 0;
    pending[0]=h->firstclipnode;
    while(top){
        n=pending[--top];if(--work<0)return 0;
        if(n<0){if(n!=wanted)return 0;continue;}
        if(n<h->firstclipnode || n>h->lastclipnode)return 0;
        node=&h->clipnodes[n];
        if(node->planenum<0 || node->planenum>=model->numplanes)return 0;
        plane=&h->planes[node->planenum];near=far=-plane->dist;
        for(k=0;k<3;k++){
            a=plane->normal[k]*low[k];b=plane->normal[k]*high[k];
            near+=a<b?a:b;far+=a>b?a:b;
        }
        if(!(near<=far))return 0;
        if(top>125)return 0;
        if(near>=0)pending[top++]=node->children[0];
        else if(far<0)pending[top++]=node->children[1];
        else{pending[top++]=node->children[0];pending[top++]=node->children[1];}
    }
    return 1;
}
static void inv_local_bounds(edict_t *entity,const float low[3],const float high[3],float local_low[3],float local_high[3]){
    vec3_t forward,right,up,point,delta;int corner,k;
    AngleVectors(entity->v.angles,forward,right,up);
    for(k=0;k<3;k++){local_low[k]=32768;local_high[k]=-32768;}
    for(corner=0;corner<8;corner++){
        for(k=0;k<3;k++)point[k]=(corner&(1<<k))?high[k]:low[k];
        VectorSubtract(point,entity->v.origin,delta);
        point[0]=DotProduct(delta,forward);point[1]=-DotProduct(delta,right);point[2]=DotProduct(delta,up);
        for(k=0;k<3;k++){if(point[k]<local_low[k])local_low[k]=point[k];if(point[k]>local_high[k])local_high[k]=point[k];}
    }
}
/* E's linked box (absmin/absmax) meets the box LOW..HIGH */
static int inv_box_meets(const edict_t *e,const float low[3],const float high[3]){
    int k;
    for(k=0;k<3;k++)if(high[k]<=e->v.absmin[k] || low[k]>=e->v.absmax[k])return 0;
    return 1;
}
static int inv_space_blocked(const edict_t *e,int number){
    if(!e)Q_strcpy_bounded(space_blocker,"the map",sizeof(space_blocker));
    else Q_snprintf(space_blocker,sizeof(space_blocker),"entity %d (%s, solid %d)",number,
                    e->v.model?pr_strings+e->v.model:"no model",(int)e->v.solid);
    return 0;
}
static int inv_space_clear(const float low[3],const float high[3],edict_t *player){
    int i,k,index,overlap;edict_t *e;vec3_t local_low,local_high;
    if(!inv_hull_region(sv.worldmodel,low,high,CONTENTS_EMPTY))return inv_space_blocked(NULL,0);
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free || e==player || e->v.solid==SOLID_NOT || e->v.solid==SOLID_TRIGGER)continue;
        /* DROP-ROOM-BRUSH-ENTITY-59: only an entity whose linked box meets the region can be in the way; a brush
         * entity's hull 0 reads solid everywhere outside its own faces (Quake's submodels have no empty leaves), so
         * every brush entity of a room refused every drop there */
        if(!inv_box_meets(e,low,high))continue;
        if(e->v.solid==SOLID_BSP){
            index=(int)e->v.modelindex;if(index<=0 || index>=MAX_MODELS || !sv.models[index])return inv_space_blocked(e,i);
            inv_local_bounds(e,low,high,local_low,local_high);
            if(!inv_hull_region(sv.models[index],local_low,local_high,CONTENTS_EMPTY))return inv_space_blocked(e,i);
        }else{
            overlap=1;
            for(k=0;k<3;k++)if(high[k]<=e->v.origin[k]+e->v.mins[k] || low[k]>=e->v.origin[k]+e->v.maxs[k])overlap=0;
            if(overlap)return inv_space_blocked(e,i);
        }
    }
    return 1;
}
static int inv_support(const float low[3],const float high[3]){
    int i,index;edict_t *e;vec3_t local_low,local_high;
    if(inv_hull_region(sv.worldmodel,low,high,CONTENTS_SOLID))return 1;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free || e->v.solid!=SOLID_BSP || !inv_box_meets(e,low,high))continue;   /* as above */
        index=(int)e->v.modelindex;if(index<=0 || index>=MAX_MODELS || !sv.models[index])continue;
        inv_local_bounds(e,low,high,local_low,local_high);
        if(inv_hull_region(sv.models[index],local_low,local_high,CONTENTS_SOLID))return 1;
    }
    return 0;
}
/* CELL-CHANGES-59: on a streamed (CHIM) map the hull query below sees only the frame's own BSP, not the streamed
 * ground and models (DROP-CHIM-REFUSED-59); there the footprint is checked with point traces, which see all of it
 * (SV_Move): under each bottom corner of the item and its centre dry, walkable ground within a few units, and no
 * corner starting inside something solid (a wall, a crate).
 * DROP-ROOM-BRUSH-ENTITY-59 (v0.0.63): the original and OpenMW (World::dropObjectOnGround) drop an item on the ground
 * under the drop point and never refuse it for an uneven floor; tomb and cave floors (Andrano Ancestral Tomb) failed
 * the every-corner rule. Now only the centre needs dry, walkable ground; the corners are no longer a refusal. */
static int inv_trace_support(const float position[3],const float mins[3],const float maxs[3],edict_t *p){
    vec3_t start,end;trace_t tr;float bottom=position[2]+mins[2];
    (void)maxs;
    VectorCopy(position,start);start[2]=bottom+8;VectorCopy(start,end);end[2]=bottom-6;
    tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);
    if(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<.69f ||
       SV_PointContents(tr.endpos)<=CONTENTS_WATER)return 0;
    return 1;
}
/* DROP-ROOM-BRUSH-ENTITY-59: when the spot ahead fails, the item goes on the floor under the player, as OpenMW does
 * (dropObjectOnGround uses the actor's own position). POSITION gets the ground point raised by -MINS[2]. */
static int inv_feet_drop(edict_t *p,const float mins[3],const float maxs[3],float position[3]){
    vec3_t start,end;trace_t tr;
    VectorCopy(p->v.origin,start);VectorCopy(start,end);end[2]-=256;
    tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);
    if(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<.69f ||
       SV_PointContents(tr.endpos)<=CONTENTS_WATER)return 0;
    VectorCopy(tr.endpos,position);position[2]-=mins[2];position[2]+=.0625f;
    return inv_trace_support(position,mins,maxs,p);
}
/* aw_inventory drops [look N] (DROP-REFUSED-CENSUS-ROOM-67, test sessions, as aw_inventory drop): the world change
 * list's drops this map shows, nearest the eye first (name, item, position, distance, the row's place: room, cell or
 * scene); look N turns the view to the Nth (0 the nearest) as aw_aim does, so a session can take it again with E. */
static void drops_command(void){
    int order[AW_INVENTORY_DROPS],n=0,i,j,k,r;float d[AW_INVENTORY_DROPS],dist;edict_t *p,*e;vec3_t eye,delta;
    if(!aw_ledger_on || !svs.clients || !(p=svs.clients[0].edict)){Con_Printf("aw_inventory drops: the world change list is off.\n");return;}
    inv_level();VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    for(i=0;i<map_drop_count && n<AW_INVENTORY_DROPS;i++){
        if(!(e=map_drops[i].e) || e->free)continue;
        VectorSubtract(e->v.origin,eye,delta);dist=(float)sqrt(DotProduct(delta,delta));
        for(j=n;j>0 && d[j-1]>dist;j--){d[j]=d[j-1];order[j]=order[j-1];}
        d[j]=dist;order[j]=i;n++;
    }
    if(Cmd_Argc()==4){
        k=atoi(Cmd_Argv(3));
        if(Q_strcasecmp(Cmd_Argv(2),"look") || k<0 || k>=n){Con_Printf("aw_inventory drops look N: %d drops shown here.\n",n);return;}
        e=map_drops[order[k]].e;VectorSubtract(e->v.origin,eye,delta);
        cl.viewangles[1]=(float)(atan2(delta[1],delta[0])*180/M_PI);
        cl.viewangles[0]=(float)(-atan2(delta[2],sqrt(delta[0]*delta[0]+delta[1]*delta[1]))*180/M_PI);   /* down is +pitch */
        cl.viewangles[2]=0;VectorCopy(cl.viewangles,p->v.angles);p->v.fixangle=1;
        Con_Printf("aw_inventory drops look: %s at %.0f units.\n",map_drops[order[k]].label,d[k]);return;
    }
    Con_Printf("Drops shown on this map: %d (the world change list holds %d rows).\n",n,aw_ledger.count);
    for(i=0;i<n;i++){
        e=map_drops[order[i]].e;r=AW_LedgerFind(&aw_ledger,map_drops[order[i]].key);
        Con_Printf("  %d: %s (%s) at %.0f %.0f %.0f, %.0f units, %s %ld\n",i,map_drops[order[i]].label,
                   r>=0 && aw_ledger.row[r].extra?aw_ledger.row[r].extra->item:"?",e->v.origin[0],e->v.origin[1],
                   e->v.origin[2],d[i],r<0?"no row":aw_ledger.row[r].at==AW_AT_ROOM?"room":
                   aw_ledger.row[r].at==AW_AT_CELL?"cell":"scene",r<0?0L:(long)aw_ledger.row[r].where);
    }
}
/* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: the line that refuses ID's drop when it is a bound item, NULL for any other item
 * (aw_cast.c sets it: aw_bound.h; NULL, no item bound, in the fixtures) */
const char *(*aw_inventory_bound_refusal)(const char *id);
/* INVISIBILITY-NEVER-BROKEN-75: a pick-up and a drop end the player's Invisibility (aw_cast.c break_invisibility sets
 * it; NULL, as in a fixture: nothing ends). Declared here and where it is set, not in aw_inventory.h (stages key it). */
void (*aw_inventory_invisibility_break)(struct edict_s *actor,const char *cause);
/* that line for ID, NULL when it is no bound item: the drop, the container's put, the companion's share and the sale
 * ask it (OpenMW 0.53 mwgui/draganddrop.cpp 107-113, itemtransfer.hpp 33-36, companionwindow.cpp 85-88,
 * tradeitemmodel.cpp 194-195); declared where it is used, aw_cstrip.c, aw_mwhost.c and aw_dialwin.c */
const char *AW_InventoryBoundLine(const char *id);
const char *AW_InventoryBoundLine(const char *id){return id && aw_inventory_bound_refusal?aw_inventory_bound_refusal(id):NULL;}
int AW_InventoryDropHere(const aw_inventory_item_t *item,int32_t count){
    edict_t *p,*e;trace_t tr;vec3_t forward,right,up,eye,start,end,position,mins,maxs,low,high,swept_low,swept_high,point;
    int model,index,j,corner,chim,ahead;float yaw;const char *bound;
    drop_reason="Cannot drop this item here; kept.";
    /* a summoned item never goes to the ground (OpenMW 0.53 mwgui/draganddrop.cpp 107-113: sBarterDialog12) */
    if(item && aw_inventory_bound_refusal && (bound=aw_inventory_bound_refusal(item->id))!=NULL){drop_reason=bound;return 0;}
    if(!item || !(item->flags&AW_INV_DROP) || !sv.active || svs.maxclients!=1 ||
       !svs.clients || !(p=svs.clients[0].edict) || p->v.health<=0 ||
       p->v.movetype!=MOVETYPE_WALK || p->v.waterlevel>=2)return 0;
    /* Point traces include streamed/scenery/barrier collision, but the full
     * footprint query below currently certifies only BSP world/brush volumes.
     * Refuse that unsupported context before model/entity/ownership admission.
     * CELL-CHANGES-59: with the world change list a CHIM map's drop is checked by point traces (inv_trace_support).
     * DROP-REFUSED-CENSUS-ROOM-67 (v0.0.69): that refusal is the old fixed tables' alone. With the world change list
     * (the default) every area kind takes a drop: the point traces see the streamed, the room and the scenery
     * collision (SV_Move, world.c: AW_SceneryClip), and the boxes that clip only the player (aw_barrier.c: the
     * opening's and the world's invisible walls) are checked on the drop's path below. The story's hold
     * (AW_StoryRestricted, CharGenState 0 or over: the prison ship up to the census office's exit door) refused every
     * drop here, the census office's rooms included, where the original's inventory is open from the papers on
     * (CharGenStatsSheet's EnableInventoryMenu; AW_StoryInventoryAllowed) and nothing holds a drop back: OpenMW 0.53
     * mwgui/hud.cpp onWorldClicked and worlditemmodel.hpp dropItemImpl, World::placeObject / dropObjectOnGround. */
    chim=Chim_Active();
    if(!aw_ledger_on && (chim || AW_SceneryCount()>0 || AW_StoryRestricted())){
        drop_reason="Cannot place items in this area yet; kept.";return 0;
    }
    if(!aw_ledger_on){     /* the old fixed table: 32 drops (the world change list has no such ceiling) */
        for(j=0;j<AW_INVENTORY_DROPS && aw_state.inventory.dropped[j].count;j++);
        if(j==AW_INVENTORY_DROPS){drop_reason="Ground item limit (32); kept.";return 0;}
    }else if(!map_drop_room()){drop_reason="Ground item limit (32) on this map; kept.";return 0;}
    if(!inv_edict_available()){drop_reason="No available world entity; kept.";return 0;}
    model=inv_model(item);if(!model)return 0;
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];
    AngleVectors(p->v.v_angle,forward,right,up);
    for(j=0;j<3;j++)start[j]=eye[j]+forward[j]*24;
    start[2]=eye[2];
    /* The forward start must not teleport the drop beyond an intervening wall. */
    tr=SV_Move(eye,vec3_origin,vec3_origin,start,MOVE_NORMAL,p);
    ahead=!tr.startsolid && !tr.allsolid && tr.fraction>=1;
    if(!ahead && !aw_ledger_on){drop_reason="Drop path obstructed; kept.";return 0;}
    /* DROP-REFUSED-CENSUS-ROOM-67: nor beyond an invisible wall (a box that clips only the player, aw_barrier.c). With
     * the world change list a spot ahead that cannot take the item is no refusal: the item goes on the floor under
     * the player (below), as the original's drop does when the cursor's spot cannot (OpenMW 0.53 worlditemmodel.hpp
     * dropItemImpl: canPlaceObject, else World::dropObjectOnGround at the actor's own position). */
    if(ahead && aw_ledger_on && AW_BarrierPointBlocked(eye,start))ahead=0;
    if(ahead){
        VectorCopy(start,end);end[2]-=256;
        tr=SV_Move(start,vec3_origin,vec3_origin,end,MOVE_NORMAL,p);
        if(tr.startsolid || tr.allsolid || tr.fraction>=1 || tr.plane.normal[2]<.69f ||
           SV_PointContents(tr.endpos)<=CONTENTS_WATER){
            if(!aw_ledger_on){drop_reason="No dry floor for item; kept.";return 0;}
            ahead=0;
        }else if(aw_ledger_on && AW_BarrierPointBlocked(start,tr.endpos))ahead=0;
    }
    yaw=p->v.v_angle[1];point[0]=point[2]=0;point[1]=yaw;AngleVectors(point,forward,right,up);
    for(j=0;j<3;j++){mins[j]=32768;maxs[j]=-32768;}
    for(corner=0;corner<8;corner++){
        for(j=0;j<3;j++){
            float value=(corner&(1<<j))?sv.models[model]->maxs[j]:sv.models[model]->mins[j];
            if(!(value>=-512 && value<=512))return 0;
            start[j]=value;
        }
        for(j=0;j<3;j++){
            float value=start[0]*forward[j]-start[1]*right[j]+start[2]*up[j];
            if(value<mins[j])mins[j]=value;
            if(value>maxs[j])maxs[j]=value;
        }
    }
    VectorCopy(tr.endpos,position);position[2]-=mins[2];position[2]+=.0625f;
    for(j=0;j<3;j++){
        low[j]=position[j]+mins[j];high[j]=position[j]+maxs[j];
        swept_low[j]=low[j]<eye[j]+mins[j]?low[j]:eye[j]+mins[j];
        swept_high[j]=high[j]>eye[j]+maxs[j]?high[j]:eye[j]+maxs[j];
    }
    /* DROP-ROOM-BRUSH-ENTITY-59: a converted room stands on model collision the hull query below does not see (the
     * Census Office floor), so with the world change list a room is checked by the same point traces */
    if(chim || aw_ledger_on){
        drop_reason="Item footprint unsupported; kept.";
        if(!(ahead && inv_trace_support(position,mins,maxs,p)) && !inv_feet_drop(p,mins,maxs,position))return 0;
    }else{
    drop_reason="Item path or footprint obstructed; kept.";
    if(!inv_space_clear(swept_low,swept_high,p) || !inv_space_clear(low,high,p))return 0;
    /* Require the whole footprint's shallow support slab inside one dry solid
     * world/brush volume. This deliberately refuses bridging holes and ledges. */
    high[2]=low[2]-.125f;low[2]-=.25f;
    drop_reason="Item footprint unsupported; kept.";
    if(!inv_support(low,high))return 0;
    }
    /* INVISIBILITY-NEVER-BROKEN-75: a drop ends the player's Invisibility (hud.cpp 172, worlditemmodel.hpp 27) */
    if(aw_inventory_invisibility_break)aw_inventory_invisibility_break(NULL,"an item dropped");
    AW_CombatEquipmentStore();
    if(aw_ledger_on){
        /* CELL-CHANGES-59: the drop is a row of the world change list at this place (aw_ledger_drops.c) */
        int at;int32_t where;float game[3];uint32_t key;
        drop_reason="Cannot place items here; kept.";
        if(!AW_PlacedWhere(position,&at,&where,game))return 0;
        e=ED_Alloc();
        if(!(key=AW_LedgerDrop(&aw_state,&aw_ledger,item,count,at,where,game,yaw))){
            ED_Free(e);drop_reason="Inventory transfer refused; kept.";return 0;}
        map_drop_add(key,e,item->name);ledger_drop_entity(e,model,position,yaw);AW_CombatEquipmentChanged();
        AW_UIDropped(item->name,count,2);return 1;   /* DROP-NAME-ONLY-BOX-78: "Dropped NAME.", not the name alone */
    }
    e=ED_Alloc();index=AW_InventoryDrop(&aw_state,item,count,sv.name,position,yaw);
    if(index<0){ED_Free(e);drop_reason="Inventory transfer refused; kept.";return 0;}
    strcpy(drop_label[index],item->name);inv_entity(e,index,model);AW_CombatEquipmentChanged();
    AW_UIDropped(item->name,count,2);return 1;   /* DROP-NAME-ONLY-BOX-78 */
}

/* gfx/hud-settings.txt lines "<GMST> <value>" (tools/prepare_icons.py hud_settings), the file read once. */
static int hud_setting(const char *key,char *out,int size){
    static char text[512];static int loaded;
    FILE *f=NULL;int n;const char *p;size_t k=strlen(key);
    if(!loaded){
        loaded=1;text[0]=0;n=COM_FOpenFile("gfx/hud-settings.txt",&f);
        if(f){if(n>0 && n<(int)sizeof(text) && fread(text,1,n,f)==(size_t)n)text[n]=0;else text[0]=0;fclose(f);}
    }
    for(p=text;*p;){
        if(!strncmp(p,key,k) && p[k]==' '){
            p+=k+1;for(n=0;n<size-1 && p[n] && p[n]!='\n' && p[n]!='\r';n++)out[n]=p[n];
            out[n]=0;return n>0;
        }
        p=strchr(p,'\n');if(!p)break;p++;
    }
    return 0;
}
/* The activation distance (GMST iMaxActivateDist, game units) in map units (a quarter scale, aw_mwhost.c
 * to_game_units). Data built before FOCUS-BOX-58 lacks the line: the original's own setting, 192, said once. */
float AW_ActivateDistance(void){
    static float reach=-1;char value[32];int n;
    if(reach>0)return reach;
    n=hud_setting("iMaxActivateDist",value,sizeof(value))?atoi(value):0;
    if(n<1 || n>100000){Con_Printf("Activation distance not in this build's data; the original's 192 used.\n");n=192;}
    reach=n*0.25f;return reach;
}
/* TELEKINESIS-EFFECT-73 (aw_activate.h AW_TelekinesisReach): the map units the player's Telekinesis adds to the use's
 * reach now, 0 without it; aw_scene.c sets it with the frame's one focus. Declared here and by its caller, not in
 * aw_inventory.h, which CHIM world stages key. */
static float use_extra;
void AW_InventoryReachExtra(float extra);
void AW_InventoryReachExtra(float extra){use_extra=extra>0?extra:0;}
/* OpenMW 0.51 shows weights with up to two decimals, trailing zeros dropped (mwgui/tooltips.cpp toString). */
static void weight_text(float weight,char *out,int size){
    int n;Q_snprintf(out,size,"%.2f",weight);n=strlen(out);
    while(n>0 && out[n-1]=='0')out[--n]=0;
    if(n>0 && out[n-1]=='.')out[--n]=0;
}
/* LOOT-WINDOW-ITEM-PROPERTIES-60: the container strip's properties line for item ID, as the original's item tooltip
 * reads it (the kind, weight, value and, for gear, its condition), within COLUMNS characters: the full words when they
 * fit, else the short ones. One catalogue read per newly selected item, never per frame. 0 when the item is unknown. */
int AW_InventoryPropertiesLine(const char *id,int columns,char *out,int size){
    static char cached_id[64];static aw_inventory_item_t item;static int cached_ok;
    static const char *const kinds[]={"Item","Weapon","Armor","Clothing","Potion","Ingredient","Book","Misc"};
    char weight[24],type[32],condition[24];const char *kind;int pass;
    if(!out || size<2)return 0;
    out[0]=0;
    if(!id || !*id)return 0;
    if(strcmp(cached_id,id)){Q_strcpy_bounded(cached_id,id,sizeof(cached_id));cached_ok=AW_InventoryRead(cached_id,&item);}
    if(!cached_ok)return 0;
    kind=item.category>=0 && item.category<8?kinds[item.category]:"Item";
    if(item.flags&AW_INV_LIGHT)kind="Light";
    if(AW_GearBoxKind(&item)!=AW_GEARBOX_NONE){
        if(item.category==AW_INV_WEAPON)kind=gear_weapons[item.subtype];
        else if(item.category==AW_INV_CLOTHING)kind=gear_clothes[item.subtype];
        else kind=gear_armour[item.subtype];
    }
    Q_strcpy_bounded(type,kind,sizeof(type));
    if(item.category==AW_INV_ARMOUR && item.shield_class>=0 && item.shield_class<3){
        strcat(type," ");strcat(type,gear_classes[item.shield_class]);
    }
    weight_text(item.weight,weight,sizeof(weight));
    for(pass=0;pass<2;pass++){
        condition[0]=0;
        if((item.category==AW_INV_WEAPON || item.category==AW_INV_ARMOUR) && item.health>0)
            Q_snprintf(condition,sizeof(condition),pass?"  Cnd %d":"  Condition %d",(int)item.health);
        Q_snprintf(out,size,pass?"%s  Wt %s  Val %d%s":"%s  Weight %s  Value %d%s",type,weight,item.value,condition);
        if(columns<=0 || (int)strlen(out)<=columns)break;
    }
    if(columns>0 && columns<size && (int)strlen(out)>columns)out[columns]=0;
    return 1;
}
/* FOCUS-NPC-OVERRIDES-ITEM-62: the distance along the view of the last aimed drop (inv_target, ledger_target) and
 * placed row (placed_target), map units from the eye; -1 none */
static float drop_aim=-1,placed_aim=-1;
/* PLANT-BOX-AIM-69: the last placed_target's best row and its ray (eye, direction, a room's shift), and whether the last
 * AW_InventoryAimDistance went to that row (no nearer drop), for AW_PlacedAimHolds */
static int placed_best=-1,aim_is_placed;
static vec3_t placed_eye,placed_dir,placed_shift;
static int inv_target(void){
    int i,best=-1;float distance=AW_ActivateDistance()+use_extra,along,side;edict_t *p;vec3_t f,r,u,eye,delta;trace_t tr;
    drop_aim=-1;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))return -1;
    inv_level();VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];eye[2]-=AW_MoveEyeDrop(p);
    AngleVectors(p->v.v_angle,f,r,u);
    for(i=0;i<AW_INVENTORY_DROPS;i++)if(drop_entity[i] && !drop_entity[i]->free && aw_state.inventory.dropped[i].count>0){
        VectorSubtract(drop_entity[i]->v.origin,eye,delta);along=DotProduct(delta,f);
        /* within the activation distance from the eye (not only along the view) */
        if(along<0 || along>distance || DotProduct(delta,delta)>distance*distance)continue;
        side=DotProduct(delta,delta)-along*along;if(side>64)continue;
        tr=SV_Move(eye,vec3_origin,vec3_origin,drop_entity[i]->v.origin,MOVE_NOMONSTERS,p);
        if(tr.fraction<1)continue;
        distance=along;best=i;
    }
    if(best>=0)drop_aim=distance;
    return best;
}
/* CELL-CHANGES-59: the same aim over the drops of the world change list this map shows */
static int ledger_target(void){
    int i,best=-1;float distance=AW_ActivateDistance()+use_extra,along,side;edict_t *p,*e;vec3_t f,r,u,eye,delta;trace_t tr;
    drop_aim=-1;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))return -1;
    inv_level();VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];eye[2]-=AW_MoveEyeDrop(p);
    AngleVectors(p->v.v_angle,f,r,u);
    for(i=0;i<map_drop_count;i++){
        if(!map_drops[i].key || !(e=map_drops[i].e) || e->free)continue;
        VectorSubtract(e->v.origin,eye,delta);along=DotProduct(delta,f);
        if(along<0 || along>distance || DotProduct(delta,delta)>distance*distance)continue;
        side=DotProduct(delta,delta)-along*along;if(side>64)continue;
        tr=SV_Move(eye,vec3_origin,vec3_origin,e->v.origin,MOVE_NOMONSTERS,p);
        if(tr.fraction<1)continue;
        distance=along;best=i;
    }
    if(best>=0)drop_aim=distance;
    return best;
}
/* the aimed drop of either store, -1 none */
static int drop_aimed(void){return aw_ledger_on?ledger_target():inv_target();}
/* FOCUS-NPC-OVERRIDES-ITEM-62 (aw_inventory.h) */
static int placed_target(void);
float AW_InventoryAimDistance(void){
    float drop=drop_aimed()>=0?drop_aim:-1,placed=placed_target()>=0?placed_aim:-1;
    aim_is_placed=placed>=0 && (drop<0 || placed<=drop);
    if(drop<0)return placed;
    return placed<0 || drop<placed?drop:placed;
}
const char *AW_InventoryHint(void){
    int i=drop_aimed();
    return i<0?NULL:aw_ledger_on?map_drops[i].label:drop_label[i];
}
int AW_InventoryFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned){
    static char cached_id[64],label_weight[32],label_value[32];static aw_inventory_item_t item;static int cached_ok,labels;
    char number[24];int i=drop_aimed();const char *id=NULL,*label=NULL;
    if(i>=0 && aw_ledger_on){
        int k=AW_LedgerFind(&aw_ledger,map_drops[i].key);
        if(k>=0 && aw_ledger.row[k].extra){id=aw_ledger.row[k].extra->item;label=map_drops[i].label;}
    }else if(i>=0){id=aw_state.inventory.dropped[i].id;label=drop_label[i];}
    if(!id || !name || !weight_line || !value_line || line_size<2)return 0;
    if(!labels){
        labels=1;
        if(!hud_setting("sWeight",label_weight,sizeof(label_weight)))strcpy(label_weight,"Weight");
        if(!hud_setting("sValue",label_value,sizeof(label_value)))strcpy(label_value,"Value");
    }
    /* one catalogue read per newly aimed item, not per frame */
    if(strcmp(cached_id,id)){
        Q_strcpy_bounded(cached_id,id,sizeof(cached_id));
        cached_ok=AW_InventoryRead(cached_id,&item);
    }
    *name=label;weight_line[0]=value_line[0]=0;
    if(cached_ok){
        weight_text(item.weight,number,sizeof(number));
        Q_snprintf(weight_line,line_size,"%s: %s",label_weight,number);
        Q_snprintf(value_line,line_size,"%s: %d",label_value,item.value);
    }
    /* the player's own dropped items are never theft */
    if(owned)*owned=0;
    return 1;
}
/* Placed things (FOCUS-BOX-58): id1/focus.awf (tools/prepare_focus.py), the loaded room's rows read once per map,
 * outdoors the rows of the player's exterior cell and its neighbours (focus_load).
 * Positions are game units; the room map is a quarter scale plus its shift (aw_mwhost.c AW_MwscriptRoomShift, the
 * same shift the scripts' placements use). Rows whose reference has an edict here (aw_ref: actors, doors) are left
 * to that edict's own targeting; an object a script disabled shows no box. */
/* FOCUS-ROWS-WINDOW-OVERFLOW-66: the rows of the busiest 3 x 3 cells outdoors fit: the most in the original data is
 * 1192 (with the named activators; 10 areas were over 1024, the rows past it never read); 1536 leaves 29 % room.
 * Budget: 100 bytes a row (focus_row_t), 153.6 KB allocated at the first place read (51 KB more than at 1024), against
 * the 32 MB Fast requirement. aw_placed.c PLACED_MAX (the items of these rows it draws) stays 1024: the most items
 * are 601 in a room and 100 in a 3 x 3 outdoor window (tools/prepare_focus.py checks both at build time). */
#define FOCUS_ROWS 1536
#define FOCUS_ROW 64
#define FOCUS_ROW2 96          /* AWF2 (PICKUP-PLACED-58): the AWF1 row, then the item's record id (32 bytes) */
#define FOCUS_ID 32
/* The row's action code (byte 2, tools/prepare_focus.py ACT_*): bits 0-1 the kind, bit 2 owned, bit 3 magic scroll. */
#define FOCUS_ACT_TAKE 1
#define FOCUS_ACT_READ 2
#define FOCUS_ACT_TALK 3
#define FOCUS_ACT_OWNED 4
#define FOCUS_ACT_MAGIC_SCROLL 8
static int focus_stride=FOCUS_ROW;
/* lock: a container's lock level in the data (CONTAINER-WINDOW-59, row byte 3; 0 for everything else) */
/* name: 35 characters of the row's name field, and for a door (the destination cell's name) the rest of a longer name
 * from the row's id field, which a door does not use (INFO-BOX-TEXT-CUT-62): up to 35 + 31 characters */
#define FOCUS_NAME_FIELD 36
#define FOCUS_NAME_LONG (FOCUS_NAME_FIELD-1+FOCUS_ID-1)
/* box: OUTDOOR-CONTAINER-AIM-66, an exterior container's box (tools/prepare_focus.py CONTAINER_BOXES, packed in its id
 * field as a board's): its index in focus_board_axis, -1 none (a room's container: the room ray; no measured model) */
/* picked, hidden: PLANT-PICK-DIRECT-DEFAULT-69, a plant (FOCUS_ACT_PICK) whose contents are gone: not aimed at under the
 * AmiWind pick; hidden 1 when this engine took its room placement out of the view (shown picked) */
/* detect: NIGHT-EYE-DETECT-NO-EFFECT-71, an item row's bits for Detect Key and Detect Enchantment once its record was
 * read (FOCUS_DETECT_READ | aw_detect.h AW_DETECT_HAS_*), 0 not read yet (AW_InventoryDetect); in the struct's padding */
#define FOCUS_DETECT_READ 0x80
typedef struct {vec3_t at;float weight;int value;unsigned reference;char kind,owned,edict,live,action,name[FOCUS_NAME_LONG+1];short drawn,box;unsigned char lock,picked,hidden,detect;} focus_row_t;
static focus_row_t *focus_rows;
static int focus_count;
static model_t *focus_world;
/* WANDER-DOOR-RULE-66 (AW_PlacedDoors): the load door rows ('D') whose position is in this map's units, by index, made
 * with the rows; 512 bytes. The most load doors in one place of the original data: see docs/NPC_PATHFINDING.md (doors). */
#define FOCUS_DOORS 256
static short focus_doors[FOCUS_DOORS];
static int focus_door_count;
static unsigned long focus_doors_over;     /* doors past the list at a load (none expected; said once a load) */
/* SIGNPOST-NAMES-MISSING-65: a named board ('N' row, tools/prepare_focus.py SIGN_BOARD_BOXES): its row sits at the
 * board's centre and its id field holds the box's half extents and the reference's rotation (a unit quaternion). The box's three
 * half axes (map units, turned as drawn) are kept here, the row's value is its index; the view ray is tested against
 * that box. NAMED-ACTIVATOR-FOCUS-66: every named activator (beds, shrines, banners ...) the same way; the most in one
 * place of the original data: 18 in a room, 78 in a 3 x 3 exterior window (measured on the built table, 13 November 2026). */
/* OUTDOOR-CONTAINER-AIM-66: the exterior containers' boxes share the table (the most in a 3 x 3 window of the original
 * data: tools/container_census.py window_boxes).
 * PLANT-BOX-AIM-69: every plant that opens as a container (FARGOTH-STASH-STUMP-69) carries its box too, 19,879 more
 * outdoors: with them the most in one 3 x 3 window of the three masters is 1,183, and at 256 the boxes past the table
 * took 379 signpost boards out of focus in 182 places. As many boxes as rows (FOCUS_ROWS): every box belongs to a row,
 * so the table can never run out before the rows do (tools/prepare_focus.py WINDOW_BOXES checks it at build time).
 * 1536 x 36 bytes = 55,296 bytes, allocated with the rows at the first place read (focus_load), no longer in the BSS
 * (9,216 bytes less there): the engine's static size is taken before the heap and the automatic CHIM cache bank is
 * sized in whole MiB from what is left (chim_zone.c ChimZone_AutoStep), so a table there could cost the bank a MiB;
 * allocated after the start it takes from the free Fast RAM as the rows' 153.6 KB do. Not allocated: no boxes (the
 * boards and boxed containers are aimed as without them, a board not at all). */
#define FOCUS_BOARDS 1536
static float (*focus_board_axis)[3][3];
static int focus_boards;
static float focus_f32(const byte *p){
    uint32_t bits=(uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);float v;
    memcpy(&v,&bits,4);return v;
}
/* The half axes of a board's box in game units: column k of the reference's rotation (the builder's quaternion of
 * tools/prepare_focus.py reference_rotation) times half extent k. */
static int focus_board_add(const byte *box){
    float h[3],q[4],m[3][3],n;int i,k;
    if(!focus_board_axis || focus_boards>=FOCUS_BOARDS)return -1;
    for(i=0;i<3;i++){h[i]=focus_f32(box+4*i);if(!(h[i]>=0 && h[i]<100000))return -1;}
    for(i=0;i<4;i++){q[i]=focus_f32(box+12+4*i);if(!(q[i]>=-1.01f && q[i]<=1.01f))return -1;}
    n=q[0]*q[0]+q[1]*q[1]+q[2]*q[2]+q[3]*q[3];
    if(n<.98f || n>1.02f)return -1;          /* not a unit quaternion (an empty or older field): no box */
    /* the rotation from the builder's unit quaternion (w, x, y, z): multiplications only, no sine or cosine
     * (those reach 68040-unimplemented instructions); tools/prepare_focus.py quaternion_matrix */
    m[0][0]=1-2*(q[2]*q[2]+q[3]*q[3]);m[0][1]=2*(q[1]*q[2]-q[0]*q[3]);m[0][2]=2*(q[1]*q[3]+q[0]*q[2]);
    m[1][0]=2*(q[1]*q[2]+q[0]*q[3]);m[1][1]=1-2*(q[1]*q[1]+q[3]*q[3]);m[1][2]=2*(q[2]*q[3]-q[0]*q[1]);
    m[2][0]=2*(q[1]*q[3]-q[0]*q[2]);m[2][1]=2*(q[2]*q[3]+q[0]*q[1]);m[2][2]=1-2*(q[1]*q[1]+q[2]*q[2]);
    for(k=0;k<3;k++)for(i=0;i<3;i++)focus_board_axis[focus_boards][k][i]=m[i][k]*h[k];
    return focus_boards++;
}
/* Where the ray EYE + t*DIR (t >= 0) enters the box CENTRE +- the half axes AXIS, -1 when it misses (the slab test). */
static float focus_board_ray(const float axis[3][3],const vec3_t centre,const vec3_t eye,const vec3_t dir){
    float lo=0,hi=1e9f,len,e,f,t0,t1,tmp;int k;vec3_t d;
    VectorSubtract(eye,centre,d);
    for(k=0;k<3;k++){
        len=DotProduct(axis[k],axis[k]);if(len<1e-6f)return -1;
        e=DotProduct(d,axis[k])/len;f=DotProduct(dir,axis[k])/len;   /* the box's own coordinate along k: e + t f */
        if(fabs(f)<1e-9f){if(e<-1 || e>1)return -1;continue;}
        t0=(-1-e)/f;t1=(1-e)/f;
        if(t0>t1){tmp=t0;t0=t1;t1=tmp;}
        if(t0>lo)lo=t0;
        if(t1<hi)hi=t1;
        if(lo>hi)return -1;
    }
    return lo;
}
static unsigned long focus_u32(const byte *p){return (unsigned long)p[0]|((unsigned long)p[1]<<8)|((unsigned long)p[2]<<16)|((unsigned long)p[3]<<24);}
static long focus_room(void){
    const char *p=sv.worldmodel?sv.worldmodel->entities:NULL,*key,*end;long n=0;
    if(!p)return 0;
    key=strstr(p,"\"_aw_cell_int\"");end=strchr(p,'}');
    if(!key || !end || key>end)return 0;
    key+=14;while(*key==' ' || *key=='\t')key++;
    if(*key!='"')return 0;
    for(key++;*key>='0' && *key<='9' && n<100000;key++)n=n*10+(*key-'0');
    return *key=='"'?n:0;
}
/* Outdoors (an open-world or CHIM frame map, AW_SourceToWorld): the rows of the exterior cell the player stands in
 * and its eight neighbours (the activation distance is far below a cell), read again when the player's cell
 * changes. The key is tools/prepare_focus.py exterior_key. */
#define FOCUS_CELL 8192.0f
#define FOCUS_GRID_BIAS 2048
static int focus_outdoor,focus_gx,focus_gy;
static unsigned long focus_exterior_key(int gx,int gy){
    return 0x80000000ul|((unsigned long)((gx+FOCUS_GRID_BIAS)&0xFFF)<<12)|(unsigned long)((gy+FOCUS_GRID_BIAS)&0xFFF);
}
/* One focus.awf row (game units) onto the table, when it is one this engine shows (also the area tables' rows,
 * AREA-TABLES-59: the same 96 bytes). */
static void focus_add_row(const byte *row){
    focus_row_t *r;unsigned long bits;int j;
    if(focus_count>=FOCUS_ROWS)return;
    /* 'C' a container (slice 3); 'N' a named board (SIGNPOST-NAMES-MISSING-65, its box in the id field) */
    if(row[0]!='I' && row[0]!='A' && row[0]!='D' && row[0]!='C' && row[0]!='N')return;
    r=&focus_rows[focus_count];
    r->kind=(char)row[0];r->owned=row[1]?1:0;r->edict=0;r->reference=(unsigned)focus_u32(row+4);r->picked=r->hidden=0;
    r->detect=0;
    /* STEAL-PROMPT-58: the builder's action code (prepare_focus.py); an older file has 0: an item is taken */
    r->action=(char)(row[2]?row[2]:row[0]=='I'?FOCUS_ACT_TAKE|(row[1]?FOCUS_ACT_OWNED:0):0);
    /* CONTAINER-WINDOW-59: a container's action 1 opens it (0: organic, harvested; an older file: none) */
    r->lock=(unsigned char)(row[0]=='C' && row[3]<=100?row[3]:0);
    for(j=0;j<3;j++)r->at[j]=(float)(int32_t)focus_u32(row+8+4*j);
    bits=focus_u32(row+20);memcpy(&r->weight,&bits,4);r->value=(int)(int32_t)focus_u32(row+24);
    memcpy(r->name,row+28,FOCUS_NAME_FIELD);r->name[FOCUS_NAME_FIELD-1]=0;
    /* INFO-BOX-TEXT-CUT-62: a door's name that filled the whole name field goes on in its id field (tools/prepare_focus.py
     * name_tail); an older file has nothing there and the name stays as it was written */
    if(row[0]=='D' && strlen(r->name)==FOCUS_NAME_FIELD-1 && row[FOCUS_ROW]){
        memcpy(r->name+FOCUS_NAME_FIELD-1,row+FOCUS_ROW,FOCUS_ID-1);r->name[FOCUS_NAME_LONG]=0;
    }
    for(j=0;r->name[j];j++)if((unsigned char)r->name[j]<32)r->name[j]=' ';
    /* ITEM-NAMELESS-NOT-TAKEN-69: an item is kept without a name (tools/prepare_focus.py objects_of, OpenMW 0.51
     * Light::hasToolTip is the carry flag): its title is empty and its action line "E: Take"; everything else needs one */
    if((!r->name[0] && r->kind!='I') || !(r->weight>=0 && r->weight<1000000))return;
    if(r->kind=='N' && (r->value=focus_board_add(row+FOCUS_ROW))<0)return;   /* the board's box (game units) */
    /* OUTDOOR-CONTAINER-AIM-66: a container's id field holds its box when the builder measured one (a record id, which
     * a room's container keeps, is no unit quaternion: no box) */
    r->box=(short)(r->kind=='C'?focus_board_add(row+FOCUS_ROW):-1);
    focus_count++;
}
/* Append one key's rows (game units) to the table; 0 on a bad file. With WANT set nothing is appended: the record
 * id of item row WANT goes to ID (AWF2 only; ID stays empty when the row is not there). */
static int focus_read_key_id(FILE *f,long base,unsigned long rooms,unsigned long key,unsigned want,char *id){
    byte head[12],row[FOCUS_ROW2];int lo,hi,mid,i,j;unsigned long number,first=0,rows=0;
    for(lo=0,hi=(int)rooms-1;lo<=hi;){
        mid=(lo+hi)/2;
        if(fseek(f,base+8+mid*12L,SEEK_SET) || fread(head,1,12,f)!=12)return 0;
        number=focus_u32(head);
        if(number==key){first=focus_u32(head+4);rows=focus_u32(head+8);break;}
        if(number<key)lo=mid+1;else hi=mid-1;
    }
    if(!rows)return 1;
    if(rows>FOCUS_ROWS || fseek(f,base+8+(long)rooms*12+(long)first*focus_stride,SEEK_SET))return 0;
    for(i=0;i<(int)rows && (want || focus_count<FOCUS_ROWS);i++){
        if(focus_stride<FOCUS_ROW2)memset(row,0,sizeof(row));   /* AWF1: no id field, never a stale name tail */
        if(fread(row,1,focus_stride,f)!=(size_t)focus_stride)break;
        if(want){
            if(row[0]!='I' || focus_u32(row+4)!=want || focus_stride!=FOCUS_ROW2)continue;
            memcpy(id,row+FOCUS_ROW,FOCUS_ID);id[FOCUS_ID]=0;
            for(j=0;id[j];j++)if((unsigned char)id[j]<32 || (unsigned char)id[j]>126)id[0]=0;
            return 1;
        }
        focus_add_row(row);
    }
    return 1;
}
static int focus_read_key(FILE *f,long base,unsigned long rooms,unsigned long key){
    return focus_read_key_id(f,base,rooms,key,0,NULL);
}
/* Open focus.awf at its index: the file, its base and room count; NULL on a file this engine does not read. */
/* AWF3 (CELL-CHANGES-59 slice 2): the AWF2 rows, then the owner list (placed_owner); its length for the owner list */
static int focus_owners;static long focus_length;
/* TRADEHOUSE-LONG-FRAME-59: a lookup (a binary search: a seek and a few bytes per step) reads through a small buffer.
 * The game's files read through 16 KiB (common.c), so every step of a search refilled 16 KiB from the game disk: one
 * container's contents and owner took about 3 s on FS-UAE (measured in the tradehouse, 3 November 2026). */
#define FOCUS_LOOKUP_BUFFER 256
static FILE *focus_open_buffered(long *base,unsigned long *rooms,int lookup);
static FILE *focus_open(long *base,unsigned long *rooms){return focus_open_buffered(base,rooms,0);}
static FILE *focus_open_buffered(long *base,unsigned long *rooms,int lookup){
    FILE *f=NULL;byte head[8];int length;
    com_fopen_buffer=lookup?FOCUS_LOOKUP_BUFFER:0;
    length=COM_FOpenFile("focus.awf",&f);
    com_fopen_buffer=0;
    if(!f)return NULL;
    *base=ftell(f);
    if(length<8 || fread(head,1,8,f)!=8 ||
       (memcmp(head,"AWF1",4) && memcmp(head,"AWF2",4) && memcmp(head,"AWF3",4))){fclose(f);return NULL;}
    focus_stride=head[3]=='2' || head[3]=='3'?FOCUS_ROW2:FOCUS_ROW;
    focus_owners=head[3]=='3';focus_length=length;
    *rooms=focus_u32(head+4);
    if(*rooms>65535 || 8+*rooms*12>(unsigned long)length){fclose(f);return NULL;}
    return f;
}
/* AREA-TABLES-59: the per-area lookup tables (id1/areas.awa, tools/prepare_area_tables.py). One pack with its index
 * of keys at its head, held in memory (12 bytes an area); an area costs one seek and one read when its room or exterior
 * cell is loaded (focus_load: the room, or outdoors the player's cell and its eight neighbours) and is freed when the
 * place changes. Every lookup during play (a container's contents, lock and trap, an owner, a placed item's record, an
 * item's catalogue row and its strip picture) reads the loaded areas first; a miss searches the island-wide file as
 * before and counts as a fallback (aw_placed areas; zero in the proof sessions). */
#define AREA_MAX 9
#define AREA_HEAD 16
#define AREA_OWNER 32
typedef struct {
    unsigned long key;byte *blob;long bytes;
    int rows,owners,owned,conts,contents,items;
    const byte *row,*owner,*own,*cont,*content,*itemoff,*pic;
    const byte *lev;      /* CONTAINER-LEVELLED-CONTENTS-60: the levelled lists (CHIM actor table list layout), or NULL */
    const byte *pool;int pool_ids;   /* and the ids their entries name (u8 length, the id) */
    const byte *links;int link_rows;  /* TAKEN-LIGHT-FLAME-61: the effect links (AREA_LINK rows), or NULL */
    const byte *stats;long stats_bytes;   /* ACTOR-STATS-ALL-61: the AWS1 section (aw_stats.h), or NULL */
    long logical;         /* the record's bytes before the stats section (the levelled section's trailer ends there) */
} area_t;
/* TAKEN-LIGHT-FLAME-61: an area's effect links (tools/effect_links.py), the record's last section, named by its last
 * 8 bytes (u32 its offset, "AWE1"): "AWE1" u16 rows u16 0, rows x 12 bytes { u8 kind, u8 0, u16 aux, u32 key, u32
 * reference } ascending (kind, key, aux). Kinds: 'P' a CHIM exterior placement id (key) of the reference, 'F' a frame
 * map's aw_flame row (key the map name's hash, aux the row's order), 'L' a row of world/lamps.awl (key). */
#define AREA_LINK 12
/* slots 0..AREA_MAX-1: the place's areas; the last AREA_NARROW: the cache (KEEP WHAT YOU CAN AFFORD): the areas the
 * player left lately and those narrow-loaded for one answer outside the place (a carried item from elsewhere, a
 * container a script names). Coming back to a cached area reads nothing; the least recently used one goes when the
 * slots or AREA_CACHE_BYTES are used up (at 32 MB Fast a fixed size; above it the budget grows with the free memory). */
#define AREA_NARROW 16
#define AREA_CACHE_BYTES (256*1024L)
#define AREA_SLOTS (AREA_MAX+AREA_NARROW)
#define AREA_DIR_BLOCK 256
static area_t areas[AREA_SLOTS];static int area_count;static unsigned long area_narrow_used[AREA_NARROW],area_clock;
static byte *area_index,*area_item_dir;static unsigned long area_keys,area_dir_items,area_dir_conts,area_cont_at;
static byte *area_cont_heads;static unsigned long area_cont_blocks;
static FILE *area_file;static long area_base,area_length;
static int area_tried;
/* ACTOR-STATS-ALL-61: the shared stats record (the race and class rows, the skill table, the exteriors' levelled
 * creatures; a few KB), read once with the pack's index and kept */
static area_t stats_shared;
static int area_read(unsigned long key,area_t *a);
static unsigned long area_loads,area_load_bytes,area_hits,area_narrow_loads;static double area_load_seconds,area_last_seconds;
static double area_narrow_seconds;   /* the narrow loads' time (area_narrow), apart from the place loads' */
static unsigned long area_last_bytes;static int area_last_count;
static int area_ready(void){
    byte head[24];int length;unsigned long item_at;
    if(area_tried)return area_index!=NULL;
    area_tried=1;
    length=COM_FOpenFile("areas.awa",&area_file);
    if(!area_file)return 0;
    area_base=ftell(area_file);area_length=length;
    if(length<24 || fread(head,1,24,area_file)!=24 || memcmp(head,"AWA1",4) || (area_keys=focus_u32(head+4))>65535 ||
       (area_dir_items=focus_u32(head+12))>65535 || (area_dir_conts=focus_u32(head+20))>1048576 ||
       24+area_keys*12>(unsigned long)length)goto bad;
    item_at=focus_u32(head+8);area_cont_at=focus_u32(head+16);
    area_cont_blocks=(area_dir_conts+AREA_DIR_BLOCK-1)/AREA_DIR_BLOCK;
    if(item_at+area_dir_items*8>(unsigned long)length ||
       area_cont_at+area_dir_conts*8+area_cont_blocks*4>(unsigned long)length)goto bad;
    /* in memory: the area index (12 bytes an area), the item directory (8 bytes an item), the container directory's
     * block heads (4 bytes every 256 containers) */
    if(!(area_index=(byte *)AW_TryMalloc((int)(area_keys*12+1))) ||
       !(area_item_dir=(byte *)AW_TryMalloc((int)(area_dir_items*8+1))) ||
       !(area_cont_heads=(byte *)AW_TryMalloc((int)(area_cont_blocks*4+1))) ||
       fread(area_index,1,area_keys*12,area_file)!=area_keys*12 ||
       fseek(area_file,area_base+(long)item_at,SEEK_SET) ||
       fread(area_item_dir,1,area_dir_items*8,area_file)!=area_dir_items*8 ||
       fseek(area_file,area_base+(long)(area_cont_at+area_dir_conts*8),SEEK_SET) ||
       fread(area_cont_heads,1,area_cont_blocks*4,area_file)!=area_cont_blocks*4)goto bad;
    Con_Printf("Area tables: %lu areas; in memory the index %lu bytes, the item directory %lu bytes, the container "
               "directory's heads %lu bytes\n",area_keys,area_keys*12,area_dir_items*8,area_cont_blocks*4);
    if(area_read(AWS_SHARED_KEY,&stats_shared) && stats_shared.stats)
        Con_Printf("Area tables: the shared stats record, %ld bytes kept\n",stats_shared.bytes);
    return 1;
 bad:
    if(area_index){free(area_index);area_index=NULL;}
    if(area_item_dir){free(area_item_dir);area_item_dir=NULL;}
    if(area_cont_heads){free(area_cont_heads);area_cont_heads=NULL;}
    fclose(area_file);area_file=NULL;
    Con_Printf("Area tables: areas.awa is not a pack this engine reads; lookups search the game files.\n");
    return 0;
}
static void area_free(area_t *a){if(a->blob)free(a->blob);memset(a,0,sizeof(*a));}
/* the record of KEY read and its sections checked; 0 when the pack has none or it does not read */
static int area_read_at(unsigned long n,area_t *a);
static int area_read(unsigned long key,area_t *a){
    int lo=0,hi=(int)area_keys-1,mid;
    memset(a,0,sizeof(*a));
    if(!area_index)return 0;
    while(lo<=hi){
        mid=(lo+hi)/2;
        if(focus_u32(area_index+mid*12)==key)return area_read_at((unsigned long)mid,a);
        if(focus_u32(area_index+mid*12)<key)lo=mid+1;else hi=mid-1;
    }
    return 0;
}
/* the BYTES of a record at the file's place into memory of its own; *BYTES the true ones of a packed record (one whole packed
 * file, aw_blockfile.h: "SFB1" where a plain record says "AWB1"), NULL when they do not read */
static byte *area_blob(unsigned long *bytes){
    byte head[4],*blob;long at=ftell(area_file),whole=0;int good;
    if(at<0 || fread(head,1,4,area_file)!=4)return NULL;
    if(aw_packed_whole && AW_MODELPACK_IS(head)){
        whole=aw_packed_whole->open(area_file,at,(long)*bytes);
        if(!whole){Con_Printf("Area tables: a packed record does not read: %s\n",aw_packed_whole->why());return NULL;}
        *bytes=(unsigned long)whole;
    }
    /* no room: the cached tables of areas left go first (AW_AreaCacheTrim), then once more */
    if(!(blob=(byte *)AW_TryMalloc((int)*bytes)) &&
       (AW_AreaCacheTrim((long)*bytes)<=0 || !(blob=(byte *)AW_TryMalloc((int)*bytes)))){if(whole)aw_packed_whole->close();return NULL;}
    if(whole){good=aw_packed_whole->read(0,blob,whole);aw_packed_whole->close();}
    else{memcpy(blob,head,4);good=fread(blob+4,1,*bytes-4,area_file)==*bytes-4;}
    if(good)return blob;
    if(whole)Con_Printf("Area tables: a packed record does not read: %s\n",aw_packed_whole->why());
    free(blob);return NULL;
}
/* area N of the index read */
static int area_read_at(unsigned long n,area_t *a){
    unsigned long key,offset,bytes;const byte *b;long need;
    memset(a,0,sizeof(*a));
    if(n>=area_keys)return 0;
    b=area_index+n*12;key=focus_u32(b);offset=focus_u32(b+4);bytes=focus_u32(b+8);
    if(!bytes || bytes<AREA_HEAD || offset+bytes>(unsigned long)area_length || bytes>4*1024*1024)return 0;
    if(fseek(area_file,area_base+(long)offset,SEEK_SET) || !(a->blob=area_blob(&bytes)) || bytes<AREA_HEAD ||
       memcmp(a->blob,"AWB1",4)){area_free(a);return 0;}
    b=a->blob;a->key=key;a->bytes=(long)bytes;
    a->rows=b[4]|(b[5]<<8);a->owners=b[6]|(b[7]<<8);a->owned=b[8]|(b[9]<<8);a->conts=b[10]|(b[11]<<8);
    a->contents=b[12]|(b[13]<<8);a->items=b[14]|(b[15]<<8);
    need=AREA_HEAD+(long)a->rows*FOCUS_ROW2+(long)a->owners*AREA_OWNER+(long)a->owned*8+(long)a->conts*12+
         (long)a->contents*8+(long)a->items*4;
    if(need+(long)a->items*8>a->bytes || a->rows>FOCUS_ROWS){area_free(a);return 0;}
    a->row=b+AREA_HEAD;a->owner=a->row+a->rows*FOCUS_ROW2;a->own=a->owner+a->owners*AREA_OWNER;
    a->cont=a->own+a->owned*8;a->content=a->cont+a->conts*12;a->itemoff=a->content+a->contents*8;
    /* the pictures' table follows the last item record */
    {long end=need;int i;
     for(i=0;i<a->items;i++){unsigned long o=focus_u32(a->itemoff+i*4);if(o<(unsigned long)need || o+96+6>(unsigned long)a->bytes){area_free(a);return 0;}}
     if(a->items){const byte *p=a->blob+focus_u32(a->itemoff+(a->items-1)*4)+96;int s;
        for(s=0;s<6;s++){p+=1+*p;if(p>a->blob+a->bytes){area_free(a);return 0;}}
        end=p-a->blob;}
     if(end+(long)a->items*8>a->bytes){area_free(a);return 0;}
     a->pic=a->blob+end;
     {long len=a->bytes;
     /* TAKEN-LIGHT-FLAME-61: the effect links last (written at image assembly, after the area stage); the sections
      * before them end at their offset */
     if(len>=end+(long)a->items*8+16 && !memcmp(b+len-4,"AWE1",4)){
        unsigned long o=focus_u32(b+len-8),links;
        if(o>=(unsigned long)(end+(long)a->items*8) && o+8<=(unsigned long)(len-8) && !memcmp(b+o,"AWE1",4) &&
           o+8+(links=(unsigned long)(b[o+4]|(b[o+5]<<8)))*AREA_LINK==(unsigned long)(len-8)){
            a->links=b+o+8;a->link_rows=(int)links;len=(long)o;
        }
     }
     /* ACTOR-STATS-ALL-61: the stat entries of the actors placed here next, named by the remaining record's last 8
      * bytes (u32 their offset, "AWS1"; tools/actor_stats.py); the sections before it end at that offset */
      if(len>=end+(long)a->items*8+8+AWS_SLIM_HEAD && !memcmp(b+len-4,"AWS1",4)){
         unsigned long o=focus_u32(b+len-8);
         if(o>=(unsigned long)(end+(long)a->items*8) && o+AWS_SLIM_HEAD<=(unsigned long)(len-8) &&
            (!memcmp(b+o,"AWS1",4) || !memcmp(b+o,"AWS2",4))){
             a->stats=b+o;a->stats_bytes=(long)(len-8-(long)o);len=(long)o;
         }
      }
      a->logical=len;}
     /* CONTAINER-LEVELLED-CONTENTS-60: the levelled lists after the pictures, named by the record's last 8 bytes
      * (u32 their offset, "AWL1"; tools/prepare_area_tables.py); a record without them has none */
     if(a->logical>=end+(long)a->items*8+16 && !memcmp(b+a->logical-4,"AWL1",4)){
        unsigned long o=focus_u32(b+a->logical-8),stop=(unsigned long)(a->logical-8),lists,lb,total=0;
        const byte *s=b+o+4;
        if(o>=(unsigned long)(end+(long)a->items*8) && o+8<=stop && !memcmp(b+o,"AWL1",4)){
            /* the lists' bytes: the heads, then the entries up to the last head's (tools/prepare_area_tables.py
             * levelled_block), then the id pool "AWN1" u16 ids, ids x {u8 length, id} */
            lists=(unsigned long)s[0]<<24|(unsigned long)s[1]<<16|(unsigned long)s[2]<<8|s[3];
            if(lists && lists<0x8000 && o+8+lists*8<=stop){
                const byte *h=s+4+(lists-1)*8;
                total=((unsigned long)h[0]<<24|(unsigned long)h[1]<<16|(unsigned long)h[2]<<8|h[3])+(unsigned long)(h[4]<<8|h[5]);
            }
            lb=4+lists*8+total*4;
            if(lists && total<0x100000 && o+4+lb+6<=stop && !memcmp(s+lb,"AWN1",4) && aw_levelled_valid &&
               aw_levelled_valid(s,lb,0x8000u)){
                const byte *p=s+lb+6;int k,ids=s[lb+4]|(s[lb+5]<<8);
                for(k=0;k<ids && p<b+stop;k++)p+=1+*p;
                if(k==ids && p<=b+stop){a->lev=s;a->pool=s+lb+6;a->pool_ids=ids;}
            }
        }
     }}
    return 1;
}
/* a cache slot for an area of NEED bytes: the least recently used ones freed until the cache's bytes allow it */
static int area_cache_slot(long need){
    int i,slot;long bytes;
    for(;;){
        for(bytes=0,i=AREA_MAX;i<AREA_SLOTS;i++)bytes+=areas[i].blob?areas[i].bytes:0;
        for(slot=-1,i=AREA_MAX;i<AREA_SLOTS;i++){
            if(!areas[i].blob){if(slot<0 || areas[slot].blob)slot=i;continue;}
            if(slot<0 || (areas[slot].blob && area_narrow_used[i-AREA_MAX]<area_narrow_used[slot-AREA_MAX]))slot=i;
        }
        if(!areas[slot].blob && bytes+need<=AREA_CACHE_BYTES)return slot;
        /* evict the least recently used one */
        for(slot=-1,i=AREA_MAX;i<AREA_SLOTS;i++)
            if(areas[i].blob && (slot<0 || area_narrow_used[i-AREA_MAX]<area_narrow_used[slot-AREA_MAX]))slot=i;
        if(slot<0)return -1;          /* nothing cached and still too big: not kept */
        area_free(&areas[slot]);
    }
}
static unsigned long area_kept,area_reused;
/* KEEP WHAT YOU CAN AFFORD / A GRADIENT: the memory policy's call when it needs room: cached area tables (the
 * "tables" tier: areas left or narrow-loaded, never the place's own) freed, least recently used first, until WANTED
 * bytes are free or none is left; the bytes freed. The world change list is never touched. */
long AW_AreaCacheTrim(long wanted){
    long freed=0;int i,slot;
    while(freed<wanted){
        for(slot=-1,i=AREA_MAX;i<AREA_SLOTS;i++)
            if(areas[i].blob && (slot<0 || area_narrow_used[i-AREA_MAX]<area_narrow_used[slot-AREA_MAX]))slot=i;
        if(slot<0)break;
        freed+=areas[slot].bytes;area_free(&areas[slot]);
    }
    return freed;
}
/* AREA-CHANGE-MEMORY-64 (the area memory rule: what is kept across an area change is a purgeable cache): the cached
 * tables of areas left are given back whole before a large block is sized from the free Fast RAM (aw_fastrelease.c,
 * a room's growth); they are read again from disk when an area needs them. The place's own areas and the world change
 * list are never touched. */
static unsigned long area_cache_release(void){
    long freed=AW_AreaCacheTrim(LONG_MAX);
    if(freed>0)Con_Printf("Cached area tables given back: %ld KiB\n",freed/1024);
    return freed>0?(unsigned long)freed:0UL;
}
/* an area the player left: into the cache (KEEP WHAT YOU CAN AFFORD), else freed */
static void area_keep(area_t *a){
    int slot=a->bytes<=AREA_CACHE_BYTES?area_cache_slot(a->bytes):-1;
    if(slot<0){area_free(a);return;}
    areas[slot]=*a;memset(a,0,sizeof(*a));area_narrow_used[slot-AREA_MAX]=++area_clock;area_kept++;
}
/* the areas of KEYS loaded (those already in memory kept, the others freed); the time and bytes read */
static void area_set(const unsigned long *keys,int n){
    area_t next[AREA_MAX];int i,j,count=0;double t0=Sys_FloatTime();unsigned long bytes=0;
    if(n>AREA_MAX)n=AREA_MAX;
    for(i=0;i<n;i++){
        /* already in memory (a place area, or one narrow-loaded): kept, not read again */
        for(j=0;j<AREA_SLOTS;j++)if(areas[j].blob && areas[j].key==keys[i])break;
        if(j<AREA_SLOTS){next[count++]=areas[j];memset(&areas[j],0,sizeof(area_t));if(j>=AREA_MAX)area_reused++;continue;}
        if(area_read(keys[i],&next[count])){bytes+=(unsigned long)next[count].bytes;count++;area_loads++;}
    }
    /* the areas left: into the cache, not freed (area_keep) */
    for(j=0;j<AREA_MAX;j++)if(areas[j].blob)area_keep(&areas[j]);
    memcpy(areas,next,(size_t)count*sizeof(area_t));area_count=count;
    area_last_seconds=Sys_FloatTime()-t0;area_load_seconds+=area_last_seconds;area_last_bytes=bytes;area_load_bytes+=bytes;
    area_last_count=count;
}
static const area_t *area_of_key(unsigned long key){
    int i;for(i=0;i<area_count;i++)if(areas[i].key==key)return &areas[i];
    return NULL;
}
/* NARROW-LOAD: area N of the index into a narrow slot (the least recently used one replaced); the slot, NULL on a
 * failed read. A place area or a narrow one already in memory is used as it is. */
static const area_t *area_narrow(unsigned long n){
    int i,slot=AREA_MAX;unsigned long key;
    if(!area_index || n>=area_keys)return NULL;
    key=focus_u32(area_index+n*12);
    for(i=0;i<AREA_SLOTS;i++)if(areas[i].blob && areas[i].key==key){
        if(i>=AREA_MAX)area_narrow_used[i-AREA_MAX]=++area_clock;
        return &areas[i];
    }
    {area_t got;int ok;double t0=Sys_FloatTime();
     ok=area_read_at(n,&got);area_narrow_seconds+=Sys_FloatTime()-t0;   /* BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75 */
     if(!ok)return NULL;
     if((slot=area_cache_slot(got.bytes))<0){area_free(&got);return NULL;}
     areas[slot]=got;}
    area_narrow_used[slot-AREA_MAX]=++area_clock;area_narrow_loads++;area_load_bytes+=(unsigned long)areas[slot].bytes;
    return &areas[slot];
}
/* CHIM-CROSSING-SLUGGISH-43: the read-ahead's switch (aw_placed areas ahead 0|1: 1 by default, not saved) and what it
 * did: areas read ahead and their bytes, placed cells, pictures, the slowest frame of it, carried passes a crossing
 * left out (focus_load) */
int aw_area_ahead=1;
static unsigned long ahead_areas,ahead_bytes,ahead_placed,ahead_pictures,carried_skipped;static double ahead_worst;
/* the index position of area KEY (the index in memory: no read), -1 none */
static long area_index_of(unsigned long key){
    int lo=0,hi=(int)area_keys-1,mid;
    if(!area_index)return -1;
    while(lo<=hi){
        mid=(lo+hi)/2;
        if(focus_u32(area_index+mid*12)==key)return mid;
        if(focus_u32(area_index+mid*12)<key)lo=mid+1;else hi=mid-1;
    }
    return -1;
}
/* area KEY read ahead into the cache of areas (as an area left: the least recently used ones go first, at most
 * AREA_CACHE_BYTES), so the crossing that joins it takes it without a read; 1 read */
static int area_ahead_read(unsigned long key){
    long n=area_index_of(key);int slot;area_t got;
    if(n<0 || !area_read_at((unsigned long)n,&got))return 0;
    if(got.bytes>AREA_CACHE_BYTES || (slot=area_cache_slot(got.bytes))<0){area_free(&got);return 0;}
    areas[slot]=got;area_narrow_used[slot-AREA_MAX]=++area_clock;
    ahead_areas++;ahead_bytes+=(unsigned long)got.bytes;
    return 1;
}
static unsigned long area_name_hash(const char *s){
    unsigned long h=2166136261ul;
    for(;*s;s++){unsigned c=(unsigned char)*s;if(c>='A' && c<='Z')c+=32;h=((h^c)*16777619ul)&0xFFFFFFFFul;}
    return h?h:1;
}
/* TAKEN-LIGHT-FLAME-61: the CHIM exterior placements of REFERENCE in the loaded areas' effect links (every cut piece;
 * the place's areas and the cache) out of the world (HIDE 1) or back (0); their count. A take or a Disable outdoors
 * hides them. CHIM-GONE-LIST-64-CAP-68: each piece as its row names it, no array between (16 pieces at most before) */
/* EXPANSION-STORE-DISABLE-NOT-HIDDEN-68 (REF-IDENTITY-MERGED-MASTER-66, as chim_room.c RoomRefIs): a 'P' row names its
 * reference by the stable id (master index x 2^20 + number, tools/effect_links.py placement_ref); a script names an
 * expansion's reference by the merged master's number (master index x 2^22 + number: its instance's BIND row), a take
 * by the stable id. The base game's numbers are both forms. The stable id of REFERENCE, and its merged number. */
static unsigned ref_stable(unsigned r){return r>=(1u<<22) && r<(3u<<22)?((r>>22)<<20)|(r&0x3FFFFFu):r;}
static unsigned ref_merged(unsigned r){return r>=(1u<<20) && r<(3u<<20)?((r>>20)<<22)|(r&0xFFFFFu):r;}
/* OUTDOOR-ITEM-CHIM-COPY-STAYS-69: a 'P' row whose aux bit 0 is set names a piece of an item the placed item list draws
 * (tools/effect_links.py PLACE_LISTED): that piece is gone for good, so an Enable (HIDE 0) leaves it gone too; the item
 * is drawn once, by its placed model */
#define AREA_LINK_LISTED 1
int AW_AreaEffectHide(unsigned reference,int hide){
    int i,k,n=0;unsigned stable=ref_stable(reference);
    for(i=0;reference && i<AREA_SLOTS;i++){
        const area_t *a=&areas[i];
        if(!a->blob || !a->links)continue;
        for(k=0;k<a->link_rows;k++){
            const byte *r=a->links+k*AREA_LINK;
            if(r[0]=='P' && ref_stable((unsigned)focus_u32(r+8))==stable){
                if(!hide && (r[2]&AREA_LINK_LISTED))continue;
                ChimChunks_GonePid((unsigned)focus_u32(r+4),hide);n++;
            }
        }
    }
    return n;
}
/* After the place's areas are read: their effect links applied once (a few rows an area; 'P' one look at the world
 * change list each): the gone placements out of the CHIM world, the frame map's flames and the lamp rows named. */
/* TAKEN-LIGHT-OUTDOOR-EFFECTS-UNLINKED-61: the 'F' links name the frame map FILE the flames are in (its stem, as
 * tools/effect_links.py hashes it: "vivec_city-chim"), and that file is the world model; the server's name is the
 * town's ("vivec_city", aw_region.c loads its CHIM frame map), so hashing sv.name matched no link in any town and
 * every outdoor carriable light kept its flame when taken. "maps/NAME.chim" -> the hash of NAME. */
unsigned long AW_AreaMapHash(const char *path){
    char stem[MAX_QPATH];const char *s,*slash;int n;
    if(!path || !path[0])return 0;
    for(slash=s=path;*s;s++)if(*s=='/' || *s=='\\')slash=s+1;
    for(n=0;slash[n] && slash[n]!='.' && n<(int)sizeof(stem)-1;n++)stem[n]=slash[n];
    stem[n]=0;
    return n?area_name_hash(stem):0;
}
void AW_AreaEffectsApply(void){
    int i,k;unsigned long map=sv.worldmodel && sv.worldmodel->name[0]?AW_AreaMapHash(sv.worldmodel->name):
                              sv.name[0]?area_name_hash(sv.name):0;
    for(i=0;i<area_count;i++){
        const area_t *a=&areas[i];
        if(!a->blob || !a->links)continue;
        for(k=0;k<a->link_rows;k++){
            const byte *r=a->links+k*AREA_LINK;unsigned key=(unsigned)focus_u32(r+4),ref=(unsigned)focus_u32(r+8);
            /* the world change list holds a script's Disable under the merged number, a take under the stable id;
             * OUTDOOR-ITEM-CHIM-COPY-STAYS-69: a piece of an item the placed list draws is gone whenever its area is
             * applied (the placed model is the item's one copy) */
            if(r[0]=='P'){if((r[2]&AREA_LINK_LISTED) || AW_ObjectDisabled(ref) ||
                              (ref_merged(ref)!=ref && AW_ObjectDisabled(ref_merged(ref))))
                              ChimChunks_GonePid(key,1);}
            else if(r[0]=='F'){if(key==map)AW_StaticFlameLink(sv.worldmodel,r[2]|(r[3]<<8),ref);}
            else if(r[0]=='L')AW_LampLink(key,ref);
        }
    }
}
/* ACTOR-STATS-ALL-61: the stat block of a placed REFERENCE from the loaded areas: its actor row (the rows are in
 * ascending reference) names its entry, decoded with no search of the section; an actor not placed in them (a script
 * or a conversation naming someone, a levelled pick) by its id HASH in the sections (the place first, then the
 * cache). 1 found; 0: not in the loaded areas (the caller keeps the actor table's row, counted). */
static unsigned long stats_direct,stats_hashed,stats_missed;
static double stats_fill_seconds,stats_drain_worst;static int stats_fill_made,stats_fill_blocks;
/* the outdoor queue (rule of thumb 7): the placed actors of the cells just loaded, made a few a frame */
#define STATS_QUEUE 512
#define STATS_PER_FRAME 4
static struct {unsigned long key;unsigned short row;} stats_queue[STATS_QUEUE];
static int stats_q_n,stats_q_at,stats_q_frame=-1;static double stats_q_time;
static const area_t *area_of_key(unsigned long key);
/* the host's maker (aw_mwhost.c: decodes the entry, makes the live record; NULL in a build without the actor record):
 * 1 made or there already, 0 not, -1 the area stats are off or the actor record is not open */
int (*aw_area_actor_make)(unsigned reference,int actb_row,const unsigned char *section,long bytes,long offset,
                          const unsigned char *shared,long shared_bytes);
/* an actor row's entry offset and actor table row (tools/actor_stats.py mark_row; aw_stats.h AW_StatRowOffset) */
static long row_entry(const byte *r){return r[0]=='A' && r[92]=='S' && !r[93]?(long)(r[94]<<8|r[95]):0;}
static long row_actb(const byte *r){return r[0]=='A' && r[88]=='R' && !r[89]?(long)(r[90]<<8|r[91]):-1;}
/* the live record of actor row J of area A from its block; 1 made (or there already) */
static int stats_fill_row(const area_t *a,int j){
    const byte *r=a->row+j*FOCUS_ROW2;long o=row_entry(r),ab=row_actb(r);
    return o && ab>=0 && aw_area_actor_make && aw_area_actor_make((unsigned)focus_u32(r+4),(int)ab,a->stats,a->stats_bytes,o,
                                                                   stats_shared.stats,stats_shared.stats_bytes)>0;
}
/* STATS_PER_FRAME queued actors made, once a frame; the worst frame's time kept */
static void stats_drain(void){
    double t0;int done=0;
    /* once per server frame (sv.time moves each frame) */
    if(stats_q_at>=stats_q_n || (stats_q_frame>=0 && stats_q_time==sv.time))return;
    stats_q_frame=1;stats_q_time=sv.time;t0=Sys_FloatTime();
    while(stats_q_at<stats_q_n && done<STATS_PER_FRAME){
        const area_t *a=area_of_key(stats_queue[stats_q_at].key);
        if(a && a->stats){stats_fill_made+=stats_fill_row(a,stats_queue[stats_q_at].row);done++;}
        stats_q_at++;
    }
    if(Sys_FloatTime()-t0>stats_drain_worst)stats_drain_worst=Sys_FloatTime()-t0;
}
/* the last area load's actor records: made, placed actors with a block, the milliseconds of the load step (a room:
 * all; outdoors: the queue) and of the worst staggered frame (dbg mwscript stats) */
void AW_AreaActorFill(int *made,int *blocks,float *ms){*made=stats_fill_made;*blocks=stats_fill_blocks;*ms=(float)(stats_fill_seconds*1000.0);}
float AW_AreaActorFillWorstFrame(void){return (float)(stats_drain_worst*1000.0);}
/* the decoder (aw_stats.c), set by the host with the actor record (aw_mwhost.c): this file links without it */
int (*aw_area_stat_decode_at)(const unsigned char *s,long bytes,long o,const unsigned char *sh,long shb,aw_stat_block_t *out);
int (*aw_area_stat_decode)(const unsigned char *s,long bytes,uint32_t hash,const unsigned char *sh,long shb,aw_stat_block_t *out);
#define AW_StatDecodeAt(s,n,o,sh,shb,b) (aw_area_stat_decode_at && aw_area_stat_decode_at(s,n,o,sh,shb,b))
#define AW_StatDecode(s,n,h,sh,shb,b) (aw_area_stat_decode && aw_area_stat_decode(s,n,h,sh,shb,b))
#define AW_StatRowOffset(r) row_entry(r)
static long row_entry(const byte *r);
int AW_AreaActorStats(unsigned reference,unsigned long hash,aw_stat_block_t *out){
    int i;const unsigned char *sh=stats_shared.stats;long shb=stats_shared.stats_bytes;
    for(i=0;reference && i<AREA_SLOTS;i++){
        const area_t *a=&areas[i];int lo=0,hi;
        if(!a->blob || !a->stats)continue;
        hi=a->rows-1;
        while(lo<=hi){
            int mid=(lo+hi)/2;const byte *r=a->row+mid*FOCUS_ROW2;unsigned ref=(unsigned)focus_u32(r+4);
            if(ref==reference){
                long o=AW_StatRowOffset(r);
                if(o && AW_StatDecodeAt(a->stats,a->stats_bytes,o,sh,shb,out)){out->id=(uint32_t)hash;stats_direct++;return 1;}
                break;
            }
            if(ref<reference)lo=mid+1;else hi=mid-1;
        }
    }
    for(i=0;hash && i<AREA_SLOTS;i++)
        if(areas[i].blob && areas[i].stats && AW_StatDecode(areas[i].stats,areas[i].stats_bytes,(uint32_t)hash,sh,shb,out)){
            stats_hashed++;return 1;}
    /* the exteriors' levelled creatures are kept once, in the shared record */
    if(hash && sh && AW_StatDecode(sh,shb,(uint32_t)hash,NULL,0,out)){stats_hashed++;return 1;}
    stats_missed++;
    return 0;
}
void AW_AreaActorStatsCounts(unsigned long out[3]){out[0]=stats_direct;out[1]=stats_hashed;out[2]=stats_missed;}
static int area_ready(void);
const unsigned char *AW_AreaStatsShared(long *bytes){
    area_ready();
    *bytes=stats_shared.stats?stats_shared.stats_bytes:0;
    return stats_shared.stats;
}
static int area_item_find(const area_t *a,const char *id);
/* the directory's area for item ID narrow-loaded: the area, NULL when the directory has none */
static const area_t *area_item_narrow(const char *id){
    unsigned long h=area_name_hash(id);int lo=0,hi=(int)area_dir_items-1,mid;
    if(!area_item_dir)return NULL;
    while(lo<=hi){
        mid=(lo+hi)/2;
        if(focus_u32(area_item_dir+mid*8)<h)lo=mid+1;else hi=mid-1;
    }
    /* every entry of this hash (two ids may share one): the first area that has the id */
    for(;lo<(int)area_dir_items && focus_u32(area_item_dir+lo*8)==h;lo++){
        const byte *e=area_item_dir+lo*8;const area_t *a=area_narrow((unsigned long)(e[4]|(e[5]<<8)));
        if(a && area_item_find(a,id)>=0)return a;
    }
    return NULL;
}
/* the directory's area for container REFERENCE narrow-loaded (one block of the directory read: 2 KiB) */
static const area_t *area_container_narrow(unsigned reference){
    int lo=0,hi=(int)area_cont_blocks-1,mid,block=-1,n;byte rows[AREA_DIR_BLOCK*8];
    if(!area_cont_heads)return NULL;
    while(lo<=hi){
        mid=(lo+hi)/2;
        if(focus_u32(area_cont_heads+mid*4)<=reference){block=mid;lo=mid+1;}else hi=mid-1;
    }
    if(block<0)return NULL;
    n=(int)(area_dir_conts-(unsigned long)block*AREA_DIR_BLOCK);if(n>AREA_DIR_BLOCK)n=AREA_DIR_BLOCK;
    if(fseek(area_file,area_base+(long)area_cont_at+(long)block*AREA_DIR_BLOCK*8,SEEK_SET) ||
       fread(rows,1,(size_t)n*8,area_file)!=(size_t)n*8)return NULL;
    for(lo=0,hi=n-1;lo<=hi;){
        const byte *e=rows+(mid=(lo+hi)/2)*8;unsigned long r=focus_u32(e);
        if(r==reference)return area_narrow((unsigned long)(e[4]|(e[5]<<8)));
        if(r<reference)lo=mid+1;else hi=mid-1;
    }
    return NULL;
}
/* a loaded area's container REFERENCE: its area and record; NULL when no loaded area has it */
static const byte *area_container_in(const area_t *a,unsigned reference){
    int lo,hi,mid;
    for(lo=0,hi=a->conts-1;lo<=hi;){
        const byte *c=a->cont+(mid=(lo+hi)/2)*12;unsigned long r=focus_u32(c);
        if(r==reference)return c;
        if(r<reference)lo=mid+1;else hi=mid-1;
    }
    return NULL;
}
static const byte *area_container_loaded(unsigned reference,const area_t **in);
static const byte *area_container(unsigned reference,const area_t **in){
    const area_t *n;const byte *c;
    /* not in memory: the container directory's area, narrow-loaded */
    if(!(c=area_container_loaded(reference,in)) && (n=area_container_narrow(reference))!=NULL &&
       (c=area_container_in(n,reference))!=NULL)*in=n;
    return c;
}
static const byte *area_container_loaded(unsigned reference,const area_t **in){
    int i,lo,hi,mid;
    for(i=0;i<AREA_SLOTS;i++){
        const area_t *a=&areas[i];
        if(!a->blob)continue;
        for(lo=0,hi=a->conts-1;lo<=hi;){
            const byte *c=a->cont+(mid=(lo+hi)/2)*12;unsigned long r=focus_u32(c);
            if(r==reference){*in=a;return c;}
            if(r<reference)lo=mid+1;else hi=mid-1;
        }
    }
    return NULL;
}
/* the item record K of area A expanded into its items.awi row (prepare_area_tables.py compact_item) */
static int area_item_row(const area_t *a,int k,byte row[INV_ROW]){
    static const short strings[6][2]={{0,64},{64,96},{184,64},{248,64},{312,64},{376,64}};
    const byte *p;int s;
    if(k<0 || k>=a->items)return 0;
    p=a->blob+focus_u32(a->itemoff+k*4);
    memset(row,0,INV_ROW);memcpy(row+160,p,24);memcpy(row+440,p+24,72);p+=96;
    for(s=0;s<6;s++){
        int n=*p++;
        if(n>=strings[s][1] || p+n>a->blob+a->bytes)return 0;
        memcpy(row+strings[s][0],p,(size_t)n);p+=n;
    }
    return 1;
}
/* the folded record id of area A's item K into OUT (at most SIZE bytes with its NUL) */
static int area_item_id(const area_t *a,int k,char *out,int size){
    const byte *p;int n,i;
    if(k<0 || k>=a->items)return 0;
    p=a->blob+focus_u32(a->itemoff+k*4)+96;n=*p++;
    if(n<1 || n>=size)return 0;
    for(i=0;i<n;i++){int c=p[i];if(c<32 || c>126)return 0;out[i]=(char)(c>='A' && c<='Z'?c+32:c);}
    out[n]=0;return 1;
}
/* area item index of ID in area A (its records are in items.awi's order), -1 none */
static int area_item_find(const area_t *a,const char *id){
    int lo=0,hi=a->items-1,mid,cmp;char key[65];
    while(lo<=hi){
        mid=(lo+hi)/2;
        if(!area_item_id(a,mid,key,sizeof(key)))return -1;
        cmp=AW_InventoryCompare(key,id);
        if(!cmp)return mid;
        if(cmp<0)lo=mid+1;else hi=mid-1;
    }
    return -1;
}
/* the area (loaded, else the item directory's, narrow-loaded) that holds item ID's record, and its index there */
static const area_t *area_item_loaded(const char *id,int *k){
    int i;
    if(!area_index)return NULL;
    for(i=0;i<AREA_SLOTS;i++)if(areas[i].blob && (*k=area_item_find(&areas[i],id))>=0)return &areas[i];
    return NULL;
}
static const area_t *area_item_area(const char *id,int *k){
    const area_t *a;
    if(!area_index)return NULL;
    if((a=area_item_loaded(id,k))!=NULL)return a;
    if((a=area_item_narrow(id))!=NULL && (*k=area_item_find(a,id))>=0)return a;
    return NULL;
}
static int area_item(const char *id,aw_inventory_item_t *out){
    int k;byte row[INV_ROW];const area_t *a=area_item_area(id,&k);
    if(a && area_item_row(a,k,row) && inv_parse_row(row,out)){area_hits++;return 1;}
    return 0;
}
/* the strip's picture of an item ("item:<id>") from the loaded areas (aw_icons.c); 0 when none has it */
static int pic_answer(const char *id,int *w,int *h,byte *pixels,int maxw,int maxh);
int AW_AreaIcon(const char *key,int *w,int *h,byte *pixels,int maxw,int maxh){
    int k;
    if(!key || strncmp(key,"big:",4))return 0;   /* ITEM-ICONS-MISSING-62: an item's strip picture is "big:<id>" now */
    {
        /* the loaded areas, then the carried items' pictures, then the item directory's area (narrow) */
        const area_t *a=area_item_loaded(key+4,&k);unsigned long o,n;const byte *p;
        if(!a && (k=pic_answer(key+4,w,h,pixels,maxw,maxh))!=0)return k;
        if(!a && !(a=area_item_area(key+4,&k)))return 0;
        o=focus_u32(a->pic+k*8);n=focus_u32(a->pic+k*8+4);
        if(!n){area_hits++;return -1;}        /* the build has no picture of it: known, nothing to search */
        if(o+n>(unsigned long)a->bytes || n<8)return 0;
        p=a->blob+o;
        if(memcmp(p,"AWI1",4))return 0;
        *w=p[4]|(p[5]<<8);*h=p[6]|(p[7]<<8);
        if(*w<1 || *h<1 || *w>maxw || *h>maxh || n!=8+(unsigned long)(*w)*(unsigned long)(*h))return 0;
        memcpy(pixels,p+8,(size_t)(*w)*(size_t)(*h));area_hits++;
        return 1;
    }
    return 0;
}
/* The carried items' strip pictures (the strip's Inventory side): read from the icon pack while an area loads
 * (aw_icons.c's reader through aw_area_picture_read, set by AW_IconsInit), when no loaded area has them, so Tab in
 * the strip searches no file in play. PIC_CACHE entries of at most 32 x 32 (about 1 KiB each), allocated on first
 * use; an item without a picture is kept as known-none. */
#define PIC_CACHE 64
#define PIC_MAX 32
typedef struct {char id[64];short w,h;byte px[PIC_MAX*PIC_MAX];} pic_t;
static pic_t *pic_cache;static int pic_used;
int (*aw_area_picture_read)(const char *key,int *w,int *h,byte *pixels,int maxw,int maxh);
static int pic_find(const char *id){
    int i;for(i=0;i<pic_used;i++)if(!AW_InventoryCompare(pic_cache[i].id,id))return i;
    return -1;
}
/* CHIM-CROSSING-SLUGGISH-43: area A's picture of its item K into P, from memory: 1 copied (or known to have none,
 * as AW_AreaIcon answers), 0 not usable */
static int pic_copy(const area_t *a,int k,pic_t *p){
    unsigned long o=focus_u32(a->pic+k*8),n=focus_u32(a->pic+k*8+4);const byte *b;int w,h;
    if(!n){p->w=p->h=0;return 1;}
    if(o+n>(unsigned long)a->bytes || n<8)return 0;
    b=a->blob+o;
    if(memcmp(b,"AWI1",4))return 0;
    w=b[4]|(b[5]<<8);h=b[6]|(b[7]<<8);
    if(w<1 || h<1 || w>PIC_MAX || h>PIC_MAX || n!=8+(unsigned long)w*(unsigned long)h)return 0;
    memcpy(p->px,b+8,(size_t)w*(size_t)h);p->w=(short)w;p->h=(short)h;
    return 1;
}
/* a carried kind's picture that an outdoor crossing left for the read-ahead (pic_warm with DISK 0) */
static int pic_pending;
/* DISK 1: a picture no loaded area has is read now from the icon pack (a load: a new map, a room; as before).
 * CHIM-CROSSING-SLUGGISH-43: DISK 0 (an outdoor crossing): an area left lately (the cache) gives it from memory, else
 * it waits for the read-ahead (pic_pending), never a read in the crossing's frame; DISK 2 (the read-ahead): from an
 * area left lately, else read now. 1 when it read the icon pack. */
static int pic_warm(const char *id,int disk){
    char key[72];pic_t *p;int w=0,h=0,k,i;
    if(!aw_area_picture_read || strlen(id)>=sizeof(p->id) || pic_find(id)>=0)return 0;
    /* the place's own areas have it (the cache of areas left is not counted on: it may be trimmed) */
    for(i=0;i<area_count;i++)if((k=area_item_find(&areas[i],id))>=0 && focus_u32(areas[i].pic+k*8+4))return 0;
    if(!pic_cache && !(pic_cache=(pic_t *)AW_TryMalloc(PIC_CACHE*sizeof(pic_t))))return 0;
    if(pic_used>=PIC_CACHE)return 0;
    p=&pic_cache[pic_used];
    /* not at a load: an area left lately has it: copied into the pictures' cache from memory (that area may be
     * trimmed later) */
    if(disk!=1)for(i=AREA_MAX;i<AREA_SLOTS;i++)
        if(areas[i].blob && (k=area_item_find(&areas[i],id))>=0 && pic_copy(&areas[i],k,p)){
            Q_strcpy_bounded(p->id,id,sizeof(p->id));pic_used++;return 0;
        }
    if(!disk){pic_pending=1;return 0;}
    Q_snprintf(key,sizeof(key),"big:%s",id);
    if(!aw_area_picture_read(key,&w,&h,p->px,PIC_MAX,PIC_MAX))w=h=0;
    Q_strcpy_bounded(p->id,id,sizeof(p->id));p->w=(short)w;p->h=(short)h;pic_used++;
    return 1;
}
/* the carried kinds' pictures warmed (the first PIC_CACHE kinds), DISK 0, 1 or 2 as pic_warm; with STOP_AT_READ, after the first
 * one read from the icon pack (the read-ahead's one read). 1 when one was read. */
static int pic_warm_carried(int disk,int stop_at_read){
    int j,k;
    for(j=k=0;j<aw_state.items.count && k<PIC_CACHE;j++)
        if(AW_ITEM_ROW(&aw_state,j)->value>0){
            char id[64];strcpy(id,AW_ITEM_ID(&aw_state,j));k++;
            if(pic_warm(id,disk) && stop_at_read)return 1;
        }
    return 0;
}
/* a carried item's picture from the cache: 1 found, -1 known to have none, 0 not cached */
static int pic_answer(const char *id,int *w,int *h,byte *pixels,int maxw,int maxh){
    int i=pic_cache?pic_find(id):-1;const pic_t *p;
    if(i<0)return 0;
    p=&pic_cache[i];
    if(!p->w)return -1;
    if(p->w>maxw || p->h>maxh)return 0;
    *w=p->w;*h=p->h;memcpy(pixels,p->px,(size_t)p->w*(size_t)p->h);area_hits++;
    return 1;
}
/* the icon lookups that had to search gfx/icons.awl in play (aw_icons.c counts them here) */
void AW_AreaIconFallback(const char *key){if(key && !strncmp(key,"big:",4) && !area_loading)area_fallback[3]++;}
/* the owner of REFERENCE in a loaded area: 1 found, 0 not owned there, -1 no loaded area has the reference. RULE
 * (OWNED-FACTION-RANK-GLOBAL-IGNORED-67): the faction rank its placement asks of a member (the owned row's byte 6) and
 * the global variable that frees it (byte 7: its id's index + 1 in the area's ids, 0 none; tools/prepare_area_tables.py);
 * an area table of before them holds 0 in both: no rank, no global. Memory only (no file read). */
static int area_owner_loaded(unsigned reference,char *owner,int *faction,own_rule_t *rule){
    int i,j,lo,hi,mid;
    rule->rank=0;rule->global[0]=0;
    for(i=0;i<AREA_SLOTS;i++){
        const area_t *a=&areas[i];
        if(!a->blob)continue;
        for(lo=0,hi=a->owned-1;lo<=hi;){
            const byte *o=a->own+(mid=(lo+hi)/2)*8;unsigned long r=focus_u32(o);
            if(r==reference){
                if(o[4]>=a->owners)return 0;
                memcpy(owner,a->owner+o[4]*AREA_OWNER,AREA_OWNER);owner[AW_LEDGER_STOLEN_ID]=0;*faction=o[5]&1;
                for(j=0;owner[j];j++)if((unsigned char)owner[j]<32 || (unsigned char)owner[j]>126)return 0;
                rule->rank=o[6];
                if(o[7] && o[7]<=a->owners){
                    memcpy(rule->global,a->owner+(o[7]-1)*AREA_OWNER,AREA_OWNER);rule->global[AW_LEDGER_STOLEN_ID]=0;
                    for(j=0;rule->global[j];j++)
                        if((unsigned char)rule->global[j]<33 || (unsigned char)rule->global[j]>126){rule->global[0]=0;break;}
                }
                return owner[0]!=0;
            }
            if(r<reference)lo=mid+1;else hi=mid-1;
        }
        for(j=0;j<a->rows;j++)if(focus_u32(a->row+j*FOCUS_ROW2+4)==reference)return 0;   /* here, owned by no one */
    }
    return -1;
}
static int area_owner(unsigned reference,char *owner,int *faction,own_rule_t *rule){
    int k=area_owner_loaded(reference,owner,faction,rule);
    /* a container outside the loaded areas: its area narrow-loaded, then asked again (it is in memory now) */
    {static int again;
     if(k>=0 || again || !area_container_narrow(reference))return k;
     again=1;k=area_owner_loaded(reference,owner,faction,rule);again=0;
     return k;}
}
/* the record id of placed item REFERENCE from a loaded area's rows; -1 when no loaded area has it */
static int area_placed_id(unsigned reference,char *id){
    int i,j,k;
    for(i=0;i<AREA_SLOTS;i++)for(j=0;j<areas[i].rows;j++){
        const byte *row=areas[i].row+j*FOCUS_ROW2;
        if(row[0]!='I' || focus_u32(row+4)!=reference)continue;
        memcpy(id,row+FOCUS_ROW,FOCUS_ID);id[FOCUS_ID]=0;
        for(k=0;id[k];k++)if((unsigned char)id[k]<32 || (unsigned char)id[k]>126)id[0]=0;
        return id[0]!=0;
    }
    return -1;
}
/* CONTAINER-LEVELLED-CONTENTS-60: a container's (or a body's) levelled entries are rolled once, on its first open,
 * by the game's rule (OpenMW 0.51 mwmechanics/levelledlist.cpp getLevelledItem and mwworld/containerstore.cpp
 * addInitialItem: the player's level now; chance none; the highest level at or below it, or every level when the
 * list says so; a list inside a list rolled again; "Each" a roll per one of the count, else one roll for the whole
 * count; our own code, the same pick as the levelled creatures, ChimActors_LevelledPick). What it gave goes onto the
 * world change list as put-in items, with the mark LEVELLED_MARK, so it stays across maps and saves; a respawn refill
 * (AW_LedgerContentDrop) drops both and the next open rolls again, as OpenMW's restock does. */
#define LEVELLED_MARK "*levelled"
#define LEVELLED_LIST_BYTES 8         /* chim_actor_table.h CHIM_ACTOR_LIST_BYTES */
unsigned aw_levelled_seed;            /* 0: from the clock at the first roll (tests set it) */
unsigned long aw_levelled_rolls,aw_levelled_items;
/* the CHIM actor table's list code (aw_corpse.c AW_CorpseInit sets them; NULL in the tools' tests: no list is read,
 * levelled entries give nothing) */
int (*aw_levelled_valid)(const unsigned char *s,unsigned long bytes,unsigned items);
int (*aw_levelled_pick)(const unsigned char *s,unsigned index,int level,unsigned *state);
int (*aw_levelled_level)(void);       /* the player's level now (NULL or below 1: 1) */
/* MERCHANT-RESTOCK-WARES-RUN-OUT-75: an entry of a container's list with a negative count restocks: it holds that many,
 * and a purchase never uses it up (OpenMW 0.53 mwgui/containeritemmodel.cpp removeItem 133-138). The data's own entries
 * keep the sign (container_base gives it, AW_ContainerContents takes it off). What a restocking levelled entry gave
 * restocks too (mwworld/containerstore.cpp addInitialItemImp 753-778: the rolled item gets the list's own signed count):
 * its things are on the world change list, so each kind gets a mark beside it there, RESTOCK_MARK and its id, count 1,
 * saved and dropped with them. A save made before has no such mark: what was rolled then stays as it was. */
#define RESTOCK_MARK '*'
static int restock_mark(char *mark,int size,const char *id){
    if((int)strlen(id)+2>size)return 0;
    mark[0]=RESTOCK_MARK;strcpy(mark+1,id);return 1;
}
static int entry_count(int count){return count>=0?count:count<-0x7FFFFFFF?0x7FFFFFFF:-count;}   /* without the sign */
static void levelled_roll(const area_t *a,unsigned reference,int list,int count,int restocks,int *rolled){
    unsigned state;int level=aw_levelled_level?aw_levelled_level():1,each,times,i;
    const byte *l;char id[sizeof(((aw_container_item_t *)0)->id)],mark[AW_LEDGER_STOLEN_ID+1];
    if(level<1)level=1;
    if(!aw_ledger_on || !a->lev || !aw_levelled_pick || count<1)return;
    if(!*rolled){
        if(AW_LedgerContentDelta(&aw_ledger,reference,LEVELLED_MARK)>0){*rolled=-1;return;}
        AW_LedgerContentAdd(&aw_ledger,reference,LEVELLED_MARK,1);*rolled=1;
    }
    if(*rolled<0)return;
    if(!aw_levelled_seed)aw_levelled_seed=(unsigned)(Sys_FloatTime()*1000.0)|1u;
    /* the roll state (as ChimActors_RollSeed): the reference and list mixed with the session's seed */
    state=(unsigned)((((unsigned long)reference^(unsigned long)list<<20^aw_levelled_seed++)*2654435761UL)&0xFFFFFFFFUL);
    if(!state)state=0x9E3779B9u;
    l=a->lev+4+(unsigned long)list*LEVELLED_LIST_BYTES;
    each=(l[7]&2)!=0;times=each?count:1;
    if(times>256)times=256;
    for(i=0;i<times;i++){
        int got=aw_levelled_pick(a->lev,(unsigned)list,level,&state);
        aw_levelled_rolls++;
        if(got<0)continue;
        if(got&0x4000){       /* an id of the pool (its record through the item directory when the strip names it) */
            const byte *p=a->pool;int k=got&0x3FFF,j;
            if(k>=a->pool_ids)continue;
            while(k--)p+=1+*p;
            if(!*p || *p>=(int)sizeof(id))continue;
            for(j=0;j<*p;j++){int c=p[1+j];id[j]=(char)(c>='A' && c<='Z'?c+32:c);}
            id[j]=0;
        }else if(!area_item_id(a,got,id,sizeof(id)))continue;
        if(!AW_LedgerContentAdd(&aw_ledger,reference,id,each?1:count))continue;
        aw_levelled_items+=each?1:(unsigned long)count;
        if(restocks && restock_mark(mark,sizeof(mark),id) && !AW_LedgerContentDelta(&aw_ledger,reference,mark))
            AW_LedgerContentAdd(&aw_ledger,reference,mark,1);
    }
}
/* a loaded area's container contents (as container_base_read, a restocking entry's count negative): -2 when no loaded
 * area has REFERENCE */
static int area_contents(unsigned reference,aw_container_item_t *out,int max,int *flags,int *lock){
    const area_t *a;const byte *c=area_container(reference,&a);int first,n,i,k,rolled=0;
    if(!c)return -2;
    first=c[4]|(c[5]<<8);n=c[6]|(c[7]<<8);
    if(flags)*flags=c[8]&7;
    if(lock)*lock=c[9];
    if(first+n>a->contents)return -1;
    for(i=k=0;i<n && k<max;i++){
        const byte *e=a->content+(first+i)*8;
        if(e[2]&1){        /* a levelled list's entry: rolled on the first open, its items on the change list */
            int count=(int)(int32_t)focus_u32(e+4);   /* negative: what it gives restocks (an actor's own record keeps its) */
            if(a->lev && (unsigned long)(e[0]|(e[1]<<8))<((unsigned long)a->lev[0]<<24|(unsigned long)a->lev[1]<<16|
                                                         (unsigned long)a->lev[2]<<8|a->lev[3]))
                levelled_roll(a,reference,e[0]|(e[1]<<8),entry_count(count),count<0 && !(c[8]&32),&rolled);
            continue;
        }
        if(!area_item_id(a,e[0]|(e[1]<<8),out[k].id,sizeof(out[k].id)))continue;
        out[k].count=(int)(int32_t)focus_u32(e+4);k++;
    }
    return k;
}
/* the container record's own flags (8 trapped, 16 its record respawns); -1 when no loaded area has it */
int AW_AreaContainerFlags(unsigned reference){
    const area_t *a;const byte *c=area_container(reference,&a);
    return c?c[8]:-1;
}
static void ahead_status(void);
/* aw_placed areas: what is loaded, what it cost, the fallbacks */
void AW_AreaStatus(void){
    int i;unsigned long bytes=0;
    for(i=0;i<area_count;i++)bytes+=(unsigned long)areas[i].bytes;
    Con_Printf("Area tables: %s, %d loaded now (%lu bytes), last load %d areas %lu bytes %d ms; %lu loads, %lu bytes, %d ms in all; "
               "%lu answers from them\n",area_index?"on":"off (no areas.awa)",area_count,bytes,area_last_count,area_last_bytes,
               (int)(area_last_seconds*1000),area_loads,area_load_bytes,(int)(area_load_seconds*1000),area_hits);
    for(i=0;i<area_count;i++)
        Con_Printf("  area %08lx: %d rows, %d containers, %d contents, %d items, %ld bytes\n",areas[i].key,areas[i].rows,
                   areas[i].conts,areas[i].contents,areas[i].items,areas[i].bytes);
    {long cached=0;int n=0;
     for(i=AREA_MAX;i<AREA_SLOTS;i++)if(areas[i].blob){cached+=areas[i].bytes;n++;}
     Con_Printf("Area cache: %d of %d slots, %ld of %ld bytes; %lu areas kept on leaving, %lu taken back without a read, "
                "%lu narrow loads (%d ms in all)\n",n,AREA_NARROW,cached,AREA_CACHE_BYTES,area_kept,area_reused,
                area_narrow_loads,(int)(area_narrow_seconds*1000));}
    Con_Printf("Item records in memory: %d of %d (%d bytes)\n",inv_cache_used,INV_CACHE,(int)(INV_CACHE*sizeof(aw_inventory_item_t)));
    Con_Printf("Fallback searches in play: items.awi %lu, focus.awf containers and owners %lu, placed ids %lu, item pictures %lu\n",
               area_fallback[0],area_fallback[1],area_fallback[2],area_fallback[3]);
    ahead_status();
}
void AW_AreaStats(unsigned long out[6]){
    out[0]=area_loads;out[1]=area_kept;out[2]=area_reused;out[3]=area_narrow_loads;out[4]=area_load_bytes;
    out[5]=(unsigned long)area_count;
}
unsigned long AW_AreaFallbacks(void){return area_fallback[0]+area_fallback[1]+area_fallback[2]+area_fallback[3];}
double AW_AreaNarrowSeconds(void){return area_narrow_seconds;}
/* CELL-CHANGES-59 slice 2: the owner of the placed item REFERENCE, from focus.awf's owner list (AWF3,
 * tools/prepare_focus.py): after the rows, "AWO1" u32 n, n x {u32 reference, u16 name offset, u8 flags (bit 0: a
 * faction, bit 1: a global variable frees it), u8 the faction rank it asks of a member} ascending, u32 pool bytes, the
 * pool of NUL-ended ids (with flags bit 1 the global's id follows the owner's: OWNED-FACTION-RANK-GLOBAL-IGNORED-67; an
 * older list holds 0 in both: no rank, no global). OWNER gets AW_LEDGER_STOLEN_ID+1 bytes at most; 0 when the file has
 * no list (AWF1/AWF2) or does not name the reference. Read on the take only, nothing resident. */
static int placed_owner(unsigned reference,char *owner,int *faction,own_rule_t *rule){
    FILE *f;long base,at,end;unsigned long rooms,n,pool;byte b[12];int lo,hi,mid,i,found=0;
    owner[0]=0;*faction=0;rule->rank=0;rule->global[0]=0;
    if(!(f=focus_open_buffered(&base,&rooms,1)))return 0;
    end=base+focus_length;
    if(!focus_owners || !rooms || fseek(f,base+8+(long)(rooms-1)*12,SEEK_SET) || fread(b,1,12,f)!=12){fclose(f);return 0;}
    at=base+8+(long)rooms*12+(long)(focus_u32(b+4)+focus_u32(b+8))*FOCUS_ROW2;
    if(at+8>end || fseek(f,at,SEEK_SET) || fread(b,1,8,f)!=8 || memcmp(b,"AWO1",4) || (n=focus_u32(b+4))>1048576 ||
       at+8+(long)n*8+4>end){fclose(f);return 0;}
    for(lo=0,hi=(int)n-1;lo<=hi && !found;){
        mid=(lo+hi)/2;
        if(fseek(f,at+8+mid*8L,SEEK_SET) || fread(b,1,8,f)!=8)break;
        if(focus_u32(b)==reference)found=1;else if(focus_u32(b)<reference)lo=mid+1;else hi=mid-1;
    }
    if(found){
        unsigned offset=(unsigned)(b[4]|(b[5]<<8));char name[2*(AW_LEDGER_STOLEN_ID+1)+1];int flags=b[6],rank=b[7],k;
        size_t want;
        *faction=flags&1;found=0;
        if(!fseek(f,at+8+(long)n*8,SEEK_SET) && fread(b,1,4,f)==4 && (pool=focus_u32(b))<=65536 &&
           at+12+(long)n*8+(long)pool<=end && offset<pool && !fseek(f,at+12+(long)n*8+offset,SEEK_SET)){
            memset(name,0,sizeof(name));
            want=sizeof(name)-1;if(want>pool-offset)want=(size_t)(pool-offset);
            if(fread(name,1,want,f)>0){
                for(i=0;i<=AW_LEDGER_STOLEN_ID && name[i] && (unsigned char)name[i]>=32 && (unsigned char)name[i]<=126;i++);
                if(i>0 && i<=AW_LEDGER_STOLEN_ID && !name[i]){
                    memcpy(owner,name,(size_t)i+1);found=1;rule->rank=rank;
                    if(flags&2){
                        const char *g=name+i+1;
                        for(k=0;k<=AW_LEDGER_STOLEN_ID && g[k] && (unsigned char)g[k]>=33 && (unsigned char)g[k]<=126;k++);
                        if(k>0 && k<=AW_LEDGER_STOLEN_ID && !g[k])memcpy(rule->global,g,(size_t)k+1);
                    }
                }
            }
        }
    }
    fclose(f);
    return found;
}
/* CELL-CHANGES-59 slice 3: a placed container's contents in the game data, from focus.awf's contents list (after the
 * owners list; tools/prepare_focus.py "AWC1": n x {u32 reference, u32 first, u16 items, u8 flags, u8 0} ascending,
 * u32 items, items x {char id[32], i32 count}). Read on demand (nothing resident); -1 when the file has no list or
 * does not name REFERENCE (not a container), else the entries (at most MAX) in OUT, a restocking one's count negative
 * (MERCHANT-RESTOCK-WARES-RUN-OUT-75; a table made before has none). */
static int container_base_read(unsigned reference,aw_container_item_t *out,int max,int *flags){
    FILE *f;long base,at,end;unsigned long rooms,n,pool,items,first=0;byte b[12];int lo,hi,mid,found=0,k=-1,i,j;
    if(flags)*flags=0;
    if(!(f=focus_open_buffered(&base,&rooms,1)))return -1;
    end=base+focus_length;
    if(!focus_owners || !rooms || fseek(f,base+8+(long)(rooms-1)*12,SEEK_SET) || fread(b,1,12,f)!=12)goto done;
    at=base+8+(long)rooms*12+(long)(focus_u32(b+4)+focus_u32(b+8))*FOCUS_ROW2;
    if(at+8>end || fseek(f,at,SEEK_SET) || fread(b,1,8,f)!=8 || memcmp(b,"AWO1",4) || (n=focus_u32(b+4))>1048576 ||
       at+12+(long)n*8>end || fseek(f,at+8+(long)n*8,SEEK_SET) || fread(b,1,4,f)!=4 || (pool=focus_u32(b))>65536)goto done;
    at+=12+(long)n*8+(long)pool;
    if(at+8>end || fseek(f,at,SEEK_SET) || fread(b,1,8,f)!=8 || memcmp(b,"AWC1",4) || (n=focus_u32(b+4))>1048576 ||
       at+12+(long)n*12>end)goto done;
    for(lo=0,hi=(int)n-1;lo<=hi && !found;){
        mid=(lo+hi)/2;
        if(fseek(f,at+8+mid*12L,SEEK_SET) || fread(b,1,12,f)!=12)goto done;
        if(focus_u32(b)==reference)found=1;else if(focus_u32(b)<reference)lo=mid+1;else hi=mid-1;
    }
    if(!found)goto done;
    first=focus_u32(b+4);k=b[8]|(b[9]<<8);if(flags)*flags=b[10];
    if(fseek(f,at+8+(long)n*12,SEEK_SET) || fread(b,1,4,f)!=4 || first+k>(items=focus_u32(b)) ||
       at+12+(long)n*12+(long)items*36>end){k=-1;goto done;}
    if(k>max)k=max;
    for(i=0;i<k;i++){
        byte row[FOCUS_ID+4];
        if(fseek(f,at+12+(long)n*12+(long)(first+i)*36,SEEK_SET) || fread(row,1,sizeof(row),f)!=sizeof(row)){k=i;break;}
        memcpy(out[i].id,row,FOCUS_ID);out[i].id[FOCUS_ID]=0;
        for(j=0;out[i].id[j];j++)if((unsigned char)out[i].id[j]<32 || (unsigned char)out[i].id[j]>126)out[i].id[0]=0;
        out[i].count=(int)(int32_t)focus_u32(row+FOCUS_ID);
    }
done:
    fclose(f);
    return k;
}
/* CONTAINER-STRIP-TAKE-STALL-59: while the strip holds a container open, the data's contents and its owner are read
 * once (AW_ContainerHold) and kept until it closes (AW_ContainerRelease; a new map releases it too). Before, every take
 * or put read focus.awf five times by binary search (each step a seek and a buffer refill on the game disk) and the
 * strip's fill once more: a take could hold the frame for seconds on a busy disk. Nothing is resident while closed. */
typedef struct {
    unsigned reference;const model_t *world;int n,flags,owner_found,faction;
    char owner[AW_LEDGER_STOLEN_ID+1];own_rule_t rule;aw_container_item_t items[AW_CONTAINER_ITEMS];
} container_hold_t;
static container_hold_t *container_held;
static unsigned long container_file_reads;   /* focus.awf container reads (the native test counts them) */
unsigned long AW_ContainerFileReads(void){return container_file_reads;}
static const container_hold_t *container_hold_of(unsigned reference){
    return container_held && container_held->reference==reference && container_held->world==sv.worldmodel?container_held:NULL;
}
static int container_base(unsigned reference,aw_container_item_t *out,int max,int *flags){
    const container_hold_t *h=container_hold_of(reference);int k;
    if(!h){
        /* AREA-TABLES-59: the loaded area's record; a container no loaded area has searches focus.awf */
        if((k=area_contents(reference,out,max,flags,NULL))!=-2)return k;
        if(!area_loading)area_fallback[1]++;
        container_file_reads++;return container_base_read(reference,out,max,flags);
    }
    if(flags)*flags=h->flags;
    if(h->n<0)return -1;
    k=h->n<max?h->n:max;
    if(k>0)memcpy(out,h->items,(size_t)k*sizeof(*out));
    return k;
}
static int container_owner(unsigned reference,char *owner,int *faction,own_rule_t *rule){
    const container_hold_t *h=container_hold_of(reference);int k;
    if(!h){
        if((k=area_owner(reference,owner,faction,rule))>=0)return k;
        if(!area_loading)area_fallback[1]++;
        container_file_reads++;return placed_owner(reference,owner,faction,rule);
    }
    memcpy(owner,h->owner,sizeof(h->owner));*faction=h->faction;*rule=h->rule;
    return h->owner_found;
}
/* OWNED-FACTION-RANK-GLOBAL-IGNORED-67: the owner who holds REFERENCE (a placed item or a container) against the player
 * now: 1 with its id (a faction's when *FACTION); 0 when no one owns it, or its owner lets the player have it (a member
 * at or above the rank it asks, its global variable non-zero: aw_owner_holds). The takes mark it stolen and call the
 * theft only then (OpenMW 0.53 itemTaken: isAllowedToUse first). */
static int owner_now(unsigned reference,char *owner,int *faction){
    own_rule_t rule;
    return container_owner(reference,owner,faction,&rule)>0 && owner[0] && owner_holds(owner,*faction,&rule);
}
/* the aim's red hint and the strip's Steal for ROW: its data's owned mark, unless its owner lets the player have it now
 * (owner_now's rule, on the loaded area's owned row: memory only, asked per frame for the aimed row; a row no loaded
 * area holds keeps the mark, never a file read for a hint) */
static int row_owned(const focus_row_t *row){
    char owner[AW_LEDGER_STOLEN_ID+1];int faction,k;own_rule_t rule;
    if(!row->owned)return 0;
    if(!aw_owner_holds || (k=area_owner_loaded(row->reference,owner,&faction,&rule))<0)return 1;
    return k>0 && owner_holds(owner,faction,&rule);
}
void AW_ContainerRelease(void){
    if(container_held){free(container_held);container_held=NULL;}
}
int AW_ContainerHold(unsigned reference){
    container_hold_t *h;
    AW_ContainerRelease();
    if(!(h=(container_hold_t *)AW_TryMalloc(sizeof(*h))))return 0;     /* no room: the reads stay per take */
    memset(h,0,sizeof(*h));
    h->reference=reference;h->world=sv.worldmodel;
    /* AREA-TABLES-59: from the loaded area (no file read); else focus.awf as before, counted as a fallback */
    if((h->n=area_contents(reference,h->items,AW_CONTAINER_ITEMS,&h->flags,NULL))!=-2 &&
       (h->owner_found=area_owner(reference,h->owner,&h->faction,&h->rule))>=0){container_held=h;return 1;}
    if(!area_loading)area_fallback[1]++;
    container_file_reads+=2;
    h->n=container_base_read(reference,h->items,AW_CONTAINER_ITEMS,&h->flags);
    h->owner_found=placed_owner(reference,h->owner,&h->faction,&h->rule);
    container_held=h;
    return 1;
}
/* the game's ids are case-blind */
static int same_id_ci(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        int x=(unsigned char)*a,y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+=32;
        if(y>='A' && y<='Z')y+=32;
        if(x!=y)return 0;
    }
    return *a==*b;
}
/* The contents now: the data's list with the world change list's deltas (an entry at 0 or below is gone), then what
 * was put in that the data has none of. -1 when REFERENCE is no container of focus.awf. */
int AW_ContainerContents(unsigned reference,aw_container_item_t *out,int max,int *flags){
    int n=container_base(reference,out,max,flags),i,k,first,m;
    if(n<0)return -1;
    for(i=k=0;i<n;i++){
        if(!out[i].id[0])continue;
        out[i].count=entry_count(out[i].count);   /* a restocking entry holds as many as its count without the sign */
        out[i].count+=aw_ledger_on?AW_LedgerContentDelta(&aw_ledger,reference,out[i].id):0;
        if(out[i].count>0)out[k++]=out[i];
    }
    if(!aw_ledger_on)return k;
    m=AW_LedgerContentOf(&aw_ledger,reference,&first);
    for(i=first;i<first+m && k<max;i++){
        int j;const aw_ledger_content_t *c=&aw_ledger.content[i];
        if(c->count<=0 || c->item[0]=='*')continue;     /* LEVELLED_MARK, RESTOCK_MARK: a mark, no item */
        for(j=0;j<n;j++)if(same_id_ci(out[j].id,c->item))break;
        if(j<n)continue;            /* a data entry: counted above */
        Q_strcpy_bounded(out[k].id,c->item,sizeof(out[k].id));out[k].count=c->count;k++;
    }
    return k;
}
/* MERCHANT-RESTOCK-WARES-RUN-OUT-75: 1 when container REFERENCE's things of the kind ID restock: the data's own entry is a
 * restocking one, or a restocking levelled entry gave them. All of the kind there do (OpenMW 0.53 containerstore.cpp
 * addItems 1030-1036: one restocking count makes the whole stack restock). A take by hand does take them, and what is
 * left still restocks (container.cpp opens its model without mTrading; subtractItems 1038-1044 keeps the sign). */
static int container_restocks(unsigned reference,const char *id){
    aw_container_item_t items[AW_CONTAINER_ITEMS];char mark[AW_LEDGER_STOLEN_ID+1];
    int n=container_base(reference,items,AW_CONTAINER_ITEMS,NULL),i;
    for(i=0;i<n;i++)if(items[i].count<0 && same_id_ci(items[i].id,id))return 1;
    return aw_ledger_on && restock_mark(mark,sizeof(mark),id) && AW_LedgerContentDelta(&aw_ledger,reference,mark)>0;
}
int AW_ContainerCount(unsigned reference,const char *id){
    aw_container_item_t items[AW_CONTAINER_ITEMS];int n=AW_ContainerContents(reference,items,AW_CONTAINER_ITEMS,NULL),i;
    for(i=0;i<n;i++)if(same_id_ci(items[i].id,id))return items[i].count;
    return n<0?-1:0;
}
/* COUNT (> 0 put in, < 0 taken out) of ID into container REFERENCE on the world change list; what was moved (taking
 * stops at what it holds). OWNER_MARK: a take from an owned container is stolen from its owner (slice 2's pairs).
 * The player's inventory is not touched here (the console's take and put do that). */
/* SAVE-STATE-PARITY-73 (CONTAINER-ITEM-OWN-STATE-LOST-72; aw_ledger.h aw_ledger_cstate_t): a copy put into a container
 * keeps its own condition and charge there, and has them again when it is taken out (OpenMW 0.53 containerstate.hpp
 * 13-26 saves each item of a container with its own cellref, cellref.cpp 205-223: INTV, XCHG). The last copy put in is
 * the first taken out; a copy the container's data gave is as new. A take moves the states itself (cstate_taking);
 * any other count taken off (a script's RemoveItem) drops the states past what is left. */
static int cstate_taking;
static unsigned long cstate_lost;   /* copies whose state the list could not keep (its guard, memory): as new */
#define CSTATE_MARKS (AW_ITEM_CONDITION|AW_ITEM_CHARGE)
/* the states of the COUNT copies of ID that are about to leave the inventory (AW_ItemAdd takes the plain copies first,
 * then the instances, the last first: aw_state.c inst_trim) into container REFERENCE's list */
static void cstate_put(unsigned reference,const char *id,int count){
    int row=AW_ItemIndex(&aw_state,id),i;int32_t n;const aw_item_row_t *r;unsigned f;
    if(row<0 || count<1)return;
    r=AW_ITEM_ROW(&aw_state,row);
    n=AW_ItemPlain(&aw_state,row);if(n>count)n=count;
    f=AW_ITEM_FLAGS(r)&CSTATE_MARKS;
    if(n>0 && f && !AW_LedgerCStateAdd(&aw_ledger,reference,id,n,f,r->condition,r->charge))cstate_lost+=(unsigned long)n;
    count-=n;
    for(i=AW_ItemInstCount(&aw_state)-1;i>=0 && count>0;i--){
        const aw_item_inst_t *x=AW_ItemInst(&aw_state,i);
        if(!x || x->row!=row)continue;
        n=x->count<count?x->count:count;count-=n;
        f=x->flags&CSTATE_MARKS;
        if(f && !AW_LedgerCStateAdd(&aw_ledger,reference,id,n,f,x->condition,x->charge))cstate_lost+=(unsigned long)n;
    }
}
/* MOVED copies of ID just taken from container REFERENCE into the inventory, which held OLD before: the copies with a
 * state of their own come first (the last put first), each as the kind's own state when it is all the kind holds, else
 * as an instance (aw_state.h; the drop's pick-up does the same, AW_InventoryPickup) */
static void cstate_take(unsigned reference,const char *id,int32_t old,int32_t moved){
    aw_ledger_cstate_t got;int row=AW_ItemIndex(&aw_state,id),plain_state=old>0;int32_t k,stated,fresh;aw_item_row_t *r;
    stated=AW_LedgerCStateCopies(&aw_ledger,reference,id);
    if(stated<1 || moved<1 || row<0)return;
    if(stated>moved)stated=moved;
    fresh=moved-stated;
    r=AW_ITEM_ROW(&aw_state,row);
    while(stated>0 && (k=AW_LedgerCStateTake(&aw_ledger,reference,id,stated,&got))>0){
        unsigned f=got.flags&CSTATE_MARKS;
        stated-=k;
        if(!plain_state && !fresh){   /* none carried before, none as new: the kind's state is this one's */
            if(f&AW_ITEM_CONDITION)AW_ItemMark(&aw_state,row,AW_ITEM_CONDITION,got.condition);
            if(f&AW_ITEM_CHARGE)AW_ItemMark(&aw_state,row,AW_ITEM_CHARGE,got.charge);
            plain_state=1;continue;
        }
        if((AW_ITEM_FLAGS(r)&CSTATE_MARKS)==f && (!(f&AW_ITEM_CONDITION) || r->condition==got.condition) &&
           (!(f&AW_ITEM_CHARGE) || r->charge==got.charge))continue;   /* the same as the plain copies */
        if(AW_ItemInstMake(&aw_state,row,k,f,got.condition,got.charge,0)<0)cstate_lost+=(unsigned long)k;
    }
}
int AW_ContainerChange(unsigned reference,const char *id,int count,int owner_mark){
    int have=AW_ContainerCount(reference,id);
    if(have<0 || !aw_ledger_on || !count || !id || !id[0])return 0;
    if(count<0 && -count>have)count=-have;
    if(!count)return 0;
    AW_LedgerContentAdd(&aw_ledger,reference,id,count);
    if(count<0 && !cstate_taking)(void)AW_LedgerCStateTrim(&aw_ledger,reference,id,have+count);
    if(count<0 && owner_mark){
        char owner[AW_LEDGER_STOLEN_ID+1];int faction;
        if(owner_now(reference,owner,&faction))AW_LedgerStolenAdd(&aw_ledger,id,owner,faction,-count);
    }
    return count<0?-count:count;
}
/* CONTAINER-WINDOW-59: COUNT of ID out of container REFERENCE into the player's inventory (OWNED: stolen from its
 * owner, the pair on the change list), or from the inventory into it; what moved, 0 when refused with nothing changed
 * (*why: "capacity", "none", "item", "carry", "kept"). Shared by the strip and the console. */
int AW_ContainerTake(unsigned reference,const char *id,int count,int owned,const char **why){
    aw_inventory_item_t item;int have,moved;int32_t carried;
#ifdef AMIGA
    /* TRADEHOUSE-LONG-FRAME-59: the parts of a take timed; one console line when it passes 100 ms */
    double t[6];t[0]=Sys_FloatTime();
#define TAKE_MARK(k) (t[k]=Sys_FloatTime())
#else
#define TAKE_MARK(k) ((void)0)
#endif
    if(why)*why="item";
    if(count<1 || !id || !AW_InventoryRead(id,&item))return 0;
    TAKE_MARK(1);
    have=AW_ContainerCount(reference,item.id);if(count>have)count=have;
    TAKE_MARK(2);
    if(count<1){if(why)*why="none";return 0;}
    /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words (a take that did not all move gives back the rest) */
    AW_TX_CAUSE(("container take: %d %s from reference %u%s",count,item.id,reference,owned?", owned (stolen)":""));
    carried=AW_StateGet(&aw_state,AW_ITEM,item.id);
    if(!AW_ItemAdd(&aw_state,item.id,count)){AW_TX_CAUSE_END();if(why)*why="capacity";return 0;}
    TAKE_MARK(3);
    cstate_taking=1;moved=AW_ContainerChange(reference,item.id,-count,owned);cstate_taking=0;
    TAKE_MARK(4);
    if(moved<count)AW_ItemAdd(&aw_state,item.id,moved-count);
    AW_TX_CAUSE_END();
    if(!moved){if(why)*why="kept";return 0;}
    cstate_take(reference,item.id,carried,moved);   /* SAVE-STATE-PARITY-73: the copies' own states come along */
    aw_state.inventory.initialized=1;AW_CombatEquipmentChanged();
    if(owned){   /* STEAL-WITNESSED-NO-CRIME-61: taken from an owned container: the owner's, a crime when seen */
        char owner[AW_LEDGER_STOLEN_ID+1];int faction;
        if(owner_now(reference,owner,&faction))theft(owner,faction,item.id,moved,item.value);
    }
    TAKE_MARK(5);
#ifdef AMIGA
    if(t[5]-t[0]>=.1)Con_Printf("Slow take: %ld ms (item %ld, count %ld, add %ld, change %ld, equipment %ld)\n",
        (long)((t[5]-t[0])*1000),(long)((t[1]-t[0])*1000),(long)((t[2]-t[1])*1000),(long)((t[3]-t[2])*1000),
        (long)((t[4]-t[3])*1000),(long)((t[5]-t[4])*1000));
#endif
#undef TAKE_MARK
    return moved;
}
int AW_ContainerPut(unsigned reference,const char *id,int count,const char **why){
    aw_inventory_item_t item;int32_t carried;
    if(why)*why="item";
    if(count<1 || !id || !AW_InventoryRead(id,&item))return 0;
    /* MAGIC-BOUND-ITEMS-NOT-GIVEN-72: a bound item is put in no container (OpenMW 0.53 mwgui/itemtransfer.hpp 33-36) */
    if(AW_InventoryBoundLine(item.id)){if(why)*why="bound";return 0;}
    carried=AW_StateGet(&aw_state,AW_ITEM,item.id);
    if(carried<count){if(why)*why="carry";return 0;}
    if(!AW_ContainerChange(reference,item.id,count,0)){if(why)*why="kept";return 0;}
    AW_TX_CAUSE(("container put: %d %s into reference %u",count,item.id,reference));   /* dbg transactionlog */
    cstate_put(reference,item.id,count);   /* SAVE-STATE-PARITY-73: before the copies leave (their states with them) */
    AW_ItemAdd(&aw_state,item.id,-count);
    AW_TX_CAUSE_END();
    /* the last one put away is no longer worn or held */
    if(carried==count)AW_InventoryUnequip(&aw_state,item.id);
    AW_CombatEquipmentChanged();
    return count;
}
static void focus_refresh(const edict_t *p);
/* The container the console acts on: the aimed one, else the nearest container row of this room or cell. */
static focus_row_t *container_row(void){
    int i,best=placed_target();float d,nearest=1e30f,shift[3];vec3_t at,delta;edict_t *p;
    if(best>=0 && focus_rows[best].kind=='C')return &focus_rows[best];
    if(!sv.active || !svs.clients || !(p=svs.clients[0].edict))return NULL;
    focus_refresh(p);
    if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
    for(best=-1,i=0;i<focus_count;i++){
        if(focus_rows[i].kind!='C')continue;
        VectorAdd(focus_rows[i].at,shift,at);VectorSubtract(at,p->v.origin,delta);d=DotProduct(delta,delta);
        if(d<nearest){nearest=d;best=i;}
    }
    return best<0?NULL:&focus_rows[best];
}
/* CONTAINER-WINDOW-59: the strip (aw_cstrip.c sets these; NULL as in the tools' tests: E opens nothing, the data's
 * lock level stands). */
int (*aw_container_open)(unsigned reference,const char *name,int owned);
int (*aw_container_lock)(unsigned reference,int original);
int (*aw_body_open)(unsigned reference,const char *name);   /* BODY-SEARCH-NOT-ACTOR-RECORD-70 (aw_inventory.h) */
/* TRAPS-WHEN-OPENED-63 (aw_hinged_door.c AW_TrapSpring sets it; NULL in the tools' tests: no traps): a trapped
 * container's use springs its trap instead of opening it; 1 when it sprang */
int (*aw_trap_spring)(unsigned reference);
/* TELEKINESIS-EFFECT-73 (aw_hinged_door.c sets it; NULL in the tools' tests): the same for a container opened at range,
 * through Telekinesis: its trap goes off at the container, the player takes none of it (OpenMW 0.53
 * mwworld/actiontrap.cpp 20-27: used farther than the activation distance, the trap's spell is cast on the object) */
int (*aw_trap_spring_far)(unsigned reference);
static int use_far;   /* the use of this moment lies past the activation distance (placed_use, a container) */
static int use_player;   /* LOCK-TRAP-PROMPT-WORDS-75: the use of this moment is the player's use key (placed_use) */
/* TRAPS-WHEN-OPENED-63 (aw_hinged_door.c AW_TrapSpell sets it; NULL in the tools' tests: none shown): the armed trap's
 * spell of REFERENCE, NULL none, for the focus box's Trapped line */
const char *(*aw_trap_armed)(unsigned reference);
/* LOCKED-CONTAINERS-NEVER-OPEN-67 (aw_hinged_door.c container_lock_pass sets it; NULL in the tools' tests: a lock
 * holds): the doors' way through a lock, for a container: its key carried, god mode, dbg doorlocks off */
int (*aw_lock_pass)(unsigned reference,const char *key);
/* CONTAINER-KEY-ONLY-LOCK-OPENS-75: the data's lock of a container: its level (FLTV), else 1 when it names a key. The
 * original locks a reference that names a key whatever its level (OpenMW 0.53 components/esm3/cellref.cpp: locked =
 * a key or a level above 0): two chests of the masters hold level 0 and a key (Ravel Ancestral Tomb's
 * chest_tomb_large00, Dralas Ancestral Tomb's chest_tomb_large02). Level 1 is the engine's one way to hold such a lock,
 * the door table's too (aw_hinged_door.c original_lock). Its key slot from a loaded area's record (memory only: the
 * aim asks every frame; a container no loaded area holds has no key here, as AW_AreaContainerKey without the load). */
static int container_original_lock(const focus_row_t *row){
    const area_t *a;const byte *c;
    if(row->lock>0)return row->lock;
    return (c=area_container_loaded(row->reference,&a))!=NULL && (c[10]|(c[11]<<8))>0;
}
/* the lock level now: a script's Lock / Unlock on the world change list (slice 2), else the data's */
static int container_lock(const focus_row_t *row){
    int original=container_original_lock(row);
    return aw_container_lock?aw_container_lock(row->reference,original):original;
}
/* the level the aim's box shows (OpenMW 0.53 container.cpp getToolTipInfo: "Lock Level" only above 0): a lock held by
 * its key alone (level 0 in the data) shows none; a script's or a spell's Lock shows its level */
static int container_level_shown(const focus_row_t *row){
    return aw_container_lock?aw_container_lock(row->reference,row->lock):row->lock;
}
/* LOCKED-CONTAINERS-NEVER-OPEN-67: the record id of container REFERENCE's key, from its area record's key slot
 * (tools/prepare_area_tables.py: the key's item index there plus one); 1 with ID, 0 none (no key, no loaded area, an
 * older areas.awa) */
int AW_AreaContainerKey(unsigned reference,char *id,int size){
    const area_t *a;const byte *c=area_container(reference,&a);int k;
    if(!c || !id || size<2)return 0;
    k=c[10]|(c[11]<<8);
    return k>0 && area_item_id(a,k-1,id,size);
}
/* PLANT-PICK-DIRECT-DEFAULT-69 (the maintainer, 27 November 2026: the AmiWind pick is the default, the container window
 * an option): the builder marks every organic container that is a plant, an egg sack, a kollop, a spore pod or an ore
 * or gem rock (tools/prepare_focus.py ACT_PICK; stashes, supply barrels and chests are not marked and keep their
 * window). Under the AmiWind value of Options > Prefs "Plant and mushroom picking" (aw_plant_pick 1, the default; dbg
 * plantpick) one press takes all it holds into the inventory with the mushrooms' pick sound and their "Picked up"
 * lines, no window opens, and an emptied plant is not aimed at again until it refills (a respawning record, at the
 * place's refill); in a room its placement is taken out of the view (shown picked), an ore or gem rock stays drawn
 * (ACT_PICK_KEEP). The Original value (0) opens the window as every container does. The hooks are aw_cstrip.c's (NULL,
 * as in the tools' tests: the AmiWind value, no sound, nothing hidden). The mushrooms and bracket fungi are the harvest
 * catalogue's (aw_harvest_runtime.c) and keep their own pick. */
#define FOCUS_ACT_PICK 16
#define FOCUS_ACT_PICK_KEEP 32
int (*aw_plant_pick_amiwind)(void);
void (*aw_plant_pick_sound)(void);
int (*aw_plant_hide)(unsigned reference,int hide);
static int plant_row(const focus_row_t *row){
    return row->kind=='C' && (row->action&FOCUS_ACT_PICK) && (row->action&3)==FOCUS_ACT_TAKE &&
           (!aw_plant_pick_amiwind || aw_plant_pick_amiwind());
}
/* a plant the change list holds (rolled, opened or picked) whose contents are gone; an untouched one is never asked,
 * so no levelled list is rolled before the first pick */
static int plant_emptied(unsigned reference){
    aw_container_item_t items[AW_CONTAINER_ITEMS];int first;
    if(!aw_ledger_on || !AW_LedgerContentOf(&aw_ledger,reference,&first))return 0;
    return AW_ContainerContents(reference,items,AW_CONTAINER_ITEMS,NULL)==0;
}
/* shown picked: a room's placement out of the view (an ore rock stays). PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69: outdoors
 * its CHIM pieces go by their 'P' rows (tools/effect_links.py picked_plants), as a taken light's do */
static void plant_hide(focus_row_t *row){
    if(row->hidden || (row->action&FOCUS_ACT_PICK_KEEP) || !plant_row(row))return;
    if(focus_outdoor){if(AW_AreaEffectHide(row->reference,1)>0)row->hidden=1;return;}
    if(aw_plant_hide && aw_plant_hide(row->reference,1))row->hidden=1;
}
/* the plants among rows FIRST .. LAST-1 just read (after focus_respawn: a refilled one holds its contents again) */
static void focus_plants(int first,int last){
    int i;
    for(i=first;i<last;i++){
        focus_row_t *row=&focus_rows[i];
        if(row->kind!='C' || !(row->action&FOCUS_ACT_PICK) || !(row->picked=(unsigned char)plant_emptied(row->reference)))
            continue;
        plant_hide(row);
    }
}
static int plant_pick(focus_row_t *row){
    aw_container_item_t items[AW_CONTAINER_ITEMS];aw_inventory_item_t item;char message[512],line[160];const char *why;
    int n=AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,NULL),i,moved,got=0,refused=-1;
    message[0]=0;
    for(i=0;i<n;i++){
        why="";
        if(!(moved=AW_ContainerTake(row->reference,items[i].id,items[i].count,row->owned,&why))){
            if(strcmp(why,"none") && refused<0)refused=i;
            continue;
        }
        got+=moved;
        if(!AW_InventoryRead(items[i].id,&item) || !item.name[0])continue;
        Q_snprintf(line,sizeof(line),"Picked up %ld %s.",(long)moved,item.name);
        if(strlen(message)+strlen(line)+2>sizeof(message))continue;
        if(message[0])strcat(message,"\n");
        strcat(message,line);
    }
    if(got){
        if(aw_plant_pick_sound)aw_plant_pick_sound();
        if(message[0])AW_UIPickupNotice(message,3);
    }else if(refused>=0)AW_InventoryRefused(row->name,items[refused].id,items[refused].count);
    if(AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,NULL)<=0){row->picked=1;plant_hide(row);}
    return 1;
}
/* LOCKPICK-OPEN-67 (aw_security.c sets it; NULL in the tools' tests: silent): a locked container's use refused, at
 * ORIGIN (the running map's units): the game's "LockedChest" sound (OpenMW 0.53 mwclass/container.cpp 203-207) */
void (*aw_container_locked)(const float *origin);
/* LOCK-TRAP-PROMPT-WORDS-75 (aw_security.h; aw_security.c sets it, NULL in the tools' tests: the sound alone): the
 * player's use refused by the lock, after its sound: a lockpick readied, the list of them, or the line that none is
 * carried (an AmiWind adaptation); never for a script's Activate or the console's open */
void (*aw_container_lock_refused)(unsigned reference);
/* a container that opens (not organic): its strip, or the locked line; 1 when E was used here */
static int container_open(focus_row_t *row){
    static char line[64];char key[FOCUS_ID+1];int far=use_far;int player=use_player;
    use_far=0;   /* TELEKINESIS-EFFECT-73: this use's alone (placed_use sets it; a script's Activate never) */
    use_player=0;
    if(row->kind!='C' || (row->action&3)!=FOCUS_ACT_TAKE)return 0;
    /* LOCKED-CONTAINERS-NEVER-OPEN-67: a locked one opens for its key (unlocked for good, its trap disarmed), in god
     * mode or with dbg doorlocks off (OpenMW 0.53 mwclass/container.cpp Container::activate, rule read) */
    if(container_lock(row)>0 &&
       !(aw_lock_pass && aw_lock_pass(row->reference,AW_AreaContainerKey(row->reference,key,sizeof(key))?key:NULL))){
        if(!line[0] && !hud_setting("sLocked",line,sizeof(line)))strcpy(line,"Locked");
        AW_UISubtitle(row->name,line,3);
        if(aw_container_locked){
            float at[3],shift[3];
            if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
            VectorAdd(row->at,shift,at);aw_container_locked(at);
        }
        if(player && aw_container_lock_refused)aw_container_lock_refused(row->reference);
        return 1;
    }
    if((far && aw_trap_spring_far)?aw_trap_spring_far(row->reference):   /* TELEKINESIS-EFFECT-73: at range */
       (aw_trap_spring && aw_trap_spring(row->reference)))return 1;   /* the trap instead of the strip */
    if(plant_row(row))return plant_pick(row);   /* PLANT-PICK-DIRECT-DEFAULT-69: one press, no window */
    return aw_container_open && aw_container_open(row->reference,row->name,row_owned(row));
}
/* DBG-CONTAINER-AIM-STALE-ROW-75: the row of KIND and REFERENCE in the focus rows as they are now (placed_target
 * rebuilds them through focus_refresh, so an index or a pointer kept across it can name another row) */
static focus_row_t *focus_row_ref(char kind,unsigned reference){
    int i;
    for(i=0;i<focus_count;i++)if(focus_rows[i].kind==kind && focus_rows[i].reference==reference)return &focus_rows[i];
    return NULL;
}
/* DBG-CONTAINER-AIM-NO-SPOT-59: where the line to the target enters its own box (defined after focus_box_of) */
static float own_box_entry(const focus_row_t *row,const vec3_t shift,const vec3_t eye,const vec3_t dir);
/* the player put at SPOT looking YAW PITCH, as aw_view puts him (the use test below reads v_angle) */
static void aim_view(edict_t *p,const vec3_t spot,float yaw,float pitch){
    VectorCopy(spot,p->v.origin);VectorCopy(vec3_origin,p->v.velocity);
    p->v.angles[0]=pitch;p->v.angles[1]=yaw;p->v.angles[2]=0;
    VectorCopy(p->v.angles,p->v.v_angle);
    SV_LinkEdict(p,false);
}
/* aw_placed container [open | aim [N] | take ID [N] | put ID [N] | all] (CELL-CHANGES-59 slice 3,
 * CONTAINER-WINDOW-59): the aimed or nearest container's contents now, its strip opened, the view put in front of it
 * (or the N-th of the room), a take into the inventory (owned: stolen), a put from it; all: every container delta on
 * the world change list. */
void AW_ContainerCommand(void){
    const char *a=Cmd_Argc()>2?Cmd_Argv(2):"";focus_row_t *row;aw_container_item_t items[AW_CONTAINER_ITEMS];
    int n,i,flags,o=0,count;
    /* slice 7: aw_placed container REF ... acts on the container of that reference among this place's rows */
    if(a[0]>='0' && a[0]<='9'){
        unsigned want=(unsigned)strtoul(a,NULL,10);row=NULL;
        if(sv.active && svs.clients && svs.clients[0].edict)focus_refresh(svs.clients[0].edict);
        for(i=0;i<focus_count;i++)if(focus_rows[i].kind=='C' && focus_rows[i].reference==want)row=&focus_rows[i];
        /* PRISON-SHIP-ITEMS-TAKEABLE-65: aim also at a placed item or a named object by its reference (the in-game
         * check of the prison ship's travel lantern, bottles and hammock) */
        if(!row && Cmd_Argc()>3 && !strcmp(Cmd_Argv(3),"aim"))
            for(i=0;i<focus_count;i++)if(focus_rows[i].kind!='A' && focus_rows[i].reference==want)row=&focus_rows[i];
        if(!row){Con_Printf("aw_placed container: no container %u in this room or cell.\n",want);return;}
        o=1;a=Cmd_Argc()>3?Cmd_Argv(3):"";
    }else row=NULL;
    count=Cmd_Argc()>4+o?atoi(Cmd_Argv(4+o)):1;
    if(!strcmp(a,"all")){
        Con_Printf("Container deltas on the world change list: %d\n",aw_ledger.content_count);
        for(i=0;i<aw_ledger.content_count;i++)
            Con_Printf("  container %u: %s %+d\n",(unsigned)aw_ledger.content[i].key,aw_ledger.content[i].item,
                       (int)aw_ledger.content[i].count);
        /* SAVE-STATE-PARITY-73: the copies put in with a state of their own */
        Con_Printf("Own states of copies put in: %d (%lu copies' states not kept: the list's guard or memory)\n",
                   aw_ledger.cstate_count,cstate_lost);
        for(i=0;i<aw_ledger.cstate_count;i++){
            const aw_ledger_cstate_t *s=&aw_ledger.cstate[i];
            Con_Printf("  container %u: %s x%ld",(unsigned)s->key,s->item,(long)s->count);
            if(s->flags&AW_ITEM_CONDITION)Con_Printf(", condition %.0f %%",s->condition*100);
            if(s->flags&AW_ITEM_CHARGE)Con_Printf(", charge %.1f",s->charge);
            Con_Printf("\n");
        }
        return;
    }
    if(!row && !(row=container_row())){Con_Printf("aw_placed container: no container in this room or cell.\n");return;}
    /* CONTAINER-WINDOW-59: open the strip on it (as E would, locks and all) */
    if(!strcmp(a,"open")){
        if(!container_open(row))Con_Printf("aw_placed container: %s does not open here.\n",row->name);
        return;
    }
    /* aim (for in-game checks; noclip on): the eye AW_AIM_EYE (24) units from the row's point (the centre of its box),
     * 12 above it (6, 18, then level where that line is blocked), on a side with a clear line to the point or to the
     * row's own box (AW_AimLineClear) from which the use test (placed_target) takes this row, the player's side first,
     * looking at the point (aw_activate_rules.c AW_AimEye); the player's box where it fits there (a first round), else in
     * noclip. Then the use test is asked again with that view, and "Aimed at" is said only when it takes this row; a
     * miss names the row it takes instead (DBG-CONTAINER-AIM-OUT-OF-REACH-67: the eye stood 40 units out over the floor,
     * 46 to 60 from the point, past the 48-unit reach, and looked 8 above it). The view is set as aw_view sets it; a
     * running idle orbit ends there and keeps it (VIEW-VANITY-UNDOES-SET-VIEW-67). */
    if(!strcmp(a,"aim")){
        static const float lifts[4]={12,6,18,0};
        edict_t *p=svs.clients?svs.clients[0].edict:NULL;
        vec3_t at,shift,eye,spot,from,dir;float yaw=0,pitch=0,dx,dy,len,t,dist,entry;
        int fit,found=0,got,k,l,clear=0;trace_t tr;char want_kind,want_name[FOCUS_NAME_LONG+1];unsigned want_ref;
        focus_row_t *own;
        if(!p || p->v.movetype!=MOVETYPE_NOCLIP){Con_Printf("Enable noclip, then aw_placed container aim [N]\n");return;}
        if(Cmd_Argc()>3+o){   /* the N-th container of the room or cell (0 first), in the table's order */
            int want=atoi(Cmd_Argv(3+o));
            for(i=k=0;i<focus_count;i++)if(focus_rows[i].kind=='C' && k++==want){row=&focus_rows[i];break;}
            if(i==focus_count){Con_Printf("aw_placed container aim: %d containers here.\n",k);return;}
        }
        if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
        VectorAdd(row->at,shift,at);
        /* DBG-CONTAINER-AIM-STALE-ROW-75: the target is kept by its kind and reference (the use test below rebuilds the
         * rows), and the player's own place for the player's side (every stand tried moves him) */
        want_kind=row->kind;want_ref=row->reference;Q_snprintf(want_name,sizeof(want_name),"%s",row->name);
        VectorCopy(p->v.origin,from);
        /* sixteen directions, a sixteenth of a turn apart (no sin/cos: the 68040 lacks them), the player's side first.
         * DBG-CONTAINER-AIM-NO-SPOT-59: a stand is tried when the line to the point is clear up to the target's own box
         * (aw_activate_rules.c AW_AimLineClear: a crate's own collision stops it about 10 units before its centre), and
         * DBG-CONTAINER-AIM-STALE-ROW-75: it is taken only when the use test from there takes the target; before, a side
         * counted when the trace stopped at most 6 units before the point, so outdoors no side passed, and the fallback
         * view on the player's side could put a neighbouring crate under the crosshair (Pelagiad, crate 3832 beside
         * 3830: the use and the take went to 3830) */
        for(fit=1;fit>=0 && !found;fit--){
            dx=from[0]-at[0];dy=from[1]-at[1];len=(float)sqrt(dx*dx+dy*dy);
            if(len<1){dx=1;dy=0;len=1;}
            dx/=len;dy/=len;
            for(k=0;k<16 && !found;k++,t=dx*0.92388f-dy*0.38268f,dy=dx*0.38268f+dy*0.92388f,dx=t)
                for(l=0;l<4 && !found;l++){
                    AW_AimEye(at,dx,dy,lifts[l],eye,&yaw,&pitch);
                    VectorCopy(eye,spot);spot[2]-=p->v.view_ofs[2];
                    if(fit){tr=SV_Move(spot,p->v.mins,p->v.maxs,spot,MOVE_NOMONSTERS,p);if(tr.startsolid || tr.allsolid)continue;}
                    VectorSubtract(at,eye,dir);dist=VectorNormalize(dir);
                    own=focus_row_ref(want_kind,want_ref);
                    entry=own?own_box_entry(own,shift,eye,dir):-1;
                    tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
                    if(!AW_AimLineClear(tr.fraction*dist,dist,entry))continue;    /* a wall or another thing between */
                    clear++;
                    aim_view(p,spot,yaw,pitch);
                    got=placed_target();
                    if(got>=0 && focus_rows[got].kind==want_kind && focus_rows[got].reference==want_ref)found=1+fit;
                }
        }
        if(!found){
            /* DBG-CONTAINER-AIM-NO-SPOT-59: no side from which the use takes it (a basket against a counter, a crate
             * between two others): the player's side, 12 above the point, in noclip, still looking at it; the use test
             * below names what it takes from there; leaving noclip there may need dbg unstuck */
            dx=from[0]-at[0];dy=from[1]-at[1];len=(float)sqrt(dx*dx+dy*dy);
            if(len<1){dx=1;dy=0;len=1;}
            AW_AimEye(at,dx/len,dy/len,12,eye,&yaw,&pitch);VectorCopy(eye,spot);spot[2]-=p->v.view_ofs[2];
            Con_Printf("aw_placed container aim: no side from which the use takes %s (%d stands with a clear line tried); "
                       "placed in noclip on the player's side.\n",want_name,clear);
        }else if(found==1)Con_Printf("aw_placed container aim: the player's box fits nowhere round %s; placed in noclip.\n",
                                     want_name);
        Con_Printf("container at %d %d %d (room shift %d %d %d)\n",(int)at[0],(int)at[1],(int)at[2],(int)shift[0],
                   (int)shift[1],(int)shift[2]);
        aim_view(p,spot,yaw,pitch);   /* the use test below sees the view now; the client is told (fixangle) */
        p->v.fixangle=1;
        got=placed_target();
        if(got>=0 && focus_rows[got].kind==want_kind && focus_rows[got].reference==want_ref)
            Con_Printf("Aimed at %s (%s %u): aw_view %d %d %d %d %d\n",want_name,want_kind=='C'?"container":"object",
                       want_ref,(int)p->v.origin[0],(int)p->v.origin[1],(int)p->v.origin[2],(int)yaw,(int)pitch);
        else if(got>=0)
            Con_Printf("aw_placed container aim: from this view the use goes to row %d (%c %u %s), not to %s %u: aw_view %d "
                       "%d %d %d %d\n",got,focus_rows[got].kind,focus_rows[got].reference,focus_rows[got].name,want_name,
                       want_ref,(int)p->v.origin[0],(int)p->v.origin[1],(int)p->v.origin[2],(int)yaw,(int)pitch);
        else
            Con_Printf("aw_placed container aim: from this view the use takes nothing (%s %u not met within the reach): "
                       "aw_view %d %d %d %d %d\n",want_name,want_ref,(int)p->v.origin[0],(int)p->v.origin[1],
                       (int)p->v.origin[2],(int)yaw,(int)pitch);
        return;
    }
    if((!strcmp(a,"take") || !strcmp(a,"put")) && Cmd_Argc()>3+o){
        const char *id=Cmd_Argv(3+o),*why="";int moved;
        if(!strcmp(a,"take")){
            if(!(moved=AW_ContainerTake(row->reference,id,count,row->owned,&why))){
                Con_Printf("aw_placed container: %s not taken (%s).\n",id,why);return;}
            Con_Printf("Took %d %s from %s (container %u)%s.\n",moved,id,row->name,row->reference,row_owned(row)?", stolen":"");
        }else{
            if(!AW_ContainerPut(row->reference,id,count,&why)){Con_Printf("aw_placed container: %s not put (%s).\n",id,why);return;}
            Con_Printf("Put %d %s into %s (container %u).\n",count,id,row->name,row->reference);
        }
    }
    n=AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,&flags);
    Con_Printf("Container %u, %s%s: %d kinds of item%s%s%s, lock %d\n",row->reference,row->name,
               !row->owned?"":row_owned(row)?" (owned)":" (owned, the player's to take now)",
               n<0?0:n,flags&1?", a merchant's restocking entry":"",flags&2?", a levelled list left as the data has it":"",
               flags&4?", organic (harvested)":"",container_lock(row));
    for(i=0;i<n;i++)Con_Printf("  %s %d (change %+d)%s\n",items[i].id,items[i].count,
                               AW_LedgerContentDelta(&aw_ledger,row->reference,items[i].id),
                               container_restocks(row->reference,items[i].id)?", restocks":"");
    if(n>=0){
        aw_refs_t *r=AW_PlacedRefs();uint32_t refs_flags=0;
        if(r && AW_RefsFind(r,row->reference,NULL,&refs_flags))
            Con_Printf("  %s; game hours now %.1f\n",refs_flags&AW_REFS_RESPAWN?
                       "its record is flagged Respawn: it refills when its place is entered iMonthsToRespawn months after the place's last refill":
                       "its record does not respawn: it never refills",AW_LedgerGameHours());
    }
}
/* CELL-CHANGES-59 slice 7: the build's reference identity table, focus.awf's last section (aw_ledger.h AWI1, after
 * the AWC1 contents list); opened on first use and kept open (one file handle; the block index resident, one block
 * of rows read per lookup outside the block in hand). */
static aw_refs_t refs;
static int refs_tried;
static FILE *refs_file;
static long refs_base;
static int refs_read(void *context,long at,void *out,long bytes){
    (void)context;
    return !refs_file || fseek(refs_file,refs_base+at,SEEK_SET) || fread(out,1,(size_t)bytes,refs_file)!=(size_t)bytes;
}
aw_refs_t *AW_PlacedRefs(void){
    long base,at,end;unsigned long rooms,n,pool,items;byte b[12];
    if(refs_tried)return refs.read?&refs:NULL;
    refs_tried=1;
    if(!(refs_file=focus_open_buffered(&base,&rooms,1)))return NULL;   /* random reads only (refs_read) */
    end=base+focus_length;refs_base=base;
    /* after the rows: the owners list (AWO1), the contents list (AWC1), then the table */
    if(!focus_owners || !rooms || fseek(refs_file,base+8+(long)(rooms-1)*12,SEEK_SET) || fread(b,1,12,refs_file)!=12)goto none;
    at=base+8+(long)rooms*12+(long)(focus_u32(b+4)+focus_u32(b+8))*FOCUS_ROW2;
    if(at+8>end || fseek(refs_file,at,SEEK_SET) || fread(b,1,8,refs_file)!=8 || memcmp(b,"AWO1",4) || (n=focus_u32(b+4))>1048576 ||
       at+12+(long)n*8>end || fseek(refs_file,at+8+(long)n*8,SEEK_SET) || fread(b,1,4,refs_file)!=4 || (pool=focus_u32(b))>65536)goto none;
    at+=12+(long)n*8+(long)pool;
    if(at+8>end || fseek(refs_file,at,SEEK_SET) || fread(b,1,8,refs_file)!=8 || memcmp(b,"AWC1",4) || (n=focus_u32(b+4))>1048576 ||
       at+12+(long)n*12>end || fseek(refs_file,at+8+(long)n*12,SEEK_SET) || fread(b,1,4,refs_file)!=4 ||
       (items=focus_u32(b))>4194304)goto none;
    at+=12+(long)n*12+(long)items*36;
    if(at<end && AW_RefsOpen(&refs,refs_read,NULL,at-base,end-base)){
        Con_Printf("Reference identity table: %lu references of %d content files (respawn: %d months, corpses %.0f / %.0f hours)\n",
                   (unsigned long)refs.rows,refs.file_count,refs.respawn.months,refs.respawn.respawn_delay,refs.respawn.clear_delay);
        return &refs;
    }
none:
    Con_Printf("No reference identity table in focus.awf: no respawn by record flags, a save of other game data is refused.\n");
    fclose(refs_file);refs_file=NULL;memset(&refs,0,sizeof(refs));
    return NULL;
}
/* the game hours now: the clock's saved globals (aw_clock.c), 0 before it runs */
float AW_LedgerGameHours(void){
    if(AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ready")!=1)return 0;
    return AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:days")*24.0f+
           AW_StateGet(&aw_state,AW_GLOBAL,"amiwind:clock:ms")/3600000.0f;
}
static int refs_lookup(void *context,uint32_t key,uint32_t *record){
    return AW_RefsFind((aw_refs_t *)context,key,record,NULL);
}
static int item_known(void *context,const char *id){
    aw_inventory_item_t item;(void)context;
    return id && id[0] && (id[0]=='*' || AW_InventoryRead(id,&item));   /* '*': LEVELLED_MARK, RESTOCK_MARK */
}
/* A save is written: the record hash of every reference the list names, and the content files (aw_save.c). */
/* SAVE-EXPORT-FAILURE-ACCEPTED-65: 1 done (or no table: nothing to name), 0 memory refused the idents (the save is
 * refused: a migrated load could not check what the changes name) */
int AW_PlacedIdentRefresh(aw_ledger_t *l){
    aw_refs_t *r=AW_PlacedRefs();
    if(!r)return 1;
    if(!AW_LedgerIdentRefresh(l,refs_lookup,r))return 0;
    AW_LedgerFilesSet(l,r->file,r->file_count);
    return 1;
}
/* A save of other game data is loaded (aw_save.c): its list migrated (aw_ledger.h AW_LedgerMigrate); -1 no table here
 * (the save is refused), else the changes dropped. */
long AW_PlacedMigrate(aw_ledger_t *l,void *dropped){
    aw_refs_t *r=AW_PlacedRefs();
    if(!r)return -1;
    return (long)AW_LedgerMigrate(l,r->file,r->file_count,refs_lookup,r,item_known,(aw_ledger_dropped_t *)dropped);
}
/* The refill flag of a placed reference (AW_REFS_RESPAWN, AW_REFS_LEVELLED; 0 none or unknown) for aw_actors.c. */
uint32_t AW_PlacedRefFlags(uint32_t key){
    aw_refs_t *r=AW_PlacedRefs();uint32_t flags=0;
    return r && AW_RefsFind(r,key,NULL,&flags)?flags:0;
}
/* A place's rows were read (rows FIRST .. LAST-1 of focus_rows, the table KEY): when its respawning containers are
 * due (aw_ledger.h AW_LedgerRespawnPlace), the deltas of each container of the place whose record is flagged Respawn
 * go: it holds what the game data gives it again (OpenMW 0.51 CellStore::respawn, Container::respawn). */
static void focus_respawn(unsigned long key,int first,int last){
    aw_refs_t *r;int at,i,k;int32_t where;uint32_t flags;
    if(!aw_ledger_on || !(r=AW_PlacedRefs()))return;
    if(key&0x80000000ul){
        int gx=(int)((key>>12)&0xFFF)-FOCUS_GRID_BIAS,gy=(int)(key&0xFFF)-FOCUS_GRID_BIAS;
        at=AW_AT_CELL;where=(int32_t)(((uint32_t)(gx&0xFFFF)<<16)|(uint32_t)(gy&0xFFFF));
    }else{at=AW_AT_ROOM;where=(int32_t)key;}
    if(!AW_LedgerRespawnPlace(&aw_ledger,at,where,AW_LedgerGameHours(),r->respawn.months))return;
    aw_ledger_events.places++;
    for(i=first;i<last;i++){
        if(focus_rows[i].kind!='C' || !AW_LedgerContentOf(&aw_ledger,focus_rows[i].reference,&k))continue;
        flags=0;
        /* AREA-TABLES-59: the area's container record says whether its record respawns (no table search) */
        {int c=AW_AreaContainerFlags(focus_rows[i].reference);
         if(c>=0){if(!(c&16))continue;}
         else if(!AW_RefsFind(r,focus_rows[i].reference,NULL,&flags) || !(flags&AW_REFS_RESPAWN))continue;}
        if(AW_LedgerContentDrop(&aw_ledger,focus_rows[i].reference)){
            aw_ledger_events.containers++;
            Con_Printf("Respawn: %s (container %u) holds its game-data contents again.\n",focus_rows[i].name,
                       focus_rows[i].reference);
            /* PLANT-PICKED-OUTDOOR-STAYS-DRAWN-69: a refilled plant outdoors is drawn again (its pieces may still be
             * hidden in a frame that stayed loaded), unless a script has it disabled */
            if(at==AW_AT_CELL && (focus_rows[i].action&FOCUS_ACT_PICK) && !AW_ObjectDisabled(focus_rows[i].reference)){
                AW_AreaEffectHide(focus_rows[i].reference,0);focus_rows[i].hidden=0;focus_rows[i].picked=0;
            }
        }
    }
}
/* WORLD-OBJECT-PLACEMENT-59: the items the original placed in a room or an exterior cell, drawn by reference to the
 * shared item model table (progs/items/placed.awp, tools/prepare_item_models.py pack_placed). Only focus rows the map
 * does not draw itself get one (a CHIM room's own placement or a compiled room's edict stay theirs), so the aim box,
 * E and the object state (taken or disabled: not drawn) work on them as on any placed item. The list is read here
 * with the focus rows; the drawing (client entities, the per-level model room) is aw_placed.c, reached through
 * aw_placed_admit (NULL: nothing drawn, as in the tools' tests). */
/* Map units <-> the original game's coordinates outdoors: an open-world region map, else the loaded CHIM frame (the
 * shared conversion, aw_world.c: the region table first, then the frame; CHIM-FRAME-SOURCE-CONVERSION-59). */
static int focus_to_source(const float *local,float *game){
    return AW_WorldToSource(sv.name,local,game);
}
static int focus_to_local(const float *game,float *local){
    return AW_SourceToWorld(sv.name,game,local);
}
/* CELL-CHANGES-59 (aw_ledger.h): the place of a map position for the world change list. Outdoors (an open-world
 * region or the loaded CHIM frame: one rule for every frame) the exterior cell and the original's game units, so any
 * map that shows the spot finds it; in a numbered room the room and the room's own game units (the map's quarter
 * scale and shift taken off, the scripts' rule); else the scene id and map units. */
int AW_PlacedWhere(const float *local,int *at,int32_t *where,float *game){
    float g[3];long room;int scene,i;vec3_t shift;
    if(focus_to_source(local,g)){
        int cx=(int)floor(g[0]/FOCUS_CELL),cy=(int)floor(g[1]/FOCUS_CELL);
        if(cx<-1024 || cx>1024 || cy<-1024 || cy>1024)return 0;
        *at=AW_AT_CELL;*where=(int32_t)(((uint32_t)(cx&0xffff)<<16)|(uint32_t)(cy&0xffff));
        if(game)VectorCopy(g,game);
        return 1;
    }
    if((room=focus_room())>0){
        AW_MwscriptRoomShift(shift);
        *at=AW_AT_ROOM;*where=(int32_t)room;
        if(game)for(i=0;i<3;i++)game[i]=(local[i]-shift[i])*4;
        return 1;
    }
    if((scene=AW_MapId(sv.name))>=0 && scene<=0xFFFF){*at=AW_AT_SCENE;*where=scene;if(game)VectorCopy(local,game);return 1;}
    return 0;
}
/* The other way: a row's position on this map, 0 when its place is not on this map (outdoors: the spot converts and
 * lies inside this map's world, not in its solid outside). */
int AW_PlacedLocal(int at,int32_t where,const float *game,float *local){
    long room;vec3_t shift;int i;
    switch(at){
    case AW_AT_CELL:
        if(!focus_to_local(game,local))return 0;
        for(i=0;i<3;i++)if(!(local[i]>-32000 && local[i]<32000))return 0;
        return SV_PointContents(local)!=CONTENTS_SOLID;
    case AW_AT_ROOM:
        if((room=focus_room())<=0 || room!=where)return 0;
        AW_MwscriptRoomShift(shift);
        for(i=0;i<3;i++)local[i]=game[i]*.25f+shift[i];
        return 1;
    case AW_AT_SCENE:
        if(where!=AW_MapId(sv.name))return 0;
        VectorCopy(game,local);
        return 1;
    }
    return 0;
}
#define PLACED_ROW 48
#define PLACED_FILE "progs/items/placed.awp"
int (*aw_placed_begin)(void);
int (*aw_placed_admit)(unsigned reference,const char *stem,const float local[3],const float angles[3],float scale);
float (*aw_placed_ray)(int drawn,const float *eye,const float *dir);
float (*aw_room_ray)(unsigned reference,const float *eye,const float *dir);
/* What the last read of the list saw (aw_placed status): keys read, rows, rows without an item row in the focus table,
 * rows the map draws itself, rows outside this map, rows offered. */
static int placed_seen[6];
void AW_PlacedReadStats(int out[6]){memcpy(out,placed_seen,sizeof(placed_seen));out[0]=focus_outdoor?-out[0]:out[0];}
/* One key's rows, each offered when its reference is an item row of the focus table that nothing draws; the rows the
 * drawn list refused. Searched in the file F (a room; outdoors a cell the cache below cannot hold), or with MEM set
 * its N rows from memory as they lie in the file (CHIM-CROSSING-SLUGGISH-43: the outdoor cache below). */
static int placed_read_key(FILE *f,long base,unsigned long keys,long length,unsigned long key,const byte *mem,int n){
    byte head[16],row[PLACED_ROW];int lo,hi,mid,i,j,k,refused=0;unsigned long number,first=0,rows=0,bits;
    if(mem)rows=n>0?(unsigned long)n:0;
    else for(lo=0,hi=(int)keys-1;lo<=hi;){
        mid=(lo+hi)/2;
        if(fseek(f,base+8+mid*16L,SEEK_SET) || fread(head,1,16,f)!=16)return 0;
        number=focus_u32(head);
        if(number==key){first=focus_u32(head+4);rows=focus_u32(head+8);break;}
        if(number<key)lo=mid+1;else hi=mid-1;
    }
    if(!rows || rows>FOCUS_ROWS)return 0;
    if(!mem && (8+keys*16+(first+rows)*PLACED_ROW>(unsigned long)length ||
                fseek(f,base+8+(long)keys*16+(long)first*PLACED_ROW,SEEK_SET)))return 0;
    placed_seen[0]++;placed_seen[1]+=(int)rows;
    for(i=0;i<(int)rows;i++){
        unsigned reference;float v[6],scale;vec3_t local;char stem[17];
        if(mem)memcpy(row,mem+(long)i*PLACED_ROW,PLACED_ROW);
        else if(fread(row,1,PLACED_ROW,f)!=PLACED_ROW)break;
        reference=(unsigned)focus_u32(row);
        for(j=0;j<focus_count;j++)if(focus_rows[j].kind=='I' && focus_rows[j].reference==reference)break;
        /* indoors only an item the room does not draw (edict set by focus_load); outdoors every item row */
        if(j==focus_count){placed_seen[2]++;continue;}
        if(focus_rows[j].drawn || focus_rows[j].live || (!focus_outdoor && !focus_rows[j].edict)){placed_seen[3]++;continue;}
        for(k=0;k<6;k++){bits=focus_u32(row+8+4*k);memcpy(&v[k],&bits,4);}
        /* CELL-CHANGES-59: a placed item the world change list says was moved lies where it was left */
        if(aw_ledger_on && (k=AW_LedgerFind(&aw_ledger,reference))>=0 &&
           (aw_ledger.row[k].fields&AW_LEDGER_MOVED) && aw_ledger.row[k].extra){
            VectorCopy(aw_ledger.row[k].extra->position,v);v[4]=aw_ledger.row[k].extra->yaw;
        }
        scale=(float)(row[6]|(row[7]<<8))/(float)(1<<12);       /* twelve fraction bits (pack_placed) */
        if(!(scale>0) || !(v[0]==v[0] && v[1]==v[1] && v[2]==v[2]))continue;
        if(!focus_outdoor)VectorScale(v,.25f,local);
        else if(!focus_to_local(v,local)){placed_seen[4]++;continue;}
        placed_seen[5]++;
        memcpy(stem,row+32,16);stem[16]=0;
        if((k=aw_placed_admit(reference,stem,local,v+3,scale))<=0){refused++;continue;}
        focus_rows[j].drawn=(short)k;focus_rows[j].edict=0;
    }
    return refused;
}
/* CHIM-CROSSING-SLUGGISH-43: outdoors the list's exterior keys stay in memory (12 bytes a key: the key, its first row,
 * its rows; read once with the first outdoor map, at most PLACED_HEADS keys: 87 keys, 1,044 bytes on the v0.0.72 world)
 * and the rows of the cells around the player in a small cache (PLACED_CELLS cells, at most PLACED_CACHE_BYTES, the
 * least recently used cell out), filled by the read-ahead before a crossing (area_ahead) and by a load that misses. A
 * crossing then opens no file for them; a cell without a key has no row and costs nothing. Before, every crossing
 * opened the list and searched its index on disk for each of the nine cells (33 to 118 ms in the v0.0.72-dev4
 * sessions). */
#define PLACED_HEADS 1024
#define PLACED_CELLS 16
#define PLACED_CACHE_BYTES (16*1024L)
typedef struct {unsigned long key;int rows;byte *data;unsigned long used;} placed_cell_t;
static placed_cell_t placed_cells[PLACED_CELLS];static unsigned long placed_clock,placed_keys_all,placed_misses;
static byte *placed_heads;static int placed_head_n,placed_heads_tried;static long placed_length;
/* the list opened at its index (a small buffer: a cell's rows are one read): the file, its base and key count */
static FILE *placed_open(long *base,unsigned long *keys){
    FILE *f=NULL;byte head[8];int length;
    com_fopen_buffer=FOCUS_LOOKUP_BUFFER;
    length=COM_FOpenFile(PLACED_FILE,&f);
    com_fopen_buffer=0;
    if(!f)return NULL;
    *base=ftell(f);
    if(length<8 || fread(head,1,8,f)!=8 || memcmp(head,"AWP1",4) || (*keys=focus_u32(head+4))>65535 ||
       8+*keys*16>(unsigned long)length){fclose(f);return NULL;}
    placed_keys_all=*keys;placed_length=length;
    return f;
}
/* the exterior keys into memory, once: the index read whole (19 KB on the v0.0.72 world), its exterior keys kept */
static void placed_heads_load(void){
    FILE *f;long base;unsigned long keys,i,n=0;byte *index;
    if(placed_heads_tried)return;
    placed_heads_tried=1;
    if(!(f=placed_open(&base,&keys)))return;
    if((index=(byte *)AW_TryMalloc((int)(keys*16+1)))!=NULL && fread(index,1,keys*16,f)==keys*16){
        for(i=0;i<keys;i++)if(focus_u32(index+i*16)&0x80000000ul)n++;
        if(n<=PLACED_HEADS && (placed_heads=(byte *)AW_TryMalloc((int)(n*12+1)))!=NULL){
            for(i=0,n=0;i<keys;i++)if(focus_u32(index+i*16)&0x80000000ul)memcpy(placed_heads+12*n++,index+i*16,12);
            placed_head_n=(int)n;
        }
    }
    if(index)free(index);
    fclose(f);
}
/* the resident key of exterior cell KEY (key, first row, rows), NULL when the list has no row there */
static const byte *placed_head(unsigned long key){
    int lo=0,hi=placed_head_n-1,mid;
    while(lo<=hi){
        mid=(lo+hi)/2;
        if(focus_u32(placed_heads+mid*12)==key)return placed_heads+mid*12;
        if(focus_u32(placed_heads+mid*12)<key)lo=mid+1;else hi=mid-1;
    }
    return NULL;
}
static placed_cell_t *placed_cached(unsigned long key){
    int i;
    for(i=0;i<PLACED_CELLS;i++)if(placed_cells[i].data && placed_cells[i].key==key){placed_cells[i].used=++placed_clock;return &placed_cells[i];}
    return NULL;
}
/* the rows of exterior cell KEY read from F (placed_open's) into the cache: one seek, one read; 1 read */
static int placed_cell_read(FILE *f,long base,unsigned long key){
    const byte *h=placed_head(key);unsigned long first,rows;long bytes,total;int i,slot;byte *data;
    if(!h || !(rows=focus_u32(h+8)))return 0;
    first=focus_u32(h+4);bytes=(long)rows*PLACED_ROW;
    if(rows>FOCUS_ROWS || bytes>PLACED_CACHE_BYTES ||
       8+placed_keys_all*16+(first+rows)*PLACED_ROW>(unsigned long)placed_length)return 0;
    for(;;){      /* room: the least recently used cells out until the cache's bytes allow it */
        for(total=0,slot=-1,i=0;i<PLACED_CELLS;i++){
            if(placed_cells[i].data)total+=(long)placed_cells[i].rows*PLACED_ROW;
            else if(slot<0)slot=i;
        }
        if(slot>=0 && total+bytes<=PLACED_CACHE_BYTES)break;
        for(slot=-1,i=0;i<PLACED_CELLS;i++)
            if(placed_cells[i].data && (slot<0 || placed_cells[i].used<placed_cells[slot].used))slot=i;
        if(slot<0)return 0;
        free(placed_cells[slot].data);memset(&placed_cells[slot],0,sizeof(placed_cells[slot]));
    }
    if(!(data=(byte *)AW_TryMalloc((int)bytes)))return 0;
    if(fseek(f,base+8+(long)placed_keys_all*16+(long)first*PLACED_ROW,SEEK_SET) ||
       fread(data,1,(size_t)bytes,f)!=(size_t)bytes){free(data);return 0;}
    placed_cells[slot].key=key;placed_cells[slot].rows=(int)rows;placed_cells[slot].data=data;
    placed_cells[slot].used=++placed_clock;
    return 1;
}
/* After focus_load (the rows in this map's units): the placed items of the room, or of the 3 x 3 exterior cells. */
static void placed_load(void){
    FILE *f=NULL;byte head[8];long base=0,room;unsigned long keys=0;int length,dx,dy,j,refused=0;
    for(j=0;j<focus_count;j++)focus_rows[j].drawn=0;
    memset(placed_seen,0,sizeof(placed_seen));
    if(!aw_placed_begin || !aw_placed_admit || !aw_placed_begin() || !focus_count)return;
    if(focus_outdoor){
        /* CHIM-CROSSING-SLUGGISH-43: the cells' rows from memory; a cell not cached is read now (the file opened once
         * for them), one the cache cannot hold searched in the file as before */
        placed_heads_load();
        for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++){
            unsigned long key=focus_exterior_key(focus_gx+dx,focus_gy+dy);const placed_cell_t *c=NULL;
            if(placed_heads && !placed_head(key))continue;          /* no row in that cell */
            if(placed_heads && !(c=placed_cached(key))){
                if(!f && !(f=placed_open(&base,&keys)))goto done;
                placed_misses++;
                if(placed_cell_read(f,base,key))c=placed_cached(key);
            }
            if(c){refused+=placed_read_key(NULL,0,0,0,key,c->data,c->rows);continue;}
            if(!f && !(f=placed_open(&base,&keys)))goto done;
            refused+=placed_read_key(f,base,keys,placed_length,key,NULL,0);
        }
     done:
        if(f)fclose(f);
        if(refused)Con_Printf("Placed items: %d not drawn (their models do not fit the level's room of %d).\n",refused,AW_PLACED_MODELS);
        return;
    }
    length=COM_FOpenFile(PLACED_FILE,&f);
    if(!f)return;
    base=ftell(f);
    if(length<8 || fread(head,1,8,f)!=8 || memcmp(head,"AWP1",4) || (keys=focus_u32(head+4))>65535 ||
       8+keys*16>(unsigned long)length){fclose(f);Con_Printf("Placed items: %s is not a list this engine reads.\n",PLACED_FILE);return;}
    if((room=focus_room())!=0)refused=placed_read_key(f,base,keys,length,(unsigned long)room,NULL,0);
    fclose(f);
    if(refused)Con_Printf("Placed items: %d not drawn (their models do not fit the level's room of %d).\n",refused,AW_PLACED_MODELS);
}
static void focus_refresh(const edict_t *p);
static void area_ahead_frame(const edict_t *p);
/* aw_placed.c, once per client frame: the focus table (and with it the placed list) read again on a new map or a new
 * exterior cell; outdoors in the same cell the read-ahead (CHIM-CROSSING-SLUGGISH-43); 1 outdoors (no room shift). */
int AW_PlacedRefresh(void){
    if(sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict){
        focus_refresh(svs.clients[0].edict);
        area_ahead_frame(svs.clients[0].edict);
    }
    return focus_outdoor;
}
/* AMBIENT-WALK-PER-AREA-60: the place's area keys (the room, or the 3 x 3 exterior cells), for the other per-area
 * tables (aw_ambient.c); the generation moves with every place read */
static unsigned long place_keys[AREA_MAX],place_gen;static int place_n;static model_t *place_world;
int AW_AreaPlaceKeys(unsigned long *keys,int max,unsigned long *generation){
    int i;
    if(place_world!=sv.worldmodel || !place_world)return -1;     /* this map's place not read yet */
    for(i=0;i<place_n && i<max;i++)keys[i]=place_keys[i];
    *generation=place_gen;
    return i;
}
/* ROOM-AIM-ROWS-OUTDOORS-AFTER-COURTYARD-68: every server spawn (sv_main.c SV_SpawnServer: a door, a map change, a load,
 * the same map spawned again) leaves the focus table and the place's keys belonging to no map, so the new map's first
 * client frame reads its own (focus_refresh), a room's rows in a room and the 3 x 3 cells' outdoors. The world model's
 * slot alone does not tell a new map: once the session has loaded as many models as the model table's static base
 * (model.c Mod_FindName, ENGINE-MODEL-TABLE-58), a world of another name takes an unreferenced slot, often the one the
 * last world had. Back in the census office's back room from the courtyard the room got the courtyard's slot, and the
 * use key kept the town's 381 outdoor rows: the room's items had no focus row. Declared here and by its caller, not
 * in a header a CHIM stage keys. */
void AW_FocusServerReset(void);
void AW_FocusServerReset(void){focus_world=NULL;place_world=NULL;}
/* CHIM-CROSSING-SLUGGISH-43: the carried kinds as one number at the last pass over their records (every load that is
 * not an outdoor crossing makes that pass: a map's first load, a room, a save loaded) */
static unsigned long carried_last;
/* the carried kinds (their rows and ids) folded into one number: a crossing that sees the same number reads no record */
static unsigned long carried_signature(void){
    unsigned long h=2166136261ul;int i;
    for(i=0;i<AW_ItemCount(&aw_state);i++)if(AW_ITEM_ROW(&aw_state,i)->value>0){
        h=((h^area_name_hash(AW_ITEM_ID(&aw_state,i)))*16777619ul)&0xFFFFFFFFul;
        h=((h^(unsigned long)i)*16777619ul)&0xFFFFFFFFul;
    }
    return h;
}
/* every carried row weighed from its record (carried_warm, AW_ItemsWeigh): a crossing has nothing to read for them */
static int carried_weighed(void){
    int i;
    for(i=0;i<AW_ItemCount(&aw_state);i++){
        const aw_item_row_t *r=AW_ITEM_ROW(&aw_state,i);
        if(r->value>0 && !(AW_ITEM_FLAGS(r)&AW_ITEM_WEIGHED))return 0;
    }
    return 1;
}
/* STATS-GYM-73 (aw_gym.c sets it; NULL elsewhere): a map with no cell number (the gym) gives its own rows, focus.awf's
 * 96-byte rows in this map's own units (never scaled as a room's), at most MAX; the count. A brush of the map carrying a
 * row's reference (aw_ref) makes it aimed where the view ray meets that brush, as a compiled room's container
 * (CONTAINER-BRUSH-ROWS-67). */
int (*aw_focus_own_rows)(unsigned char *rows,int max);
#define FOCUS_OWN_ROWS 4
static void focus_own_rows(void){
    unsigned char raw[FOCUS_OWN_ROWS*FOCUS_ROW2];int n,i,j;edict_t *e;eval_t *v;
    if(!aw_focus_own_rows || (n=aw_focus_own_rows(raw,FOCUS_OWN_ROWS))<=0)return;
    if(!focus_rows && !(focus_rows=(focus_row_t *)AW_TryMalloc(FOCUS_ROWS*sizeof(focus_row_t))))return;
    for(j=0;j<n && j<FOCUS_OWN_ROWS;j++)focus_add_row(raw+j*FOCUS_ROW2);
    for(j=0;j<focus_count;j++){focus_rows[j].live=0;focus_rows[j].drawn=0;}
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free)continue;
        v=GetEdictFieldValue(e,"aw_ref");if(!v || v->_float<=0)continue;
        for(j=0;j<focus_count;j++)if(focus_rows[j].reference==(unsigned)v->_float)focus_rows[j].live=1;
    }
}
static void focus_load(void){
    FILE *f=NULL;long base,room=0;int i,j,dx,dy,ok=1;
    unsigned long rooms;edict_t *e;eval_t *v;vec3_t game,local;
    /* CHIM-CROSSING-SLUGGISH-43: an outdoor crossing (focus_refresh: the same map, outdoors, another cell) */
    int crossing=focus_world==sv.worldmodel && focus_world && focus_outdoor;
    focus_world=sv.worldmodel;focus_count=0;focus_outdoor=0;focus_boards=0;focus_door_count=0;
    AW_ContainerRelease();    /* CONTAINER-STRIP-TAKE-STALL-59: a held container belongs to the place it was read in */
    if(aw_placed_begin)aw_placed_begin();      /* a new map or cell: nothing drawn until the list is read again */
    if(svs.clients && svs.clients[0].edict && focus_to_source(svs.clients[0].edict->v.origin,game)){
        focus_outdoor=1;focus_gx=(int)floor(game[0]/FOCUS_CELL);focus_gy=(int)floor(game[1]/FOCUS_CELL);
    }else if(!(room=focus_room())){focus_own_rows();return;}   /* STATS-GYM-73: a test map's own rows, else none */
    place_n=0;place_gen++;place_world=sv.worldmodel;
    if(!focus_outdoor)place_keys[place_n++]=(unsigned long)room;
    else for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++)place_keys[place_n++]=focus_exterior_key(focus_gx+dx,focus_gy+dy);
    if(!focus_rows && !(focus_rows=(focus_row_t *)AW_TryMalloc(FOCUS_ROWS*sizeof(focus_row_t))))return;
    /* PLANT-BOX-AIM-69: the box table with the rows, once (55,296 bytes); without it no boxes, said once */
    if(!focus_board_axis && !(focus_board_axis=(float (*)[3][3])AW_TryMalloc(FOCUS_BOARDS*sizeof(*focus_board_axis))))
        {static int said;if(!said++)Con_Printf("Focus: no memory for the %d boxes table; boards are not aimed at\n",FOCUS_BOARDS);}
    if(area_ready()){
        /* AREA-TABLES-59: the place's area tables (the room, or the 3 x 3 exterior cells) loaded with it: one seek and
         * one read an area (already loaded ones kept), the rows taken from them; then every lookup in play reads them */
        unsigned long keys[AREA_MAX];int n=0,k;
        if(!focus_outdoor)keys[n++]=(unsigned long)room;
        else for(dx=-1;dx<=1;dx++)for(dy=-1;dy<=1;dy++)keys[n++]=focus_exterior_key(focus_gx+dx,focus_gy+dy);
        area_loading=1;
        area_set(keys,n);
        for(k=0;k<n;k++){
            const area_t *a=area_of_key(keys[k]);int was=focus_count;
            if(!a)continue;
            for(j=0;j<a->rows;j++)focus_add_row(a->row+j*FOCUS_ROW2);
            focus_respawn(keys[k],was,focus_count);
            focus_plants(was,focus_count);     /* PLANT-PICK-DIRECT-DEFAULT-69 */
        }
        /* the carried items' records into memory now (the inventory, the strip's other side, the HUD): read at the
         * load, never in play */
        /* INVENTORY-ORIGINAL-LIMITS-61: in one go (AW_InventoryCarried: memory first, one pass over the file for many
         * misses); each record weighs its row (ENCUMBRANCE-INCOMPLETE-61); the pictures of the first PIC_CACHE kinds.
         * CHIM-CROSSING-SLUGGISH-43: an outdoor crossing reads no record when every carried row is weighed already, or
         * the carried kinds are those of the last pass (with more than CARRIED_SEARCHES kinds the pass read items.awi,
         * about 1.7 MB, at every crossing); its pictures come from memory or wait for the read-ahead (pic_warm) */
        {unsigned long sig=carried_signature();
         if(!crossing || (!carried_weighed() && sig!=carried_last)){AW_InventoryCarried(carried_warm,NULL);carried_last=sig;}
         else carried_skipped++;}
        pic_warm_carried(!crossing || !aw_area_ahead,0);  /* with the read-ahead off, read at the crossing as before */
        /* the carried weight summed again exactly from those weights */
        AW_ItemsWeigh(&aw_state);
        /* ACTOR-STATS-ALL-61: every placed actor's live record from its area's stat block. A room: all of them in this
         * same loading step, before the room is shown. Outdoors (the engine_chim_design rule of thumb 7, staggered): the
         * cells' actors are queued and made STATS_PER_FRAME a frame (stats_drain), so a crossing never makes them all
         * in one frame; an actor that is asked for sooner gets its own block at once (aw_actor_stats_source). */
        {double t1=Sys_FloatTime();int made=0,blocks=0;
         stats_q_n=0;
         if(aw_area_actor_make && aw_area_actor_make(0,-1,NULL,0,0,NULL,0)>=0)    /* on and the actor record open */
             for(k=0;k<n;k++){
                 const area_t *a=area_of_key(keys[k]);
                 if(!a || !a->stats)continue;
                 for(j=0;j<a->rows;j++){
                     const byte *r=a->row+j*FOCUS_ROW2;
                     if(!row_entry(r) || row_actb(r)<0)continue;
                     blocks++;
                     if(!focus_outdoor)made+=stats_fill_row(a,j);
                     else if(stats_q_n<STATS_QUEUE){stats_queue[stats_q_n].key=keys[k];stats_queue[stats_q_n].row=(unsigned short)j;stats_q_n++;}
                 }
             }
         stats_q_at=0;
         stats_fill_seconds=Sys_FloatTime()-t1;stats_fill_made=made;stats_fill_blocks=blocks;}
        area_loading=0;
        AW_AreaEffectsApply();      /* TAKEN-LIGHT-FLAME-61: what a taken light takes with it, outdoors too */
        Con_Printf("Area tables: %d areas, %lu bytes read in %d ms (%d rows); actor stats: %d of %d live records in "
                   "%.2f ms\n",area_last_count,area_last_bytes,(int)(area_last_seconds*1000),focus_count,
                   stats_fill_made,stats_fill_blocks,stats_fill_seconds*1000.0);
    }else{
        if(!(f=focus_open(&base,&rooms)))return;
        /* CELL-CHANGES-59 slice 7: each place read is a place loaded: its respawning containers refill when due */
        if(!focus_outdoor){int was=focus_count;ok=focus_read_key(f,base,rooms,(unsigned long)room);
            if(ok){focus_respawn((unsigned long)room,was,focus_count);focus_plants(was,focus_count);}}
        else for(dx=-1;dx<=1 && ok;dx++)for(dy=-1;dy<=1 && ok;dy++){
            unsigned long key=focus_exterior_key(focus_gx+dx,focus_gy+dy);int was=focus_count;
            ok=focus_read_key(f,base,rooms,key);
            if(ok)focus_respawn(key,was,focus_count);
            if(ok)focus_plants(was,focus_count);
        }
        fclose(f);
    }
    if(!ok){focus_count=0;return;}
    /* to this map's units: outdoors the map's own origin, a room a quarter scale (its shift is added when aimed) */
    for(j=0;j<focus_count;j++){
        focus_row_t *row=&focus_rows[j];
        /* SIGNPOST-NAMES-MISSING-65: a board's half axes into map units the same way (outdoors each axis end mapped
         * and the centre taken off, so the map's own transform turns the box with it) */
        if((row->kind=='N' && row->value>=0 && row->value<focus_boards) ||
           (row->kind=='C' && row->box>=0 && row->box<focus_boards)){       /* OUTDOOR-CONTAINER-AIM-66 too */
            float (*axis)[3]=focus_board_axis[row->kind=='N'?row->value:row->box];int k;vec3_t end,there;
            if(!focus_outdoor)for(k=0;k<3;k++)VectorScale(axis[k],.25f,axis[k]);
            else if(focus_to_local(row->at,local))for(k=0;k<3;k++){
                VectorAdd(row->at,axis[k],end);
                if(focus_to_local(end,there)){VectorSubtract(there,local,axis[k]);}else{axis[k][0]=axis[k][1]=axis[k][2]=0;}
            }
        }
        if(!focus_outdoor)VectorScale(row->at,.25f,row->at);
        else if(focus_to_local(row->at,local)){VectorCopy(local,row->at);}
        else {row->edict=1;continue;}
        /* WANDER-DOOR-RULE-66: a load door at a position of this map joins the door list */
        if(row->kind=='D'){if(focus_door_count<FOCUS_DOORS)focus_doors[focus_door_count++]=(short)j;else focus_doors_over++;}
    }
    if(focus_doors_over){Con_Printf("Placed doors: %lu load doors past the %d the residents' door rule keeps\n",
                                    focus_doors_over,FOCUS_DOORS);focus_doors_over=0;}
    /* the actors and doors that have an edict of their own (an item's edict, a compiled room's placed static, has no
     * targeting of its own: its row stays) */
    for(j=0;j<focus_count;j++)focus_rows[j].live=0;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free)continue;
        v=GetEdictFieldValue(e,"aw_ref");if(!v || v->_float<=0)continue;
        for(j=0;j<focus_count;j++)if(focus_rows[j].reference==(unsigned)v->_float){
            /* SIGNPOST-NAMES-MISSING-65: a board drawn as an edict (a scenery brush with its reference) has no
             * targeting of its own: its row stays */
            if(focus_rows[j].kind=='I')focus_rows[j].live=1;
            /* CONTAINER-BRUSH-ROWS-67: a container drawn as a brush of its own (a compiled room's func_wall with its
             * reference: the Imperial Prison Ship's 46, the census office's 12) has no use of its own either: its row
             * stays, aimed where the view ray meets that brush (placed_target), else at its measured box. The
             * courtyard barrel stays the opening's own (aw_opening.c: the ring) */
            else if(focus_rows[j].kind=='C' && focus_rows[j].reference!=AW_REF_COURTYARD_BARREL)focus_rows[j].live=1;
            else if(focus_rows[j].kind!='N')focus_rows[j].edict=1;
        }
    }
    /* In a room an item row counts only when the room draws the item: an edict that carries its reference or a
     * placement of the CHIM room. A compiled Quake room (the opening's Census Office) leaves the small items out
     * (INTERIOR-PLACED-ITEMS-47): their rows showed the box over an empty table and E had nothing to take. */
    if(!focus_outdoor)for(j=0;j<focus_count;j++)
        if(focus_rows[j].kind=='I' && !focus_rows[j].live && !ChimRoom_Has(focus_rows[j].reference))focus_rows[j].edict=1;
    placed_load();
    ledger_spawn();    /* CELL-CHANGES-59: a drop whose spot this map could not place at its start (outdoors, first frame) */
}
/* REGRESSION CHIM-CROSSING-SLUGGISH-43: broke in v0.0.59 by 6325cb1d4, 6d860f3b6, 1608a6ef2; fixed in v0.0.72-dev5 (a3aab316c); guarded by tests/test_aga_native_source.py::NativeSourceTests.test_corner_crossing_reads_nothing_the_read_ahead_read; a change here must keep that test passing */
/* CHIM-CROSSING-SLUGGISH-43: READ AHEAD, the outdoor half of the area rule (what is small stays in memory: the area
 * index, the placed list's exterior keys, the region names; what belongs to the next cells is read before the player
 * gets there). Once a client frame while the player stays in one cell, within a quarter cell (AREA_AHEAD_BAND, 2,048
 * game units) of a border: the cells a crossing there joins (3 at an edge; near a corner 7, for either edge or the
 * diagonal), the nearer border first, each one's area record into the cache of areas (area_ahead_read: at most
 * AREA_CACHE_BYTES, 256 KiB, the least recently used out) and its placed rows into the placed cache (16 KiB); then a
 * carried kind's picture a crossing left for later. One read a frame always, more only while the frame's read-ahead
 * is under AREA_AHEAD_MS (20 ms); a cell is tried once while the player stays in this cell. The crossing takes them
 * from memory (area_set: kept, no read). Before, the crossing's frame read them: 3 to 5 areas of the far end of
 * id1/areas.awa (705 ms for 10,681 bytes in the v0.0.72-dev4 session), the list's cells, a picture. aw_placed areas
 * ahead 0 reads nothing ahead (the method before, for an A/B in one session; not saved). */
#define AREA_AHEAD_BAND (FOCUS_CELL*.25f)
#define AREA_AHEAD_MS 20.0
#define AREA_AHEAD_KEYS 7
static unsigned long ahead_done[AREA_AHEAD_KEYS];static int ahead_done_n,ahead_gx,ahead_gy;static model_t *ahead_world;
/* the cells a crossing near GAME (game units, in the focus cell) joins: the nearer border's first; their count */
static int ahead_keys(const float *game,unsigned long *keys){
    float fx=game[0]-(float)focus_gx*FOCUS_CELL,fy=game[1]-(float)focus_gy*FOCUS_CELL,ex,ey;
    int dx=fx<AREA_AHEAD_BAND?-1:fx>=FOCUS_CELL-AREA_AHEAD_BAND?1:0,dy=fy<AREA_AHEAD_BAND?-1:fy>=FOCUS_CELL-AREA_AHEAD_BAND?1:0;
    int n=0,k,x_first;
    ex=dx<0?fx:FOCUS_CELL-fx;ey=dy<0?fy:FOCUS_CELL-fy;
    x_first=dx && (!dy || ex<=ey);
    if(x_first)for(k=-1;k<=1;k++)keys[n++]=focus_exterior_key(focus_gx+2*dx,focus_gy+k);
    if(dy)for(k=-1;k<=1;k++)keys[n++]=focus_exterior_key(focus_gx+k,focus_gy+2*dy);
    if(dx && !x_first)for(k=-1;k<=1;k++)keys[n++]=focus_exterior_key(focus_gx+2*dx,focus_gy+k);
    if(dx && dy)keys[n++]=focus_exterior_key(focus_gx+2*dx,focus_gy+2*dy);
    return n;
}
static int ahead_over(double t0,int reads){return reads && (Sys_FloatTime()-t0)*1000.0>=AREA_AHEAD_MS;}
static void area_ahead(const float *game){
    unsigned long keys[AREA_AHEAD_KEYS],pkeys;int n,i,j,reads=0;double t0,t;FILE *pf=NULL;long pbase=0;
    if(!aw_area_ahead || !focus_outdoor || !area_index)return;
    if(ahead_world!=sv.worldmodel || ahead_gx!=focus_gx || ahead_gy!=focus_gy){
        ahead_world=sv.worldmodel;ahead_gx=focus_gx;ahead_gy=focus_gy;ahead_done_n=0;
    }
    n=ahead_keys(game,keys);
    for(i=0;i<n;i++){
        for(j=0;j<ahead_done_n && ahead_done[j]!=keys[i];j++);
        if(j<ahead_done_n)keys[i--]=keys[--n];      /* tried in this cell already */
    }
    if(!n && !pic_pending)return;
    t0=Sys_FloatTime();
    for(i=0;i<n;i++){
        for(j=0;j<AREA_SLOTS && !(areas[j].blob && areas[j].key==keys[i]);j++);
        if(j==AREA_SLOTS && area_index_of(keys[i])>=0){
            if(ahead_over(t0,reads))break;
            area_ahead_read(keys[i]);reads++;
        }
        if(placed_heads && placed_head(keys[i]) && !placed_cached(keys[i])){
            if(ahead_over(t0,reads))break;
            if(pf || (pf=placed_open(&pbase,&pkeys))!=NULL){if(placed_cell_read(pf,pbase,keys[i]))ahead_placed++;reads++;}
        }
        if(ahead_done_n<AREA_AHEAD_KEYS)ahead_done[ahead_done_n++]=keys[i];
    }
    if(pf)fclose(pf);
    if(pic_pending && !ahead_over(t0,reads)){
        /* CHIM-CROSSING-SLUGGISH-43: DISK 2, from an area left lately when one has it, else read */
        if(pic_warm_carried(2,1)){ahead_pictures++;reads++;}else pic_pending=0;
    }
    if(reads && (t=Sys_FloatTime()-t0)>ahead_worst)ahead_worst=t;
}
/* aw_placed areas, its last lines: the read-ahead and the placed list's memory (CHIM-CROSSING-SLUGGISH-43) */
static void ahead_status(void){
    int i,n=0;long bytes=0;
    for(i=0;i<PLACED_CELLS;i++)if(placed_cells[i].data){n++;bytes+=(long)placed_cells[i].rows*PLACED_ROW;}
    Con_Printf("Read ahead: %s (aw_placed areas ahead 0|1, not saved); %lu areas (%lu bytes), %lu placed cells, %lu "
               "pictures; the slowest frame of it %d ms; %lu carried passes left out at crossings\n",
               aw_area_ahead?"on":"off",ahead_areas,ahead_bytes,ahead_placed,ahead_pictures,(int)(ahead_worst*1000),
               carried_skipped);
    Con_Printf("Placed list in memory: %d exterior keys (%d bytes), %d of %d cells (%ld of %ld bytes); %lu cells read at a "
               "load\n",placed_head_n,placed_head_n*12,n,PLACED_CELLS,bytes,PLACED_CACHE_BYTES,placed_misses);
}
/* the read-ahead's counts (tests): areas, placed cells, pictures read ahead, carried passes left out, placed cells a
 * load had to read */
void AW_AreaAheadStats(unsigned long out[5]){
    out[0]=ahead_areas;out[1]=ahead_placed;out[2]=ahead_pictures;out[3]=carried_skipped;out[4]=placed_misses;
}
/* after focus_refresh, once a client frame (AW_PlacedRefresh): the read-ahead, outdoors in the frames that read no
 * place (a frame that loaded one has done its reading; the next frame starts the read-ahead) */
static unsigned long ahead_place_gen;
static void area_ahead_frame(const edict_t *p){
    vec3_t game;
    if(ahead_place_gen!=place_gen){ahead_place_gen=place_gen;return;}
    if(!focus_outdoor || focus_world!=sv.worldmodel || !focus_to_source(p->v.origin,game) ||
       (int)floor(game[0]/FOCUS_CELL)!=focus_gx || (int)floor(game[1]/FOCUS_CELL)!=focus_gy)return;
    area_ahead(game);
}
/* REGRESSION CHIM-CROSSING-SLUGGISH-43 end */
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74 (AW_PlacedFocusPin): 1 while aw_scene.c asks the use key's focus from
 * another spot than the player's; the table stays as read for where he stands */
static int focus_pinned;
/* Read again on a new map, or outdoors when the player has walked into another cell. */
static void focus_refresh(const edict_t *p){
    vec3_t game;
    if(focus_pinned && focus_world==sv.worldmodel)return;
    stats_drain();     /* ACTOR-STATS-ALL-61: a few of the cells' queued actor records a frame */
    if(focus_world!=sv.worldmodel){focus_load();return;}
    /* PLACED-ITEMS-OUTDOORS-FIRST-FRAME-59: read in the first frame after a map change, before the player stands at
     * the arrival, an outdoor map could look like a room without a number and was never read again: read it again
     * as soon as the player's spot says outdoors */
    if(!focus_outdoor && focus_to_source(p->v.origin,game)){focus_load();return;}
    if(focus_outdoor && focus_to_source(p->v.origin,game) &&
       ((int)floor(game[0]/FOCUS_CELL)!=focus_gx || (int)floor(game[1]/FOCUS_CELL)!=focus_gy))focus_load();
}
/* The placed row aimed at within reach, -1 none.
 * PLACED-PIT-AXE-NO-FOCUS-61: a row the placed list draws is aimed at where the view ray meets its model (aw_placed.c,
 * the model's box turned and scaled as drawn), at the distance of that point, as the original and OpenMW 0.51 test
 * the activation ray against the object itself; the near-the-origin test (4 map units off the crosshair line) only
 * reached a long item such as an axe near its origin. Rows the map draws itself keep that test, and so does a drawn
 * row the ray misses (a small item, aimed just beside it).
 * CENSUS-CRAB-PLATE-FOCUS-66: an item lying on another (the census office's crab meat on its silver plate, their
 * centres a hair apart) went to whichever origin lay nearer the crosshair line, here the plate under it, so E stole
 * the owned plate. The original and OpenMW 0.51 give the use to the object the activation ray meets first, so every
 * row the map draws with a shape the ray can meet is aimed at where it meets it: an item drawn as an edict of its own
 * (a compiled room's brush item) by the view trace's first hit (view_reference), an item a CHIM room draws by where
 * the ray enters its placement box (ChimRoom_RayRef, as a room's container), a placed-list item by its model (above).
 * Cost: one point trace along the reach a call; a room ray only for the few rows that already pass the origin test.
 * FOCUS-REACH-ITEM-ORIGIN-58: that test now asks origins up to 64 units past the reach, where only a ray hit within the
 * reach takes the row (OpenMW measures the reach to the hit point, not the object's origin). */
/* CENSUS-CRAB-PLATE-FOCUS-66: the reference of the edict the view ray from EYE along F meets first within REACH (its
 * aw_ref; 0 for the world, nothing, or an edict without one) and in *HIT the distance to that point (map units) */
static edict_t *view_met;   /* CENSUS-SHELF-PLATE-BAKED-67: the edict the last view trace met (NULL none, the world) */
static unsigned view_reference(edict_t *p,vec3_t eye,vec3_t f,float reach,float *hit){
    vec3_t end;trace_t tr;eval_t *v;
    *hit=-1;view_met=NULL;
    VectorMA(eye,reach,f,end);
    tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,p);
    if(tr.startsolid || !(tr.fraction<1) || !tr.ent || tr.ent==sv.edicts || tr.ent==p)return 0;
    view_met=tr.ent;
    v=GetEdictFieldValue(tr.ent,"aw_ref");
    if(!v || !(v->_float>0) || !(v->_float<16777216.0f))return 0;
    *hit=tr.fraction*reach;
    return (unsigned)v->_float;
}
/* CENSUS-SHELF-PLATE-BAKED-67: a compiled room's furniture collides as the convex hull of its shape, so the census
 * office's bookshelf (reference 119541) is solid over its open front and the Limeware Platter standing in it (119554,
 * an item brush of its own with its focus row) was never met by the view ray: the box showed nothing and E took
 * nothing, the opening's classic first theft. The original's focus ray meets the drawn shapes, not the collision
 * (OpenMW 0.53 worldimp.cpp getFocusObject: castCameraToViewportRay), so it meets the platter on the shelf. One more
 * trace along the same ray past HOLDER (the edict the view trace met, passed over): the reference of the edict met next
 * when that point lies in HOLDER's box (an item standing in the furniture), 0 else; *HIT its distance from the eye. An
 * item behind the furniture (outside its box) stays hidden, and one met first always wins (placed_target: nearest). */
static unsigned view_inner_reference(edict_t *holder,vec3_t eye,vec3_t f,float reach,float *hit){
    vec3_t end;trace_t tr;eval_t *v;int k;
    *hit=-1;
    if(!holder)return 0;
    VectorMA(eye,reach,f,end);
    tr=SV_Move(eye,vec3_origin,vec3_origin,end,MOVE_NOMONSTERS,holder);
    if(tr.startsolid || !(tr.fraction<1) || !tr.ent || tr.ent==sv.edicts || tr.ent==holder)return 0;
    for(k=0;k<3;k++)if(tr.endpos[k]<holder->v.absmin[k]-1 || tr.endpos[k]>holder->v.absmax[k]+1)return 0;
    v=GetEdictFieldValue(tr.ent,"aw_ref");
    if(!v || !(v->_float>0) || !(v->_float<16777216.0f))return 0;
    *hit=tr.fraction*reach;
    return (unsigned)v->_float;
}
/* ROOM-SCRIPTED-ACTIVATOR-NO-USE-68 (aw_mwhost.c object_takes_use; NULL without the scripts): 1 while REFERENCE's script
 * would take the player's use, asked without using it. A named activator ('N' row) whose script reads OnActivate is a
 * thing to use, as the original activates the faced object and its script's OnActivate takes it (OpenMW 0.51
 * mwclass/activator.cpp Activator::activate, mwworld/refdata.cpp): before, every such row (1,712 placements of the
 * three masters, 1,678 of them in rooms: beds, levers, shrines, the Halls of Penumbra's ice wall) showed its name and
 * E reached its script only through the view-cone fallback of aw_mwhost.c AW_MwscriptUseInView, which tests the
 * script's origin, not the object the crosshair is on */
extern int (*aw_inventory_takes_use)(unsigned reference);
int (*aw_inventory_takes_use)(unsigned reference);
static int scripted_board(const focus_row_t *row){
    return row->kind=='N' && aw_inventory_takes_use && aw_inventory_takes_use(row->reference);
}
/* PLANT-BOX-AIM-69 (aw_activate.h AW_BoxHolds): 1 when the point the view ray EYE + T*F reaches lies inside ROW's
 * measured box, ROW a container aimed by its box (a room's: SHIFT added, as placed_target aims it).
 * NAMED-ACTIVATOR-FOCUS-66: or a named activator ('N' row, its box index in its value): its box is as coarse as a
 * container's around anything the model leaves open (a bed's canopy over its pillow, the silt strider's 2,080-unit box
 * over its caravaner's platform, Akulakhan's over his chamber), and the original's focus ray meets the drawn mesh
 * first (OpenMW 0.53 worldimp.cpp getFocusObject: castCameraToViewportRay), so what stands inside the box wins.
 * A thin one (a half axis under FOCUS_COARSE_HALF map units: a signpost's board, 1.4 thick, a banner, a hanging sign) is
 * its own drawn shape: a point of the ray inside it is the board itself, and a bush under the post whose nearest point
 * on the ray falls within the board's thickness is not standing in it (Balmora's northern signpost lost its "Balmora"
 * board to a Roobrush so) */
#define FOCUS_COARSE_HALF 3.0f
static int focus_box_of(const focus_row_t *row){
    int b=!row?-1:row->kind=='C'?row->box:row->kind=='N'?row->value:-1,k;
    if(b<0 || b>=focus_boards)return -1;
    if(row->kind=='N')
        for(k=0;k<3;k++)
            if(DotProduct(focus_board_axis[b][k],focus_board_axis[b][k])<FOCUS_COARSE_HALF*FOCUS_COARSE_HALF)return -1;
    return b;
}
static int focus_box_holds(const focus_row_t *row,const float *shift,const vec3_t eye,const vec3_t f,float t){
    vec3_t at,point;int k,b=focus_box_of(row);
    if(b<0 || t<0)return 0;
    for(k=0;k<3;k++){at[k]=row->at[k]+shift[k];point[k]=eye[k]+t*f[k];}
    return AW_BoxHolds(at,(const float (*)[3])focus_board_axis[b],point);
}
/* DBG-CONTAINER-AIM-NO-SPOT-59: where the line from EYE along DIR (a unit vector) enters ROW's own box: its measured
 * box (an outdoor container, a named activator), its drawn placement box (a room's container); -1 when none or missed */
static float own_box_entry(const focus_row_t *row,const vec3_t shift,const vec3_t eye,const vec3_t dir){
    vec3_t at;int b=focus_box_of(row);float hit;
    VectorAdd(row->at,shift,at);
    if(b>=0)return focus_board_ray(focus_board_axis[b],at,eye,dir);
    if(row->kind=='C' && !focus_outdoor && aw_room_ray && (hit=aw_room_ray(row->reference,eye,dir))>=0)return hit;
    return -1;
}
/* PLANT-BOX-AIM-69 (aw_activate.h AW_AimTakes): whether row I, met at T, takes the aim from BEST (met at NEAREST, -1
 * none): the nearer, and what the ray meets inside a container's (or a named activator's) measured box wins over it */
static int aim_takes(int i,float t,int best,float nearest,float reach,const float *shift,const vec3_t eye,const vec3_t f){
    int holds=0;
    if(!(t>=0) || t>reach)return 0;
    if(best>=0)holds=t>nearest?focus_box_holds(&focus_rows[best],shift,eye,f,t):
                               focus_box_holds(&focus_rows[i],shift,eye,f,nearest);
    return AW_AimTakes(t,nearest,reach,best>=0,t>nearest && holds,t<=nearest && holds);
}
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70: placed_target asked along a longer line for one kind of row (a Target spell's bolt:
 * the containers within the whole of its flight, AW_InventoryContainerInLine); 0: the use's reach, every kind */
static float placed_reach;static int placed_only;
/* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: the Unarmored skill book on the Seyda Neen lighthouse's floor, under the paper and
 * the bread on the bench, drawn by the placed list: with the crosshair on the book the view ray met the book's model
 * with a clear line, passed beside the paper (its model missed) and the paper took the focus and E (Steal) by the
 * near-the-origin test: its origin, 4 units off the line, lay nearer along the view than the point where the ray met
 * the book. The original's focus is the drawn object the ray meets (OpenMW 0.53 worldimp.cpp getFocusObject,
 * castCameraToViewportRay), and a near-the-origin guess is the ray missing every shape. So an item whose own drawn shape
 * the ray meets (an edict's brush, a placed-list model, a room's placement box) takes the aim from a row aimed only by
 * that guess, whatever their order and distances, and such a guess never takes it from one; a container's or a named
 * activator's coarse box keeps its rule (what lies inside it wins, PLANT-BOX-AIM-69). The guess stays for a row the ray
 * meets nothing of (a small item aimed just beside it). */
static int placed_target(void){
    int i,best=-1,guess=0,shape=0,met;
    float reach=placed_reach>0?placed_reach:AW_ActivateDistance()+use_extra,nearest,along,side,length,shift[3],hit,rank,
          view_hit,inner_hit;
    edict_t *p;vec3_t f,r,u,eye,delta,at;unsigned view_ref,inner_ref;
    trace_t tr;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))return -1;
    focus_refresh(p);
    if(!focus_count)return -1;
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];eye[2]-=AW_MoveEyeDrop(p);AngleVectors(p->v.v_angle,f,r,u);
    if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
    nearest=reach;placed_aim=-1;
    view_ref=view_reference(p,eye,f,reach,&view_hit);
    inner_ref=view_inner_reference(view_met,eye,f,reach,&inner_hit);   /* CENSUS-SHELF-PLATE-BAKED-67 */
    for(i=0;i<focus_count;i++){
        focus_row_t *row=&focus_rows[i];
        if(row->edict || AW_ObjectDisabled(row->reference))continue;
        if(placed_only && row->kind!=placed_only)continue;    /* OPEN-SPELL-TARGET-BOLT-LOCKS-70: a bolt's containers */
        /* FOCUS-NPC-OVERRIDES-ITEM-62: an actor's row is never used here (AW_PlacedFocus and the use refuse it; the
         * actor himself is aimed at by aw_scene.c), so his feet near the crosshair line no longer hide an item */
        if(row->kind=='A')continue;
        /* PLANT-PICK-DIRECT-DEFAULT-69: a plant picked empty is not aimed at under the AmiWind pick (until it refills);
         * one taken out of the view never */
        if(row->hidden || (row->picked && plant_row(row)))continue;
        VectorAdd(row->at,shift,at);VectorSubtract(at,eye,delta);length=DotProduct(delta,delta);
        /* CENSUS-CRAB-PLATE-FOCUS-66: an item drawn as an edict of its own that the view ray meets first is aimed at
         * that point, wherever on it the ray lands (as a drawn row by its model); nothing lies in front of it.
         * CONTAINER-BRUSH-ROWS-67: a container drawn as a brush of its own the same way */
        if((row->kind=='I' || row->kind=='C') && row->live && view_ref && row->reference==view_ref){
            /* PLANT-BOX-AIM-69; LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: over a near-the-origin guess, whatever its distance */
            if(!aim_takes(i,view_hit,guess?-1:best,guess?reach:nearest,reach,shift,eye,f))continue;
            nearest=view_hit;best=i;guess=0;shape=1;continue;
        }
        /* CENSUS-SHELF-PLATE-BAKED-67: an item drawn as an edict of its own standing in the furniture the view ray met
         * first (view_inner_reference: the Limeware Platter in the census office's bookshelf) is aimed at where the
         * ray meets it past that furniture; anything met before it still wins (the nearest) */
        if(row->kind=='I' && row->live && inner_ref && row->reference==inner_ref && inner_ref!=view_ref){
            if(!aim_takes(i,inner_hit,guess?-1:best,guess?reach:nearest,reach,shift,eye,f))continue;
            nearest=inner_hit;best=i;guess=0;shape=1;continue;
        }
        /* the ray asked only of drawn rows whose origin is within the reach and 64 units (the longest item) */
        if(row->kind=='I' && row->drawn>0 && aw_placed_ray && length<=(reach+64)*(reach+64) &&
           (hit=aw_placed_ray(row->drawn,eye,f))>=0){
            if(!aim_takes(i,hit,guess?-1:best,guess?reach:nearest,reach,shift,eye,f))continue;
            VectorMA(eye,hit,f,at);
            tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
            if(tr.fraction<1 && (1-tr.fraction)*hit>6)continue;        /* something in front of the item */
            nearest=hit;best=i;guess=0;shape=1;continue;
        }
        /* SIGNPOST-NAMES-MISSING-65: a named board is aimed at where the view ray meets its box (as the original and
         * OpenMW test the ray against the object), within the reach, with a clear line to that point; never by the
         * near-the-origin test */
        /* NAMED-ACTIVATOR-FOCUS-66: a box that holds the eye says nothing of where the object is along the ray (the
         * box entry is 0 whatever the view: standing in a sign board's box beside its post showed that board's name
         * over the one the crosshair was on, the silt strider's over its platform), so it is not aimed, as a
         * container's (PLANT-BOX-AIM-69); one whose script takes the use stays a thing to use from inside its box (the
         * Halls of Penumbra's ice wall, ROOM-SCRIPTED-ACTIVATOR-NO-USE-68), and what the ray meets inside wins over it */
        if(row->kind=='N'){
            if(row->value<0 || row->value>=focus_boards || length>(reach+256)*(reach+256) ||
               (hit=focus_board_ray(focus_board_axis[row->value],at,eye,f))<0 || (!(hit>0) && !scripted_board(row)) ||
               !aim_takes(i,hit,best,nearest,reach,shift,eye,f))continue;
            VectorMA(eye,hit,f,delta);
            tr=SV_Move(eye,vec3_origin,vec3_origin,delta,MOVE_NOMONSTERS,p);
            if(tr.fraction<1 && (1-tr.fraction)*hit>6)continue;        /* a wall in front of the board */
            nearest=hit;best=i;guess=0;shape=0;continue;
        }
        /* ROOM-OBJECTS-MISSING-62: a room's container is aimed at where the view ray meets its drawn placement box
         * (the 6-unit test at its reference point missed most urns and sacks), with the same clear line to that point */
        if(row->kind=='C' && !focus_outdoor && aw_room_ray && length<=(reach+64)*(reach+64) &&
           (hit=aw_room_ray(row->reference,eye,f))>=0){
            if(!aim_takes(i,hit,best,nearest,reach,shift,eye,f))continue;
            VectorMA(eye,hit,f,at);
            tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
            if(tr.fraction<1 && (1-tr.fraction)*hit>6)continue;        /* a wall in front of the container */
            nearest=hit;best=i;guess=0;shape=0;continue;
        }
        /* OUTDOOR-CONTAINER-AIM-66: an exterior container (no room record) is aimed at where the view ray meets its
         * measured box, as a named board is; the near-the-origin test missed nearly every sack, barrel and chest */
        if(row->kind=='C' && row->box>=0 && row->box<focus_boards){
            if(length>(reach+256)*(reach+256) || (hit=focus_board_ray(focus_board_axis[row->box],at,eye,f))<0)continue;
            /* PLANT-BOX-AIM-69: the eye inside the box (a bush's box reaches past its leaves): where the ray enters
             * says nothing of where the plant is along it, so the box would take every aim from inside; it is aimed at
             * its point as before the boxes (below) */
            if(hit>0){
                if(!aim_takes(i,hit,best,nearest,reach,shift,eye,f))continue;
                VectorMA(eye,hit,f,delta);
                tr=SV_Move(eye,vec3_origin,vec3_origin,delta,MOVE_NOMONSTERS,p);
                if(tr.fraction<1 && (1-tr.fraction)*hit>6)continue;    /* a wall in front of the container */
                nearest=hit;best=i;guess=0;shape=0;continue;
            }
        }
        VectorAdd(row->at,shift,at);along=DotProduct(delta,f);
        /* FOCUS-REACH-ITEM-ORIGIN-58: the origin up to 64 units (the longest item) past the reach is still asked here;
         * such a row is taken only where the view ray meets it within the reach (below) */
        if(along<=0 || length>(reach+64)*(reach+64))continue;
        side=length-along*along;
        if(side>(row->kind=='I'?16.0f:36.0f))continue;     /* close to the crosshair line (map units squared) */
        /* CENSUS-CRAB-PLATE-FOCUS-66: an item a CHIM room draws is ranked by where the view ray enters its placement
         * box, so of two items with nearly one centre the one on top (met first) wins; the origin's distance else */
        rank=along;
        if(row->kind=='I' && !row->live && row->drawn<=0 && !focus_outdoor && aw_room_ray &&
           (hit=aw_room_ray(row->reference,eye,f))>=0 && hit<along)rank=hit;
        /* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74: met (its room placement box) or only near the origin, a guess, which never
         * takes the aim from an item the ray met */
        met=rank<along;
        if(!met && best>=0 && shape)continue;
        /* FOCUS-REACH-ITEM-ORIGIN-58: the reach is measured to where the view ray meets the item, not to its origin.
         * OpenMW 0.53 takes the nearest drawn mesh the camera ray hits (renderingmanager.cpp castCameraToViewportRay,
         * the hit point) and refuses it past iMaxActivateDist (worldimp.cpp getFocusObject); a room item whose origin
         * lies past the reach while the ray enters its drawn placement box within it (a ring on a pedestal, the near
         * edge of a plate) was refused before. Only such a ray hit takes a row past the reach, with a clear line to
         * that point; one the ray misses there stays out (no hit, no focus), and within the reach nothing changes */
        if(length>reach*reach){
            if(!met || !aim_takes(i,rank,guess?-1:best,guess?reach:nearest,reach,shift,eye,f))continue;
            VectorMA(eye,rank,f,at);
            tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
            if(tr.fraction<1 && (1-tr.fraction)*rank>6)continue;      /* a wall in front of the item */
            nearest=rank;best=i;guess=0;shape=1;continue;
        }
        if(!aim_takes(i,rank,met && guess?-1:best,met && guess?reach:nearest,reach,shift,eye,f))continue;
        tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
        if(tr.fraction<1 && (1-tr.fraction)*sqrt(length)>6)continue;      /* a wall between: not in view */
        nearest=rank;best=i;guess=!met;shape=met;
    }
    /* what the use key takes or opens (placed_use): an item or a container.
     * SIGNPOST-NAMES-MISSING-65, NAMED-ACTIVATOR-FOCUS-66: and every named activator: the original's focus is the ONE
     * object the view ray meets first within iMaxActivateDist, an activator as much as an item (OpenMW 0.53
     * worldimp.cpp getFocusObject; its tooltip is its name, mwclass/activator.cpp hasToolTip/getToolTipInfo; its use a
     * NullAction without a script), so it takes part in the frame's one focus (aw_scene.c focus_kind) at its distance.
     * Before, only one whose script reads OnActivate did: a sign board, a banner or a shrine without a script had no
     * distance there, and a person, a door or a plant met behind or beside it took the focus, the title and E */
    if(best>=0 && (focus_rows[best].kind=='I' || focus_rows[best].kind=='C' || focus_rows[best].kind=='N'))
        placed_aim=nearest;
    placed_best=best;VectorCopy(eye,placed_eye);VectorCopy(f,placed_dir);VectorCopy(shift,placed_shift);
    return best;
}
/* LOCKPICK-OPEN-67 (aw_security.h): the aimed container, for a pick, a probe or a Touch Open: its reference, where it
 * is (the running map's units), its name, its lock now and the data's, and whether it is owned; 0 when the aimed placed
 * row is not a container. Its owner: AW_InventoryContainerOwner (the area's owner list, else focus.awf's). */
static int container_lock_of(int i,unsigned *reference,float origin[3],char *name,int size,int *level,int *original,
                             int *owned);
int AW_InventoryAimedContainer(unsigned *reference,float origin[3],char *name,int size,int *level,int *original,int *owned){
    return container_lock_of(placed_target(),reference,origin,name,size,level,original,owned);
}
/* OPEN-SPELL-TARGET-BOLT-LOCKS-70 (aw_security.h): the container in the line of the view within REACH, for a Target
 * spell's bolt: placed_target's own ray tests along the longer line, the containers alone; *DISTANCE where it meets it */
int AW_InventoryContainerInLine(float reach,float *distance,unsigned *reference,float origin[3],char *name,int size,
                                int *level,int *original,int *owned){
    int i;
    placed_reach=reach;placed_only='C';i=placed_target();placed_reach=0;placed_only=0;
    if(i<0 || focus_rows[i].kind!='C')return 0;
    if(distance)*distance=placed_aim;
    return container_lock_of(i,reference,origin,name,size,level,original,owned);
}
static int container_lock_of(int i,unsigned *reference,float origin[3],char *name,int size,int *level,int *original,
                             int *owned){
    const focus_row_t *row;
    if(i<0 || focus_rows[i].kind!='C')return 0;
    row=&focus_rows[i];
    if(reference)*reference=row->reference;
    if(origin)VectorAdd(row->at,placed_shift,origin);
    if(name && size>0)Q_strcpy_bounded(name,row->name,(size_t)size);
    if(level)*level=container_lock(row);
    if(original)*original=row->lock;   /* the data's level: 0 for a lock held by its key alone (its trespass ends with it) */
    if(owned)*owned=row_owned(row);
    return 1;
}
/* CONTAINER-KEY-ONLY-LOCK-OPENS-75 (aw_inventory.h): the lock now of the container REFERENCE among this place's rows */
int AW_PlacedContainerLock(unsigned reference){
    int i;
    for(i=0;i<focus_count;i++)if(focus_rows[i].kind=='C' && focus_rows[i].reference==reference)
        return container_lock(&focus_rows[i]);
    return -1;
}
/* KEY-ONLY-LOCK-PICKABLE-75 (aw_security.h): the container REFERENCE among this place's rows holds the data's lock held
 * by its key alone (level 0 in the data, its area record naming a key: container_original_lock), and no script or spell
 * has changed its lock since (aw_container_lock answers its ORIGINAL, -1 here, without such a change) */
int AW_ContainerKeyOnly(unsigned reference){
    int i;
    for(i=0;i<focus_count;i++)if(focus_rows[i].kind=='C' && focus_rows[i].reference==reference){
        const focus_row_t *row=&focus_rows[i];
        if(row->lock>0 || container_original_lock(row)<=0)return 0;
        return !aw_container_lock || aw_container_lock(reference,-1)<0;
    }
    return 0;
}
/* the owner who holds the container REFERENCE against the player now (owner_now: a member at or above its rank, or its
 * global non-zero, is no trespasser) */
int AW_InventoryContainerOwner(unsigned reference,char *owner,int *faction){
    owner[0]=0;*faction=0;
    return owner_now(reference,owner,faction);
}
/* NAMED-ACTIVATOR-FOCUS-66 (aw_scene.c focus_kind, aw_activate.h AW_FocusThingBesideActor): 1 when what the last
 * AW_InventoryAimDistance aimed at is a named activator. Declared here and by its caller, not in a header a CHIM stage
 * keys. */
int AW_PlacedAimNamed(void);
int AW_PlacedAimNamed(void){
    return aim_is_placed && placed_best>=0 && placed_best<focus_count && focus_rows[placed_best].kind=='N';
}
/* DBG-INTERACT-ROUTES-73 (aw_interact.c, dbg interact): the reference of the placed row the last AW_InventoryAimDistance
 * aimed at (an item, container, plant or named activator), 0 when it aimed at none (or at a dropped item). Declared
 * here and by its caller. */
unsigned AW_PlacedAimReference(void);
unsigned AW_PlacedAimReference(void){
    return aim_is_placed && placed_best>=0 && placed_best<focus_count?focus_rows[placed_best].reference:0;
}
/* LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74 (aw_interact.c measure, dbg interact): where the ray from EYE along DIR meets the
 * model the placed list draws for item REFERENCE (aw_placed.c placed_ray: the box the focus aims at, placed_target),
 * map units; -1 when the list draws no such item in this scene, or a miss. dbg interact measured only a room's own
 * placements (aw_room_ray), so such an item was aimed at its placed point, which for the lighthouse's skill book lies
 * under the bench's edge. Declared here and by its caller. */
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir);
float AW_PlacedRayRef(unsigned reference,const float *eye,const float *dir){
    int i;edict_t *p;
    if(!reference || !aw_placed_ray || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))
        return -1;
    focus_refresh(p);
    for(i=0;i<focus_count;i++)
        if(focus_rows[i].kind=='I' && focus_rows[i].reference==reference && focus_rows[i].drawn>0)
            return aw_placed_ray(focus_rows[i].drawn,eye,dir);
    return -1;
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74 (aw_tpplaces.c, aw_interact.c: dbg tp id and dbg
 * interact): the box the use key's focus itself tests for placement REFERENCE in this scene (placed_target), in the
 * running map's units with a room's shift added: a named activator's ('N', its board box, in a room as outdoors) and an
 * exterior container's measured box ('C' outdoors; a room's container is aimed by its room placement box, aw_room_ray).
 * CENTRE its middle, AXIS its three half axes (focus_board_axis). 1 found, 0 none. The tools measured only a room's
 * placement box and nothing outdoors: an exterior stone, signpost or stump was aimed at its placed point (under the
 * ground, beside the board, or at a tall stone's middle far over the eye), and a room's mover at the box its room grows
 * round its hinge to hold every pose (chim_room.c), never the flap the focus meets. Declared here and by its callers. */
int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]);
int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]){
    int i,b,k;edict_t *p;float shift[3];const focus_row_t *row;
    if(!reference || !focus_board_axis || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))
        return 0;
    focus_refresh(p);
    if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
    for(i=0;i<focus_count;i++){
        row=&focus_rows[i];
        if(row->reference!=reference || row->edict || AW_ObjectDisabled(row->reference))continue;
        b=row->kind=='N'?row->value:row->kind=='C' && focus_outdoor?row->box:-1;
        if(b<0 || b>=focus_boards)continue;
        for(k=0;k<3;k++){centre[k]=row->at[k]+shift[k];VectorCopy(focus_board_axis[b][k],axis[k]);}
        return 1;
    }
    return 0;
}
/* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (aw_interact.c AW_InteractUseRange: dbg rest N bed REF, dbg levelup bed REF and
 * read REF in the honest lane): how far EYE is from placement REFERENCE (either form, ref_stable) as the use key's focus
 * measures it (placed_target), along the line from the eye to its middle: where that line meets its shape (a named
 * activator's box, as a bed's; an exterior container's box; the model the placed list draws for an item; a room's
 * placement box), else its middle; the running map's units, a room's shift added. -1 when this scene's focus rows hold
 * no such row the use key could aim at (none here, an edict's own, an actor's, disabled, taken out of the view).
 * Declared here and by its caller, not in a header a CHIM stage keys. */
float AW_PlacedEyeDistance(unsigned reference,const float eye[3]);
float AW_PlacedEyeDistance(unsigned reference,const float eye[3]){
    int i,b;edict_t *p;float shift[3],length,hit;vec3_t at,dir;unsigned stable=ref_stable(reference);
    const focus_row_t *row;
    if(!reference || !eye || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))return -1;
    focus_refresh(p);
    if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
    for(i=0;i<focus_count;i++){
        row=&focus_rows[i];
        if((row->reference!=reference && row->reference!=stable) || row->edict || row->kind=='A' || row->hidden ||
           AW_ObjectDisabled(row->reference))continue;
        VectorAdd(row->at,shift,at);VectorSubtract(at,eye,dir);
        length=(float)sqrt(DotProduct(dir,dir));
        if(length<1e-3f)return 0;
        VectorScale(dir,1.0f/length,dir);
        b=row->kind=='N'?row->value:row->kind=='C' && focus_outdoor?row->box:-1;
        if(b>=0 && b<focus_boards && focus_board_axis)hit=focus_board_ray(focus_board_axis[b],at,eye,dir);
        else if(row->kind=='I' && row->drawn>0 && aw_placed_ray)hit=aw_placed_ray(row->drawn,eye,dir);
        else if(!focus_outdoor && aw_room_ray)hit=aw_room_ray(row->reference,eye,dir);
        else hit=-1;
        return hit>=0 && hit<length?hit:length;
    }
    return -1;
}
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74 (aw_tpplaces.c, dbg tp id's standing spot): 1 when this scene's focus rows
 * hold placement REFERENCE as one the use key can aim at (placed_target's rows: not an edict's own, not disabled, not
 * an actor's, not taken out of the view or a plant picked empty), 0 otherwise; then dbg tp id stands the player only
 * where the use key's focus is it. Declared here and by its caller. */
int AW_PlacedFocusHolds(unsigned reference);
int AW_PlacedFocusHolds(unsigned reference){
    int i;edict_t *p;const focus_row_t *row;
    if(!reference || !sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict))return 0;
    focus_refresh(p);
    for(i=0;i<focus_count;i++){
        row=&focus_rows[i];
        if(row->reference!=reference)continue;
        if(row->edict || AW_ObjectDisabled(row->reference) || row->kind=='A' || row->hidden ||
           (row->picked && plant_row(row)))return 0;
        return 1;
    }
    return 0;
}
/* DBG-TP-ID-STANDS-WHERE-USE-LINE-BLOCKED-74 (aw_scene.c AW_SceneFocusFrom): ON 1 before the use key's focus is asked
 * with the player moved to another spot (the table read first for where he stands, if this map's is not read yet), 0
 * after he is put back. Meanwhile the table is not read again: a spot outdoors past a cell's edge would read the next
 * cells' rows and start the placed list again (focus_load, aw_placed_begin), for that one ask and again after it.
 * Declared here and by its caller. */
void AW_PlacedFocusPin(int on);
void AW_PlacedFocusPin(int on){
    if(on && !focus_pinned && sv.active && svs.maxclients==1 && svs.clients && svs.clients[0].edict)
        focus_refresh(svs.clients[0].edict);
    focus_pinned=on;
}
/* INTERACT-AIMS-UNMEASURED-PLACED-POINT-74 (aw_tpplaces.c, aw_interact.c): the name of the placed row the last
 * AW_InventoryAimDistance aimed at (a sign board's place name, a container's, an item's), "" when none: the words of
 * dbg tp id and dbg interact named the focus by AW_SceneTargetName, which names a person, a dropped item or a plant and
 * never a placed row. Declared here and by its callers. */
const char *AW_PlacedAimName(void);
const char *AW_PlacedAimName(void){
    return aim_is_placed && placed_best>=0 && placed_best<focus_count?focus_rows[placed_best].name:"";
}
/* PLANT-BOX-AIM-69 (aw_inventory.h) */
int AW_PlacedAimHolds(float distance){
    if(!aim_is_placed || placed_best<0 || placed_best>=focus_count || !(distance>=0))return 0;
    return focus_box_holds(&focus_rows[placed_best],placed_shift,placed_eye,placed_dir,distance);
}
/* aw_placed aim (PLACED-PIT-AXE-NO-FOCUS-61, a check command): every focus row within twice the reach of the eye and
 * what placed_target makes of it: the distance along the view, off the crosshair line, and the line of sight. */
void AW_PlacedAimReport(void){
    int i,shown=0,best;float reach=AW_ActivateDistance()+use_extra,along,side,length,shift[3];edict_t *p;vec3_t f,r,u,eye,delta,at;
    trace_t tr;
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !(p=svs.clients[0].edict)){Con_Printf("aw_placed aim: no game.\n");return;}
    best=placed_target();
    VectorCopy(p->v.origin,eye);eye[2]+=p->v.view_ofs[2];eye[2]-=AW_MoveEyeDrop(p);AngleVectors(p->v.v_angle,f,r,u);
    if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
    Con_Printf("aw_placed aim: reach %.0f, %d rows (%s), eye %.0f %.0f %.0f, aimed row %d\n",reach,focus_count,
               focus_outdoor?"outdoors":"room",eye[0],eye[1],eye[2],best);
    /* CENSUS-CRAB-PLATE-FOCUS-66: what the view ray meets first (an edict the map draws with its reference) */
    {float view_hit,inner_hit;unsigned view_ref=view_reference(p,eye,f,reach,&view_hit),inner_ref;
     if(view_ref)Con_Printf("aw_placed aim: the view ray meets reference %u first, at %.1f\n",view_ref,view_hit);
     else Con_Printf("aw_placed aim: the view ray meets no edict with a reference within the reach\n");
     /* CENSUS-SHELF-PLATE-BAKED-67: and what stands in that furniture behind its hull */
     if((inner_ref=view_inner_reference(view_met,eye,f,reach,&inner_hit))!=0)
         Con_Printf("aw_placed aim: in it, the ray meets reference %u at %.1f\n",inner_ref,inner_hit);}
    /* PRISON-SHIP-ITEMS-TAKEABLE-65: the text overlay the aimed placed object gets now, as AW_SceneDraw takes it (the
     * name from AW_PlacedFocus, the action line from AW_ItemPrompt): "overlay none" before the papers */
    {const char *name=NULL;char w[48],v[48],line[48];int owned=0,steal=0,named,acting;
     named=AW_PlacedFocus(&name,w,v,sizeof(w),&owned) && name && name[0];acting=AW_ItemPrompt(line,sizeof(line),&steal);
     Con_Printf("aw_placed aim: overlay %s%s%s%s\n",named?name:"",named && acting?" ":"",acting?line:"",
                named || acting?"":"none");}
    /* the aimed row is always listed, also past the first twelve rows near the eye (the crab meat's was not) */
    for(i=0;i<focus_count;i++){
        focus_row_t *row=&focus_rows[i];
        if(shown>=12 && i!=best)continue;
        VectorAdd(row->at,shift,at);VectorSubtract(at,eye,delta);along=DotProduct(delta,f);length=DotProduct(delta,delta);
        if(length>4*reach*reach && i!=best)continue;
        side=length-along*along;
        tr=SV_Move(eye,vec3_origin,vec3_origin,at,MOVE_NOMONSTERS,p);
        Con_Printf("  %d %c %u %s: at %.0f %.0f %.0f, edict %d drawn %d disabled %d, dist %.1f along %.1f off %.1f, "
                   "sight %.2f (%.1f short), ray %.1f\n",i,row->kind,row->reference,row->name,at[0],at[1],at[2],row->edict,
                   row->drawn,AW_ObjectDisabled(row->reference),(float)sqrt(length),along,(float)sqrt(side>0?side:0),
                   tr.fraction,(1-tr.fraction)*(float)sqrt(length),
                   /* FOCUS-REACH-ITEM-ORIGIN-58: a room's row too (where the ray enters its drawn placement box) */
                   row->drawn>0 && aw_placed_ray?aw_placed_ray(row->drawn,eye,f):
                   row->drawn<=0 && !row->live && !focus_outdoor && aw_room_ray?aw_room_ray(row->reference,eye,f):-2.0f);
        shown++;
    }
    /* FOCUS-NPC-OVERRIDES-ITEM-62: who the use key goes to, with the numbers it was chosen by (map units from the eye) */
    {
        edict_t *actor=AW_ActivateActor(p,p->v.v_angle),*seen=AW_NPCTarget(p,p->v.v_angle);
        Con_Printf("aw_placed aim: use goes to %s; actor %s box %.1f..%.1f, item %.1f, plant %.1f\n",
                   aw_activate_last.item_first?"the item":actor?"the actor":"no actor",
                   seen && seen->v.netname?pr_strings+seen->v.netname:"none",aw_activate_last.actor_near,
                   aw_activate_last.actor_far,aw_activate_last.item,aw_activate_last.plant);
    }
    /* HUD-TEXTS-OVERLAP-67: the frame's one focus (title, action line and use key) and the numbers it was chosen by */
    {
        static const char *kinds[AW_FOCUS_KINDS]={"nothing","the actor","the item or plant","the load door","the hinged door"};
        int kind=AW_SceneFocusKind();
        Con_Printf("aw_placed aim: focus %s; actor %.1f..%.1f, thing %.1f, load door %.1f, hinged door %.1f\n",
                   kind>=0 && kind<AW_FOCUS_KINDS?kinds[kind]:"?",aw_focus_last.actor_near,aw_focus_last.actor_far,
                   aw_focus_last.thing,aw_focus_last.door,aw_focus_last.hinged);
    }
}
/* WANDER-DOOR-RULE-66 (aw_inventory.h): the place's load doors for the residents' door rule; no file read, no search */
int AW_PlacedDoors(float shift[3]){
    if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
    return focus_rows && sv.active && focus_world==sv.worldmodel?focus_door_count:0;
}
const float *AW_PlacedDoorAt(int i,unsigned *reference){
    const focus_row_t *row;
    if(!focus_rows || i<0 || i>=focus_door_count)return NULL;
    row=&focus_rows[focus_doors[i]];
    *reference=row->reference;
    return row->at;
}
static int labels_allowed(void);
/* the focus box's lock and trap words (GMST sLockLevel, sTrapped as gfx/hud-settings.txt holds them; else the masters'
 * own), read once and shared by a container's box and a door's (DOOR-TRAPS-NOT-SPRUNG-55) */
static const char *focus_label_lock(void){
    static char label[32];
    if(!label[0] && !hud_setting("sLockLevel",label,sizeof(label)))strcpy(label,"Lock Level");
    return label;
}
static const char *focus_label_trap(void){
    static char label[32];
    if(!label[0] && !hud_setting("sTrapped",label,sizeof(label)))strcpy(label,"Trapped");
    return label;
}
/* DOOR-TRAPS-NOT-SPRUNG-55 (aw_scene.c, the Morrowind name-label style's box of a door; aw_hinged_door.c AW_DoorFocus
 * says what holds): FLAGS bit 1 locked now with LEVEL above 0: "Lock Level: N" in LOCK_LINE; bit 2 trapped: "Trapped"
 * in TRAP_LINE, the words of a container's box (OpenMW 0.53 mwclass/door.cpp getToolTipInfo 282-291 and container.cpp
 * 250-259 read the same game settings). 1 when either line holds something. */
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size);
int AW_DoorFocusLines(int flags,int level,char *lock_line,char *trap_line,int size){
    if(!lock_line || !trap_line || size<2)return 0;
    lock_line[0]=trap_line[0]=0;
    if((flags&1) && level>0)Q_snprintf(lock_line,size,"%s: %d",focus_label_lock(),level);
    if(flags&2)Q_snprintf(trap_line,size,"%s",focus_label_trap());
    return lock_line[0] || trap_line[0];
}
/* FOCUS-BOX-NO-TRAPPED-WORD-75 (aw_inventory.h): the AmiWind style's status line of a locked or trapped door or
 * container, the words of the Morrowind style's box: "Locked, level 50", "Trapped", "Locked, level 50, trapped" (GMST
 * sLocked and sTrapped, the level the lock's number; "Locked" alone for a lock of no level, opened by its key only) */
static const char *focus_label_locked(void){
    static char label[32];
    if(!label[0] && !hud_setting("sLocked",label,sizeof(label)))strcpy(label,"Locked");
    return label;
}
int AW_FocusStateLine(int flags,int level,char *line,int size){
    char trap[32];int n;
    if(!line || size<2)return 0;
    line[0]=0;
    if((flags&1) && level>0)Q_snprintf(line,size,"%s, level %d",focus_label_locked(),level);
    else if(flags&1)Q_snprintf(line,size,"%s",focus_label_locked());
    if(flags&2){
        Q_strcpy_bounded(trap,focus_label_trap(),sizeof(trap));
        n=(int)strlen(line);
        if(!n)Q_snprintf(line,size,"%s",trap);
        else{
            if(trap[0]>='A' && trap[0]<='Z')trap[0]+='a'-'A';   /* after the lock: "..., trapped" */
            Q_snprintf(line+n,(size_t)(size-n),", %s",trap);
        }
    }
    return line[0]!=0;
}
/* the lock and trap of the container of AW_PlacedFocus's last answer (aw_inventory.h AW_PlacedFocusState) */
static int placed_focus_flags,placed_focus_level;
int AW_PlacedFocusState(int *level){
    if(level)*level=placed_focus_level;
    return placed_focus_flags;
}
int AW_PlacedFocus(const char **name,char *weight_line,char *value_line,int line_size,int *owned){
    static char label_weight[32],label_value[32];static int labels;
    int best,level;char number[24];
    placed_focus_flags=placed_focus_level=0;
    if(!name || !weight_line || !value_line || line_size<2 || (best=placed_target())<0)return 0;
    if(focus_rows[best].kind=='A')return 0;   /* FOCUS-BOX-NO-ACTORS-58: items and doors only */
    /* PRISON-SHIP-ITEMS-TAKEABLE-65: before the papers no name of an item, a container or a named piece of furniture
     * (the prison ship's hammock); a door keeps its name */
    if(focus_rows[best].kind!='D' && !labels_allowed())return 0;
    if(!labels){
        labels=1;
        if(!hud_setting("sWeight",label_weight,sizeof(label_weight)))strcpy(label_weight,"Weight");
        if(!hud_setting("sValue",label_value,sizeof(label_value)))strcpy(label_value,"Value");
    }
    *name=focus_rows[best].name;weight_line[0]=value_line[0]=0;
    if(focus_rows[best].kind=='I'){
        weight_text(focus_rows[best].weight,number,sizeof(number));
        Q_snprintf(weight_line,line_size,"%s: %s",label_weight,number);
        Q_snprintf(value_line,line_size,"%s: %d",label_value,focus_rows[best].value);
    }
    /* CONTAINER-WINDOW-59: a locked container's box says its lock level, as the original's tooltip does (none for a
     * lock held by its key alone: CONTAINER-KEY-ONLY-LOCK-OPENS-75; its status line then reads "(Locked)") */
    if(focus_rows[best].kind=='C' && container_lock(&focus_rows[best])>0){
        level=container_level_shown(&focus_rows[best]);
        if(level>0)Q_snprintf(weight_line,line_size,"%s: %d",focus_label_lock(),level);
        placed_focus_flags|=1;placed_focus_level=level>0?level:0;
    }
    /* TRAPS-WHEN-OPENED-63: and a trapped one says so while its trap is armed (OpenMW 0.53 container.cpp
     * getToolTipInfo 258-259: sTrapped) */
    if(focus_rows[best].kind=='C' && aw_trap_armed && aw_trap_armed(focus_rows[best].reference)){
        Q_snprintf(value_line,line_size,"%s",focus_label_trap());
        placed_focus_flags|=2;
    }
    if(owned)*owned=row_owned(&focus_rows[best]);
    return 1;
}
/* STEAL-PROMPT-58: the action line under an aimed item that the activate key takes: "E: Take" for a dropped item or
 * an unowned placed item, "E: Steal" (*steal 1, drawn red) when taking it would be theft. The word "Take" is the
 * game's GMST sTake (gfx/hud-settings.txt); the original has no GMST for the steal prompt. 0 for no takeable item. */
/* The prompt is decided at build time: the row's action code (kind and owned bits) indexes this table of words once
 * built; nothing is read from a file per frame (OWNED-FACTION-RANK-GLOBAL-IGNORED-67: an owned row's owned bit is
 * dropped while its owner lets the player have it, row_owned: its loaded area's owned row, in memory). A readable book
 * reads "E: Read" (red when owned: it belongs to someone) once the book reader is there (aw_book_reader); until then E
 * takes it, so it prompts like any item. PROMPT-KEYS-BOUND-75: the key is the one bound to the use command, named as the
 * controls menu writes it (aw_textdef.c AW_TextUsePrompt, a look over the bindings per prompt drawn); before, a fixed
 * "E". */
int (*aw_book_reader)(unsigned reference);
static char prompts[8][32];
/* PRISON-SHIP-ITEMS-TAKEABLE-65 (aw_inventory.h): the Inventory window allowed; NULL (the tools' tests): allowed */
int (*aw_inventory_allowed)(void);
static int inventory_allowed(void){return !aw_inventory_allowed || aw_inventory_allowed();}
/* PRISON-SHIP-ITEMS-TAKEABLE-65 (aw_inventory.h): placed objects' names and action lines allowed */
int (*aw_object_labels)(void);
static int labels_allowed(void){return !aw_object_labels || aw_object_labels();}
/* CONTAINER-WINDOW-59: a container that opens reads "E: Open"; organic ones (flora) none: E picks them.
 * CONTAINER-STEAL-FLAG-CHECK-67 (the maintainer, 18 November 2026: the aim hint "E: Open" in red when opening it is part
 * of a crime): an owned one reads "E: Open" in red (opening it is free, taking from it is theft: the container window
 * then says "E: Steal" in red); before, it read "E: Steal" in the world. Locked and owned: red.
 * LOCK-TRAP-PROMPT-WORDS-75 (the maintainer's wording, 18 December 2026): a locked or trapped one reads the key first
 * and one word, as every other prompt (aw_security.c AW_SecurityLockPrompt): "E: Open", "E: Unlock" while its key is
 * carried, the attack key's "Pick lock" with a lockpick readied, "Disarm trap" with a probe readied on its trap; the
 * status line under it says "Locked, level 50" or "Trapped" (AW_FocusStateLine). Before, a locked one read "Locked".
 * Cost while one is aimed: the trap row's search and, when locked, the area record's key slot and one inventory count. */
static int container_prompt(const focus_row_t *row,char *line,int size,int *steal){
    static char word[32];char key[FOCUS_ID+1];int locked,trapped,carried;
    if((row->action&3)!=FOCUS_ACT_TAKE)return 0;
    if(!word[0] && !hud_setting("sOpen",word,sizeof(word)))strcpy(word,"Open");
    locked=container_lock(row)>0;
    /* PLANT-PICK-DIRECT-DEFAULT-69: a plant under the AmiWind pick has no "Open": the scene draws the mushrooms' action
     * line for it (AW_PlacedPlantHint below, aw_scene.c AW_SceneDraw) */
    if(plant_row(row) && container_lock(row)<=0)return 0;
    *steal=row_owned(row);   /* OWNED-FACTION-RANK-GLOBAL-IGNORED-67: the owner's rank and freeing global asked */
    trapped=aw_trap_armed && aw_trap_armed(row->reference);
    if(!locked && !trapped)return AW_TextUsePrompt(word,line,size);   /* PROMPT-KEYS-BOUND-75: the bound use key */
    carried=locked && AW_AreaContainerKey(row->reference,key,sizeof(key)) && AW_StateGet(&aw_state,AW_ITEM,key)>0;
    return AW_SecurityLockPrompt(locked,trapped,carried,word,line,size)>=0;
}
int AW_ItemPrompt(char *line,int size,int *steal){
    static int labels;int best,code;
    if(!line || size<2 || !steal)return 0;
    if(!labels){
        labels=1;
        if(!hud_setting("sTake",prompts[FOCUS_ACT_TAKE],sizeof(prompts[0])))strcpy(prompts[FOCUS_ACT_TAKE],"Take");
        strcpy(prompts[FOCUS_ACT_TAKE|FOCUS_ACT_OWNED],"Steal");
        strcpy(prompts[FOCUS_ACT_READ],"Read");strcpy(prompts[FOCUS_ACT_READ|FOCUS_ACT_OWNED],"Read");
    }
    code=FOCUS_ACT_TAKE;
    if(drop_aimed()<0){
        /* PRISON-SHIP-ITEMS-TAKEABLE-65: no action line while the Inventory window is not allowed (the use key does
         * nothing then, placed_use); a book still reads. Before the papers none at all, a book's included: no text
         * overlay on any placed object (AW_PlacedFocus) */
        if(!labels_allowed())return 0;
        if((best=placed_target())>=0 && focus_rows[best].kind=='C')
            return inventory_allowed()?container_prompt(&focus_rows[best],line,size,steal):0;
        if(best<0 || focus_rows[best].kind!='I')return 0;
        code=focus_rows[best].action&7;
        if((code&FOCUS_ACT_OWNED) && !row_owned(&focus_rows[best]))code&=~FOCUS_ACT_OWNED;
        if((code&3)==FOCUS_ACT_READ && !aw_book_reader)code=FOCUS_ACT_TAKE|(code&FOCUS_ACT_OWNED);
        if((code&3)!=FOCUS_ACT_READ && !inventory_allowed())return 0;
    }
    if(!prompts[code][0])return 0;
    *steal=(code&FOCUS_ACT_OWNED)!=0;
    return AW_TextUsePrompt(prompts[code],line,size);   /* PROMPT-KEYS-BOUND-75: the bound use key, then the word */
}
/* PLANT-PICK-DIRECT-DEFAULT-69: the name of the aimed plant the AmiWind pick takes with the use key (aw_scene.c draws it
 * as an object's title with the mushrooms' action line), NULL for none; *OWNED 1 when picking it is theft (drawn red).
 * The same conditions as the prompt: no drop aimed, the labels and the Inventory window allowed. */
const char *AW_PlacedPlantHint(int *owned);
const char *AW_PlacedPlantHint(int *owned){
    int best;
    if(owned)*owned=0;
    if(drop_aimed()>=0 || !labels_allowed() || !inventory_allowed() || (best=placed_target())<0 ||
       !plant_row(&focus_rows[best]) || container_lock(&focus_rows[best])>0)return NULL;
    if(owned)*owned=row_owned(&focus_rows[best]);
    return focus_rows[best].name;
}
/* PICKUP-PLACED-58: the activate key on a placed item in reach takes it, as the original and OpenMW 0.51 do: its
 * record id from focus.awf (AWF2), one into the inventory, the placement disabled and hidden through the object state
 * (aw_mwhost.c AW_ObjectTake: saved, hidden again on every map). An owned item is marked stolen there (CRIME-59).
 * 1 when the key was used here (taken, or refused with a line). */
static int placed_id(unsigned reference,char *id){
    FILE *f;long base;unsigned long rooms;int dx,dy,k;long room;
    id[0]=0;
    if((k=area_placed_id(reference,id))>=0)return k;     /* AREA-TABLES-59: the loaded area's row */
    if(!area_loading)area_fallback[2]++;
    if(!(f=focus_open(&base,&rooms)))return 0;
    if(!focus_outdoor){if((room=focus_room())!=0)focus_read_key_id(f,base,rooms,(unsigned long)room,reference,id);}
    else for(dx=-1;dx<=1 && !id[0];dx++)for(dy=-1;dy<=1 && !id[0];dy++)
        focus_read_key_id(f,base,rooms,focus_exterior_key(focus_gx+dx,focus_gy+dy),reference,id);
    fclose(f);
    return id[0]!=0;
}
/* CONTAINER-SCRIPT-ACTIVATE-67 (REF-IDENTITY-MERGED-MASTER-66): a row names an expansion's reference by its stable id
 * (master index x 2^20 + number) and a script's Activate by the merged master's number of its BIND row (master index x
 * 2^22 + number); a row is found under either form (ref_stable above; the base game's numbers are both) */
static focus_row_t *placed_row(unsigned reference){
    int i;unsigned stable=ref_stable(reference);
    for(i=0;i<focus_count;i++)if(focus_rows[i].kind=='I' && focus_rows[i].reference==stable)return &focus_rows[i];
    return NULL;
}
static int take_row(focus_row_t *);
/* BOOK-READER-58: the record id and ownership of the placed book REFERENCE in the current focus table (the reader
 * asks when it opens); 0 when it is not there. */
int AW_PlacedBook(unsigned reference,char *id,int *owned){
    focus_row_t *row=placed_row(reference);
    if(!id)return 0;
    id[0]=0;
    if(!row || !placed_id(reference,id))return 0;
    if(owned)*owned=row_owned(row);
    return 1;
}
/* BOOK-READER-58: the reader's Take: the same path as E on the item (owned taking marked for CRIME-59).
 * PRISON-SHIP-ITEMS-TAKEABLE-65: no Take while the Inventory window is not allowed (the original's book and scroll
 * windows hide it: OpenMW 0.53 mwgui/bookwindow.cpp and scrollwindow.cpp setInventoryAllowed) */
int AW_PlacedTake(unsigned reference){
    focus_row_t *row=placed_row(reference);
    if(!inventory_allowed())return 0;
    return row && !AW_ObjectDisabled(reference)?take_row(row):0;
}
/* the scripts' OnActivate on a placed item (aw_mwhost.c sets it: object_intercept; NULL without the scripts) */
int (*aw_inventory_intercept)(unsigned reference);
/* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 (aw_crime.c): 1 = the player in werewolf form may not use this kind of thing (the
 * game's refusal line shown); asked after a script that holds the use and after the Inventory window's flag, as the
 * original's classes ask it. Declared here and by its maker, not in a header a stage keys. */
int AW_CrimeWerewolfRefuse(const char *what);
/* A script's Activate on the placed item REFERENCE (aw_mwhost.c object_activate; CENSUS-INTRO-SCRIPTS-62: the census
 * papers' CharGenStatsSheet takes the player's use and passes it on): the item's own use, as E without a script. */
int AW_PlacedActivate(unsigned reference){
    focus_row_t *row=placed_row(reference);
    /* gone under the script's form (its Disable) or the row's (the player took it) */
    if(!row || AW_ObjectDisabled(reference) || AW_ObjectDisabled(row->reference))return 0;
    /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: the class's own use refuses a werewolf here too, as for E */
    if((row->action&3)==FOCUS_ACT_READ && aw_book_reader && AW_CrimeWerewolfRefuse("book"))return 1;
    if((row->action&3)==FOCUS_ACT_READ && aw_book_reader && aw_book_reader(row->reference))return 1;
    if(!inventory_allowed())return 1;     /* PRISON-SHIP-ITEMS-TAKEABLE-65: the class's NullAction, as for E */
    if(AW_CrimeWerewolfRefuse("item"))return 1;
    return take_row(row);
}
/* CONTAINER-SCRIPT-ACTIVATE-67: a script's Activate on the container REFERENCE (aw_mwhost.c object_activate; the
 * Stalhrim deposits' ColonyStalhrim takes the player's use and passes it on when the pick is in his hand): the
 * container's own use, as E without a script: nothing while the Inventory window is not allowed, else its lock, its
 * trap, its strip (container_open). 0 when REFERENCE is no container among this place's rows (OpenMW 0.51
 * mwscript/miscextensions.cpp OpActivate runs the class's own activation, mwclass/container.cpp; rule read).
 * v0.0.70: the row is found under either form of REFERENCE (placed_row above): the script of a Bloodmoon container
 * names it by its BIND row's merged number, its row by the stable id, so the Stalhrim deposits' Activate opened none. */
int AW_ContainerActivate(unsigned reference){
    int i;unsigned stable=ref_stable(reference);
    if(!reference || !sv.active || !svs.clients || !svs.clients[0].edict)return 0;
    focus_refresh(svs.clients[0].edict);
    for(i=0;i<focus_count;i++){
        if(focus_rows[i].kind!='C' || focus_rows[i].reference!=stable)continue;
        if(AW_ObjectDisabled(reference) || AW_ObjectDisabled(focus_rows[i].reference))return 0;
        if(inventory_allowed() && AW_CrimeWerewolfRefuse("container"))return 1;   /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69 */
        if(inventory_allowed())container_open(&focus_rows[i]);
        return 1;
    }
    return 0;
}
/* OPENING-REGRESSION-64: 1 while the census office's registration forbids taking and using (aw_opening.c
 * AW_OpeningTakeRefused, set in aw_debug.c); NULL in the host tests */
int (*aw_census_take_refused)(void);
static int placed_use(void){
    int best=placed_target();focus_row_t *row;
    /* OPENING-REGRESSION-64, census type amiwind: in the census office nothing is used or taken while the clerk's
     * registration runs (the story stage before PAPERS: the class, the birthsign, the stat review); from PAPERS on
     * (the review done, the papers shown) the normal rules: take, use and steal (the original's tutorial items,
     * CharGenStuffRoom, the crime rules) */
    if(best>=0 && aw_census_take_refused && aw_census_take_refused()){
        AW_UISubtitle("","Finish your registration with the clerk first.",3);return 1;
    }
    /* PRISON-SHIP-ITEMS-TAKEABLE-65: while the Inventory window is not allowed (until the release papers' script runs
     * EnableInventoryMenu) a container does not open and an item is not taken: the use key is spent on nothing, as the
     * original's NullAction (OpenMW 0.53 mwclass/container.cpp Container::activate, mwworld/class.cpp
     * Class::defaultItemActivate, mwclass/light.cpp for a carryable light) */
    if(best>=0 && focus_rows[best].kind=='C'){
        /* CONTAINER-SCRIPT-ACTIVATE-67: a container whose script reads OnActivate gives its use to the script (the
         * original's rule, as for items, doors and actors: aw_mwhost.c object_intercept; OpenMW 0.51
         * mwworld/refdata.cpp activate): it stays shut until the script's Activate (AW_ContainerActivate above) */
        if(aw_inventory_intercept && aw_inventory_intercept(focus_rows[best].reference))return 1;
        /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: a werewolf opens no container and picks no plant */
        if(inventory_allowed() && AW_CrimeWerewolfRefuse("container"))return 1;
        /* TELEKINESIS-EFFECT-73: opened past the activation distance (its trap goes off at it); container_open takes it */
        use_far=inventory_allowed() && placed_aim>AW_ActivateDistance();
        use_player=inventory_allowed();   /* LOCK-TRAP-PROMPT-WORDS-75: the player's own use (a lock may ready a pick) */
        return inventory_allowed()?container_open(&focus_rows[best]):1;   /* CONTAINER-WINDOW-59 */
    }
    /* ROOM-SCRIPTED-ACTIVATOR-NO-USE-68: a named activator under the crosshair whose script reads OnActivate gives it the
     * use (the ice wall's question box, a lever, a bed's rest); one without such a script stays a name alone.
     * NAMED-ACTIVATOR-FOCUS-66: either way the use is spent on it, as the original activates the faced object alone: a
     * sign board or a banner does nothing (OpenMW 0.53 mwclass/activator.cpp Activator::activate: a NullAction), and
     * nothing behind it (a plant, a person) is used through it */
    if(best>=0 && focus_rows[best].kind=='N'){
        /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: one without such a script refuses a werewolf (Activator::activate) */
        if(!aw_inventory_intercept || !aw_inventory_intercept(focus_rows[best].reference))
            (void)AW_CrimeWerewolfRefuse("activator");
        return 1;
    }
    if(best<0 || (row=&focus_rows[best])->kind!='I')return 0;
    /* an item whose script reads OnActivate takes the use (the original's rule, as for doors and actors: aw_mwhost.c
     * object_intercept); the item does nothing until the script's Activate (AW_PlacedActivate above) */
    if(aw_inventory_intercept && aw_inventory_intercept(row->reference))return 1;
    /* a readable book opens the reader (reading is free); Take or Steal is inside it. WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69:
     * a werewolf reads no book or scroll (Book::activate asks before the read) and takes no item (defaultItemActivate
     * asks after the Inventory window's flag) */
    if((row->action&3)==FOCUS_ACT_READ && aw_book_reader && AW_CrimeWerewolfRefuse("book"))return 1;
    if((row->action&3)==FOCUS_ACT_READ && aw_book_reader && aw_book_reader(row->reference))return 1;
    if(!inventory_allowed())return 1;
    if(AW_CrimeWerewolfRefuse("item"))return 1;
    return take_row(row);
}
/* COLLECT-CAPACITY-REJECTED-60: a refused pickup says which limit refused it (AW_ItemRefusal); ID NULL when the
 * caller does not know the item (then only a full table can be named) */
void AW_InventoryRefused(const char *name,const char *id,int32_t count){
    char text[128];int reason=id?AW_ItemRefusal(&aw_state,id,count):AW_ItemRoom(&aw_state)?AW_ITEM_OK:AW_ITEM_FULL;
    Q_snprintf(text,sizeof(text),"Cannot collect: %s.",
               reason==AW_ITEM_OK?"this item was refused":AW_ItemRefusalText(&aw_state,reason));
    AW_UISubtitle(name,text,3);
}
/* ITEM-UP-DOWN-SOUNDS-SILENT-73 (SFX-ALL-MAPPED-73): an item taken from the world sounds as the original's, its kind's
 * up sound (OpenMW 0.53 apps/openmw/mwworld/class.cpp defaultItemActivate 357: the take action's sound, the item's
 * getUpSoundId), asked through the windows' sound player (aw_worldui_sound: aw_mwhost.c ui_sound, the record's own
 * sound) once the item is in the inventory; a refused take stays silent. ID is the item's record id. */
static void taken_sound(const char *id){
    aw_inventory_item_t it;const char *s;
    if(id && aw_worldui_sound && AW_InventoryRead(id,&it) && (s=AW_InventoryItemSound(&it,1))!=NULL)(void)aw_worldui_sound(s);
}
static int take_row(focus_row_t *row){
    aw_inventory_item_t item;char id[FOCUS_ID+1];
    if(!placed_id(row->reference,id) || !AW_InventoryRead(id,&item))return 0;
    /* INVISIBILITY-NEVER-BROKEN-75: a pick-up ends the player's Invisibility, before the take and its theft
     * (inventorywindow.cpp 838) */
    if(aw_inventory_invisibility_break)aw_inventory_invisibility_break(NULL,"an item picked up");
    /* DBG-GOLD-TRANSACTION-LOG-75: dbg transactionlog's words (a take the world refuses gives it back) */
    AW_TX_CAUSE(("pick-up: %s, reference %u%s",item.id,(unsigned)row->reference,row->owned?", owned":""));
    if(!AW_ItemAdd(&aw_state,item.id,1)){AW_TX_CAUSE_END();AW_InventoryRefused(row->name,item.id,1);return 1;}
    /* CELL-CHANGES-59 slice 2: an owned item is stolen from its owner (the reference's owner, else its faction): the
     * pair (item, owner) on the world change list, kept wherever the item goes; STEAL-WITNESSED-NO-CRIME-61: the
     * crime when a witness sees it (aw_crime.c). OWNED-FACTION-RANK-GLOBAL-IGNORED-67: not while its owner lets the
     * player have it (owner_now: a member at or above its rank, its global non-zero) */
    {
        char owner[AW_LEDGER_STOLEN_ID+1];int faction,stolen=row->owned && owner_now(row->reference,owner,&faction);
        if(!AW_ObjectTake(row->reference,stolen)){AW_ItemAdd(&aw_state,item.id,-1);AW_TX_CAUSE_END();return 0;}
        AW_TX_CAUSE_END();
        if(stolen && aw_ledger_on)AW_LedgerStolenAdd(&aw_ledger,item.id,owner,faction,1);
        aw_state.inventory.initialized=1;
        /* PICKUP-NAME-ONLY-BOX-67; ITEM-NAMELESS-NOT-TAKEN-69: an item without a name is taken without a notice */
        if(row->name[0])AW_UIPickupTaken(row->name,1,3);
        taken_sound(item.id);
        AW_CombatEquipmentChanged();
        if(stolen)theft(owner,faction,item.id,1,item.value);
    }
    return 1;
}
int AW_InventoryUse(void){
    int i;
    if(aw_ledger_on){
        /* CELL-CHANGES-59: a drop of the world change list comes back and its row goes */
        if((i=ledger_target())<0)return placed_use();
        if(AW_CrimeWerewolfRefuse("item"))return 1;   /* WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69: a dropped item too */
        if(aw_inventory_invisibility_break)aw_inventory_invisibility_break(NULL,"an item picked up");   /* take_row */
        {char id[64];int k=AW_LedgerFind(&aw_ledger,map_drops[i].key);   /* the drop's id, read before its row goes */
         id[0]=0;
         if(k>=0 && aw_ledger.row[k].extra)Q_snprintf(id,sizeof(id),"%s",aw_ledger.row[k].extra->item);
         if(!AW_LedgerPickup(&aw_state,&aw_ledger,map_drops[i].key)){
             AW_InventoryRefused(map_drops[i].label,NULL,1);return 1;}
         if(id[0])taken_sound(id);}                                        /* ITEM-UP-DOWN-SOUNDS-SILENT-73 */
        AW_UIPickupTaken(map_drops[i].label,1,3);AW_CombatEquipmentChanged();    /* the notice keeps its own copy */
        ED_Free(map_drops[i].e);map_drops[i]=map_drops[--map_drop_count];
        return 1;
    }
    i=inv_target();if(i<0)return placed_use();
    if(AW_CrimeWerewolfRefuse("item"))return 1;
    if(aw_inventory_invisibility_break)aw_inventory_invisibility_break(NULL,"an item picked up");   /* take_row */
    {int count=(int)aw_state.inventory.dropped[i].count;char id[sizeof(aw_state.inventory.dropped[0].id)];   /* read before */
     memcpy(id,aw_state.inventory.dropped[i].id,sizeof(id));                     /* the pick-up empties the row */
     if(!AW_InventoryPickup(&aw_state,i)){
         AW_InventoryRefused(drop_label[i],aw_state.inventory.dropped[i].id,aw_state.inventory.dropped[i].count);return 1;}
     taken_sound(id);                                                            /* ITEM-UP-DOWN-SOUNDS-SILENT-73 */
     AW_UIPickupTaken(drop_label[i],count,3);}
    AW_CombatEquipmentChanged();ED_Free(drop_entity[i]);drop_entity[i]=NULL;return 1;
}
/* NIGHT-EYE-DETECT-NO-EFFECT-71 (v0.0.72): Detect Key and Detect Enchantment over the placed items, the containers and
 * the player's drops (aw_inventory.h; the rules and the actors: aw_detect.c). An id's bits are kept once read (the
 * records never change); a placed item's in its row (a new place reads its rows again). */
typedef struct {char id[33];unsigned char bits;} detect_bits_t;
static detect_bits_t *detect_kept;static int detect_kept_used,detect_kept_next;
int AW_InventoryDetectBits(const char *id){
    aw_inventory_item_t item;detect_bits_t *k;int i,bits;
    if(!id || !id[0])return 0;
    for(i=0;detect_kept && i<detect_kept_used;i++)if(!AW_InventoryCompare(detect_kept[i].id,id))return detect_kept[i].bits;
    /* OpenMW 0.53 getEnchantment non-empty (a made item's is its own), isKey (the catalogue's key flag) */
    bits=AW_InventoryRead(id,&item)?(item.enchantment[0]?AW_DETECT_HAS_ENCHANTMENT:0)|
                                    ((item.flags&AW_INV_KEY)?AW_DETECT_HAS_KEY:0):0;
    if(!detect_kept && !(detect_kept=(detect_bits_t *)AW_TryMalloc(AW_INVENTORY_DETECT_KEPT*sizeof(*detect_kept))))
        return bits;
    if(strlen(id)>=sizeof(detect_kept[0].id))return bits;
    if(detect_kept_used<AW_INVENTORY_DETECT_KEPT)k=&detect_kept[detect_kept_used++];
    else{k=&detect_kept[detect_kept_next];detect_kept_next=(detect_kept_next+1)%AW_INVENTORY_DETECT_KEPT;}
    Q_strcpy_bounded(k->id,id,sizeof(k->id));k->bits=(unsigned char)bits;
    return bits;
}
/* nearer than RANGE (engine units) to AT: the original's test (worldimp.cpp 3364-3366, at the range is out) */
static int detect_near(const float at[3],float range,const float place[3]){
    vec3_t d;
    VectorSubtract(place,at,d);
    return range>0 && DotProduct(d,d)<range*range;
}
int AW_InventoryDetect(const float at[3],float range,int want,
                       void (*visit)(void *context,const float place[3],unsigned reference,int has),void *context,
                       unsigned long seen[4]){
    int i,j,n=0,reads=0,bits,count;float shift[3];vec3_t place;char id[FOCUS_ID+1];
    aw_container_item_t items[AW_CONTAINER_ITEMS];
    seen[0]=seen[1]=seen[2]=seen[3]=0;
    if(!visit || !want || !(range>0) || !sv.active)return 0;
    /* the place's rows, read again on a new map or cell (as aw_placed.c does every client frame, AW_PlacedRefresh) */
    if(svs.maxclients==1 && svs.clients && svs.clients[0].edict)focus_refresh(svs.clients[0].edict);
    if(focus_rows && focus_world==sv.worldmodel){
        if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);
        for(i=0;i<focus_count;i++){
            focus_row_t *row=&focus_rows[i];
            if((row->kind!='I' && row->kind!='C') || row->edict)continue;   /* outside this map */
            VectorAdd(row->at,shift,place);
            if(!detect_near(at,range,place) || AW_ObjectDisabled(row->reference))continue;   /* a take disables it */
            if(row->kind=='I'){
                /* a placed item by its own record (needToAdd(ptr), worldimp.cpp 3415-3416): its id from the loaded
                 * area's row, else focus.awf; at most AW_INVENTORY_DETECT_READS such reads a call (a place without its
                 * area tables reads the file for each), the rest go on in the next call */
                seen[0]++;
                if(!(row->detect&FOCUS_DETECT_READ)){
                    if(reads>=AW_INVENTORY_DETECT_READS){seen[3]++;continue;}
                    reads++;
                    row->detect=(unsigned char)(FOCUS_DETECT_READ|(placed_id(row->reference,id)?AW_InventoryDetectBits(id):0));
                }
                bits=row->detect&(AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT);
            }else{
                /* a container by its contents now (the data's list with the world change list's: a take, a put, a
                 * levelled roll), worldimp.cpp 3402-3411; an unopened one by its data's list (3377-3399): the same here */
                seen[1]++;
                count=AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,NULL);
                for(j=bits=0;j<count && (bits&want)!=want;j++)if(items[j].count>0)bits|=AW_InventoryDetectBits(items[j].id);
            }
            if(bits&want){visit(context,place,row->reference,bits);n++;}
        }
    }
    /* what the player dropped: the world change list's drops (CELL-CHANGES-59), else the inventory's own */
    if(aw_ledger_on){
        for(i=0;i<map_drop_count;i++){
            edict_t *e=map_drops[i].e;int k;
            if(!e || e->free || !detect_near(at,range,e->v.origin))continue;
            seen[2]++;
            if((k=AW_LedgerFind(&aw_ledger,map_drops[i].key))<0 || !aw_ledger.row[k].extra)continue;
            if((bits=AW_InventoryDetectBits(aw_ledger.row[k].extra->item))&want){visit(context,e->v.origin,0,bits);n++;}
        }
    }else for(i=0;i<AW_INVENTORY_DROPS;i++){
        edict_t *e=drop_entity[i];
        if(!e || e->free || aw_state.inventory.dropped[i].count<=0 || !detect_near(at,range,e->v.origin))continue;
        seen[2]++;
        if((bits=AW_InventoryDetectBits(aw_state.inventory.dropped[i].id))&want){visit(context,e->v.origin,0,bits);n++;}
    }
    return n;
}
/* BARTER-STOCK-OWNED-CONTAINERS-MISSING-75 (aw_inventory.h): a merchant's wares out of this place's rows. A row is
 * this map's (no edict of another, as AW_InventoryDetect reads them), owned (its row flag, then its owner by the owner
 * list or the loaded area, by record and never by faction: worldimp.cpp 2508 and 2529 compare the owner with the
 * NPC's record id) and still in the world (not taken or disabled). A container's contents are its contents now (the
 * data's with the world change list's; a levelled entry rolled as at its first open); an organic one is left out (the
 * contents list's flag 4: the flora; worldimp.cpp 2504-2506 leaves out a container without capacity, the original's
 * rule; the build's tables carry the organic flag, not the capacity). Nothing is kept: read when the page opens. */
static int owned_by(unsigned reference,const char *owner){
    char who[AW_LEDGER_STOLEN_ID+1];int faction=0;own_rule_t rule;   /* the rank and global rule (locks75): not asked here */
    return container_owner(reference,who,&faction,&rule)>0 && !faction && same_id_ci(who,owner);
}
static const focus_row_t *owned_row(int i,const char *owner){
    const focus_row_t *row=&focus_rows[i];
    if((row->kind!='I' && row->kind!='C') || row->edict || !row->owned || AW_ObjectDisabled(row->reference))return NULL;
    return owned_by(row->reference,owner)?row:NULL;
}
static int owned_place(const char *owner){
    if(!owner || !owner[0] || !sv.active)return 0;
    if(svs.maxclients==1 && svs.clients && svs.clients[0].edict)focus_refresh(svs.clients[0].edict);
    return focus_rows && focus_world==sv.worldmodel;
}
int AW_InventoryOwnedWares(const char *owner,aw_owned_ware_t *out,int max){
    int i,j,n=0,count,flags;char id[FOCUS_ID+1];aw_container_item_t items[AW_CONTAINER_ITEMS];const focus_row_t *row;
    if(!out || max<1 || !owned_place(owner))return 0;
    for(i=0;i<focus_count && n<max;i++){
        if(!(row=owned_row(i,owner)))continue;
        if(row->kind=='I'){   /* a placed thing: one (a take moves one, take_row) */
            if(!placed_id(row->reference,id))continue;
            Q_strcpy_bounded(out[n].id,id,sizeof(out[n].id));out[n].count=1;out[n].source=row->reference;out[n].loose=1;n++;
            continue;
        }
        flags=0;
        if((count=AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,&flags))<=0 || (flags&4))continue;
        for(j=0;j<count && n<max;j++){
            if(items[j].count<=0 || !items[j].id[0])continue;
            Q_strcpy_bounded(out[n].id,items[j].id,sizeof(out[n].id));out[n].count=items[j].count;
            out[n].source=row->reference;out[n].loose=0;n++;
        }
    }
    return n;
}
int AW_InventoryOwnedTake(const char *owner,const char *id,int past){
    int i,j,pass,count,flags;char got[FOCUS_ID+1];aw_container_item_t items[AW_CONTAINER_ITEMS];const focus_row_t *row;
    if(!id || !id[0] || !owned_place(owner))return 0;
    for(pass=0;pass<2;pass++)   /* the containers first, then the loose things (containeritemmodel.cpp 126-157) */
        for(i=0;i<focus_count;i++){
            if(!(row=owned_row(i,owner)) || row->kind!=(pass?'I':'C'))continue;
            if(pass){
                if(!placed_id(row->reference,got) || !same_id_ci(got,id))continue;
                return AW_ObjectTake(row->reference,0);   /* bought, not stolen: hidden and saved as taken */
            }
            flags=0;
            if((count=AW_ContainerContents(row->reference,items,AW_CONTAINER_ITEMS,&flags))<=0 || (flags&4))continue;
            for(j=0;j<count && !(items[j].count>0 && same_id_ci(items[j].id,id));j++);
            if(j==count)continue;
            if(!container_restocks(row->reference,id))return AW_ContainerChange(row->reference,id,-1,0)==1;
            /* MERCHANT-RESTOCK-WARES-RUN-OUT-75: a restocking thing is sold and stays (before, it left the chest for good) */
            if(past<items[j].count)return 2;
            past-=items[j].count;   /* this offer has had them all: the next place */
        }
    return 0;
}
#endif
