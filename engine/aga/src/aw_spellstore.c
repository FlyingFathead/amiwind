/* SPDX-License-Identifier: GPL-2.0-or-later
 * The always-active spells of an actor's list: aw_spellstore.h. */
#include <stddef.h>
#include <string.h>
#include "aw_spellstore.h"
#include "aw_effects.h"

static unsigned long applied_count,undone_count,refused_count,spawned_records,spawned_spells;
static unsigned long worsened_count,corprus_refused;

int AW_SpellStoreType(int type){return type>=1 && type<=4;}
static int type_of(int spell){int type=-1;AW_ActorSpellInfo(spell,&type,NULL,0,NULL);return type;}
static float middle(const aw_spell_effect_t *e){return .5f*((float)e->magnitude_min+(float)e->magnitude_max);}
static int arg_of(const aw_spell_effect_t *e){return e->attribute>=0?e->attribute:e->skill>=0?e->skill:AW_EFFECT_NO_ARG;}

/* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: what a spell row does, kept once read (INFO_SLOTS answers by row, 2 KiB, static:
 * no allocation; the table's rows and the pool's epoch key them, so a load or another table reads again; two rows of
 * one slot read again in turn): its ASPT type in bits 4..6 (7 none), INFO_ONCE a Self effect that acts once on a stat,
 * INFO_CORPRUS the Corprus effect. A list's spells are seldom of the always-active types, so a record made at an area's
 * load reads only the rows not kept. */
#define INFO_KNOWN 1
#define INFO_ONCE 2
#define INFO_CORPRUS 4
#define INFO_SLOTS 512
static struct {uint16_t spell;unsigned char info,pad;} memo[INFO_SLOTS];
static int memo_rows=-1;static unsigned long memo_epoch;
static void memo_free(void){memset(memo,0,sizeof(memo));memo_rows=-1;}
static int info_of(int spell){
    int rows=AW_ActorSpellCount(),type,v,n,i,slot;unsigned long epoch=AW_ActorStateEpoch();aw_spell_effect_t e[AW_MADE_EFFECTS];
    if(spell<0 || spell>=rows)return 0;
    if(memo_rows!=rows || memo_epoch!=epoch){memo_free();memo_rows=rows;memo_epoch=epoch;}
    slot=spell%INFO_SLOTS;
    if((memo[slot].info&INFO_KNOWN) && memo[slot].spell==(uint16_t)spell)return memo[slot].info;
    type=type_of(spell);v=INFO_KNOWN|((type>=0 && type<7?type:7)<<4);
    if(AW_SpellStoreType(type)){
        n=AW_ActorSpellEffects(spell,e,AW_MADE_EFFECTS);
        for(i=0;i<n;i++){
            int group,kind;
            if(e[i].range!=0 || e[i].effect<0)continue;              /* addEffects: range Self only */
            if(e[i].effect==AW_EFFECT_CORPRUS)v|=INFO_CORPRUS;
            if(AW_EffectPerSecond(e[i].effect))continue;
            kind=AW_EffectKind(e[i].effect,&group);
            if(kind>=0 && AW_EffectStat(group,arg_of(&e[i]))>=0)v|=INFO_ONCE;
        }
    }
    memo[slot].spell=(uint16_t)spell;memo[slot].info=(unsigned char)v;
    return v;
}
static int info_type(int v){int t=(v>>4)&7;return t==7?-1:t;}

/* What of SPELL (of TYPE) acts on A: ACT_ONCE its effects that act once, on the record; ACT_EACH those that act each
 * second, as the pool's entries; ACT_HARMFUL with ACT_ONCE only the harmful ones (Corprus' removal). SIGN +1 they act,
 * -1 undone (ACT_EACH: the entries go). How many acted. */
#define ACT_ONCE 1
#define ACT_EACH 2
#define ACT_HARMFUL 4
static int act_spell(aw_actor_t *a,int spell,int type,int sign,int what){
    aw_spell_effect_t e[AW_MADE_EFFECTS];int n=AW_ActorSpellEffects(spell,e,AW_MADE_EFFECTS),i,k=0,ability=type==1,r;
    for(i=0;i<n;i++){
        if(e[i].range!=0 || e[i].effect<0)continue;              /* addEffects: range Self only */
        if(AW_EffectPerSecond(e[i].effect)){
            /* a vampire's Sun Damage too since ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: it lands by the sun's share */
            if(!(what&ACT_EACH) || sign<0)continue;
            if((r=AW_EffectsLandStore(a,e[i].effect,arg_of(&e[i]),middle(&e[i]),spell,ability))>0)k++;
            else if(r<0)refused_count++;
            continue;
        }
        if(!(what&ACT_ONCE) || ((what&ACT_HARMFUL) && !AW_EffectHarmful(e[i].effect)))continue;
        if(AW_EffectsStoreAct(a,e[i].effect,arg_of(&e[i]),middle(&e[i]),ability,sign))k++;
    }
    if(sign<0 && (what&ACT_EACH))AW_EffectsRemoveStore(a,spell);
    return k;
}

/* --- Corprus (aw_spellstore.h) --- */
typedef struct {uint32_t owner;uint16_t spell;int16_t worsenings;long next;} corprus_t;
static corprus_t corprus[AW_SPELLSTORE_CORPRUS];
static int ncorprus;
long (*aw_spellstore_clock)(void);
static long clock_now(void){return aw_spellstore_clock?aw_spellstore_clock():0L;}
static int corprus_find(uint32_t owner,int spell){
    int k;
    for(k=0;k<ncorprus;k++)if(corprus[k].owner==owner && corprus[k].spell==(uint16_t)spell)return k;
    return -1;
}
static void corprus_drop(int k){if(k>=0 && k<ncorprus)corprus[k]=corprus[--ncorprus];}
/* the first landing (spelleffects.cpp 1380-1384, activespells.cpp 186-192): no worsening yet, the next one day on; a
 * Corprus kept already (a record made again after it gave its place) stays as it is */
static void corprus_start(uint32_t owner,int spell){
    if(corprus_find(owner,spell)>=0)return;
    if(ncorprus>=AW_SPELLSTORE_CORPRUS){corprus_refused++;return;}
    corprus[ncorprus].owner=owner;corprus[ncorprus].spell=(uint16_t)spell;corprus[ncorprus].worsenings=0;
    corprus[ncorprus].next=clock_now()+AW_CORPRUS_PERIOD_MINUTES;ncorprus++;
}
/* the removal (spelleffects.cpp 1208-1228): the harmful effects that act once are undone once more for each
 * worsening, before the spell's own removal undoes every effect once */
static void corprus_end(aw_actor_t *a,int spell,int type){
    int k=corprus_find(a->reference,spell),i;
    if(k<0)return;
    for(i=0;i<corprus[k].worsenings;i++)act_spell(a,spell,type,-1,ACT_ONCE|ACT_HARMFUL);
    corprus_drop(k);
}
int AW_SpellStoreCorprusTick(aw_actor_t *a,long now){
    int k,n=0;
    if(!a)return 0;
    for(k=0;k<ncorprus;k++){
        corprus_t *c=&corprus[k];
        if(c->owner!=a->reference || now<c->next)continue;
        if(!AW_ActorHasSpell(a,c->spell)){corprus_drop(k--);continue;}   /* the spell left by another way */
        /* spelleffects.cpp 1240-1252: worsen, the effects that act once act again (activespells.cpp shouldWorsen:
         * one a call while one is due, so a long wait is caught up one a frame) */
        if(c->worsenings<32767)c->worsenings++;
        c->next+=AW_CORPRUS_PERIOD_MINUTES;
        act_spell(a,c->spell,info_type(info_of(c->spell)),1,ACT_ONCE);
        AW_ActorMarkChanged(a);n++;worsened_count++;
    }
    return n;
}
int AW_SpellStoreCorprusOwners(uint32_t *out,int max){
    int k,j,n=0;
    for(k=0;k<ncorprus;k++){
        for(j=0;j<n && out[j]!=corprus[k].owner;j++){}
        if(j==n && n<max)out[n++]=corprus[k].owner;
    }
    return n;
}
int AW_SpellStoreCorprusCount(void){return ncorprus;}
int AW_SpellStoreCorprusOf(uint32_t owner,int spell,long *next){
    int k=corprus_find(owner,spell);
    if(k<0)return -1;
    if(next)*next=corprus[k].next;
    return corprus[k].worsenings;
}
void AW_SpellStoreCorprusCounts(unsigned long out[2]){out[0]=worsened_count;out[1]=corprus_refused;}
void AW_SpellStoreForget(uint32_t owner){int k;for(k=ncorprus-1;k>=0;k--)if(corprus[k].owner==owner)corprus_drop(k);}
void AW_SpellStoreReset(void){ncorprus=0;memo_free();}
int AW_SpellStoreCorprusExport(unsigned char *out,int capacity){
    int k,need=8+12*ncorprus;unsigned char *p;
    if(!ncorprus)return 0;
    if(!out || need>capacity)return -1;
    memcpy(out,"AWCO",4);out[4]=1;out[5]=0;out[6]=(unsigned char)(ncorprus>>8);out[7]=(unsigned char)ncorprus;
    for(k=0,p=out+8;k<ncorprus;k++,p+=12){
        uint32_t o=corprus[k].owner;unsigned long next=(unsigned long)corprus[k].next;uint16_t w=(uint16_t)corprus[k].worsenings;
        p[0]=(unsigned char)(o>>24);p[1]=(unsigned char)(o>>16);p[2]=(unsigned char)(o>>8);p[3]=(unsigned char)o;
        p[4]=(unsigned char)(corprus[k].spell>>8);p[5]=(unsigned char)corprus[k].spell;
        p[6]=(unsigned char)(w>>8);p[7]=(unsigned char)w;
        p[8]=(unsigned char)(next>>24);p[9]=(unsigned char)(next>>16);p[10]=(unsigned char)(next>>8);p[11]=(unsigned char)next;
    }
    return need;
}
int AW_SpellStoreCorprusBytes(const unsigned char *data,unsigned long available){
    unsigned long n;
    if(!data || available<8 || memcmp(data,"AWCO",4) || data[4]!=1)return -1;
    n=8+12UL*(((unsigned long)data[6]<<8)|data[7]);
    return n>available?-1:(int)n;
}
int AW_SpellStoreCorprusImport(const unsigned char *data,int bytes){
    int n,k,rows=AW_ActorSpellCount();
    ncorprus=0;
    if(bytes<8 || AW_SpellStoreCorprusBytes(data,(unsigned long)bytes)!=bytes)return 0;
    n=(data[6]<<8)|data[7];
    if(n>AW_SPELLSTORE_CORPRUS)return 0;
    for(k=0;k<n;k++){   /* every entry checked first: a bad one keeps none */
        const unsigned char *p=data+8+12*k;int spell=(p[4]<<8)|p[5],w=(int16_t)((p[6]<<8)|p[7]);
        if((rows>0 && spell>=rows) || w<0)return 0;
    }
    for(k=0;k<n;k++){
        const unsigned char *p=data+8+12*k;
        corprus[k].owner=((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
        corprus[k].spell=(uint16_t)((p[4]<<8)|p[5]);corprus[k].worsenings=(int16_t)((p[6]<<8)|p[7]);
        corprus[k].next=(long)(int32_t)(((uint32_t)p[8]<<24)|((uint32_t)p[9]<<16)|((uint32_t)p[10]<<8)|p[11]);
    }
    ncorprus=n;
    return 1;
}

/* --- the lists --- */
static void apply(aw_actor_t *a,int spell,int info,int what){
    act_spell(a,spell,info_type(info),1,what);
    if(info&INFO_CORPRUS)corprus_start(a->reference,spell);
}
static void undo(aw_actor_t *a,int spell,int info,int what){
    if(info&INFO_CORPRUS)corprus_end(a,spell,info_type(info));
    act_spell(a,spell,info_type(info),-1,what);
}
int AW_SpellStoreAdd(aw_actor_t *a,int spell){
    int info;
    if(!a || spell<0)return 0;
    if(AW_ActorHasSpell(a,spell))return 1;                       /* in the list already: nothing more (Spells::add) */
    if(!AW_ActorAddSpell(a,spell))return 0;
    info=info_of(spell);
    if(!AW_SpellStoreType(info_type(info)))return 1;
    if(AW_ActorSpellMark(a,spell,1)){apply(a,spell,info,ACT_ONCE|ACT_EACH);applied_count++;return 1;}
    /* a spell of the base list back in it has no change of its own: it acts again on a record whose base list acts
     * on it (ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: AWL_BASE_SPELLS, its effects that act once as at the spawn) */
    if((a->flags&AWL_BASE_SPELLS) && (info&(INFO_ONCE|INFO_CORPRUS)) && AW_ActorHasSpell(a,spell)){
        apply(a,spell,info,ACT_ONCE);applied_count++;
    }
    return 1;
}
int AW_SpellStoreRemove(aw_actor_t *a,int spell){
    int info;
    if(!a || spell<0)return 0;
    if(AW_ActorSpellApplied(a,spell)){
        info=info_of(spell);undo(a,spell,info,ACT_ONCE|ACT_EACH);AW_ActorSpellMark(a,spell,0);undone_count++;
    }else if((a->flags&AWL_BASE_SPELLS) && AW_ActorHasSpell(a,spell) && AW_ActorBaseSpell(a,spell)){
        /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: a spell of the base list that acts on this record since its spawn */
        info=info_of(spell);
        if(AW_SpellStoreType(info_type(info)) && (info&(INFO_ONCE|INFO_CORPRUS))){undo(a,spell,info,ACT_ONCE);undone_count++;}
    }
    return AW_ActorRemoveSpell(a,spell);
}
int AW_SpellStoreRemoveType(aw_actor_t *a,int type){
    static int held[128];int n,i,removed=0;
    if(!a)return 0;
    n=AW_ActorSpells(a,held,128);
    for(i=0;i<n;i++){
        int info=info_of(held[i]);
        if(info_type(info)!=type)continue;
        if(type==2 && (info&INFO_CORPRUS))continue;   /* OpenMW spells.cpp 175 purgeBlightDisease: Corprus stays */
        if(AW_SpellStoreRemove(a,held[i]))removed++;
    }
    return removed;
}
int AW_SpellStoreActive(const aw_actor_t *a,int spell){
    return a && spell>=0 && AW_ActorHasSpell(a,spell) && AW_SpellStoreType(type_of(spell));
}
void AW_SpellStoreCounts(unsigned long out[3]){out[0]=applied_count;out[1]=undone_count;out[2]=refused_count;}

/* --- the game data's own lists (aw_spellstore.h) --- */
void AW_SpellStoreSpawn(aw_actor_t *a,const uint16_t *spells,int n){
    static int rows[128];int i,j,count=0;
    if(!a || a->reference==AW_ACTOR_PLAYER_REF)return;
    if(!spells)count=AW_ActorBaseSpells(a,rows,128);
    else for(i=0;i<n && count<128;i++)if(spells[i]!=0xFFFF)rows[count++]=spells[i];
    a->flags|=AWL_BASE_SPELLS;spawned_records++;
    for(i=0;i<count;i++){
        int info=info_of(rows[i]);
        if(!AW_SpellStoreType(info_type(info)) || !(info&(INFO_ONCE|INFO_CORPRUS)))continue;
        for(j=0;j<i && rows[j]!=rows[i];j++){}
        if(j<i)continue;                                          /* a list holds a spell once (Spells is a set) */
        apply(a,rows[i],info,ACT_ONCE);spawned_spells++;
    }
}
void AW_SpellStoreSpawnCounts(unsigned long out[2]){out[0]=spawned_records;out[1]=spawned_spells;}

/* --- Sun Damage (aw_spellstore.h) --- */
float AW_SpellStoreSunRisen(float hour){
    const float night_end=AW_SUN_RISE_HOUR,day_start=AW_SUN_RISE_HOUR+AW_SUN_RISE_HOURS,day_end=AW_SUN_SET_HOUR,
                night_start=AW_SUN_SET_HOUR+AW_SUN_SET_HOURS;
    if(!(hour>night_end) || !(hour<night_start))return 0.0f;     /* night, or not a number */
    if(hour<=day_start)return (hour-night_end)/AW_SUN_RISE_HOURS;
    if(hour>day_end)return 1.0f-(hour-day_end)/AW_SUN_SET_HOURS;
    return 1.0f;
}
float AW_SpellStoreSunShare(float hour,float visibility,float blocked){
    float risen=AW_SpellStoreSunRisen(hour),seen=visibility*risen,under=blocked*risen,s=seen>under?seen:under;
    return s>0?(s<1?s:1.0f):0.0f;
}
