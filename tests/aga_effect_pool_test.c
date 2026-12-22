/* SPDX-License-Identifier: GPL-2.0-or-later
 * MAGIC-ACTIVE-EFFECTS-CAP-32-75: the pool of active effects (engine/aga/src/aw_effects.c) holds 64 on the player and 32
 * on all the others together. Natively, on the real file:
 * - the last fight's 38 effects at once, all of them active, and a hostile one on top;
 * - a full pool: what is refused, that the others keep their 32 places, worn items taken off and put on, ends;
 * - the saved game: 96 entries out and in again, one more than that refused, one more than a share holds refused, a save
 *   made with 32 on the player;
 * - built with POOL_INSIDE (the file included here): 40,000 random steps, after each of which every answer is the one a
 *   look at all 96 entries gives; at aw_fx_bound 1, at 0, and with the switch thrown in between: the same steps end in
 *   the same effects and the same actors;
 * - the end of the passes: with one effect on they look at one entry, with none at none. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#ifdef POOL_INSIDE
#include "aw_effects.c"
#else
#include "aw_effects.h"
#endif
#define YOU AW_ACTOR_PLAYER_REF
#define NONE AW_EFFECT_NO_ARG
#define WORN(slot) (AW_EFFECT_SOURCE_CONSTANT+(slot))
#define POTION AW_EFFECT_SOURCE_ITEM

static aw_actor_t you,foes[40];
#ifdef AW_ACTOR_SKILL_PARTS
static aw_actor_skills_t your_skills;
#endif
static void fresh(void){
    int i;
    memset(&you,0,sizeof(you));you.reference=YOU;
#ifdef AW_ACTOR_SKILL_PARTS
    AW_ActorAttachSkills(&you,&your_skills);
#endif
    for(i=0;i<3;i++){you.dyn_base[i]=1000;you.dyn_cur[i]=400;}
    for(i=0;i<8;i++)you.attr_base[i]=50;
    for(i=0;i<40;i++){
        memset(&foes[i],0,sizeof(foes[i]));foes[i].reference=0x100u+i;foes[i].kind=1;
        foes[i].dyn_base[0]=foes[i].dyn_cur[0]=1000;
    }
    AW_EffectsReset();
}

/* Wraithguard 8, Sunder 5, Moon-and-Star 2, two Sujamma 4, the Amulet of Heartheal 4, fifteen healing potions 15 */
static void last_fight(void){
    int i,landed=0;unsigned long refused_before=AW_EffectsRefused();
    fresh();
    for(i=0;i<8;i++)landed+=AW_EffectsLand(&you,90+i,NONE,10,AW_EFFECT_CONSTANT,WORN(5));
    for(i=0;i<5;i++)landed+=AW_EffectsLand(&you,79,i,20,AW_EFFECT_CONSTANT,WORN(16));
    for(i=0;i<2;i++)landed+=AW_EffectsLand(&you,79,6,5,AW_EFFECT_CONSTANT,WORN(12));
    for(i=0;i<2;i++){landed+=AW_EffectsLand(&you,79,0,50,60,POTION);landed+=AW_EffectsLand(&you,17,1,10,60,POTION);}
    for(i=0;i<4;i++)landed+=AW_EffectsLand(&you,75,NONE,5,30,POTION);
    for(i=0;i<15;i++)landed+=AW_EffectsLand(&you,75,NONE,2,10,POTION);
    assert(landed==38);
    assert(AW_EffectsCountOn(YOU)==38);
    assert(you.attr_mod[0]==20+100);
    /* a hostile effect that lasts is not kept off by the player's own: Poison 10 a second for 5 seconds */
    assert(AW_EffectsLand(&you,AW_EFFECT_POISON,NONE,10,5,7)==1);
    assert(AW_EffectsRefused()==refused_before);
    assert(AW_EffectsTick(&you,1));
    assert(you.dyn_cur[0]==400+4*5+15*2-10);
}

static int worn_five(int slot){
    int i,n=0;
    for(i=0;i<5;i++)n+=AW_EffectsLand(&you,79,i,3,AW_EFFECT_CONSTANT,WORN(slot));
    return n;
}
static void full_pool(void){
    int i,k,n;unsigned long before;uint32_t owners[AW_EFFECTS_MAX];aw_effect_info_t list[AW_EFFECTS_PLAYER+4];
    fresh();
    assert(AW_EFFECTS_PLAYER==64 && AW_EFFECTS_MAX==96);
    for(k=0;k<4;k++)assert(worn_five(k)==5);                                         /* 20 worn */
    for(i=0;i<43;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,10,3)==1);   /* 43 of ten seconds */
    assert(AW_EffectsLand(&you,75,NONE,1,1000,4)==1);                                /* and one long one */
    assert(AW_EffectsCountOn(YOU)==64 && you.attr_mod[0]==12);
    /* every way in is refused and counted once: a cast, a worn item, a script's modifier, an always-active spell */
    before=AW_EffectsRefused();
    assert(!AW_EffectsLand(&you,AW_EFFECT_POISON,NONE,10,5,7));
    assert(!AW_EffectsLand(&you,79,0,3,AW_EFFECT_CONSTANT,WORN(9)) && you.attr_mod[0]==12);
    assert(!AW_EffectsBaseModify(YOU,90,5));
    assert(AW_EffectsLandStore(&you,75,NONE,1,12,1)==-1);
    assert(AW_EffectsRefused()==before+4);
    assert(AW_EffectsLand(&you,75,NONE,100,0,POTION)==1 && you.dyn_cur[0]==500);     /* at once: needs no place */
    assert(AW_EffectsList(YOU,list,AW_EFFECTS_PLAYER+4)==64);
    /* the others' 32 places are theirs whatever the player holds */
    for(i=0;i<32;i++)assert(AW_EffectsLand(&foes[i],AW_EFFECT_FIRE_DAMAGE,NONE,1,1000,5)==1);
    assert(!AW_EffectsLand(&foes[32],AW_EFFECT_FIRE_DAMAGE,NONE,1,1000,5) && AW_EffectsRefused()==before+5);
    assert(AW_EffectsCount()==96 && (n=AW_EffectsOwners(owners,AW_EFFECTS_MAX))==32);
    for(i=0;i<n;i++)assert(owners[i]==0x100u+i);
    /* a worn item taken off gives its five places back and its attributes, another one takes them */
    assert(AW_EffectsRemoveSource(&you,WORN(2))==5 && you.attr_mod[0]==9 && AW_EffectsCountOn(YOU)==59);
    assert(worn_five(9)==5 && you.attr_mod[0]==12 && AW_EffectsCount()==96);
    /* the ends: the 43 go at ten seconds, the worn ones, the long one and the others' stay */
    for(i=0;i<9;i++)AW_EffectsTick(&you,1);
    assert(AW_EffectsCountOn(YOU)==64);
    AW_EffectsTick(&you,1);
    assert(AW_EffectsCountOn(YOU)==21 && AW_EffectsCount()==53 && AW_EffectsMagnitude(YOU,AW_EFFECT_SHIELD,NONE)==0);
    for(i=0;i<32;i++)AW_EffectsTick(&foes[i],1);
    assert(foes[0].dyn_cur[0]==999 && foes[31].dyn_cur[0]==999);
    for(i=0;i<43;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,10,3)==1);
    assert(!AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,10,3));
}

static unsigned char block[6+21*(96+1)],again[sizeof(block)];
static int fill(void){   /* 64 and 32, every entry another magnitude */
    int i;
    for(i=0;i<64;i++)if(!AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,(float)(i+1),(float)(100+i),i))return 0;
    for(i=0;i<32;i++)if(!AW_EffectsLand(&foes[i],AW_EFFECT_FIRE_DAMAGE,NONE,(float)(i+1),(float)(200+i),i))return 0;
    return 1;
}
static void saves(void){
    int i,n;aw_effect_info_t e;
    fresh();
    assert(fill());
    n=AW_EffectsExport(block,sizeof(block));
    assert(n==6+16*96 && block[4]==2 && block[5]==96);
    assert(AW_EffectsExport(again,n-1)==-1 && AW_EffectsExport(again,n)==n);
    assert(AW_EffectsBlockBytes(block,(unsigned long)n)==n);
    assert(AW_EffectsImport(block,n)==1 && AW_EffectsCount()==96 && AW_EffectsCountOn(YOU)==64);
    for(i=0;i<96;i++){
        assert(AW_EffectsAt(i,&e));
        assert(e.magnitude==(float)(i<64?i+1:i-63) && e.left==(float)(i<64?100+i:200+i-64));
        assert(e.owner==(i<64?YOU:0x100u+(uint32_t)i-64));
    }
    assert(!AW_EffectsAt(96,&e));
    assert(AW_EffectsExport(again,sizeof(again))==n && !memcmp(block,again,(size_t)n));
    /* with an Absorb's caster among them every entry takes 21 bytes */
    fresh();
    assert(AW_EffectsLandBy(&foes[0],86,NONE,1,50,3,YOU)==1);
    for(i=0;i<64;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,50,3));
    for(i=0;i<31;i++)assert(AW_EffectsLand(&foes[1],AW_EFFECT_SHIELD,NONE,1,50,3));
    n=AW_EffectsExport(block,sizeof(block));
    assert(n==6+21*96 && block[4]==4 && AW_EffectsImport(block,n)==1 && AW_EffectsCount()==96);
    /* one more than the pool holds: refused whole, nothing active */
    memcpy(block+n,block+6,21);block[5]=97;
    assert(!AW_EffectsImport(block,n+21) && AW_EffectsCount()==0);
    /* 96 in all, but more on one side than its share: refused too (a list of the player's effects holds 64) */
    fresh();
    assert(fill());
    n=AW_EffectsExport(block,sizeof(block));
    memcpy(again,block,(size_t)n);memcpy(again+6+16*64,block+6,4);                /* 65 on the player, 31 on the others */
    assert(!AW_EffectsImport(again,n) && AW_EffectsCount()==0);
    memcpy(again,block,(size_t)n);memcpy(again+6,block+6+16*64,4);                /* 63 and 33 */
    assert(!AW_EffectsImport(again,n) && AW_EffectsCount()==0);
    memcpy(again,block,(size_t)n);memcpy(again+6,block+6+16*64,4);memcpy(again+6+16*64,block+6,4);   /* 64 and 32 */
    assert(AW_EffectsImport(again,n)==1 && AW_EffectsCountOn(YOU)==64);
    /* a save made when the player held at most 32 of 64: it loads, and he has the other 32 places */
    fresh();
    for(i=0;i<32;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,50,3));
    for(i=0;i<32;i++)assert(AW_EffectsLand(&foes[i],AW_EFFECT_SHIELD,NONE,1,50,3));
    n=AW_EffectsExport(block,sizeof(block));
    assert(n==6+16*64 && AW_EffectsImport(block,n)==1 && AW_EffectsCount()==64);
    for(i=0;i<32;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,50,3));
    assert(!AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,50,3) && AW_EffectsCount()==96);
}

#ifdef POOL_INSIDE
static unsigned long seed=75;
static int pick(int n){seed=seed*1103515245UL+12345UL;return (int)((seed>>8&0xFFFFFFUL)%(unsigned long)n);}
static int even(void){return pick(100);}
static int plain(int source){return source<20;}
static aw_actor_t *whose(void){int k=pick(8);return k<4?&you:&foes[k];}
static void same_as_a_look_at_all(void){
    int i,n=0,mine=0,shields=0,at=0,last=0;float magnitude=0;aw_effect_info_t one,same;
    assert(fx_end>=0 && fx_end<=AW_EFFECTS_MAX && (bounded || fx_end==AW_EFFECTS_MAX));
    for(i=0;i<AW_EFFECTS_MAX;i++)if(fx[i].used){
        assert(i<fx_end);   /* nothing in use past the end of the passes */
        last=i+1;
        memset(&one,0,sizeof(one));memset(&same,0,sizeof(same));
        assert(AW_EffectsNext(&at,&one) && at==i+1 && AW_EffectsAt(n,&same) && !memcmp(&one,&same,sizeof(one)));
        assert(one.owner==fx[i].owner && one.effect==fx[i].effect && one.source==fx[i].source);
        n++;
        if(fx[i].owner==YOU){mine++;if(fx[i].effect==AW_EFFECT_SHIELD){shields++;magnitude+=fx[i].magnitude;}}
    }
    assert(!AW_EffectsNext(&at,&one));
    assert(mine<=AW_EFFECTS_PLAYER && n-mine<=AW_EFFECTS_MAX-AW_EFFECTS_PLAYER);
    assert(AW_EffectsCountOn(YOU)==mine && AW_EffectsEntries(YOU,AW_EFFECT_SHIELD)==shields);
    assert(AW_EffectsCount()==n && fx_end==(bounded?last:AW_EFFECTS_MAX));   /* the count brings the end down */
    assert(AW_EffectsMagnitude(YOU,AW_EFFECT_SHIELD,NONE)==magnitude);
}
static unsigned char end_block[sizeof(block)];static aw_actor_t end_you,end_foes[40];static int end_bytes;
/* SWITCHING 0 or 1: aw_fx_bound for all of it; 2: thrown every hundredth step or so */
static void random_steps(int switching){
    static const int effects[6]={AW_EFFECT_SHIELD,AW_EFFECT_FIRE_DAMAGE,79,17,75,41};
    long step;int n,ends=0,full=0,most=0;unsigned long other=7;
    AW_EffectsBounded(switching!=0);seed=75;fresh();
    for(step=0;step<40000;step++){
        aw_actor_t *a=whose();int k=pick(100);
        if(switching==2){other=other*1103515245UL+12345UL;if((other>>8)%100==0)AW_EffectsBounded(!bounded);}
        if(k<70){
            int e=effects[pick(6)],arg=e==79 || e==17?pick(8):NONE,mine=AW_EffectsCountOn(YOU),all=AW_EffectsCount();
            int room=a==&you?mine<AW_EFFECTS_PLAYER:all-mine<AW_EFFECTS_MAX-AW_EFFECTS_PLAYER;
            int constant=pick(4)==0;
            assert(AW_EffectsLand(a,e,arg,(float)(1+pick(5)),constant?AW_EFFECT_CONSTANT:(float)(1+pick(60)),
                                  constant?WORN(pick(19)):pick(40))==room);
            full+=!room;
        }else if(k<85){n=AW_EffectsCount();AW_EffectsTick(a,(float)(1+pick(3)));ends+=AW_EffectsCount()<n;}
        else if(k<92)AW_EffectsRemoveSource(a,WORN(pick(19)));
        else if(k<94)AW_EffectsDispel(a,50,-1,even,plain,NULL);
        else if(k<96)AW_EffectsEnd(a,a->reference,effects[pick(6)]);
        else if(k<97)AW_EffectsPurgeTemporary(a);
        else if(k<98){if(a!=&you)AW_EffectsForget(a->reference);}
        else if(k<99){
            n=AW_EffectsExport(block,sizeof(block));assert(n>0 && AW_EffectsImport(block,n)==1);
            assert(AW_EffectsExport(again,sizeof(again))==n && !memcmp(block,again,(size_t)n));
        }else if(pick(40)==0)AW_EffectsReset();
        same_as_a_look_at_all();
        if(AW_EffectsCount()>most)most=AW_EffectsCount();
    }
    assert(ends>1000 && full>200 && most>80);
    printf("%ld random steps, up to %d effects at once, %d refused at a full share\n",step,most,full);
    n=AW_EffectsExport(block,sizeof(block));
    if(!switching){memcpy(end_block,block,sizeof(block));end_bytes=n;end_you=you;memcpy(end_foes,foes,sizeof(foes));return;}
    assert(n==end_bytes && !memcmp(block,end_block,(size_t)n));
    assert(!memcmp(you.dyn_cur,end_you.dyn_cur,sizeof(you.dyn_cur)) && !memcmp(you.attr_mod,end_you.attr_mod,sizeof(you.attr_mod)));
    for(n=0;n<40;n++)assert(!memcmp(foes[n].dyn_cur,end_foes[n].dyn_cur,sizeof(foes[n].dyn_cur)) &&
                            !memcmp(foes[n].attr_mod,end_foes[n].attr_mod,sizeof(foes[n].attr_mod)));
}
static void ends_of_the_passes(void){
    int i;
    AW_EffectsBounded(1);fresh();
    assert(!AW_EffectsCount() && fx_end==0);
    AW_EffectsTick(&you,1);assert(fx_end==0);
    assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,1,3) && fx_end==1);
    AW_EffectsTick(&you,2);assert(!AW_EffectsCount() && fx_end==0);
    /* ten, the first nine gone: the last one holds the end; it gone too, there is none */
    for(i=0;i<10;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,i<9?1:5,3));
    AW_EffectsTick(&you,2);assert(AW_EffectsCount()==1 && fx_end==10);
    assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,1,3) && fx_end==10);   /* the first free place, below the end */
    AW_EffectsTick(&you,9);assert(!AW_EffectsCount() && fx_end==0);
    /* thrown with effects on: the same ones, the passes whole at 0 */
    for(i=0;i<3;i++)assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,50,3));
    AW_EffectsBounded(0);assert(fx_end==AW_EFFECTS_MAX && AW_EffectsCount()==3 && fx_end==AW_EFFECTS_MAX);
    AW_EffectsReset();assert(fx_end==AW_EFFECTS_MAX && !AW_EffectsCount());
    assert(AW_EffectsLand(&you,AW_EFFECT_SHIELD,NONE,1,50,3));
    AW_EffectsBounded(1);assert(AW_EffectsCount()==1 && fx_end==1);
}
#endif

int main(void){
    last_fight();full_pool();saves();
#ifdef POOL_INSIDE
    random_steps(0);random_steps(1);random_steps(2);ends_of_the_passes();
#endif
    return 0;
}
