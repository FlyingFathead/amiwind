/* SPDX-License-Identifier: GPL-2.0-or-later
 * NIGHT-EYE-DETECT-NO-EFFECT-71: the real Detect Animal list (aw_detect.c AW_DetectMarks) over the entities a game holds.
 * The builder and "dbg spawn" give every placed or spawned person and creature the class aw_npc, a body aw_corpse
 * (tools/creature_library.py, tools/npc_library.py, tools/prepare_area.py, aw_mwhost.c AW_MwscriptSpawn); a creature's
 * model is progs/c_* (tools/creature_library.py; its skeletal form progs/c_*_k.mdl, tools/creature_tables.py), a person's
 * progs/n_*. The session of 8 December 2026 (two scribs spawned beside the player, Detect Animal 100 on him) looked at 71
 * people and creatures and marked none: the list took a creature by the class aw_creature, which no entity has.
 *
 * The player stands at 1000 2000 100 (engine units, a quarter of the original's) with Detect Animal 100: 2200 original
 * units, 550 engine units (aw_detect.h). Around him, by entity number:
 *   2  a scrib spawned beside him (reference 14745600), its live record a creature's;
 *   3  a scrib spawned beside him (reference 14745601), no live record yet, its ambient slot a creature's;
 *   4  a placed creature (300), no record and no slot: its skeletal creature model;
 *   5  a person (400), his record a person's;
 *   6  a person (500), no record, his slot a person's;
 *   7  a creature (600) 551 engine units away: 2204 original units, out of range;
 *   8  a creature (650) 549 engine units below: 2196 original units, in range;
 *   9  a creature (700) whose record's health is below 1, not marked dead yet (the original's isDead: health below
 *      1; until v0.0.74 a health below 0 in its entity's own field, which nothing fills for an actor);
 *   10 a creature (800) whose record is dead;
 *   11 a body (900, aw_corpse) with a creature's model;   12 a disabled creature (1000);   13 a freed entity;
 *   14 a scrib spawned beside him (14745602) and killed as "chim actors kill" and a fight's last blow leave it
 *      (aw_combat.c AW_CombatTestEngage dead: its fight slot dead with health 0; the entity keeps its class aw_npc, its
 *      reference and its health field, and a spawned actor has no live record to mark it dead);
 *   15 a person (1200) killed in a fight, his record not yet marked dead;
 *   16 a creature (1300) fighting the player: alive, marked.
 * Detect Animal 100 marks 2, 3, 4, 8 and 16, at their places; Detect Animal 7 (154 original units) only 2 and 3; while
 * the player is a werewolf, 5 and 6 instead; none at magnitude 0; at most MAX. Before the class fix: none, and as a
 * werewolf every one of 2 to 6 and 8. Before the dead fix: 14 marked too (and 15 as a werewolf): the session of
 * 8 December 2026 killed one of two scribs and the list marked both 21 lists later, while the original skips a dead
 * actor (OpenMW 0.53 worldimp.cpp 3434-3435 isDead(): health below 1, creaturestats.cpp 179-186). The read-back a session
 * prints ("dbg cast spell list", AW_DetectReport): 13 looked at, 10 of them creatures, 5 marked, each mark by its
 * reference and its place.
 *
 * Detect Key and Detect Enchantment (OpenMW 0.53 worldimp.cpp 3371-3416: an actor, alive or dead, and a container by
 * what they hold, a placed item by itself; mapwindow.cpp 723-725: the creatures' marks, then the keys', then the
 * enchantments'). The same people and creatures hold, by their live records (AW_ActorItems):
 *   5  (400) a loaf, a key and an enchanted ring;   9  (700, dead) an enchanted ring;   10 (800, dead) two loaves;
 *   7  (600, out of range) a key;   12 (1000, disabled) a key;   15 (1200) the key taken from him (count 0);
 * and the places' part (aw_inventory.c AW_InventoryDetect, its own fixture: tests/aga_focus_pickup_test.c) hands a
 * placed key (5000) 100 engine units east, a chest (5001) 100 west with a key and an enchanted ring, and a dropped
 * enchanted thing 100 north. With both at 100: keys at 5, 5000 and 5001, enchantments at 5, 9, 5001 and the drop; 12
 * people and creatures looked at, 5 of them without a live record (not looked in). Detect Key 10 (220 original units)
 * with Detect Enchantment 100: the key on 5 only (its own range for each kind). The list is kept while the world
 * stands still (the map window holds the game) and made again when the server's time, a magnitude or the player's
 * place changes, or when it could not read every placed item's record. */
#include "quakedef.h"
#include "aw_detect.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"
#include <stdarg.h>
#include <stdio.h>

server_t sv;
edict_t *sv_player;
static char pool[1024];
char *pr_strings=pool;
float (*aw_combat_effect_magnitude)(struct edict_s *actor,int effect);
int (*aw_worldui_werewolf)(void);
int (*aw_actor_creature)(edict_t *e);
#define N 17
static edict_t entities[N];
static eval_t refs[N];
static float magnitude,key_magnitude,enchant_magnitude;
static int werewolf,failures;
static aw_actor_t records[9];
static char printed[2048];

void Con_Printf(char *format,...){
    va_list a;size_t at=strlen(printed);
    va_start(a,format);vsnprintf(printed+at,sizeof(printed)-at,format,a);va_end(a);
}
edict_t *EDICT_NUM(int n){return n>=0 && n<N?&entities[n]:NULL;}
eval_t *GetEdictFieldValue(edict_t *e,char *field){
    if(strcmp(field,"aw_ref") || e<entities || e>=entities+N || !(refs[e-entities]._float>0))return NULL;
    return &refs[e-entities];
}
aw_actor_t *AW_ActorGet(uint32_t reference,int row,int create){
    unsigned i;
    if(row!=AW_ACTOR_NONE || create){
        printf("FAIL the list asked for a record to be made (reference %lu, row %d, create %d)\n",(unsigned long)reference,
               row,create);
        failures++;return NULL;
    }
    for(i=0;i<sizeof(records)/sizeof(records[0]);i++)if(records[i].reference==reference)return &records[i];
    return NULL;
}
int AW_ObjectDisabled(unsigned reference){return reference==1000;}
/* aw_combat.c: 0 not fighting, 1 fighting, 2 dead (a fight's body, a body laid or placed dead) */
int AW_CombatSlotState(edict_t *e,float *health){
    int state=e==&entities[14] || e==&entities[15]?2:e==&entities[16]?1:0;
    if(health)*health=state==2?0:e->v.health;
    return state;
}
/* aw_ambient.c slot_creature: 1 a creature's slot, 0 a person's, -1 none */
static int slot_of(edict_t *e){return e==&entities[3]?1:e==&entities[6]?0:-1;}
static float effect(struct edict_s *actor,int which){
    if(actor!=sv_player)return 0;
    return which==AW_EFFECT_DETECT_ANIMAL?magnitude:which==AW_EFFECT_DETECT_KEY?key_magnitude:
           which==AW_EFFECT_DETECT_ENCHANTMENT?enchant_magnitude:0;
}
static int is_werewolf(void){return werewolf;}

/* aw_actorstate.c: a live record's items now (its base list with its changes), by item number */
static const char *const item_ids[]={"","key_test","ring_enchanted_test","bread_test"};
static void hold(int *items,int *counts,int *equipped,int *n,int max,int item,int count){
    if(*n>=max)return;
    items[*n]=item;counts[*n]=count;equipped[*n]=0;(*n)++;
}
int AW_ActorItems(const aw_actor_t *a,int *items,int *counts,int *equipped,int max){
    int n=0;
    if(!items || !counts || !equipped){printf("FAIL the list asked for items without the room for them\n");failures++;return 0;}
    switch(a->reference){
    case 400:hold(items,counts,equipped,&n,max,3,1);hold(items,counts,equipped,&n,max,1,1);
             hold(items,counts,equipped,&n,max,2,1);break;
    case 700:hold(items,counts,equipped,&n,max,2,1);break;
    case 800:hold(items,counts,equipped,&n,max,3,2);break;
    case 600:case 1000:hold(items,counts,equipped,&n,max,1,1);break;
    case 1200:hold(items,counts,equipped,&n,max,1,0);break;
    default:break;
    }
    return n;
}
int AW_ActorItemId(int item,char *out,int capacity){
    if(item<1 || item>3 || capacity<1)return 0;
    snprintf(out,(size_t)capacity,"%s",item_ids[item]);
    return 1;
}
/* aw_inventory.c: an id's bits by its catalogue record (the key flag, an enchantment) */
int AW_InventoryDetectBits(const char *id){
    if(!strcmp(id,"key_test"))return AW_DETECT_HAS_KEY;
    if(!strcmp(id,"ring_enchanted_test"))return AW_DETECT_HAS_ENCHANTMENT;
    return 0;
}
/* aw_inventory.c: the places' part, in engine units; its own rules are tested in tests/aga_focus_pickup_test.c */
static int inventory_calls,inventory_want;static unsigned long inventory_unread;static float inventory_range;
int AW_InventoryDetect(const float at[3],float range,int want,
                       void (*visit)(void *context,const float place[3],unsigned reference,int has),void *context,
                       unsigned long seen[4]){
    static const float key[3]={1100,2000,100},chest[3]={900,2000,100},dropped[3]={1000,2100,100};
    inventory_calls++;inventory_range=range;inventory_want=want;
    if(at[0]!=sv_player->v.origin[0] || at[1]!=sv_player->v.origin[1] || at[2]!=sv_player->v.origin[2]){
        printf("FAIL the places were asked from %.0f %.0f %.0f, not the player's place\n",at[0],at[1],at[2]);failures++;
    }
    seen[0]=3;seen[1]=1;seen[2]=1;seen[3]=inventory_unread;
    if(want&AW_DETECT_HAS_KEY)visit(context,key,5000,AW_DETECT_HAS_KEY);
    if(want&(AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT))
        visit(context,chest,5001,AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT);
    if(want&AW_DETECT_HAS_ENCHANTMENT)visit(context,dropped,0,AW_DETECT_HAS_ENCHANTMENT);
    return 3;
}

static int text(const char *s){
    static int used=1;int at=used;
    strcpy(pool+used,s);used+=(int)strlen(s)+1;return at;
}
static void place(int i,const char *class,const char *model,unsigned ref,float dx,float dy,float dz,float health){
    edict_t *e=&entities[i];
    e->v.classname=class?text(class):0;e->v.model=model?text(model):0;
    e->v.origin[0]=1000+dx;e->v.origin[1]=2000+dy;e->v.origin[2]=100+dz;e->v.health=health;
    refs[i]._float=(float)ref;
}
static void record(int i,unsigned ref,int kind,int flags){
    records[i].reference=ref;records[i].kind=(unsigned char)kind;records[i].flags=(uint16_t)flags;
    records[i].dyn_base[0]=records[i].dyn_cur[0]=30;   /* alive; a dead one's death is its flag or its health */
}
/* the one reading of an actor's death (aw_actorhealth.c AW_ActorIsDead, ACTOR-HEALTH-STATES-74; its own native test
 * tests/test_actor_health_native.py) on this fixture's records and fights: a body placed dead; an actor by its fight
 * (a fight's body), else its record (marked dead, or out of a fight its health under 1); never the entity's health */
int AW_ActorIsDead(edict_t *e){
    const char *c;eval_t *r;aw_actor_t *a;int state;
    if(!e || e->free || !e->v.classname)return 0;
    if(e==sv_player)return e->v.health<=0;
    c=pr_strings+e->v.classname;
    if(!strcmp(c,"aw_corpse"))return 1;
    if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;
    if((state=AW_CombatSlotState(e,NULL))==2)return 1;
    r=GetEdictFieldValue(e,"aw_ref");
    a=r?AW_ActorGet((uint32_t)r->_float,AW_ACTOR_NONE,0):NULL;
    return a && ((a->flags&AWL_DEAD) || (state!=1 && AW_ACTOR_HEALTH_DEAD(a->dyn_cur[0])));
}
static void expect(const char *what,float (*got)[3],int n,const int *want,int wanted){
    int i,k;
    printf("%s: %d marked\n",what,n);
    if(n!=wanted){printf("FAIL %s: %d marked, expected %d\n",what,n,wanted);failures++;return;}
    for(i=0;i<n;i++)for(k=0;k<3;k++)
        if(got[i][k]!=entities[want[i]].v.origin[k]){
            printf("FAIL %s: mark %d at %.0f %.0f %.0f, expected entity %d's place\n",what,i,got[i][0],got[i][1],got[i][2],
                   want[i]);
            failures++;break;
        }
}
/* the marks of the item kinds: WANTED places in engine units, each with its kind (AW_DETECT_*) */
typedef struct {float at[3];int kind;} mark_t;
static void expect_marks(const char *what,float (*got)[3],const unsigned char *kind,int n,const mark_t *want,int wanted){
    int i,k;
    printf("%s: %d marked\n",what,n);
    if(n!=wanted){printf("FAIL %s: %d marked, expected %d\n",what,n,wanted);failures++;return;}
    for(i=0;i<n;i++){
        for(k=0;k<3 && got[i][k]==want[i].at[k];k++);
        if(k<3 || kind[i]!=want[i].kind){
            printf("FAIL %s: mark %d at %.0f %.0f %.0f of kind %d, expected %.0f %.0f %.0f of kind %d\n",what,i,got[i][0],
                   got[i][1],got[i][2],kind[i],want[i].at[0],want[i].at[1],want[i].at[2],want[i].kind);
            failures++;
        }
    }
}
static void expect_counts(const char *what,const unsigned long *want){
    unsigned long got[AW_DETECT_ITEM_COUNTS];int i;
    AW_DetectItemCounts(got);
    for(i=0;i<AW_DETECT_ITEM_COUNTS;i++)
        if(got[i]!=want[i]){printf("FAIL %s: item count %d is %lu, expected %lu\n",what,i,got[i],want[i]);failures++;}
}

#define REPORT "Detect Animal: 1 lists made; the last one looked at 13 people and creatures (10 creatures), 5 marked\n" \
               " marked ref 14745600 at 1016 2000 100\n marked ref 14745601 at 1000 1976 100\n" \
               " marked ref 300 at 1100 2100 100\n marked ref 650 at 1000 2000 -449\n marked ref 1300 at 960 2000 100\n"
#define ITEM_REPORT "Detect Animal: 4 lists made; the last one looked at 0 people and creatures (0 creatures), 0 marked\n" \
    "Detect Key and Detect Enchantment: 1 lists made, 0 kept while the world stood still; the last one looked at 3 placed " \
    "items, 1 containers, 12 people and creatures and 1 dropped items: 3 keys and 4 enchanted things marked\n" \
    " not looked in: 0 placed items (their record not read yet), 5 people and creatures (no live record); 0 marks past " \
    "the list's room\n" \
    " key ref 400 at 1030 2030 100\n key ref 5000 at 1100 2000 100\n key ref 5001 at 900 2000 100\n" \
    " enchanted ref 400 at 1030 2030 100\n enchanted ref 700 at 1010 2010 100\n enchanted ref 5001 at 900 2000 100\n" \
    " enchanted ref 0 at 1000 2100 100\n"
#define ITEM_REPORT_OFF "Detect Animal: 7 lists made; the last one looked at 0 people and creatures (0 creatures), 0 marked\n" \
    "Detect Key and Detect Enchantment: 8 lists made, 3 kept while the world stood still; the last one looked at 0 placed " \
    "items, 0 containers, 0 people and creatures and 0 dropped items: 0 keys and 0 enchanted things marked\n"
static void expect_animal_kinds(const char *what,const unsigned char *kind,int n){
    int i;
    for(i=0;i<n;i++)if(kind[i]!=AW_DETECT_ANIMAL){printf("FAIL %s: mark %d of kind %d\n",what,i,kind[i]);failures++;}
}
static void expect_calls(const char *what,int calls,float range,int want){
    if(inventory_calls!=calls || inventory_range!=range || inventory_want!=want){
        printf("FAIL %s: the places asked %d times, last over %.1f for %d; expected %d, %.1f, %d\n",what,inventory_calls,
               inventory_range,inventory_want,calls,range,want);
        failures++;
    }
}
int main(void){
    static const int creatures[]={2,3,4,8,16},near[]={2,3},people[]={5,6};
    /* the item kinds' marks: keys (5, the placed key, the chest), then enchantments (5, 9, the chest, the drop) */
    static const mark_t both[]={{{1030,2030,100},AW_DETECT_KEY},{{1100,2000,100},AW_DETECT_KEY},
                                {{900,2000,100},AW_DETECT_KEY},{{1030,2030,100},AW_DETECT_ENCHANTMENT},
                                {{1010,2010,100},AW_DETECT_ENCHANTMENT},{{900,2000,100},AW_DETECT_ENCHANTMENT},
                                {{1000,2100,100},AW_DETECT_ENCHANTMENT}};
    static const mark_t short_key[]={{{1030,2030,100},AW_DETECT_KEY},{{1030,2030,100},AW_DETECT_ENCHANTMENT},
                                     {{1010,2010,100},AW_DETECT_ENCHANTMENT},{{900,2000,100},AW_DETECT_ENCHANTMENT},
                                     {{1000,2100,100},AW_DETECT_ENCHANTMENT}};
    static const mark_t all[]={{{1016,2000,100},AW_DETECT_ANIMAL},{{1000,1976,100},AW_DETECT_ANIMAL},
                               {{1100,2100,100},AW_DETECT_ANIMAL},{{1000,2000,-449},AW_DETECT_ANIMAL},
                               {{960,2000,100},AW_DETECT_ANIMAL},{{1030,2030,100},AW_DETECT_KEY},
                               {{1100,2000,100},AW_DETECT_KEY},{{900,2000,100},AW_DETECT_KEY},
                               {{1030,2030,100},AW_DETECT_ENCHANTMENT},{{1010,2010,100},AW_DETECT_ENCHANTMENT},
                               {{900,2000,100},AW_DETECT_ENCHANTMENT},{{1000,2100,100},AW_DETECT_ENCHANTMENT}};
    static const unsigned long after_a[]={1,0,3,1,12,1,3,4,0,5,0},after_b[]={1,1,3,1,12,1,3,4,0,5,0},
                               moved[]={2,1,3,1,12,1,3,4,0,5,0},later[]={3,1,3,1,12,1,3,4,0,5,0},
                               short_counts[]={4,1,3,1,12,1,1,4,0,5,0},keys_only[]={5,1,3,1,12,1,3,0,0,5,0},
                               unread[]={7,1,3,1,12,1,3,4,2,5,0},with_animal[]={8,1,3,1,12,1,3,4,0,5,0},
                               kept_twice[]={8,3,3,1,12,1,3,4,0,5,0},off[]={8,3,0,0,0,0,0,0,0,0,0};
    float out[16][3];unsigned char kinds[16];int n;unsigned long counts[4];
    sv.active=true;sv.num_edicts=N;sv.edicts=entities;
    aw_combat_effect_magnitude=effect;aw_worldui_werewolf=is_werewolf;aw_actor_creature=slot_of;
    place(0,"worldspawn",NULL,0,0,0,0,0);
    place(1,"player","progs/player.mdl",0,0,0,0,100);sv_player=&entities[1];
    place(2,"aw_npc","progs/c_6b3c0a7f2e11.mdl",14745600,16,0,0,25);record(0,14745600,1,0);
    place(3,"aw_npc","progs/c_6b3c0a7f2e11.mdl",14745601,0,-24,0,25);
    place(4,"aw_npc","progs/c_9d8917efa100_k.mdl",300,100,100,0,30);
    place(5,"aw_npc","progs/n_fargoth.mdl",400,30,30,0,40);record(1,400,0,0);
    place(6,"aw_npc","progs/n_b0a3e5c1d2f4.mdl",500,-30,0,0,40);
    place(7,"aw_npc","progs/c_6b3c0a7f2e11.mdl",600,551,0,0,25);record(2,600,1,0);
    place(8,"aw_npc","progs/c_6b3c0a7f2e11.mdl",650,0,0,-549,25);record(3,650,1,0);
    place(9,"aw_npc","progs/c_6b3c0a7f2e11.mdl",700,10,10,0,0);record(4,700,1,0);records[4].dyn_cur[0]=0.5f;
    place(10,"aw_npc","progs/c_6b3c0a7f2e11.mdl",800,-10,-10,0,30);record(5,800,1,AWL_DEAD);
    place(11,"aw_corpse","progs/c_6b3c0a7f2e11.mdl",900,5,5,0,0);
    place(12,"aw_npc","progs/c_6b3c0a7f2e11.mdl",1000,20,-20,0,25);
    place(13,"aw_npc","progs/c_6b3c0a7f2e11.mdl",1100,8,8,0,25);entities[13].free=true;
    place(14,"aw_npc","progs/c_6b3c0a7f2e11.mdl",14745602,0,24,0,0);
    place(15,"aw_npc","progs/n_c4d2e6a8b0f1.mdl",1200,-30,30,0,40);record(6,1200,0,0);
    place(16,"aw_npc","progs/c_6b3c0a7f2e11.mdl",1300,-40,0,0,20);record(7,1300,1,0);
    record(8,1000,1,0);

    magnitude=100;werewolf=0;
    n=AW_DetectMarks(out,kinds,16);expect("Detect Animal 100",out,n,creatures,5);
    expect_animal_kinds("Detect Animal 100",kinds,n);
    /* the read-back: the numbers, then each mark by its reference and its place in engine units */
    AW_DetectCounts(counts);
    if(counts[0]!=1 || counts[1]!=13 || counts[2]!=10 || counts[3]!=5){
        printf("FAIL the numbers: %lu lists, %lu looked at, %lu creatures, %lu marked; expected 1 13 10 5\n",counts[0],
               counts[1],counts[2],counts[3]);
        failures++;
    }
    printed[0]=0;AW_DetectReport();
    if(strcmp(printed,REPORT)){printf("FAIL the read-back:\n%sexpected:\n%s",printed,REPORT);failures++;}
    magnitude=7;
    n=AW_DetectMarks(out,kinds,16);expect("Detect Animal 7",out,n,near,2);
    magnitude=100;werewolf=1;
    n=AW_DetectMarks(out,kinds,16);expect("Detect Animal 100, the player a werewolf",out,n,people,2);
    werewolf=0;
    n=AW_DetectMarks(out,kinds,2);expect("Detect Animal 100, at most 2",out,n,creatures,2);
    magnitude=0;
    n=AW_DetectMarks(out,kinds,16);expect("no Detect Animal",out,n,creatures,0);
    /* no list at magnitude 0: the lists made stay, the last list's numbers are none */
    printed[0]=0;AW_DetectReport();
    if(strcmp(printed,"Detect Animal: 4 lists made; the last one looked at 0 people and creatures (0 creatures), 0 marked\n")){
        printf("FAIL the read-back after the effect: %s",printed);failures++;
    }
    if(inventory_calls){printf("FAIL Detect Animal alone asked the places %d times\n",inventory_calls);failures++;}

    /* Detect Key 100 and Detect Enchantment 100: the actors by what they hold (a dead one too), the places' part,
     * each kind's marks in the original's order, over the widest range (550 engine units) */
    sv.time=1;key_magnitude=100;enchant_magnitude=100;
    n=AW_DetectMarks(out,kinds,16);expect_marks("Detect Key 100 and Detect Enchantment 100",out,kinds,n,both,7);
    expect_counts("Detect Key 100 and Detect Enchantment 100",after_a);
    expect_calls("Detect Key 100 and Detect Enchantment 100",1,550,AW_DETECT_HAS_KEY|AW_DETECT_HAS_ENCHANTMENT);
    printed[0]=0;AW_DetectReport();
    if(strcmp(printed,ITEM_REPORT)){printf("FAIL the item read-back:\n%sexpected:\n%s",printed,ITEM_REPORT);failures++;}
    /* the world stood still (the map window): the list kept, nothing read again */
    n=AW_DetectMarks(out,kinds,16);expect_marks("the same, the world still",out,kinds,n,both,7);
    expect_counts("the same, the world still",after_b);expect_calls("the same, the world still",1,550,3);
    /* the player moved: made again from his new place */
    sv_player->v.origin[0]=999;
    n=AW_DetectMarks(out,kinds,16);expect_marks("the player moved",out,kinds,n,both,7);
    expect_counts("the player moved",moved);expect_calls("the player moved",2,550,3);
    sv_player->v.origin[0]=1000;
    /* the server's time moved */
    sv.time=2;
    n=AW_DetectMarks(out,kinds,16);expect_marks("the time moved",out,kinds,n,both,7);
    expect_counts("the time moved",later);expect_calls("the time moved",3,550,3);
    /* Detect Key 10 (220 original units) with Detect Enchantment 100: each kind its own range; the key on 5 (170
     * original units away) only, the placed key and the chest's key (400 away) not */
    key_magnitude=10;
    n=AW_DetectMarks(out,kinds,16);expect_marks("Detect Key 10 and Detect Enchantment 100",out,kinds,n,short_key,5);
    expect_counts("Detect Key 10 and Detect Enchantment 100",short_counts);
    expect_calls("Detect Key 10 and Detect Enchantment 100",4,550,3);
    /* Detect Key alone: the keys only, asked for keys only */
    key_magnitude=100;enchant_magnitude=0;
    n=AW_DetectMarks(out,kinds,16);expect_marks("Detect Key 100 alone",out,kinds,n,both,3);
    expect_counts("Detect Key 100 alone",keys_only);expect_calls("Detect Key 100 alone",5,550,AW_DETECT_HAS_KEY);
    /* placed items whose record was not read yet: the list is made again on the next call, the world still or not */
    enchant_magnitude=100;inventory_unread=2;sv.time=3;
    AW_DetectMarks(out,kinds,16);n=AW_DetectMarks(out,kinds,16);
    expect_marks("records not read yet",out,kinds,n,both,7);
    expect_counts("records not read yet",unread);expect_calls("records not read yet",7,550,3);
    printed[0]=0;AW_DetectReport();
    if(!strstr(printed," not looked in: 2 placed items (their record not read yet), 5 people and creatures (no live "
                       "record); 0 marks past the list's room\n")){
        printf("FAIL the read-back of the records not read:\n%s",printed);failures++;
    }
    /* the three together: the creatures first, then the keys, then the enchantments (mapwindow.cpp 723-725) */
    inventory_unread=0;sv.time=4;magnitude=100;
    n=AW_DetectMarks(out,kinds,16);expect_marks("Detect Animal, Key and Enchantment 100",out,kinds,n,all,12);
    expect_counts("Detect Animal, Key and Enchantment 100",with_animal);
    n=AW_DetectMarks(out,kinds,6);expect_marks("the three, at most 6",out,kinds,n,all,6);
    n=AW_DetectMarks(out,NULL,16);
    if(n!=12){printf("FAIL without the kinds: %d marked, expected 12\n",n);failures++;}
    expect_counts("the three, kept twice",kept_twice);expect_calls("the three, kept twice",8,550,3);
    /* all off: no marks, the last list's numbers none, the lists made kept */
    magnitude=0;key_magnitude=0;enchant_magnitude=0;
    n=AW_DetectMarks(out,kinds,16);
    if(n){printf("FAIL every effect off: %d marked\n",n);failures++;}
    expect_counts("every effect off",off);expect_calls("every effect off",8,550,3);
    printed[0]=0;AW_DetectReport();
    if(strcmp(printed,ITEM_REPORT_OFF)){printf("FAIL the read-back after the effects:\n%sexpected:\n%s",printed,
                                               ITEM_REPORT_OFF);failures++;}
    printf("%s\n",failures?"FAILED":"passed");
    return failures?1:0;
}
