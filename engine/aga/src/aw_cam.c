/* SPDX-License-Identifier: GPL-2.0-or-later
 * dbg cam: named camera marks (docs/CAMERA_MARKS.md). One console command,
 * aw_cam, reached through the on-disk dbg catalogue:
 *
 *   dbg cam mark NAME     save the current shot as a private mark
 *   dbg cam recall NAME   restore a public or private mark
 *   dbg cam list          the marks of both files
 *   dbg cam orbit ...     circle the crosshair target (the camera itself: aw_view.c)
 *   dbg cam pan ...       a tripod pan from the view now (also dbg pan cam)
 *   dbg cam track ...     a steadicam glide from the view now, forward or to a mark
 *
 * Public marks: camera-marks.txt in the game data (config/camera-marks.txt in
 * the repository: the benchmark cameras, bug-evidence spots). Private marks:
 * saves/camera-marks.txt in the game folder, written by dbg cam mark; a public
 * name cannot be taken by a private mark. Both files are read on the command
 * only, line by line (nothing resident but this code). The line format is in
 * aw_cam_rules.c. A recall travels as dbg tp does (the same map load, arrival
 * placement and checks; nothing else is touched on arrival) or, for a mark on a
 * map, places the camera exactly there in noclip; the camera modes' detached
 * player (no enemy notices, no triggers) is later work (docs/PLAN-v0.0.42.md 1.2c).
 * The names mark and recall live under "cam" so they never read as the game's
 * Mark and Recall spells. */
#include "quakedef.h"
#include "aw_links.h"
#include <errno.h>
#ifdef AMIGA
#include <proto/dos.h>
#else
#include <sys/stat.h>
#endif
#include "aw_cam.h"
#include "aw_clock.h"
#include "aw_world.h"
#include "aw_view.h"
#include "aw_inspect.h"
#include "aw_tryalloc.h"
#include "aw_debuguse.h"
#include "aw_look.h"   /* a mark's pitch: the player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76) */

extern cvar_t aw_drawdistance;
extern void AW_SetDrawDistance(int value);

#define PUBLIC_FILE "camera-marks.txt"

static int read_line(FILE *f,int *left,char *line) {
    int n=0,c;
    if(*left<=0)return 0;
    while(*left>0){
        c=fgetc(f);
        if(c==EOF){if(!n)return 0;break;}
        --*left;
        if(c=='\n')break;
        if(c=='\r')continue;
        if(n>=AW_CAM_LINE-1)return -1;
        line[n++]=(char)c;
    }
    line[n]=0;return 1;
}
static int private_path(char *out,int size,const char *leaf) {
    int n=snprintf(out,size,"%s/saves%s%s",com_gamedir,leaf?"/":"",leaf?leaf:"");
    return n>0 && n<size;
}
/* A marks file: PUBLIC from the game data (the member size of a PAK entry),
 * else the private file. NULL when absent; *bad when its header is wrong. */
static FILE *open_marks(int public_file,int *left,int *bad) {
    FILE *f=NULL;char line[AW_CAM_LINE],path[256];
    *bad=0;
    if(public_file){*left=COM_FOpenFile(PUBLIC_FILE,&f);if(!f)return NULL;}
    else{
        if(!private_path(path,sizeof(path),PUBLIC_FILE) || !(f=fopen(path,"rb")))return NULL;
        *left=AW_CAM_FILE_BYTES;
    }
    if(*left>AW_CAM_FILE_BYTES || read_line(f,left,line)!=1 || strcmp(line,AW_CAM_MAGIC)){
        fclose(f);*bad=1;return NULL;
    }
    return f;
}
static const char *file_label(int public_file){return public_file?"public marks (" PUBLIC_FILE ")":"private marks (saves/" PUBLIC_FILE ")";}
/* NAME in one file: 1 found, 0 not there, -1 the file is invalid. */
static int find_in(int public_file,const char *name,aw_cam_mark_t *m) {
    FILE *f;int left,bad,status,parsed,found=0;char line[AW_CAM_LINE];
    f=open_marks(public_file,&left,&bad);
    if(!f)return bad?-1:0;
    while((status=read_line(f,&left,line))>0){
        parsed=AW_CamParse(line,m);
        if(parsed<0){status=-1;break;}
        if(parsed && AW_CamSameName(m->name,name)){found=1;break;}
    }
    if(!found && status==0 && !feof(f) && left<=0 && !public_file)status=-1;  /* a private file over the limit */
    fclose(f);
    if(status<0 && !found){Con_Printf("Camera marks: %s has an invalid line or is too large.\n",file_label(public_file));return -1;}
    return found;
}
static edict_t *player(void) {
    if(!sv.active || svs.maxclients!=1 || cls.state!=ca_connected || !svs.clients){
        Con_Printf("Camera marks: start the local scene first.\n");return NULL;
    }
    return svs.clients[0].edict;
}
static void describe(const aw_cam_mark_t *m,const char *where) {
    char line[AW_CAM_LINE];
    if(!AW_CamFormat(m,line,sizeof(line)))return;
    Con_Printf(" %s%s\n",line,where);
}
static void list_command(void) {
    FILE *f;int file,left,bad,status,shown=0;char line[AW_CAM_LINE];aw_cam_mark_t m;
    for(file=1;file>=0;file--){
        f=open_marks(file,&left,&bad);
        if(!f){if(bad)Con_Printf("Camera marks: %s has an invalid header or is too large.\n",file_label(file));continue;}
        Con_Printf("%s: name|place|position|yaw pitch|time|headlamp|fog|note\n",file_label(file));
        while((status=read_line(f,&left,line))>0){
            status=AW_CamParse(line,&m);
            if(status<0){Con_Printf("Camera marks: invalid line in %s.\n",file_label(file));break;}
            if(status){describe(&m,"");shown++;}
        }
        fclose(f);
    }
    if(!shown)Con_Printf("No camera marks. dbg cam mark NAME saves the current shot.\n");
}
/* 0 = not recalled, 1 = in place, 2 = travelling */
static int recall_command(const char *name) {
    aw_cam_mark_t m;int found,result;char command[32];
    if(!AW_CamValidName(name)){Con_Printf("Usage: dbg cam recall NAME (dbg cam list shows the marks)\n");return 0;}
    found=find_in(1,name,&m);
    if(found==0)found=find_in(0,name,&m);
    if(found<=0){if(!found)Con_Printf("No camera mark \"%s\"; dbg cam list shows the marks.\n",name);return 0;}
    if(!player())return 0;
    /* As the benchmark method does: the clock held, then the time, the headlamp
     * and the fog distance, then the travel. */
    if(m.time>=0){
        Cvar_SetValue("aw_daynightcycle",0);
        snprintf(command,sizeof(command),"aw_set_time %04d",m.time);
        Cmd_ExecuteString(command,src_command);
    }
    if(m.headlamp>=0)Cvar_SetValue("aw_headlamp",m.headlamp);
    if(m.fog>=0)AW_SetDrawDistance(m.fog);
    result=AW_SceneShot(m.global,m.map,m.point,m.has_z,m.yaw,m.pitch);
    if(!result){Con_Printf("Camera mark %s: travel unavailable here (no map on this disk holds it, or play is restricted); position unchanged.\n",m.name);return 0;}
    AW_DebugUse(AW_DEBUG_USE_TELEPORT);   /* SAVE-ANCESTRY-75: the debug-use mark */
    Con_Printf("Camera mark %s%s\n",m.name,result==1?": in place.":": travelling.");
    if(m.note[0])Con_Printf(" %s\n",m.note);
    return result;
}
static int make_folder(const char *directory) {
#ifdef AMIGA
    BPTR lock=CreateDir((char *)directory);
    if(lock){UnLock(lock);return 0;}
    return IoErr()==ERROR_OBJECT_EXISTS?0:-1;
#else
    return mkdir(directory,0777)==0 || errno==EEXIST?0:-1;
#endif
}
/* The saves folder of the game, created when missing (also for timedemo results, aw_rcount.c). */
int AW_CamSavesFolder(char *out,int size) {
    return private_path(out,size,NULL) && make_folder(out)>=0;
}
/* The shot now, as a mark on this map at the exact point. */
static int current_shot(edict_t *p,const char *name,aw_cam_mark_t *m) {
    int year,month,day,hour,minute;float yaw,pitch,global[3];
    memset(m,0,sizeof(*m));
    Q_strcpy_bounded(m->name,name,sizeof(m->name));
    if(strlen(sv.name)>=sizeof(m->map))return 0;
    strcpy(m->map,sv.name);
    VectorCopy(p->v.origin,m->point);m->has_z=1;
    yaw=cl.viewangles[1]-360.0f*(float)floor(cl.viewangles[1]/360.0f);
    yaw=(float)floor(yaw*100.0f+.5f)/100.0f;if(yaw>=360)yaw=0;
    pitch=AW_LOOK_CLAMP(cl.viewangles[0]);   /* the look range (aw_look.h; 80 before, a view past it was cut) */
    m->yaw=yaw;m->pitch=pitch;
    if(AW_ClockEnsure()){AW_ClockDate(&year,&month,&day,&hour,&minute);m->time=hour*100+minute;}else m->time=-1;
    m->headlamp=Cvar_VariableValue("aw_headlamp")!=0;
    /* the player's own fog distance; with Auto on (REGIONAL-DRAW-DISTANCE-68) "-": the recall keeps Auto, and the
     * place's own default makes the same picture */
    if(AW_DrawDistanceAuto())m->fog=-1;
    else{m->fog=(int)aw_drawdistance.value;if(m->fog<100)m->fog=100;if(m->fog>4096)m->fog=4096;}
    if(AW_WorldToSource(sv.name,p->v.origin,global))
        snprintf(m->note,sizeof(m->note),"marked in game; global %ld %ld %ld",(long)global[0],(long)global[1],(long)global[2]);
    else snprintf(m->note,sizeof(m->note),"marked in game");
    return 1;
}
static void mark_command(const char *name) {
    edict_t *p;aw_cam_mark_t m,old;FILE *f,*out;int left,bad,status,used=0,n,replaced=0;
    char line[AW_CAM_LINE],path[256],*kept;
    if(!AW_CamValidName(name)){Con_Printf("Usage: dbg cam mark NAME (1..31 of A-Z a-z 0-9 _ - .)\n");return;}
    status=find_in(1,name,&old);
    if(status<0)return;
    if(status){Con_Printf("\"%s\" is a public camera mark; choose another name.\n",name);return;}
    if(!(p=player()))return;
    if(!current_shot(p,name,&m) || !AW_CamFormat(&m,line,sizeof(line))){Con_Printf("Camera mark: this shot cannot be written.\n");return;}
    kept=AW_TryMalloc(AW_CAM_FILE_BYTES);if(!kept){Con_Printf("Camera mark: no memory.\n");return;}
    kept[0]=0;
    f=open_marks(0,&left,&bad);
    if(!f && bad){free(kept);Con_Printf("Camera mark: the private marks file is invalid; not overwritten.\n");return;}
    if(f){
        char row[AW_CAM_LINE];
        while((status=read_line(f,&left,row))>0){
            if(AW_CamParse(row,&old)==1 && AW_CamSameName(old.name,name)){replaced=1;continue;}
            n=(int)strlen(row);
            if(used+n+2>=AW_CAM_FILE_BYTES-AW_CAM_LINE-8){status=-1;break;}
            memcpy(kept+used,row,n);used+=n;kept[used++]='\n';kept[used]=0;
        }
        fclose(f);
        if(status<0){free(kept);Con_Printf("Camera mark: the private marks file is invalid or full; not overwritten.\n");return;}
    }
    /* The whole file was read above and is written again in one go (the C
     * library's rename is not linked on the Amiga). */
    if(!private_path(path,sizeof(path),NULL) || make_folder(path)<0 || !private_path(path,sizeof(path),PUBLIC_FILE)){
        free(kept);Con_Printf("Camera mark: cannot create the saves folder.\n");return;
    }
    out=fopen(path,"wb");
    if(!out){free(kept);Con_Printf("Camera mark: cannot write saves/" PUBLIC_FILE ".\n");return;}
    status=fprintf(out,"%s\n%s%s\n",AW_CAM_MAGIC,kept,line)>0;
    status=fclose(out)==0 && status;
    free(kept);
    if(!status){Con_Printf("Camera mark: cannot write saves/" PUBLIC_FILE ".\n");return;}
    Con_Printf("Camera mark %s %s: %s\n",name,replaced?"replaced":"saved",line);
}
/* ---- dbg cam orbit (the camera itself: aw_view.c) ---- */
#define ORBIT_RATE AW_CAM_ORBIT_RATE   /* degrees a second: one orbit in 10 s (aw_cam.h) */
#define ORBIT_USAGE "Usage: dbg cam orbit [photo] [speed DEG] [ref N | mark NAME] / dbg cam orbit speed DEG / dbg cam orbit off\n"
static int number_arg(const char *text,double low,double high,float *out) {
    char *end;double value;const char *p;
    if(!*text || strlen(text)>16)return 0;
    for(p=text;*p;p++)if(!((*p>='0' && *p<='9') || *p=='-' || *p=='+' || *p=='.'))return 0;
    value=Q_strtod(text,&end);
    if(end==text || *end || !(value>=low && value<=high))return 0;
    *out=(float)value;return 1;
}
/* The centre an orbit takes for entity I: the middle of its drawn frame (dbg ent's pick), else of its box. */
static void entity_focal(int i,edict_t *e,vec3_t focal) {
    if(i<cl.num_entities && AW_InspectFrameCentre(&cl_entities[i],focal))return;
    VectorAdd(e->v.absmin,e->v.absmax,focal);VectorScale(focal,.5f,focal);
}
/* The live edict with original reference REF (the converter's aw_ref field). */
static int ref_target(long ref,int *number,vec3_t focal) {
    int i;edict_t *e;eval_t *v;
    for(i=1;i<sv.num_edicts;i++){
        e=EDICT_NUM(i);if(e->free)continue;
        v=GetEdictFieldValue(e,"aw_ref");
        if(!v || (long)v->_float!=ref)continue;
        *number=i;entity_focal(i,e,focal);return 1;
    }
    return 0;
}
int AW_CamRefEdict(long ref) {int number=0;vec3_t focal;return ref_target(ref,&number,focal)?number:0;}
/* The middle of entity I's whole drawn box in the world and the box's half extents (map units): its model's own box,
 * the domain every frame and every skeletal pose is drawn in (model.c: kept resident with the model), each axis
 * scaled as the renderer scales it, turned with the entity as AW_InspectFrameCentre turns a frame's box. 0 when the
 * entity has no alias model (the caller then centres on its drawn frame, as before). NPCGALLERY-TURN-FRAMING-70: the
 * current frame's box is not what a skeletal model draws (r_alias.c R_AliasEntityBox), so the turn centred off the
 * model and a cliff racer's raised wing left the picture. */
static int model_frame(int i,edict_t *e,vec3_t focal,float half[3]) {
    model_t *m;entity_t *drawn=i<cl.num_entities?&cl_entities[i]:NULL;const float *origin=e->v.origin,*turn=e->v.angles;
    vec3_t forward,right,up,angles,centre;int j,index=(int)e->v.modelindex;float s;
    if(drawn && !drawn->model)drawn=NULL;           /* not drawn yet: the server's model, origin and angles */
    m=drawn?drawn->model:index>0 && index<MAX_MODELS?sv.models[index]:NULL;
    if(!m || m->type!=mod_alias)return 0;
    if(drawn){origin=drawn->origin;turn=drawn->angles;}
    for(j=0;j<3;j++){
        s=drawn?R_AliasAxisScale(drawn,j):1;
        centre[j]=(m->mins[j]+m->maxs[j])*.5f*s;
        half[j]=(m->maxs[j]-m->mins[j])*.5f*s;
    }
    VectorCopy(turn,angles);angles[PITCH]=-angles[PITCH];
    AngleVectors(angles,forward,right,up);
    for(j=0;j<3;j++)focal[j]=origin[j]+centre[0]*forward[j]-centre[1]*right[j]+centre[2]*up[j];
    return 1;
}
/* The model gallery's turn (aw_gallery.c R, NPCGALLERY-ORBIT-HOTKEY-70): this orbit around the model on show, by its
 * number as dbg cam orbit ref N takes one (no second orbit: the same start, keys and end), framed on the model's
 * whole drawn box: the centre at its middle and the distance at which all of it stays in the picture from every side
 * (aw_cam_rules.c AW_CamFrameDistance, NPCGALLERY-TURN-FRAMING-70). */
int AW_CamOrbitEntity(int number,int photo,float rate) {
    vec3_t focal;edict_t *e;float half[3],distance=0;
    if(!sv.active || number<=0 || number>=sv.num_edicts || (e=EDICT_NUM(number))->free){
        Con_Printf("Orbit: no such entity on this map.\n");return 0;
    }
    /* the view's half width at distance 1 as the renderer projects it (r_main.c), its half height by the engine's own
     * tangent (mathlib.c Q_TanRad: no C library sine or tangent, which reach the 68040's unimplemented instructions) */
    if(model_frame(number,e,focal,half))
        distance=AW_CamFrameDistance(half,r_refdef.horizontalFieldOfView*.5f,Q_TanRad(r_refdef.fov_y*(float)(M_PI/360)));
    else entity_focal(number,e,focal);
    return AW_ViewOrbitStart(number,focal,photo,rate,distance);
}
static void orbit_command(int argc) {
    char mark[AW_CAM_NAME];int i,photo=0,have_ref=0,have_mark=0,off=0,speed=0,number=0,result;float rate=ORBIT_RATE,ref=0;vec3_t focal;
    mark[0]=0;
    for(i=2;i<argc;i++){
        char *w=Cmd_Argv(i);
        if(!Q_strcasecmp(w,"photo"))photo=1;
        else if(!Q_strcasecmp(w,"off") || !Q_strcasecmp(w,"stop"))off=1;
        else if(!Q_strcasecmp(w,"speed") && i+1<argc && number_arg(Cmd_Argv(i+1),-360,360,&rate)){i++;speed=1;}
        else if(!Q_strcasecmp(w,"ref") && i+1<argc && number_arg(Cmd_Argv(i+1),1,16777216,&ref)){i++;have_ref=1;}
        else if(!Q_strcasecmp(w,"mark") && i+1<argc && AW_CamValidName(Cmd_Argv(i+1))){Q_strcpy_bounded(mark,Cmd_Argv(i+1),sizeof(mark));i++;have_mark=1;}
        else{Con_Printf(ORBIT_USAGE);return;}
    }
    if(off){if(AW_ViewOrbitActive())AW_ViewOrbitEnd(1);else{AW_ViewOrbitEnd(0);Con_Printf("Orbit: not running.\n");}return;}
    if((have_ref && have_mark) || (off && argc>3)){Con_Printf(ORBIT_USAGE);return;}
    if(speed && argc==4 && AW_ViewOrbitActive()){AW_ViewOrbitSpeed(rate);return;}
    if(!player())return;
    if(have_mark){
        /* the mark's shot first (its travel, clock, headlamp, fog); then its subject */
        if(AW_ViewOrbitActive())AW_ViewOrbitEnd(0);
        result=recall_command(mark);
        if(!result)return;
        AW_ViewOrbitPending(photo,rate);
        Con_Printf("Orbit: starts on what the shot shows once it has arrived.\n");return;
    }
    if(have_ref){
        if(!ref_target((long)ref,&number,focal)){Con_Printf("Orbit: no entity with reference %ld on this map.\n",(long)ref);return;}
    }else{
        result=AW_InspectTarget(&number,focal);
        if(result<0){Con_Printf("Orbit: the camera is inside collision; move the view.\n");return;}
        if(!result){Con_Printf("Orbit: nothing under the crosshair within reach.\n");return;}
    }
    if(AW_ViewOrbitStart(number,focal,photo,rate,0))
        Con_Printf("Orbit around %s%s.\n",number?"entity ":"the point under the crosshair",number?va("%ld",(long)number):"");
}
/* ---- dbg cam pan and dbg cam track (the shots themselves: aw_view.c, the timeline: aw_cam_rules.c) ---- */
#define PAN_USAGE "Usage: dbg cam pan [DEGREES] [HOLD] [speed DEG] [photo] / dbg cam pan off (also dbg pan cam): DEGREES " \
    "default 360, negative to the left; HOLD seconds on each end frame, default 3\n"
#define TRACK_USAGE "Usage: dbg cam track [SPEED] forward N [HOLD] / dbg cam track [SPEED] to MARK [HOLD] (also speed U, " \
    "hold S, photo) / dbg cam track off\n"
/* A shot's line: in the console and the log, never a notify line over the shot (console.c con_notify_quiet). */
extern int con_notify_quiet;
static void quiet_line(const char *line) {con_notify_quiet=1;Con_Printf("%s",line);con_notify_quiet=0;}
static int shot_off(const char *what) {
    if(AW_ViewCameraMove()==AW_VIEW_CAM_NONE){Con_Printf("Camera %s: not running.\n",what);return 1;}
    AW_ViewOrbitEnd(1);return 1;
}
/* dbg cam pan [DEGREES] [HOLD] [speed DEG] [photo]: a tripod pan from the view now. The default speed is the field of
 * view over AW_CAM_PAN_CROSS seconds (aw_cam.h; 15 degrees a second at the field of view of 90). */
static void pan_command(int argc) {
    int i,numbers=0,photo=0,off=0;float degrees=360,hold=AW_CAM_SHOT_HOLD,speed=0,value;char line[160];
    for(i=2;i<argc;i++){
        char *w=Cmd_Argv(i);
        if(!Q_strcasecmp(w,"photo"))photo=1;
        else if(!Q_strcasecmp(w,"off") || !Q_strcasecmp(w,"stop"))off=1;
        else if(!Q_strcasecmp(w,"speed") && i+1<argc && number_arg(Cmd_Argv(i+1),1,AW_CAM_PAN_SPEED_MAX,&speed))i++;
        else if(!Q_strcasecmp(w,"hold") && i+1<argc && number_arg(Cmd_Argv(i+1),0,AW_CAM_SHOT_HOLD_MAX,&hold))i++;
        else if(numbers==0 && number_arg(w,-AW_CAM_PAN_DEGREES_MAX,AW_CAM_PAN_DEGREES_MAX,&value) && (value>=1 || value<=-1)){
            degrees=value;numbers++;
        }
        else if(numbers==1 && number_arg(w,0,AW_CAM_SHOT_HOLD_MAX,&value)){hold=value;numbers++;}
        else{Con_Printf(PAN_USAGE);return;}
    }
    if(off){if(argc>3)Con_Printf(PAN_USAGE);else shot_off("pan");return;}
    if(!player())return;
    if(!speed)speed=AW_CamPanSpeed(r_refdef.fov_x);
    if(!AW_ViewPanStart(degrees,speed,hold,photo))return;
    snprintf(line,sizeof(line),"Camera pan: %.0f degrees to the %s at %.1f degrees a second (field of view %.0f).\n",
             degrees<0?-degrees:degrees,degrees<0?"left":"right",speed,r_refdef.fov_x);
    quiet_line(line);
}
/* The camera point a mark's shot is taken from on this map: its player's eye (a map mark holds the player's origin;
 * a global mark with Z names the floor; without Z the floor dbg tp X Y finds, AW_MapPlace asked and the player put
 * back where it stood). 0 = the mark is not on this map. */
static int mark_eye(edict_t *p,const aw_cam_mark_t *m,vec3_t eye) {
    vec3_t local,keep_origin,keep_old,keep_velocity;float point[3],keep_flags;
    if(!m->global){
        if(strcmp(m->map,sv.name))return 0;
        VectorCopy(m->point,local);
    }else{
        point[0]=m->point[0];point[1]=m->point[1];point[2]=m->has_z?m->point[2]:0;
        if(!AW_SourceToWorld(sv.name,point,local) || !AW_WorldContains(sv.name,local))return 0;
        if(m->has_z)local[2]-=p->v.mins[2];          /* the floor: the standing origin above it */
        else{
            VectorCopy(p->v.origin,keep_origin);VectorCopy(p->v.oldorigin,keep_old);VectorCopy(p->v.velocity,keep_velocity);
            keep_flags=p->v.flags;
            if(!AW_MapPlace(p,local))return 0;
            VectorCopy(p->v.origin,local);
            VectorCopy(keep_origin,p->v.origin);VectorCopy(keep_old,p->v.oldorigin);VectorCopy(keep_velocity,p->v.velocity);
            p->v.flags=keep_flags;SV_LinkEdict(p,false);
        }
    }
    VectorCopy(local,eye);eye[2]+=p->v.view_ofs[2];
    return 1;
}
/* dbg cam track [SPEED] forward N [HOLD] / to MARK [HOLD]: a steadicam glide from the view now. */
static void track_command(int argc) {
    int i,numbers=0,photo=0,off=0,have_n=0,have_mark=0,found;float speed=AW_CAM_TRACK_SPEED,hold=AW_CAM_SHOT_HOLD,n=0,value;
    char mark[AW_CAM_NAME],line[200];vec3_t to,angles,forward,right,up;float view_turn[2];edict_t *p;aw_cam_mark_t m;
    mark[0]=0;
    for(i=2;i<argc;i++){
        char *w=Cmd_Argv(i);
        if(!Q_strcasecmp(w,"photo"))photo=1;
        else if(!Q_strcasecmp(w,"off") || !Q_strcasecmp(w,"stop"))off=1;
        else if(!Q_strcasecmp(w,"speed") && i+1<argc && number_arg(Cmd_Argv(i+1),1,AW_CAM_TRACK_SPEED_MAX,&speed))i++;
        else if(!Q_strcasecmp(w,"hold") && i+1<argc && number_arg(Cmd_Argv(i+1),0,AW_CAM_SHOT_HOLD_MAX,&hold))i++;
        else if(!have_n && !have_mark && !Q_strcasecmp(w,"forward") && i+1<argc &&
                number_arg(Cmd_Argv(i+1),-AW_CAM_TRACK_MAX,AW_CAM_TRACK_MAX,&n) && (n>=1 || n<=-1)){i++;have_n=1;}
        else if(!have_n && !have_mark && !Q_strcasecmp(w,"to") && i+1<argc && AW_CamValidName(Cmd_Argv(i+1))){
            Q_strcpy_bounded(mark,Cmd_Argv(i+1),sizeof(mark));i++;have_mark=1;
        }
        else if(!have_n && !have_mark && !numbers && number_arg(w,1,AW_CAM_TRACK_SPEED_MAX,&value)){speed=value;numbers++;}
        else if((have_n || have_mark) && number_arg(w,0,AW_CAM_SHOT_HOLD_MAX,&value))hold=value;
        else{Con_Printf(TRACK_USAGE);return;}
    }
    if(off){if(argc>3)Con_Printf(TRACK_USAGE);else shot_off("track");return;}
    if(!have_n && !have_mark){Con_Printf(TRACK_USAGE);return;}
    if(!(p=player()))return;
    if(have_n){
        /* along the view's heading, level: the height and the pitch kept */
        angles[PITCH]=0;angles[YAW]=r_refdef.viewangles[YAW];angles[ROLL]=0;
        AngleVectors(angles,forward,right,up);
        VectorMA(r_refdef.vieworg,n,forward,to);
        if(!AW_ViewTrackStart(to,NULL,speed,hold,photo))return;
        snprintf(line,sizeof(line),"Camera track: %.0f units %s at %.0f units a second.\n",n<0?-n:n,
                 n<0?"back":"forward",speed);
    }else{
        found=find_in(1,mark,&m);
        if(found==0)found=find_in(0,mark,&m);
        if(found<=0){if(!found)Con_Printf("No camera mark \"%s\"; dbg cam list shows the marks.\n",mark);return;}
        if(!mark_eye(p,&m,to)){
            Con_Printf("Camera track: mark %s is not on this map (dbg cam recall %s travels there).\n",m.name,m.name);return;
        }
        VectorSubtract(to,r_refdef.vieworg,forward);
        if(Length(forward)<1){Con_Printf("Camera track: the camera is at mark %s already.\n",m.name);return;}
        /* the view turns to the mark's on the way, the short way round */
        view_turn[0]=m.pitch-r_refdef.viewangles[PITCH];view_turn[1]=AW_CamTurn(r_refdef.viewangles[YAW],m.yaw);
        if(!AW_ViewTrackStart(to,view_turn,speed,hold,photo))return;
        snprintf(line,sizeof(line),"Camera track: to mark %s, %.0f units at %.0f units a second, the view turning "
                 "to its own.\n",m.name,Length(forward),speed);
    }
    quiet_line(line);
}
/* ---- dbg cam fight (DBG-COMBAT-CAMERA-73; the camera: aw_view.c, its framing: aw_cam_rules.c) ----
 * dbg cam fight [distance N] [photo] / status / off: an observer's view of the player and his current enemy, the player
 * playing on. N the least distance in map units (default AW_CAM_FIGHT_DISTANCE); photo: no HUD. Typed again while it
 * runs: the new distance and photo setting, the camera kept where it is. */
#define FIGHT_USAGE "Usage: dbg cam fight [distance N] [photo] / dbg cam fight status / dbg cam fight off: N the least " \
    "distance, 8..1024 map units (default 96)\n"
static void fight_command(int argc) {
    int i,photo=0,off=0,status=0;float distance=0;
    for(i=2;i<argc;i++){
        char *w=Cmd_Argv(i);
        if(!Q_strcasecmp(w,"photo"))photo=1;
        else if(!Q_strcasecmp(w,"off") || !Q_strcasecmp(w,"stop"))off=1;
        else if(!Q_strcasecmp(w,"status"))status=1;
        else if(!Q_strcasecmp(w,"distance") && i+1<argc && number_arg(Cmd_Argv(i+1),8,AW_CAM_FIGHT_DISTANCE_MAX,&distance))i++;
        else{Con_Printf(FIGHT_USAGE);return;}
    }
    if((off || status) && argc>3){Con_Printf(FIGHT_USAGE);return;}
    if(status){AW_ViewFightStatus();return;}
    if(off){if(AW_ViewFightActive())AW_ViewFightEnd(1);else Con_Printf("Camera fight: not running.\n");return;}
    if(!player())return;
    (void)AW_ViewFightStart(distance,photo);
}
#define CAM_USAGE "Usage: dbg cam mark NAME / dbg cam recall NAME / dbg cam list / dbg cam orbit ... / dbg cam pan ... / " \
    "dbg cam track ... / dbg cam fight ...\n"
static void cam_command(void) {
    char sub[16],name[AW_CAM_NAME];int n=Cmd_Argc();
    if(n<2){Con_Printf(CAM_USAGE);return;}
    Q_strcpy_bounded(sub,Cmd_Argv(1),sizeof(sub));
    name[0]=0;if(n>2){if(strlen(Cmd_Argv(2))>=sizeof(name))name[0]='?',name[1]=0;else strcpy(name,Cmd_Argv(2));}
    if(!Q_strcasecmp(sub,"orbit")){orbit_command(n);return;}
    if(!Q_strcasecmp(sub,"pan")){pan_command(n);return;}
    if(!Q_strcasecmp(sub,"track")){track_command(n);return;}
    if(!Q_strcasecmp(sub,"fight")){fight_command(n);return;}
    if(!Q_strcasecmp(sub,"list") && n==2)list_command();
    else if(!Q_strcasecmp(sub,"recall") && n==3)(void)recall_command(name);
    else if(!Q_strcasecmp(sub,"mark") && n==3)mark_command(name);
    else Con_Printf(CAM_USAGE);
}
void AW_CamInit(void) {Cmd_AddCommand("aw_cam",cam_command);}
