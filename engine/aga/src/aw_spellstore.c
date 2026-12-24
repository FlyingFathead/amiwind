/* SPDX-License-Identifier: GPL-2.0-or-later
 * The always-active spells of an actor's list: aw_spellstore.h. */
#include <stddef.h>
#include <string.h>
#include "aw_spellstore.h"
#include "aw_effects.h"

/* the game's Restore Health, Restore Magicka and Restore Fatigue (MGEF INDX; OWN-LIST-REGEN-NOT-ACTING-70) */
#define AW_EFFECT_RESTORE_HEALTH 75
#define AW_EFFECT_RESTORE_FATIGUE 77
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
#define INFO_REGEN 8          /* OWN-LIST-REGEN-NOT-ACTING-70: a Self Restore Health, Magicka or Fatigue (75-77) */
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
            if(e[i].effect>=AW_EFFECT_RESTORE_HEALTH && e[i].effect<=AW_EFFECT_RESTORE_FATIGUE)v|=INFO_REGEN;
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
        /* the spell left by another way, or its effects were cured (SPELL-EFFECTS-57) */
        if(!AW_ActorHasSpell(a,c->spell) || AW_ActorSpellSpent(a,c->spell)){corprus_drop(k--);continue;}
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
static int regen_find(uint32_t owner);static void regen_drop(int k);static int nregen;   /* the regenerations, below */
void AW_SpellStoreForget(uint32_t owner){
    int k;
    for(k=ncorprus-1;k>=0;k--)if(corprus[k].owner==owner)corprus_drop(k);
    regen_drop(regen_find(owner));   /* OWN-LIST-REGEN-NOT-ACTING-70: and its regenerations */
}
void AW_SpellStoreReset(void){ncorprus=0;nregen=0;memo_free();}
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

/* --- the own lists' regenerations (aw_spellstore.h, OWN-LIST-REGEN-NOT-ACTING-70) --- */
typedef struct {uint32_t owner;float rate[3];} regen_t;
static regen_t regen[AW_SPELLSTORE_REGEN];
static int nregen;
static unsigned long regen_refused,regen_rebuilt;
/* SPELL's Self Restore Health, Magicka and Fatigue (the middle of each range) added to RATE, times SIGN */
static void regen_of_spell(int spell,float rate[3],float sign){
    aw_spell_effect_t e[AW_MADE_EFFECTS];int n=AW_ActorSpellEffects(spell,e,AW_MADE_EFFECTS),i;
    for(i=0;i<n;i++)
        if(e[i].range==0 && e[i].effect>=AW_EFFECT_RESTORE_HEALTH && e[i].effect<=AW_EFFECT_RESTORE_FATIGUE)
            rate[e[i].effect-AW_EFFECT_RESTORE_HEALTH]+=sign*middle(&e[i]);
}
static int regen_find(uint32_t owner){int k;for(k=0;k<nregen;k++)if(regen[k].owner==owner)return k;return -1;}
static void regen_drop(int k){if(k>=0 && k<nregen)regen[k]=regen[--nregen];}
/* OWNER's rates become RATE (none above 0: its entry goes); 1 when kept */
static int regen_keep(uint32_t owner,const float rate[3]){
    int k=regen_find(owner),d,any=0;
    for(d=0;d<3;d++)if(rate[d]>.0001f)any=1;
    if(!any){regen_drop(k);return 0;}
    if(k<0){
        if(nregen>=AW_SPELLSTORE_REGEN){regen_refused++;return 0;}
        k=nregen++;regen[k].owner=owner;
    }
    for(d=0;d<3;d++)regen[k].rate[d]=rate[d]>.0001f?rate[d]:0;
    return 1;
}
/* SPELL of A's own list with a regeneration came back to the list (SIGN +1) or left it (-1) */
static void regen_change(aw_actor_t *a,int spell,float sign){
    float rate[3]={0,0,0};int k=regen_find(a->reference),d;
    if(k>=0)for(d=0;d<3;d++)rate[d]=regen[k].rate[d];
    regen_of_spell(spell,rate,sign);
    (void)regen_keep(a->reference,rate);
}
/* A's regenerations from the always-active spells of its own list ROWS (N of them; HELD: only those A still holds,
 * after a load; at the spawn the list is the record's own); 1 when A keeps rates */
static int regen_of_list(aw_actor_t *a,const int *rows,int n,int held){
    float rate[3]={0,0,0};int i,j;
    for(i=0;i<n;i++){
        int info=info_of(rows[i]);
        if(!AW_SpellStoreType(info_type(info)) || !(info&INFO_REGEN))continue;
        for(j=0;j<i && rows[j]!=rows[i];j++){}
        if(j<i || (held && !AW_ActorHasSpell(a,rows[i])))continue;   /* a list holds a spell once */
        regen_of_spell(rows[i],rate,1);
    }
    return regen_keep(a->reference,rate);
}
int AW_SpellStoreRegenRate(uint32_t owner,float rate[3]){
    int k=regen_find(owner),d;
    if(k<0)return 0;
    if(rate)for(d=0;d<3;d++)rate[d]=regen[k].rate[d];
    return 1;
}
/* OpenMW 0.53 spelleffects.cpp 1359-1371 and 751-759: each a second, up to the maximum, while A lives */
int AW_SpellStoreRegenTick(aw_actor_t *a,float seconds){
    int k,d,moved=0;
    if(!a || !(seconds>0) || (a->flags&AWL_DEAD) || (k=regen_find(a->reference))<0)return 0;
    for(d=0;d<3;d++){
        float *cur=&a->dyn_cur[d],top=a->dyn_base[d];
        if(regen[k].rate[d]>0 && *cur<top){*cur+=regen[k].rate[d]*seconds;if(*cur>top)*cur=top;moved=1;}
    }
    return moved;
}
int AW_SpellStoreRegenOwners(uint32_t *out,int max){
    int k,n=0;
    for(k=0;k<nregen && n<max;k++)out[n++]=regen[k].owner;
    return n;
}
int AW_SpellStoreRegenCount(void){return nregen;}
void AW_SpellStoreRegenCounts(unsigned long out[3]){out[0]=(unsigned long)nregen;out[1]=regen_refused;out[2]=regen_rebuilt;}
/* a load: the records of the save were not made from their bases, so their own lists are read again (one read of the
 * list per living record that carries the mark; at the load, never in play) */
int AW_SpellStoreRegenRebuild(void){
    static int rows[128];int i,n=AW_ActorRecordSlots(),count;
    nregen=0;regen_rebuilt=0;
    for(i=0;i<n;i++){
        aw_actor_t *a=AW_ActorRecordAt(i);
        if(!a || a->reference==AW_ACTOR_PLAYER_REF || !(a->flags&AWL_BASE_SPELLS) || (a->flags&AWL_DEAD))continue;
        if((count=AW_ActorBaseSpells(a,rows,128))>0 && regen_of_list(a,rows,count,1))regen_rebuilt++;
    }
    return (int)regen_rebuilt;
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
    /* OWN-LIST-REGEN-NOT-ACTING-70: and its regeneration acts again */
    if((a->flags&AWL_BASE_SPELLS) && (info&INFO_REGEN) && AW_ActorHasSpell(a,spell) && AW_ActorBaseSpell(a,spell))
        regen_change(a,spell,1);
    return 1;
}
int AW_SpellStoreRemove(aw_actor_t *a,int spell){
    int info;
    if(!a || spell<0)return 0;
    if(AW_ActorSpellSpent(a,spell)){
        /* SPELL-EFFECTS-57: a Cure Corprus Disease took its effects already (OpenMW: its active spell has none left) */
    }else if(AW_ActorSpellApplied(a,spell)){
        info=info_of(spell);undo(a,spell,info,ACT_ONCE|ACT_EACH);AW_ActorSpellMark(a,spell,0);undone_count++;
    }else if((a->flags&AWL_BASE_SPELLS) && AW_ActorHasSpell(a,spell) && AW_ActorBaseSpell(a,spell)){
        /* ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70: a spell of the base list that acts on this record since its spawn */
        info=info_of(spell);
        if(AW_SpellStoreType(info_type(info)) && (info&(INFO_ONCE|INFO_CORPRUS))){undo(a,spell,info,ACT_ONCE);undone_count++;}
        /* OWN-LIST-REGEN-NOT-ACTING-70: its regeneration stops */
        if(AW_SpellStoreType(info_type(info)) && (info&INFO_REGEN))regen_change(a,spell,-1);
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
/* SPELL-EFFECTS-57 (aw_spellstore.h): the Corprus effect purged from every always-active spell of the list that holds
 * it and still acts; the spell kept in the list, spent */
static unsigned long corprus_cured;
int AW_SpellStoreCureCorprus(aw_actor_t *a){
    static int held[128];int n,i,cured=0;
    if(!a)return 0;
    n=AW_ActorSpells(a,held,128);
    for(i=0;i<n;i++){
        int info=info_of(held[i]);
        if(!(info&INFO_CORPRUS) || AW_ActorSpellSpent(a,held[i]))continue;   /* info_of: of an always-active type */
        if(AW_ActorSpellApplied(a,held[i]))undo(a,held[i],info,ACT_ONCE|ACT_EACH);
        else if((a->flags&AWL_BASE_SPELLS) && AW_ActorBaseSpell(a,held[i]))undo(a,held[i],info,ACT_ONCE);   /* since its spawn */
        else corprus_drop(corprus_find(a->reference,held[i]));   /* nothing of it acts: only its worsening ends */
        if(AW_ActorSpellSpend(a,held[i])){cured++;corprus_cured++;}
    }
    return cured;
}
unsigned long AW_SpellStoreCorprusCured(void){return corprus_cured;}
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
    /* OWN-LIST-REGEN-NOT-ACTING-70: its regenerations, kept by its reference (a record made again without them: none) */
    (void)regen_of_list(a,rows,count,0);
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
