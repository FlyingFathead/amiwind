/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg playstate once / on / line / off (SERIAL-CONSOLE-PLAIN-TERMINAL-78; docs/EXPERIMENTAL-SERIAL.md "The play readout"): the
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
 *
 * THE LINE (docs/EXPERIMENTAL-SERIAL.md; dbg playstate line, once, or 1 to 5 times a second): the fight in one line, for
 * a program that plays it, and nothing else to read. The opponent is the nearest that fights him:
 *   S n=42 t=812 win=game me=42/60 ft=89/120 op=31/55 at=0,-48,72 face=90 op@=45 d=128 dz=-6 gap=113 can=0 opface=315 opdo=wind wall=F36:wall,L--,R80:actor,B-- hit=0 ref=18 foes=1
 *   BLOCKED (collision: wall) at=0,-48,72 face=90 move=180 by=- t=812 count=1
 * Every direction is in degrees to the right of a facing: op@ and move of his, opface of the opponent's (0: it faces him).
 * CAN is the game's own answer whether a blow of his would land on it now (AW_CombatBlowTarget, the rule a swing's hit
 * uses): 0 with a lockpick or a probe in his hand and while he is vanished, for those strike no one; "-" when the attack
 * key is no blow: his weapon shoots, or a spell is ready.
 * WALL is his own box moved PROBE units ahead, left, right and behind by the walk's own conditions (climbs), LOOKS
 * things on the way at most: past them the side is "?" from as far as it was looked, never "--". Past the first thing he
 * goes over it looks on from there: a low creature on the lower ground behind a kerb shows when he has come down to it.
 * BLOCKED comes once for a move he asks for that has gone nowhere for BLOCK_AFTER seconds, as it was at that moment. It is
 * kept until the PC can read it, also when he has let go by then; a newer one takes its place, and COUNT, one more for
 * each, shows a gap for the one that was never told. A new map and New Game forget what waits.
 *
 * COST: off: one pointer test a frame (aw_exec.c) and one a hit (aw_combat.c). On: one aim trace, one pass over the 16 fight
 * slots and two to six lines a second. The line: four box traces with nothing near him, up to seven more for each thing
 * on the way, the blow's own rule and one line each time, and a compare of his place a frame. Nothing allocated or saved. */
#include "quakedef.h"
#include "aw_character.h"
#include "aw_combat.h"
#include "aw_actors.h"
#include "aw_actorstate.h"
#include "aw_actorhealth.h"
#include "aw_vanish.h"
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
edict_t *AW_CombatBlowTarget(edict_t *p,float *gap,const char **how);   /* aw_combat.c, as the one below */
const char *AW_CombatDoing(edict_t *e);
int AW_SecurityToolInHand(void);                            /* aw_security.c: a lockpick or a probe in the right hand */
extern int aw_magic_readied;                                /* aw_hands.c: the attack key casts */
extern cvar_t sv_nostep;                                    /* sv_phys.c */
void AW_PlayStateInit(void);

#define ME 0x1000000L    /* the player, over every reference number */
static struct {double at;const char *kind;long number,from,on,tenths;} hit;   /* KIND NULL: none yet */
static long second;                                         /* the second of realtime sampled last */
static unsigned long samples,mark;                          /* their count; where the last one ends in the link's log */
static int waiting;                                         /* one went out since the readout was turned on */

/* every line is a reply asked for (it prints with the console stream off) and none goes over the view */
static int asked(void){int quiet=con_notify_quiet;con_notify_quiet=1;con_asked_reply++;return quiet;}
static void answered(int quiet){con_asked_reply--;con_notify_quiet=quiet;}
static void sent(int quiet){answered(quiet);waiting=1;mark=AW_RemoteLogEnd();}   /* it waits for the PC to read it */
static void say(const char *line)
{
    int quiet=asked();
    Con_Printf("playstate: %s\n",line);
    answered(quiet);
}
static edict_t *player(void)
{
    return sv.active && cls.signon==SIGNONS && svs.clients?svs.clients[0].edict:NULL;
}
static long heading(void){return (long)anglemod(90-cl.viewangles[YAW]+360);}   /* by the compass */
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
/* which way X Y lies from a facing of YAW: whole degrees to the right of it, 0 ahead */
static long turned(float yaw,float x,float y)
{
    return (long)(anglemod(yaw-(float)(atan2(y,x)*180/M_PI)+720)+.5f)%360;
}
static void foe_line(edict_t *p,edict_t *e)
{
    char ref[16],health[40];eval_t *id=GetEdictFieldValue(e,"aw_source_id");const aw_fighter_t *f=AW_CombatFighter(e);
    float x=e->v.origin[0]-p->v.origin[0],y=e->v.origin[1]-p->v.origin[1];
    Con_Printf("E1 n=%lu ref=%s hp=%s dist=%ld brg=%ld dz=%ld id=%.31s\n",samples,named(ref,ref_of(e)),
               f?part(health,1,f->health,f->health_max):"?",(long)(sqrt(x*x+y*y)+.5),
               turned(cl.viewangles[YAW],x,y),
               (long)(e->v.origin[2]-p->v.origin[2]),id && id->string?pr_strings+id->string:"?");
}

static void sample(void)
{
    char text[8][40],many[16];const char *v[9],*c;edict_t *p=player(),*e,*who[FOES];const aw_fighter_t *f;aw_actor_t *a;
    float now,most;int i,known=aw_character.valid,quiet=asked(),against=0;
    for(i=0;i<9;i++)v[i]="-";
    if(p){
        sprintf(text[0],"%ld,%ld,%ld",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);v[0]=text[0];
        v[1]=number(text[1],heading());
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
    sent(quiet);
}

/* ---- the line ---- */
#define PROBE 128.f         /* how far each side is looked along */
#define LOOKS 8             /* the things on the way of a side that are looked at: steps climbed, slopes gone up. A slope is
                             * two for each SLOPE of it, so one that goes on is looked along for all of PROBE */
#define SLOPE 32.f          /* how far a slope is followed before the ground is looked for again */
/* the walk's own numbers (sv_phys.c SV_WalkMove, SV_StepRulesStep; tests/test_playstate.py holds them to be the same) */
#define STEPSIZE 8.5f
#define AW_STEP_UP 8.75f
#define AW_STEP_DOWN 15.5f
#define AW_STEP_MIN1 2.5f
#define AW_STEP_MIN2 5.0f
#define AW_STEP_MARGIN 0.05f
#define BLOCK_AFTER .25     /* seconds a move goes nowhere before it is blocked */
#define BLOCK_MOVED 2.f     /* units in that time that are somewhere: the slowest sneak goes farther */
static int rate;            /* the line's times a second; 0: the lines P1, C1 and E1, once a second */
static struct {float from[2],way;double since;int on,hit;} push;   /* the move he asks for now */
static char blocked[176];   /* the line BLOCKED that waits for the PC; "" none */
static unsigned long blocks;                                /* how many there were */

/* his box from A to B, as his walk is traced */
static trace_t moved(edict_t *p,vec3_t a,vec3_t b){return SV_Move(a,p->v.mins,p->v.maxs,b,MOVE_NORMAL,p);}
/* the step of a walk that met something at AT on its way X Y: up, forward and down on ground he can stand on, never on a
 * creature, by the rules in force (aw_step_rules; sv_nostep, a waterjump and a jump by Quake's rules: no step). 1: AT is
 * on the step now. 0: it stops him; a creature he would have come down on is what does, in *BY. Forward by the walk's
 * short tries: how far a frame of it goes is not known here. Nothing is moved, no trigger touched */
static int climbs(edict_t *p,vec3_t at,float x,float y,edict_t **by)
{
    vec3_t top,to;trace_t t;float up,reach,depth;int i,k,rules=aw_step_rules.value!=0,flags=(int)p->v.flags;
    int ground=(flags&FL_ONGROUND) || p->v.waterlevel>0;
    if(AW_VanishMovetype(p)!=MOVETYPE_WALK || sv_nostep.value || (flags&FL_WATERJUMP) || (!rules && !ground))return 0;
    up=rules?AW_STEP_UP:STEPSIZE;
    VectorCopy(at,top);top[2]+=up;t=moved(p,at,top);
    if(t.startsolid || t.allsolid){if(rules)return 0;}      /* stuck in something low, Quake's walk gets out over it */
    else if(t.fraction<1)up=up*t.fraction-(rules?AW_STEP_MARGIN:0);
    if(up<=AW_STEP_MARGIN)return 0;
    top[2]=at[2]+up;
    for(i=0;i<2;i++){
        reach=i?AW_STEP_MIN2:AW_STEP_MIN1;
        VectorCopy(top,to);to[0]+=reach*x;to[1]+=reach*y;t=moved(p,top,to);
        if(t.startsolid || t.allsolid)return 0;
        if(t.fraction<1 && (reach=reach*t.fraction-AW_STEP_MARGIN)<=0)return 0;
        VectorCopy(top,to);to[0]+=reach*x;to[1]+=reach*y;
        depth=!rules?STEPSIZE+1:i?up:reach+up+AW_STEP_DOWN;   /* Quake's: the step and the frame's fall */
        {vec3_t foot;VectorCopy(to,foot);foot[2]-=depth;t=moved(p,to,foot);}
        if(!t.startsolid && !t.allsolid && t.fraction<1){
            k=t.ent?(int)t.ent->v.solid:SOLID_BSP;
            if(k==SOLID_SLIDEBOX)*by=t.ent;
            else if((!rules || k==SOLID_BSP) && AW_WALKABLE(t.plane.normal[2])){
                if(rules && !ground && t.fraction*depth-AW_STEP_MARGIN>up)return 0;   /* in the air never lower than it was */
                VectorCopy(to,at);at[2]-=t.fraction*depth;
                return 1;
            }
        }
        if(rules && !i && reach>up-t.fraction*depth)return 0;   /* no lip he stands snug against: no third try there */
    }
    return 0;
}
/* how far his box goes toward YAW, LENGTH at most, as a walk takes it: over the steps he can climb and up the ground he
 * can walk. -1 when nothing stops it within LENGTH, else what does in *BY; -2 and less when LOOKS things were gone over
 * before that: looked at for -2 minus it, and what comes then is not known */
static float clear_way(edict_t *p,float yaw,float length,edict_t **by)
{
    vec3_t at,to;trace_t t;float a=yaw*(float)M_PI/180,x=Q_CosRad(a),y=Q_SinRad(a),gone=0,rise=0,leg,part;int looks;
    if(AW_VanishMovetype(p)==MOVETYPE_NOCLIP)return -1;     /* vanished he goes through everything */
    VectorCopy(p->v.origin,at);
    for(looks=0;looks<=LOOKS && gone<length;looks++){
        leg=length-gone;if(rise>0 && leg>SLOPE)leg=SLOPE;
        to[0]=at[0]+leg*x;to[1]=at[1]+leg*y;to[2]=at[2]+leg*rise;
        t=moved(p,at,to);part=t.allsolid?0:t.fraction;
        at[0]+=(to[0]-at[0])*part;at[1]+=(to[1]-at[1])*part;at[2]+=(to[2]-at[2])*part;gone+=leg*part;
        if(part>=1){
            if(rise<=0)return -1;
            /* up the slope that far: down to the ground there, and on from it */
            VectorCopy(at,to);to[2]-=leg*rise+STEPSIZE;t=moved(p,at,to);
            if(!t.startsolid && !t.allsolid && t.fraction<1 && t.ent && t.ent->v.solid==SOLID_SLIDEBOX){*by=t.ent;return gone;}
            if(!t.startsolid && !t.allsolid)at[2]+=(to[2]-at[2])*t.fraction;
            rise=0;
            continue;
        }
        *by=t.ent;
        if(!t.allsolid && AW_WALKABLE(t.plane.normal[2])){   /* ground he can walk: along it, a hair above */
            rise=-(t.plane.normal[0]*x+t.plane.normal[1]*y)/t.plane.normal[2];
            if(rise<0)rise=0;
            at[2]+=AW_STEP_MARGIN;
            continue;
        }
        rise=at[0]*x+at[1]*y;
        if(!climbs(p,at,x,y,by))return gone;
        gone+=at[0]*x+at[1]*y-rise;rise=0;
    }
    return gone<length?-2-gone:-1;
}
static const char *kind_of(edict_t *e)
{
    const char *c;
    if(!e)return "bounds";              /* an edge that stops the player alone (aw_barrier.c) */
    if(e==sv.edicts)return "wall";      /* the map and its scenery */
    c=e->v.classname?pr_strings+e->v.classname:"";
    if(!strcmp(c,"aw_npc") || !strcmp(c,"aw_creature"))return "actor";
    return strstr(c,"door")?"door":"object";
}
/* would a blow of his land on E now; NULL: his attack key is no blow (aw_combat.c player_strike's own order) */
static const char *can_strike(edict_t *p,edict_t *e)
{
    const aw_fighter_t *f=AW_CombatPlayer();aw_fighter_t sheet;float gap=0;
    if(aw_magic_readied || (aw_combat_player_ranged && aw_combat_player_ranged()))return NULL;
    if(AW_SecurityToolInHand() || AW_Vanished(p))return "0";
    if(!f){AW_CombatPlayerSheet(&sheet);f=&sheet;}
    return AW_CombatBlowTarget(p,&gap,NULL)==e && gap<=AW_CombatReach(&aw_combat_settings,f)*.25f?"1":"0";
}
static void line(void)
{
    static const char side[]="FLRB";static const short turn[]={0,90,-90,180};
    char text[12][40],wall[80],many[16],*w=wall;const char *v[14];edict_t *p=player(),*o=NULL,*by,*who[FOES];
    const aw_fighter_t *f;float x,y,d,most,now;int i,known=aw_character.valid,quiet=asked(),against=0;
    for(i=0;i<14;i++)v[i]="-";
    strcpy(wall,"-");
    if(p){
        now=AW_CombatPlayerFatigue(&most);
        v[0]=part(text[0],known,p->v.health,aw_character.maximum[0]);v[1]=part(text[1],known,now,most);
        sprintf(text[2],"%ld,%ld,%ld",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2]);v[3]=text[2];
        v[4]=number(text[3],heading());
        for(i=0;i<4;i++){
            by=NULL;d=clear_way(p,cl.viewangles[YAW]+turn[i],PROBE,&by);
            if(d<0 && d>-2)sprintf(w,"%s%c--",i?",":"",side[i]);
            else sprintf(w,"%s%c%ld:%s",i?",":"",side[i],(long)(d<0?-2-d:d),d<0?"?":kind_of(by));
            w+=strlen(w);
        }
        v[12]=push.hit?"1":"0";
        against=foes(p,who);if(against)o=who[0];
    }
    if(o){
        f=AW_CombatFighter(o);x=o->v.origin[0]-p->v.origin[0];y=o->v.origin[1]-p->v.origin[1];d=(float)sqrt(x*x+y*y);
        v[2]=f?part(text[4],1,f->health,f->health_max):"?";
        v[5]=number(text[5],turned(cl.viewangles[YAW],x,y));v[6]=number(text[6],(long)(d+.5f));
        v[7]=number(text[7],(long)(o->v.origin[2]-p->v.origin[2]));
        d-=p->v.maxs[0]+o->v.maxs[0];v[8]=number(text[8],d>0?(long)(d+.5f):0);
        if((v[9]=can_strike(p,o))==NULL)v[9]="-";
        v[10]=number(text[9],turned(o->v.angles[1]+90,-x,-y));   /* an actor's model looks along its Y */
        if((v[11]=AW_CombatDoing(o))==NULL)v[11]="?";
        v[13]=named(text[10],ref_of(o));
    }
    Con_Printf("S n=%lu t=%lu win=%.23s me=%s ft=%s op=%s at=%s face=%s op@=%s d=%s dz=%s gap=%s can=%s opface=%s opdo=%s "
               "wall=%s hit=%s ref=%s foes=%s\n",samples,AW_RemoteTicks(),AW_RemoteScreen(),v[0],v[1],v[2],v[3],v[4],v[5],v[6],
               v[7],v[8],v[9],v[10],v[11],wall,v[12],v[13],p?number(many,against):"-");
    sent(quiet);
}
/* every frame of the line: a move he asks for that goes nowhere is told once, and again once he has moved, let go or
 * asked for another way. Its line is made at that moment and waits in BLOCKED */
static void pushes(edict_t *p)
{
    const usercmd_t *c=&svs.clients[0].cmd;edict_t *by=NULL;char ref[16];const char *what;
    float way,x=p->v.origin[0]-push.from[0],y=p->v.origin[1]-push.from[1];
    if((!c->forwardmove && !c->sidemove) || strcmp(AW_RemoteScreen(),"game")){push.on=push.hit=0;return;}
    way=(float)turned(0,c->forwardmove,-c->sidemove);
    if(!push.on || way!=push.way || x*x+y*y>=BLOCK_MOVED*BLOCK_MOVED){
        push.on=1;push.hit=0;push.way=way;push.since=realtime;
        push.from[0]=p->v.origin[0];push.from[1]=p->v.origin[1];
        return;
    }
    if(push.hit || realtime-push.since<BLOCK_AFTER)return;
    push.hit=1;
    what=clear_way(p,cl.viewangles[YAW]-way,4,&by)<0?"none found":kind_of(by);
    if(!strcmp(what,"none found"))by=NULL;
    sprintf(blocked,"BLOCKED (collision: %s) at=%ld,%ld,%ld face=%ld move=%ld by=%s t=%lu count=%lu\n",what,
            (long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],heading(),(long)way,
            by && by!=sv.edicts?named(ref,ref_of(by)):"-",AW_RemoteTicks(),++blocks);
}
static void tell_blocked(void)
{
    int quiet;
    if(!blocked[0] || (waiting && !AW_RemoteLogRead(mark)))return;
    quiet=asked();Con_Printf("%s",blocked);sent(quiet);
    blocked[0]=0;
}
static void forget_push(void){memset(&push,0,sizeof(push));blocked[0]=0;}

/* ---- the hooks: set while the readout is on, NULL while it is off ---- */
static void frame(void)   /* once in each second, the line RATE times; a time missed is not made up for */
{
    long now=(long)(realtime*(rate?rate:1));
    if(sv.active && cls.signon!=SIGNONS)return;   /* a load: the first frame after it samples */
    if(rate && player()){pushes(player());tell_blocked();}
    if(now==second)return;
    second=now;samples++;
    if(waiting && !AW_RemoteLogRead(mark))return;
    if(rate)line();else sample();
}
static void hit_seen(struct edict_s *from,struct edict_s *on,const char *kind,float damage)
{
    hit.kind=on?kind:NULL;
    if(!on)forget_push();   /* a new map: his place and the line that waits were the old one's */
    if(on){hit.number++;hit.from=ref_of(from);hit.on=ref_of(on);hit.tenths=(long)(damage*10+.5f);hit.at=realtime;}
}
static void link_ended(void);
static void set(int on,int times)
{
    rate=times;forget_push();
    aw_playstate_frame=on?frame:NULL;
    aw_combat_hit_seen=on?hit_seen:NULL;
    aw_serial_playstate_ended=on?link_ended:NULL;
    hit.kind=NULL;second=-1;waiting=0;
}
static void link_ended(void){set(0,0);say("off (serial link closed)");}

#define USAGE " (once / on / line / line 1 to 5 / off)"
static void command(void)
{
    char *word=Cmd_Argc()>1?Cmd_Argv(1):"",*times=Cmd_Argc()==3?Cmd_Argv(2):"",text[40];int many=Cmd_Argc();
    if(many==3 && !Q_strcasecmp(word,"line") && times[0]>='1' && times[0]<='5' && !times[1]){
        if(!aw_playstate_frame || rate!=times[0]-'0')set(1,times[0]-'0');
        sprintf(text,"on, a line %d times a second",rate);say(text);
    }
    else if(many!=2)say(aw_playstate_frame?"on"USAGE:"off"USAGE);
    else if(!Q_strcasecmp(word,"once")){samples++;sample();}
    else if(!Q_strcasecmp(word,"line")){samples++;line();}
    else if(!Q_strcasecmp(word,"on")){
        if(!aw_playstate_frame || rate)set(1,0);
        say("on, a sample a second");
    }
    else if(!Q_strcasecmp(word,"off")){set(0,0);say("off");}
    else say(aw_playstate_frame?"on"USAGE:"off"USAGE);
}

/* New Game: the last hit and the last blocked move were another game's. The readout itself stays as it is: it is the
 * player's, not the game's */
static void playstate_reset(int new_game){(void)new_game;hit.kind=NULL;hit.number=0;forget_push();blocks=0;}
static unsigned long digest(void)
{
    return AW_ResetHash(AW_ResetHash(AW_RESET_SEED,&hit.number,sizeof(hit.number)),&blocks,sizeof(blocks));
}
void AW_PlayStateInit(void)
{
    Cmd_AddCommand("aw_playstate",command);
    AW_ResetRegister("the last hit of dbg playstate",playstate_reset,digest);
}
