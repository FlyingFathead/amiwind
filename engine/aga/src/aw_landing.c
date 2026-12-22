/* SPDX-License-Identifier: GPL-2.0-or-later
 * aw_landing.c: dbg landing, the engine side (aw_landing.h, LANDING-SANITY-75). The rules are aw_landing_rules.c; here:
 * - aw_scene.c AW_SceneTick calls the frame hook aw_landing_tick, which is NULL while the check is off (the default):
 *   off, it costs that one pointer test a frame and one at each spawn. On, each frame reads the body's state untraced
 *   (aw_body.c AW_BodyStateOf without a trace: the flags and two point lookups) and the scene's count of spawns, finds
 *   the change that begins a check, and waits until the body has settled; then ONE traced read (two box traces) judges
 *   it.
 * - aw_scene.c AW_SceneSpawn records each load's arrival as asked and as placed (AW_SceneArrival), only while on.
 * Read only: nothing here moves the player, changes his speed or his movement, presses a key or fails a step. An
 * anomaly prints one WARNING line with the place (the bug report schema's rows: the map, Interior or Exterior, the cell
 * and region, local and global XYZ, facing and tilt, as the debug HUD writes them) and the body's evidence (feet,
 * state, surface, water, velocity, Levitate and Water Walking); the run goes on. Not saved; off at every start. */
#include <string.h>
#include "quakedef.h"
#include "aw_format.h"
#include "aw_pathfind.h"
#include "aw_landing.h"

extern int con_asked_reply;             /* console.c: printed with the debug text off too */
int AW_InteractPlaceWords(char *out,int size);   /* aw_interact.c: the place as the debug HUD writes it */
int AW_SceneStarting(void);                      /* aw_scene.c: a scene load is in flight */

static struct {
    aw_land_seen_t last;               /* the body as the last frame saw it */
    aw_land_check_t check;             /* the check under way */
    double time;                       /* the game time of the last frame */
    char what[160];                    /* what began it */
    int kind;float asked[3],placed[3]; /* a load's arrival, as its spawn recorded it */
    unsigned long judged[AW_LAND_EVENTS],warned[AW_LAND_VERDICTS],dropped,replaced;
    char last_line[200];               /* the last warning, short (the status line) */
} ld;

static edict_t *player(void){
    return sv.active && svs.clients && svs.clients[0].edict && !svs.clients[0].edict->free?svs.clients[0].edict:NULL;
}
static void say(const char *text){con_asked_reply++;Con_Printf("%s\n",text);con_asked_reply--;}
/* the evidence of body B at the player P: the place rows, then the body's */
static void evidence(edict_t *p,const aw_body_t *b,char *out,int size){
    char at[256],floor[64];
    if(!AW_InteractPlaceWords(at,sizeof(at)))Q_snprintf(at,sizeof(at),"no game");
    if(b->support_z>0)Q_snprintf(floor,sizeof(floor),"a floor at %.1f, upright %.2f",(double)b->support_height,
                                 (double)b->support_z);
    else Q_snprintf(floor,sizeof(floor),"no floor within a step under the box");
    Q_snprintf(out,size,"at %s; feet local %.1f %.1f %.1f; body %s (traced); surface: %s, ground entity %d; "
               "water level %d, contents %d%s; velocity %.0f %.0f %.0f; Levitate %s, Water Walking %.0f",at,
               (double)b->feet[0],(double)b->feet[1],(double)b->feet[2],AW_BodyStateName(b->state),floor,b->ground,
               b->waterlevel,b->watertype,b->water_under?", water just under the feet":"",(double)p->v.velocity[0],
               (double)p->v.velocity[1],(double)p->v.velocity[2],b->levitating?"on":"off",(double)b->water_walk);
}
static void begin(int event){
    char via[96];
    if(ld.check.on)ld.replaced++;
    AW_LandingBegin(&ld.check,event);
    ld.kind=AW_LAND_ASKED_NONE;
    if(event==AW_LAND_LOAD){
        via[0]=0;
        AW_SceneArrival(&ld.kind,ld.asked,ld.placed,via,sizeof(via));
        Q_snprintf(ld.what,sizeof(ld.what),"a load (%s) into %s",via[0]?via:"no way recorded",sv.name);
    }else Q_snprintf(ld.what,sizeof(ld.what),"%s",AW_LandingEventName(event));
}
/* the check has settled (or reached its time limit): one traced read, the verdict; a line only for an anomaly */
static void judge(edict_t *p){
    aw_body_t b;int v,miss=AW_LAND_MISS_NONE;float by=0;char line[1400],rows[900],arrival[320];
    AW_BodyStateOf(p,&b,1);
    if(ld.check.event==AW_LAND_LOAD)miss=AW_LandingMiss(ld.kind,ld.asked,ld.placed,p->v.origin,p->v.mins[2],&by);
    v=AW_LandingVerdict(b.state,miss);
    if(ld.check.event>AW_LAND_NONE && ld.check.event<AW_LAND_EVENTS)ld.judged[ld.check.event]++;
    if(!AW_LandingWarns(v))return;
    ld.warned[v]++;
    evidence(p,&b,rows,sizeof(rows));
    arrival[0]=0;
    if(ld.check.event==AW_LAND_LOAD && ld.kind!=AW_LAND_ASKED_NONE){
        char how[64];
        if(miss!=AW_LAND_MISS_NONE)Q_snprintf(how,sizeof(how),"%s by %.1f units",AW_LandingMissWords(miss),(double)by);
        else Q_snprintf(how,sizeof(how),"%s",AW_LandingMissWords(miss));
        Q_snprintf(arrival,sizeof(arrival),"; the load asked (%s) %.1f %.1f %.1f, the spawn placed him at "
                   "%.1f %.1f %.1f: %s",AW_LandingAskedName(ld.kind),(double)ld.asked[0],(double)ld.asked[1],
                   (double)ld.asked[2],(double)ld.placed[0],(double)ld.placed[1],(double)ld.placed[2],how);
    }
    /* LANDING-SANITY-75: a warning, never a failure (the maintainer's decision of 2026-12-21, v0.0.75-dev11: in the
     * game a player can land anywhere, so an odd landing is reported with its evidence and the run goes on); no call
     * here ends a walk, fails a step or moves him */
    Q_snprintf(line,sizeof(line),"Landing: WARNING: %s, after %s (%s %.1f s after it began): %s%s; a warning only: "
               "nothing moved, the run goes on",AW_LandingVerdictWords(v),ld.what,
               ld.check.timed?"judged at the time limit,":"settled,",ld.check.waited,rows,arrival);
    say(line);
    Q_snprintf(ld.last_line,sizeof(ld.last_line),"%s after %.120s",AW_LandingVerdictName(v),ld.what);
}
/* aw_scene.c AW_SceneTick, each frame while on */
static void tick(void){
    edict_t *p;aw_body_t b;aw_land_seen_t now;int event,r;double d;
    if(AW_SceneStarting())return;   /* a load in flight: its own check begins once it has arrived */
    if(!(p=player())){ld.last.valid=0;ld.check.on=0;return;}
    d=sv.time-ld.time;ld.time=sv.time;   /* a new map's time starts again: the rules count a negative one as 0 */
    AW_BodyStateOf(p,&b,0);
    memset(&now,0,sizeof(now));
    now.valid=1;now.state=b.state;now.swim=b.waterlevel>=2;now.levitating=b.levitating;now.water_walk=b.water_walk>0;
    now.arrivals=AW_SceneArrival(NULL,NULL,NULL,NULL,0);
    event=AW_LandingEvent(&ld.last,&now);
    ld.last=now;
    if(event!=AW_LAND_NONE && (!ld.check.on || AW_LandingReplaces(ld.check.event,event)))begin(event);
    if(!ld.check.on)return;
    r=AW_LandingSettle(&ld.check,b.state,d);
    if(r<0)ld.dropped++;   /* not moved by the walk: not judged */
    else if(r>0)judge(p);
}

static void status(void){
    char line[900],now[200];unsigned long judged=0,warned=0;int i;
    for(i=0;i<AW_LAND_EVENTS;i++)judged+=ld.judged[i];
    for(i=0;i<AW_LAND_VERDICTS;i++)warned+=ld.warned[i];
    now[0]=0;
    if(aw_landing_tick && ld.check.on)Q_snprintf(now,sizeof(now),"; under way: %.120s, %.1f s",ld.what,ld.check.waited);
    Q_snprintf(line,sizeof(line),"Landing check: %s; since the start %lu judged (%lu loads, %lu jumps or falls, "
               "%lu going under, %lu coming up, %lu Levitate endings, %lu Water Walking endings), %lu warnings "
               "(%lu inside a solid, %lu fallen through, %lu outside the loaded collision, %lu not settled, "
               "%lu arrivals missed), %lu not judged (not moved by the walk), %lu replaced by a newer change%s%s%s",
               aw_landing_tick?"on: after a load, a jump or a fall, swimming depth, Levitate or Water Walking ending, "
               "the body is judged once settled (0.5 s, 12 s at most); a WARNING line only for an anomaly":
               "off (the default): nothing runs",judged,ld.judged[AW_LAND_LOAD],ld.judged[AW_LAND_AIR],
               ld.judged[AW_LAND_SWIM_IN],ld.judged[AW_LAND_SWIM_OUT],ld.judged[AW_LAND_LEVITATE_END],
               ld.judged[AW_LAND_WATERWALK_END],warned,ld.warned[AW_LAND_STARTSOLID]+ld.warned[AW_LAND_ALLSOLID],
               ld.warned[AW_LAND_EMBEDDED],ld.warned[AW_LAND_UNLOADED],
               ld.warned[AW_LAND_IN_AIR]+ld.warned[AW_LAND_HELD],ld.warned[AW_LAND_MISSED],ld.dropped,ld.replaced,
               ld.last_line[0]?"; the last warning: ":"",ld.last_line,now);
    say(line);
}
/* dbg landing now: the body where he stands, traced, with its evidence, whatever it is (no settling, no arrival) */
static void judge_now(void){
    edict_t *p=player();aw_body_t b;int v;char line[1400],rows[900];const char *verdict;
    if(!p){say("Landing: no game: nothing to judge");return;}
    AW_BodyStateOf(p,&b,1);
    v=AW_LandingVerdict(b.state,AW_LAND_MISS_NONE);
    if(v==AW_LAND_IN_AIR)verdict="not settled: in the air, nothing to judge yet";
    else if(v==AW_LAND_HELD)verdict="not settled: held by a load or an arrival, nothing to judge yet";
    else verdict=AW_LandingVerdictWords(v);
    evidence(p,&b,rows,sizeof(rows));
    Q_snprintf(line,sizeof(line),"Landing: now: %s%s: %s; nothing moved",AW_LandingWarns(v) && v!=AW_LAND_IN_AIR &&
               v!=AW_LAND_HELD?"WARNING: ":"",verdict,rows);
    say(line);
}
static void usage(void){
    Con_Printf("dbg landing [on / off / now]: the landing check (off by default). on: after a load, a jump or a fall, "
               "going under or coming up, Levitate or Water Walking ending, the body is judged once settled; a WARNING "
               "line with the place only for an anomaly (inside a solid, fallen through, outside the loaded collision, "
               "not settled in 12 s, a load's arrival missed); it never moves him. now: the body here, traced. No "
               "argument: the status\n");
}
static void command(void){
    char *w;
    if(Cmd_Argc()<2){status();return;}
    if(Cmd_Argc()>2){usage();return;}
    w=Cmd_Argv(1);
    if(!Q_strcasecmp(w,"on")){
        if(!aw_landing_tick){memset(&ld.last,0,sizeof(ld.last));ld.check.on=0;ld.time=sv.active?sv.time:0;}
        aw_landing_tick=tick;
        status();
    }else if(!Q_strcasecmp(w,"off")){
        aw_landing_tick=NULL;ld.check.on=0;
        status();
    }else if(!Q_strcasecmp(w,"now"))judge_now();
    else usage();
}
void AW_LandingInit(void)
{
    Cmd_AddCommand("aw_landing",command);   /* dbg landing (LANDING-SANITY-75) */
    aw_landing_tick=NULL;                   /* off by default: no cost but the pointer test */
}
