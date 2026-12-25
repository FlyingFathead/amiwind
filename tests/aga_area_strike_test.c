/* SPDX-License-Identifier: GPL-2.0-or-later
 * The strike cast of aw_cast.c itself, run natively (tests/test_area_strike.py builds it): WEAPON-STRIKE-ENCHANT-NOT-CAST-61
 * and MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76. The engine file is included whole, so its own static strike_enchant,
 * shot_enchant and touch_effects run as the game runs them; everything they call outside the file is a stand-in here
 * that prints what it was asked. The enchantments are the masters' own effect rows (Morrowind.esm we_hellfirestaff_en,
 * the Hellfire Staff's; Tribunal.esm ebony_arrow_sadri_en, the PoisonGrip Arrow's; Morrowind.esm wizard's brand, a
 * Touch spell), so the areas are the game's (5, 20 and 12 feet). OpenMW 0.53 (read, not copied): combat.cpp
 * applyOnStrikeEnchantment 49-69 and projectileHit 224-314, spellcasting.cpp CastSpell::cast(item) 221-313, inflict
 * 143-204 and explodeSpell 41-125. With WALL_ROUND the round that stops on a wall (shot_enchant_at) is run too. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_cast.c"

/* the edicts: 0 the world, 1 the player, 2 the one struck, 3 and 4 actors near it, 5 an actor outside every area here,
 * 6 the NPC that strikes or shoots, 7 an object (no record) beside the one struck */
#define N 8
edict_t *sv_player;
server_t sv;
int pr_edict_size;
static edict_t ents[N];
static const int actor[N]={0,0,1,1,1,1,1,0};
static float at[N][3]={{0,0,0},{0,-15,0},{0,0,0},{10,0,0},{0,20,0},{150,0,0},{-20,0,0},{5,0,0}};
static aw_actor_t rec[N];
static eval_t ref_value;
static int index_of(const edict_t *e){return e?(int)(e-ents):-1;}
eval_t *GetEdictFieldValue(edict_t *ed,char *field){int i=index_of(ed);(void)field;return i>=0 && i<N && actor[i]?&ref_value:NULL;}
vec_t Length(vec3_t v){return (vec_t)sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]);}
void AngleVectors(vec3_t angles,vec3_t forward,vec3_t right,vec3_t up){
    (void)angles;forward[0]=1;forward[1]=forward[2]=0;right[1]=1;right[0]=right[2]=0;up[2]=1;up[0]=up[1]=0;}
void Con_Printf(char *fmt,...){(void)fmt;}
void Con_DPrintf(char *fmt,...){(void)fmt;}
void VectorScale(vec3_t in,vec_t scale,vec3_t out){out[0]=in[0]*scale;out[1]=in[1]*scale;out[2]=in[2]*scale;}
int NUM_FOR_EDICT(edict_t *e){return index_of(e);}
void Q_strncpy(char *dest,char *src,int count){strncpy(dest,src,(size_t)count);}
char *pr_strings;
aw_state_t aw_state;
void (*aw_tx_item)(const char *id,int32_t before,int32_t after,const char *cause,unsigned long caller);
void AW_TxCause(const char *fmt,...){(void)fmt;}
void AW_TxCauseEnd(void){}
void AW_MsgBoxShow(const char *text,const char *const *buttons,int count){printf("message %s\n",text);(void)buttons;(void)count;}

/* the enchantment rows: 1 the Hellfire Staff's (Touch: Burden 0 ft, Fire Damage 5 ft), 2 the PoisonGrip Arrow's (Touch:
 * Paralyze 20 ft, Poison 20 ft), both Cast When Strikes */
static void effect(aw_spell_effect_t *e,int id,int range,int area,int duration,int lo,int hi){
    memset(e,0,sizeof(*e));e->effect=(int16_t)id;e->range=(unsigned char)range;e->area=(unsigned short)area;
    e->duration=(unsigned short)duration;e->magnitude_min=(unsigned short)lo;e->magnitude_max=(unsigned short)hi;
    e->skill=e->attribute=-1;
}
int AW_ActorEnchantCount(void){return 3;}
int AW_ActorEnchantFind(const char *id){
    if(!strcmp(id,"we_hellfirestaff_en"))return 1;
    if(!strcmp(id,"ebony_arrow_sadri_en"))return 2;
    if(!strcmp(id,"fire_arrow_en"))return 3;
    return AW_ACTOR_NONE;
}
int AW_ActorEnchant(int row,aw_enchant_t *out){
    memset(out,0,sizeof(*out));
    if(row==1){out->type=AW_ENCH_STRIKES-1;out->n=2;out->cost=50;out->charge=500;
               effect(&out->effect[0],28,AW_RANGE_TOUCH,0,10,0,10);effect(&out->effect[1],14,AW_RANGE_TOUCH,5,1,4,15);return 1;}
    if(row==2){out->type=AW_ENCH_STRIKES-1;out->n=2;out->cost=5;out->charge=100;
               effect(&out->effect[0],45,AW_RANGE_TOUCH,20,20,1,1);effect(&out->effect[1],27,AW_RANGE_TOUCH,20,50,1,5);return 1;}
    if(row==3){out->type=AW_ENCH_STRIKES-1;out->n=1;out->cost=5;out->charge=100;   /* no area: Fire Damage on Touch */
               effect(&out->effect[0],14,AW_RANGE_TOUCH,0,1,5,10);return 1;}
    return 0;
}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){memset(out,0,sizeof(*out));(void)index;return 1;}
const aw_made_item_t *AW_MadeItemAt(int i){(void)i;return NULL;}
float AW_DialwinMadeItemCost(const aw_spell_effect_t *e,int count,int constant){(void)e;(void)count;(void)constant;return 0;}

/* the player's held weapon and his rounds (the inventory): the Hellfire Staff in his right hand, PoisonGrip Arrows */
static int staff_held=1;
static void staff(aw_inventory_item_t *it){
    memset(it,0,sizeof(*it));strcpy(it->id,"we_hellfirestaff");strcpy(it->name,"Hellfire Staff");
    strcpy(it->enchantment,"we_hellfirestaff_en");it->enchant_kind=AW_ENCH_STRIKES;it->charge_max=500;
}
int AW_InventoryEquippedItem(int slot,aw_inventory_item_t *out){
    if(slot!=AW_SLOT_RIGHT || !staff_held)return 0;
    staff(out);return 1;
}
int AW_InventoryRead(const char *id,aw_inventory_item_t *out){
    memset(out,0,sizeof(*out));
    if(strcmp(id,"ebony arrow_sadri") && strcmp(id,"fire arrow"))return 0;
    strcpy(out->id,id);strcpy(out->name,id);
    strcpy(out->enchantment,strcmp(id,"fire arrow")?"ebony_arrow_sadri_en":"fire_arrow_en");
    out->enchant_kind=AW_ENCH_STRIKES;out->charge_max=100;return 1;
}
/* the player's charge on his staff, his Enchant uses, his record */
static float player_charge=500;static int enchant_uses[8];
float AW_MagicCharge(const aw_state_t *s,const aw_inventory_item_t *it){(void)s;(void)it;return player_charge;}
int AW_MagicSetCharge(aw_state_t *s,const aw_inventory_item_t *it,float charge){(void)s;(void)it;player_charge=charge;return 1;}
int AW_LevelupUse(int skill,int use,float scale){if(skill==9 && use>=0 && use<8)enchant_uses[use]+=(int)scale;return 1;}
int AW_ItemAdd(aw_state_t *state,const char *id,int32_t count){(void)state;(void)id;(void)count;return 1;}
static aw_actor_t player_rec;
aw_actor_t *AW_MwscriptPlayerRecord(void){return &player_rec;}
float AW_ActorStat(const aw_actor_t *a,int stat){(void)a;(void)stat;return 30;}
int AW_EffectsItemSource(const char *id,int row){(void)id;return row>=0?100+row:7;}
int AW_MagicCastLook(int mgef,int range,int fail,float area){(void)mgef;(void)range;(void)fail;(void)area;return 1;}

/* the NPC's weapon (its actor table row 9 holds item row 40, the Hellfire Staff) and its rounds (item row 41, a PoisonGrip
 * Arrow); its charge by its reference and the item row */
static float npc_charge=-1;static int charge_sets;
int AW_ActorWeaponEnchant(int row,int *item){if(row!=9)return AW_ACTOR_NONE;*item=40;return 1;}
float AW_ActorCharge(uint32_t reference,int item,float full){(void)reference;(void)item;return npc_charge<0?full:npc_charge;}
int AW_ActorChargeSet(uint32_t reference,int item,float full,float value){(void)reference;(void)item;(void)full;npc_charge=value;charge_sets++;return 1;}
int AW_ActorItem(int item,aw_item_t *out){
    memset(out,0,sizeof(*out));
    if(item!=41)return 0;
    out->id=41;out->enchant=2;return 1;
}
aw_actor_t *AW_MwscriptActorOf(edict_t *e,int *row){
    int i=index_of(e);
    if(row)*row=i==6?9:-1;
    if(i>1 && i<N && actor[i]){rec[i].reference=(uint32_t)(1000+i);return &rec[i];}
    return NULL;
}
/* the Touch spell's reach: the actor in front (the one struck) */
edict_t *AW_NPCTargetReach(edict_t *p,vec3_t angles,float reach){(void)p;(void)angles;(void)reach;return &ents[2];}
aw_combat_settings_t aw_combat_settings;

/* every landing: by whom, on whom (NULL the player), its range, which effects */
int AW_MwscriptLandFrom(edict_t *caster,edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,
                        int source,int cost){
    int i,k=0;(void)m;(void)source;(void)cost;
    for(i=0;i<n;i++)if(e[i].range==range)k++;
    if(!k)return 0;
    printf("land by %d on %s",index_of(caster),target?"":"player");
    if(target)printf("%d",index_of(target));
    printf(" range %d:",range);
    for(i=0;i<n;i++)if(e[i].range==range)printf(" %d",e[i].effect);
    printf("\n");
    return k;
}
int AW_MwscriptLand(edict_t *target,const aw_spell_effect_t *e,const aw_mgef_t *m,int n,int range,int source){
    return AW_MwscriptLandFrom(target,target,e,m,n,range,source,-1);
}
int AW_MagicAreaLook(const float where[3],int mgef,float feet){
    printf("look %d %g at %g %g %g\n",mgef,feet,where[0],where[1],where[2]);return 1;
}

static void place(void){
    int i;
    for(i=0;i<N;i++){ents[i].free=0;ents[i].v.origin[0]=at[i][0];ents[i].v.origin[1]=at[i][1];ents[i].v.origin[2]=at[i][2];}
}
int main(void){
    aw_spell_effect_t brand[1];aw_mgef_t brand_m[1];
    pr_edict_size=(int)sizeof(edict_t);sv.edicts=ents;sv.num_edicts=N;sv_player=&ents[1];sv.active=true;
    aw_combat_settings.fCombatDistance=128;
    place();
    /* the player's blow with the Hellfire Staff on actor 2: Burden and Fire Damage on it, the Fire Damage's 5 ft (26.7)
     * on actors 3 (10 away) and 4 (20); actor 5 (150) and the attacker are out of it, the object 7 has no record */
    printf("-- the player strikes actor 2\n");
    strike_enchant(&ents[1],&ents[2]);
    printf("-- charge %g, enchant strike uses %d\n",(double)player_charge,enchant_uses[3]);
    /* the NPC (6, 20 away from actor 2) strikes actor 2 with its Hellfire Staff: the player (15 away) is one it reaches,
     * the striker never */
    printf("-- the npc strikes actor 2\n");
    strike_enchant(&ents[6],&ents[2]);
    printf("-- npc charge %g, %d writes\n",(double)npc_charge,charge_sets);
    /* the NPC strikes the player: the area around him (0 -15 0): actor 2 (15 away) and actor 4 (35: out of 26.7) */
    printf("-- the npc strikes the player\n");
    strike_enchant(&ents[6],&ents[1]);
    /* an actor out of the way moved into the area: 5 at (0 -20 0) is 20 from actor 2 */
    printf("-- the player strikes actor 2, actor 5 beside it\n");
    ents[5].v.origin[0]=0;ents[5].v.origin[1]=-20;
    strike_enchant(&ents[1],&ents[2]);
    place();
    /* a spent charge: nothing is cast, nothing bursts */
    printf("-- the npc strikes with its charge spent\n");
    npc_charge=10;
    strike_enchant(&ents[6],&ents[2]);
    npc_charge=-1;
    /* the PoisonGrip Arrow, the player's (its id) and the NPC's (its item row): Paralyze and Poison 20 ft (106.7) on actor
     * 2 and around it: actors 3, 4 and the player or the NPC, never the shooter; actor 5 (150) out */
    printf("-- the player's round strikes actor 2\n");
    shot_enchant(&ents[1],&ents[2],"ebony arrow_sadri",-1);
    printf("-- the npc's round strikes actor 2\n");
    shot_enchant(&ents[6],&ents[2],"",41);
    /* the player's Touch spell (Wizard's Brand: Shock Damage 12 ft, 64) on actor 2 in reach: actors 3 and 4 too */
    printf("-- the player's touch spell on actor 2\n");
    effect(&brand[0],15,AW_RANGE_TOUCH,12,1,50,50);memset(&brand_m[0],0,sizeof(brand_m[0]));
    touch_effects(brand,brand_m,1,5,40);
#ifdef WALL_ROUND
    /* a round that stopped on a wall at (40 0 0) with no actor struck: Paralyze and Poison 20 ft (106.7) around that
     * point: actors 2 (40 away), 3 (30), 4 (44.7), 6 (60) and the player (42.7), never the shooter; actor 5 (110) out */
    {vec3_t wall={40,0,0};int uses=enchant_uses[3];
     printf("-- the player's round on a wall\n");
     shot_enchant_at(&ents[1],wall,"ebony arrow_sadri",-1);
     printf("-- enchant strike uses %d more\n",enchant_uses[3]-uses);
     printf("-- the npc's round on a wall\n");
     shot_enchant_at(&ents[6],wall,"",41);
     printf("-- a round with no area on a wall\n");
     shot_enchant_at(&ents[1],wall,"fire arrow",-1);
     printf("-- a round not enchanted on a wall\n");
     shot_enchant_at(&ents[1],wall,"iron arrow",-1);}
#endif
    printf("-- end\n");
    return 0;
}
