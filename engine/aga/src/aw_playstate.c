/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg playstate once / on / off (SERIAL-CONSOLE-PLAIN-TERMINAL-78; docs/EXPERIMENTAL-SERIAL.md "The play readout"): the
 * game as text for whoever plays it over the serial debug link, a few short lines once a second on the console stream:
 *   P1 n=42 tick=812 scene=seyda local=0,-48,72 hdg=90 pitch=-8 win=game hp=42/60 mp=23/50 ft=89/120
 *   C1 n=42 aim=17 hp=19/45 enemy=18 hit=7 src=18 dst=me kind=blow dmg=4 age_ms=160 foes=1
 *   E1 n=42 ref=18 hp=31/55 dist=128 brg=45 dz=-6 id=mudcrab
 * "-" is none, "?" is not known; a number is only what the game itself holds. The player's place is his origin (dbg pos),
 * not the camera's eye; an actor is named by its reference number, as dbg actorstate takes it, and one without (an
 * opponent of the Vivec Arena) by "e" and its entity number, which is its own while it stands on this map.
 * WHO FIGHTS HIM: foes counts every actor in a fight whose target is the player (the test of dbg fightallhostiles, no
 * distance limit), and the nearest FOES of them get a line E1 each: how far on the ground, from middle to middle, which
 * way from where he looks (0 ahead, 90 right, 180 behind, 270 left) and how much higher.
 *
 * NOTHING IN THE GAME CHANGES. An actor's health comes from its fight sheet or from the record it already has
 * (AW_ActorHealthRecord with no making); one with neither is "?" (AW_ActorVitals would make a record).
 * THE LAST HIT is told by aw_combat.c where a blow or a shot that landed is resolved, given or taken, with the damage it
 * did (aw_combat_hit_seen, set only while the readout is on), and forgotten with its map and at New Game. A spell, a
 * fall, lava and drowning are no blows: they show in hp.
 * NOTHING WAITS IN A QUEUE. While the PC has not read the sample before from the serial debug link, the new one is
 * dropped; its number n still counts, so the gap shows. The link's end stops the readout.
 * COST: off: one pointer test a frame (aw_exec.c) and one a hit (aw_combat.c). On: one aim trace, one pass over the 16 fight
 * slots and two to six lines a second. Nothing allocated, nothing saved. */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_actors.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"
#include "aw_reset.h"

extern int con_asked_reply,con_notify_quiet;                /* console.c: a reply asked for; no lines over the view */
extern void (*aw_playstate_frame)(void);                    /* aw_exec.c: every frame, before its commands */
extern void (*aw_serial_playstate_ended)(void);             /* aw_remote.c: the serial debug link closed */
/* aw_combat.c: a blow or a shot of FROM landed on ON; both NULL: a new map, the hits before it are gone with theirs */
extern void (*aw_combat_hit_seen)(struct edict_s *from,struct edict_s *on,const char *kind,float damage);
const char *AW_SceneName(void);                             /* aw_scene.c */
const char *AW_RemoteScreen(void);                          /* aw_remote.c, as the three below */
unsigned long AW_RemoteTicks(void);
unsigned long AW_RemoteLogEnd(void);
int AW_RemoteLogRead(unsigned long mark);
edict_t *AW_CombatEnemyNow(void);                           /* aw_combat.c (its header is keyed by the world stage) */
void AW_PlayStateInit(void);

#define ME 0x1000000L    /* the player, over every reference number */
static struct {double at;const char *kind;long number,from,on,tenths;} hit;   /* KIND NULL: none yet */
static long second;                                         /* the second of realtime sampled last */
static unsigned long samples,mark;                          /* their count; where the last one ends in the link's log */
static int waiting;                                         /* one went out since the readout was turned on */

/* every line is a reply asked for (it prints with the console stream off) and none goes over the view */
static void say(const char *line)
{
    int quiet=con_notify_quiet;
    con_notify_quiet=1;con_asked_reply++;
    Con_Printf("playstate: %s\n",line);
    con_asked_reply--;con_notify_quiet=quiet;
}
static edict_t *player(void)
{
    return sv.active && cls.signon==SIGNONS && svs.clients?svs.clients[0].edict:NULL;
}
static long ref_of(edict_t *e)   /* below 0: it has none, its entity number */
{
    eval_t *v;long n;
    if(e==player())return ME;
    v=GetEdictFieldValue(e,"aw_ref");
    n=v?(long)v->_float:0;
    return n>0 && n<ME?n:-(long)NUM_FOR_EDICT(e);
}
static const char *number(char *out,long n){sprintf(out,"%ld",n);return out;}
static const char *named(char *out,long ref)
{
    if(ref<0){sprintf(out,"e%ld",-ref);return out;}
    return ref==ME?"me":number(out,ref);
}
static const char *part(char *out,int known,float now,float most)   /* in whole points */
{
    if(!known)return "?";
    sprintf(out,"%ld/%ld",now>0?(long)(now+.5f):0,(long)(most+.5f));
    return out;
}

#define FOES 4   /* the actors told one by one in a sample, at most */
/* how many actors fight the player now; the nearest FOES of them in WHO, the nearest first */
static int foes(edict_t *p,edict_t *who[FOES])
{
    edict_t *list[AW_COMBAT_FIGHTERS_MAX];float away[FOES],x,y,d;int n,i,k,count=0,fights;
    n=AW_CombatFighterEdicts(list,AW_COMBAT_FIGHTERS_MAX);
    for(i=0;i<n;i++){
        fights=0;AW_CombatTargetOf(list[i],&fights);
        if(!fights || AW_CombatSlotState(list[i],NULL)!=1)continue;
        x=list[i]->v.origin[0]-p->v.origin[0];y=list[i]->v.origin[1]-p->v.origin[1];d=x*x+y*y;
        for(k=count<FOES?count:FOES;k>0 && d<away[k-1];k--)if(k<FOES){away[k]=away[k-1];who[k]=who[k-1];}
        if(k<FOES){away[k]=d;who[k]=list[i];}
        count++;
    }
    return count;
}
static void foe_line(edict_t *p,edict_t *e)
{
    char ref[16],health[40];eval_t *id=GetEdictFieldValue(e,"aw_source_id");const aw_fighter_t *f=AW_CombatFighter(e);
    float x=e->v.origin[0]-p->v.origin[0],y=e->v.origin[1]-p->v.origin[1];
    Con_Printf("E1 n=%lu ref=%s hp=%s dist=%ld brg=%ld dz=%ld id=%.31s\n",samples,named(ref,ref_of(e)),
               f?part(health,1,f->health,f->health_max):"?",(long)(sqrt(x*x+y*y)+.5),
               (long)(anglemod(cl.viewangles[YAW]-(float)(atan2(y,x)*180/M_PI)+720)+.5f)%360,
               (long)(e->v.origin[2]-p->v.origin[2]),id && id->string?pr_strings+id->string:"?");
}

static void sample(void)
{
    char text[8][40],many[16];const char *v[9],*c;edict_t *p=player(),*e,*who[FOES];const aw_fighter_t *f;aw_actor_t *a;
    float now,most;int i,known=aw_character.valid,quiet=con_notify_quiet,against=0;
    con_notify_quiet=1;con_asked_reply++;
    for(i=0;i<9;i++)v[i]="-";
    if(p){
        sprintf(text[0],"%ld,%ld,%ld",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);v[0]=text[0];
        v[1]=number(text[1],(long)anglemod(90-cl.viewangles[YAW]+360));
        v[2]=number(text[2],(long)cl.viewangles[PITCH]);
        now=AW_CombatPlayerFatigue(&most);
        v[3]=part(text[3],known,p->v.health,aw_character.maximum[0]);
        v[4]=part(text[4],known,aw_character.current[1],aw_character.maximum[1]);
        v[5]=part(text[5],known,now,most);
    }
    Con_Printf("P1 n=%lu tick=%lu scene=%.31s local=%s hdg=%s pitch=%s win=%.23s hp=%s mp=%s ft=%s\n",
               samples,AW_RemoteTicks(),AW_SceneName(),v[0],v[1],v[2],AW_RemoteScreen(),v[3],v[4],v[5]);
    for(i=0;i<9;i++)v[i]=p && i>2 && !aw_playstate_frame?"?":"-";   /* off, no hit is told: if there was one is not known */
    if(p){
        /* the actor in view, as dbg actorstate aims: a person, a creature or a body lying there */
        e=AW_NPCTargetReach(p,p->v.v_angle,4096);
        if(e && (c=pr_strings+e->v.classname,!strcmp(c,"aw_npc") || !strcmp(c,"aw_creature") || !strcmp(c,"aw_corpse"))){
            v[0]=named(text[0],ref_of(e));v[1]="?";
            if((f=AW_CombatFighter(e))!=NULL)v[1]=part(text[1],1,f->health,f->health_max);
            else if((a=AW_ActorHealthRecord(e,0))!=NULL)v[1]=part(text[1],1,a->dyn_cur[0],a->dyn_base[0]);
        }
        if((e=AW_CombatEnemyNow())!=NULL)v[2]=named(text[2],ref_of(e));
        if(hit.kind){
            v[3]=number(text[3],hit.number);v[4]=named(text[4],hit.from);v[5]=named(text[5],hit.on);v[6]=hit.kind;
            v[7]=number(text[6],hit.tenths/10);
            if(hit.tenths%10)sprintf(text[6]+strlen(text[6]),".%ld",hit.tenths%10);
            v[8]=number(text[7],(long)((realtime-hit.at)*1000+.5));
        }
    }
    if(p)against=foes(p,who);
    Con_Printf("C1 n=%lu aim=%s hp=%s enemy=%s hit=%s src=%s dst=%s kind=%s dmg=%s age_ms=%s foes=%s\n",
               samples,v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],p?number(many,against):"-");
    for(i=0;i<against && i<FOES;i++)foe_line(p,who[i]);
    con_asked_reply--;con_notify_quiet=quiet;
    waiting=1;mark=AW_RemoteLogEnd();
}

/* ---- the hooks: set while the readout is on, NULL while it is off ---- */
static void frame(void)   /* once in each second; a second missed is not made up for */
{
    if((long)realtime==second || (sv.active && cls.signon!=SIGNONS))return;   /* a load: the first frame after it samples */
    second=(long)realtime;samples++;
    if(!waiting || AW_RemoteLogRead(mark))sample();
}
static void hit_seen(struct edict_s *from,struct edict_s *on,const char *kind,float damage)
{
    hit.kind=on?kind:NULL;
    if(on){hit.number++;hit.from=ref_of(from);hit.on=ref_of(on);hit.tenths=(long)(damage*10+.5f);hit.at=realtime;}
}
static void link_ended(void);
static void set(int on)
{
    aw_playstate_frame=on?frame:NULL;
    aw_combat_hit_seen=on?hit_seen:NULL;
    aw_serial_playstate_ended=on?link_ended:NULL;
    hit.kind=NULL;second=-1;waiting=0;
}
static void link_ended(void){set(0);say("off (serial link closed)");}

static void command(void)
{
    char *word=Cmd_Argc()==2?Cmd_Argv(1):"";
    if(!Q_strcasecmp(word,"once")){samples++;sample();}
    else if(!Q_strcasecmp(word,"on")){
        if(!aw_playstate_frame)set(1);
        say("on, a sample a second");
    }
    else if(!Q_strcasecmp(word,"off")){set(0);say("off");}
    else say(aw_playstate_frame?"on (once / on / off)":"off (once / on / off)");
}

/* New Game: the last hit was another game's. The readout itself stays as it is: it is the player's, not the game's */
static void playstate_reset(int new_game){(void)new_game;hit.kind=NULL;hit.number=0;}
static unsigned long digest(void){return AW_ResetHash(AW_RESET_SEED,&hit.number,sizeof(hit.number));}
void AW_PlayStateInit(void)
{
    Cmd_AddCommand("aw_playstate",command);
    AW_ResetRegister("the last hit of dbg playstate",playstate_reset,digest);
}
