/* SPDX-License-Identifier: GPL-2.0-or-later
 * NIGHT-EYE-DETECT-NO-EFFECT-71: Detect Animal's, Detect Key's and Detect Enchantment's marks on the map (the rules:
 * aw_detect.h). */
#include <string.h>
#include "aw_detect.h"

float AW_DetectRange(float magnitude){return magnitude>0?magnitude*AW_DETECT_UNITS_PER_FOOT:0;}
/* nearer than the range of MAGNITUDE feet (worldimp.cpp 3364-3366: at the range is out) */
static int within(const float at[3],float magnitude,const float position[3]){
    float range=AW_DetectRange(magnitude),d[3];
    if(!(range>0))return 0;
    d[0]=position[0]-at[0];d[1]=position[1]-at[1];d[2]=position[2]-at[2];
    return d[0]*d[0]+d[1]*d[1]+d[2]*d[2]<range*range;
}
int AW_DetectCreature(const float at[3],float magnitude,int werewolf,const aw_detect_actor_t *a){
    if(!a || !within(at,magnitude,a->position))return 0;
    if(a->disabled)return 0;
    if(werewolf?a->creature:!a->creature)return 0;             /* 3425-3432 */
    return !a->dead;                                           /* 3434-3435 */
}
int AW_DetectItem(const float at[3],float magnitude,const float position[3],int disabled,int has,int want){
    if(!position || !want || !within(at,magnitude,position))return 0;
    if(disabled)return 0;                                      /* 3368-3369 */
    return (has&want)!=0;                                      /* 3437-3440 */
}
int AW_DetectKindCreature(int record,int slot,const char *model){
    if(record>=0)return record==1;
    if(slot>=0)return slot==1;
    return model && !strncmp(model,"progs/c_",8);
}

#ifndef AW_DETECT_RULES_ONLY
#include "quakedef.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: an actor's health and death, one reading */
#include "aw_combat.h"      /* aw_combat_effect_magnitude: the active effects and the always-active spells together */
#include "aw_inventory.h"   /* aw_worldui_werewolf: the player's werewolf form; AW_InventoryDetect, AW_InventoryDetectBits */
#include "aw_move.h"        /* AW_MOVE_UNIT_SCALE: original to engine units */
#include "aw_tryalloc.h"
/* aw_scene.c (FOCUS-NPC-OVERRIDES-ITEM-62): an actor's ambient slot, 1 a creature, 0 a person, -1 no slot */
extern int (*aw_actor_creature)(edict_t *e);
int AW_CombatSlotState(edict_t *e,float *health);   /* aw_combat.c: 0 not fighting, 1 fighting, 2 dead */

static unsigned long counts[4];
static uint32_t reported_ref[AW_DETECT_REPORTED];static float reported_at[AW_DETECT_REPORTED][3];
void AW_DetectCounts(unsigned long out[4]){memcpy(out,counts,sizeof(counts));}
/* The two item kinds' last list: AW_DETECT_KEPT marks and an actor's first AW_DETECT_ACTOR_ITEMS items, in one block
 * allocated at the first list (about 4.6 KB; nothing while neither effect was ever on), and what it was made for */
#define AW_DETECT_KEPT 128
#define AW_DETECT_ACTOR_ITEMS 128
typedef struct {float at[3];uint32_t ref;unsigned char kind;} kept_mark_t;
typedef struct {kept_mark_t mark[AW_DETECT_KEPT];int items[AW_DETECT_ACTOR_ITEMS],item_counts[AW_DETECT_ACTOR_ITEMS],
                worn[AW_DETECT_ACTOR_ITEMS];} kept_t;
static kept_t *kept;static int kept_n;
static double kept_time;static const void *kept_world;static float kept_magnitude[2],kept_from[3];static int kept_made;
static unsigned long item_counts[AW_DETECT_ITEM_COUNTS];
void AW_DetectItemCounts(unsigned long out[AW_DETECT_ITEM_COUNTS]){memcpy(out,item_counts,sizeof(item_counts));}
static void report_kind(int kind,const char *what){
    int i,n=0;
    for(i=0;i<kept_n && n<AW_DETECT_REPORTED;i++){
        const kept_mark_t *m=&kept->mark[i];
        if(m->kind!=kind)continue;
        Con_Printf(" %s ref %lu at %.0f %.0f %.0f\n",what,(unsigned long)m->ref,m->at[0],m->at[1],m->at[2]);
        n++;
    }
}
void AW_DetectReport(void){
    unsigned long i;
    if(counts[0]){
        Con_Printf("Detect Animal: %lu lists made; the last one looked at %lu people and creatures (%lu creatures), %lu marked\n",
                   counts[0],counts[1],counts[2],counts[3]);
        for(i=0;i<counts[3] && i<AW_DETECT_REPORTED;i++)
            Con_Printf(" marked ref %lu at %.0f %.0f %.0f\n",(unsigned long)reported_ref[i],reported_at[i][0],
                       reported_at[i][1],reported_at[i][2]);
    }
    if(!item_counts[0])return;
    Con_Printf("Detect Key and Detect Enchantment: %lu lists made, %lu kept while the world stood still; the last one "
               "looked at %lu placed items, %lu containers, %lu people and creatures and %lu dropped items: %lu keys and "
               "%lu enchanted things marked\n",item_counts[0],item_counts[1],item_counts[2],item_counts[3],item_counts[4],
               item_counts[5],item_counts[6],item_counts[7]);
    if(item_counts[8] || item_counts[9] || item_counts[10])
        Con_Printf(" not looked in: %lu placed items (their record not read yet), %lu people and creatures (no live "
                   "record); %lu marks past the list's room\n",item_counts[8],item_counts[9],item_counts[10]);
    if(kept){report_kind(AW_DETECT_KEY,"key");report_kind(AW_DETECT_ENCHANTMENT,"enchanted");}
}
static uint32_t ref_of(edict_t *e){
    eval_t *v=GetEdictFieldValue(e,"aw_ref");
    return v && v->_float>=1 && v->_float<=16777215.0f?(uint32_t)v->_float:0;
}
/* the two item kinds' list: the player at AT (original units), the effects' magnitudes (key, enchantment) */
typedef struct {float at[3],magnitude[2];} item_list_t;
static void keep(const float place[3],uint32_t ref,int kind){
    kept_mark_t *m;
    if(kept_n>=AW_DETECT_KEPT){item_counts[10]++;return;}
    m=&kept->mark[kept_n++];
    memcpy(m->at,place,sizeof(m->at));m->ref=ref;m->kind=(unsigned char)kind;
    item_counts[kind==AW_DETECT_KEY?6:7]++;
}
/* a thing at PLACE (engine units) holding or being HAS (AW_DETECT_HAS_*): a mark of each kind that detects it (a
 * container with a key and an enchanted ring gets both, as the original adds a marker per kind) */
static void item_visit(void *context,const float place[3],unsigned reference,int has){
    const item_list_t *l=(const item_list_t *)context;float position[3];int k;
    for(k=0;k<3;k++)position[k]=place[k]/AW_MOVE_UNIT_SCALE;
    if(AW_DetectItem(l->at,l->magnitude[0],position,0,has,AW_DETECT_HAS_KEY))keep(place,reference,AW_DETECT_KEY);
    if(AW_DetectItem(l->at,l->magnitude[1],position,0,has,AW_DETECT_HAS_ENCHANTMENT))
        keep(place,reference,AW_DETECT_ENCHANTMENT);
}
/* what a person's or creature's record holds now (its base list with its changes: a take from its body, a theft, a
 * script's RemoveItem; OpenMW reads the actor's container store, worldimp.cpp 3402-3411) */
static int actor_bits(const aw_actor_t *r){
    int n=AW_ActorItems(r,kept->items,kept->item_counts,kept->worn,AW_DETECT_ACTOR_ITEMS),i,bits=0;char id[64];
    for(i=0;i<n && bits!=(AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT);i++)
        if(kept->item_counts[i]>0 && AW_ActorItemId(kept->items[i],id,sizeof(id)))bits|=AW_InventoryDetectBits(id);
    return bits;
}
static void item_list(edict_t *p,const float at[3],const float magnitude[2]){
    item_list_t l;float position[3],widest=magnitude[0]>magnitude[1]?magnitude[0]:magnitude[1];
    unsigned long seen[4]={0,0,0,0};int i,k,want=(magnitude[0]>0?AW_DETECT_HAS_KEY:0)|
                                             (magnitude[1]>0?AW_DETECT_HAS_ENCHANTMENT:0);
    memcpy(l.at,at,sizeof(l.at));l.magnitude[0]=magnitude[0];l.magnitude[1]=magnitude[1];
    kept_n=0;for(k=2;k<AW_DETECT_ITEM_COUNTS;k++)item_counts[k]=0;
    item_counts[0]++;
    /* the people and creatures, alive or dead, and the bodies: by what they hold (a dead actor too: worldimp.cpp
     * checks death only for Detect Animal) */
    for(i=1;i<sv.num_edicts;i++){
        edict_t *e=EDICT_NUM(i);const char *c;uint32_t ref;aw_actor_t *r;int bits;
        if(e==p || e->free || !e->v.classname)continue;
        c=pr_strings+e->v.classname;
        if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature") && strcmp(c,"aw_corpse"))continue;
        for(k=0;k<3;k++)position[k]=e->v.origin[k]/AW_MOVE_UNIT_SCALE;
        ref=ref_of(e);
        if(!AW_DetectItem(at,widest,position,ref && AW_ObjectDisabled(ref),want,want))continue;
        item_counts[4]++;
        /* the record the area load made for every placed actor (a spawned one before its first change has none: not
         * made here, counted) */
        if(!ref || !(r=AW_ActorGet(ref,AW_ACTOR_NONE,0))){item_counts[9]++;continue;}
        if((bits=actor_bits(r))!=0)item_visit(&l,e->v.origin,ref,bits);
    }
    /* the placed items, the containers and what the player dropped (aw_inventory.c), engine units */
    AW_InventoryDetect(p->v.origin,AW_DetectRange(widest)*AW_MOVE_UNIT_SCALE,want,item_visit,&l,seen);
    item_counts[2]=seen[0];item_counts[3]=seen[1];item_counts[5]=seen[2];item_counts[8]=seen[3];
}
int AW_DetectMarks(float (*out)[3],unsigned char *kind,int max){
    float magnitude,at[3],items[2];int i,k,n=0,werewolf;edict_t *p;
    counts[1]=counts[2]=counts[3]=0;   /* the last list's numbers: none when no list is made */
    if(!sv.active || !sv_player || sv_player->free || max<1 || !aw_combat_effect_magnitude)return 0;
    p=sv_player;
    for(k=0;k<3;k++)at[k]=p->v.origin[k]/AW_MOVE_UNIT_SCALE;
    /* the summed magnitude (getMagicEffects().getOrDefault(DetectAnimal), worldimp.cpp 3449): a spell, a scroll, a
     * potion, a worn item's constant effect */
    if((magnitude=aw_combat_effect_magnitude(sv_player,AW_EFFECT_DETECT_ANIMAL))>0){
        counts[0]++;
        werewolf=aw_worldui_werewolf && aw_worldui_werewolf();
        for(i=1;i<sv.num_edicts && n<max;i++){
            edict_t *e=EDICT_NUM(i);aw_detect_actor_t a;const char *c;uint32_t ref;aw_actor_t *r;
            if(e==p || e->free || !e->v.classname)continue;
            c=pr_strings+e->v.classname;
            if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))continue;   /* a body (aw_corpse) is dead */
            counts[1]++;
            memset(&a,0,sizeof(a));
            for(k=0;k<3;k++)a.position[k]=e->v.origin[k]/AW_MOVE_UNIT_SCALE;
            ref=ref_of(e);r=ref?AW_ActorGet(ref,AW_ACTOR_NONE,0):NULL;
            /* the kind by the record, the slot or the model (aw_detect.h): every placed actor is an aw_npc */
            a.creature=(unsigned char)AW_DetectKindCreature(r?(int)r->kind:-1,aw_actor_creature?aw_actor_creature(e):-1,
                                                            e->v.model?pr_strings+e->v.model:NULL);
            if(a.creature)counts[2]++;
            /* DETECT-ANIMAL-DEAD-STILL-MARKED-72: dead as the original's isDead() (health below 1): a fight's body by its
             * fight slot (a kill leaves the entity an aw_npc with its reference, and a spawned actor has no live record; the
             * session of 8 December 2026 killed one of two scribs and both stayed marked), a body laid or placed dead (the
             * same state), a record marked dead: aw_actorhealth.c, ACTOR-HEALTH-STATES-74 */
            a.dead=AW_ActorIsDead(e);
            a.disabled=ref && AW_ObjectDisabled(ref);
            if(!AW_DetectCreature(at,magnitude,werewolf,&a))continue;
            for(k=0;k<3;k++)out[n][k]=e->v.origin[k];
            if(kind)kind[n]=AW_DETECT_ANIMAL;
            if(n<AW_DETECT_REPORTED){reported_ref[n]=ref;for(k=0;k<3;k++)reported_at[n][k]=e->v.origin[k];}
            n++;counts[3]++;
        }
    }
    /* Detect Key and Detect Enchantment (getOrDefault(DetectKey), (DetectEnchantment), worldimp.cpp 3451-3454) */
    items[0]=aw_combat_effect_magnitude(sv_player,AW_EFFECT_DETECT_KEY);
    items[1]=aw_combat_effect_magnitude(sv_player,AW_EFFECT_DETECT_ENCHANTMENT);
    if(!(items[0]>0))items[0]=0;
    if(!(items[1]>0))items[1]=0;
    if(!items[0] && !items[1]){
        kept_n=0;kept_made=0;for(k=2;k<AW_DETECT_ITEM_COUNTS;k++)item_counts[k]=0;
        return n;
    }
    if(!kept && !(kept=(kept_t *)AW_TryMalloc(sizeof(*kept))))return n;   /* no room: no marks of these kinds */
    /* the world stood still (the map window holds the game: the server's time does not move) and nothing the list
     * reads changed: the last list stands */
    if(kept_made && kept_time==sv.time && kept_world==(const void *)sv.worldmodel && kept_magnitude[0]==items[0] &&
       kept_magnitude[1]==items[1] && !memcmp(kept_from,p->v.origin,sizeof(kept_from)))item_counts[1]++;
    else{
        item_list(p,at,items);
        /* a list with placed items not read yet (aw_inventory.c reads so many a call) is made again next time */
        kept_made=!item_counts[8];kept_time=sv.time;kept_world=(const void *)sv.worldmodel;
        kept_magnitude[0]=items[0];kept_magnitude[1]=items[1];memcpy(kept_from,p->v.origin,sizeof(kept_from));
    }
    /* the keys' marks, then the enchantments' (mapwindow.cpp 724-725) */
    for(k=AW_DETECT_KEY;k<=AW_DETECT_ENCHANTMENT;k++)
        for(i=0;i<kept_n && n<max;i++){
            if(kept->mark[i].kind!=k)continue;
            memcpy(out[n],kept->mark[i].at,sizeof(out[n]));
            if(kind)kind[n]=(unsigned char)k;
            n++;
        }
    return n;
}
#endif
