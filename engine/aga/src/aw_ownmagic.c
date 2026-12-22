/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_ownmagic.c: the player's own magic used by a debug run for him, the engine's half (aw_ownmagic.h, its rules:
 * aw_ownmagic_rules.c; DBG-INTERACT-FIND-LADDER-75). It takes its frame in the step executor's (aw_exec.c
 * AW_ExecFrame), beside dbg autoheal's, whose casting this follows (aw_fight.c cast_start, cast_step, cast_end): the
 * windows are opened there, between two frames, never from inside the move the run's own frame makes.
 * PICK: the best thing he has by the rules, his spell list, his made spells and one pass over what he carries read anew
 * for each try (a cast took magicka, a potion is gone). A potion is drunk in the inventory window. Anything cast is
 * selected in the Magic window, then READY (the magic stance), PRESS (+attack, let go once the cast begins), SWING (the
 * hands) and LAND (the effect on him, or not: the chance failed). A failed chance is cast again, at most AW_OM_ROLLS
 * times; what gave nothing is not tried twice. No effect, count, charge or magicka is written here. */
#include <string.h>
#include "quakedef.h"
#include "aw_format.h"
#include "aw_ownmagic.h"
#include "aw_inventory.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"   /* ACTOR-HEALTH-STATES-74: the one reading of a health, the player's too */
#include "aw_cast.h"
#include "aw_effects.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_fight.h"       /* the stance function, dbg ready's */
#include "aw_inspect.h"     /* whose the attack button is while the debug HUD reads the mouse */
#include "aw_move.h"
#include "aw_story.h"
#include "aw_winkeys.h"     /* the Magic and the inventory window with their own keys */

extern void (*aw_ownmagic_frame)(void);   /* aw_exec.c: NULL while nothing runs */
/* aw_cast.c: the effects of a magic item or scroll and the charge one use of it takes from him */
int AW_CastItemEffects(const aw_inventory_item_t *it,aw_spell_effect_t *e,int max,int *cost);
extern int con_asked_reply;               /* console.c: printed with the debug text off too */

#define OM_CAST_WAIT 4.0      /* seconds a pressed cast may take to begin, and the hands to end it */
#define OM_LAND_WAIT .5       /* seconds after it in which the effect must be on him */
/* Mark, Recall and the two Interventions: a spell or item that also moves him is never used (aw_ownmagic.h) */
#define OM_MOVES(effect) ((effect)>=60 && (effect)<=63)
enum {OM_OFF,OM_PICK,OM_READY,OM_PRESS,OM_SWING,OM_LAND};
static struct {
    int stage,state,effect,used_n,rolls,uses,pressed,saved,entries,was_stance,prev_kind,prev_index,no_cast;
    float need,magnitude,magicka;   /* of the effect on him before this try; his magicka before the first */
    double began,stage_at;
    uint32_t used[AW_OM_USES];      /* what was tried and gave nothing more */
    aw_om_allow_t allow;
    char prev_item[AW_OM_TEXT],who[12],said[224];
    aw_om_source_t s;
} om;
static const char *button_owner;    /* the attack button, held by this name while a cast is pressed (aw_inspect.h) */

static edict_t *player(void){
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static int hands(edict_t *p,const char *name){eval_t *v=GetEdictFieldValue(p,(char *)name);return v?(int)v->_float:0;}
static void say(const char *fmt,...){
    char text[512];va_list ap;
    va_start(ap,fmt);vsnprintf(text,sizeof(text),fmt,ap);va_end(ap);
    con_asked_reply++;Con_Printf("%s: own magic: %s\n",om.who,text);con_asked_reply--;
}
static void window_line(void *ctx,const char *line){(void)ctx;say("%s",line);}

/* ---- what he has ---- */
static float health_of(edict_t *p,float *full){
    aw_vitals_t v;
    if(!AW_ActorVitals(p,&v)){*full=0;return 0;}
    *full=v.maximum[AW_VITAL_HEALTH];
    return v.current[AW_VITAL_HEALTH];
}
typedef struct {
    int effect,no_cast,found,verdict;
    float need,health,health_full;
    const aw_om_allow_t *allow;
    aw_om_source_t best;
} pick_t;
static uint32_t key_of(const aw_om_source_t *s){
    uint32_t h=2166136261u;const char *c;
    h=(h^(uint32_t)(s->kind+1))*16777619u;h=(h^(uint32_t)(s->index+1))*16777619u;
    for(c=s->id;*c;c++)h=(h^(uint32_t)(unsigned char)*c)*16777619u;
    return h;
}
static void consider(pick_t *c,aw_om_source_t *s){
    int v,k;uint32_t key=key_of(s);
    if(c->no_cast && s->kind!=AW_OM_POTION)return;
    if(om.stage!=OM_OFF)for(k=0;k<om.used_n;k++)if(om.used[k]==key)return;
    s->named=AW_OwnMagicNamed(c->allow,s->id,s->name);
    v=AW_OwnMagicVerdict(c->allow->policy,s,c->need,c->health,c->health_full);
    if(v!=AW_OM_OK){if(v>c->verdict)c->verdict=v;return;}   /* the reason of the one that came nearest */
    if(!c->found || AW_OwnMagicBefore(s,&c->best,c->need)){c->best=*s;c->found=1;}
}
/* the effect asked for among E's N, on himself: 1 with its magnitude and time in S; a list that moves him: 0 */
static int gives(const aw_spell_effect_t *e,int n,int effect,aw_om_source_t *s){
    int k,hit=0;
    for(k=0;k<n;k++){
        if(OM_MOVES(e[k].effect))return 0;
        if(e[k].effect!=effect || e[k].range!=AW_RANGE_SELF || (hit && e[k].magnitude_max<=s->high))continue;
        s->low=e[k].magnitude_min;s->high=e[k].magnitude_max;s->seconds=e[k].duration;hit=1;
    }
    return hit;
}
static void spells(pick_t *c){
    aw_actor_t *a=AW_ActorPlayer();int known[64],n=a?AW_ActorSpells(a,known,64):0,i,ne,type,cost;
    aw_spell_effect_t e[AW_MADE_EFFECTS];aw_om_source_t s;
    for(i=0;i<n;i++){
        memset(&s,0,sizeof(s));
        if(!AW_ActorSpellInfo(known[i],&type,s.name,sizeof(s.name),&cost) ||
           (type!=AW_SPELL_TYPE_SPELL && type!=AW_SPELL_TYPE_POWER))continue;
        ne=AW_ActorSpellEffects(known[i],e,AW_MADE_EFFECTS);
        if(!gives(e,ne,c->effect,&s))continue;
        s.index=known[i];s.kind=type==AW_SPELL_TYPE_POWER?AW_OM_POWER:AW_OM_SPELL;
        if(s.kind==AW_OM_SPELL){s.cost=(float)cost;s.have=aw_character.current[1];s.full=aw_character.maximum[1];}
        consider(c,&s);
    }
    for(i=0;i<AW_MadeSpellCount();i++){
        const aw_made_spell_t *m=AW_MadeSpellAt(i);
        if(!m)continue;
        memset(&s,0,sizeof(s));
        ne=m->effects>AW_MADE_EFFECTS?AW_MADE_EFFECTS:m->effects;
        if(!gives(m->effect,ne,c->effect,&s) || (cost=AW_DialwinMadeSpellCost(m->effect,ne))<0)continue;
        s.index=i;s.kind=AW_OM_MADE;s.cost=(float)cost;s.have=aw_character.current[1];s.full=aw_character.maximum[1];
        Q_strcpy_bounded(s.name,m->name,sizeof(s.name));
        consider(c,&s);
    }
}
static void item_row(void *ctx,int state_row,const aw_inventory_item_t *it,int file_row){
    pick_t *c=(pick_t *)ctx;aw_om_source_t s;aw_spell_effect_t e[AW_MADE_EFFECTS];int k,n,cost=0,count;
    (void)file_row;
    if(!it || strlen(it->id)>=sizeof(s.id) || (count=(int)AW_ITEM_ROW(&aw_state,state_row)->value)<1)return;
    memset(&s,0,sizeof(s));
    s.index=-1;s.count=count;
    Q_strcpy_bounded(s.id,it->id,sizeof(s.id));Q_strcpy_bounded(s.name,it->name,sizeof(s.name));
    if(it->alchemy_kind==AW_ALCHEMY_POTION && AW_INV_USABLE_KIND(it)){
        for(k=0;k<it->alchemy_count && k<AW_INV_ALCHEMY_EFFECTS;k++){
            if(OM_MOVES(it->alchemy[k].effect))return;
            if(it->alchemy[k].effect!=c->effect || it->alchemy[k].magnitude<=s.high)continue;
            s.low=s.high=it->alchemy[k].magnitude;s.seconds=it->alchemy[k].duration;
        }
        if(!(s.high>0))return;
        s.kind=AW_OM_POTION;
        consider(c,&s);
        return;
    }
    if(!AW_MagicSelectable(it))return;
    n=AW_CastItemEffects(it,e,AW_MADE_EFFECTS,&cost);
    if(n<1 || !gives(e,n,c->effect,&s))return;
    s.kind=it->enchant_kind==AW_ENCH_ONCE?AW_OM_SCROLL:AW_OM_ITEM;
    if(s.kind==AW_OM_ITEM){s.count=0;s.cost=(float)cost;s.have=AW_MagicCharge(&aw_state,it);s.full=it->charge_max;}
    consider(c,&s);
}
/* the best of all he has (C->best), or C->verdict why not. What he casts is left out while a script holds his magic or
 * his controls or he is a werewolf: the game refuses the stance then (aw_cast.c ready_command) */
static int pick(pick_t *c,int effect,float need,const aw_om_allow_t *allow,int no_cast){
    edict_t *p=player();
    memset(c,0,sizeof(*c));
    if(!p || !aw_character.valid)return 0;
    c->effect=effect;c->need=need;c->allow=allow;
    c->no_cast=no_cast || aw_move_werewolf || !AW_ControlAllowed(AW_CONTROL_PLAYER|AW_CONTROL_MAGIC);
    c->health=health_of(p,&c->health_full);
    spells(c);
    AW_InventoryCarried(item_row,c);
    return c->found;
}
static const char *refusal(const aw_om_allow_t *allow,const pick_t *c){
    if(allow->policy==AW_OM_ACTIVE)return "only what already runs on him is used (no word magic any or magic NAME)";
    if(c->no_cast && !c->verdict)
        return "he casts nothing now (a script holds his magic, or he is a werewolf) and carries no potion of it";
    return AW_OwnMagicWhy(c->verdict);
}
int AW_OwnMagicHas(int effect,float need,const aw_om_allow_t *allow,char *why,int size){
    pick_t c;int found;
    memset(&c,0,sizeof(c));
    found=allow->policy!=AW_OM_ACTIVE && pick(&c,effect,need,allow,0);
    if(why && size>0)Q_snprintf(why,size,"%s",found?"":refusal(allow,&c));
    return found;
}

/* ---- the use ---- */
static void stage(int s){om.stage=s;om.stage_at=realtime;}
static int landed(void){
    return AW_EffectsEntries(AW_ACTOR_PLAYER_REF,om.effect)>om.entries ||
           AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,om.effect,AW_EFFECT_NO_ARG)>om.magnitude+.01f;
}
static void before(void){
    om.entries=AW_EffectsEntries(AW_ACTOR_PLAYER_REF,om.effect);
    om.magnitude=AW_EffectsMagnitude(AW_ACTOR_PLAYER_REF,om.effect,AW_EFFECT_NO_ARG);
}
static void let_go(void){
    if(om.pressed)Cbuf_AddText("-attack\n");
    om.pressed=0;
    AW_InspectAttackSwap(&button_owner,NULL);
}
/* the spell or item and the stance he had before, once something was selected here (as dbg autoheal's cast_end) */
static void put_back(void){
    char line[96];
    if(!om.saved)return;
    om.saved=0;
    if(om.prev_index>=0)AW_CastSelect(om.prev_kind,om.prev_index);
    else if(om.prev_item[0] && AW_StateGet(&aw_state,AW_ITEM,om.prev_item)>0){
        Q_snprintf(line,sizeof(line),"aw_magic select \"%s\"\n",om.prev_item);Cbuf_AddText(line);
    }else{AW_CastSelect(0,-1);AW_MagicClear(&aw_state);}
    if(om.was_stance!=AW_STANCE_MAGIC)AW_FightStanceAsk(om.was_stance,om.who);
}
static void done(int state){
    let_go();put_back();
    om.stage=OM_OFF;om.state=state;aw_ownmagic_frame=NULL;
    say("%s",om.said);
}
static void ended(const char *why){
    Q_snprintf(om.said,sizeof(om.said),"%d use%s, none gave it: %s",om.uses,om.uses==1?"":"s",why);
    done(AW_OM_ENDED);
}
static void success(void){
    char words[160];
    AW_OwnMagicSourceWords(&om.s,words,sizeof(words));
    if(om.s.kind==AW_OM_POTION)Q_snprintf(om.said,sizeof(om.said),"%s drunk",words);
    else Q_snprintf(om.said,sizeof(om.said),"%s cast, try %d of it, magicka %ld -> %ld",words,om.rolls,(long)om.magicka,
                    (long)aw_character.current[1]);
    done(AW_OM_LANDED);
}
/* what S gave nothing: never picked again in this run */
static void give_up(const char *why){
    char words[160];
    AW_OwnMagicSourceWords(&om.s,words,sizeof(words));
    say("%s: %s",words,why);
    if(om.used_n<AW_OM_USES)om.used[om.used_n++]=key_of(&om.s);else om.uses=AW_OM_USES;
    stage(OM_PICK);
}
static void select_it(edict_t *p){
    char words[160];int kind=-1,index,spell=om.s.kind==AW_OM_SPELL || om.s.kind==AW_OM_MADE || om.s.kind==AW_OM_POWER;
    if(!om.saved){   /* what is put back at the end */
        om.saved=1;om.prev_index=AW_CastSelected(&om.prev_kind);
        Q_strcpy_bounded(om.prev_item,aw_state.magic.selected,sizeof(om.prev_item));
        om.was_stance=AW_FightStanceNow();
        if(om.was_stance==AW_STANCE_MOVING)om.was_stance=hands(p,"aw_hand_goal")?AW_STANCE_WEAPON:AW_STANCE_NONE;
    }
    AW_OwnMagicSourceWords(&om.s,words,sizeof(words));
    say("%s, %ld to %ld for %ld s: selected in the Magic window and cast",words,(long)om.s.low,(long)om.s.high,
        (long)om.s.seconds);
    if(AW_WinKeysRun(AW_WINKEYS_SELECT,spell?om.s.name:om.s.id,1,window_line)!=AW_WINKEYS_DONE){
        give_up("not selected, the window's line above says why");return;
    }
    index=AW_CastSelected(&kind);
    if(spell && (index!=om.s.index || kind!=(om.s.kind==AW_OM_MADE))){
        give_up("another spell of its name was selected");return;
    }
    if(spell && !(AW_CastChanceNow()>0)){give_up("his chance of it is 0 now, or the power was used today");return;}
    AW_FightStanceAsk(AW_STANCE_MAGIC,om.who);
    stage(OM_READY);
}
static void drink_it(void){
    int r;char words[160];
    AW_OwnMagicSourceWords(&om.s,words,sizeof(words));
    say("%s, %ld for %ld s: drunk in the inventory window",words,(long)om.s.high,(long)om.s.seconds);
    before();om.uses++;
    r=AW_WinKeysRun(AW_WINKEYS_USE,om.s.id,1,window_line);
    if(r!=AW_WINKEYS_DONE)give_up("not drunk, the window's line above says why");
    else stage(OM_LAND);
}
static void frame(void){
    edict_t *p=player();pick_t c;float left,full;
    if(om.stage==OM_OFF){aw_ownmagic_frame=NULL;return;}
    if(!p || AW_PlayerDead()){om.saved=0;ended("the player died or the game ended");return;}
    if(realtime>om.began+AW_OM_SECONDS){ended("its time ran out");return;}
    if(sv.paused || key_dest!=key_game || AW_ModalWorldFrozen()){om.stage_at+=host_frametime;return;}
    switch(om.stage){
    case OM_PICK:
        if(om.uses>=AW_OM_USES){ended("no more uses in one run");return;}
        if(!pick(&c,om.effect,om.need,&om.allow,om.no_cast)){
            ended(om.used_n?"nothing else of it is his to use":refusal(&om.allow,&c));return;
        }
        om.s=c.best;om.rolls=0;
        if(om.s.kind==AW_OM_POTION)drink_it();else select_it(p);
        return;
    case OM_READY:
        if(realtime>om.stage_at+AW_STANCE_GIVE_UP+1){
            om.no_cast=1;give_up("the magic stance did not come");return;   /* a potion may still do */
        }
        if(!AW_CastReady() || hands(p,"aw_hand_state")!=2)return;
        before();
        AW_InspectAttackSwap(&button_owner,om.who);
        Cbuf_AddText("+attack\n");om.pressed=1;om.uses++;om.rolls++;
        stage(OM_PRESS);
        return;
    case OM_PRESS:
        if(hands(p,"aw_hand_state")==3 || landed()){let_go();stage(OM_SWING);return;}
        if(realtime>om.stage_at+OM_CAST_WAIT){let_go();give_up("the cast never began");}
        return;
    case OM_SWING:
        if(landed()){success();return;}
        if(hands(p,"aw_hand_state")!=3 || realtime>om.stage_at+OM_CAST_WAIT)stage(OM_LAND);
        return;
    case OM_LAND:
        if(landed()){success();return;}
        if(realtime<om.stage_at+OM_LAND_WAIT)return;
        if((om.s.kind==AW_OM_SPELL || om.s.kind==AW_OM_MADE) && om.rolls<AW_OM_ROLLS && om.uses<AW_OM_USES){
            om.s.have=aw_character.current[1];
            left=health_of(p,&full);
            if(AW_OwnMagicVerdict(om.allow.policy,&om.s,om.need,left,full)==AW_OM_OK){
                say("the cast failed (his chance of it), try %d of %d",om.rolls,AW_OM_ROLLS);
                stage(OM_READY);return;
            }
        }
        give_up(om.s.kind==AW_OM_SPELL || om.s.kind==AW_OM_MADE?"the cast failed (his chance of it)":
                "the effect is not on him after it");
        return;
    }
}
int AW_OwnMagicStart(int effect,float need,const aw_om_allow_t *allow,const char *who,char *why,int size){
    pick_t c;
    AW_OwnMagicEnd();
    memset(&c,0,sizeof(c));
    if(allow->policy==AW_OM_ACTIVE || !pick(&c,effect,need,allow,0)){
        if(why && size>0)Q_snprintf(why,size,"%s",refusal(allow,&c));
        return 0;
    }
    memset(&om,0,sizeof(om));
    om.effect=effect;om.need=need;om.allow=*allow;
    Q_strcpy_bounded(om.who,who,sizeof(om.who));
    om.magicka=aw_character.current[1];om.began=realtime;om.state=AW_OM_RUNS;
    stage(OM_PICK);
    aw_ownmagic_frame=frame;
    return 1;
}
int AW_OwnMagicState(void){return om.state;}
const char *AW_OwnMagicSaid(void){return om.said;}
void AW_OwnMagicEnd(void){
    if(om.stage!=OM_OFF)ended("stopped");
    om.state=AW_OM_IDLE;
}
void AW_OwnMagicReset(void){
    let_go();
    memset(&om,0,sizeof(om));aw_ownmagic_frame=NULL;
}
