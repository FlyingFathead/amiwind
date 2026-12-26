/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg route (DBG-INTERACT-ROUTES-73 part 2; docs/FS-UAE-DEVELOPMENT.md "Routes that worked"): a way the player walked,
 * by hand or with dbg goto, kept by name, and walked again by the same ordinary movement, so a playthrough reuses a
 * way that worked instead of searching again, and a way that no longer works is a finding (something in the world or
 * in the walk changed). The rules, the points kept and the file: aw_route_rules.h.
 *
 *   dbg route record NAME        from here, the walk's points, each place it passes (the open world or a room), and the
 *                                load door it leaves a place by (the one under the crosshair in the last 3 seconds
 *                                before the scene changed; none seen: a gap)
 *   dbg route stop               a recording: kept as awdbg/routes/NAME.route in the game folder (one replaced);
 *                                a play: stopped, its walk with it
 *   dbg route list               the routes there, a line each: points, places, doors, where it starts, its build
 *   dbg route play NAME [run] [path]   walked from here: each place's points with dbg goto route (16 a leg, run: run,
 *                                path: each point over the path grid and the local route, the "hybrid" way), each door
 *                                with dbg interact ref DOOR (the player's own use key), the next place awaited. Never a
 *                                teleport: the player must stand in the route's first place, and a gap ends the play.
 *                                It ends with one line: "route: done: reached: NAME ..." or "route: done: failed:
 *                                REASON ..." with the place (the debug HUD's words)
 *   dbg route status             what runs
 * Off (the default): nothing in a frame beyond host.c's one pointer test (aw_route_frame, NULL), nothing held. A
 * recording or a play holds one route (aw_route_t, about 10 KB) from its start to its end, and the file's text (at most
 * AW_ROUTE_TEXT, about 19 KB) only while it is written or read; New Game ends both.
 *
 * dbg writemap on [NAME] / off; alone: status (DBG-WRITEMAP-ROUTE-77; docs/FS-UAE-DEVELOPMENT.md "The trail of a run"):
 * the TRAIL, what a walk did, for a reader after the run: a point every TRAIL_STEP units moved or every TRAIL_EVERY
 * seconds; each change of place, seen by the recording's own watch below (the open world and a room, another room, a
 * jump no walk makes in a frame), with how (the scene's load cause, the load door aimed before it); every start, point
 * and end of a dbg goto or interact (aw_interact.c's lines); fights, deaths, talks and items (dbg events' own hooks,
 * aw_events.c, bound for the trail as for the feed). One CSV row each into logs/writemap/NAME.csv of the game folder
 * (NAME, or trail0001 to trail9999, the first free; one there is added to), appended every TRAIL_WRITE seconds from a
 * TRAIL_BUFFER buffer, and the same row as a "wmap: " line in the remote console's log (a session's console.log; never
 * on the screen). A debug switch, as dbg events and dbg logtofile are: New Game and a load keep it; quitting writes its
 * end. A trail is not a route and not a waypoint file (aw_route_rules.h): a route keeps the points a walk is walked
 * again by, a waypoint file the points a walk is to take, the trail what happened; it keeps no waypoint NOTE. Off:
 * host.c's same pointer test and one flag test in aw_interact.c's say; on: about 300 bytes of state and TRAIL_BUFFER. */
#include <stdarg.h>
#include "quakedef.h"
#include "amiwind_version.h"
#include "aw_world.h"
#include "aw_reset.h"
#include "aw_tryalloc.h"
#include "aw_security.h"      /* the load door under the crosshair: AW_SceneAimedLoadDoor */
#include "aw_interact.h"      /* the place's words, and how the last goto or interact ended */
#include "aw_route.h"
#include "aw_shotlog.h"       /* the trail's file in the game folder, its CSV fields, its name (DBG-WRITEMAP-ROUTE-77) */
#include "aw_clock.h"         /* the trail's game time */
#include "aw_remote.h"        /* the trail's wmap: lines, in the remote console's log only */
#include "aw_events.h"        /* the trail's fights, talks and items: dbg events' hooks */
#ifdef AMIGA
#include <proto/dos.h>
#else
#include <sys/stat.h>
#include <dirent.h>
#endif

int AW_SceneStarting(void);   /* aw_scene.c */
const char *AW_SceneLoadVia(void);   /* aw_scene.c: how the last map load began (a door, travel, a script, a load) */
extern void (*aw_interact_frame)(usercmd_t *cmd);   /* aw_interact.c: a dbg goto or interact runs, else NULL */

void (*aw_route_frame)(void);

#define DOOR_SEEN 3.0         /* seconds before a scene change in which the aimed load door counts as the one used */
#define START_WAIT 2.0        /* seconds a goto or interact the play asked for may take to start */
#define ARRIVE_WAIT 60.0      /* seconds after a door's use for the next place to be there */
#define LIST_MAX 64

/* THE WATCH, the recording's and the trail's alike (DBG-WRITEMAP-ROUTE-77: one way of seeing a change of place, never a
 * second): the place of the last frame in play, the last aimed load door and when, and whether a load came between */
typedef struct {
    int world;char map[AW_ROUTE_MAP];float at[3];int have;
    unsigned long door;double door_at,last_play;
    int loaded;              /* a frame not in play since the last one in play (a map load) */
} watch_t;

enum {RT_OFF,RT_RECORD,RT_PLAY};
enum {PL_LEG,PL_LEG_START,PL_LEG_RUN,PL_DOOR,PL_DOOR_START,PL_DOOR_RUN,PL_ARRIVE};
static struct {
    int mode;
    char name[AW_ROUTE_NAME];
    aw_route_t *r;
    double started;
    watch_t w;               /* a recording: where it was, the door aimed */
    /* a play */
    int state,seg,leg,run,path;
    unsigned long done_count;
    double since;
    char build[AW_ROUTE_BUILD];
} rt;

static edict_t *player(void){
    if(!sv.active || svs.maxclients!=1 || !svs.clients || !svs.clients[0].edict)return NULL;
    return svs.clients[0].edict;
}
static int facing(void){int f=(int)(cl.viewangles[YAW]+0.5f)%360;return f<0?f+360:f;}
/* where the player stands now: the open world (1, AT in the original's global units) or a room (0, AT its own) */
static int place_of(edict_t *p,float at[3]){
    long cx=0,cy=0;char cell[64];const char *region=NULL;
    if(AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region)==1 && AW_WorldToSource(sv.name,p->v.origin,at))return 1;
    VectorCopy(p->v.origin,at);
    return 0;
}
static int in_play(void){return player() && cls.signon==SIGNONS && !AW_SceneStarting();}
static void words_here(char *out,int size){if(!AW_InteractPlaceWords(out,size))Q_snprintf(out,size,"no game");}

/* ---- the watch ---- */
/* the place now into WORLD and AT; against W's last frame in play: 1 changed (BY_DOOR: by the load door DOOR aimed
 * within DOOR_SEEN before the last frame in play ahead of the change, the load's own time apart; else a gap), 0 the
 * same place, -1 not in play (a load: the place after it is read once it is in play) */
static int watch_frame(watch_t *w,int *world,float at[3],int *by_door,unsigned long *door_used){
    edict_t *p;int changed;unsigned door=0;
    *by_door=0;*door_used=0;
    if(!in_play()){w->loaded=1;return -1;}
    p=player();
    *world=place_of(p,at);
    if(AW_SceneAimedLoadDoor(&door,NULL,NULL,0) && door){w->door=door;w->door_at=realtime;}
    changed=w->have && (*world!=w->world || (!*world && strcmp(sv.name,w->map)));
    /* a door into the same place (a map loaded again under its name): a jump no walk makes in a frame */
    if(!changed && w->have && (at[0]-w->at[0])*(at[0]-w->at[0])+(at[1]-w->at[1])*(at[1]-w->at[1])>
       AW_ROUTE_JUMP*AW_ROUTE_JUMP)changed=1;
    if(changed){
        *by_door=w->door && w->last_play-w->door_at<=DOOR_SEEN;
        if(*by_door)*door_used=w->door;
        w->door=0;
    }
    return changed;
}
/* the frame read: W's place now */
static void watch_keep(watch_t *w,int world,const float at[3]){
    w->world=world;Q_snprintf(w->map,sizeof(w->map),"%s",world?"":sv.name);VectorCopy(at,w->at);w->have=1;
    w->last_play=realtime;w->loaded=0;
}

/* ---- the frame: a recording or a play, and the trail (one pointer for host.c) ---- */
static void record_frame(void);
static void play_frame(void);
static void trail_frame(void);
static void route_frame(void){
    if(aw_trail_on)trail_frame();
    if(rt.mode==RT_RECORD)record_frame();
    else if(rt.mode==RT_PLAY)play_frame();
}
/* host.c's pointer: the frame while a recording, a play or the trail runs, NULL while none does */
static void frame_set(void){
    if(aw_trail_on || rt.mode!=RT_OFF)aw_route_frame=route_frame;
    else aw_route_frame=NULL;
}
static void end_run(void){
    if(rt.r)free(rt.r);
    memset(&rt,0,sizeof(rt));
    frame_set();
}
static void route_path(char *out,int size,const char *name){Q_snprintf(out,size,"%s/awdbg/routes/%s.route",com_gamedir,name);}
static void make_folder(const char *folder)
{
#ifdef AMIGA
    BPTR lock=CreateDir((char *)folder);
    if(lock)UnLock(lock);
#else
    mkdir(folder,0777);
#endif
}

/* ---- a recording ---- */
static void record_frame(void){
    float at[3];int world,changed,by_door;unsigned long door;char words[256];
    if((changed=watch_frame(&rt.w,&world,at,&by_door,&door))<0)return;   /* a load: read once it is in play */
    if(changed){
        words_here(words,sizeof(words));
        if(!AW_DbgRouteLeave(rt.r,by_door?1:2,door,world,sv.name,words,at,facing()))
            Con_Printf("route: %s is full (%d points, %d places): the way after here is not kept\n",rt.name,
                       rt.r->points,rt.r->segs);
        else Con_Printf("route: %s: %s; now %s\n",rt.name,by_door?"a door":"a gap (no door under the crosshair: a "
                        "travel, a script or a teleport; a play stops there)",words);
        if(by_door)Con_Printf("route: %s: the door is reference %lu\n",rt.name,door);
    }else if(!rt.r->full)AW_DbgRouteSample(rt.r,at,facing());
    watch_keep(&rt.w,world,at);
}
static void record_start(const char *name){
    edict_t *p=player();float at[3];char words[256];int world;
    if(!AW_DbgRouteNameOk(name)){Con_Printf("route: a name is 1 to 31 of A-Z a-z 0-9 - _\n");return;}
    if(!p || !in_play()){Con_Printf("route: start a game first (the player in play)\n");return;}
    if(!(rt.r=(aw_route_t *)AW_TryMalloc(sizeof(aw_route_t)))){Con_Printf("route: no memory for a route\n");return;}
    AW_DbgRouteClear(rt.r);
    world=place_of(p,at);
    watch_keep(&rt.w,world,at);
    words_here(words,sizeof(words));
    AW_DbgRouteBegin(rt.r,world,sv.name,words,at,facing());
    rt.mode=RT_RECORD;rt.started=realtime;
    Q_snprintf(rt.name,sizeof(rt.name),"%s",name);
    frame_set();
    Con_Printf("route: recording %s from %s; walk the way (by hand or with dbg goto), then dbg route stop\n",name,words);
}
static void record_stop(void){
    char path[MAX_OSPATH+64],folder[MAX_OSPATH+16],*text;int n;FILE *f;int ok=0;
    AW_DbgRouteEndSegment(rt.r);
    if(!(text=(char *)AW_TryMalloc(AW_ROUTE_TEXT))){Con_Printf("route: no memory to write %s\n",rt.name);end_run();return;}
    n=AW_DbgRouteText(rt.r,rt.name,AMIWIND_VERSION,text,AW_ROUTE_TEXT);
    Q_snprintf(folder,sizeof(folder),"%s/awdbg",com_gamedir);make_folder(folder);
    Q_snprintf(folder,sizeof(folder),"%s/awdbg/routes",com_gamedir);make_folder(folder);
    route_path(path,sizeof(path),rt.name);
    if(n>0 && (f=fopen(path,"wb"))!=NULL){ok=fwrite(text,1,(size_t)n,f)==(size_t)n;if(fclose(f))ok=0;}
    if(ok)Con_Printf("route: kept %s: %d points, %d places, %d doors%s, in %s\n",rt.name,rt.r->points,rt.r->segs,
                     AW_DbgRouteDoors(rt.r),rt.r->full?" (full: the way after the last point is not in it)":"",path);
    else Con_Printf("route: %s could not be written to %s\n",rt.name,path);
    free(text);
    end_run();
}

/* ---- a file read ---- */
static int read_route(const char *name,aw_route_t *r,char *build,char *why,int size){
    char path[MAX_OSPATH+64],got[AW_ROUTE_NAME],*text;FILE *f;long n;int ok;
    route_path(path,sizeof(path),name);
    if(!(f=fopen(path,"rb"))){Q_snprintf(why,size,"no route %s (%s)",name,path);return 0;}
    fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);
    if(n<0 || n>=AW_ROUTE_TEXT){fclose(f);Q_snprintf(why,size,"%s is larger than a route",path);return 0;}
    if(!(text=(char *)AW_TryMalloc((size_t)n+1))){fclose(f);Q_snprintf(why,size,"no memory to read %s",path);return 0;}
    ok=fread(text,1,(size_t)n,f)==(size_t)n;fclose(f);text[n]=0;
    if(!ok){free(text);Q_snprintf(why,size,"%s could not be read",path);return 0;}
    ok=AW_DbgRouteParse(text,r,got,build,why,size);
    free(text);
    if(ok && strcmp(got,name)){Q_snprintf(why,size,"%s names route %s",path,got);return 0;}
    return ok;
}

/* ---- a play ---- */
static void play_end(const char *outcome,const char *fmt,...){
    char detail[300],words[256];va_list v;
    va_start(v,fmt);Q_vsnprintf(detail,sizeof(detail),fmt,v);va_end(v);
    words_here(words,sizeof(words));
    Con_Printf("route: done: %s: %s %s; at %s; waypoint-assisted (a kept route; each leg's own goto line says how it was "
               "walked)\n",outcome,rt.name,detail,words);
    end_run();
}
static int seg_here(const aw_route_seg_t *s){
    edict_t *p=player();float at[3];
    if(!p)return 0;
    return place_of(p,at)?s->world:!s->world && !Q_strcasecmp(sv.name,(char *)s->map);
}
static void play_frame(void){
    const aw_route_seg_t *s=&rt.r->seg[rt.seg];char line[640];unsigned long count;const char *done;
    switch(rt.state){
    case PL_LEG:
        if(!in_play())return;
        if(!AW_DbgRouteLegLine(rt.r,rt.seg,rt.leg,rt.run,rt.path,line,sizeof(line)-1)){
            play_end("failed","leg %d of place %d could not be written",rt.leg+1,rt.seg+1);return;}
        Con_Printf("route: %s: place %d of %d (%s%s), leg %d of %d\n",rt.name,rt.seg+1,rt.r->segs,
                   s->world?"the open world":"room ",s->world?"":s->map,rt.leg+1,AW_DbgRouteLegs(rt.r,rt.seg));
        AW_InteractLastDone(&rt.done_count);
        Q_snprintf(line+strlen(line),(int)sizeof(line)-(int)strlen(line),"\n");
        Cbuf_AddText(line);
        rt.state=PL_LEG_START;rt.since=realtime;
        return;
    case PL_DOOR:
        if(!in_play())return;
        Con_Printf("route: %s: place %d of %d left by door %lu\n",rt.name,rt.seg+1,rt.r->segs,s->door);
        AW_InteractLastDone(&rt.done_count);
        Q_snprintf(line,sizeof(line),"aw_goto_use ref %lu %s%s\n",s->door,rt.run?"run":"walk",rt.path?" path":"");
        Cbuf_AddText(line);
        rt.state=PL_DOOR_START;rt.since=realtime;
        return;
    case PL_LEG_START:case PL_DOOR_START:
        AW_InteractLastDone(&count);
        if(aw_interact_frame || count!=rt.done_count){rt.state++;return;}   /* it runs (or ended at once) */
        if(realtime-rt.since>START_WAIT)
            play_end("failed","%s did not start (its own line says why)",rt.state==PL_LEG_START?"the leg's dbg goto route":
                     "the door's dbg interact");
        return;
    case PL_LEG_RUN:case PL_DOOR_RUN:
        if(aw_interact_frame)return;
        done=AW_InteractLastDone(&count);
        if(count==rt.done_count){
            if(realtime-rt.since>START_WAIT)play_end("failed","the walk ended without its done line");
            return;
        }
        if(rt.state==PL_LEG_RUN){
            if(strncmp(done,"reached",7)){
                play_end("failed","leg %d of place %d not walked: the goto ended %s",rt.leg+1,rt.seg+1,done);return;}
            if(++rt.leg<AW_DbgRouteLegs(rt.r,rt.seg)){rt.state=PL_LEG;return;}
            if(rt.seg+1>=rt.r->segs){
                play_end("reached","%d points, %d places, %d doors, by %s%s",rt.r->points,rt.r->segs,AW_DbgRouteDoors(rt.r),
                         rt.run?"run":"walk",rt.path?", path":"");return;}
            if(s->left!=1){
                play_end("failed","place %d was left by a gap (no door kept: a travel, a script or a teleport); "
                         "nothing is guessed across it",rt.seg+1);return;}
            rt.state=PL_DOOR;return;
        }
        if(strncmp(done,"door used",9)){play_end("failed","door %lu not used: the interact ended %s",s->door,done);return;}
        rt.state=PL_ARRIVE;rt.since=realtime;
        return;
    case PL_ARRIVE:
        if(in_play() && seg_here(&rt.r->seg[rt.seg+1])){
            rt.seg++;rt.leg=0;rt.state=PL_LEG;
            Con_Printf("route: %s: in place %d of %d\n",rt.name,rt.seg+1,rt.r->segs);
            return;
        }
        if(realtime-rt.since>ARRIVE_WAIT)
            play_end("failed","door %lu led elsewhere: place %d of the route (%s%s) not reached",s->door,rt.seg+2,
                     rt.r->seg[rt.seg+1].world?"the open world":"room ",rt.r->seg[rt.seg+1].world?"":
                     rt.r->seg[rt.seg+1].map);
        return;
    }
}
static void play_start(const char *name,int run,int path){
    char why[200],build[AW_ROUTE_BUILD];const aw_route_seg_t *s;
    if(!AW_DbgRouteNameOk(name)){Con_Printf("route: a name is 1 to 31 of A-Z a-z 0-9 - _\n");return;}
    if(!player() || !in_play()){Con_Printf("route: start a game first (the player in play)\n");return;}
    if(!(rt.r=(aw_route_t *)AW_TryMalloc(sizeof(aw_route_t)))){Con_Printf("route: no memory for a route\n");return;}
    Q_snprintf(rt.name,sizeof(rt.name),"%s",name);
    if(!read_route(name,rt.r,build,why,sizeof(why))){Con_Printf("route: %s\n",why);end_run();return;}
    s=&rt.r->seg[0];
    rt.mode=RT_PLAY;rt.run=run;rt.path=path;rt.started=realtime;
    Q_snprintf(rt.build,sizeof(rt.build),"%s",build);
    if(!seg_here(s)){
        play_end("failed","not at its start: it begins in %s%s, %s (no teleport: walk or travel there first)",
                 s->world?"the open world":"room ",s->world?"":s->map,s->at[0]?s->at:"its first point");return;}
    Con_Printf("route: play %s: %d points, %d places, %d doors, by %s%s%s%s\n",name,rt.r->points,rt.r->segs,
               AW_DbgRouteDoors(rt.r),run?"run":"walk",path?", path":"",strcmp(build,AMIWIND_VERSION)?"; recorded with ":"",
               strcmp(build,AMIWIND_VERSION)?build:"");
    rt.state=PL_LEG;
    frame_set();
}

/* ---- the list ---- */
static int route_file(const char *name,char *stem,int size){
    int n=(int)strlen(name);
    if(n<=6 || Q_strcasecmp((char *)name+n-6,".route") || n-6>=size)return 0;
    memcpy(stem,name,(size_t)(n-6));stem[n-6]=0;
    return AW_DbgRouteNameOk(stem);
}
static void list_one(const char *stem,aw_route_t *r){
    char build[AW_ROUTE_BUILD],why[200];
    if(!read_route(stem,r,build,why,sizeof(why))){Con_Printf("route: %s: unreadable: %s\n",stem,why);return;}
    Con_Printf("route: %s: %d points, %d places, %d doors, build %s; starts %s\n",stem,r->points,r->segs,
               AW_DbgRouteDoors(r),build,r->seg[0].at[0]?r->seg[0].at:(r->seg[0].world?"in the open world":r->seg[0].map));
}
static void list_routes(void){
    char folder[MAX_OSPATH+16],stem[AW_ROUTE_NAME];int found=0;aw_route_t *r;
#ifdef AMIGA
    static struct FileInfoBlock info __attribute__ ((aligned (4)));   /* Examine needs a longword-aligned block */
    BPTR lock;
#else
    DIR *dir;struct dirent *e;
#endif
    if(!(r=(aw_route_t *)AW_TryMalloc(sizeof(aw_route_t)))){Con_Printf("route: no memory to read the routes\n");return;}
    Q_snprintf(folder,sizeof(folder),"%s/awdbg/routes",com_gamedir);
#ifdef AMIGA
    if((lock=Lock(folder,ACCESS_READ))!=0){
        if(Examine(lock,&info))while(found<LIST_MAX && ExNext(lock,&info))
            if(info.fib_DirEntryType<0 && route_file((const char *)info.fib_FileName,stem,sizeof(stem))){
                found++;list_one(stem,r);}
        UnLock(lock);
    }
#else
    if((dir=opendir(folder))!=NULL){
        while(found<LIST_MAX && (e=readdir(dir))!=NULL)if(route_file(e->d_name,stem,sizeof(stem))){found++;list_one(stem,r);}
        closedir(dir);
    }
#endif
    free(r);
    Con_Printf("route: %d route%s in %s\n",found,found==1?"":"s",folder);
}

static void usage(void){
    Con_Printf("dbg route record NAME / stop / list / play NAME [run] [path] / status: a way walked, kept by name "
               "(awdbg/routes/NAME.route) and walked again, never by a teleport (docs/FS-UAE-DEVELOPMENT.md \"Routes that "
               "worked\")\n");
}
static int is(const char *a,const char *b){return !Q_strcasecmp((char *)a,(char *)b);}
static int busy(void){
    if(rt.mode==RT_OFF)return 0;
    Con_Printf("route: a %s runs; dbg route stop first\n",rt.mode==RT_RECORD?"recording":"play");
    return 1;
}
static void route_command(void){
    const char *w=Cmd_Argc()>1?Cmd_Argv(1):"";int i,run=0,path=0;
    if(is(w,"record") && Cmd_Argc()==3){if(!busy())record_start(Cmd_Argv(2));return;}
    if(is(w,"stop") && Cmd_Argc()==2){
        if(rt.mode==RT_RECORD)record_stop();
        else if(rt.mode==RT_PLAY){
            if(aw_interact_frame)Cbuf_AddText("aw_goto stop\n");
            play_end("failed","interrupted: stopped by dbg route stop");
        }else Con_Printf("route: nothing runs\n");
        return;
    }
    if(is(w,"list") && Cmd_Argc()==2){if(!busy())list_routes();return;}
    if(is(w,"play") && Cmd_Argc()>=3 && Cmd_Argc()<=5){
        for(i=3;i<Cmd_Argc();i++){
            if(is(Cmd_Argv(i),"run") && !run)run=1;
            else if(is(Cmd_Argv(i),"path") && !path)path=1;
            else{usage();return;}
        }
        if(!busy())play_start(Cmd_Argv(2),run,path);
        return;
    }
    if((!w[0] || is(w,"status")) && Cmd_Argc()<=2){
        if(rt.mode==RT_RECORD)Con_Printf("route: recording %s: %d points, %d places, %d doors so far\n",rt.name,
                                         rt.r->points,rt.r->segs,AW_DbgRouteDoors(rt.r));
        else if(rt.mode==RT_PLAY)Con_Printf("route: playing %s: place %d of %d, leg %d\n",rt.name,rt.seg+1,rt.r->segs,
                                            rt.leg+1);
        else Con_Printf("route: nothing runs\n");
        return;
    }
    usage();
}

/* ---- dbg writemap: the trail (DBG-WRITEMAP-ROUTE-77) ---- */
#define TRAIL_STEP 64.0f      /* the engine's units moved since the last point: a point */
#define TRAIL_EVERY 2.0       /* seconds since the last point: a point, moved or not */
#define TRAIL_WRITE 2.0       /* seconds between the file's appends while rows wait */
#define TRAIL_BUFFER 4096     /* the rows waiting for the append (allocated while on) */
#define TRAIL_ROW 640         /* one row at most (a longer detail is cut) */
#define TRAIL_LAST 9999       /* trail0001 .. trail9999 */
#define TRAIL_KINDS (AW_EV_ITEM|AW_EV_DEATH|AW_EV_DIALOGUE|AW_EV_ATTACK)
#define TRAIL_HEADER "kind,t,game_time,map,type,cell,gx,gy,gz,lx,ly,lz,facing,tilt,detail"
int aw_trail_on;
static struct {
    char name[AW_SHOTLOG_NAME+1],rel[48];
    char *buf;int used,failures;
    unsigned long rows,points,events;
    double started,point_at,written;
    float origin[3];char point_map[AW_ROUTE_MAP];int have_point;
    char last_map[AW_ROUTE_MAP];   /* the last frame in play's map: where a place change came from */
    watch_t w;
} tr;
static void trail_add(char *out,int size,const char *fmt,...){
    va_list ap;int n=(int)strlen(out);
    if(n>=size-1)return;
    va_start(ap,fmt);Q_vsnprintf(out+n,size-n,fmt,ap);va_end(ap);
}
static void trail_write(void){
    if(tr.buf && tr.used>0 && !AW_ShotLogAppend(tr.rel,tr.buf,tr.used))tr.failures++;
    tr.used=0;tr.written=realtime;
}
static void trail_put(const char *row){
    int n=(int)strlen(row);
    if(!tr.buf || n>TRAIL_BUFFER)return;
    if(tr.used+n>TRAIL_BUFFER)trail_write();
    memcpy(tr.buf+tr.used,row,(size_t)n);tr.used+=n;
}
/* one row of KIND with DETAIL: the seconds since on, the game time, the map, Exterior or Interior, the cell, global and
 * local XYZ, the facing and tilt the debug HUD shows; into the buffer, and as a wmap: line into the remote log */
static void trail_row(const char *kind,const char *detail){
    char row[TRAIL_ROW+8],field[TRAIL_ROW],cell[96],line[TRAIL_ROW+16];edict_t *p=player();long cx=0,cy=0;
    const char *region=NULL;int where=0,year,month,day,hour,minute,room;float g[3];
    row[0]=0;
    trail_add(row,TRAIL_ROW,"%s,%.2f,",kind,realtime-tr.started);
    if(AW_ClockReady()){AW_ClockDate(&year,&month,&day,&hour,&minute);
                        trail_add(row,TRAIL_ROW,"%d.%d.%d %02d:%02d,",day,month,year,hour,minute);}
    else trail_add(row,TRAIL_ROW,",");
    AW_ShotLogCsv(field,sizeof(field),sv.active && sv.name[0]?sv.name:"none");trail_add(row,TRAIL_ROW,"%s,",field);
    if(p)where=AW_HudPlayerCell(&cx,&cy,cell,sizeof(cell),&region);
    if(where==1){Q_snprintf(cell,sizeof(cell),"%ld,%ld",cx,cy);AW_ShotLogCsv(field,sizeof(field),cell);
                 trail_add(row,TRAIL_ROW,"Exterior,%s,",field);}
    else if(where==2){AW_ShotLogCsv(field,sizeof(field),cell);trail_add(row,TRAIL_ROW,"Interior,%s,",field);}
    else trail_add(row,TRAIL_ROW,",,");
    if(p && where==1 && AW_WorldToSource(sv.name,p->v.origin,g))
        trail_add(row,TRAIL_ROW,"%ld,%ld,%ld,",(long)g[0],(long)g[1],(long)g[2]);
    else trail_add(row,TRAIL_ROW,",,,");
    if(p)trail_add(row,TRAIL_ROW,"%ld,%ld,%ld,%d,%ld,",(long)p->v.origin[0],(long)p->v.origin[1],(long)p->v.origin[2],
                   (int)anglemod(90-cl.viewangles[YAW]+360),(long)cl.viewangles[PITCH]);
    else trail_add(row,TRAIL_ROW,",,,,,");
    room=TRAIL_ROW-(int)strlen(row);
    AW_ShotLogCsv(field,room>8?room:8,detail?detail:"");
    trail_add(row,TRAIL_ROW,"%s",field);
    trail_add(row,TRAIL_ROW+8,"\n");
    trail_put(row);
    tr.rows++;
    if(AW_RemoteLogging()){Q_snprintf(line,sizeof(line),"wmap: %s",row);AW_RemoteLog(line);}
}
/* a place in short: map, Exterior or Interior, its units' XYZ */
static void trail_place(char *out,int size,const char *map,int world,const float at[3]){
    Q_snprintf(out,size,"map %s (%s) %s %ld %ld %ld",map[0]?map:"none",world?"Exterior":"Interior",world?"global":"local",
               (long)at[0],(long)at[1],(long)at[2]);
}
static void trail_frame(void){
    float at[3],d[3];int world,changed,by_door,loaded=tr.w.loaded;unsigned long door;edict_t *p;
    char detail[400],from[120],to[120];
    if(tr.used && realtime-tr.written>=TRAIL_WRITE)trail_write();
    if((changed=watch_frame(&tr.w,&world,at,&by_door,&door))<0)return;
    p=player();
    if(changed){
        trail_place(from,sizeof(from),tr.last_map,tr.w.world,tr.w.at);
        trail_place(to,sizeof(to),sv.name,world,at);
        Q_snprintf(detail,sizeof(detail),"from %s to %s; by %s",from,to,loaded?
                   (AW_SceneLoadVia() && AW_SceneLoadVia()[0]?AW_SceneLoadVia():"a map load (its cause not said)"):
                   "no map load (a move no walk makes in one frame: a teleport, a spell or a script in the same map)");
        if(by_door)Q_snprintf(detail+strlen(detail),(int)sizeof(detail)-(int)strlen(detail),"; the load door aimed before "
                              "it: reference %lu",door);
        trail_row("place-change",detail);
        tr.events++;
        tr.have_point=0;   /* a point at once in the new place */
    }
    VectorSubtract(p->v.origin,tr.origin,d);
    if(!tr.have_point || strcmp(sv.name,tr.point_map) || DotProduct(d,d)>=TRAIL_STEP*TRAIL_STEP ||
       realtime-tr.point_at>=TRAIL_EVERY){
        trail_row("point","");
        VectorCopy(p->v.origin,tr.origin);Q_snprintf(tr.point_map,sizeof(tr.point_map),"%s",sv.name);
        tr.point_at=realtime;tr.have_point=1;tr.points++;
    }
    watch_keep(&tr.w,world,at);
    Q_snprintf(tr.last_map,sizeof(tr.last_map),"%s",sv.name);
}
/* aw_interact.c's say: a goto's or an interact's start, its points and its end (aw_route.h); a note is not kept */
void AW_TrailGoto(const char *text){
    const char *kind=NULL;
    if(!aw_trail_on || !text)return;
    if(!strncmp(text,"goto: start: ",13) || !strncmp(text,"interact: start: ",17) || !strncmp(text,"goto: route \"",13))
        kind="leg";
    else if(!strncmp(text,"goto: route: ",13) || !strncmp(text,"goto: waypoint: ",16))
        kind=strstr(text," reached: ")?"road-point":"leg";
    else if(!strncmp(text,"goto: done: failed",18) || !strncmp(text,"interact: done: failed",22))kind="goto-fail";
    else if(!strncmp(text,"goto: done: ",12) || !strncmp(text,"interact: done: ",16))kind="leg";
    if(!kind)return;
    trail_row(kind,text);
    tr.events++;
}
/* aw_events.c: a line of the kinds the trail keeps (TRAIL_KINDS), its Event words */
static void trail_event(unsigned kind,const char *text){
    const char *k=NULL;
    if(!aw_trail_on || !text)return;
    if(kind&(AW_EV_ATTACK|AW_EV_DEATH))k="fight";
    else if(kind&AW_EV_DIALOGUE)k=!strncmp(text,"Dialogue opened",15)?"talk":NULL;
    else if(kind&AW_EV_ITEM)k=!strncmp(text,"Item added",10)?"take":"drop";
    if(!k)return;
    trail_row(k,text);
    tr.events++;
}
static void trail_off(const char *why){
    char detail[120];
    Q_snprintf(detail,sizeof(detail),"dbg writemap off (%s)",why);
    trail_row("off",detail);
    trail_write();
    Con_Printf("writemap: off: %s, %lu rows (%lu points, %lu events)%s\n",tr.rel,tr.rows,tr.points,tr.events,
               tr.failures?"; some rows could not be written":"");
    free(tr.buf);
    aw_trail_on=0;
    AW_EventsTrail(0,NULL);
    memset(&tr,0,sizeof(tr));
    frame_set();
}
static void trail_on(const char *name){
    char detail[160];int k,fresh;
    if(aw_trail_on){Con_Printf("writemap: on already, into %s (dbg writemap off first)\n",tr.rel);return;}
    memset(&tr,0,sizeof(tr));
    if(name){
        if(!AW_ShotNameOk(name)){
            Con_Printf("writemap: refused: \"%s\": a name is 1 to %d of A-Z a-z 0-9 - _ (NAME.csv keeps to the 30 characters "
                       "of the Amiga's file system)\n",name,AW_SHOTLOG_NAME);
            return;
        }
        Q_snprintf(tr.name,sizeof(tr.name),"%s",name);
        Q_snprintf(tr.rel,sizeof(tr.rel),"logs/writemap/%s.csv",name);
    }else{
        for(k=1;k<=TRAIL_LAST;k++){
            Q_snprintf(tr.rel,sizeof(tr.rel),"logs/writemap/trail%04d.csv",k);
            if(!AW_ShotLogExists(tr.rel))break;
        }
        if(k>TRAIL_LAST){Con_Printf("writemap: refused: logs/writemap/ holds trail0001 to trail%04d already\n",TRAIL_LAST);
                         memset(&tr,0,sizeof(tr));return;}
        Q_snprintf(tr.name,sizeof(tr.name),"trail%04d",k);
    }
    AW_ShotLogFolder("logs");AW_ShotLogFolder("logs/writemap");
    if(!(tr.buf=(char *)AW_TryMalloc(TRAIL_BUFFER))){Con_Printf("writemap: no memory for the trail\n");
                                                      memset(&tr,0,sizeof(tr));return;}
    fresh=!AW_ShotLogExists(tr.rel);
    tr.started=realtime;tr.written=realtime;
    if(fresh){
        Q_snprintf(detail,sizeof(detail),"# aw-trail 1 name=%s build=%s\n" TRAIL_HEADER "\n",tr.name,AMIWIND_VERSION);
        trail_put(detail);
    }
    trail_write();
    if(tr.failures){Con_Printf("writemap: %s could not be written\n",tr.rel);free(tr.buf);memset(&tr,0,sizeof(tr));return;}
    if(AW_RemoteLogging()){
        Q_snprintf(detail,sizeof(detail),"wmap: # aw-trail 1 name=%s build=%s\n",tr.name,AMIWIND_VERSION);AW_RemoteLog(detail);
        AW_RemoteLog("wmap: # " TRAIL_HEADER "\n");
    }
    aw_trail_on=1;
    AW_EventsTrail(TRAIL_KINDS,trail_event);
    Q_snprintf(detail,sizeof(detail),"dbg writemap on %s (build %s)",tr.name,AMIWIND_VERSION);
    trail_row("on",detail);
    frame_set();
    Con_Printf("writemap: on, into %s: a point every %d units moved or %d s, each change of place, the goto's legs and "
               "points, fights, talks and items; dbg writemap off ends it\n",tr.rel,(int)TRAIL_STEP,(int)TRAIL_EVERY);
}
static void writemap_usage(void){
    Con_Printf("dbg writemap on [NAME] / off; alone: status. The trail of the walk into logs/writemap/NAME.csv (no NAME: "
               "trail0001 on, the first free), and wmap: lines in the remote console's log (docs/FS-UAE-DEVELOPMENT.md "
               "\"The trail of a run\")\n");
}
static void writemap_command(void){
    const char *w=Cmd_Argc()>1?Cmd_Argv(1):"";
    if((!w[0] || is(w,"status")) && Cmd_Argc()<=2){
        if(aw_trail_on)Con_Printf("writemap: on, into %s: %lu rows (%lu points, %lu events) in %ld s\n",tr.rel,tr.rows,
                                  tr.points,tr.events,(long)(realtime-tr.started));
        else Con_Printf("writemap: off\n");
        return;
    }
    if(is(w,"off") && Cmd_Argc()==2){if(aw_trail_on)trail_off("asked");else Con_Printf("writemap: off\n");return;}
    if(is(w,"on") && Cmd_Argc()<=3){trail_on(Cmd_Argc()==3?Cmd_Argv(2):NULL);return;}
    writemap_usage();
}
/* host.c Host_Shutdown: the trail's last rows written */
void AW_TrailQuit(void){if(aw_trail_on)trail_off("quit");}

/* New Game and dbg restartgame: nothing records or plays, nothing held (aw_reset.h); the trail, a debug switch as dbg
 * events and dbg logtofile are, goes on (its rows show the new game) */
static void route_reset(int new_game){
    (void)new_game;
    end_run();
}
void AW_DbgRouteInit(void){
    Cmd_AddCommand("aw_route",route_command);   /* dbg route */
    Cmd_AddCommand("aw_writemap",writemap_command);   /* dbg writemap (DBG-WRITEMAP-ROUTE-77) */
    AW_ResetRegister("dbg route",route_reset,NULL);
    aw_route_frame=NULL;
}
