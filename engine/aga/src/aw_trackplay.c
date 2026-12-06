/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Animated world objects in a CHIM room (ENDGAME-CHAMBER-COLLAPSE-63; the track mode beside DOOR-MOVERS-56's hinge and
 * slide modes; aw_trackplay.h).
 *
 * The original: an object whose model has its own keyframe file plays a group of it when a script says PlayGroup
 * (OpenMW apps/openmw/mwscript/animationextensions.cpp OpPlayAnim; mwrender/objectanimation.cpp), every node of the
 * model moving with its keys, the last pose held when the group ends (mwmechanics/character.cpp updateAnimQueue); its
 * text keys 'sound: ID' play that sound at the object as they pass (character.cpp handleTextKey, playSound3D); the
 * collision the drawn shapes give moves with their nodes (components/nifbullet/bulletnifloader.cpp, mwphysics/object.cpp
 * animateCollisionShapes), an authored RootCollisionNode that no key moves stays. The global script EndGame plays Death1
 * on Akulakhan (in_akulakhan00, 14 moving parts over 26.7 s, the endboom sound keys) and on the rope bridge
 * (in_dagoth_bridge00, one part turning over 4 s, the ropebridge key) once the Heart of Lorkhan is destroyed.
 *
 * Here: the builder cuts each listed object (config/object-movers.json) into one placement per mover part, each part
 * its nodes' own faces unreduced, and writes the room's track file (rooms/<room>.awt, tools/object_movers.py
 * room_track_file): each part's object reference, mover and flags, and each object's tracks (its movers' motion against
 * the drawn rest, in room units) with its sound keys. chim_room.c hands the file over as the room loads
 * (chim_room_track); every placement whose reference is a part (or a tile of one) answers the frames' door hook
 * (aw_hinged_door.c), so it carries CHIM_PLACE_HINGED and the placement hooks move and turn it. PlayGroup on the
 * object starts its movers; each server frame puts every moving piece where its node's track says (aw_track.c
 * AW_TrackPose), plays the sound keys it passed, and holds the last frame. A part with the SOLID flag (a model without
 * an authored collision: the bridge) collides with its own faces, and the placement hooks turn and move that collision
 * with the part; an actor or a body left with nothing under it then falls by aw_fall.c (not this module). That Dagoth
 * Ur's body falls into the lava as the bridge turns is inferred from these rules, not seen in the original's files.
 * The play is kept as the named fact "amiwind:track:<reference>" (aw_state: saved with the world, cleared by New
 * Game): a room that loads after it shows the object at its last frame at once, without its sounds.
 * Cost: nothing in a room without a track file; while an object plays, per frame one sample and one pose per moving
 * piece. */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_track.h"
#include "aw_trackplay.h"

#define TP_SOURCE 0xFFFFFFu     /* chim.cut SOURCE_MASK: a tile's placement number keeps its source in the low bits */
#define TP_SOUNDS 8             /* sound keys one object plays in one frame at most (the chamber: 2 at 12.1 s) */
#define TP_RELINK 32.f          /* aw_hinged_door.h AW_MOVER_RELINK: map units of travel between two relinks */

typedef struct {
    unsigned pid,number;
    unsigned short mover,flags;
    unsigned char object,based;     /* based: its rest pose read */
    float rest_origin[3],rest_angles[3],origin[3],angles[3],rest_m[3][3],since;
} tp_part_t;
typedef struct {
    unsigned ref;
    aw_track_t track;
    double started;
    float last;                     /* the track time of the last frame played (the sound keys after it are due) */
    unsigned voice;                 /* the next of its sound channel keys */
    int playing,based,checked;      /* checked: the fact looked at since the room loaded */
    float origin[3],m[3][3];        /* the object's own rest placement (its first exact part) */
} tp_object_t;

static aw_trackplay_host_t host;
static const unsigned char *rows;static int row_count;
static tp_object_t objects[AW_TRACKPLAY_OBJECTS];static int object_count;
static tp_part_t parts[AW_TRACKPLAY_PARTS];static int part_count;
static unsigned long plays,misses,sounds,restored,overflow,solid_moves;

void AW_TrackPlaySetHost(const aw_trackplay_host_t *h){if(h)host=*h;else memset(&host,0,sizeof(host));}

static unsigned u32(const unsigned char *p){return (unsigned)p[0]<<24|(unsigned)p[1]<<16|(unsigned)p[2]<<8|p[3];}
static unsigned u16(const unsigned char *p){return (unsigned)p[0]<<8|p[1];}

/* the play's fact: its id, and the value that names the group (FNV-1a of the group in lower case, never 0) */
static void fact_id(unsigned ref,char out[40]){sprintf(out,"amiwind:track:%u",ref);}
static long group_code(const char *group){
    unsigned long h=2166136261UL;
    for(;group && *group;group++){
        int c=(unsigned char)*group;
        if(c>='A' && c<='Z')c+='a'-'A';
        h=((h^(unsigned long)c)*16777619UL)&0xFFFFFFFFUL;
    }
    return (long)((h&0x3FFFFFFFUL)|1UL);
}
static int same_text(const char *a,const char *b){
    for(;*a && *b;a++,b++){
        int x=(unsigned char)*a,y=(unsigned char)*b;
        if(x>='A' && x<='Z')x+='a'-'A';
        if(y>='A' && y<='Z')y+='a'-'A';
        if(x!=y)return 0;
    }
    return !*a && !*b;
}
/* the reference as the room record holds it against one a script names, in either form (aw_objpose.c same_ref) */
static int same_ref(unsigned row,unsigned ref){
    return row==ref || (row>=(1u<<22) && ((((row>>22)<<20)|(row&0x3FFFFFu))==ref));
}

void AW_TrackMapBegin(void){
    rows=NULL;row_count=object_count=part_count=0;
    memset(objects,0,sizeof(objects));memset(parts,0,sizeof(parts));
}

void AW_TrackRoom(const unsigned char *data,long bytes){
    long at;int i,n;
    AW_TrackMapBegin();
    if(!data || bytes<16 || memcmp(data,"AWRT",4) || u16(data+4)!=1)return;
    n=(int)u32(data+8);at=12+(long)n*AW_TRACKPLAY_ROW;
    if(n<0 || n>65535 || at+4>bytes)return;
    rows=data+12;row_count=n;
    n=(int)u32(data+at);at+=4;
    for(i=0;i<n && object_count<AW_TRACKPLAY_OBJECTS;i++){
        unsigned ref,size;
        if(at+8>bytes)break;
        ref=u32(data+at);size=u32(data+at+4);at+=8;
        if(size>(unsigned)(bytes-at) || !AW_TrackParse(data+at,(int)size,&objects[object_count].track))break;
        objects[object_count++].ref=ref;
        at+=(long)((size+3)&~3u);
    }
}

static int object_of(unsigned ref){int i;for(i=0;i<object_count;i++)if(same_ref(objects[i].ref,ref))return i;return -1;}

int AW_TrackPlacement(unsigned pid,unsigned reference,const float *origin){
    unsigned number=reference&TP_SOURCE;int i,o;tp_part_t *p;
    if(!row_count)return 0;
    for(i=0;i<row_count;i++){
        const unsigned char *r=rows+i*AW_TRACKPLAY_ROW;
        if(u32(r)!=number)continue;
        if((o=object_of(u32(r+4)))<0)return 0;
        if(part_count>=AW_TRACKPLAY_PARTS){overflow++;return 0;}
        p=&parts[part_count++];memset(p,0,sizeof(*p));
        p->pid=pid;p->number=reference;p->mover=(unsigned short)u16(r+8);p->flags=(unsigned short)u16(r+10);
        p->object=(unsigned char)o;
        if(origin){p->rest_origin[0]=origin[0];p->rest_origin[1]=origin[1];p->rest_origin[2]=origin[2];}
        return 1;
    }
    return 0;
}

/* each piece's rest pose, read once the room runs (the hooks find a placement only then) */
static void base_object(int o){
    int i,k;float zero[3]={0,0,0};tp_object_t *ob=&objects[o];
    for(i=0;i<part_count;i++){
        tp_part_t *p=&parts[i];
        if(p->object!=o || p->based)continue;
        if(host.origin)host.origin(p->pid,p->rest_origin);
        if(host.turn)host.turn(p->pid,zero,p->rest_angles);
        AW_TrackBasis(p->rest_angles,p->rest_m);
        for(k=0;k<3;k++){p->origin[k]=p->rest_origin[k];p->angles[k]=p->rest_angles[k];}
        p->based=1;
        if(!ob->based && (p->number&TP_SOURCE)==p->number){
            /* an exact part (not a tile): it stands where the object stood, turned as it was */
            for(k=0;k<3;k++)ob->origin[k]=p->rest_origin[k];
            memcpy(ob->m,p->rest_m,sizeof(ob->m));ob->based=1;
        }
    }
}

static float wrap(float d){while(d>180)d-=360;while(d<-180)d+=360;return d;}

/* the object's moving pieces at track time T */
static void pose_object(int o,float t,int done){
    tp_object_t *ob=&objects[o];int i,k;
    for(i=0;i<part_count;i++){
        tp_part_t *p=&parts[i];float pos[3],q[4],to[3],tm[3][3],ta[3],d[3],da[3];int relink,moved=0;
        if(p->object!=o || p->mover==AW_TRACKPLAY_STILL || !p->based)continue;
        if(!AW_TrackSample(&ob->track,p->mover,t,pos,q))continue;
        AW_TrackPose(ob->origin,ob->m,q,pos,p->rest_origin,p->rest_m,to,tm);
        AW_TrackAngles(tm,ta);
        for(k=0;k<3;k++){da[k]=wrap(ta[k]-p->angles[k]);d[k]=to[k]-p->origin[k];}
        if((da[0] || da[1] || da[2]) && host.turn){
            host.turn(p->pid,da,NULL);
            for(k=0;k<3;k++)p->angles[k]+=da[k];
            moved=1;
        }
        p->since+=(float)sqrt(d[0]*d[0]+d[1]*d[1]+d[2]*d[2]);
        relink=done || p->since>=TP_RELINK;
        if(relink)p->since=0;
        if((d[0] || d[1] || d[2] || relink) && host.shift){
            host.shift(p->pid,d,relink);
            for(k=0;k<3;k++)p->origin[k]+=d[k];
            if(d[0] || d[1] || d[2])moved=1;
        }
        if(moved && (p->flags&AW_TRACKPLAY_SOLID))solid_moves++;
    }
}

int AW_TrackPlay(unsigned reference,const char *group){
    int o=object_of(reference);char id[40];
    if(o<0 || !group){misses++;return 0;}
    /* config/object-movers.json names one group per object (death1); the track is that group's */
    if(!same_text(group,"death1")){misses++;return 0;}
    base_object(o);
    if(!objects[o].based){misses++;return 0;}
    objects[o].started=host.now?host.now():0;objects[o].playing=1;objects[o].last=-1;objects[o].checked=1;
    /* the play is kept at once, so a save or a door taken before the group ends keeps it (as aw_objpose.c) */
    fact_id(objects[o].ref,id);
    if(host.set)host.set(id,group_code(group));
    plays++;
    return 1;
}

void AW_TrackTick(void){
    int o,k,n;double now;
    if(!object_count)return;
    now=host.now?host.now():0;
    for(o=0;o<object_count;o++){
        tp_object_t *ob=&objects[o];float t,end;int done;
        char keys[TP_SOUNDS][AW_TRACK_SOUND_NAME];
        if(!ob->checked){
            /* the room has just loaded: an object that played before is at its last frame, silent */
            char id[40];
            ob->checked=1;
            fact_id(ob->ref,id);
            if(host.get && host.get(id)==group_code("death1")){
                base_object(o);
                if(ob->based){
                    end=AW_TrackSeconds(&ob->track);
                    pose_object(o,end,1);
                    restored++;
                }
            }
        }
        if(!ob->playing)continue;
        t=(float)(now-ob->started);
        end=AW_TrackSeconds(&ob->track);
        done=t>=end;
        if(done)t=end;
        n=AW_TrackSoundsBetween(&ob->track,ob->last,t,keys,TP_SOUNDS);
        /* each key on the next of the object's TP_SOUNDS channel keys: a boom still sounding is not cut by the next */
        for(k=0;k<n;k++)if(host.sound){host.sound(keys[k],ob->origin,o*TP_SOUNDS+(int)(ob->voice++%TP_SOUNDS));sounds++;}
        ob->last=t;
        pose_object(o,t,done);
        if(done)ob->playing=0;      /* held where the last frame left it */
    }
}

void AW_TrackStop(void){
    int o;
    for(o=0;o<object_count;o++){objects[o].playing=0;objects[o].checked=0;}
}

void AW_TrackCounts(unsigned long out[AW_TRACKPLAY_COUNTS]){
    out[0]=(unsigned long)object_count;out[1]=(unsigned long)part_count;out[2]=plays;out[3]=misses;out[4]=sounds;
    out[5]=restored;out[6]=overflow;out[7]=solid_moves;
}

#ifndef AW_TRACKPLAY_HOST_TEST
/* ---- the engine's side ---- */
#include "quakedef.h"
#include "aw_reset.h"
#include "aw_state.h"
#include "chim/chim.h"

extern void (*chim_room_track)(const unsigned char *data,long bytes);   /* chim/chim_room.c (declared there, not in chim.h) */

static int place_origin(unsigned pid,float *out){return aw_chim_place_origin?aw_chim_place_origin(pid,out):0;}
static int place_turn(unsigned pid,const float *d,float *now){return aw_chim_place_turn?aw_chim_place_turn(pid,d,now):0;}
static int place_shift(unsigned pid,const float *d,int relink){return aw_chim_place_shift?aw_chim_place_shift(pid,d,relink):0;}
static double game_now(void){return sv.time;}       /* the server's clock: it stops with the game */
static long fact_get(const char *id){return (long)AW_StateGet(&aw_state,AW_GLOBAL,id);}
static void fact_set(const char *id,long value){AW_StateSet(&aw_state,AW_GLOBAL,id,(int32_t)value);}
static void sound_at(const char *id,const float *at,int key){AW_MwscriptSoundAt(id,at,key);}
static void track_reset(int new_game){(void)new_game;AW_TrackStop();}
void AW_TrackInit(void){
    aw_trackplay_host_t h;
    memset(&h,0,sizeof(h));
    h.origin=place_origin;h.turn=place_turn;h.shift=place_shift;h.now=game_now;h.get=fact_get;h.set=fact_set;
    h.sound=sound_at;
    AW_TrackPlaySetHost(&h);
    chim_room_track=AW_TrackRoom;
    AW_ResetRegister("object tracks",track_reset,NULL);
}
#else
void AW_TrackInit(void){}
#endif
