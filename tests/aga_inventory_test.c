/* SPDX-License-Identifier: GPL-3.0-only
 * Real state/rule transactions: no original game data or fabricated inventory. */
#include <assert.h>
#include <string.h>
#include <math.h>
#include <stdio.h>
#include "aw_inventory.h"
static aw_state_t state,prior;
static aw_inventory_item_t ring,other,third;
/* ARMOUR-PIECE-NO-WEAR-73 (declared where they are used): weak, so the fixture fails on the code before them */
int AW_InventorySlotWear(aw_state_t *s,int slot,float health,int points) __attribute__((weak));
float AW_InventoryNextCopyCondition(aw_state_t *s,const char *id) __attribute__((weak));
/* the engine's hand lookup (AW_InventoryEquippedItem), here: what the test says the hands hold */
/* ENCUMBRANCE-INCOMPLETE-61: the weights the engine reads from the records, here by name */
static int fixture_weight(const char *id,float *weight){
    if(!strcmp(id,"heavy")){*weight=10;return 1;}
    if(!strncmp(id,"light",5)){*weight=.5f;return 1;}
    return 0;
}
static aw_state_t *test_hands;static const aw_inventory_item_t *test_right,*test_left;
static int test_hand(int slot,aw_inventory_item_t *out){
    const aw_inventory_item_t *held=slot==AW_SLOT_RIGHT?test_right:slot==AW_SLOT_LEFT?test_left:NULL;
    if(!held || !test_hands || !test_hands->inventory.equipped[slot][0])return 0;
    *out=*held;return 1;
}
int main(void){
    int drop,i;float pos[3]={1,2,3};
    memset(&ring,0,sizeof(ring));strcpy(ring.id,"ring_a");
    strcpy(ring.model,"progs/inventory/test.mdl");
    ring.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED|AW_INV_DROP;
    ring.slots=(1U<<AW_SLOT_LRING)|(1U<<AW_SLOT_RRING);
    other=third=ring;strcpy(other.id,"ring_b");strcpy(third.id,"ring_c");
    prior=state;assert(!AW_InventoryEquip(&state,&ring));assert(!memcmp(&state,&prior,sizeof(state)));
    assert(AW_ItemAdd(&state,ring.id,2));assert(AW_ItemAdd(&state,other.id,1));assert(AW_ItemAdd(&state,third.id,1));
    assert(AW_InventoryEquip(&state,&ring));assert(!strcmp(state.inventory.equipped[AW_SLOT_LRING],ring.id));
    assert(AW_InventoryEquip(&state,&other));assert(AW_InventoryEquip(&state,&third));
    assert(!strcmp(state.inventory.equipped[AW_SLOT_LRING],other.id));
    assert(!strcmp(state.inventory.equipped[AW_SLOT_RRING],third.id));
    prior=state;assert(!AW_InventoryEquipSlot(&state,&ring,99));assert(!memcmp(&state,&prior,sizeof(state)));
    ring.flags&=~AW_INV_EQUIP_SUPPORTED;assert(!AW_InventoryEquip(&state,&ring));ring.flags|=AW_INV_EQUIP_SUPPORTED;
    assert(AW_InventoryEquip(&state,&ring));assert(AW_InventoryEquipped(&state,ring.id)==1);
    prior=state;pos[2]=NAN;assert(AW_InventoryDrop(&state,&ring,1,"seyda",pos,0)<0);
    assert(!memcmp(&state,&prior,sizeof(state)));pos[2]=3;
    assert(AW_InventoryDrop(&state,&ring,3,"seyda",pos,0)<0);
    drop=AW_InventoryDrop(&state,&ring,1,"seyda",pos,0);assert(drop>=0);
    assert(AW_StateGet(&state,AW_ITEM,ring.id)==1 && state.inventory.dropped[drop].count==1);
    assert(AW_InventoryEquipped(&state,ring.id)==1);
    assert(AW_InventoryPickup(&state,drop));assert(AW_StateGet(&state,AW_ITEM,ring.id)==2);
    assert(!AW_InventoryPickup(&state,drop));
    drop=AW_InventoryDrop(&state,&ring,2,"seyda",pos,0);assert(drop>=0);
    assert(!AW_InventoryEquipped(&state,ring.id));assert(AW_StateGet(&state,AW_ITEM,ring.id)==0);
    for(i=0;i<AW_INVENTORY_DROPS;i++)if(!state.inventory.dropped[i].count)state.inventory.dropped[i]=state.inventory.dropped[drop];
    prior=state;assert(AW_InventoryDrop(&state,&other,1,"seyda",pos,0)<0);assert(!memcmp(&state,&prior,sizeof(state)));
    memset(&state,0,sizeof(state));strcpy(state.inventory.dropped[0].id,"unknown_item");state.inventory.dropped[0].count=1;state.inventory.dropped[0].serial=1;
    /* INVENTORY-ORIGINAL-LIMITS-61: no kind limit: with 400 kinds carried a new kind is taken; a row whose count fell
     * to 0 takes the next new kind in its place, its condition mark gone with the last one */
    for(i=0;i<400;i++){char name[32];sprintf(name,"item%d",i);assert(AW_ItemAdd(&state,name,1));}
    assert(AW_ItemCount(&state)==400 && AW_StateGet(&state,AW_ITEM,"item399")==1 && AW_StateGet(&state,AW_ITEM,"ITEM250")==1);
    assert(AW_ItemRefusal(&state,"unknown_item",1)==AW_ITEM_OK && AW_ItemRoom(&state)>0);
    assert(AW_ItemAdd(&state,"item3",INT32_MAX-1) && AW_ItemRefusal(&state,"item3",1)==AW_ITEM_TOO_MANY);
    AW_ItemMark(&state,100,AW_ITEM_CONDITION,.5f);assert(AW_ITEM_HAS(&state,100,AW_ITEM_CONDITION));
    assert(AW_ItemAdd(&state,"item100",-1) && !AW_ITEM_HAS(&state,100,AW_ITEM_CONDITION));
    assert(!strcmp(AW_ItemRefusalText(&state,AW_ITEM_FULL),"not enough memory for another kind of item (399 kinds carried)"));
    assert(AW_InventoryPickup(&state,0) && !strcmp(AW_ITEM_ID(&state,100),"unknown_item"));
    assert(AW_ItemCount(&state)==400 && AW_StateGet(&state,AW_ITEM,"unknown_item")==1 && !AW_StateGet(&state,AW_ITEM,"item100"));
    assert(AW_ItemAdd(&state,"kind400",1) && AW_ItemCount(&state)==401 && AW_ItemIndex(&state,"kind400")==400);
    assert(AW_ItemAdd(&state,"never_held",0) && AW_ItemCount(&state)==401);   /* none of it: no row */
    /* DBG-GIVE-MONEY-62: the gold limit 999,999,999 (aw_state.h AW_GOLD_MAX): a gain past it is kept up to it, never
     * refused or wrapped; at the limit nothing more; spending works from it; any case of the id; a loaded save's row too;
     * other items keep the 32-bit limit. The count column shows it in four characters (OpenMW getCountString). */
    {
        aw_state_t g;char text[16];
        memset(&g,0,sizeof(g));
        assert(AW_GOLD_MAX==999999999L);
        assert(AW_ItemAdd(&g,"gold_001",1000000) && AW_StateGet(&g,AW_ITEM,"gold_001")==1000000);
        assert(AW_ItemAdd(&g,"Gold_001",999000000) && AW_StateGet(&g,AW_ITEM,"gold_001")==AW_GOLD_MAX);   /* held */
        assert(AW_ItemAdd(&g,"gold_001",65535) && AW_StateGet(&g,AW_ITEM,"gold_001")==AW_GOLD_MAX);      /* at it */
        assert(AW_StateSet(&g,AW_ITEM,"GOLD_001",INT32_MAX) && AW_StateGet(&g,AW_ITEM,"gold_001")==AW_GOLD_MAX);
        assert(AW_ItemAdd(&g,"gold_001",-1) && AW_StateGet(&g,AW_ITEM,"gold_001")==AW_GOLD_MAX-1);
        assert(AW_ItemAdd(&g,"gold_001",AW_GOLD_MAX) && AW_StateGet(&g,AW_ITEM,"gold_001")==AW_GOLD_MAX); /* no wrap */
        assert(AW_ItemAdd(&g,"gold_005",2000000000) && AW_StateGet(&g,AW_ITEM,"gold_005")==2000000000);  /* not gold_001 */
        assert(AW_GoldCap("gold_001",INT32_MAX)==AW_GOLD_MAX && AW_GoldCap("gold_001",5)==5 && AW_GoldCap("arrow",INT32_MAX)==INT32_MAX);
        AW_ItemsFree(&g);memset(&g,0,sizeof(g));
        assert(AW_ItemAppend(&g,"gold_001",INT32_MAX) && AW_StateGet(&g,AW_ITEM,"gold_001")==AW_GOLD_MAX);   /* a save */
        AW_ItemsFree(&g);
        assert(AW_InventoryCountText(1,text,sizeof(text))==1 && !strcmp(text,"1"));
        AW_InventoryCountText(9999,text,sizeof(text));assert(!strcmp(text,"9999"));
        AW_InventoryCountText(10000,text,sizeof(text));assert(!strcmp(text,"10k"));
        AW_InventoryCountText(999999,text,sizeof(text));assert(!strcmp(text,"999k"));
        AW_InventoryCountText(1000000,text,sizeof(text));assert(!strcmp(text,"1m"));
        AW_InventoryCountText(AW_GOLD_MAX,text,sizeof(text));assert(!strcmp(text,"999m"));
        AW_InventoryCountText(2000000000L,text,sizeof(text));assert(!strcmp(text,"2b"));
        assert(AW_InventoryCountText(5,text,5)==-1);
        printf("gold limit %ld: held on add, set and load; count column 1m / 999m pass\n",(long)AW_GOLD_MAX);
    }
    /* the running weight (ENCUMBRANCE-INCOMPLETE-61): no record weight in these fixtures, so the hook gives it */
    {
        aw_state_t w;int k;
        memset(&w,0,sizeof(w));aw_item_weight=fixture_weight;
        assert(AW_ItemAdd(&w,"heavy",3) && AW_ItemsBurden(&w)==30);           /* 3 x 10 */
        assert(AW_ItemAdd(&w,"light",4) && fabsf(AW_ItemsBurden(&w)-32)<1e-4f); /* + 4 x 0.5 */
        assert(AW_ItemAdd(&w,"heavy",-1) && fabsf(AW_ItemsBurden(&w)-22)<1e-4f);
        assert(AW_ItemAdd(&w,"heavy",-2) && fabsf(AW_ItemsBurden(&w)-2)<1e-4f);
        assert(AW_ItemAdd(&w,"unweighed",5) && fabsf(AW_ItemsBurden(&w)-2)<1e-4f);  /* no record: 0 */
        for(k=0;k<400;k++){char name[32];sprintf(name,"light%d",k);assert(AW_ItemAdd(&w,name,2));}
        assert(fabsf(AW_ItemsBurden(&w)-402)<1e-2f);                         /* 2 + 400 x 2 x 0.5 */
        AW_ItemsWeigh(&w);assert(fabsf(AW_ItemsBurden(&w)-402)<1e-3f);     /* summed again: the same */
        aw_item_weight=NULL;AW_ItemsFree(&w);assert(!AW_ItemCount(&w) && AW_ItemsBurden(&w)==0);
    }
    /* Magic items (HUD-STATS-29): select only an owned Cast Once / When Used item;
     * charge full unless recorded; recharge capped; a spent stack is never dropped
     * (drops do not carry charge yet); losing the item clears the selection. */
    {
        aw_inventory_item_t used=ring,strikes=ring,plain=ring;
        memset(&state,0,sizeof(state));
        strcpy(used.id,"magic_ring");used.enchant_kind=AW_ENCH_USED;used.charge_max=20;strcpy(used.enchantment,"e");
        strcpy(strikes.id,"magic_sword");strikes.enchant_kind=AW_ENCH_STRIKES;strikes.charge_max=100;strcpy(strikes.enchantment,"s");
        strcpy(plain.id,"plain_ring");
        assert(!AW_MagicSelect(&state,&used));                       /* not owned */
        assert(AW_ItemAdd(&state,used.id,1) && AW_ItemAdd(&state,strikes.id,1) && AW_ItemAdd(&state,plain.id,1));
        assert(!AW_MagicSelect(&state,&plain) && !AW_MagicSelect(&state,&strikes));
        assert(AW_MagicSelect(&state,&used) && !strcmp(state.magic.selected,"magic_ring"));
        assert(AW_MagicCharge(&state,&used)==20 && !AW_ITEM_HAS(&state,AW_ItemIndex(&state,used.id),AW_ITEM_CHARGE));
        assert(AW_MagicSetCharge(&state,&used,7) && AW_MagicCharge(&state,&used)==7);
        assert(!AW_MagicSetCharge(&state,&plain,1) && !AW_MagicSetCharge(&state,&used,NAN));
        assert(AW_MagicRecharge(&state,&used,20,.05f) && fabsf(AW_MagicCharge(&state,&used)-8)<1e-4f);
        assert(AW_MagicRecharge(&state,&used,1000,.05f) && AW_MagicCharge(&state,&used)==20 &&
               !AW_ITEM_HAS(&state,AW_ItemIndex(&state,used.id),AW_ITEM_CHARGE));
        assert(!AW_MagicRecharge(&state,&used,10,.05f));                /* full stays full */
        assert(AW_MagicSetCharge(&state,&strikes,1) && AW_MagicRecharge(&state,&strikes,20,.05f));
        assert(AW_MagicSetCharge(&state,&used,3));
        used.flags|=AW_INV_DROP;prior=state;
        assert(AW_InventoryDrop(&state,&used,1,"seyda",pos,0)<0 && !memcmp(&state,&prior,sizeof(state)));
        assert(AW_ItemAdd(&state,used.id,-1));
        assert(!state.magic.selected[0] && AW_MagicCharge(&state,&used)==20);
        assert(AW_MagicCharge(&state,&plain)==0);
    }
    /* The debug torch (test only): given once (a saved global marks it), never when switched off,
     * and its burn time never runs out; an ordinary light counts down to 0 (OpenMW actors.cpp). */
    {
        aw_inventory_item_t torch,lamp;
        memset(&state,0,sizeof(state));
        prior=state;assert(!AW_DebugTorchGrant(&state,0));assert(!memcmp(&state,&prior,sizeof(state)));
        assert(AW_DebugTorchGrant(&state,1));
        assert(AW_StateGet(&state,AW_ITEM,AW_DEBUG_TORCH_ID)==1 && AW_StateGet(&state,AW_GLOBAL,AW_DEBUG_TORCH_GRANTED)==1);
        prior=state;assert(!AW_DebugTorchGrant(&state,1));assert(!memcmp(&state,&prior,sizeof(state)));  /* second exit, reload */
        assert(AW_ItemAdd(&state,AW_DEBUG_TORCH_ID,-1));assert(!AW_DebugTorchGrant(&state,1));          /* dropped or sold: not again */
        assert(AW_StateGet(&state,AW_ITEM,AW_DEBUG_TORCH_ID)==0);
        memset(&state,0,sizeof(state));
        for(i=0;i<400;i++){char name[32];sprintf(name,"item%d",i);assert(AW_ItemAdd(&state,name,1));}
        assert(AW_DebugTorchGrant(&state,1) && AW_StateGet(&state,AW_ITEM,AW_DEBUG_TORCH_ID)==1);  /* 400 kinds: no limit */
        assert(AW_StateGet(&state,AW_GLOBAL,AW_DEBUG_TORCH_GRANTED)==1 && AW_ItemCount(&state)==401);
        memset(&torch,0,sizeof(torch));strcpy(torch.id,AW_DEBUG_TORCH_ID);torch.flags=AW_INV_LIGHT;
        torch.light_time=AW_LIGHT_INFINITE;lamp=torch;lamp.light_time=210;
        assert(AW_LightBurn(&torch,AW_LIGHT_INFINITE,3600)==AW_LIGHT_INFINITE);
        assert(AW_LightBurn(&torch,AW_LIGHT_INFINITE,1e9f)==AW_LIGHT_INFINITE);
        assert(AW_LightBurn(&lamp,210,10)==200 && AW_LightBurn(&lamp,5,10)==0 && AW_LightBurn(&lamp,0,1)==0);
        lamp.flags=0;assert(AW_LightBurn(&lamp,210,10)==0);   /* not a light */
    }
    {   /* TORCH-FUEL-29: the held light burns down (OpenMW 0.53 actors.cpp updateEquippedLight): its time left is the worn
         * copy's condition share of the record's time; at 0 that copy goes and the hand is empty (no other copy taken
         * up); the kind's other copies keep their full time; a light of -1 never runs out; a light not held is not
         * touched. Before it, nothing burnt: these functions did not exist and a held light lasted for ever. */
        static aw_inventory_item_t lantern,torch2,forever;static aw_state_t before;int k;
        memset(&state,0,sizeof(state));
        memset(&lantern,0,sizeof(lantern));strcpy(lantern.id,"light_de_lantern_02");lantern.category=AW_INV_MISC;
        lantern.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED|AW_INV_DROP|AW_INV_LIGHT;lantern.slots=1U<<AW_SLOT_LEFT;
        lantern.light_time=150;
        torch2=lantern;strcpy(torch2.id,"torch");torch2.light_time=210;
        forever=lantern;strcpy(forever.id,AW_DEBUG_TORCH_ID);forever.light_time=AW_LIGHT_INFINITE;
        /* carried, not held: nothing burns */
        assert(AW_ItemAdd(&state,lantern.id,1));
        before=state;assert(AW_InventoryLightBurn(&state,&lantern,10)==-1 && AW_InventoryLightLeft(&state,&lantern)==0);
        assert(!memcmp(&state.inventory,&before.inventory,sizeof(state.inventory)));
        /* the one lantern held: its record's 150 s; after 50 s, 100 s left, on the kind (its one copy) */
        assert(AW_InventoryEquip(&state,&lantern) && AW_InventoryLightLeft(&state,&lantern)==150);
        assert(AW_InventoryLightBurn(&state,&lantern,50)==1);
        assert(fabsf(AW_InventoryLightLeft(&state,&lantern)-100)<.01f);
        assert(AW_ITEM_HAS(&state,AW_ItemIndex(&state,lantern.id),AW_ITEM_CONDITION));
        assert(!AW_ITEM_HAS(&state,AW_ItemIndex(&state,lantern.id),AW_ITEM_CHARGE));   /* never an enchantment's charge */
        assert(AW_InventoryLightBurn(&state,&lantern,0)==1 && AW_InventoryLightBurn(&state,&lantern,-5)==1);
        assert(fabsf(AW_InventoryLightLeft(&state,&lantern)-100)<.01f);   /* no time, no burn */
        /* taken off and held again: the time it had */
        assert(AW_InventoryUnequip(&state,lantern.id)==1 && AW_InventoryLightBurn(&state,&lantern,10)==-1);
        assert(AW_InventoryEquip(&state,&lantern) && fabsf(AW_InventoryLightLeft(&state,&lantern)-100)<.01f);
        /* it burns out: gone from the inventory, the left hand empty, nothing left to burn */
        assert(AW_InventoryLightBurn(&state,&lantern,99.5f)==1);
        assert(AW_InventoryLightBurn(&state,&lantern,1)==0);
        assert(AW_StateGet(&state,AW_ITEM,lantern.id)==0 && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        assert(!AW_ITEM_HAS(&state,AW_ItemIndex(&state,lantern.id),AW_ITEM_CONDITION));
        assert(AW_InventoryLightBurn(&state,&lantern,1)==-1);
        /* three torches: the held one is its own copy and burns alone; the other two keep their full time; at 0 the held
         * one goes, two stay, and the hand is empty (the player's slot is never refilled) */
        assert(AW_ItemAdd(&state,torch2.id,3) && AW_InventoryEquip(&state,&torch2));
        assert(AW_InventoryLightBurn(&state,&torch2,200)==1);
        k=AW_ItemIndex(&state,torch2.id);
        assert(AW_ItemPlain(&state,k)==2 && !AW_ITEM_HAS(&state,k,AW_ITEM_CONDITION) && AW_ItemInstCount(&state)==1);
        assert(fabsf(AW_InventoryLightLeft(&state,&torch2)-10)<.01f);
        assert(AW_InventoryLightBurn(&state,&torch2,10.5f)==0);
        assert(AW_StateGet(&state,AW_ITEM,torch2.id)==2 && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        assert(AW_ItemInstCount(&state)==0 && !AW_ITEM_HAS(&state,k,AW_ITEM_CONDITION));
        /* the next one held has its full time */
        assert(AW_InventoryEquip(&state,&torch2) && AW_InventoryLightLeft(&state,&torch2)==210);
        /* a light that never runs out is never touched */
        assert(AW_ItemAdd(&state,forever.id,1) && AW_InventoryEquip(&state,&forever));
        assert(!strcmp(state.inventory.equipped[AW_SLOT_LEFT],forever.id) && AW_InventoryLightLeft(&state,&forever)==AW_LIGHT_INFINITE);
        before=state;assert(AW_InventoryLightBurn(&state,&forever,1e9f)==1);
        assert(!memcmp(&before.inventory,&state.inventory,sizeof(state.inventory)) && AW_StateGet(&state,AW_ITEM,forever.id)==1);
        memset(&state,0,sizeof(state));
    }
    {   /* LIGHT-TIME-ZERO-BURNT-OUT-73: a light whose record time is 0 is already burnt out (UESP Morrowind:Lights; OpenMW
         * 0.53 actors.cpp updateEquippedLight: only -1 never runs out, 0 is taken at the next update): held, it has 0 left
         * and goes at its first burn, the hand empty, the kind's other copy kept. Before it, the catalogue made it -1.
         * PLAYER-LIGHT-WATER-NOT-OUT-73: the held light goes out in the water (actors.cpp 1137-1146): AW_InventoryLightOut
         * takes its copy whatever time it has left, a light of -1 too; a light not held is never touched. Before it, the
         * player's light stayed lit and carried in the water. */
        static aw_inventory_item_t dead,lamp,endless,debugtorch,sword;static aw_state_t before;
        memset(&state,0,sizeof(state));
        memset(&dead,0,sizeof(dead));strcpy(dead.id,"light_com_torch_burnedout_01");dead.category=AW_INV_MISC;
        dead.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED|AW_INV_DROP|AW_INV_LIGHT;dead.slots=1U<<AW_SLOT_LEFT;dead.light_time=0;
        lamp=dead;strcpy(lamp.id,"light_de_lantern_02");lamp.light_time=150;
        endless=dead;strcpy(endless.id,"light_com_candle_03_64");endless.light_time=AW_LIGHT_INFINITE;
        debugtorch=endless;strcpy(debugtorch.id,AW_DEBUG_TORCH_ID);
        /* time 0, two carried, one held: nothing left; no time passed, nothing happens; the first burn takes it */
        assert(AW_ItemAdd(&state,dead.id,2) && AW_InventoryEquip(&state,&dead));
        assert(AW_InventoryLightLeft(&state,&dead)==0);
        assert(AW_InventoryLightBurn(&state,&dead,0)==1 && AW_StateGet(&state,AW_ITEM,dead.id)==2);
        assert(AW_InventoryLightBurn(&state,&dead,.02f)==0);
        assert(AW_StateGet(&state,AW_ITEM,dead.id)==1 && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        assert(AW_InventoryLightBurn(&state,&dead,.02f)==-1 && AW_StateGet(&state,AW_ITEM,dead.id)==1);   /* not held now */
        /* the last one held: gone at once, nothing of the kind left */
        assert(AW_InventoryEquip(&state,&dead) && AW_InventoryLightBurn(&state,&dead,1)==0);
        assert(AW_StateGet(&state,AW_ITEM,dead.id)==0 && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        /* the water: the held lantern goes out with time left (its own copy, burnt to 100 s), the other one keeps its full
         * time and is not taken up */
        assert(AW_ItemAdd(&state,lamp.id,2) && AW_InventoryEquip(&state,&lamp));
        assert(AW_InventoryLightBurn(&state,&lamp,50)==1 && AW_ItemInstCount(&state)==1);
        assert(AW_InventoryLightOut(&state,&lamp)==0);
        assert(AW_StateGet(&state,AW_ITEM,lamp.id)==1 && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        assert(AW_ItemInstCount(&state)==0 && !AW_ITEM_HAS(&state,AW_ItemIndex(&state,lamp.id),AW_ITEM_CONDITION));
        /* not held: never touched */
        before=state;assert(AW_InventoryLightOut(&state,&lamp)==-1);
        assert(!memcmp(&before.inventory,&state.inventory,sizeof(state.inventory)));
        /* a game light that never runs out goes out in the water too */
        assert(AW_ItemAdd(&state,endless.id,1) && AW_InventoryEquip(&state,&endless));
        assert(AW_InventoryLightOut(&state,&endless)==0);
        assert(AW_StateGet(&state,AW_ITEM,endless.id)==0 && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        /* DEBUG-TORCH-OUT-IN-WATER-73: the debug torch never goes out: held and counted after the water, nothing changed
         * (before it, this test made the debug torch go out like any light of -1) */
        assert(AW_ItemAdd(&state,debugtorch.id,1) && AW_InventoryEquip(&state,&debugtorch));
        before=state;assert(AW_InventoryLightOut(&state,&debugtorch)==1);
        assert(AW_StateGet(&state,AW_ITEM,debugtorch.id)==1 && !strcmp(state.inventory.equipped[AW_SLOT_LEFT],debugtorch.id));
        assert(!memcmp(&before.inventory,&state.inventory,sizeof(state.inventory)));
        assert(AW_InventoryLightBurn(&state,&debugtorch,1000)==1 && AW_StateGet(&state,AW_ITEM,debugtorch.id)==1);
        assert(AW_InventoryUnequip(&state,debugtorch.id) && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        /* not a light, and no item: refused, nothing changed */
        sword=dead;strcpy(sword.id,"steel longsword");sword.flags&=~AW_INV_LIGHT;
        before=state;assert(AW_InventoryLightOut(&state,&sword)==-1 && AW_InventoryLightOut(&state,NULL)==-1);
        assert(AW_InventoryLightOut(NULL,&lamp)==-1 && !memcmp(&before.inventory,&state.inventory,sizeof(state.inventory)));
        memset(&state,0,sizeof(state));
    }
    {   /* worn armour and the hands (OpenMW armor.cpp getEquipmentSlots and canBeEquipped, weapon.cpp, actionequip.cpp) */
        static aw_inventory_item_t claymore,sword,shield,helm,bracer;
        assert(AW_InventoryArmourSlot(0)==AW_SLOT_HELMET && AW_InventoryArmourSlot(1)==AW_SLOT_CUIRASS &&
               AW_InventoryArmourSlot(4)==AW_SLOT_GREAVES && AW_InventoryArmourSlot(5)==AW_SLOT_BOOTS &&
               AW_InventoryArmourSlot(8)==AW_SLOT_LEFT && AW_InventoryArmourSlot(9)==AW_SLOT_LGAUNTLET &&
               AW_InventoryArmourSlot(10)==AW_SLOT_RGAUNTLET && AW_InventoryArmourSlot(11)==-1 && AW_InventoryArmourSlot(-1)==-1);
        assert(AW_InventoryHitSlot(AW_SLOT_CUIRASS)==0 && AW_InventoryHitSlot(AW_SLOT_HELMET)==1 &&
               AW_InventoryHitSlot(AW_SLOT_LEFT)==8 && AW_InventoryHitSlot(AW_SLOT_RIGHT)==-1 && AW_InventoryHitSlot(AW_SLOT_LRING)==-1);
        memset(&state,0,sizeof(state));
        memset(&claymore,0,sizeof(claymore));strcpy(claymore.id,"steel claymore");claymore.category=AW_INV_WEAPON;
        claymore.weapon=3;claymore.slots=1U<<AW_SLOT_RIGHT;claymore.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;
        sword=claymore;strcpy(sword.id,"steel longsword");sword.weapon=2;
        memset(&shield,0,sizeof(shield));strcpy(shield.id,"steel_shield");shield.category=AW_INV_ARMOUR;shield.subtype=8;
        shield.slots=1U<<AW_SLOT_LEFT;shield.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;
        helm=shield;strcpy(helm.id,"iron_helmet");helm.subtype=0;helm.slots=1U<<AW_SLOT_HELMET;
        bracer=shield;strcpy(bracer.id,"cloth bracer left");bracer.subtype=9;bracer.slots=1U<<AW_SLOT_LGAUNTLET;
        assert(AW_InventoryEquipConflict(&claymore,NULL,&shield)==AW_SLOT_LEFT);
        assert(AW_InventoryEquipConflict(&sword,NULL,&shield)==-1);
        assert(AW_InventoryEquipConflict(&shield,&claymore,NULL)==AW_SLOT_RIGHT);
        assert(AW_InventoryEquipConflict(&shield,&sword,NULL)==-1 && AW_InventoryEquipConflict(&helm,&claymore,&shield)==-1);
        assert(AW_ItemAdd(&state,claymore.id,1) && AW_ItemAdd(&state,shield.id,1) && AW_ItemAdd(&state,helm.id,1) &&
               AW_ItemAdd(&state,bracer.id,1) && AW_ItemAdd(&state,sword.id,1));
        assert(AW_InventoryEquip(&state,&helm) && !strcmp(state.inventory.equipped[AW_SLOT_HELMET],helm.id));
        assert(AW_InventoryEquip(&state,&bracer) && !strcmp(state.inventory.equipped[AW_SLOT_LGAUNTLET],bracer.id));
        /* no hand lookup (the pure fixture): both hands stay as they are */
        assert(AW_InventoryEquip(&state,&shield) && AW_InventoryEquip(&state,&claymore));
        assert(state.inventory.equipped[AW_SLOT_LEFT][0] && state.inventory.equipped[AW_SLOT_RIGHT][0]);
        /* with the hand lookup: the two-handed weapon takes the shield off; the shield takes it out again */
        test_hands=&state;test_right=&claymore;test_left=&shield;aw_inventory_hand_item=test_hand;
        assert(AW_InventoryUnequip(&state,claymore.id)==1);
        test_right=NULL;assert(AW_InventoryEquip(&state,&claymore));
        assert(!strcmp(state.inventory.equipped[AW_SLOT_RIGHT],claymore.id) && !state.inventory.equipped[AW_SLOT_LEFT][0]);
        test_right=&claymore;test_left=NULL;assert(AW_InventoryEquip(&state,&shield));
        assert(!strcmp(state.inventory.equipped[AW_SLOT_LEFT],shield.id) && !state.inventory.equipped[AW_SLOT_RIGHT][0]);
        test_right=NULL;test_left=&shield;assert(AW_InventoryEquip(&state,&sword));       /* one-handed: the shield stays */
        assert(!strcmp(state.inventory.equipped[AW_SLOT_RIGHT],sword.id) && !strcmp(state.inventory.equipped[AW_SLOT_LEFT],shield.id));
        aw_inventory_hand_item=NULL;
    }
    {   /* ARMOUR-PIECE-NO-WEAR-73: the worn piece loses the points a blow takes off it, never below 0 (OpenMW 0.53
         * data/scripts/omw/mechanics/globalcontroller.lua onModifyItemCondition 25-33), and at 0 it is taken off, the copy
         * kept at 0 to be repaired; a kind carried twice keeps its other copy whole, and that whole copy is the one worn
         * next; a kind with only broken copies has nothing to wear (AW_InventoryCanEquip refuses it, sInventoryMessage1).
         * None of it was there before: a worn piece other than the shield never lost condition. */
        static aw_inventory_item_t helm;int index;
        if(!AW_InventorySlotWear || !AW_InventoryNextCopyCondition){printf("FAIL: no gear wear\n");assert(!"gear wear missing");}
        AW_ItemsFree(&state);memset(&state,0,sizeof(state));
        memset(&helm,0,sizeof(helm));strcpy(helm.id,"iron_helmet");helm.category=AW_INV_ARMOUR;helm.health=50;
        helm.slots=1U<<AW_SLOT_HELMET;helm.flags=AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED;
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,5)==-1 && AW_InventorySlotWear(NULL,AW_SLOT_HELMET,50,5)==-1);
        /* one carried: the kind's own condition */
        assert(AW_ItemAdd(&state,helm.id,1) && AW_InventoryEquip(&state,&helm));
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,0,5)==-1 && AW_InventorySlotWear(&state,-1,50,5)==-1);
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,10)==0 && fabsf(AW_InventorySlotCondition(&state,AW_SLOT_HELMET)-.8f)<1e-5f);
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,0)==0 && fabsf(AW_InventorySlotCondition(&state,AW_SLOT_HELMET)-.8f)<1e-5f);
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,39)==0 && fabsf(AW_InventorySlotCondition(&state,AW_SLOT_HELMET)-.02f)<1e-5f);
        assert(AW_InventoryNextCopyCondition(&state,helm.id)>0);
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,7)==1);                  /* 1 point left, 7 off: 0, and off */
        assert(!state.inventory.equipped[AW_SLOT_HELMET][0] && AW_StateGet(&state,AW_ITEM,helm.id)==1);
        index=AW_ItemIndex(&state,helm.id);
        assert(AW_ITEM_HAS(&state,index,AW_ITEM_CONDITION) && AW_ITEM_ROW(&state,index)->condition==0);
        assert(AW_InventoryNextCopyCondition(&state,helm.id)==0);
        /* two carried: the worn one becomes its own copy and wears alone; broken, the whole one is worn next */
        AW_ItemsFree(&state);memset(&state,0,sizeof(state));
        assert(AW_ItemAdd(&state,helm.id,2) && AW_InventoryEquip(&state,&helm));
        index=AW_ItemIndex(&state,helm.id);
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,20)==0 && fabsf(AW_InventorySlotCondition(&state,AW_SLOT_HELMET)-.6f)<1e-5f);
        assert(AW_ItemPlain(&state,index)==1 && AW_ItemInstCount(&state)==1 && !AW_ITEM_HAS(&state,index,AW_ITEM_CONDITION));
        assert(AW_InventoryNextCopyCondition(&state,helm.id)==1);
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,-1)==1);                 /* all of it: broken, and off */
        assert(!state.inventory.equipped[AW_SLOT_HELMET][0] && AW_StateGet(&state,AW_ITEM,helm.id)==2);
        assert(AW_ItemInstCount(&state)==1 && (AW_ItemInst(&state,0)->flags&AW_ITEM_CONDITION) && AW_ItemInst(&state,0)->condition==0);
        assert(AW_InventoryNextCopyCondition(&state,helm.id)==1);
        assert(AW_InventoryEquip(&state,&helm) && AW_InventorySlotCondition(&state,AW_SLOT_HELMET)==1);
        /* the whole one broken too: both kept, at 0, nothing to wear */
        assert(AW_InventorySlotWear(&state,AW_SLOT_HELMET,50,50)==1 && AW_StateGet(&state,AW_ITEM,helm.id)==2);
        assert(!state.inventory.equipped[AW_SLOT_HELMET][0] && AW_InventoryNextCopyCondition(&state,helm.id)==0);
        AW_ItemsFree(&state);memset(&state,0,sizeof(state));
        printf("gear wear ok: a piece of 50 worn 10, 0, 39, then broken and off; of two, the other kept whole\n");
    }
    {   /* REPAIR-ROW-CONDITION-POINT-LOST-73: a copy's whole points come back as they were set, from the float share (the
         * repair list cut them: in play a cuirass set to 1800/2000 read 1799, and a repair of 1 point was lost); the old
         * cut reads some of these one low (of 150: 49, 63, 89; of 2000: 251, 253, 502), the rounding none */
        static const int healths[4]={50,150,2000,65535};int h,k,cut_low=0;volatile float share,product;
        for(h=0;h<4;h++)for(k=0;k<=healths[h];k++){
            share=(float)k/(float)healths[h];product=share*(float)healths[h];
            if((int)product!=k)cut_low++;
            assert(AW_InventoryConditionPoints(share,(float)healths[h])==k);
        }
        assert(cut_low>0);                        /* the cases are there: the old reading fails on them */
        assert(AW_InventoryConditionPoints(.9f,2000)==1800 && AW_InventoryConditionPoints(1117.0f/2000.0f,2000)==1117);
        assert(AW_InventoryConditionPoints(0,2000)==0 && AW_InventoryConditionPoints(-1,2000)==0);
        assert(AW_InventoryConditionPoints(.5f,0)==0 && AW_InventoryConditionPoints(2,150)==150);
        printf("condition points ok: every whole point of 50, 150, 2000 and 65535 read back (%d cut one low before)\n",cut_low);
    }
    return 0;
}
