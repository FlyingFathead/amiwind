/* SPDX-License-Identifier: GPL-3.0-only
 * SCRIPTED-ITEMS-IN-PLAY-70: an item that leaves an equipment slot of the player's tells its script (aw_inventory.h
 * aw_inventory_slot_left; aw_mwhost.c slot_left sets its OnPCEquip back to 0), whatever took it off, as OpenMW 0.53
 * mwworld/inventorystore.cpp unequipSlot does on every route: another item into the slot (mwworld/actionequip.cpp), the
 * two-handed weapon and the shield, the rings' turn (the ring that moves to the left hand is unequipped from the right
 * one first, actionequip.cpp 88-98), Unequip, a drop of the worn copy by the old drop list and by the world change list
 * (the window's drop and OpDrop unequip first: mwgui/inventorywindow.cpp ensureSelectedItemUnequipped,
 * mwscript/miscextensions.cpp OpDrop). A script's RemoveItem of the last worn copy does not tell it (InventoryStore::
 * remove empties the slot with no copy left, and unequipSlot skips the script then), nor does a drop that takes an
 * unworn copy. Before the fix only the window's own Unequip reset OnPCEquip: a uniform swapped for another cuirass kept
 * WearingLegionUni at 1, and Sunder put away by drawing another weapon went on hurting. */
#include <assert.h>
#include <string.h>
#include <stdio.h>
#include "aw_maps.h"
#include "aw_ledger.h"
#include "aw_inventory.h"
static aw_state_t state;
static aw_ledger_t list;
static aw_inventory_item_t cuirass,legion,shield,claymore,ring1,ring2,ring3,sunder;
static const aw_inventory_item_t *held_right,*held_left;
static char told_ids[32][64];static int told_count;
static void slot_left(aw_state_t *s,const char *id){
    assert(s==&state && told_count<32);
    strcpy(told_ids[told_count++],id);
}
static int told(const char *id){int i,n=0;for(i=0;i<told_count;i++)n+=!strcmp(told_ids[i],id);return n;}
static int hand(int slot,aw_inventory_item_t *out){
    const aw_inventory_item_t *h=slot==AW_SLOT_RIGHT?held_right:slot==AW_SLOT_LEFT?held_left:NULL;
    if(!h || !state.inventory.equipped[slot][0])return 0;
    *out=*h;return 1;
}
static void item(aw_inventory_item_t *it,const char *id,int category,int subtype,unsigned slots,int count){
    memset(it,0,sizeof(*it));strcpy(it->id,id);it->category=category;it->subtype=subtype;it->slots=slots;
    it->flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED|AW_INV_DROP;it->health=100;strcpy(it->model,"progs/items/m.mdl");
    assert(AW_ItemAdd(&state,id,count));
}
static int worn(int slot,const char *id){return !strcmp(state.inventory.equipped[slot],id);}
int main(void){
    float at[3]={1,2,3};
    memset(&state,0,sizeof(state));
    item(&cuirass,"chitin cuirass",AW_INV_ARMOUR,1,1U<<AW_SLOT_CUIRASS,1);
    item(&legion,"imperial_chain_cuirass",AW_INV_ARMOUR,1,1U<<AW_SLOT_CUIRASS,2);
    item(&shield,"chitin_shield",AW_INV_ARMOUR,8,1U<<AW_SLOT_LEFT,1);
    item(&claymore,"iron claymore",AW_INV_WEAPON,0,1U<<AW_SLOT_RIGHT,1);claymore.weapon=3;
    item(&sunder,"sunder",AW_INV_WEAPON,0,1U<<AW_SLOT_RIGHT,1);sunder.weapon=4;
    item(&ring1,"ring_1",AW_INV_CLOTHING,8,(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING),1);
    item(&ring2,"ring_2",AW_INV_CLOTHING,8,(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING),1);
    item(&ring3,"ring_3",AW_INV_CLOTHING,8,(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING),1);
    aw_inventory_hand_item=hand;aw_inventory_slot_left=slot_left;
    /* 1 the uniform worn, then another cuirass into its slot: the uniform is told, the new one is not */
    assert(AW_InventoryEquip(&state,&legion) && worn(AW_SLOT_CUIRASS,legion.id) && !told_count);
    assert(AW_InventoryEquip(&state,&cuirass) && worn(AW_SLOT_CUIRASS,cuirass.id));
    assert(told(legion.id)==1 && !told(cuirass.id) && told_count==1);
    /* 2 the window's Unequip: told */
    assert(AW_InventoryUnequip(&state,cuirass.id)==1 && told(cuirass.id)==1 && told_count==2);
    /* 3 Sunder held, then the claymore into the right hand: Sunder is told */
    assert(AW_InventoryEquip(&state,&sunder) && worn(AW_SLOT_RIGHT,sunder.id));
    assert(AW_InventoryEquip(&state,&claymore) && worn(AW_SLOT_RIGHT,claymore.id) && told(sunder.id)==1);
    /* 4 the shield takes the two-handed weapon out of the right hand: the claymore is told; then the claymore takes the
     * shield off the left hand: the shield is told */
    held_right=&claymore;
    assert(AW_InventoryEquip(&state,&shield) && worn(AW_SLOT_LEFT,shield.id) && !state.inventory.equipped[AW_SLOT_RIGHT][0]);
    assert(told(claymore.id)==1);
    held_right=NULL;held_left=&shield;
    assert(AW_InventoryEquip(&state,&claymore) && !state.inventory.equipped[AW_SLOT_LEFT][0] && told(shield.id)==1);
    held_left=NULL;
    /* 5 the rings' turn: ring 1 leaves the left hand, ring 2 moves there from the right one, ring 3 goes right: rings 1
     * and 2 are told (each slot of the turn was unequipped), ring 3 is not */
    told_count=0;
    assert(AW_InventoryEquip(&state,&ring1) && AW_InventoryEquip(&state,&ring2) && !told_count);
    assert(AW_InventoryEquip(&state,&ring3) && worn(AW_SLOT_LRING,ring2.id) && worn(AW_SLOT_RRING,ring3.id));
    assert(told(ring1.id)==1 && told(ring2.id)==1 && !told(ring3.id) && told_count==2);
    /* 6 a drop of the last copy, worn, by the old drop list: told once (its slot was emptied on the way out) */
    told_count=0;
    assert(AW_InventoryDrop(&state,&ring3,1,"seyda",at,0)>=0 && !AW_InventoryEquipped(&state,ring3.id));
    assert(told(ring3.id)==1 && told_count==1);
    /* 7 two uniforms, one worn: a drop of one takes the unworn copy, nothing is told; a drop of the other (the worn one,
     * the last) by the world change list tells it */
    told_count=0;
    assert(AW_InventoryEquip(&state,&legion) && worn(AW_SLOT_CUIRASS,legion.id) && !told_count);
    assert(AW_LedgerDrop(&state,&list,&legion,1,AW_AT_CELL,0,at,0) && worn(AW_SLOT_CUIRASS,legion.id) && !told_count);
    assert(AW_LedgerDrop(&state,&list,&legion,1,AW_AT_CELL,0,at,0) && !AW_InventoryEquipped(&state,legion.id));
    assert(told(legion.id)==1 && told_count==1);
    /* 8 a script's RemoveItem of the last worn copy (AW_ItemAdd): not told, as OpenMW's remove() then unequipSlot */
    told_count=0;
    assert(AW_InventoryEquip(&state,&ring1) && AW_InventoryEquipped(&state,ring1.id)==1);
    assert(AW_ItemAdd(&state,ring1.id,-1) && !AW_InventoryEquipped(&state,ring1.id) && !told_count);
    /* 9 nothing told without the hook (the fixtures and an engine without the scripts) */
    aw_inventory_slot_left=NULL;
    assert(AW_InventoryEquip(&state,&ring2) && AW_InventoryUnequip(&state,ring2.id)==1 && !told_count);
    puts("unequip tells the item's script: another item into the slot, the two-handed weapon and the shield, the rings' "
         "turn, Unequip, the last worn copy dropped (both drop lists); not RemoveItem, not an unworn copy's drop: pass");
    return 0;
}
