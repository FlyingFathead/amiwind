/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_fight_rules.c: the debug fight controller's and autoheal's pure rules (aw_fight.h; DBG-NPC-ATTACK-LOOT-73,
 * DBG-FIGHTALLHOSTILES-73, DBG-AUTOHEAL-73), and dbg smite's words and its rule (ROUTE-WALK-DEBUG-ASSIST-77). No engine
 * dependencies: native-tested by tests/aga_fight_test.c. */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "aw_combat.h"     /* before aw_fight.h: the weapon rating takes the combat layer's sheets (AW_FightArmRating) */
#include "aw_fight.h"
#include "aw_aimpoint.h"   /* the one aim point (AIM-LEVEL-WALK-CENTRE-MASS-74) */
#include "aw_rest.h"       /* what dbg autorest's rest asked gave (AW_REST_HEALED_*, AW_AutorestAsked) */

static int lower(int c){return c>='A' && c<='Z'?c-'A'+'a':c;}
static int same(const char *a,const char *b){
    while(*a && *b && lower((unsigned char)*a)==lower((unsigned char)*b)){a++;b++;}
    return !*a && !*b;
}
static void say(char *why,int size,const char *text){
    if(why && size>0){strncpy(why,text,(size_t)size-1);why[size-1]=0;}
}
static int digits(const char *w){
    if(!*w)return 0;
    for(;*w;w++)if(*w<'0' || *w>'9')return 0;
    return 1;
}
/* a whole number of at most 9 digits */
static int whole(const char *w,long *out){
    long n=0;
    if(!digits(w) || strlen(w)>9)return 0;
    for(;*w;w++)n=n*10+(*w-'0');
    *out=n;return 1;
}
static int target_word(const char *w,aw_fight_args_t *o,char *why,int size){
    long n;
    if(digits(w)){
        if(!whole(w,&n) || n<1 || n>16777215L){say(why,size,"a reference is 1 to 16777215");return 0;}
        o->reference=(unsigned long)n;o->id[0]=0;return 1;
    }
    if(strlen(w)>=AW_FIGHT_ID){say(why,size,"that id is longer than any record id");return 0;}
    strcpy(o->id,w);return 1;
}
static int item_word(aw_fight_args_t *o,const char *w,char *why,int size){
    if(o->items>=AW_FIGHT_ITEMS){say(why,size,"at most 4 named items");return 0;}
    if(strlen(w)>=AW_FIGHT_ID){say(why,size,"an item id is longer than any record id");return 0;}
    strcpy(o->item[o->items++],w);o->loot=AW_FIGHT_LOOT_NAMED;return 1;
}
static int all_args(int argc,char **argv,aw_fight_args_t *o,char *why,int size){
    int i,numbers=0;long n;
    o->mode=AW_FIGHT_ALL_ONCE;o->radius=AW_FIGHT_RADIUS;o->limit=AW_FIGHT_LIMIT_ALL;
    for(i=0;i<argc;i++){
        const char *w=argv[i];
        if(!i && (same(w,"off") || same(w,"status"))){
            if(argc>1){say(why,size,"off and status take no other word");return 0;}
            o->mode=same(w,"off")?AW_FIGHT_ALL_OFF:AW_FIGHT_ALL_STATUS;return 1;
        }
        if(!i && same(w,"once"))continue;
        if(!i && same(w,"on")){o->mode=AW_FIGHT_ALL_ON;o->limit=0;continue;}
        if(!whole(w,&n)){
            if(why && size>0)snprintf(why,(size_t)size,"%s: expected once, on, off, status, a radius or a limit",w);
            return 0;
        }
        if(numbers==0){
            if(n<64 || n>16384){say(why,size,"the radius is 64 to 16384 map units");return 0;}
            o->radius=(float)n;
        }else if(numbers==1){
            if(n<5 || n>3600){say(why,size,"the limit is 5 to 3600 seconds");return 0;}
            o->limit=(float)n;
        }else{say(why,size,"at most a radius and a limit");return 0;}
        numbers++;
    }
    return 1;
}
int AW_FightArgs(int command,int argc,char **argv,aw_fight_args_t *o,char *why,int size){
    int i,taking=0,noloot=0;long n;
    memset(o,0,sizeof(*o));o->command=command;say(why,size,"");
    if(command==AW_FIGHT_CMD_ALL)return all_args(argc,argv,o,why,size);
    if(command!=AW_FIGHT_CMD_ATTACK && command!=AW_FIGHT_CMD_LOOT){say(why,size,"no such command");return 0;}
    if(argc<1){say(why,size,"give the record id or the reference");return 0;}
    if(!target_word(argv[0],o,why,size))return 0;
    o->loot=AW_FIGHT_LOOT_ALL;
    o->limit=command==AW_FIGHT_CMD_ATTACK?AW_FIGHT_LIMIT_ATTACK:AW_FIGHT_LIMIT_LOOT;
    for(i=1;i<argc;i++){
        const char *w=argv[i];
        if(command==AW_FIGHT_CMD_LOOT){
            /* LOOT-STACK-TAKEN-ONE-BY-ONE-76: count N ITEM; CORPSE-DISPOSE-MISSING-65: dispose */
            if(same(w,"dispose")){
                if(o->dispose){say(why,size,"dispose is given once");return 0;}
                o->dispose=1;continue;
            }
            if(same(w,"count")){
                if(i+2>=argc || !whole(argv[i+1],&n) || n<1 || n>AW_FIGHT_COUNT_MAX){
                    say(why,size,"count takes a number from 1 to 999999 and an item id");return 0;}
                if(same(argv[i+2],"dispose") || same(argv[i+2],"count")){say(why,size,"count N needs an item id after it");
                                                                         return 0;}
                if(!item_word(o,argv[i+2],why,size))return 0;
                o->count[o->items-1]=n;i+=2;continue;
            }
            if(!item_word(o,w,why,size))return 0;
            continue;
        }
        if(same(w,"limit")){
            if(i+1>=argc || !whole(argv[i+1],&n) || n<5 || n>3600){say(why,size,"limit takes 5 to 3600 seconds");return 0;}
            o->limit=(float)n;i++;taking=0;continue;
        }
        if(same(w,"noloot")){noloot=1;taking=0;continue;}
        if(same(w,"take")){taking=1;continue;}
        if(taking){if(!item_word(o,w,why,size))return 0;continue;}
        if(why && size>0)snprintf(why,(size_t)size,"%s: expected take ITEM, noloot or limit SECONDS",w);
        return 0;
    }
    if(taking && !o->items){say(why,size,"take needs at least one item id");return 0;}
    if(noloot && o->items){say(why,size,"noloot and take cannot go together");return 0;}
    if(noloot)o->loot=AW_FIGHT_LOOT_NONE;
    return 1;
}

int AW_FightHealArgs(int argc,char **argv,int *percent,int *how,char *why,int size){
    char w[16];size_t k;long n;
    say(why,size,"");*how=AW_HEAL_POTION;
    if(argc<1)return AW_HEAL_CMD_STATUS;
    if(same(argv[0],"off") || same(argv[0],"status")){
        if(argc>1){say(why,size,"off and status take no other word");return -1;}
        return same(argv[0],"off")?AW_HEAL_CMD_OFF:AW_HEAL_CMD_STATUS;
    }
    /* 25 or 25% */
    k=strlen(argv[0]);
    if(k>=sizeof(w)){say(why,size,"the share is 1 to 100 (percent of the maximum health)");return -1;}
    strcpy(w,argv[0]);
    if(k>1 && w[k-1]=='%')w[k-1]=0;
    if(!whole(w,&n) || n<1 || n>100){say(why,size,"the share is 1 to 100 (percent of the maximum health)");return -1;}
    *percent=(int)n;
    if(argc>=2){
        if(same(argv[1],"potion"))*how=AW_HEAL_POTION;
        else if(same(argv[1],"spell"))*how=AW_HEAL_SPELL;
        else if(same(argv[1],"any"))*how=AW_HEAL_ANY;
        else{
            if(why && size>0)snprintf(why,(size_t)size,"%s: expected potion, spell or any",argv[1]);
            return -1;
        }
    }
    if(argc>2){say(why,size,"at most the share and potion, spell or any");return -1;}
    return AW_HEAL_CMD_SET;
}
const char *AW_FightHealHowWord(int how){
    return how==AW_HEAL_SPELL?"spell":how==AW_HEAL_ANY?"any":"potion";
}

/* dbg smite (ROUTE-WALK-DEBUG-ASSIST-77; aw_fight.h): on [RADIUS] / off / status, the radius as fightallhostiles' */
int AW_SmiteArgs(int argc,char **argv,float *radius,char *why,int size){
    long n;
    say(why,size,"");*radius=AW_SMITE_RADIUS;
    if(argc<1)return AW_SMITE_STATUS;
    if(same(argv[0],"off") || same(argv[0],"status")){
        if(argc>1){say(why,size,"off and status take no other word");return -1;}
        return same(argv[0],"off")?AW_SMITE_OFF:AW_SMITE_STATUS;
    }
    if(!same(argv[0],"on")){
        if(why && size>0)snprintf(why,(size_t)size,"%s: expected on, off or status",argv[0]);
        return -1;
    }
    if(argc>2){say(why,size,"on takes at most a radius");return -1;}
    if(argc==2){
        if(!whole(argv[1],&n) || n<64 || n>16384){say(why,size,"the radius is 64 to 16384 map units");return -1;}
        *radius=(float)n;
    }
    return AW_SMITE_ON;
}
int AW_SmiteDue(int state,int fights,float gap,float radius){
    return state==1 && fights && gap<=radius;
}
/* dbg autorest (PLAYTHROUGH-HEALTH-CHECK-REST-77; aw_fight.h): on / off / status */
int AW_AutorestArgs(int argc,char **argv,char *why,int size){
    say(why,size,"");
    if(argc<1)return AW_AUTOREST_CMD_STATUS;
    if(argc>1){say(why,size,"one word: on, off or status");return -1;}
    if(same(argv[0],"on"))return AW_AUTOREST_CMD_ON;
    if(same(argv[0],"off"))return AW_AUTOREST_CMD_OFF;
    if(same(argv[0],"status"))return AW_AUTOREST_CMD_STATUS;
    if(why && size>0)snprintf(why,(size_t)size,"%s: expected on, off or status",argv[0]);
    return -1;
}
/* a fight now leads to FIGHT from every state but a rest whose hours run (the rest window holds the world); the player's
 * death ends everything; a rest that ended is judged by its fight first (the wilderness roll's creature), then, once the
 * game has the keys again (a level-up box closed, its new maximum in), by his LIVE health against its current maximum
 * (round 2, the review of ec750c5199: before, every hour passed counted as healed, and a modified Endurance of 0, whose
 * hour restores no health, reported healed at 60 of 100), then by its progress (all its hours passed and no health
 * back: no rest again), then by the tries. In IDLE a recovery that could not heal him is healed once his health is at
 * its maximum by his own means */
int AW_AutorestStep(int state,const aw_autorest_view_t *v,int *act){
    *act=AW_AUTOREST_NONE;
    if(v->dead){
        if(state!=AW_AUTOREST_IDLE)*act=AW_AUTOREST_DIED;
        return AW_AUTOREST_IDLE;
    }
    if(state==AW_AUTOREST_RESTING){
        if(v->resting)return state;
        if(v->fighting){*act=AW_AUTOREST_FOUGHT;return AW_AUTOREST_FIGHT;}
        if(!v->keys)return state;   /* the level-up box after a full rest: judged with its numbers in */
        if(!v->injured){*act=AW_AUTOREST_HEALED;return AW_AUTOREST_IDLE;}
        if(v->full && !(v->health_now>v->health_at_ask)){*act=AW_AUTOREST_NO_PROGRESS;return AW_AUTOREST_IDLE;}
        if(v->tries>=AW_AUTOREST_TRIES){*act=AW_AUTOREST_GIVE_UP;return AW_AUTOREST_IDLE;}
        *act=AW_AUTOREST_AGAIN;return AW_AUTOREST_DUE;
    }
    if(state==AW_AUTOREST_FIGHT){
        if(v->fighting || v->quiet<AW_AUTOREST_SETTLE)return state;
        *act=AW_AUTOREST_OVER;return AW_AUTOREST_DUE;
    }
    if(v->fighting){*act=AW_AUTOREST_FOUGHT;return AW_AUTOREST_FIGHT;}
    if(state==AW_AUTOREST_DUE){
        if(v->ready)*act=AW_AUTOREST_ASK;
        return state;
    }
    if(state==AW_AUTOREST_WAITING){
        if(v->waited>AW_AUTOREST_WAIT){*act=AW_AUTOREST_GIVE_UP;return AW_AUTOREST_IDLE;}
        if(!v->near && v->ready)*act=AW_AUTOREST_ASK;
        return state;
    }
    if(v->end==AW_AUTOREST_END_BLOCKED && !v->injured)*act=AW_AUTOREST_RECOVERED;
    return AW_AUTOREST_IDLE;
}
int AW_AutorestEnd(int end,int act){
    switch(act){
    case AW_AUTOREST_FOUGHT:return AW_AUTOREST_END_OPEN;
    case AW_AUTOREST_HEALED:case AW_AUTOREST_RECOVERED:return AW_AUTOREST_END_HEALED;
    case AW_AUTOREST_GIVE_UP:case AW_AUTOREST_NO_PROGRESS:case AW_AUTOREST_DIED:return AW_AUTOREST_END_BLOCKED;
    default:return end;
    }
}
int AW_AutorestAsked(int result,int *end){
    switch(result){
    case AW_REST_HEALED_STARTED:*end=AW_AUTOREST_END_OPEN;return AW_AUTOREST_RESTING;
    case AW_REST_HEALED_ENEMIES:*end=AW_AUTOREST_END_OPEN;return AW_AUTOREST_WAITING;
    case AW_REST_HEALED_FULL:*end=AW_AUTOREST_END_HEALED;return AW_AUTOREST_IDLE;
    default:*end=AW_AUTOREST_END_BLOCKED;return AW_AUTOREST_IDLE;   /* only Wait offered, the water, the air, no game */
    }
}
int AW_AutorestFailedKept(int failed,int act,int injured){
    if(!failed || !injured)return 0;   /* healed: by the rest, by his own means */
    return act!=AW_AUTOREST_FOUGHT && act!=AW_AUTOREST_DIED;   /* a new fight: a new recovery; died: none */
}
int AW_AutorestOutcome(int on,int state,int fighting,int end){
    if(!on)return AW_AUTOREST_RECOVERY_NONE;
    if(state==AW_AUTOREST_FIGHT && fighting)return AW_AUTOREST_RECOVERY_FIGHTING;
    if(state!=AW_AUTOREST_IDLE)return AW_AUTOREST_RECOVERY_PENDING;   /* settling, due, resting, waiting for enemies */
    if(end==AW_AUTOREST_END_HEALED)return AW_AUTOREST_RECOVERY_HEALED;
    if(end==AW_AUTOREST_END_BLOCKED)return AW_AUTOREST_RECOVERY_BLOCKED;
    return AW_AUTOREST_RECOVERY_NONE;
}
const char *AW_AutorestStateWord(int state){
    static const char *const words[5]={"idle","fighting","rest due","resting","waiting for the enemies near to go"};
    return state>=0 && state<5?words[state]:"idle";
}
const char *AW_AutorestRecoveryWord(int recovery){
    static const char *const words[5]={"none","a fight on","under way","healed","blocked"};
    return recovery>=0 && recovery<5?words[recovery]:"none";
}
float AW_FightHealTotal(int magnitude_min,int magnitude_max,int duration){
    float mid=(float)(magnitude_min+magnitude_max)*.5f;
    return mid*(float)(duration<1?1:duration);
}
int AW_FightHealPick(const float *total,int n,float missing){
    int i,enough=-1,strongest=-1;
    for(i=0;i<n;i++){
        if(strongest<0 || total[i]>total[strongest])strongest=i;
        if(total[i]>=missing && (enough<0 || total[i]<total[enough]))enough=i;
    }
    return enough>=0?enough:strongest;
}
int AW_FightHealDue(float health,float maximum,int percent,int restore_running,int falling,float since){
    if(!(health>0) || !(maximum>0) || percent<1)return 0;
    if(health>maximum*(float)percent/100.0f)return 0;
    if(since<AW_FIGHT_HEAL_GAP)return 0;
    if(restore_running && !falling)return 0;
    return 1;
}

float AW_FightAngleError(float a,float b){
    double d=fmod((double)a-(double)b,360.0);
    if(d>180)d-=360;
    if(d<-180)d+=360;
    return (float)d;
}
float AW_FightTurn(float current,float wanted,float step){
    float e=AW_FightAngleError(wanted,current);
    double r;
    if(step<0)step=0;
    if(e>step)e=step;
    if(e<-step)e=-step;
    r=fmod((double)current+(double)e,360.0);
    if(r<0)r+=360;
    return (float)r;
}
int AW_FightSwingMove(int swings,signed char *forward,signed char *side){
    int k=swings%3;
    if(k<0)k+=3;
    *forward=0;*side=0;
    if(k==1){*side=(signed char)((swings/3)%2?1:-1);return 1;}   /* slash: strafing, left and right in turn */
    if(k==2){*forward=1;return 2;}                               /* thrust: forward */
    return 0;                                                    /* chop: standing */
}
static const char *const phase_words[AW_FIGHT_PHASES]={"readying the weapon","turning to it","approaching",
    "sidestepping","stepping back","blocking","striking","swinging","letting go of the button",
    "aiming (the crosshair is not on it)","walking round it (something is in the line)",
    "knocked down (waiting to get up)","waiting at the edge (no floor that way)"};
const char *AW_FightPhaseWord(int phase){return phase>=0 && phase<AW_FIGHT_PHASES?phase_words[phase]:"unknown";}
const char *AW_FightPhaseText(char *out,int size,int phase,int by,const char *name){
    const char *doing=phase==AW_FIGHT_PHASE_AIM?"aiming":phase==AW_FIGHT_PHASE_ROUND?"walking round it":NULL;
    if(!doing || !by)snprintf(out,(size_t)size,"%s",AW_FightPhaseWord(phase));
    else if(by<0)snprintf(out,(size_t)size,"%s (the blow finds no one)",doing);
    else snprintf(out,(size_t)size,"%s (%s, entity %d, holds the swing)",doing,name?name:"an actor",by);
    return out;
}
/* the walk round the target for a clear line: the line's way, which the walk turns back (AW_FightArcStep,
 * FIGHTALL-ALLY-IN-LINE-STALL-74) */
static signed char line_side(const aw_fight_view_t *v){return (signed char)(v->line_way<0?-1:1);}
void AW_FightDecide(const aw_fight_view_t *v,aw_fight_move_t *m){
    float yaw=v->yaw_error<0?-v->yaw_error:v->yaw_error,pitch=v->pitch_error<0?-v->pitch_error:v->pitch_error;
    memset(m,0,sizeof(*m));
    /* knocked down or paralysed: nothing pressed or held until the player is up (aw_fight.h aw_fight_view_t down) */
    if(v->down){m->phase=AW_FIGHT_PHASE_DOWN;return;}
    /* a swing under way: the button held to its hit (a held button is a full-strength blow), standing (its attack was
     * read at its start); a target that steps out of reach is followed */
    if(v->hands==3){
        m->attack=1;m->phase=AW_FIGHT_PHASE_SWING;
        if(v->gap>v->reach && yaw<AW_FIGHT_FACE_MOVE)m->forward=1;
        return;
    }
    /* the weapon stance: Hands (F) when it is not wanted or the magic is up; the hands rising or going down are
     * waited for; the turn and the walk go on meanwhile */
    if(!v->hands_up || v->magic_ready){m->ready=1;m->phase=AW_FIGHT_PHASE_READY;}
    else if(v->hands!=2)m->phase=AW_FIGHT_PHASE_READY;
    else m->phase=AW_FIGHT_PHASE_WAIT;
    if(yaw>=AW_FIGHT_FACE_MOVE){if(m->phase==AW_FIGHT_PHASE_WAIT)m->phase=AW_FIGHT_PHASE_TURN;return;}
    /* out of reach after every third swing, for a moment, then in again */
    if(v->swings>0 && v->swings%3==0 && v->since_swing<AW_FIGHT_STEP_BACK && v->gap<v->reach*1.2f){
        m->forward=-1;if(m->phase==AW_FIGHT_PHASE_WAIT)m->phase=AW_FIGHT_PHASE_BACK;
        return;
    }
    if(v->gap>v->reach*AW_FIGHT_IN_REACH){
        m->forward=1;
        /* FIGHTALL-ALLY-IN-LINE-STALL-74: the line to it still blocked (the walk round it took the target out of the
         * strike's share of the reach): the walk in goes on round it, the same way */
        if(v->off_target>=AW_FIGHT_STALL)m->side=line_side(v);
        else if(v->stalled>=AW_FIGHT_STALL)m->side=(signed char)(((int)(v->stalled/AW_FIGHT_STALL))%2?1:-1);
        if(m->phase==AW_FIGHT_PHASE_WAIT)m->phase=m->side?AW_FIGHT_PHASE_UNSTICK:AW_FIGHT_PHASE_APPROACH;
        /* FIGHT-WALKS-AT-ARCHER-79 (aw_fight.h AW_FIGHT_RUN_STOP) */
        m->run=v->from_afar && !m->side && v->gap>v->reach+AW_FIGHT_RUN_STOP;
        return;
    }
    if(m->phase!=AW_FIGHT_PHASE_WAIT)return;   /* in reach, the weapon not up yet */
    /* the button let go once after a swing: a held button never swings again */
    if(v->attack_held)return;
    /* its blow coming and a Block button that blocks it: held. A shot or a spell from afar is never blocked (aw_combat.c), so
     * the swing goes on under it (FIGHT-HOLDS-BLOW-FOR-AUTO-BLOCK-79) */
    if(v->enemy_winding && v->shield && !v->from_afar){m->block=1;m->phase=AW_FIGHT_PHASE_BLOCK;return;}
    if(yaw>AW_FIGHT_FACE_STRIKE || pitch>2*AW_FIGHT_FACE_STRIKE){
        m->phase=AW_FIGHT_PHASE_TURN;
        if(v->off_target>=AW_FIGHT_STALL)m->side=line_side(v);   /* the walk round it goes on as it turns */
        return;
    }
    /* turned to it, but the line holds something else (a post, another actor: the crosshair's pick or the blow's rule):
     * no swing into it; once it lasts, the walk round the target (FIGHTALL-ALLY-IN-LINE-STALL-74): a step to the line's
     * way with the view held on it, the gap kept between AW_FIGHT_ROUND_NEAR and AW_FIGHT_ROUND_FAR of the reach, until
     * the line clears (the way turned back by AW_FightArcStep). Before v0.0.75 it stepped aside one way only and walked
     * in to half the reach: a follower moving with the player and a closed way both kept the line blocked. */
    if(v->off_target>0){
        m->phase=AW_FIGHT_PHASE_AIM;
        if(v->off_target>=AW_FIGHT_STALL){
            m->phase=AW_FIGHT_PHASE_ROUND;
            m->side=line_side(v);
            if(v->gap>v->reach*AW_FIGHT_ROUND_FAR)m->forward=1;
            else if(v->gap<v->reach*AW_FIGHT_ROUND_NEAR)m->forward=-1;
        }
        return;
    }
    AW_FightSwingMove(v->swings,&m->forward,&m->side);
    m->attack=1;m->phase=AW_FIGHT_PHASE_STRIKE;
}
/* DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78 (aw_fight.h) */
float AW_FightEdgeLook(float speed,float dt){
    float look;
    if(speed<0)speed=0;
    if(!(dt>0))dt=0;
    look=4+2*speed*dt+speed*speed/(2*AW_FIGHT_EDGE_SLOW);
    return look<AW_FIGHT_EDGE_NEAR?AW_FIGHT_EDGE_NEAR:look>AW_FIGHT_EDGE_FAR?AW_FIGHT_EDGE_FAR:look;
}
float AW_FightEdgePlace(float look,float step,int k,int n){
    if(step<1)step=1;
    if(!k)return step<look/(float)n?step:0;
    return look*(float)k/(float)n;
}
int AW_FightKeepOff(aw_fight_move_t *m,aw_fight_edge_t edge,void *context){
    int f=m->forward,s=m->side;
    if(!f && !s)return 0;
    /* stuck and stepping aside with the edge right before him: the edge holds him, nothing in his way, and the step aside only
     * walks him along it, onto whatever slope it has there: he waits */
    if(f && s && m->phase==AW_FIGHT_PHASE_UNSTICK && edge(context,f,0)){
        m->forward=m->side=0;m->phase=AW_FIGHT_PHASE_EDGE;
        return AW_FIGHT_KEPT_FORWARD|AW_FIGHT_KEPT_SIDE;
    }
    if(!edge(context,f,s))return 0;
    m->run=0;   /* at an edge nobody runs */
    if(f && s){
        if(!edge(context,f,0)){m->side=0;return AW_FIGHT_KEPT_SIDE;}
        if(!edge(context,0,s)){m->forward=0;return AW_FIGHT_KEPT_FORWARD;}
    }
    m->forward=m->side=0;
    if(m->phase==AW_FIGHT_PHASE_APPROACH || m->phase==AW_FIGHT_PHASE_UNSTICK)m->phase=AW_FIGHT_PHASE_EDGE;
    return (f?AW_FIGHT_KEPT_FORWARD:0)|(s?AW_FIGHT_KEPT_SIDE:0);
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74 (aw_fight.h aw_fight_line_t); FIGHTALL-ALLY-IN-LINE-STALL-74: the stretches add up until the
 * target is hurt. Before, a clear read and the target stepping past the reach each set the whole line back to nothing. */
float AW_FightLineStep(aw_fight_line_t *l,double now,int read,int blocked,int away,const float *target,float reach){
    if(l->on){                                       /* the stretch going: its time into the total */
        if(now>l->at)l->held+=(float)(now-l->at);
        l->at=now;
        if(reach>0){
            float dx=target[0]-l->spot[0],dy=target[1]-l->spot[1];
            if(dx*dx+dy*dy>reach*reach)l->on=0;      /* the target went elsewhere: a new stretch, the total kept */
        }
    }
    if(read && !blocked){l->on=0;return 0;}          /* clear: a strike may go; the total and the walk's tries kept */
    if(read && !l->on){
        l->on=1;l->since=l->at=now;l->spot[0]=target[0];l->spot[1]=target[1];
        if(!l->round)l->way=away<0?-1:1;             /* the walk round, once begun, keeps its way ... */
        else l->round=2;                             /* ... and takes its bearing afresh (AW_FightArcStep) */
    }
    if(!l->on)return 0;
    return l->held>.001f?l->held:.001f;
}
void AW_FightLineHurt(aw_fight_line_t *l){memset(l,0,sizeof(*l));}
/* FIGHTALL-ALLY-IN-LINE-STALL-74 (aw_fight.h) */
int AW_FightLineVerdict(int pick,int blow){
    int pick_ok=pick==AW_FIGHT_HOLDS_TARGET || pick==AW_FIGHT_HOLDS_FOE,blow_ok=blow==AW_FIGHT_HOLDS_TARGET || blow==AW_FIGHT_HOLDS_FOE;
    if(!pick_ok || !blow_ok)return AW_FIGHT_LINE_BLOCKED;   /* an ally, a bystander, the world or no one in it */
    return pick==AW_FIGHT_HOLDS_FOE || blow==AW_FIGHT_HOLDS_FOE?AW_FIGHT_LINE_FOE:AW_FIGHT_LINE_CLEAR;
}
int AW_FightLineAway(const float *from,const float *to,const float *in_way){
    float fx,fy,dx,dy;
    if(!in_way)return 0;
    fx=to[0]-from[0];fy=to[1]-from[1];dx=in_way[0]-from[0];dy=in_way[1]-from[1];
    /* the right of the line from FROM to TO is (fy, -fx): Quake's AngleVectors, right = (sin yaw, -cos yaw) */
    return dx*fy-dy*fx>0?-1:1;
}
/* FIGHTALL-ALLY-IN-LINE-STALL-74: the walk round the target (aw_fight.h). A step to the right with the view on the
 * target moves the fighter anticlockwise round it (the right of the view, (sin yaw, -cos yaw), is a quarter turn
 * anticlockwise from the target's bearing to him), so his bearing from the target grows: the way times the change of
 * the bearing is the walk round, frame by frame, however far round it goes. */
int AW_FightArcStep(aw_fight_line_t *l,const float *fighter,const float *target,float dt,int walking){
    float bearing,step;
    if(!l->on)return 0;
    bearing=(float)(atan2((double)(fighter[1]-target[1]),(double)(fighter[0]-target[0]))*57.29577951308232);
    if(l->way!=-1)l->way=1;
    if(!l->round){                                   /* the walk starts here */
        l->round=1;l->turns=0;l->bearing=bearing;l->walked=l->best=l->still=l->played=0;
        return l->way;
    }
    /* resumed in a new stretch (the line read clear in between): its way and tries kept, its bearing from here */
    if(l->round!=1){l->round=1;l->bearing=bearing;return l->way;}
    step=AW_FightAngleError(bearing,l->bearing)*(float)l->way;
    l->bearing=bearing;
    if(!walking || !(dt>0))return l->way;           /* a frame not walking round (a swing, a turn) is not judged */
    l->walked+=step;l->played+=dt;
    if(l->walked>l->best+AW_FIGHT_ROUND_GAIN){l->best=l->walked;l->still=0;}
    else l->still+=dt;
    if(l->played>=AW_FIGHT_ROUND_TIME)return 0;
    if(l->still>=AW_FIGHT_ROUND_STUCK || l->walked>=AW_FIGHT_ROUND_SPAN){
        if(l->turns>=AW_FIGHT_ROUND_TURNS)return 0;
        l->way=-l->way;l->turns++;l->walked=l->best=l->still=0;   /* the other way, from here */
    }
    return l->way;
}
/* DBG-NPCLOOT-BODY-NOT-OPENED-76: the body's search (aw_fight.h) */
static const char *const focus_words[AW_FIGHT_FOCUSES]={"nothing within its reach","the body",
    "another person or creature","an item, plant or object","a door"};
const char *AW_FightBodyFocusWord(int focus){return focus>=0 && focus<AW_FIGHT_FOCUSES?focus_words[focus]:"unknown";}
static const char *const body_words[AW_FIGHT_BODY_PHASES]={"turning to it","walking to it","walking round it",
    "settling the view on it","the use key","not reached","the use key's focus not on it"};
const char *AW_FightBodyWord(int phase){return phase>=0 && phase<AW_FIGHT_BODY_PHASES?body_words[phase]:"unknown";}
/* the walk round the body begins: its way first away from what is in the way */
static int body_round_begin(aw_fight_body_t *b,const aw_fight_body_view_t *v){
    memset(&b->round,0,sizeof(b->round));
    b->round.on=1;b->round.way=v->away<0?-1:1;b->rounds++;
    return AW_FightArcStep(&b->round,v->fighter,v->body,0,0);   /* its first step: the bearing taken, the way given */
}
static int body_round(aw_fight_body_t *b,const aw_fight_body_view_t *v,aw_fight_move_t *m,int way){
    if(!way){
        m->forward=m->side=0;
        return m->phase=v->dist>v->reach?AW_FIGHT_BODY_UNREACHED:AW_FIGHT_BODY_UNAIMED;
    }
    m->side=(signed char)way;
    if(v->dist>v->reach*AW_FIGHT_BODY_ROUND_FAR)m->forward=1;
    return m->phase=AW_FIGHT_BODY_ROUND;
}
int AW_FightBodyStep(aw_fight_body_t *b,const aw_fight_body_view_t *v,aw_fight_move_t *m){
    float yaw=v->yaw_error<0?-v->yaw_error:v->yaw_error,pitch=v->pitch_error<0?-v->pitch_error:v->pitch_error;
    float dt=v->dt>0?v->dt:0;int settled=yaw<=AW_FIGHT_BODY_FACE && pitch<=AW_FIGHT_BODY_FACE;
    memset(m,0,sizeof(*m));
    if(!b->on){b->on=1;b->best=v->flat;b->stalled=b->aimed=0;}
    /* the focus on the body: the player stands, the view settles, then the use key (the player's "Search") */
    if(v->focus==AW_FIGHT_FOCUS_BODY){
        b->aimed=0;
        return m->phase=settled?AW_FIGHT_BODY_USE:AW_FIGHT_BODY_SETTLE;
    }
    /* the walk round, once begun, until the focus holds the body or its tries are used (a frame turning is not
     * judged) */
    if(b->round.on){
        if(yaw>=AW_FIGHT_FACE_MOVE)return m->phase=AW_FIGHT_BODY_TURN;
        return body_round(b,v,m,AW_FightArcStep(&b->round,v->fighter,v->body,dt,v->walked));
    }
    /* standing over it, the focus elsewhere: a moment for the view to settle and the focus to come, then the walk
     * round (a view that cannot settle, a body right under the eye, is walked away from the same way) */
    if(v->flat<=AW_FIGHT_BODY_OVER){
        b->aimed+=dt;
        if(b->aimed<AW_FIGHT_BODY_AIM_WAIT)return m->phase=AW_FIGHT_BODY_SETTLE;
        return body_round(b,v,m,body_round_begin(b,v));
    }
    if(yaw>=AW_FIGHT_FACE_MOVE)return m->phase=AW_FIGHT_BODY_TURN;
    /* the walk in: one that does not close in begins the walk round */
    if(v->flat<b->best-AW_FIGHT_BODY_GAIN){b->best=v->flat;b->stalled=0;}
    else if(v->walked)b->stalled+=dt;
    if(b->stalled<AW_FIGHT_STALL){m->forward=1;return m->phase=AW_FIGHT_BODY_WALK;}
    return body_round(b,v,m,body_round_begin(b,v));
}
int AW_FightRoundWords(char *out,int size,const aw_fight_line_t *l){
    if(l && l->round)return snprintf(out,(size_t)size,"the walk round it went %s last, turned back %d time%s, %.1f s of play",
                                     l->way<0?"left":"right",l->turns,l->turns==1?"":"s",l->played);
    return snprintf(out,(size_t)size,"the walk round it had not started");
}
int AW_FightBodyWhyLine(char *out,int size,const aw_fight_body_why_t *w){
    char round[96];
    AW_FightRoundWords(round,sizeof(round),w->round);
    return snprintf(out,(size_t)size,"dbg %s: %s (reference %lu): %s; the player at %s; the aim point (the middle of the "
                    "body's use box) %ld %ld %ld, %.0f units from the eye (%.0f flat), the use key's reach %.0f; %s",
                    w->command,w->who,w->reference,w->reason,w->place?w->place:"no place",(long)w->aim[0],
                    (long)w->aim[1],(long)w->aim[2],w->dist,w->flat,w->reach,round);
}
/* the one aim rule (aw_aimpoint_rules.c, AIM-LEVEL-WALK-CENTRE-MASS-74) with what a box tells */
float AW_FightAimHeight(int creature,float feet,float top,int body_known,float body_middle){
    aw_aimpoint_in_t in;aw_aimpoint_t a;
    memset(&in,0,sizeof(in));
    if(top<feet){float t=top;top=feet;feet=t;}
    in.kind=creature?AW_AIMPOINT_CREATURE:AW_AIMPOINT_PERSON;
    in.origin[2]=feet;in.zmin=0;in.zmax=top-feet;   /* the box from the feet up */
    in.frame_known=body_known;in.frame_centre[2]=body_middle;
    AW_AimPointRule(&in,&a);
    return a.point[2];
}
int AW_FightNoSwing(int presses,float seconds){
    return presses>=AW_FIGHT_NO_SWING_PRESSES && seconds>=AW_FIGHT_NO_SWING_TIME;
}
int AW_FightDownTooLong(float seconds){return seconds>=AW_FIGHT_DOWN_LIMIT;}
int AW_FightAllyNear(const float to[2],const float forward[2],float radius,float half,float reach,float margin){
    float f=to[0]*forward[0]+to[1]*forward[1],s=to[0]*forward[1]-to[1]*forward[0],d=(float)sqrt(to[0]*to[0]+to[1]*to[1]);
    if(!(margin>0))margin=0;
    if(margin>AW_FIGHT_ALLY_MARGIN)margin=AW_FIGHT_ALLY_MARGIN;
    if(s<0)s=-s;
    if(d-radius-half>reach+margin)return 0;            /* too far to come into reach before the hit */
    if(f<-(radius+margin))return 0;                     /* behind the player, too far to come round in front */
    return s-radius<=AW_FIGHT_COLUMN_SLACK+margin;      /* in the crosshair's column, or near it */
}
int AW_FightBehindFoe(float gap,float margin,float foe_gap,float foe_margin){
    if(!(margin>0))margin=0;
    if(margin>AW_FIGHT_ALLY_MARGIN)margin=AW_FIGHT_ALLY_MARGIN;
    if(!(foe_margin>0))foe_margin=0;
    return gap-margin>foe_gap+foe_margin+AW_FIGHT_BEHIND_SLACK;
}
/* The arcsine in degrees of S (clamped to -1..1) through atan2 and sqrt: the libm asin reaches __ieee754_asin, whose
 * instructions the 68040 does not implement (the engine build's FPU check refused it, gate 18120 of the v0.0.75-dev3
 * line, 2026-12-18); atan2, as AW_FightTurnOff already used, passes that check. */
float AW_FightAsinDeg(float s){
    if(s>=1)return 90;
    if(s<=-1)return -90;
    return (float)(atan2(s,sqrt(1.0-(double)s*s))*57.29578);
}
float AW_FightTurnOff(const float to[2],float yaw,float radius,float cone_deg){
    float d=(float)sqrt(to[0]*to[0]+to[1]*to[1]),bearing=(float)(atan2(to[1],to[0])*57.29578),wide,off;
    wide=d>radius?AW_FightAsinDeg(radius/d):90;
    off=cone_deg+wide+5;
    /* her side of the view: left (bearing above the heading) turns the view right, and the other way */
    yaw=AW_FightAngleError(bearing,yaw)>=0?bearing-off:bearing+off;
    while(yaw<0)yaw+=360;
    while(yaw>=360)yaw-=360;
    return yaw;
}
static const char *const hands_words[5]={"down","drawing","ready","swinging","lowering"};
const char *AW_FightHandsWord(int hands){return hands>=0 && hands<5?hands_words[hands]:"unknown";}
int AW_FightTraceLine(char *out,int size,const char *command,float seconds,int phase,const aw_fight_view_t *v,
                      const aw_fight_trace_t *t){
    char pick[96],doing[112];
    if(t->pick<0)strcpy(pick,"not read");
    else if(!t->pick)strcpy(pick,"on the world");
    else if(t->pick==t->target_edict && t->blow>0)
        snprintf(pick,sizeof(pick),"on it (entity %d), but the blow finds entity %d first",t->pick,t->blow);
    else if(t->pick==t->target_edict && t->blow<0)
        snprintf(pick,sizeof(pick),"on it (entity %d), but the blow finds no one",t->pick);
    else if(t->pick==t->target_edict)snprintf(pick,sizeof(pick),"on it (entity %d)",t->pick);
    else snprintf(pick,sizeof(pick),"on entity %d, not it",t->pick);
    return snprintf(out,(size_t)size,"dbg %s: trace %.1f s: %s; gap %.1f, reach %.1f; target at %.1f %.1f %.1f, aim %.1f "
                    "%.1f %.1f (%s); yaw error %.1f, pitch error %.1f; crosshair %s; hands %s, goal %s, magic %s; held %s; "
                    "swings %d, presses without a swing %d",command,seconds,
                    AW_FightPhaseText(doing,sizeof(doing),phase,t->by,t->by_name),v->gap,v->reach,
                    t->target[0],t->target[1],t->target[2],t->aim[0],t->aim[1],t->aim[2],t->aim_kind?t->aim_kind:"?",
                    v->yaw_error,v->pitch_error,pick,AW_FightHandsWord(v->hands),v->hands_up?"up":"down",
                    v->magic_ready?"up":"down",t->held && t->held[0]?t->held:"none",v->swings,t->presses);
}

/* ---- the stance (DBG-READY-STANCE-73) ---- */
static const char *const stance_words[AW_STANCES]={"none","weapon","fists","magic","moving"};
const char *AW_StanceWord(int stance){return stance>=0 && stance<AW_STANCES?stance_words[stance]:"unknown";}
int AW_StanceOf(int state,int goal,int magic,int weapon){
    if(state==0 && !goal)return AW_STANCE_NONE;
    if(state!=2 || !goal)return AW_STANCE_MOVING;
    if(magic)return AW_STANCE_MAGIC;
    return weapon?AW_STANCE_WEAPON:AW_STANCE_FISTS;
}
int AW_StanceStep(const aw_stance_view_t *v,char *why,int size){
    int now=AW_StanceOf(v->state,v->goal,v->magic,v->weapon),kept=v->kept && !v->loadout,done;
    say(why,size,"");
    if(v->want<AW_STANCE_NONE || v->want>AW_STANCE_MAGIC){say(why,size,"no such stance");return AW_STANCE_FAILED;}
    /* DBG-FIGHT-FISTS-WEAPON-CARRIED-76: the inventory window's equip refused the weapon to put on: failed at once, with
     * its reason (never the hands raised as the fists instead) */
    if(v->refused){
        if(why && size>0)snprintf(why,(size_t)size,v->chosen?"the best carried weapon, %s, could not be equipped: %s":
                                  "the weapon taken off before (%s) could not be put back on: %s",
                                  v->put_on?v->put_on:"?",v->refused);
        return AW_STANCE_FAILED;
    }
    /* reached: the hands still in it; the weapon stance with no weapon equipped is the fists (said so), unless the
     * weapon a fists request took off, or the one a fight chose, is carried: it goes on first */
    done=now==v->want || (v->want==AW_STANCE_WEAPON && now==AW_STANCE_FISTS);
    if(v->want==AW_STANCE_WEAPON && !v->weapon && kept)done=0;
    if(done)return AW_STANCE_DONE;
    if(v->want==AW_STANCE_FISTS && v->weapon && v->loadout){
        say(why,size,"the practice loadout's weapon stays in the hand (dbg combat loadout off or the fists loadout "
            "ends it); nothing was taken off");
        return AW_STANCE_FAILED;
    }
    if(v->waited>=AW_STANCE_GIVE_UP){
        if(why && size>0)snprintf(why,(size_t)size,"the hands did not come to %s in %.0f s of play (%s now, %d presses)",
                                  AW_StanceWord(v->want),(double)AW_STANCE_GIVE_UP,AW_StanceWord(now),v->presses);
        return AW_STANCE_FAILED;
    }
    /* never a press while the hands move, and each press given its time to show */
    if(now==AW_STANCE_MOVING || v->since_press<AW_STANCE_PRESS_GAP)return AW_STANCE_WAIT;
    if(v->presses>=AW_STANCE_PRESSES){
        if(why && size>0)snprintf(why,(size_t)size,"%d presses and the hands stay at %s",v->presses,AW_StanceWord(now));
        return AW_STANCE_FAILED;
    }
    switch(v->want){
    case AW_STANCE_NONE:return now==AW_STANCE_MAGIC?AW_STANCE_PRESS_R:AW_STANCE_PRESS_F;   /* its own key lowers it */
    case AW_STANCE_MAGIC:return AW_STANCE_PRESS_R;          /* from the weapon or none: R (the weapon goes away) */
    case AW_STANCE_WEAPON:return !v->weapon && kept?AW_STANCE_PUT_ON:AW_STANCE_PRESS_F;   /* from none or magic: F */
    default:return v->weapon?AW_STANCE_TAKE_OFF:AW_STANCE_PRESS_F;                         /* the fists */
    }
}
int AW_StanceArgs(int command,int argc,char **argv,int *want,char *why,int size){
    say(why,size,"");*want=AW_STANCE_NONE;
    if(argc<1 || (argc==1 && same(argv[0],"status")))return AW_STANCE_ARG_STATUS;
    if(command==AW_STANCE_CMD_READY && argc==2 && same(argv[0],"log")){
        if(same(argv[1],"on"))return AW_STANCE_ARG_LOG_ON;
        if(same(argv[1],"off"))return AW_STANCE_ARG_LOG_OFF;
        say(why,size,"log takes on or off");return -1;
    }
    if(argc>1){say(why,size,"one word only");return -1;}
    if(command==AW_STANCE_CMD_READY){
        if(same(argv[0],"weapon"))*want=AW_STANCE_WEAPON;
        else if(same(argv[0],"fists"))*want=AW_STANCE_FISTS;
        else if(same(argv[0],"magic"))*want=AW_STANCE_MAGIC;
        else if(same(argv[0],"none"))*want=AW_STANCE_NONE;
        else{
            if(why && size>0)snprintf(why,(size_t)size,"%s: expected weapon, fists, magic, none, status or log on/off",
                                      argv[0]);
            return -1;
        }
        return AW_STANCE_ARG_ASK;
    }
    if(command!=AW_STANCE_CMD_COMBAT && command!=AW_STANCE_CMD_MAGIC){say(why,size,"no such command");return -1;}
    if(same(argv[0],"on")){*want=command==AW_STANCE_CMD_COMBAT?AW_STANCE_WEAPON:AW_STANCE_MAGIC;return AW_STANCE_ARG_ASK;}
    if(same(argv[0],"off")){*want=AW_STANCE_NONE;return AW_STANCE_ARG_ASK;}
    if(why && size>0)snprintf(why,(size_t)size,"%s: expected on, off or status",argv[0]);
    return -1;
}

/* ---- the weapon a fight readies (DBG-FIGHT-FISTS-WEAPON-CARRIED-76; aw_fight.h) ---- */
/* aw_combat_rules.c: the original's rating of a carried weapon (weaponpriority.cpp rateWeapon); declared where it is
 * used, as aw_combat.c does */
float AW_CombatRateWeapon(const aw_combat_settings_t *s,const aw_fighter_t *actor,const aw_fighter_t *enemy,
                          const aw_item_t *it,int ammo,float arrow,float bolt,float melee_mult,float range_mult,
                          int beyond,int wet,float condition,float resist);
float AW_FightArmRating(const aw_combat_settings_t *s,const aw_fighter_t *player,const aw_fight_arm_t *w){
    aw_item_t it;aw_fighter_t none;int i,d;
    if(!s || !player || !w || w->weapon<1 || w->weapon>9)return 0;       /* melee weapons only */
    memset(&it,0,sizeof(it));memset(&none,0,sizeof(none));           /* NONE: no evasion, no resistance */
    it.kind=AWK_WEAPON;it.type=(unsigned char)(w->weapon-1);it.speed=w->speed;
    for(i=0;i<6;i++){d=w->damage[i];it.damage[i]=(unsigned char)(d<0?0:d>255?255:d);}
    return AW_CombatRateWeapon(s,player,&none,&it,-1,0,0,1,1,0,0,w->condition,0);
}
int AW_FightArmPick(aw_fight_pick_t *k,float rating){
    k->carried++;
    if(!(rating>0))return 0;
    k->rated++;
    if(rating>k->best){k->next=k->best;k->best=rating;return 1;}   /* strictly higher: the first of a tie stays */
    if(rating>k->next){k->next=rating;return 2;}
    return 0;
}
int AW_FightArmLine(char *out,int size,const char *command,const aw_fight_pick_t *k,const char *best,const char *skill,
                    int value,const char *next){
    char then[96];
    if(k->best>0){
        if(k->next>0)snprintf(then,sizeof(then),"; the next %s at %.1f",next && next[0]?next:"?",k->next);
        else then[0]=0;
        snprintf(out,(size_t)size,"dbg %s: weapon: nothing in the right hand; %s, the best of %d weapon%s carried by the "
                 "original's rating (%.1f, %s %d%s): equipped from the inventory, then readied",command,
                 best && best[0]?best:"?",k->carried,k->carried==1?"":"s",k->best,skill?skill:"?",value,then);
        return 1;
    }
    if(!k->carried)snprintf(out,(size_t)size,"dbg %s: weapon: nothing in the right hand and no weapon carried: the fists "
                            "(hand to hand)",command);
    else snprintf(out,(size_t)size,"dbg %s: weapon: nothing in the right hand; %d weapon%s carried, none rated above 0 "
                  "by the original's rule (broken, no skill in it, or not for melee): the fists (hand to hand)",command,
                  k->carried,k->carried==1?"":"s");
    return 0;
}

static const char *const end_words[AW_FIGHT_ENDS]={"going","killed","looted","done","not found here","not dead",
    "not reached","fled","player died","stopped at the limit","stopped (off)","left behind: the place changed",
    "the game never got the keys (the console or a window stayed open)","its body did not open",
    "an item is not on the body","gone from the place","a ranged weapon is readied (the melee moves only)",
    "the attack button gave no swing (the reason line above)","the weapon stance did not come (the reason line above)",
    "the crosshair never came onto it (something stays in the way)",
    "the player stayed knocked down or paralysed (the reason line above)",
    "looted and its body disposed of","its body must stay (Dispose of Corpse refused: the line above)",
    "its body was not reached (the reason line above)",
    "the use key's focus never came onto its body (the reason line above)",
    "its best carried weapon could not be equipped (the weapon line above)"};
const char *AW_FightEndWords(int end){return end>=0 && end<AW_FIGHT_ENDS?end_words[end]:"unknown";}
int AW_FightEndOk(int end){
    return end==AW_FIGHT_KILLED || end==AW_FIGHT_LOOTED || end==AW_FIGHT_DONE || end==AW_FIGHT_DISPOSED;
}

void AW_FightCountsAdd(aw_fight_counts_t *sum,aw_fight_counts_t *last,const aw_fight_counts_t *now){
    aw_fight_counts_t from=*last;
    if(now->swings<from.swings || now->hits<from.hits || now->misses<from.misses || now->blocks<from.blocks ||
       now->dealt<from.dealt || now->taken<from.taken)memset(&from,0,sizeof(from));   /* a new encounter began */
    sum->swings+=now->swings-from.swings;sum->hits+=now->hits-from.hits;sum->misses+=now->misses-from.misses;
    sum->blocks+=now->blocks-from.blocks;sum->dealt+=now->dealt-from.dealt;sum->taken+=now->taken-from.taken;
    *last=*now;
}
int AW_FightResultLine(char *out,int size,const char *command,const char *who,unsigned long reference,int end,
                       float seconds,const aw_fight_counts_t *c,int looted,int kinds,const char *mode){
    char ref[48],loot[80];
    ref[0]=loot[0]=0;
    if(reference)snprintf(ref,sizeof(ref)," (reference %lu)",reference);
    if(looted>=0)snprintf(loot,sizeof(loot),"; looted %d item%s (%d kind%s)",looted,looted==1?"":"s",kinds,
                          kinds==1?"":"s");
    return snprintf(out,(size_t)size,"dbg %s: %s: %s%s %s after %.1f s: %d swings, %d hits, %d misses, %.0f health dealt, "
                    "%.0f taken, %d blocked, %d heals%s; %s",command,AW_FightEndOk(end)?"OK":"FAILED",who,ref,
                    AW_FightEndWords(end),seconds,c->swings,c->hits,c->misses,c->dealt,c->taken,c->blocks,c->heals,loot,
                    mode);
}
int AW_FightSummaryLine(char *out,int size,int end,float seconds,int enemies,int kills,int fails,
                        const aw_fight_counts_t *c,const char *mode){
    return snprintf(out,(size_t)size,"dbg fightallhostiles: %s: %s after %.1f s: %d enem%s, %d killed, %d failed: %d swings, "
                    "%d hits, %d misses, %.0f health dealt, %.0f taken, %d blocked, %d heals; %s",
                    AW_FightEndOk(end)?"OK":"FAILED",AW_FightEndWords(end),seconds,enemies,enemies==1?"y":"ies",kills,
                    fails,c->swings,c->hits,c->misses,c->dealt,c->taken,c->blocks,c->heals,mode);
}
static const char *const compass[8]={"N","NE","E","SE","S","SW","W","NW"};
void AW_FightViewWords(const float *angles,char *out,int size){
    double h=fmod(90.0-(double)angles[1],360.0);
    long heading;
    if(h<0)h+=360;
    heading=(long)h;
    if(heading>=360)heading=0;
    snprintf(out,(size_t)size,"%s %03ld P:%ld",compass[((heading+22)/45)&7],heading,(long)angles[0]);
}
