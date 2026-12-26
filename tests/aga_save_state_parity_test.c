/* SPDX-License-Identifier: GPL-2.0-or-later
 * SAVE-STATE-PARITY-73: what a save keeps that OpenMW 0.53 keeps and the engine did not (tests/test_save_state_parity.py).
 * The real selection and load of aw_cast.c (AW_CastSelect, AW_CastLoaded), the pure rules of aw_cast_rules.c (the
 * powers' 24 game hours) and aw_breath_rules.c (the breath left as its fact), on a fact store that stands for the world
 * change list's named facts (aw_state.h aw_state_fact_get / _set; aw_mwhost.c binds them to the list in the engine).
 * The spell table here stands for the actor table's rows: a "build" is the order of its rows, so a save of one build
 * read by another finds its spell by record id, never by row. Every result is printed; the Python side checks them. */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "quakedef.h"
#include "aw_cast.h"
#include "aw_state.h"
#include "aw_inventory.h"
#include "aw_hand_models.h"
#include "aw_breath.h"

/* ---- the world change list's named facts ---- */
#define FACTS 64
static struct {char id[64];int32_t value;} facts[FACTS];
static int nfacts;
static int fact_get(const char *id,int32_t *out){
    int i;
    for(i=0;i<nfacts;i++)if(!strcmp(facts[i].id,id)){if(out)*out=facts[i].value;return 1;}
    return 0;
}
static int fact_set(const char *id,int32_t value){
    int i;
    for(i=0;i<nfacts;i++)if(!strcmp(facts[i].id,id)){facts[i].value=value;return 1;}
    if(nfacts>=FACTS)return 0;
    strcpy(facts[nfacts].id,id);facts[nfacts].value=value;nfacts++;
    return 1;
}
int (*aw_state_fact_get)(const char *id,int32_t *out);
int (*aw_state_fact_set)(const char *id,int32_t value);
aw_state_t aw_state;
int aw_magic_cast_range,aw_magic_readied;
static int magic_cleared;
void AW_MagicClear(aw_state_t *s){(void)s;magic_cleared++;}
/* the list's name hash (aw_ledger.c AW_LedgerNameHash: FNV-1a over the id folded to lower case, 0 becomes 1) */
uint32_t AW_LedgerNameHash(const char *id){
    uint32_t h=2166136261u;
    for(;id && *id;id++){unsigned char c=(unsigned char)*id;if(c>='A' && c<='Z')c=(unsigned char)(c+32);h=(h^c)*16777619u;}
    return h?h:1;
}
float AW_LedgerGameHours(void){return 0;}
void Q_strncpy(char *dest,char *src,int count){if(count>0){strncpy(dest,src,(size_t)count);}}
void Con_Printf(char *fmt,...){va_list ap;printf("console: ");va_start(ap,fmt);vprintf(fmt,ap);va_end(ap);}

/* ---- the actor table's spells in one build's row order ---- */
#define ROWS 4
static const char *rows[ROWS];
static int row_type[ROWS];
static void build(const char *a,const char *b,const char *c,const char *d){
    int i;rows[0]=a;rows[1]=b;rows[2]=c;rows[3]=d;
    for(i=0;i<ROWS;i++)row_type[i]=rows[i] && !strcmp(rows[i],"wombburn")?AW_SPELL_TYPE_POWER:AW_SPELL_TYPE_SPELL;
}
int AW_ActorSpellId(int spell,char *out,int capacity){
    if(!out || capacity<2)return 0;
    out[0]=0;
    if(spell<0 || spell>=ROWS || !rows[spell])return 0;
    strncpy(out,rows[spell],(size_t)capacity-1);out[capacity-1]=0;
    return 1;
}
int AW_ActorSpellInfo(int spell,int *type,char *name,int capacity,int *cost){
    if(spell<0 || spell>=ROWS || !rows[spell])return 0;
    if(type)*type=row_type[spell];
    if(cost)*cost=10;
    if(name && capacity>0){strncpy(name,rows[spell],(size_t)capacity-1);name[capacity-1]=0;}
    return 1;
}
int AW_ActorSpellEffects(int spell,aw_spell_effect_t *out,int max){
    if(spell<0 || spell>=ROWS || max<1)return 0;
    memset(out,0,sizeof(*out));out->effect=14;out->range=AW_RANGE_TARGET;out->skill=out->attribute=-1;
    out->magnitude_min=out->magnitude_max=5;
    return 1;
}
int AW_ActorSpellFlags(int spell){(void)spell;return 0;}
int AW_ActorMagicEffect(int index,aw_mgef_t *out){(void)index;memset(out,0,sizeof(*out));return 1;}
/* the player's own list: the rows he knows in this build */
static aw_actor_t player;
static int known_rows[ROWS],nknown;
aw_actor_t *AW_ActorPlayer(void){return &player;}
int AW_ActorSpells(const aw_actor_t *a,int *out,int max){
    int i;
    for(i=0;a==&player && i<nknown && i<max;i++)out[i]=known_rows[i];
    return i;
}
static void knows(int a,int b){nknown=0;if(a>=0)known_rows[nknown++]=a;if(b>=0)known_rows[nknown++]=b;}
/* the made spells, in their saved order */
static aw_made_spell_t made[2];
int AW_MadeSpellCount(void){return 2;}
const aw_made_spell_t *AW_MadeSpellAt(int i){return i>=0 && i<2?&made[i]:NULL;}
int AW_DialwinMadeSpellCost(const aw_spell_effect_t *e,int count){(void)e;(void)count;return 7;}

static int32_t fact(const char *id){int32_t v=0;return fact_get(id,&v)?v:0;}
static void selection(const char *what){
    int kind,index=AW_CastSelected(&kind);
    printf("%s: selected %s %d; castsel %ld castselid %s\n",what,index<0?"none":kind==1?"made":"row",index,
           (long)fact("amiwind:castsel"),
           fact("amiwind:castsel")==AW_CAST_KEEP_SPELL?(fact("amiwind:castselid")==(int32_t)AW_LedgerNameHash("mark")?"mark":
           fact("amiwind:castselid")==(int32_t)AW_LedgerNameHash("wombburn")?"wombburn":"other"):"-");
}
static void wipe(void){nfacts=0;}
int main(void){
    aw_cast_keep_t k,back;int32_t v[AW_CAST_KEEP_FACTS];int i;float f;
    aw_state_fact_get=fact_get;aw_state_fact_set=fact_set;
    strcpy(made[0].name,"first made");made[0].effects=1;made[0].effect[0].effect=14;
    strcpy(made[1].name,"second made");made[1].effects=1;made[1].effect[0].effect=14;
    /* one build: mark at row 1, the power at row 2 */
    build("fireball","mark","wombburn","frost");knows(1,2);
    AW_CastSelect(0,1);selection("select mark");
    AW_CastSelect(0,2);selection("select the power");
    AW_CastSelect(1,1);selection("select made 1");
    AW_CastSelect(0,-1);selection("select none");
    /* a save that holds mark selected, loaded by another build whose table has mark at row 3 */
    wipe();fact_set("amiwind:castsel",AW_CAST_KEEP_SPELL);fact_set("amiwind:castselid",(int32_t)AW_LedgerNameHash("mark"));
    build("frost","fireball","wombburn","mark");knows(3,0);
    AW_CastLoaded();selection("load mark, another build");
    /* the same save loaded by a character who no longer knows it: nothing selected, the facts say so */
    fact_set("amiwind:castsel",AW_CAST_KEEP_SPELL);fact_set("amiwind:castselid",(int32_t)AW_LedgerNameHash("mark"));
    knows(0,-1);AW_CastLoaded();selection("load mark, not known");
    /* a made spell by its place */
    wipe();fact_set("amiwind:castsel",AW_CAST_KEEP_MADE);fact_set("amiwind:castselid",1);
    AW_CastLoaded();selection("load made 1");
    /* an older save (no fact) after a selection of this session: nothing selected, as a new game */
    knows(3,0);AW_CastSelect(0,3);wipe();
    AW_CastLoaded();selection("load an older save");
    /* damaged facts read as none */
    wipe();fact_set("amiwind:castsel",7);fact_set("amiwind:castselid",5);
    AW_CastLoaded();selection("load damaged");
    /* a power used in the saved game stays used through the load and a later selection */
    wipe();fact_set("amiwind:power0",(int32_t)AW_LedgerNameHash("wombburn"));f=100.0f;memcpy(&v[0],&f,4);
    fact_set("amiwind:powerat0",v[0]);
    AW_CastLoaded();AW_CastSelect(0,0);
    printf("power kept through load: %s at %ld\n",fact("amiwind:power0")==(int32_t)AW_LedgerNameHash("wombburn")?"yes":"no",
           (long)fact("amiwind:powerat0"));
    /* ---- the pure rules ---- */
    memset(&k,0,sizeof(k));
    AW_CastKeepPowerUse(&k,AW_LedgerNameHash("wombburn"),100.0f);
    printf("power ready 123.9 %d 124 %d other %d\n",AW_CastKeepPowerReady(&k,AW_LedgerNameHash("wombburn"),123.9f),
           AW_CastKeepPowerReady(&k,AW_LedgerNameHash("wombburn"),124.0f),AW_CastKeepPowerReady(&k,AW_LedgerNameHash("mark"),101.0f));
    AW_CastKeepPowerUse(&k,AW_LedgerNameHash("wombburn"),130.0f);
    for(i=1;i<=AW_CAST_KEEP_POWERS;i++)AW_CastKeepPowerUse(&k,(uint32_t)(1000+i),(float)(200+i));
    printf("ninth power: wombburn %s, first other %s, last other %s\n",
           AW_CastKeepPowerReady(&k,AW_LedgerNameHash("wombburn"),140.0f)?"ready":"used",
           AW_CastKeepPowerReady(&k,1001u,210.0f)?"ready":"used",AW_CastKeepPowerReady(&k,1008u,210.0f)?"ready":"used");
    k.kind=AW_CAST_KEEP_SPELL;k.id=AW_LedgerNameHash("mark");
    AW_CastKeepPack(&k,v);
    i=AW_CastKeepUnpack(v,&back);   /* before the comparison (a call's arguments have no order) */
    printf("round trip %d same %d\n",i,!memcmp(&k,&back,sizeof(k)));
    for(i=0;i<AW_CAST_KEEP_FACTS;i++)v[i]=0;
    printf("older save %d\n",AW_CastKeepUnpack(v,&back));
    v[2]=5;v[4]=5;printf("one power twice %d kind %d\n",AW_CastKeepUnpack(v,&back),back.kind);
    for(i=0;i<AW_CAST_KEEP_FACTS;i++)v[i]=0;
    v[2]=5;f=-1.0f;memcpy(&v[3],&f,4);printf("negative hours %d\n",AW_CastKeepUnpack(v,&back));
    v[3]=0x7fc00000;printf("nan hours %d\n",AW_CastKeepUnpack(v,&back));
    for(i=0;i<AW_CAST_KEEP_FACTS;i++)v[i]=0;
    v[0]=AW_CAST_KEEP_SPELL;printf("spell without id %d\n",AW_CastKeepUnpack(v,&back));
    printf("names %s %s %s [%s]\n",AW_CastKeepFactName(0),AW_CastKeepFactName(2),AW_CastKeepFactName(AW_CAST_KEEP_FACTS-1),
           AW_CastKeepFactName(AW_CAST_KEEP_FACTS));
    /* ---- the breath left ---- */
    printf("breath 3.26 %ld full -1 %ld at hold %ld zero %ld\n",AW_BreathFactValue(3.26f,20),AW_BreathFactValue(-1,20),
           AW_BreathFactValue(20,20),AW_BreathFactValue(0,20));
    printf("back 34 %.1f 1 %.1f 0 %.1f -5 %.1f 1000 %.1f\n",AW_BreathFromFact(34,20),AW_BreathFromFact(1,20),
           AW_BreathFromFact(0,20),AW_BreathFromFact(-5,20),AW_BreathFromFact(1000,20));
    printf("magic cleared %d\n",magic_cleared>0);
    return 0;
}
