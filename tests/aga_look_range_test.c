/* SPDX-License-Identifier: GPL-2.0-or-later
 * PLAYER-LOOK-RANGE-ORIGINAL-76: the player's look range (engine/aga/src/aw_look.h) and the rules that take a pitch from
 * it, alone. The original as OpenMW draws it looks almost straight up and down (apps/openmw/mwrender/camera.cpp
 * Camera::setPitch, pi/2 less 0.000001); AmiWind stops one degree short, 89 either way (Quake's 70 up and 80 down until
 * v0.0.76-dev4). Checked here: the one clamp at both ends; the drawn view clamped again once the damage kick, the idle
 * sway and the punch are added (view.c V_CalcRefdef), so its axes never tip over the top; the view's axes at the limit
 * (mathlib.c AngleVectors: the picture's up still up, a level part left to take a heading from, Quake's upright sprites
 * still drawn, r_sprite.c's one degree); the automation's views and stand rule at the limit (aw_interact_rules.c,
 * aw_aimat_rules.c, aw_listbox_rules.c AW_TpPitch); the flight's tilt (84, the range less its margin); the marks that
 * keep a view (aw_dbgmark_rules.c, aw_cam_rules.c) and the game's Mark (aw_spellmark_rules.c) holding a view at the
 * limit, a save of an earlier version still read. Every one of them stopped at 80 or 70 before. */
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_look.h"
#include "aw_listbox.h"
#include "aw_interact.h"
#include "aw_aimat.h"
#include "aw_spellmark.h"
#include "aw_dbgmark.h"
#include "aw_cam.h"

void AngleVectors(float angles[3],float forward[3],float right[3],float up[3]);   /* mathlib.c */

static int near(float a,float b,float e){return fabs(a-b)<=e;}
static float clamp(float p){return AW_LOOK_CLAMP(p);}
static const double PI=3.14159265358979;

/* the one clamp: the range's ends either way, every value inside kept as it is */
static void clamp_checks(void){
    assert(AW_LOOK_UP==89 && AW_LOOK_DOWN==89);
    assert(near(AW_LOOK_UP_TAN,(float)tan(89*PI/180),.0001f) && AW_LOOK_DOWN_TAN==AW_LOOK_UP_TAN);
    assert(clamp(95)==89 && clamp(89.4f)==89 && clamp(89)==89 && clamp(88.9f)==88.9f);
    assert(clamp(-95)==-89 && clamp(-89.4f)==-89 && clamp(-89)==-89 && clamp(-88.9f)==-88.9f);
    assert(clamp(80)==80 && clamp(-70)==-70 && clamp(85)==85 && clamp(-85)==-85 && clamp(0)==0);   /* Quake's ends: inside */
    assert(AW_LOOK_WITHIN(89) && AW_LOOK_WITHIN(-89) && AW_LOOK_WITHIN(0) && !AW_LOOK_WITHIN(89.01f) &&
           !AW_LOOK_WITHIN(-89.01f));
}

/* the drawn view: the pitch at the range's end plus what V_CalcRefdef adds (the damage kick, v_kickpitch at most 0.6 of a
 * hit's count: 6 for 10; the idle sway; the punch, a shield block's -4, aw_combat.c) past 90 turns the view's axes over
 * (its up points down, its forward behind the eye); clamped again, they stay as at the range's end */
static void drawn_checks(void){
    float a[3]={0,30,0},f[3],r[3],u[3],sum;
    a[0]=89;AngleVectors(a,f,r,u);
    assert(u[2]>0 && sqrt(f[0]*f[0]+f[1]*f[1])>.017f);          /* the picture's up still up, a heading left */
    assert(fabs(f[2])<0.999848);                                  /* r_sprite.c's upright sprites still drawn */
    a[0]=-89;AngleVectors(a,f,r,u);
    assert(u[2]>0 && sqrt(f[0]*f[0]+f[1]*f[1])>.017f && fabs(f[2])<0.999848);
    sum=89+6+1;a[0]=sum;AngleVectors(a,f,r,u);
    assert(u[2]<0 && f[0]*(float)cos(30*PI/180)+f[1]*(float)sin(30*PI/180)<0);   /* unclamped: over the top */
    a[0]=clamp(sum);AngleVectors(a,f,r,u);assert(a[0]==89 && u[2]>0);
    sum=-89-4;a[0]=clamp(sum);AngleVectors(a,f,r,u);assert(a[0]==-89 && u[2]>0);   /* the punch up at the top */
    sum=40+6-4;assert(clamp(sum)==42);                                              /* inside: as it was */
}

/* the automation: its views reach the range's ends, never cut short of them, and its stand rule takes all of it */
static void automation_checks(void){
    float eye[3]={0,0,0},at[3],yaw=7,pitch,least,most;
    at[0]=0;at[1]=0;at[2]=100;AW_InteractView(eye,at,&yaw,&pitch);assert(pitch==-89 && yaw==7);
    at[2]=-100;AW_InteractView(eye,at,&yaw,&pitch);assert(pitch==89);
    at[0]=1;at[2]=(float)tan(88*PI/180);AW_InteractView(eye,at,&yaw,&pitch);assert(near(pitch,-88,.01f));
    at[2]=-at[2];AW_InteractView(eye,at,&yaw,&pitch);assert(near(pitch,88,.01f));
    at[0]=0;at[2]=100;AW_AimAtView(eye,at,&yaw,&pitch);assert(pitch==AW_AIMAT_PITCH_MIN && pitch==-89);
    at[2]=-100;AW_AimAtView(eye,at,&yaw,&pitch);assert(pitch==AW_AIMAT_PITCH_MAX && pitch==89);
    at[0]=1;at[2]=(float)tan(85*PI/180);AW_AimAtView(eye,at,&yaw,&pitch);assert(near(pitch,-85,.01f));
    at[0]=.001f;at[2]=100;assert(AW_TpPitch(eye,at)==-89);
    at[2]=-100;assert(AW_TpPitch(eye,at)==89);
    at[0]=1;at[2]=(float)tan(86*PI/180);assert(near(AW_TpPitch(eye,at),-86,.01f));
    assert(AW_IX_VIEW_UP==AW_LOOK_UP && AW_IX_VIEW_DOWN==AW_LOOK_DOWN && AW_IX_TILT_UP==89 && AW_IX_TILT_DOWN==89);
    assert(AW_InteractTiltOk(89) && AW_InteractTiltOk(-89) && AW_InteractTiltOk(80.5f) && AW_InteractTiltOk(-70.5f) &&
           !AW_InteractTiltOk(89.5f) && !AW_InteractTiltOk(-89.5f));
    /* a shelf 30 over the eye, an object's reach 48 (its margin 8): good from 0.52 on the level (30 / tan 89) to 26.5,
     * a step back nearer; a step back from 10.9 in while the view stopped at 70 up */
    assert(AW_InteractStandBand(0,30,48,32,&least,&most) && near(least,30/57.289962f,.001f) && near(most,26.458f,.01f));
    assert(AW_InteractStand(10,0,30,48,32)==AW_IX_STAND_OK && AW_InteractStand(.6f,0,30,48,32)==AW_IX_STAND_OK);
    assert(AW_InteractStand(.5f,0,30,48,32)==AW_IX_STAND_BACK);
    /* below as above: 30 under the eye, 0.52 the least (5.3 at 80 down before) */
    assert(AW_InteractStand(5,0,-30,48,32)==AW_IX_STAND_OK && AW_InteractStand(.5f,0,-30,48,32)==AW_IX_STAND_BACK);
    /* the flight: 84 up and down at most, the range less the same margin of 5 (65 and 75 before) */
    assert(AW_IX_FLY_UP==84 && AW_IX_FLY_DOWN==84 && near(AW_IX_FLY_UP_TAN,(float)tan(84*PI/180),.0001f));
    at[0]=100;at[1]=0;at[2]=951;assert(AW_InteractFlyTilt(eye,at));
    at[2]=952;assert(!AW_InteractFlyTilt(eye,at));
    at[2]=-951;assert(AW_InteractFlyTilt(eye,at));
    at[2]=-952;assert(!AW_InteractFlyTilt(eye,at));
}

/* the marks that keep a view: a view at the range's end is kept and read back, past it refused, and what an earlier
 * version wrote (-80..80) reads the same */
static void mark_checks(void){
    aw_spellmark_t m,back;int32_t v[AW_SPELLMARK_FACTS];aw_dbgmark_t d;aw_cam_mark_t c;char out[400];
    memset(&m,0,sizeof(m));m.kind=AW_SPELLMARK_ROOM;strcpy(m.map,"prison");
    m.point[0]=20;m.point[1]=-7;m.point[2]=60;m.yaw=90;m.pitch=-89;
    assert(AW_SpellMarkPack(&m,v)==1 && v[8]==900*10000-890+1000);
    assert(AW_SpellMarkUnpack(v,&back)==1 && near(back.pitch,-89,.01f) && near(back.yaw,90,.01f));
    m.pitch=89;assert(AW_SpellMarkPack(&m,v)==1 && v[8]==900*10000+890+1000);
    assert(AW_SpellMarkUnpack(v,&back)==1 && near(back.pitch,89,.01f));
    m.pitch=85.5f;assert(AW_SpellMarkPack(&m,v)==1 && AW_SpellMarkUnpack(v,&back)==1 && near(back.pitch,85.5f,.01f));
    m.pitch=89.1f;assert(AW_SpellMarkPack(&m,v)==0);
    m.pitch=-89.1f;assert(AW_SpellMarkPack(&m,v)==0);
    m.pitch=-80;assert(AW_SpellMarkPack(&m,v)==1 && v[8]==900*10000+200);          /* an earlier version's end */
    assert(AW_SpellMarkUnpack(v,&back)==1 && near(back.pitch,-80,.01f));
    v[8]=900*10000+1891;assert(AW_SpellMarkUnpack(v,&back)==-1);                 /* 89.1: damaged */
    v[8]=900*10000+109;assert(AW_SpellMarkUnpack(v,&back)==-1);
    v[8]=110;assert(AW_SpellMarkUnpack(v,&back)==1 && near(back.pitch,-89,.01f) && near(back.yaw,0,.01f));
    /* the debug marks (dbg mark) */
    assert(AW_DbgMarkParse("3|a|seyda|1 2 3|0 89|-|p|n",&d)==1 && d.pitch==89);
    assert(AW_DbgMarkParse("3|a|seyda|1 2 3|0 -89|-|p|n",&d)==1 && d.pitch==-89);
    assert(AW_DbgMarkFormat(&d,out,sizeof(out))>0 && strstr(out,"|0 -89|"));
    assert(AW_DbgMarkParse("3|a|seyda|1 2 3|0 80|-|p|n",&d)==1);                   /* an earlier file */
    assert(AW_DbgMarkParse("3|a|seyda|1 2 3|0 89.5|-|p|n",&d)<0 && AW_DbgMarkParse("3|a|seyda|1 2 3|0 -90|-|p|n",&d)<0);
    /* the camera marks (dbg cam mark, config/camera-marks.txt) */
    assert(AW_CamParse("m|global|1 2|0 -89|1200|off|540|",&c)==1 && c.pitch==-89);
    assert(AW_CamParse("m|global|1 2|0 89|1200|off|540|",&c)==1 && c.pitch==89);
    assert(AW_CamFormat(&c,out,sizeof(out))>0 && strstr(out,"|0 89|"));
    assert(AW_CamParse("m|global|1 2|0 -80|1200|off|540|",&c)==1);                 /* an earlier file */
    assert(AW_CamParse("m|global|1 2|0 89.5|1200|off|540|",&c)<0 && AW_CamParse("m|global|1 2|0 -90|1200|off|540|",&c)<0);
}

int main(void){
    clamp_checks();
    drawn_checks();
    automation_checks();
    mark_checks();
    printf("aga_look_range_test: the look range 89 up and 89 down, every rule at its ends\n");
    return 0;
}
