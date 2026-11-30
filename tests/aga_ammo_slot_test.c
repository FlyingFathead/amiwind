/* SPDX-License-Identifier: GPL-3.0-only
 * INVENTORY-EQUIP-KINDS-NOT-YET-67: arrows and bolts in the ammunition slot, over a catalogue the real builder stage
 * wrote (tools/prepare_inventory.py from a synthetic master; tests/test_ammo_slot_native.py), read by the real reader
 * and equipped by the real rules (aw_inventory.c), and the shot's two hooks (aw_combat.c aw_combat_player_round,
 * aw_combat_player_spend_round, bound by AW_InventoryRoundsBind) on them. The original's rules: OpenMW 0.53
 * mwclass/weapon.cpp getEquipmentSlots 84-106 (the Ammo class: Slot_Ammunition, stacked), hasItemHealth 62-68 and
 * canBeEquipped 293-306 (no condition), mwmechanics/character.cpp 1319-1329 (a bow's round is an arrow of the slot, a
 * crossbow's a bolt), mwrender/weaponanimation.cpp releaseArrow 121-172 (one round off the stack; a thrown weapon is
 * its own round). argv[1]: the id1 folder. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include <assert.h>
server_t sv;server_static_t svs;client_state_t cl;client_static_t cls;
char *pr_strings;
static const char *folder;
int Chim_Active(void){return 0;}
int AW_SceneryCount(void){return 0;}
int AW_StoryRestricted(void){return 0;}
void Con_Printf(char *format,...){(void)format;}
int COM_FOpenFile(char *name,FILE **file){
    char path[512];long size;
    *file=NULL;
    if(strcmp(name,"inventory/items.awi"))return -1;
    snprintf(path,sizeof(path),"%s/%s",folder,name);
    if(!(*file=fopen(path,"rb")))return -1;
    fseek(*file,0,SEEK_END);size=ftell(*file);rewind(*file);
    return (int)size;
}
void CDAudio_Update(void){}
void S_ExtraUpdate(void){}
edict_t *EDICT_NUM(int i){(void)i;assert(0);return NULL;}
edict_t *ED_Alloc(void){assert(0);return NULL;}
void ED_Free(edict_t *e){(void)e;assert(0);}
char *ED_NewString(char *name){(void)name;assert(0);return NULL;}
void SV_LinkEdict(edict_t *e,qboolean triggers){(void)e;(void)triggers;}
model_t *Mod_ForName(char *name,qboolean crash){(void)name;(void)crash;assert(0);return NULL;}
void *Cache_Check(cache_user_t *cache){(void)cache;assert(0);return NULL;}
void AW_UIPickupNotice(const char *name,double duration){(void)name;(void)duration;}
void AW_CombatEquipmentStore(void){}
void AW_CombatEquipmentChanged(void){}
trace_t SV_Move(vec3_t start,vec3_t mins,vec3_t maxs,vec3_t end,int type,edict_t *pass){
    trace_t tr;(void)start;(void)mins;(void)maxs;(void)type;(void)pass;
    memset(&tr,0,sizeof(tr));tr.fraction=1;VectorCopy(end,tr.endpos);return tr;
}
int SV_PointContents(vec3_t p){(void)p;return CONTENTS_EMPTY;}
int AW_ViewEquipmentReady(void){return 1;}
/* aw_combat.c's hooks (defined there in the engine) and their binder (aw_inventory.c); the round's id since
 * PLAYER-SHOT-ROUND-NOT-KEPT-70 (the one a struck actor keeps) */
int (*aw_combat_player_round)(unsigned char chop[2],int *enchanted,int *count);
int (*aw_combat_player_spend_round)(void);
int (*aw_combat_player_round_id)(char *id,int capacity);
void AW_InventoryRoundsBind(void);
static const char *round_id(void){
    static char id[40];
    strcpy(id,"?");
    if(!aw_combat_player_round_id(id,(int)sizeof(id)))id[0]=0;
    return id;
}

static aw_inventory_item_t row(const char *id){aw_inventory_item_t it;assert(AW_InventoryRead(id,&it));return it;}
static int lo,hi,enchanted,count;
/* the round hook, its outputs cleared first; 1 when the player has a round */
static int round_now(void){
    unsigned char chop[2]={99,99};int r;
    enchanted=count=-1;r=aw_combat_player_round(chop,&enchanted,&count);lo=chop[0];hi=chop[1];
    return r;
}
static int carried(const char *id){return (int)AW_StateGet(&aw_state,AW_ITEM,id);}
static const char *slot(int s){return aw_state.inventory.equipped[s];}
int main(int argc,char **argv){
    aw_inventory_item_t bow,arrow,bolt,crossbow,dart,flame,vfx;int i;
    assert(argc==2);folder=argv[1];aw_ledger_on=0;
    bow=row("chitin short bow");arrow=row("iron arrow");bolt=row("iron bolt");crossbow=row("steel crossbow");
    dart=row("iron dart");flame=row("flame arrow");vfx=row("vfx_bolt");
    /* the rows: an arrow and a bolt go to the ammunition slot with their own chop; the spell's bolt (no name of its own)
     * stays carried with no action */
    assert(arrow.slots==1U<<AW_SLOT_AMMUNITION && bolt.slots==arrow.slots && flame.slots==arrow.slots);
    assert((arrow.flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))==(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED));
    assert((bolt.flags&(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED))==(AW_INV_EQUIP|AW_INV_EQUIP_SUPPORTED));
    assert(arrow.weapon==13 && arrow.damage[0]==2 && arrow.damage[1]==3 && bolt.weapon==14 && bolt.damage[0]==3 &&
           bolt.damage[1]==6 && arrow.weapon_skill==23 && flame.enchantment[0] && !arrow.enchantment[0]);
    assert(!vfx.slots && !(vfx.flags&AW_INV_EQUIP) && !vfx.weapon);
    assert(AW_InventoryItemAction(&arrow,0)==AW_INV_ACT_EQUIP && AW_InventoryItemAction(&arrow,1)==AW_INV_ACT_UNEQUIP);
    assert(AW_InventoryItemAction(&vfx,0)==AW_INV_ACT_NONE);
    assert(bow.weapon==10 && crossbow.weapon==11 && dart.weapon==12 && bow.slots==1U<<AW_SLOT_RIGHT);
    printf("rows: arrow weapon %d chop %d-%d slot %d, bolt weapon %d chop %d-%d, the spell's bolt carried only\n",
           arrow.weapon,arrow.damage[0],arrow.damage[1],AW_SLOT_AMMUNITION,bolt.weapon,bolt.damage[0],bolt.damage[1]);
    /* not carried: not equipped; carried: equipped whatever the hands hold, as the stack itself (no copy of it made
     * its own instance), and nothing in the hands moves */
    assert(!AW_InventoryCanEquip(&arrow));
    assert(AW_ItemAdd(&aw_state,"iron arrow",20) && AW_InventoryCanEquip(&arrow));
    assert(AW_InventoryEquipConflict(&arrow,&bow,NULL)==-1 && AW_InventoryEquipConflict(&arrow,&crossbow,&arrow)==-1);
    AW_InventoryRoundsBind();
    assert(aw_combat_player_round && aw_combat_player_spend_round && aw_combat_player_round_id);
    assert(AW_InventoryEquip(&aw_state,&arrow) && !strcmp(slot(AW_SLOT_AMMUNITION),"iron arrow"));
    assert(!aw_state.inventory.equipped_serial[AW_SLOT_AMMUNITION] && AW_InventoryEquipped(&aw_state,"iron arrow")==1);
    assert(!slot(AW_SLOT_RIGHT)[0] && !slot(AW_SLOT_LEFT)[0]);
    /* nothing in the right hand: no round, nothing spent */
    assert(!round_now() && !aw_combat_player_spend_round() && carried("iron arrow")==20 && !round_id()[0]);
    /* the bow: the slot's arrow is its round; one shot takes one off the stack, which stays in the slot */
    assert(AW_ItemAdd(&aw_state,"chitin short bow",1) && AW_InventoryEquip(&aw_state,&bow));
    assert(!strcmp(slot(AW_SLOT_RIGHT),"chitin short bow") && !strcmp(slot(AW_SLOT_AMMUNITION),"iron arrow"));
    assert(round_now()==1 && lo==2 && hi==3 && enchanted==0 && count==20 && !strcmp(round_id(),"iron arrow"));
    {char small[8];assert(!aw_combat_player_round_id(small,(int)sizeof(small)));}   /* an id that does not fit: none */
    assert(aw_combat_player_spend_round()==1 && carried("iron arrow")==19 && !strcmp(slot(AW_SLOT_AMMUNITION),"iron arrow"));
    assert(round_now()==1 && count==19);
    printf("bow: round chop %d-%d, %d left after one shot\n",lo,hi,count);
    /* a bolt into the slot: the arrows go back to the pack, and a bow has no round (not its ammunition type) */
    assert(AW_ItemAdd(&aw_state,"iron bolt",10) && AW_InventoryEquip(&aw_state,&bolt));
    assert(!strcmp(slot(AW_SLOT_AMMUNITION),"iron bolt") && !AW_InventoryEquipped(&aw_state,"iron arrow"));
    assert(!round_now() && !aw_combat_player_spend_round() && carried("iron bolt")==10 && carried("iron arrow")==19);
    /* the crossbow takes the bolt; the last bolt spent empties the slot */
    assert(AW_ItemAdd(&aw_state,"steel crossbow",1) && AW_InventoryEquip(&aw_state,&crossbow));
    assert(!strcmp(slot(AW_SLOT_RIGHT),"steel crossbow"));
    assert(round_now()==1 && lo==3 && hi==6 && enchanted==0 && count==10 && !strcmp(round_id(),"iron bolt"));
    for(i=0;i<10;i++)assert(aw_combat_player_spend_round()==1);
    assert(!carried("iron bolt") && !slot(AW_SLOT_AMMUNITION)[0] && !round_now() && !aw_combat_player_spend_round());
    printf("crossbow: bolts chop 3-6, the tenth shot empties the slot\n");
    /* an enchanted arrow says so */
    assert(AW_InventoryEquip(&aw_state,&bow) && AW_ItemAdd(&aw_state,"flame arrow",3) && AW_InventoryEquip(&aw_state,&flame));
    assert(round_now()==1 && enchanted==1 && count==3 && lo==1 && hi==4);
    /* a thrown weapon is its own round, its stack in the right hand; the ammunition slot is not touched */
    assert(AW_ItemAdd(&aw_state,"iron dart",3) && AW_InventoryEquip(&aw_state,&dart) && !strcmp(slot(AW_SLOT_RIGHT),"iron dart"));
    assert(round_now()==1 && lo==2 && hi==5 && enchanted==0 && count==3 && !strcmp(round_id(),"iron dart"));
    for(i=0;i<3;i++)assert(aw_combat_player_spend_round()==1);
    assert(!carried("iron dart") && !slot(AW_SLOT_RIGHT)[0] && !round_now() && carried("flame arrow")==3);
    assert(!strcmp(slot(AW_SLOT_AMMUNITION),"flame arrow"));
    printf("thrown: its own stack of 3, the hand empty after the third; the enchanted arrow says enchanted\n");
    return 0;
}
