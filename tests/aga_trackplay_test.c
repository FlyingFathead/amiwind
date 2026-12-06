/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Native check of engine/aga/src/aw_trackplay.c with aw_track.c (tests/test_track_native.py TrackPlayNative), built
 * with AW_TRACKPLAY_HOST_TEST: a stand-in host (placements with an origin and Quake angles, a clock, a fact table, a
 * sound log) and one command per line on stdin:
 *   room FILE                       the room's track file (AW_TrackRoom; "room -" for none); placements are forgotten
 *   place PID NUMBER X Y Z P Y R    a placement of the room (AW_TrackPlacement): prints "placed PID 1|0"
 *   play REF GROUP                  PlayGroup (AW_TrackPlay): prints "play 1|0"
 *   tick SECONDS                    the clock at SECONDS, one server frame (AW_TrackTick)
 *   show PID                        prints "at PID x y z pitch yaw roll"
 *   fact REF                        prints "fact REF value"
 *   stop                            AW_TrackStop (a loaded game, New Game)
 *   counts                          prints "counts" and the AW_TRACKPLAY_COUNTS values
 * Each sound key the module plays prints "sound ID x y z key" as it plays. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "aw_track.h"
#include "aw_trackplay.h"

#define PLACES 64
#define FACTS 16
typedef struct {unsigned pid;float origin[3],angles[3];int used;} place_t;
static place_t places[PLACES];
static double clock_now;
static struct {char id[48];long value;} facts[FACTS];
static int nfacts;
static unsigned char room_data[1<<18];

static place_t *find(unsigned pid){int i;for(i=0;i<PLACES;i++)if(places[i].used && places[i].pid==pid)return &places[i];return NULL;}
static int h_origin(unsigned pid,float *out){place_t *p=find(pid);if(!p)return 0;memcpy(out,p->origin,sizeof(p->origin));return 1;}
static int h_turn(unsigned pid,const float *d,float *now){
    place_t *p=find(pid);int k;
    if(!p)return 0;
    for(k=0;k<3;k++)p->angles[k]+=d[k];
    if(now)memcpy(now,p->angles,sizeof(p->angles));
    return 1;
}
static int h_shift(unsigned pid,const float *d,int relink){
    place_t *p=find(pid);int k;(void)relink;
    if(!p)return 0;
    for(k=0;k<3;k++)p->origin[k]+=d[k];
    return 1;
}
static double h_now(void){return clock_now;}
static long h_get(const char *id){int i;for(i=0;i<nfacts;i++)if(!strcmp(facts[i].id,id))return facts[i].value;return 0;}
static void h_set(const char *id,long value){
    int i;
    for(i=0;i<nfacts;i++)if(!strcmp(facts[i].id,id)){facts[i].value=value;return;}
    if(nfacts<FACTS){strncpy(facts[nfacts].id,id,sizeof(facts[0].id)-1);facts[nfacts++].value=value;}
}
static void h_sound(const char *id,const float *at,int key){printf("sound %s %.3f %.3f %.3f %d\n",id,at[0],at[1],at[2],key);}

int main(void){
    char line[512],word[32],arg[400];
    aw_trackplay_host_t h;
    memset(&h,0,sizeof(h));
    h.origin=h_origin;h.turn=h_turn;h.shift=h_shift;h.now=h_now;h.get=h_get;h.set=h_set;h.sound=h_sound;
    AW_TrackPlaySetHost(&h);
    while(fgets(line,sizeof(line),stdin)){
        if(sscanf(line,"%31s",word)!=1)continue;
        if(!strcmp(word,"room")){
            FILE *f;long n=0;
            memset(places,0,sizeof(places));
            if(sscanf(line,"%*s %399s",arg)!=1 || !strcmp(arg,"-")){AW_TrackRoom(NULL,0);continue;}
            if(!(f=fopen(arg,"rb"))){printf("no file\n");return 1;}
            n=(long)fread(room_data,1,sizeof(room_data),f);fclose(f);
            AW_TrackRoom(room_data,n);
        }else if(!strcmp(word,"place")){
            unsigned pid,number;float o[3],a[3];int i;
            if(sscanf(line,"%*s %u %u %f %f %f %f %f %f",&pid,&number,&o[0],&o[1],&o[2],&a[0],&a[1],&a[2])!=8)return 1;
            for(i=0;i<PLACES && places[i].used;i++);
            if(i==PLACES)return 1;
            places[i].used=1;places[i].pid=pid;memcpy(places[i].origin,o,sizeof(o));memcpy(places[i].angles,a,sizeof(a));
            printf("placed %u %d\n",pid,AW_TrackPlacement(pid,number,o));
        }else if(!strcmp(word,"play")){
            unsigned ref;
            if(sscanf(line,"%*s %u %399s",&ref,arg)!=2)return 1;
            printf("play %d\n",AW_TrackPlay(ref,arg));
        }else if(!strcmp(word,"tick")){
            if(sscanf(line,"%*s %lf",&clock_now)!=1)return 1;
            AW_TrackTick();
        }else if(!strcmp(word,"show")){
            unsigned pid;place_t *p;
            if(sscanf(line,"%*s %u",&pid)!=1 || !(p=find(pid)))return 1;
            printf("at %u %.4f %.4f %.4f %.4f %.4f %.4f\n",pid,p->origin[0],p->origin[1],p->origin[2],p->angles[0],
                   p->angles[1],p->angles[2]);
        }else if(!strcmp(word,"fact")){
            unsigned ref;char id[48];
            if(sscanf(line,"%*s %u",&ref)!=1)return 1;
            sprintf(id,"amiwind:track:%u",ref);
            printf("fact %u %ld\n",ref,h_get(id));
        }else if(!strcmp(word,"stop")){
            AW_TrackStop();
        }else if(!strcmp(word,"counts")){
            unsigned long c[AW_TRACKPLAY_COUNTS];int k;
            AW_TrackCounts(c);
            printf("counts");
            for(k=0;k<AW_TRACKPLAY_COUNTS;k++)printf(" %lu",c[k]);
            printf("\n");
        }else return 1;
        fflush(stdout);
    }
    return 0;
}
