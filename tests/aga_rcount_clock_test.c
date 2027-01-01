/* SPDX-License-Identifier: GPL-2.0-or-later */
/* PRISON-SHIP-RENDER-COST-56: how often a host frame reads the clock in aw_rcount.c AW_RCountFrame, the real file with
 * counted clocks (Sys_FloatTime; ReadEClock is the brush model profile's own). A frame that counts nothing reads it once
 * and the face counter (aw_faceuse.c) is told that it is off; it never asks for a read of its own. */
#include "quakedef.h"
#include "r_local.h"
#include <assert.h>

typedef unsigned int ULONG;
struct Device{int unused;};struct EClockVal{unsigned int ev_hi,ev_lo;};
static int reads,ticks;static double clock_now;
double Sys_FloatTime(void){reads++;return clock_now+reads*.0001;}
static ULONG ReadEClock(struct EClockVal *e){e->ev_hi=0;e->ev_lo=++ticks;return 709379;}
/* the counters' storage is the engine's (aw_rcount.h: on the Amiga only) */
#define AMIGA
#include "aw_rcount.h"
#include "aw_faceuse.h"
#include "aw_rcount_again.c"     /* aw_rcount.c without its quakedef.h, which is read above (test_face_use.py) */
#undef AMIGA

static struct Device timer;struct Device *TimerBase=&timer;ULONG eclocks_per_second=709379;
client_static_t cls;int host_framecount,r_framecount;vec3_t vpn,r_origin;
int c_faceclip,r_polycount,r_drawnpolycount,r_amodels_drawn,r_outofsurfaces,r_outofedges,aw_visedicts_dropped_frame;
int aw_pose_hits,aw_pose_misses;unsigned long aw_alias_reads,aw_cache_evicted;
void (*aw_timedemo_done)(const char *demo,int frames,double seconds);
int AW_DrawDistance(void){return 540;}
int AW_CamSavesFolder(char *out,int size){return 0;}
void Cvar_RegisterVariable(cvar_t *v){}
void Con_Printf(char *f,...){}
static int calls,faces_on;static double faces_at;
void AW_FaceUseFrame(int on,double now){calls++;faces_on=on;faces_at=now;}

/* Three frames with this setting. The clock is read as often on each of them; the profile's own timer only once the
 * profile runs: the first frame with it switches it on for the views after it. */
static void frame(float value,int connected,int demo,int want_reads,int want_ticks,int want_on){
 static int running;int i;
 aw_rcount_cvar.value=value;cls.state=connected?ca_connected:ca_disconnected;cls.timedemo=demo;cls.td_startframe=host_framecount;
 for(i=0;i<3;i++){
  double first;
  reads=ticks=calls=0;host_framecount++;clock_now+=.02;first=clock_now+.0001;AW_RCountFrame();
  assert(calls==1 && faces_on==want_on && faces_at==first);      /* the frame's first read, not one of its own */
  if(reads!=want_reads || (ticks>0)!=(want_ticks && running))fprintf(stderr,"aw_rcount %g connected %d timedemo %d, frame %d: %d reads, %d ticks\n",value,connected,demo,i+1,reads,ticks);
  assert(reads==want_reads && (ticks>0)==(want_ticks && running));running=want_ticks;
 }
}
int main(void){
 cls.state=ca_disconnected;
 frame(0,0,0,1,0,0);frame(0,1,0,1,0,0);          /* off */
 frame(5,0,0,1,0,0);frame(5,1,0,1,0,1);          /* where the faces end: no other read and no timer */
 frame(0,1,0,1,0,0);                             /* off again: told so on every frame */
 frame(1,1,0,2,0,0);frame(2,1,0,2,0,0);          /* the line: its own window */
 frame(3,1,0,2,1,0);frame(4,1,0,2,1,0);          /* with the brush model profile */
 frame(0,1,1,2,0,0);frame(1,1,1,2,0,0);frame(5,1,1,2,0,0);      /* a timed demo counts on its own, never the faces' ends */
 frame(0,1,0,1,0,0);
 return 0;
}
