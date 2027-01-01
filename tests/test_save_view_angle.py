# SPDX-License-Identifier: GPL-3.0-only
"""A loaded game looks exactly where its save looked (SAVE-LOAD-TURNS-VIEW-ONE-STEP-79).

The server's message for the view (svc_setangle) holds whole degrees cut to steps of 360/256, so each load turned the view
by up to 2.4 degrees, and a save of the turned view lost as much again. The engine's own code (common.c's encoding, the
view's hand-over in aw_save.c) runs as host C: a load says the view in the client's start message and again in its first
frames; saves and loads in a row keep it to the last bit; every other message for the view is read as before, also one
whose few bits are the same: what counts is the exact view of the server's own player."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']

HEAD = r"""
#include <stdio.h>
#define SIGNONS 4
#include <stddef.h>
static struct {int signon,demoplayback;} cls;static struct {int active;} sv={1};
typedef struct {struct {float angles[3];} v;} edict_t;typedef struct {edict_t *edict;} client_t;
static edict_t player;static client_t client={&player};static struct {client_t *clients;} svs={&client};
static float view[3];                               /* cl.viewangles */
static int encoded(float f){return ((int)f*256/360) & 255;}          /* common.c MSG_WriteAngle */
static float decoded(int b){return (signed char)b*(360.0/256);}      /* MSG_ReadAngle over MSG_ReadChar */
"""
MAIN = r"""
/* svc_setangle written for the view of the server's player and read by the client */
static void told(float pitch,float yaw){
    player.v.angles[0]=pitch;player.v.angles[1]=yaw;
    view[0]=decoded(encoded(pitch));view[1]=decoded(encoded(yaw));view[2]=0;
    view_restored(view);}
static void play(int frames){while(frames-->0)view_restored_tick();}
/* a load of a save that holds PITCH and YAW: the start message says it before the client is in the game, twice in one
 * message (host_cmd.c Host_Spawn_f and sv_main.c SV_WriteClientdataToMessage), AGAIN once more in play */
static void load(float pitch,float yaw,int again){
    view_saved[0]=pitch;view_saved[1]=yaw;view_due=1;
    cls.signon=2;play(40);told(pitch,yaw);told(pitch,yaw);
    cls.signon=SIGNONS;play(1);if(again)told(pitch,yaw);
    play(10);}
int main(void){
    int i,k,bad=0,worst=0;float pitch,yaw;
    /* three saves of the loaded game in a row, from every view a mouse can leave */
    for(i=0;i<20000;i++){
        float p0=pitch=-80+i*.008f,y0=yaw=i*.018f;
        for(k=0;k<3;k++){load(pitch,yaw,i&1);pitch=view[0];yaw=view[1];if(pitch!=p0 || yaw!=y0)bad++;}
        /* what the bytes alone give */
        {float d=y0-decoded(encoded(y0));if(d>180)d-=360;if(d<0)d=-d;if((int)(d*1000)>worst)worst=(int)(d*1000);}
    }
    printf("turned %d, the bytes alone up to %d.%03d\n",bad,worst/1000,worst%1000);
    load(-11.3f,279.7f,0);printf("loaded %.4f %.4f\n",view[0],view[1]);
    load(0,90,1);printf("control %.4f %.4f\n",view[0],view[1]);
    /* another view while the load's is still expected: read as sent, and the load's is over */
    view_saved[0]=-11.3f;view_saved[1]=279.7f;view_due=1;cls.signon=2;told(0,45);printf("other %.4f %.4f\n",view[0],view[1]);
    told(-11.3f,279.7f);printf("after it %.4f %.4f\n",view[0],view[1]);
    /* a turn by a script into the same few bits, at once after the load: its own, and the load's is over */
    view_saved[0]=1.9f;view_saved[1]=279.7f;view_due=1;cls.signon=2;told(1.9f,279.7f);
    cls.signon=SIGNONS;play(1);told(-1.9f,279.7f);printf("same bits %.4f %.4f due %d\n",view[0],view[1],view_due);
    /* a load whose view nobody says: over after the first frames of play, kept while the client is still coming in */
    view_due=1;cls.signon=2;play(500);printf("coming in, due %d",view_due);
    cls.signon=SIGNONS;play(2);printf(", two frames %d",view_due!=0);play(1);printf(", three %d\n",view_due);
    /* the session ends in those frames and a demo's message for the view comes: read as sent, the load's is over, also when
     * the next game's player happens to look the same way */
    for(i=0;i<4;i++){
        int by;
        for(by=0;by<2;by++){
            view_saved[0]=player.v.angles[0]=-11.3f;view_saved[1]=player.v.angles[1]=279.7f;
            view_due=1;cls.signon=SIGNONS;play(1);
            cls.signon=0;sv.active=i!=0;if(i==1)svs.clients=NULL;if(i==2)client.edict=NULL;cls.demoplayback=i==3;
            view[0]=decoded(encoded(-11.3f));view[1]=decoded(encoded(279.7f));
            if(by)play(1);else view_restored(view);
            printf("%s %d: %.4f %.4f due %d",by?"tick":"ended",i,view[0],view[1],view_due);
            svs.clients=&client;client.edict=&player;sv.active=1;cls.demoplayback=0;cls.signon=2;
            told(-11.3f,279.7f);printf(", the next game %.4f %.4f\n",view[0],view[1]);}}
    /* later in play the same view said by a script is its own */
    load(-11.3f,279.7f,1);play(60);told(-11,279);printf("in play %.4f %.4f\n",view[0],view[1]);
    /* no load at all */
    view_due=0;told(-11.3f,279.7f);printf("no load %.4f %.4f\n",view[0],view[1]);
    return 0;}
"""


def text(name):
    return (SRC / name).read_text(encoding='utf-8')


def cut(source, start, end):
    return source[source.index(start):source.index(end, source.index(start))]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SavedViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        view = cut(text('aw_save.c'), '#define VIEW_SAID_FRAMES', 'static int pending_list_in;')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'view.c').write_text(HEAD + view + MAIN, encoding='utf-8')
            subprocess.run(['cc', '-Wall', *UBSAN, '-o', tmp + '/view', tmp + '/view.c'], check=True)
            cls.lines = subprocess.run([tmp + '/view'], check=True, capture_output=True, text=True).stdout.splitlines()

    def test_saves_in_a_row_keep_the_view(self):
        turned = re.fullmatch(r'turned (\d+), the bytes alone up to (\d+)\.\d+', self.lines[0])
        self.assertEqual(turned.group(1), '0', self.lines[0])
        self.assertEqual(turned.group(2), '2', self.lines[0])      # what each load did before
        self.assertEqual(self.lines[1:3], ['loaded -11.3000 279.7000', 'control 0.0000 90.0000'])

    def test_every_other_message_is_read_as_before(self):
        self.assertEqual(self.lines[3:], ['other 0.0000 45.0000', 'after it -9.8438 -81.5625', 'same bits 0.0000 -81.5625 due 0',
                                          'coming in, due 1, two frames 1, three 0',
                                          *('%s %d: -9.8438 -81.5625 due 0, the next game -9.8438 -81.5625' % (by, i)
                                            for i in range(4) for by in ('ended', 'tick')), 'in play -9.8438 -81.5625',
                                          'no load -9.8438 -81.5625'])

    def test_the_wiring(self):
        common, parse, save = text('common.c'), text('cl_parse.c'), text('aw_save.c')
        # the message as it was, both ways
        self.assertIn('MSG_WriteByte (sb, ((int)f*256/360) & 255);', common)
        self.assertIn('return MSG_ReadChar() * (360.0/256);', common)
        case = cut(parse, 'case svc_setangle:', 'case svc_setview:')
        self.assertLess(case.index('MSG_ReadAngle'), case.index('aw_view_restored (cl.viewangles);'))
        self.assertLess(case.index('aw_view_restored (cl.viewangles);'), case.index('aw_view_turned ();'))
        self.assertIn('aw_view_restored=view_restored;', save[save.index('void AW_SaveInit(void)'):])
        self.assertIn('view_saved[0]=world.angles[0];view_saved[1]=world.angles[1];view_due=1;', save)
        self.assertIn('view_restored_tick();', cut(save, 'void AW_SaveTick(void)', '\n}\n'))
        # each place's spawn starts with none due, before a load's own is set
        spawn = cut(save, 'void AW_SaveSpawn(void)\n', '\n}\n')
        self.assertLess(spawn.index('view_due=0;'), spawn.index('if(loading){'))
        self.assertEqual(spawn.count('view_due'), 2)


if __name__ == '__main__':
    unittest.main()
