/* SPDX-License-Identifier: GPL-3.0-only
 * INVENTORY-EQUIP-KINDS-NOT-YET-67: arrows and bolts in the ammunition slot, over a catalogue the real builder stage
 * wrote (tools/prepare_inventory.py from a synthetic master; tests/test_ammo_slot_native.py), read by the real reader
 * and equipped by the real rules (aw_inventory.c), and the shot's two hooks (aw_combat.c aw_combat_player_round,
 * aw_combat_player_spend_round, bound by AW_InventoryRoundsBind) on them. The original's rules: OpenMW 0.53
 * mwclass/weapon.cpp getEquipmentSlots 84-106 (the Ammo class: Slot_Ammunition, stacked), hasItemHealth 62-68 and
 * canBeEquipped 293-306 (no condition), mwmechanics/character.cpp 1319-1329 (a bow's round is an arrow of the slot, a
 * crossbow's a bolt), mwrender/weaponanimation.cpp releaseArrow 121-172 (one round off the stack; a thrown weapon is
 * its own round). GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the fight's sheet of the player read from the same inventory with
 * each ranged weapon in hand, and the shot's own rule run on it. argv[1]: the id1 folder. */
#include "quakedef.h"
#include "aw_inventory.h"
#include "aw_ledger.h"
#include "aw_combat.h"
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
/* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: the round counts as an ordinary weapon (the shot's resistance rule) */
int (*aw_combat_player_round_normal)(void);
void AW_InventoryRoundsBind(void);
/* GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the fight's view of the player's gear (aw_combat.c's hooks, defined there in the
 * engine; aw_combat_rules.c gives the unarmoured rating), bound by AW_InventoryCombatBind as AW_InventoryInit binds them */
aw_combat_settings_t aw_combat_settings;
void (*aw_combat_equipment)(aw_fighter_t *sheet);
void (*aw_combat_equipment_store)(const aw_fighter_t *sheet);
int (*aw_combat_player_ranged)(void);
int (*aw_combat_player_weapon_normal)(void);
void AW_InventoryCombatBind(void);
/* ARENA-LOADOUT-WEAPON-LOST-78 (aw_inventory.c, declared where they are used) */
void AW_InventoryLoadout(const char *name);
int AW_InventoryHeldItem(int slot,aw_inventory_item_t *out);
int AW_InventoryLoadoutOn(void);int AW_InventoryHeldWeaponType(void);const char *AW_InventoryHeldId(int slot);
int AW_InventoryGearWear(int hit,int points);
extern const char *aw_duel_weapon;
/* the shot's swing (aw_combat_rules.c; declared where it is used, aw_combat.c, not in aw_combat.h) */
void AW_CombatShotSwing(const aw_combat_settings_t *s,aw_fighter_t *a,aw_fighter_t *v,float strength,aw_combat_rng_t *r,
                        aw_swing_t *out);
/* the player's sheet as the fight takes it from the inventory: the fields the gear writes cleared to a mark first */
static aw_fighter_t sheet_now(void){
    aw_fighter_t f;
    memset(&f,0,sizeof(f));f.weapon=99;f.weapon_skill=99;f.weapon_health=f.weapon_health_max=-1;
    aw_combat_equipment(&f);
    return f;
}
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
    aw_inventory_item_t bow,arrow,bolt,crossbow,dart,flame,vfx,silver,spirit;int i;
    assert(argc==2);folder=argv[1];aw_ledger_on=0;
    bow=row("chitin short bow");arrow=row("iron arrow");bolt=row("iron bolt");crossbow=row("steel crossbow");
    dart=row("iron dart");flame=row("flame arrow");vfx=row("vfx_bolt");silver=row("silver arrow");spirit=row("spirit dart");
    assert((silver.weapon_flags&AW_WEAPON_SILVER) && (spirit.weapon_flags&AW_WEAPON_MAGICAL) && !arrow.weapon_flags);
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
    assert(aw_combat_player_round && aw_combat_player_spend_round && aw_combat_player_round_id && aw_combat_player_round_normal);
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
    /* PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74: the round is judged on its own (OpenMW 0.53 combat.cpp isNormalWeapon
     * 180-191 on the projectile, projectileHit 268-272): the enchanted arrow and a silver arrow are not ordinary, the iron
     * arrow is; the bow in the hand is not asked here (aw_combat_player_weapon_normal judges it) */
    assert(!aw_combat_player_round_normal());                                        /* enchanted */
    assert(AW_ItemAdd(&aw_state,"silver arrow",2) && AW_InventoryEquip(&aw_state,&silver));
    assert(round_now()==1 && enchanted==0 && count==2 && !aw_combat_player_round_normal());   /* silver */
    assert(AW_InventoryEquip(&aw_state,&arrow) && round_now()==1 && aw_combat_player_round_normal()==1);   /* iron */
    assert(AW_InventoryEquip(&aw_state,&flame) && round_now()==1 && enchanted==1 && count==3);
    printf("rounds: the iron arrow ordinary, the silver and the enchanted arrow not\n");
    /* a thrown weapon is its own round, its stack in the right hand; the ammunition slot is not touched */
    assert(AW_ItemAdd(&aw_state,"iron dart",3) && AW_InventoryEquip(&aw_state,&dart) && !strcmp(slot(AW_SLOT_RIGHT),"iron dart"));
    assert(round_now()==1 && lo==2 && hi==5 && enchanted==0 && count==3 && !strcmp(round_id(),"iron dart"));
    assert(aw_combat_player_round_normal()==1);                                      /* an iron dart: ordinary */
    for(i=0;i<3;i++)assert(aw_combat_player_spend_round()==1);
    assert(!carried("iron dart") && !slot(AW_SLOT_RIGHT)[0] && !round_now() && carried("flame arrow")==3);
    assert(aw_combat_player_round_normal()==1);                                      /* no round: nothing to judge */
    /* a magical thrown weapon is its own round, judged as one */
    assert(AW_ItemAdd(&aw_state,"spirit dart",1) && AW_InventoryEquip(&aw_state,&spirit) && round_now()==1 && count==1);
    assert(!aw_combat_player_round_normal() && aw_combat_player_spend_round()==1 && !slot(AW_SLOT_RIGHT)[0]);
    assert(!strcmp(slot(AW_SLOT_AMMUNITION),"flame arrow"));
    printf("thrown: its own stack of 3, the hand empty after the third; the enchanted arrow says enchanted\n");
    /* GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the fight's sheet holds the right hand's weapon, a ranged one too (OpenMW 0.53
     * combat.cpp projectileHit 232-266: the shot by the weapon's skill, Marksman, its chop and its condition; a thrown
     * weapon keeps none, mwworld/store.cpp 919-920). Before, a bow, crossbow or thrown weapon left the sheet empty-handed
     * (Hand-to-hand, no chop, no condition): the player's shot was rolled as the fists', and the stats gym's shooting
     * line refused every ranged weapon in hand. */
    AW_InventoryCombatBind();
    assert(aw_combat_equipment && aw_combat_equipment_store && aw_combat_player_ranged && aw_combat_player_weapon_normal);
    {aw_fighter_t f,g;aw_inventory_item_t dagger=row("iron dagger");
     f=sheet_now();                                                        /* the right hand empty: the fists */
     assert(!slot(AW_SLOT_RIGHT)[0] && f.weapon==0 && f.weapon_skill==AW_SK_H2H && !f.weapon_health_max);
     assert(!aw_combat_player_ranged());
     assert(AW_InventoryEquip(&aw_state,&bow) && aw_combat_player_ranged()==1);
     f=sheet_now();
     printf("bow on the sheet: weapon %d skill %d chop %d-%d condition %.0f of %.0f weight %.1f\n",f.weapon,f.weapon_skill,
            f.damage[0][0],f.damage[0][1],(double)f.weapon_health,(double)f.weapon_health_max,(double)f.weight);
     assert(f.weapon==10 && f.weapon_skill==AW_SK_MARKSMAN && f.damage[0][0]==1 && f.damage[0][1]==10);
     assert(f.weapon_health_max==500 && f.weapon_health==500 && f.weight==2);
     /* the bow's wear a shot leaves on the sheet is kept on the worn copy and read back */
     f.weapon_health=250;aw_combat_equipment_store(&f);g=sheet_now();
     assert(g.weapon==10 && g.weapon_health==250 && g.weapon_health_max==500);
     assert(AW_InventoryEquip(&aw_state,&crossbow) && aw_combat_player_ranged()==1);
     f=sheet_now();
     assert(f.weapon==11 && f.weapon_skill==AW_SK_MARKSMAN && f.damage[0][0]==1 && f.damage[0][1]==20);
     assert(f.weapon_health_max==600 && f.weapon_health==600 && f.weight==8);
     assert(AW_ItemAdd(&aw_state,"iron dart",5) && AW_InventoryEquip(&aw_state,&dart) && aw_combat_player_ranged()==1);
     f=sheet_now();
     assert(f.weapon==12 && f.weapon_skill==AW_SK_MARKSMAN && f.damage[0][0]==2 && f.damage[0][1]==5);
     assert(f.weapon_health_max==0 && f.weapon_health==0);                 /* a thrown weapon keeps no condition */
     aw_combat_equipment_store(&f);assert(sheet_now().weapon==12 && carried("iron dart")==5);
     /* a melee weapon as before: its own kind and skill, no shot */
     assert(AW_ItemAdd(&aw_state,"iron dagger",1) && AW_InventoryEquip(&aw_state,&dagger) && !aw_combat_player_ranged());
     f=sheet_now();
     assert(f.weapon==1 && f.weapon_skill==AW_SK_SHORT && f.damage[0][0]==4 && f.damage[2][0]==5);
     assert(f.weapon_health_max==400 && f.weapon_health==400);
     printf("sheet: bow 10, crossbow 11, thrown 12 (no condition), dagger 1, all Marksman but the dagger; the bow's wear "
            "kept on its copy\n");}
    /* ARENA-LOADOUT-WEAPON-LOST-78: a set fighter's sword and shield stay on its sheet whatever the character holds:
     * nothing, a bow, a longsword of the very same kind worn to half, a shield; nothing of his is worn, stored or
     * read, his slots and conditions are the same to the byte, and his own hands are back when the loadout ends */
    {static aw_state_t before;aw_fighter_t set,f;aw_inventory_item_t it,mine=row("steel longsword"),guard=row("steel_shield");
     static const char *const own[3]={"","chitin short bow","steel longsword"};
     memset(&set,0,sizeof(set));set.weapon=2;set.weapon_skill=AW_SK_LONG;set.shield=1;set.shield_class=2;set.armor=9.5f;
     set.damage[0][0]=2;set.damage[0][1]=14;set.reach=1;set.speed=1.35f;set.weight=20;
     set.weapon_health=set.weapon_health_max=900;set.shield_health=set.shield_health_max=300;
     assert(mine.weapon==2 && AW_ItemAdd(&aw_state,"steel longsword",1) && AW_ItemAdd(&aw_state,"steel_shield",1));
     for(i=0;i<3;i++){
         if(slot(AW_SLOT_RIGHT)[0])assert(AW_InventoryUnequip(&aw_state,slot(AW_SLOT_RIGHT)));
         if(i==1)assert(AW_InventoryEquip(&aw_state,&bow));
         if(i==2){
             assert(AW_InventoryEquip(&aw_state,&mine) && AW_InventoryEquip(&aw_state,&guard));
             assert(AW_InventorySlotSetCondition(&aw_state,AW_SLOT_RIGHT,.5f));
         }
         assert(!strcmp(slot(AW_SLOT_RIGHT),own[i]));
         before=aw_state;
         AW_InventoryLoadout("sword_shield");
         f=set;aw_combat_equipment(&f);assert(!memcmp(&f,&set,sizeof(f)));
         assert(!aw_combat_player_ranged() && aw_combat_player_weapon_normal()==1);
         assert(AW_InventoryHeldItem(AW_SLOT_RIGHT,&it) && !strcmp(it.id,"steel longsword") && it.weapon==2);
         assert(AW_InventoryHeldItem(AW_SLOT_LEFT,&it) && !strcmp(it.id,"steel_shield"));
         assert(aw_duel_weapon && !strcmp(aw_duel_weapon,"steel longsword"));
         /* the body shows the same (his own weapon type stays what a script reads) */
         assert(AW_InventoryLoadoutOn() && AW_InventoryHeldWeaponType()==1);
         assert(!strcmp(AW_InventoryHeldId(AW_SLOT_RIGHT),"steel longsword"));
         assert(!strcmp(AW_InventoryHeldId(AW_SLOT_LEFT),"steel_shield"));
         assert(AW_InventoryEquippedWeaponType()==(i==0?-1:i==1?bow.weapon-1:1));
         f.weapon_health=90;f.shield_health=3;aw_combat_equipment_store(&f);
         assert(AW_InventoryGearWear(9,-1)==-1 && AW_InventoryGearWear(8,50)==-1);
         assert(!memcmp(&before,&aw_state,sizeof(before)));
         /* the item is not in the catalogue: nothing in the hands, the sheet's weapon all the same */
         AW_InventoryLoadout("claymore");f=set;aw_combat_equipment(&f);
         assert(!memcmp(&f,&set,sizeof(f)) && !AW_InventoryHeldItem(AW_SLOT_RIGHT,&it) && !aw_duel_weapon);
         /* the fists loadout and none: what he holds himself */
         AW_InventoryLoadout(i&1?"fists":NULL);
         assert(!aw_duel_weapon && AW_InventoryHeldItem(AW_SLOT_RIGHT,&it)==(i>0) && (!i || !strcmp(it.id,own[i])));
         assert(!AW_InventoryLoadoutOn() && AW_InventoryHeldWeaponType()==AW_InventoryEquippedWeaponType());
         assert(!strcmp(AW_InventoryHeldId(AW_SLOT_RIGHT),own[i]) && !AW_InventoryHeldId(-1)[0]);
         assert(aw_combat_player_ranged()==(i==1));f=sheet_now();
         assert(f.weapon==(i==0?0:i==1?10:2) && f.shield==(i==2) && !memcmp(&before,&aw_state,sizeof(before)));
         if(i==2)assert(f.weapon_health==f.weapon_health_max*.5f);
     }
     printf("loadout: the sword and the shield fought with, over empty hands, a bow and his own worn sword; his gear as "
            "it was\n");
     assert(AW_InventoryUnequip(&aw_state,"steel_shield") && AW_InventoryEquip(&aw_state,&bow));}
    /* the shot's own rule on that sheet and the round in hand (aw_combat_rules.c AW_CombatShotSheet and
     * AW_CombatShotSwing, which aw_combat.c player_shot_hit runs on the player's sheet), dice off so each shot lands:
     * rolled by Marksman, the weapon's chop and the round's added as health damage (a thrown weapon is its own round, its
     * chop counted twice as in OpenMW 0.53 combat.cpp projectileHit 253-262), the bow and the crossbow worn by it
     * (reduceWeaponCondition), the thrown weapon not, and the weapon's weight in the fatigue the shot costs (weaponanimation
     * releaseArrow 119). The empty-handed sheet the earlier rule left with a ranged weapon in hand rolls by Hand-to-hand
     * and does fatigue damage. Settings: the masters' values, as tests/aga_combat_rules_test.c sets them. */
    {static const struct {const char *n;float v;} rows[]={
        {"fFatigueBase",1.25f},{"fFatigueMult",.5f},{"fMinHandToHandMult",.1f},{"fMaxHandToHandMult",.5f},
        {"fHandtoHandHealthPer",.1f},{"fDamageStrengthBase",.5f},{"fDamageStrengthMult",.1f},{"fCombatArmorMinMult",.25f},
        {"fCombatKODamageMult",1.5f},{"fCombatCriticalStrikeMult",4},{"fKnockDownMult",.5f},{"iKnockDownOddsBase",50},
        {"iKnockDownOddsMult",50},{"fFatigueAttackBase",2},{"fFatigueAttackMult",0},{"fWeaponFatigueMult",.25f},
        {"fWeaponDamageMult",.1f}};
     aw_combat_settings_t cs;aw_combat_rng_t rng;aw_fighter_t f,shot,v,fists;aw_swing_t out;unsigned char chop[2];
     int k,e,c,kind;float before,raw;
     memset(&cs,0,sizeof(cs));memset(&f,0,sizeof(f));
     for(k=0;k<(int)(sizeof(rows)/sizeof(rows[0]));k++)assert(AW_CombatSettingSet(&cs,rows[k].n,rows[k].v));
     AW_CombatSeed(&rng,1);aw_combat_dice=0;
     assert(AW_InventoryEquip(&aw_state,&arrow) && AW_ItemAdd(&aw_state,"iron bolt",5) && AW_ItemAdd(&aw_state,"iron dart",1));
     for(kind=10;kind<=12;kind++){
         assert(AW_InventoryEquip(&aw_state,kind==10?&bow:kind==11?&crossbow:&dart) && aw_combat_player_ranged()==1);
         if(kind==11)assert(AW_InventoryEquip(&aw_state,&bolt));
         f=sheet_now();assert(f.weapon==kind);
         assert(aw_combat_player_round(chop,&e,&c)==1 && !e);
         f.skills[AW_SK_MARKSMAN]=60;f.skills[AW_SK_H2H]=5;f.attributes[AW_STR]=50;f.fatigue=f.fatigue_max=100;
         memset(&v,0,sizeof(v));v.health=v.health_max=1000;v.fatigue=v.fatigue_max=100;v.aware=1;
         assert(AW_CombatHitChance(&cs,&f,&v)==75);                 /* Marksman 60 x 1.25 (Hand-to-hand 5 would be 6) */
         AW_CombatShotSheet(&f,chop,&shot);before=shot.fatigue;
         AW_CombatShotSwing(&cs,&shot,&v,1,&rng,&out);
         raw=(float)(f.damage[0][1]+chop[1])*(f.weapon_health_max>0?f.weapon_health/f.weapon_health_max:1);
         printf("shot rule, weapon %d: chance %d, %s %.2f (weapon chop to %d + round to %d, condition %.0f of %.0f), "
                "wear %.0f, fatigue %.2f\n",kind,out.chance,out.outcome==AW_HIT_HEALTH?"health":"other",(double)out.raw,
                f.damage[0][1],chop[1],(double)f.weapon_health,(double)f.weapon_health_max,(double)out.weapon_wear,
                (double)(before-shot.fatigue));
         assert(out.outcome==AW_HIT_HEALTH && fabsf(out.raw-raw)<.01f && v.health<1000);
         assert(fabsf(before-shot.fatigue-(2+f.weight*.25f))<.01f);  /* fFatigueAttackBase + weight x draw x mult */
         if(kind==12)assert(!out.weapon_wear && !shot.weapon_health_max && f.damage[0][1]==chop[1]);
         else assert(out.weapon_wear>=1 && shot.weapon_health==f.weapon_health-out.weapon_wear);
     }
     fists=f;fists.weapon=0;fists.weapon_skill=AW_SK_H2H;fists.weapon_health=fists.weapon_health_max=0;
     memset(&v,0,sizeof(v));v.health=v.health_max=1000;v.fatigue=v.fatigue_max=100;v.aware=1;
     assert(AW_CombatHitChance(&cs,&fists,&v)==6);
     AW_CombatShotSheet(&fists,chop,&shot);AW_CombatShotSwing(&cs,&shot,&v,1,&rng,&out);
     assert(out.outcome==AW_HIT_FATIGUE && !out.weapon_wear && v.health==1000);
     printf("shot rule on the empty-handed sheet: chance 6 by Hand-to-hand, fatigue damage, no wear\n");
     aw_combat_dice=1;}
    return 0;
}
