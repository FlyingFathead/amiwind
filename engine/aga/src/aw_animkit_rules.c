/* SPDX-License-Identifier: GPL-2.0-or-later
 * Animation kit tables and the dbg animkit parser as pure functions
 * (aw_animkit.h, docs/ANIMKIT.md). No engine state: the host test runs them.
 *
 * The group names are Morrowind's own (the skeleton's text keys in
 * base_anim.nif and its creature skeletons; the same list as OpenMW's
 * animation group table). engine: the aw_anim.h group a row plays as
 * (tools/npc_anim.py GROUPS reads that original group), -1 = present in the
 * data, not wired yet.
 */
#include <string.h>
#include "aw_anim.h"
#include "aw_animkit.h"

const aw_animkit_group_t aw_animkit_groups[]={
    {"idle",AW_ANIM_IDLE},{"idle2",-1},{"idle3",-1},{"idle4",-1},{"idle5",-1},{"idle6",-1},{"idle7",-1},
    {"idle8",-1},{"idle9",-1},{"idlehh",AW_ANIM_READY},{"idle1h",-1},{"idle2c",-1},{"idle2w",-1},{"idleswim",AW_ANIM_SWIMIDLE},
    {"idlespell",-1},{"idlecrossbow",-1},{"idlesneak",-1},{"idlestorm",-1},{"torch",-1},
    {"hit1",AW_ANIM_HIT},{"hit2",-1},{"hit3",-1},{"hit4",-1},{"hit5",-1},
    {"swimhit1",-1},{"swimhit2",-1},{"swimhit3",-1},
    {"death1",AW_ANIM_DEATH},{"death2",-1},{"death3",-1},{"death4",-1},{"death5",-1},
    {"deathknockdown",-1},{"deathknockout",-1},{"swimdeath",-1},{"swimdeath2",-1},{"swimdeath3",-1},
    {"knockdown",AW_ANIM_KNOCK},{"knockout",-1},{"swimknockdown",-1},{"swimknockout",-1},
    {"jump",AW_ANIM_JUMP}, /* player takeoff/air hold; land is the second section */
    {"jumphh",AW_ANIM_READYJUMP},
    {"walkforwardhh",AW_ANIM_READYWALK},{"runforwardhh",AW_ANIM_READYRUN},
    {"walkforward",AW_ANIM_WALK},{"walkback",-1},{"walkleft",-1},{"walkright",-1},
    {"turnleft",-1},{"turnright",-1},
    {"runforward",AW_ANIM_RUN},{"runback",-1},{"runleft",-1},{"runright",-1},
    {"sneakforward",-1},{"sneakback",-1},{"sneakleft",-1},{"sneakright",-1},
    {"swimwalkforward",AW_ANIM_SWIM},{"swimwalkback",-1},{"swimwalkleft",-1},{"swimwalkright",-1},
    {"swimrunforward",-1},{"swimrunback",-1},{"swimrunleft",-1},{"swimrunright",-1},
    {"swimturnleft",-1},{"swimturnright",-1},{"spellturnleft",-1},{"spellturnright",-1},
    {"handtohand",AW_ANIM_ATTACK},{"weapononehand",-1},{"weapontwohand",-1},{"weapontwowide",-1},
    {"bowandarrow",-1},{"crossbow",-1},{"throwweapon",-1},{"spellcast",-1},
    {"shield",AW_ANIM_BLOCK},
    {"inventoryhandtohand",-1},{"inventoryweapononehand",-1},{"inventoryweapontwohand",-1},
    {"inventoryweapontwowide",-1},
};
const int aw_animkit_group_count=(int)(sizeof(aw_animkit_groups)/sizeof(aw_animkit_groups[0]));

static int same(const char *a,const char *b) {
    for(;*a && *b;a++,b++){
        int x=*a>='A' && *a<='Z'?*a+32:*a,y=*b>='A' && *b<='Z'?*b+32:*b;
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
int AW_AnimKitFind(const char *name) {
    int i;
    for(i=0;name && i<aw_animkit_group_count;i++)if(same(name,aw_animkit_groups[i].name))return i;
    return -1;
}
int AW_AnimKitEngineGroup(const char *name) {
    int i;
    for(i=0;name && i<AW_ANIM_GROUPS;i++)if(same(name,aw_anim_group_names[i]))return i;
    i=AW_AnimKitFind(name);
    return i<0?-1:aw_animkit_groups[i].engine;
}

static void reason(aw_animkit_cmd_t *out,const char *text) {
    out->kind=AW_ANIMKIT_HELP;
    strncpy(out->name,text,sizeof(out->name)-1);out->name[sizeof(out->name)-1]=0;
}
int AW_AnimKitParse(int argc,const char **argv,aw_animkit_cmd_t *out) {
    const char *w;
    memset(out,0,sizeof(*out));out->group=-1;out->speed=1;
    if(argc<2){out->kind=AW_ANIMKIT_STATUS;return 1;}
    w=argv[1];
    if(same(w,"on") && argc==2){out->kind=AW_ANIMKIT_ON;return 1;}
    if(same(w,"off") && argc==2){out->kind=AW_ANIMKIT_OFF;return 1;}
    if(same(w,"list") && argc==2){out->kind=AW_ANIMKIT_LIST;return 1;}
    if(same(w,"stop") && argc==2){out->kind=AW_ANIMKIT_STOP;return 1;}
    if(same(w,"groups") && argc==2){out->kind=AW_ANIMKIT_GROUPS;return 1;}
    if(same(w,"cycle") && (argc==2 || (argc==3 && same(argv[2],"all")))){
        out->kind=AW_ANIMKIT_CYCLE;out->count=argc==3;return 1;
    }
    if(same(w,"stage") && argc<=3){
        int n=AW_ANIMKIT_STAGE_MAX;const char *q;
        if(argc==3){
            for(n=0,q=argv[2];*q>='0' && *q<='9' && n<100;q++)n=n*10+(*q-'0');
            if(q==argv[2] || *q || n<1 || n>AW_ANIMKIT_STAGE_MAX){reason(out,"stage 1..8");return 0;}
        }
        out->kind=AW_ANIMKIT_STAGE;out->count=n;return 1;
    }
    if(same(w,"play") && argc==3){
        /* a wired name plays its engine group; any other is looked up in the target's animation table */
        if(strlen(argv[2])>=sizeof(out->name) || !argv[2][0]){reason(out,"unknown group");return 0;}
        out->kind=AW_ANIMKIT_PLAY;out->group=AW_AnimKitEngineGroup(argv[2]);
        strcpy(out->name,argv[2]);
        return 1;
    }
    if(same(w,"speed") && argc==3){
        /* Digits only (no strtod: it reaches 68040-unimplemented FPU code): N, N.D, .D in hundredths. */
        const char *q=argv[2];int whole=0,frac=0,scale=100,digits=0;
        while(*q>='0' && *q<='9'){if(whole<100)whole=whole*10+(*q-'0');q++;digits++;}
        if(*q=='.'){q++;while(*q>='0' && *q<='9'){if(scale>1){scale/=10;frac+=(*q-'0')*scale;}q++;digits++;}}
        if(!digits || *q || whole*100+frac<10 || whole*100+frac>400){reason(out,"speed 0.1..4");return 0;}
        out->kind=AW_ANIMKIT_SPEED;out->speed=(float)(whole*100+frac)/100.f;return 1;
    }
    reason(out,"unknown subcommand");
    return 0;
}

int AW_AnimKitSpanFrame(unsigned first,unsigned last,float rate,float *t,float dt,int loop,int *done) {
    int frames=last>=first?(int)(last-first)+1:1,f;float span;
    if(done)*done=0;
    if(!(rate>0))rate=8;
    if(!(dt>=0))dt=0;
    span=(float)frames/rate;
    *t+=dt;
    if(*t>=span){
        if(loop){while(*t>=span)*t-=span;}
        else{*t=span;if(done)*done=1;return (int)first+frames-1;}
    }
    if(*t<0)*t=0;
    f=(int)(*t*rate);              /* small values only: frames into one group */
    if(f>=frames)f=frames-1;
    return (int)first+f;
}
/* HEART-OF-LORKHAN-LOOK-62 (aw_animkit.h): a scripted group holds its last frame unless it loops (OpenMW 0.53
 * character.cpp isLoopingAnimation and updateAnimQueue; read, not copied) */
static int lower_is(const char *a,unsigned n,const char *b) {
    unsigned i;
    for(i=0;i<n;i++){
        char c=a[i];
        if(c>='A' && c<='Z')c=(char)(c-'A'+'a');
        if(c!=b[i])return 0;
    }
    return b[n]==0;
}
int AW_AnimKitScriptHolds(const char *group,int has_loop_start) {
    static const char *const looping[]={"walkforward","walkback","walkleft","walkright","swimwalkforward",
        "swimwalkback","swimwalkleft","swimwalkright","runforward","runback","runleft","runright","swimrunforward",
        "swimrunback","swimrunleft","swimrunright","sneakforward","sneakback","sneakleft","sneakright","turnleft",
        "turnright","swimturnleft","swimturnright","spellturnleft","spellturnright","torch","idle","idle2","idle3",
        "idle4","idle5","idle6","idle7","idle8","idle9","idlesneak","idlestorm","idleswim","jump",
        "inventoryhandtohand","inventoryweapononehand","inventoryweapontwohand","inventoryweapontwowide"};
    static const char *const shorts[]={"1h","hh","spell","1s","2c","1b","2b","2w","bow","crossbow","1t"};
    unsigned n,cut=0,i,k;
    if(has_loop_start)return 0;
    if(!group)return 1;
    n=(unsigned)strlen(group);
    /* the longest short group the name ends with ("crossbow" before "bow") */
    for(k=0;k<sizeof shorts/sizeof *shorts;k++){
        unsigned m=(unsigned)strlen(shorts[k]);
        if(m>cut && m<=n && lower_is(group+n-m,m,shorts[k]))cut=m;
    }
    for(i=0;i<sizeof looping/sizeof *looping;i++)if(lower_is(group,n-cut,looping[i]))return 0;
    return 1;
}

/* ACTOR-KNOCKOUT-NO-GET-UP-69 (aw_animkit.h): one frame of the knockout group. Rule from OpenMW 0.53
 * apps/openmw/mwmechanics/character.cpp refreshHitRecoilAnims 407-423 (read, not copied): the group plays from "start"
 * with its looping on while the actor is out (fatigue below 0), so it goes round "loop start" .. "loop stop"; once its
 * fatigue is back the looping is switched off and the group plays on from where it is to "stop" (the get-up), and only
 * then does the hit state end. Before, the fight dropped the knockout the moment fatigue came back: the actor snapped up
 * from the floor. */
int AW_AnimKitKnockoutFrame(int from,int to,int lfrom,int lto,float rate,float *t,int *inner,float dt,int out,int *done) {
    int f;
    if(done)*done=0;
    if(from<0 || to<from)return from<0?0:from;
    if(lfrom<from || lto<lfrom || lto>to){            /* no inner loop: the group once, held at its end while out */
        int ended=0;
        f=AW_AnimKitSpanFrame((unsigned)from,(unsigned)to,rate,t,dt,0,&ended);
        if(done)*done=ended && !out;
        return f;
    }
    if(out){
        if(*inner)return AW_AnimKitSpanFrame((unsigned)lfrom,(unsigned)lto,rate,t,dt,1,NULL);
        f=AW_AnimKitSpanFrame((unsigned)from,(unsigned)lto,rate,t,dt,0,NULL);
        if(f>=lto){*inner=1;*t=0;}
        return f;
    }
    return AW_AnimKitSpanFrame((unsigned)(*inner?lfrom:from),(unsigned)to,rate,t,dt,0,done);   /* let go: to "stop" */
}

/* JOURNEY-STEP7-FIGHT-NO-DAMAGE-71 (aw_animkit.c picker_of; declared there and in the host test, not in aw_animkit.h):
 * the picker a newly driven actor takes from a table of COUNT. USED[i]: an actor's (0: free, or its edict freed);
 * LAST[i]: the send it was last driven or made in; FIGHTING[i]: its actor fights; SEND: this send's number; FIGHTER:
 * the new actor fights (or is drawn by its picks alone, a turned person). The original keeps every actor's animation
 * state while the actor is in the scene (OpenMW 0.53 apps/openmw/mwmechanics/character.cpp: one CharacterController per
 * actor, made when the actor is added to the scene; read, not copied); a table of a fixed size keeps it for those it
 * holds, and never takes it from one still in use: a free picker first; else one no actor was driven on in this send or
 * the one before, the oldest (the lowest index on a tie); else, for a fighter, the oldest resident's (one that does not
 * fight): the draw and the swing are the game's, a resident's pick is its look; else -1: none, the actor is sent on its
 * own engine groups this send. Before, the least recently seen picker was taken whatever its age: every actor of a send
 * is seen at the same moment, so past the table's size the last actors of every send took a picker made afresh, each
 * send (a fighter's draw started again each time, and the fight starts no swing under a draw). */
int AW_AnimKitPickerSlot(int count,const unsigned char *used,const unsigned long *last,const unsigned char *fighting,
                         unsigned long send,int fighter);
/* REGRESSION JOURNEY-STEP7-FIGHT-NO-DAMAGE-71: broke in v0.0.71-dev2 by a35cdbc94, dd138dedd; fixed in v0.0.71-dev7 (7ecd96890, 598f3f4a5); guarded by tests/test_animkit.py::Console.test_parser_table_and_kit_switch; a change here must keep that test passing */
int AW_AnimKitPickerSlot(int count,const unsigned char *used,const unsigned long *last,const unsigned char *fighting,
                         unsigned long send,int fighter) {
    int i,old=-1,resident=-1;
    for(i=0;i<count;i++)if(!used[i])return i;
    for(i=0;i<count;i++){
        if(last[i]+1<send && (old<0 || last[i]<last[old]))old=i;
        if(!fighting[i] && (resident<0 || last[i]<last[resident]))resident=i;
    }
    if(old>=0)return old;
    return fighter?resident:-1;
}
/* REGRESSION JOURNEY-STEP7-FIGHT-NO-DAMAGE-71 end */

/* STANDING-NPC-RAPID-SHAKE-73 (aw_animkit.c drive; declared there and in the host test, not in aw_animkit.h): the turn on
 * the spot read from an actor's yaw. DYAW: the yaw's change since the send before (degrees, wrapped to -180..180; Quake's
 * yaw grows to the left), DT: that send's seconds; *SUM and *SPAN hold what the reading window has gathered. Once *SPAN
 * reaches WINDOW seconds the window says its turn by its rate *SUM / *SPAN against RATE degrees a second: 1 turning left,
 * -1 turning right, 0 not turning, and the next window starts; while it is open: 2 (the reading before stands). The
 * original turns an actor by the angle it wants and not under a dead band (OpenMW 0.53 apps/openmw/mwmechanics/
 * steering.cpp smoothTurn, epsilon 0.5 degrees; 5 for the greeting turn, actors.cpp updateGreetingState: "reduce the
 * turning animation glitch"), and plays a turn group only while the actor turns (character.cpp 2322-2333, held 0.05 s
 * 2356-2370; read, not copied). The picker sees the yaw at each send only. Read over one send, a change of one degree at
 * 1/60 s was 60 degrees a second: a yaw that two writers set a fraction of a degree apart in turn (world.qc aw_npc_idle's
 * greeting turn to a whole degree, and a facing set to the exact bearing, aw_opening.c and aw_nav.c) played turnleft and
 * turnright in turn, each from its first frame, several times a second, and the standing actor shook. Over a window as
 * long as the idle think's interval (0.125 s) such a to and fro sums to nothing, and a real turn (22.5 degrees a think,
 * 900 degrees a second in a fight) is read at any frame time. The numbers: the window (TURN_WINDOW, 0.125 s) and the
 * rate (TURN_DEGREES, 30 degrees a second) are AmiWind's, as the hold after the last turn (TURN_HOLD, 0.5 s, where OpenMW
 * holds 0.05 s): OpenMW plays the turn from the rotation its actor logic asks for, the picker from the yaw it finds, and its
 * window is the idle think's interval, the shortest time in which the greeting's turn moves the yaw once. Its dead
 * band is in degrees per window (30 x 0.125 = 3.75 degrees), above both of OpenMW's epsilons (0.5 and 5 degrees are
 * angles to the wanted facing, where a turn starts; this is the turn seen afterwards). Pure (host-tested). */
int AW_AnimKitTurnRead(float *sum,float *span,float dyaw,float dt,float window,float rate);
int AW_AnimKitTurnRead(float *sum,float *span,float dyaw,float dt,float window,float rate) {
    float r;
    if(!(dt>0))return 2;
    *sum+=dyaw;*span+=dt;
    if(*span<window)return 2;
    r=*sum/ *span;
    *sum=0;*span=0;
    return r>rate?1:r<-rate?-1:0;
}

/* Every humanoid animation group hooked up (aw_animpick.h, ANIM-GROUPS-NOT-HOOKED-54): the group choice by OpenMW's
 * rules, kept in this unit (no new engine source file: the Makefile is an input of the world's heap check key,
 * STAGE-CONTENT-KEYS). */
#include "aw_animpick_rules.inc"
