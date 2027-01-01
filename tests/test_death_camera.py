# SPDX-License-Identifier: GPL-3.0-only
"""The camera of the player's death (DEATH-VIEW-FULL-SCREEN-79, docs/THIRD_PERSON.md): it stays where it stood and turns
down with the body's fall, only in the death view, in a round of the Vivec Arena as well, never ahead of the drawn pose.
The question after it waits for the body that is drawn to lie, however long each frame takes, and the pause from there.

The engine's own camera and death scene (aw_view.c) run as host C, frame by frame in the engine's order: the body in the
frame's list when the camera was behind the player, the view's step with the death's start, the body joined when the camera
moves out of him, the camera. The body's animation is aw_anim.c's own; its skeleton is one bone that falls from 31 units to
2 above the ground and 20 towards the camera."""
import math
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_death_question import SCENE, SCENE_END, STUBS, UBSAN

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
CAMERA = '/* the steepest look down of the death camera'
CAMERA_END = 'void AW_ViewRoll(void)'
MOTION = 'static aw_view_body_sig_t body_sig;'
MOTION_END = "/* the body's move group and air state, counted"
HEIGHT, DISTANCE, FRAMES = 31, 48, 26
FALL = (FRAMES - 1) / 15
DEATH_GROUP = 'AW_ANIM_DEATH'                       # its number comes with the first line

CAMERA_STUBS = r"""
#include <math.h>
#include "aw_look.h"
#define PITCH 0
#define YAW 1
#define VectorMA(a,s,b,c) ((c)[0]=(a)[0]+(s)*(b)[0],(c)[1]=(a)[1]+(s)*(b)[1],(c)[2]=(a)[2]+(s)*(b)[2])
#define VectorSubtract(a,b,c) ((c)[0]=(a)[0]-(b)[0],(c)[1]=(a)[1]-(b)[1],(c)[2]=(a)[2]-(b)[2])
#define M_PI_ 3.14159265358979323846
#ifndef M_PI
#define M_PI M_PI_
#endif
#define Q_atan2(y,x) atan2(y,x)
#define AW_SKEL_MAX_BONES 64
typedef float vec3_t[3];
typedef struct {vec3_t origin;int frame;} entity_t;
static entity_t cl_entities[2]={{{0}},{{100,200,16},0}},body;
static struct {float vieworg[3],viewangles[3];} r_refdef;
static struct {int active;} orbit,fight_view;
static float anchor[3];static aw_view_rules_t rules;
static cvar_t death_follow_cvar={"f","1",1,1};
static aw_anim_t body_anim;
static struct {int count;} parts={1};static int body_parts=1,owned;
static struct {int bones,frames;} table={1,26},*parts_table=&table;
static float wall=1;                                /* the share of the way behind the player that is free */
static int poses;
/* the body's restart at a camera or control change (body_motion_check) and what it resets beside the animation */
typedef struct {struct {float movetype,waterlevel;} v;} edict_t;
static edict_t player={{3,0}};
static int con_forcedup;static aw_anim_air_t body_air;
static struct {int body,legs,clock,upper,resets;} stance;static struct {int on;} turn;
static int orbit_camera(void){return 1;}
static int fight_camera(void){return 0;}
static float feet(void){return 16;}
static void body_scale(float *w,float *h){*w=*h=1;}
static void trace(const vec3_t a,const vec3_t b,vec3_t hit,float *fraction){(void)a;(void)b;(void)hit;*fraction=wall;}
/* mathlib.c */
static void AngleVectors(const vec3_t a,vec3_t f,vec3_t r,vec3_t u){
    double y=a[1]*M_PI/180,p=a[0]*M_PI/180,q=a[2]*M_PI/180,sy=sin(y),cy=cos(y),sp=sin(p),cp=cos(p),sr=sin(q),cr=cos(q);
    f[0]=cp*cy;f[1]=cp*sy;f[2]=-sp;
    r[0]=-sr*sp*cy+cr*sy;r[1]=-sr*sp*sy-cr*cy;r[2]=-sr*cp;
    u[0]=cr*sp*cy+sr*sy;u[1]=cr*sp*sy-sr*cy;u[2]=cr*cp;}
/* one bone, in the skeleton's units (4 to one of the engine's): 124 up at the start, 8 up and 80 towards the camera lying */
static void AW_SkelPose(const void *t,float frame,float w[][3][4]){
    float f=frame/(table.frames-1);(void)t;poses++;
    memset(w,0,sizeof(w[0]));w[0][1][3]=-80*f;w[0][2][3]=124-116*f;}
"""

CAMERA_MAIN = r"""
static int dead;
/* the length of the N-th frame since the death: the same for all, or changing as they do in play */
static double same=.1;
static double even(int n){(void)n;return same;}
static double short_then_long(int n){return n<2?1/60.:.1;}
static double long_then_short(int n){return n<2?.1:1/60.;}
static double by_turns(int n){return n&1?.05:.02;}
static double spikes(int n){return n%7==3?.1:1/60.;}
static double any(int n){unsigned x=(unsigned)n*2654435761u;x^=x>>13;x*=1540483477u;x^=x>>15;return 1/60.+(x%1000)/1000.*(.1-1/60.);}
static double (*pace)(int n)=even;static int since;
/* the console or the menu open from one frame since the death to another; whether an open one holds the world: the frame's
 * list is not made anew then, and the wait stands */
static int open_from=-1,open_to=-1,holds=1;
static int AW_ModalWorldFrozen(void){return holds && key_dest!=key_game;}
static float step_time(void){return host_frametime>.25?.25f:(float)host_frametime;}   /* AW_ViewBody and AW_ViewFrame */
static int stuck;                                   /* its drawing stops ten frames after the death */
static void body_step(void){
    if(stuck && dead && since>10)return;
    body.frame=AW_AnimPlayerAdvance(&body_anim,&body_play,death.stage!=AW_DEATH_NONE?AW_ANIM_DEATH:AW_ANIM_IDLE,step_time(),1);}
static void frame(void){
    int behind=owned;
    host_frametime=pace(dead?since:0);
    key_dest=dead && since>=open_from && since<open_to?key_console:key_game;
    if(dead)since++;
    if(behind && !AW_ModalWorldFrozen())body_step();
    if(dead && death.stage==AW_DEATH_NONE)begin_death();
    else if(!dead && death.stage!=AW_DEATH_NONE)end_death();
    else if(dead && !acted && !(death.stage==AW_DEATH_FALLING && AW_ModalWorldFrozen()))AW_DeathStep(&death,step_time(),death_body());
    owned=AW_ViewBehind((const aw_view_t *)&(aw_view_t){.mode=view.mode});
    body_motion_check(&player);
    if(!behind && owned)body_step();
    r_refdef.viewangles[PITCH]=-99;                 /* the first-person view: not this camera's */
    AW_ViewCamera();}
/* one death: the pitch of its first picture, of the one the body came to lie in, of the question's and of the one after a
 * retried fight; the body's frame at the question; whether the camera ever turned back up or ran ahead of the body */
static void die(const char *what,int third,float look){
    int i,asked=-1,lying=-1,back=0,ahead=0,again=0,shown=0;unsigned long restarts;float first,last,at_lying=0,at_question=0;double all=0,lain=0;
    memset(&death,0,sizeof(death));dead=since=0;poses=0;body.frame=0;
    view.mode=view.primary=third?AW_VIEW_THIRD:AW_VIEW_FIRST;view.distance=48;owned=0;body_sig.valid=0;key_dest=key_game;
    cl.viewangles[PITCH]=look;cl.viewangles[YAW]=30;
    for(i=0;i<3;i++)frame();
    dead=1;frame();first=last=r_refdef.viewangles[PITCH];
    for(i=0;i<500 && all<14;i++){
        frame();all+=step_time();if(lying>=0 && !AW_ModalWorldFrozen())lain+=step_time();
        if(body_play.group==AW_ANIM_DEATH){if(body.frame<shown)again++;shown=body.frame;}else if(shown)again++;
        if(r_refdef.viewangles[PITCH]<last-.001f)back++;
        last=r_refdef.viewangles[PITCH];
        if(lying<0 && last>first+.001f && body.frame==0)ahead++;
        if(lying<0 && body_play.group==AW_ANIM_DEATH && body.frame==table.frames-1){lying=i;at_lying=last;}
        if(death.stage==AW_DEATH_ASK || (arena && !AW_DeathFalling())){asked=body.frame;at_question=last;break;}
    }
    same=.1;dead=0;restarts=motion.restarts;{double last_frame=step_time();frame();
    printf("%s|first %.2f|lying %.2f|question %.2f at frame %d|after %.2f|back %d ahead %d again %d|poses %d|lain %.5f all %.5f last %.5f|restarts %lu group %d\n",what,
           first,at_lying,at_question,asked,r_refdef.viewangles[PITCH],back,ahead,again,poses,lain,all,last_frame,
           motion.restarts-restarts,(int)body_play.group);}}
int main(void){
    static const char *views[2]={"first person","third person"};int v,on,follow,baked,p,f;char name[96];
    printf("%d\n",(int)AW_ANIM_DEATH);
    memset(&rules,0,sizeof(rules));rules.height=31;rules.obstacle=5;cl.viewentity=1;
    body_anim.g[AW_ANIM_IDLE].present=1;body_anim.g[AW_ANIM_IDLE].count=1;body_anim.g[AW_ANIM_IDLE].step=.1f;
    body_anim.g[AW_ANIM_DEATH].present=1;body_anim.g[AW_ANIM_DEATH].count=26;body_anim.g[AW_ANIM_DEATH].step=1/15.f;
    file[3]=7;
    for(v=0;v<2;v++)for(on=0;on<2;on++)for(follow=0;follow<2;follow++)for(baked=0;baked<2;baked++){
        camera_on=on;death_follow_cvar.value=follow;body_parts=!baked;
        sprintf(name,"%s, death view %s, follow %s, %s",views[v],on?"on":"off",follow?"on":"off",baked?"baked":"parts");
        die(name,v,0);}
    camera_on=1;death_follow_cvar.value=1;body_parts=1;
    for(v=0;v<2;v++){arena=1;sprintf(name,"arena, %s",views[v]);die(name,v,0);arena=0;}
    for(baked=0;baked<2;baked++)for(v=0;v<2;v++)for(p=0;p<2;p++)for(f=0;f<10;f++){
        static const double step[5]={.1,.071,1/60.,.5,2};
        static double (*const paces[5])(int)={short_then_long,long_then_short,by_turns,spikes,any};
        static const char *const called[5]={"short then long","long then short","by turns","spikes","any"};
        body_parts=!baked;pause_seconds=p?1.5f:0;
        if(f<5){same=step[f];pace=even;sprintf(name,"%s, %s, pause %.1f, %.3f s a frame",baked?"baked":"parts",views[v],(double)pause_seconds,step[f]);}
        else{pace=paces[f-5];sprintf(name,"%s, %s, pause %.1f, %s",baked?"baked":"parts",views[v],(double)pause_seconds,called[f-5]);}
        die(name,v,0);pace=even;}
    body_parts=1;
    /* the console opened and closed: while he falls, the frame after he lies, through the landing, and twenty frames long */
    pause_seconds=1.5f;same=.1;
    for(v=0;v<2;v++)for(p=0;p<2;p++)for(on=0;on<2;on++)for(f=0;f<4;f++){
        static const int from[4]={5,20,12,3},to[4]={8,21,24,23};
        open_from=from[f];open_to=to[f];holds=on;arena=p;
        sprintf(name,"%s, %s, %s, open %d to %d",p?"arena":"play",views[v],on?"held":"not held",from[f],to[f]);
        die(name,v,0);open_from=open_to=-1;holds=1;arena=0;}
    /* no body drawn (the first-person death view): the fall's length alone; one whose drawing stops while it falls */
    camera_on=0;pause_seconds=1.5f;die("no body, pause 1.5",0,0);pause_seconds=0;die("no body, pause 0.0",0,0);camera_on=1;
    pause_seconds=0;stuck=1;die("a body that stops",1,0);stuck=0;
    pause_seconds=1.5f;same=.1;
    wall=.2f;die("a wall behind",1,0);wall=1;
    die("looking down",1,60);die("already looking steeper",1,80);die("looking up",1,-20);
    body_anim.g[AW_ANIM_DEATH].present=0;die("no death animation",1,0);
    return 0;}
"""


def run(view_text, tmp):
    """The lines of CAMERA_MAIN over the camera and the death scene of VIEW_TEXT (aw_view.c's text)."""
    camera = view_text[view_text.index(CAMERA):view_text.index(CAMERA_END)]
    scene = view_text[view_text.index(SCENE):view_text.index(SCENE_END)]
    motion = view_text[view_text.index(MOTION):view_text.index(MOTION_END)]
    (Path(tmp) / 'camera.c').write_text(STUBS + CAMERA_STUBS + '#define fight fight_view\n' + camera +
                                         '#undef fight\n' + scene + motion + CAMERA_MAIN, encoding='utf-8')
    subprocess.run(['cc', '-Wall', '-Wno-unused-function', '-ffunction-sections', '-Wl,--gc-sections', *UBSAN,
                    '-DAW_ANIM_HOST_TEST', '-I', str(SRC), '-o', tmp + '/camera', tmp + '/camera.c', str(SRC / 'aw_view_rules.c'), str(SRC / 'aw_anim.c'),
                    str(SRC / 'aw_msgbox_rules.c'), str(SRC / 'aw_layout.c'), '-lm'], check=True)
    return subprocess.run([tmp + '/camera'], check=True, capture_output=True, text=True).stdout.splitlines()


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class DeathCameraTests(unittest.TestCase):
    # from 31 above the ground, 48 behind the player: the lying bone is 2 up and 20 nearer, the baked body's floor at 48
    PARTS = math.degrees(math.atan2(HEIGHT - 2, DISTANCE - 20))
    BAKED = math.degrees(math.atan2(HEIGHT, DISTANCE))

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [r.split('|') for r in run((SRC / 'aw_view.c').read_text(encoding='utf-8'), tmp)]
        global DEATH_GROUP
        DEATH_GROUP = rows.pop(0)[0]
        cls.rows = {r[0]: r[1:] for r in rows}

    def check(self, name, first, lying, question, after=None, frame=FRAMES - 1):
        row = self.rows[name]
        self.assertAlmostEqual(float(row[0].split()[1]), first, delta=.02, msg=(name, row))
        self.assertAlmostEqual(float(row[1].split()[1]), lying, delta=.02, msg=(name, row))
        self.assertAlmostEqual(float(row[2].split()[1]), question, delta=.02, msg=(name, row))
        self.assertEqual(int(row[2].split()[-1]), frame, (name, row))
        if after is not None:
            self.assertAlmostEqual(float(row[3].split()[1]), after, delta=.02, msg=(name, row))
        self.assertEqual(row[4], 'back 0 ahead 0 again 0', (name, row))

    def test_it_turns_only_in_the_death_view_and_only_when_asked(self):
        for baked, end in (('parts', self.PARTS), ('baked', self.BAKED)):
            for start, after in (('first person', -99), ('third person', 0)):
                self.check('%s, death view on, follow on, %s' % (start, baked), 0, end, end, after)
                self.check('%s, death view on, follow off, %s' % (start, baked), 0, 0, 0, after)
            # aw_view_death 0: a player seen from behind keeps the view as it is, one in first person has no such camera
            for follow in ('on', 'off'):
                self.check('third person, death view off, follow %s, %s' % (follow, baked), 0, 0, 0, 0)
                row = self.rows['first person, death view off, follow %s, %s' % (follow, baked)]
                self.assertEqual((row[0], row[3], row[5]), ('first -99.00', 'after -99.00', 'poses 0'), row)

    def test_a_lost_round_of_the_arena_is_followed_too(self):
        # its death has no question of its own, the round's result comes in its place and with the same wait
        for start in ('first person', 'third person'):
            row = self.rows['arena, ' + start]
            self.assertAlmostEqual(float(row[1].split()[1]), self.PARTS, delta=.02, msg=row)
            self.assertEqual(row[2], 'question %s at frame %d' % (row[1].split()[1], FRAMES - 1), row)
            self.assertTrue(1.4999 <= float(row[6].split()[1]) <= 1.6001, row)
            self.assertEqual(row[4], 'back 0 ahead 0 again 0', row)

    def test_the_question_never_comes_before_the_body_lies(self):
        # the frames all alike (the longest two only a fixed frame time gives), and changing as they do in play
        paces = ['%s s a frame' % s for s in ('0.100', '0.071', '0.017', '0.500', '2.000')]
        paces += ['short then long', 'long then short', 'by turns', 'spikes', 'any']
        for body, end in (('parts', self.PARTS), ('baked', self.BAKED)):
            for start in ('first person', 'third person'):
                for pause in ('0.0', '1.5'):
                    for pace in paces:
                        name = '%s, %s, pause %s, %s' % (body, start, pause, pace)
                        self.check(name, 0, end, end)
                        lain, _all, last = map(float, self.rows[name][6].split()[1::2])
                        # from the picture the body lies in to the question's: the pause, and no more than one frame over
                        self.assertGreaterEqual(lain, float(pause) - 1e-4, (name, lain))
                        self.assertLess(lain, float(pause) + (last if float(pause) else 0) + 1e-4, (name, lain))

    def test_a_menu_or_the_console_never_starts_the_fall_again(self):
        # before: every opening and closing restarted the body's animation under a clock that ran on, so the question or the
        # Arena's result came over a body at the third of its 26 poses
        names = [n for n in self.rows if ', open ' in n]
        self.assertEqual(len(names), 32)
        for name in names:
            self.check(name, 0, self.PARTS, self.PARTS)
            lain = float(self.rows[name][6].split()[1])
            self.assertGreaterEqual(lain, 1.5 - 1e-4, (name, lain))
            self.assertLess(lain, 1.6 + 1e-4, (name, lain))
            restarts, group = self.rows[name][7].split()[1::2]      # alive again: restarted as at every change of view
            self.assertEqual(restarts, '1', name)
            self.assertNotEqual(group, DEATH_GROUP, name)

    def test_the_question_comes_without_a_body_that_falls(self):
        for name, least, most in (('no body, pause 1.5', FALL + 1.5, FALL + 1.7), ('no body, pause 0.0', FALL, FALL + .1),
                                  ('a body that stops', FALL + 1.9, FALL + 2.2)):
            lain, whole, _last = map(float, self.rows[name][6].split()[1::2])
            self.assertEqual(lain, 0, name)
            self.assertGreaterEqual(whole, least - 1e-4, name)
            self.assertLessEqual(whole, most + 1e-4, name)

    def test_the_ends_of_the_turn(self):
        self.check('a wall behind', 0, 75, 75)      # pulled in past the body: the steepest look down
        self.check('looking down', 60, 75, 75)      # from high up and near: the body lies almost under the camera
        self.check('already looking steeper', 80, 80, 80)
        self.check('looking up', -20, float(self.rows['looking up'][1].split()[1]), float(self.rows['looking up'][2].split()[1]))
        self.assertGreater(float(self.rows['looking up'][1].split()[1]), 0)
        row = self.rows['no death animation']       # a body that stays on its feet is not looked down at
        self.assertEqual((row[0], row[5]), ('first 0.00', 'poses 0'), row)


if __name__ == '__main__':
    unittest.main()
