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
 * AW_ROUTE_TEXT, about 19 KB) only while it is written or read; New Game ends both. */
#include <stdarg.h>
#include "quakedef.h"
#include "amiwind_version.h"
#include "aw_world.h"
#include "aw_reset.h"
#include "aw_tryalloc.h"
#include "aw_security.h"      /* the load door under the crosshair: AW_SceneAimedLoadDoor */
#include "aw_interact.h"      /* the place's words, and how the last goto or interact ended */
#include "aw_route.h"
#ifdef AMIGA
#include <proto/dos.h>
#else
#include <sys/stat.h>
#include <dirent.h>
#endif

int AW_SceneStarting(void);   /* aw_scene.c */
extern void (*aw_interact_frame)(usercmd_t *cmd);   /* aw_interact.c: a dbg goto or interact runs, else NULL */

void (*aw_route_frame)(void);

#define DOOR_SEEN 3.0         /* seconds before a scene change in which the aimed load door counts as the one used */
#define START_WAIT 2.0        /* seconds a goto or interact the play asked for may take to start */
#define ARRIVE_WAIT 60.0      /* seconds after a door's use for the next place to be there */
#define LIST_MAX 64

enum {RT_OFF,RT_RECORD,RT_PLAY};
enum {PL_LEG,PL_LEG_START,PL_LEG_RUN,PL_DOOR,PL_DOOR_START,PL_DOOR_RUN,PL_ARRIVE};
static struct {
    int mode;
    char name[AW_ROUTE_NAME];
    aw_route_t *r;
    double started;
    /* a recording: the place of the last frame, the last aimed load door and when */
    int world;char map[AW_ROUTE_MAP];float at[3];int have;
    unsigned long door;double door_at,last_play;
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
static void end_run(void){
    if(rt.r)free(rt.r);
    memset(&rt,0,sizeof(rt));
    aw_route_frame=NULL;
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
    edict_t *p;float at[3];int world,changed;unsigned door=0;char words[256];
    if(!in_play())return;   /* a load: the place after it is read once it is in play */
    p=player();
    world=place_of(p,at);
    if(AW_SceneAimedLoadDoor(&door,NULL,NULL,0) && door){rt.door=door;rt.door_at=realtime;}
    changed=world!=rt.world || (!world && strcmp(sv.name,rt.map));
    /* a door into the same place (a map loaded again under its name): a jump no walk makes in a frame */
    if(!changed && rt.have && (at[0]-rt.at[0])*(at[0]-rt.at[0])+(at[1]-rt.at[1])*(at[1]-rt.at[1])>
       AW_ROUTE_JUMP*AW_ROUTE_JUMP)changed=1;
    if(changed){
        /* the door aimed within DOOR_SEEN before the last frame in play ahead of the change (the load's own time apart) */
        int by_door=rt.door && rt.last_play-rt.door_at<=DOOR_SEEN;
        words_here(words,sizeof(words));
        if(!AW_DbgRouteLeave(rt.r,by_door?1:2,by_door?rt.door:0,world,sv.name,words,at,facing()))
            Con_Printf("route: %s is full (%d points, %d places): the way after here is not kept\n",rt.name,
                       rt.r->points,rt.r->segs);
        else Con_Printf("route: %s: %s; now %s\n",rt.name,by_door?"a door":"a gap (no door under the crosshair: a "
                        "travel, a script or a teleport; a play stops there)",words);
        if(by_door)Con_Printf("route: %s: the door is reference %lu\n",rt.name,rt.door);
        rt.door=0;
    }else if(!rt.r->full)AW_DbgRouteSample(rt.r,at,facing());
    rt.world=world;Q_snprintf(rt.map,sizeof(rt.map),"%s",world?"":sv.name);VectorCopy(at,rt.at);rt.have=1;
    rt.last_play=realtime;
}
static void record_start(const char *name){
    edict_t *p=player();float at[3];char words[256];
    if(!AW_DbgRouteNameOk(name)){Con_Printf("route: a name is 1 to 31 of A-Z a-z 0-9 - _\n");return;}
    if(!p || !in_play()){Con_Printf("route: start a game first (the player in play)\n");return;}
    if(!(rt.r=(aw_route_t *)AW_TryMalloc(sizeof(aw_route_t)))){Con_Printf("route: no memory for a route\n");return;}
    AW_DbgRouteClear(rt.r);
    rt.world=place_of(p,at);
    Q_snprintf(rt.map,sizeof(rt.map),"%s",rt.world?"":sv.name);VectorCopy(at,rt.at);rt.have=1;rt.last_play=realtime;
    words_here(words,sizeof(words));
    AW_DbgRouteBegin(rt.r,rt.world,sv.name,words,at,facing());
    rt.mode=RT_RECORD;rt.started=realtime;
    Q_snprintf(rt.name,sizeof(rt.name),"%s",name);
    aw_route_frame=record_frame;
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
    aw_route_frame=play_frame;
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
/* New Game and dbg restartgame: nothing records or plays, nothing held (aw_reset.h) */
static void route_reset(int new_game){
    (void)new_game;
    end_run();
}
void AW_DbgRouteInit(void){
    Cmd_AddCommand("aw_route",route_command);   /* dbg route */
    AW_ResetRegister("dbg route",route_reset,NULL);
    aw_route_frame=NULL;
}
