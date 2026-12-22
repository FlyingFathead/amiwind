/* SPDX-License-Identifier: GPL-3.0-only
 * DBG-INTERACT-FIND-LADDER-75, the player's own magic (aw_ownmagic.h): the rules by number (what a policy lets a run
 * use, the reserve, the order, the names, the words), and the engine's half (aw_ownmagic.c) run frame by frame on a
 * small stand-in of the game around it: a spell list, a sheet with magicka, carried things, the two windows' keys, the
 * hands that take the magic stance and swing, a cast that rolls and may fail. What the stand-in's game does is the
 * game's own part (the magicka, the count, the effect): the unit under test must never do it itself.
 * Usage: aga_ownmagic_test */
#include <assert.h>
#include <stdio.h>
#include "quakedef.h"
#include "aw_ownmagic.h"
#include "aw_inventory.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"
#include "aw_cast.h"
#include "aw_effects.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_fight.h"
#include "aw_inspect.h"
#include "aw_move.h"
#include "aw_story.h"
#include "aw_winkeys.h"

/* ---- the stand-in ---- */
server_t sv;
server_static_t svs;
aw_state_t aw_state;
aw_character_t aw_character;
double realtime,host_frametime;
keydest_t key_dest;
int aw_move_werewolf,con_asked_reply;
void (*aw_ownmagic_frame)(void);
static client_t client;
static edict_t ent;
static float hand_state,hand_goal;
#define SPELLS 6
static struct {int type;const char *name;int cost,n;aw_spell_effect_t e[3];} book[SPELLS];
static int known;
static aw_made_spell_t made;static int mades;
#define THINGS 6
static aw_inventory_item_t things[THINGS];static aw_spell_effect_t gives_e[THINGS][2];static int gives_n[THINGS];
static int thing_cost[THINGS];static float charges[THINGS];
static aw_item_row_t rows[THINGS],*blocks[1]={rows};
static int carried;
/* the selection, the stance, the button, the cast */
static int sel_kind,sel_index,stance,stance_want,frozen,controls,ignore_stance,window_shuts,attack,presses,drinks,selects;
static float chance=100,effect_now[256];static int entries[256],rolls[8],roll_at,taken;
static double hand_at;static const char *button;
static char console[8192],commands[1024],asked_who[16];

void Con_Printf(char *fmt,...){
    va_list ap;size_t at=strlen(console);
    va_start(ap,fmt);vsnprintf(console+at,sizeof(console)-at,fmt,ap);va_end(ap);
}
void Cbuf_AddText(char *text){
    strncat(commands,text,sizeof(commands)-strlen(commands)-1);
    if(!strcmp(text,"+attack\n")){attack=1;presses++;}
    else if(!strcmp(text,"-attack\n"))attack=0;
}
eval_t *GetEdictFieldValue(edict_t *e,char *field){
    assert(e==&ent);
    if(!strcmp(field,"aw_hand_state"))return (eval_t *)&hand_state;
    if(!strcmp(field,"aw_hand_goal"))return (eval_t *)&hand_goal;
    return NULL;
}
int AW_ActorVitals(struct edict_s *e,aw_vitals_t *out){
    assert(e==&ent);memset(out,0,sizeof(*out));
    out->current[0]=ent.v.health;out->maximum[0]=aw_character.maximum[0];out->source=AW_VITALS_PLAYER;return 1;
}
int AW_ModalWorldFrozen(void){return frozen;}
int AW_ControlAllowed(int c){return !(controls&c);}
aw_actor_t *AW_ActorPlayer(void){static int one;return (aw_actor_t *)&one;}
int AW_ActorSpells(const aw_actor_t *a,int *out,int max){int i;(void)a;for(i=0;i<known && i<max;i++)out[i]=i;return known;}
int AW_ActorSpellInfo(int s,int *type,char *name,int capacity,int *cost){
    *type=book[s].type;snprintf(name,(size_t)capacity,"%s",book[s].name);*cost=book[s].cost;return 1;
}
int AW_ActorSpellEffects(int s,aw_spell_effect_t *out,int max){
    int i;for(i=0;i<book[s].n && i<max;i++)out[i]=book[s].e[i];return book[s].n;
}
int AW_MadeSpellCount(void){return mades;}
const aw_made_spell_t *AW_MadeSpellAt(int i){assert(i<mades);return &made;}
int AW_DialwinMadeSpellCost(const aw_spell_effect_t *e,int n){(void)e;(void)n;return 20;}
int AW_InventoryCarried(void (*row)(void *,int,const aw_inventory_item_t *,int),void *ctx){
    int i;for(i=0;i<carried;i++)if(rows[i].value>0)row(ctx,i,&things[i],i);return carried;
}
int AW_MagicSelectable(const aw_inventory_item_t *it){return it->enchant_kind==AW_ENCH_ONCE || it->enchant_kind==AW_ENCH_USED;}
float AW_MagicCharge(const aw_state_t *s,const aw_inventory_item_t *it){(void)s;return charges[it-things];}
void AW_MagicClear(aw_state_t *s){s->magic.selected[0]=0;}
int32_t AW_StateGet(const aw_state_t *s,int kind,const char *id){
    int i;(void)s;assert(kind==AW_ITEM);
    for(i=0;i<carried;i++)if(!strcmp(things[i].id,id))return rows[i].value;
    return 0;
}
int AW_CastItemEffects(const aw_inventory_item_t *it,aw_spell_effect_t *e,int max,int *cost);
int AW_CastItemEffects(const aw_inventory_item_t *it,aw_spell_effect_t *e,int max,int *cost){
    int k=(int)(it-things),i;for(i=0;i<gives_n[k] && i<max;i++)e[i]=gives_e[k][i];*cost=thing_cost[k];return gives_n[k];
}
int AW_EffectsEntries(uint32_t owner,int n){assert(owner==AW_ACTOR_PLAYER_REF);return entries[n];}
float AW_EffectsMagnitude(uint32_t owner,int effect,int arg){(void)owner;(void)arg;return effect_now[effect];}
int AW_CastSelected(int *kind){if(kind)*kind=sel_kind;return sel_index;}
void AW_CastSelect(int kind,int index){sel_kind=kind;sel_index=index;}
float AW_CastChanceNow(void){return chance;}
int AW_CastReady(void){return stance==AW_STANCE_MAGIC;}
int AW_FightStanceNow(void){return stance;}
void AW_FightStanceAsk(int want,const char *who){
    snprintf(asked_who,sizeof(asked_who),"%s",who);
    if(!ignore_stance){stance_want=want;hand_state=1;hand_at=realtime+.4;}
}
void AW_InspectAttackSwap(const char **mine,const char *want){
    if(*mine && button==*mine)button=NULL;
    if(want)button=want;
    *mine=want;
}
static void takes(int effect,float magnitude){effect_now[effect]+=magnitude;entries[effect]++;}
/* the two windows' keys: SELECT a spell by its name or a thing by its id, USE a potion by its id */
int AW_WinKeysRun(int what,const char *item,int count,void (*line)(void *,const char *)){
    int i;
    assert(count==1);assert(key_dest==key_game);
    if(window_shuts){line(NULL,"select: REFUSED: window shut");return AW_WINKEYS_REFUSED;}
    if(what==AW_WINKEYS_SELECT){
        selects++;
        for(i=0;i<known;i++)if(!strcmp(book[i].name,item)){sel_kind=0;sel_index=i;aw_state.magic.selected[0]=0;return 0;}
        if(mades && !strcmp(made.name,item)){sel_kind=1;sel_index=0;aw_state.magic.selected[0]=0;return 0;}
        for(i=0;i<carried;i++)if(!strcmp(things[i].id,item)){
            sel_index=-1;strcpy(aw_state.magic.selected,item);return 0;}
        return AW_WINKEYS_FAILED;
    }
    assert(what==AW_WINKEYS_USE);
    for(i=0;i<carried;i++)if(!strcmp(things[i].id,item)){
        assert(things[i].alchemy_kind==AW_ALCHEMY_POTION);
        drinks++;rows[i].value--;takes(things[i].alchemy[0].effect,things[i].alchemy[0].magnitude);return 0;}
    return AW_WINKEYS_FAILED;
}
/* one frame of the game: its hands, its cast, then the executor's frame */
static void frame(void){
    int i;
    host_frametime=.05;realtime+=host_frametime;
    if(hand_state==1 && realtime>=hand_at){hand_state=2;stance=stance_want;}
    if(attack && hand_state==2 && stance==AW_STANCE_MAGIC){hand_state=3;hand_at=realtime+.6;taken=0;}
    if(hand_state==3 && !taken && realtime>=hand_at-.3){   /* the release: the cost taken, the chance rolled */
        taken=1;
        if(sel_index>=0){
            const aw_spell_effect_t *e=sel_kind?made.effect:book[sel_index].e;
            if(sel_kind || book[sel_index].type!=AW_SPELL_TYPE_POWER)
                aw_character.current[1]-=sel_kind?20:book[sel_index].cost;
            if(rolls[roll_at++])takes(e[0].effect,e[0].magnitude_max);
        }else for(i=0;i<carried;i++)if(!strcmp(things[i].id,aw_state.magic.selected)){
            if(things[i].enchant_kind==AW_ENCH_ONCE)rows[i].value--;else charges[i]-=thing_cost[i];
            takes(gives_e[i][0].effect,gives_e[i][0].magnitude_max);
        }
    }
    if(hand_state==3 && realtime>=hand_at)hand_state=2;
    if(aw_ownmagic_frame)aw_ownmagic_frame();
}
static int run(double seconds){
    double end=realtime+seconds;
    while(AW_OwnMagicState()==AW_OM_RUNS && realtime<end)frame();
    return AW_OwnMagicState();
}
static aw_spell_effect_t fx(int effect,int range,int low,int high,int seconds){
    aw_spell_effect_t e;memset(&e,0,sizeof(e));
    e.effect=(int16_t)effect;e.range=(unsigned char)range;e.magnitude_min=(unsigned short)low;
    e.magnitude_max=(unsigned short)high;e.duration=(unsigned short)seconds;e.skill=e.attribute=-1;
    return e;
}
static int spell(int type,const char *name,int cost,aw_spell_effect_t e){
    book[known].type=type;book[known].name=name;book[known].cost=cost;book[known].n=1;book[known].e[0]=e;
    return known++;
}
static int thing(const char *id,const char *name,int count){
    aw_inventory_item_t *it=&things[carried];
    memset(it,0,sizeof(*it));strcpy(it->id,id);strcpy(it->name,name);rows[carried].value=count;
    return carried++;
}
static int potion(const char *id,const char *name,int count,int effect,int magnitude){
    int k=thing(id,name,count);
    things[k].flags=AW_INV_ALCHEMY;things[k].alchemy_kind=AW_ALCHEMY_POTION;things[k].alchemy_count=1;
    things[k].alchemy[0].effect=(unsigned char)effect;things[k].alchemy[0].magnitude=(unsigned short)magnitude;
    things[k].alchemy[0].duration=30;
    return k;
}
static int magic_thing(const char *id,const char *name,int kind,int cost,float charge,aw_spell_effect_t e){
    int k=thing(id,name,1);
    things[k].enchant_kind=kind;things[k].charge_max=80;thing_cost[k]=cost;charges[k]=charge;gives_e[k][0]=e;gives_n[k]=1;
    return k;
}
/* a level 5 player with 60 magicka and 40 health, a spell selected, empty hands */
static void fresh(void){
    AW_OwnMagicReset();
    memset(&aw_state,0,sizeof(aw_state));memset(book,0,sizeof(book));memset(things,0,sizeof(things));
    memset(gives_n,0,sizeof(gives_n));memset(effect_now,0,sizeof(effect_now));memset(entries,0,sizeof(entries));
    aw_state.items.block=blocks;known=carried=mades=0;
    sv.active=1;svs.maxclients=1;svs.clients=&client;client.edict=&ent;ent.v.health=40;sv.paused=0;
    memset(&aw_character,0,sizeof(aw_character));aw_character.valid=1;aw_character.current[1]=60;
    aw_character.maximum[0]=40;aw_character.maximum[1]=60;
    sel_kind=0;sel_index=4;stance=AW_STANCE_NONE;hand_state=hand_goal=0;frozen=controls=ignore_stance=window_shuts=0;
    attack=presses=drinks=selects=roll_at=0;chance=100;button=NULL;aw_move_werewolf=0;key_dest=key_game;
    rolls[0]=rolls[1]=rolls[2]=rolls[3]=rolls[4]=1;console[0]=commands[0]=0;
}
static aw_om_allow_t allow(int policy,const char *a,const char *b){
    aw_om_allow_t p;memset(&p,0,sizeof(p));p.policy=policy;
    if(a)strcpy(p.name[p.n++],a);
    if(b)strcpy(p.name[p.n++],b);
    return p;
}
/* nothing of a run is left: the key, the button, the hook, the selection and the stance as they were */
static void clean(int stance_was){
    int k;for(k=0;k<40;k++)frame();
    assert(!attack && !button && !aw_ownmagic_frame);
    assert(sel_kind==0 && sel_index==4);
    assert(stance==stance_was);
}

/* ---- the rules ---- */
static aw_om_source_t source(int kind,float low,float high,float cost,float have,float full,int count){
    aw_om_source_t s;memset(&s,0,sizeof(s));
    s.kind=kind;s.low=low;s.high=high;s.cost=cost;s.have=have;s.full=full;s.count=count;
    return s;
}
static void rules(void){
    aw_om_source_t s=source(AW_OM_SPELL,5,10,15,60,60,0),t;aw_om_allow_t a;char w[160],small[12];int k;
    /* active uses nothing, whatever he has; named only what is named */
    assert(AW_OwnMagicVerdict(AW_OM_ACTIVE,&s,0,40,40)==AW_OM_UNNAMED);
    assert(AW_OwnMagicVerdict(AW_OM_NAMED,&s,0,40,40)==AW_OM_UNNAMED);
    assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,0,40,40)==AW_OM_OK);
    s.named=1;assert(AW_OwnMagicVerdict(AW_OM_NAMED,&s,0,40,40)==AW_OM_OK);
    /* the feet it takes: its best must reach them; what cannot pay is refused whatever the policy */
    assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,10,40,40)==AW_OM_OK);
    assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,10.5f,40,40)==AW_OM_WEAK);
    s.have=14;assert(AW_OwnMagicVerdict(AW_OM_NAMED,&s,0,40,40)==AW_OM_SHORT);
    assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,0,40,40)==AW_OM_SHORT);
    /* any keeps a quarter: 30 - 15 = 15 of 60 is just enough, 29 is not; a named one may go under it */
    s.have=30;assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,0,40,40)==AW_OM_OK);
    s.have=29;assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,0,40,40)==AW_OM_RESERVE);
    assert(AW_OwnMagicVerdict(AW_OM_NAMED,&s,0,40,40)==AW_OM_OK);
    /* under a quarter of his health any spends nothing (10 of 40 is not under it) */
    s.have=60;assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,0,10,40)==AW_OM_OK);
    assert(AW_OwnMagicVerdict(AW_OM_ANY,&s,0,9.9f,40)==AW_OM_HURT);
    assert(AW_OwnMagicVerdict(AW_OM_NAMED,&s,0,9.9f,40)==AW_OM_OK);
    /* the last scroll or potion is kept by any, used when named; none left: never */
    for(k=AW_OM_SCROLL;k<=AW_OM_POTION;k++){
        t=source(k,10,10,0,0,0,2);assert(AW_OwnMagicVerdict(AW_OM_ANY,&t,0,40,40)==AW_OM_OK);
        t.count=1;assert(AW_OwnMagicVerdict(AW_OM_ANY,&t,0,40,40)==AW_OM_LAST);
        t.named=2;assert(AW_OwnMagicVerdict(AW_OM_NAMED,&t,0,40,40)==AW_OM_OK);
        t.count=0;assert(AW_OwnMagicVerdict(AW_OM_NAMED,&t,0,40,40)==AW_OM_SHORT);
    }
    /* an item's charge is its own: no quarter of it is kept (it fills again by itself) */
    t=source(AW_OM_ITEM,10,10,20,20,80,0);assert(AW_OwnMagicVerdict(AW_OM_ANY,&t,0,40,40)==AW_OM_OK);
    t.have=19;assert(AW_OwnMagicVerdict(AW_OM_ANY,&t,0,40,40)==AW_OM_SHORT);
    /* the order: the script's; the sure one; what costs him least; the cheaper; the more of it */
    s=source(AW_OM_SPELL,5,10,15,60,60,0);t=source(AW_OM_POTION,10,10,0,0,0,5);
    assert(AW_OwnMagicBefore(&s,&t,0) && !AW_OwnMagicBefore(&t,&s,0));
    assert(AW_OwnMagicBefore(&t,&s,8) && !AW_OwnMagicBefore(&s,&t,8));   /* the spell's 5 to 10 may miss 8 */
    t.named=1;assert(AW_OwnMagicBefore(&t,&s,0));
    s.named=2;assert(AW_OwnMagicBefore(&t,&s,0) && !AW_OwnMagicBefore(&s,&t,0));
    s=source(AW_OM_SPELL,5,10,15,60,60,0);t=source(AW_OM_SPELL,5,20,16,60,60,0);
    assert(AW_OwnMagicBefore(&s,&t,0) && !AW_OwnMagicBefore(&t,&s,0));
    s=source(AW_OM_POTION,5,5,0,0,0,2);t=source(AW_OM_POTION,20,20,0,0,0,3);
    assert(AW_OwnMagicBefore(&t,&s,0) && !AW_OwnMagicBefore(&s,&t,0));
    assert(AW_OwnMagicBefore(&s,NULL,0) && !AW_OwnMagicBefore(NULL,&s,0));
    /* the names: a record id or a name, without case, whole; never a part of one, never an empty one */
    a=allow(AW_OM_NAMED,"p_levitation_s","Tinur's Hoptoad");
    assert(AW_OwnMagicNamed(&a,"P_Levitation_S","Rising Force Potion")==1);
    assert(AW_OwnMagicNamed(&a,"","tinur's hoptoad")==2);
    assert(!AW_OwnMagicNamed(&a,"p_levitation","Hoptoad") && !AW_OwnMagicNamed(&a,"","") && !AW_OwnMagicNamed(NULL,"a","a"));
    a=allow(AW_OM_NAMED,"",NULL);a.n=1;assert(!AW_OwnMagicNamed(&a,"",""));
    /* the words */
    s=source(AW_OM_SPELL,5,10,15,60,60,0);strcpy(s.name,"Levitate");
    AW_OwnMagicSourceWords(&s,w,sizeof(w));assert(!strcmp(w,"the spell Levitate (cost 15 of 60 magicka)"));
    s=source(AW_OM_POTION,5,5,0,0,0,3);strcpy(s.name,"Rising Force Potion");strcpy(s.id,"p_levitation_s");
    AW_OwnMagicSourceWords(&s,w,sizeof(w));assert(!strcmp(w,"the potion Rising Force Potion (p_levitation_s, 3 carried)"));
    s=source(AW_OM_ITEM,5,5,20,35,80,0);strcpy(s.name,"Amulet");strcpy(s.id,"am");
    AW_OwnMagicSourceWords(&s,w,sizeof(w));assert(!strcmp(w,"the magic item Amulet (am, a use 20 of 35 charge)"));
    assert(AW_OwnMagicSourceWords(&s,small,sizeof(small))==11 && AW_OwnMagicSourceWords(NULL,w,sizeof(w))==0);
    for(k=0;k<AW_OM_VERDICTS;k++)assert(AW_OwnMagicWhy(k)[0]);
    assert(!strcmp(AW_OwnMagicPolicyWord(AW_OM_ACTIVE),"active") && !strcmp(AW_OwnMagicPolicyWord(AW_OM_NAMED),"named") &&
           !strcmp(AW_OwnMagicPolicyWord(AW_OM_ANY),"any"));
}

/* ---- the engine's half ---- */
static void uses(void){
    aw_om_allow_t any=allow(AW_OM_ANY,NULL,NULL),active=allow(AW_OM_ACTIVE,NULL,NULL),named;char why[160];int k;
    const int LEV=AW_EFFECT_LEVITATE;
    /* active: nothing is used, and nothing is hooked, however much he has */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));
    assert(!AW_OwnMagicHas(LEV,0,&active,why,sizeof(why)) && strstr(why,"only what already runs"));
    assert(!AW_OwnMagicStart(LEV,0,&active,"interact",why,sizeof(why)) && !aw_ownmagic_frame && AW_OwnMagicState()==AW_OM_IDLE);
    /* any: the spell, by the windows' keys, the stance and one press of the attack key; everything put back */
    assert(AW_OwnMagicHas(LEV,0,&any,NULL,0) && !presses && !selects);
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && AW_OwnMagicState()==AW_OM_RUNS);
    assert(run(20)==AW_OM_LANDED && presses==1 && selects==1 && !drinks && aw_character.current[1]==45);
    assert(!strcmp(AW_OwnMagicSaid(),"the spell Levitate (cost 15 of 60 magicka) cast, try 1 of it, magicka 60 -> 45"));
    assert(strstr(console,"interact: own magic: the spell Levitate"));
    assert(!strcmp(asked_who,"interact"));clean(AW_STANCE_NONE);
    AW_OwnMagicEnd();assert(AW_OwnMagicState()==AW_OM_IDLE);
    /* the weapon in his hands comes back */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));stance=AW_STANCE_WEAPON;hand_state=2;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_LANDED);clean(AW_STANCE_WEAPON);
    /* his chance fails twice, the third cast lands: three casts paid */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",10,fx(LEV,AW_RANGE_SELF,5,10,30));rolls[0]=rolls[1]=0;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(30)==AW_OM_LANDED);
    assert(presses==3 && selects==1 && aw_character.current[1]==30 && strstr(AW_OwnMagicSaid(),"try 3 of it"));
    clean(AW_STANCE_NONE);
    /* it always fails: three casts at most, then the potion (three carried), never the last one */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",10,fx(LEV,AW_RANGE_SELF,5,10,30));rolls[0]=rolls[1]=rolls[2]=0;
    k=potion("p_levitation_s","Rising Force Potion",3,LEV,5);
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(40)==AW_OM_LANDED);
    assert(presses==3 && drinks==1 && rows[k].value==2 && strstr(AW_OwnMagicSaid(),"the potion Rising Force Potion"));
    clean(AW_STANCE_NONE);
    /* ... and nothing else: ended, said, with what it cost on its lines; the reserve stops the casts (30 - 10 - 10 = 10
     * of 60 is under a quarter) */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",10,fx(LEV,AW_RANGE_SELF,5,10,30));rolls[0]=rolls[1]=0;
    aw_character.current[1]=30;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(40)==AW_OM_ENDED);
    assert(presses==1 && aw_character.current[1]==20 && !strncmp(AW_OwnMagicSaid(),"1 use, none gave it",19));
    clean(AW_STANCE_NONE);
    /* the one potion he has: kept under any, drunk when the script names it (by its id or by its name) */
    for(k=0;k<3;k++){
        fresh();potion("p_levitation_s","Rising Force Potion",1,LEV,5);
        named=allow(AW_OM_NAMED,k==1?"P_LEVITATION_S":"rising force potion",NULL);
        if(!k){assert(!AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && strstr(why,"only the last one"));continue;}
        assert(AW_OwnMagicStart(LEV,0,&named,"interact",why,sizeof(why)) && run(10)==AW_OM_LANDED);
        assert(drinks==1 && !presses && !selects && rows[0].value==0 && stance==AW_STANCE_NONE);clean(AW_STANCE_NONE);
    }
    /* named: another thing with the effect is never used in its place */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));named=allow(AW_OM_NAMED,"Rising Force Potion",NULL);
    assert(!AW_OwnMagicStart(LEV,0,&named,"interact",why,sizeof(why)) && strstr(why,"does not name it") && !aw_ownmagic_frame);
    /* a scroll, selected by its id and cast; the item selected before is selected again */
    fresh();k=magic_thing("sc_leviathan","Scroll",AW_ENCH_ONCE,0,0,fx(LEV,AW_RANGE_SELF,20,20,30));rows[k].value=2;
    thing("ring_before","Ring",1);strcpy(aw_state.magic.selected,"ring_before");sel_index=-1;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_LANDED && rows[k].value==1);
    assert(strstr(commands,"aw_magic select \"ring_before\"\n") && !attack && !button);
    /* a ring with the charge for it; without: nothing, and why */
    fresh();magic_thing("ring_x","Ring",AW_ENCH_USED,20,35,fx(LEV,AW_RANGE_SELF,10,10,30));
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_LANDED && charges[0]==15);
    clean(AW_STANCE_NONE);
    assert(!AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && strstr(why,"does not pay"));
    /* a made spell */
    fresh();mades=1;memset(&made,0,sizeof(made));strcpy(made.name,"Up");made.effects=1;made.effect[0]=fx(LEV,AW_RANGE_SELF,3,3,60);
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_LANDED && aw_character.current[1]==40);
    clean(AW_STANCE_NONE);
    /* Telekinesis for 12 feet: the 5 to 10 spell cannot, the 10 to 20 one may */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Small",5,fx(59,AW_RANGE_SELF,5,10,30));
    assert(!AW_OwnMagicHas(59,12,&any,why,sizeof(why)) && strstr(why,"too weak"));
    k=spell(AW_SPELL_TYPE_SPELL,"Great",25,fx(59,AW_RANGE_SELF,10,20,30));
    assert(AW_OwnMagicStart(59,12,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_LANDED && aw_character.current[1]==35);
    (void)k;clean(AW_STANCE_NONE);
    /* a touch or target spell of the effect is not for himself; Recall in the same list: never used */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Other",5,fx(LEV,AW_RANGE_SELF+1,5,10,30));
    k=spell(AW_SPELL_TYPE_SPELL,"Both",5,fx(LEV,AW_RANGE_SELF,5,10,30));book[k].n=2;book[k].e[1]=fx(61,AW_RANGE_SELF,0,0,0);
    assert(!AW_OwnMagicHas(LEV,0,&any,why,sizeof(why)) && strstr(why,"no spell, power, item, scroll or potion"));
    /* the power used today (its chance 0): never pressed, ended */
    fresh();spell(AW_SPELL_TYPE_POWER,"Wings",0,fx(LEV,AW_RANGE_SELF,10,10,30));chance=0;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_ENDED && !presses);
    assert(strstr(console,"the power was used today") && strstr(AW_OwnMagicSaid(),"0 uses, none gave it"));clean(AW_STANCE_NONE);
    /* the Magic window stays shut: the thing given up with its line, never pressed */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));window_shuts=1;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(20)==AW_OM_ENDED && !presses);
    assert(strstr(console,"window shut") && strstr(console,"not selected"));
    /* the stance never comes: no cast is tried after it, a potion still is */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));
    spell(AW_SPELL_TYPE_SPELL,"Levitate 2",16,fx(LEV,AW_RANGE_SELF,5,10,30));potion("p_l","Potion",2,LEV,5);ignore_stance=1;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(40)==AW_OM_LANDED);
    assert(!presses && drinks==1 && selects==1 && strstr(console,"the magic stance did not come"));
    /* a script holds his magic, or he is a werewolf: potions only, and the reason without one */
    for(k=0;k<2;k++){
        fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));
        if(k)aw_move_werewolf=1;else controls=AW_CONTROL_MAGIC;
        assert(!AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && strstr(why,"he casts nothing now"));
        potion("p_l","Potion",2,LEV,5);
        assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(10)==AW_OM_LANDED && !presses && drinks==1);
    }
    /* a window over the game: it waits, no key is pressed; the box gone, it goes on */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));key_dest=key_menu;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)));
    for(k=0;k<100;k++)frame();
    assert(AW_OwnMagicState()==AW_OM_RUNS && !selects && !presses);
    key_dest=key_game;assert(run(20)==AW_OM_LANDED);clean(AW_STANCE_NONE);
    /* stopped while the attack key is down: let go, all put back, never "landed" */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)));
    while(!attack)frame();
    AW_OwnMagicEnd();assert(!attack && !button && AW_OwnMagicState()==AW_OM_IDLE && !aw_ownmagic_frame);clean(AW_STANCE_NONE);
    /* an effect of it that ran already is no proof of this cast: only more of it is */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));effect_now[LEV]=5;entries[LEV]=1;
    rolls[0]=rolls[1]=rolls[2]=0;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && run(40)==AW_OM_ENDED && presses==3);
    /* hurt under a quarter of his health: any spends nothing, a named one is used; hurt between two casts: the next one
     * is not made */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",10,fx(LEV,AW_RANGE_SELF,5,10,30));ent.v.health=9;
    assert(!AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)) && strstr(why,"health"));
    named=allow(AW_OM_NAMED,"levitate",NULL);
    assert(AW_OwnMagicStart(LEV,0,&named,"interact",why,sizeof(why)) && run(20)==AW_OM_LANDED);clean(AW_STANCE_NONE);
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",10,fx(LEV,AW_RANGE_SELF,5,10,30));rolls[0]=0;
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)));
    while(!presses)frame();
    ent.v.health=5;assert(run(20)==AW_OM_ENDED && presses==1);clean(AW_STANCE_NONE);
    /* dead, or no game: ended; New Game: forgotten */
    fresh();spell(AW_SPELL_TYPE_SPELL,"Levitate",15,fx(LEV,AW_RANGE_SELF,5,10,30));
    assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)));frame();ent.v.health=0;frame();
    assert(AW_OwnMagicState()==AW_OM_ENDED && !aw_ownmagic_frame && strstr(AW_OwnMagicSaid(),"died"));
    ent.v.health=40;assert(AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)));
    AW_OwnMagicReset();assert(AW_OwnMagicState()==AW_OM_IDLE && !aw_ownmagic_frame && !AW_OwnMagicSaid()[0]);
    sv.active=0;assert(!AW_OwnMagicStart(LEV,0,&any,"interact",why,sizeof(why)));
}
int main(void){
    rules();
    uses();
    puts("own magic ok");
    return 0;
}
