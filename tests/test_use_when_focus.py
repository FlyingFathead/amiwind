# SPDX-License-Identifier: GPL-3.0-only
"""The word usable of dbg goto and dbg interact (DBG-USE-WHEN-FOCUS-75): the walk asks the use key's focus as it goes
and ends the moment it is the target, then the face takes it (interact: the use; goto: faced).

Natively (tests/aga_usable_test.c, aw_interact_rules.c alone): the word, where it is refused, and when the walk asks
(within the use key's reach only, at most once in AW_IX_USABLE_FRAMES frames). Here, the engine's half: the ask in the
straight walk, the path grid's route and the local route; the ask is the stall's own (the use key's focus from where
the player stands, the same three focus tests), never a looser one; it moves no key but Shift's release and ends in the
face; the lines say where it was found; off without the word; the help, the catalogue, the generated page, the
automation docs, the cost table and the macro carry it.

And without the word (DBG-INTERACT-SEARCHES-BEFORE-USE-79, FromWhereHeStands): an interact that starts within the use key's
reach of its target asks that focus once before any walk, and uses it at once when it is the target."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_word_and_when_the_walk_asks(self):
        native.NativeSourceTests().compile_run(
            'aga_usable_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c',
                                  SRC / 'aw_pathfind_rules.c'],
            cflags=UBSAN)


class TheWalk(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_each_walk_asks_only_with_the_word(self):
        walk = function(self.glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        ask = 'if(ix.usable && usable_now(p))return;'
        self.assertIn(ask, walk)
        # after the point's and the door front's own walks, before the waits and the stand: the focus ends the walk
        self.assertLess(walk.index('if(ix.front==IX_FRONT_WALK)'), walk.index(ask))
        self.assertLess(walk.index(ask), walk.index('if(waiting(p,ix.aim,cmd))return;'))
        for head in ('static void route_frame(edict_t *p,usercmd_t *cmd){',
                     'static void local_frame(edict_t *p,usercmd_t *cmd){'):
            frame = function(self.glue, head)
            # on the way to a road a stuck walk goes to the road, past the target or not: that one does not ask
            far = 'if(ix.usable && !ix.far && %susable_now(p))return;' % ('!rd.stuck && ' if 'local_frame' in head else '')
            self.assertIn(far, frame, head)
            self.assertLess(frame.index('track(p);'), frame.index(far), head)
        # nowhere else: a flight does not ask
        self.assertEqual(self.glue.count('usable_now(p))return;'), 3)

    def test_the_ask_is_the_stalls_own(self):
        stall = function(self.glue, 'static int stall_use(edict_t *p,const float *eye,float distance,const char *what,')
        ask = function(self.glue, 'static int usable_now(edict_t *p){')
        focus = function(self.glue, 'static int focus_is_it(edict_t *p,const float *eye){')
        self.assertIn('if(!focus_is_it(p,eye))return 0;', ask)
        self.assertIn('if(!AW_InteractUsableAsk(distance,reach,(unsigned long)host_framecount,ix.usable_frame))return 0;',
                      ask)
        self.assertIn('eye_of(p,eye);distance=reach_of(eye);', ask)
        self.assertIn('reach=use_reach()', ask)
        for line in ('for(k=0;k<AW_IX_AIM_TRIES && !focus;k++){',
                     'else if(ix.being || !ix.measured || !AW_InteractAimTry(ix.lo,ix.hi,eye,k,at))break;',
                     'angles[1]=cl.viewangles[1];angles[2]=0;AW_InteractView(eye,at,&angles[1],&angles[0]);',
                     'kind=use_focus_from(p,angles,&r,&actor,&opening);',
                     'if(ix.being)focus=kind==AW_FOCUS_ACTOR && actor && ix.edict>0 && actor==EDICT_NUM(ix.edict);',
                     'else if(ix.kind==AW_TPI_DOOR)focus=(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED) && is_it(r);',
                     'else focus=kind==AW_FOCUS_THING && is_it(r);'):
            self.assertIn(line, stall)
            self.assertIn(line, focus)
        # it ends in the face, the run key let go; it never presses the use key or moves the view itself
        self.assertIn('stop_run_key();', ask)
        self.assertIn('to_face(p,how);', ask)
        for word in ('+use', 'cl.viewangles[0]=', 'cl.viewangles[1]=', 'forwardmove', 'Cbuf_AddText'):
            self.assertNotIn(word, ask)
            self.assertNotIn(word, focus)
        self.assertIn("usable: the use key's focus was it %ld from the eye, within its reach %ld", ask)

    def test_the_run_takes_the_word_and_the_done_line_says_it(self):
        start = function(self.glue, 'static void command(int use){')
        self.assertIn('ix.usable=a.usable;', start)
        self.assertLess(start.index('memset(&ix,0,sizeof(ix));'), start.index('ix.usable=a.usable;'))
        words = function(self.glue, 'static void route_words(char *out,int size){')
        self.assertIn('if(ix.usable_found)', words)
        self.assertIn("usable: the use key's focus was it %ld from the eye after", words)
        self.assertIn("never it before the walk's own end", words)

    def test_help_catalogue_page_docs_cost_and_macro(self):
        usage = function(self.glue, 'static void usage(int use){')
        self.assertIn('[noorbit] [usable]', usage)
        self.assertIn('usable: the walk asks the use key', usage)
        cat = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        rows = [l for l in cat.splitlines() if l.startswith(('PLAYTESTING|goto|', 'PLAYTESTING|interact|'))]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIn('[usable]', row)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertEqual(page.count('[usable]'), 2)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('- `usable`, after the target among those words, `dbg goto` and `dbg interact`', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg goto ... usable`, `dbg interact ... usable` |', cost)
        macro = (ROOT / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'use_when_usable.awdbg').read_text(
            encoding='utf-8')
        self.assertIn('dbg interact aw_gym_box usable', macro)
        self.assertIn('dbg goto aw_gym_box usable', macro)
        self.assertEqual(macro.count('waitfor line "usable: the use key\'s focus was it"'), 2)


FROM_HERE = r"""
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_interact.h"
#include "aw_activate.h"
#define AW_TPI_DOOR 7
#define Q_snprintf snprintf
#define VectorCopy(a,b) ((b)[0]=(a)[0],(b)[1]=(a)[1],(b)[2]=(a)[2])
typedef struct {int dummy;} edict_t;
static edict_t edicts[4];
float Q_atan2(float y,float x){return atan2f(y,x);}
#define EDICT_NUM(n) (&edicts[n])
static struct {float viewangles[3];} cl;
static struct {int use,path,being,kind,measured,edict;unsigned reference;float aim[3],half,lo[3],hi[3];} ix;
/* the eye and the use box of the door seen in play, from the run's own lines: 21 from it, its aim point 13 below the eye;
 * FOCUS the kind and the reference the use key has from there when the view is on the aim point AT_TRY */
static float eye_at[3],gap,reach_is=56,stop_is=32;
static int blocked,focus_kind,at_try,asks,walks,plans,faces,stands;static unsigned focus_ref;static edict_t *focus_actor;
static char said[200];
static void eye_of(edict_t *p,float *eye){(void)p;VectorCopy(eye_at,eye);}
static float reach_of(const float *eye){(void)eye;return gap;}
static float use_reach(void){return reach_is;}
static float stop_distance(void){return stop_is;}
static int is_it(unsigned r){return r && r==ix.reference;}
static const char *line_blocker(edict_t *p,float *short_by){(void)p;*short_by=25;return blocked?"the map":NULL;}
static int use_focus_from(edict_t *p,const float *angles,unsigned *r,edict_t **actor,int *opening){
    (void)p;(void)angles;*opening=0;*r=0;*actor=NULL;
    if(asks++!=at_try)return AW_FOCUS_NONE;
    *r=focus_ref;*actor=focus_actor;return focus_kind;
}
static void to_face(edict_t *p,const char *how){(void)p;faces++;snprintf(said,sizeof(said),"%s",how);}
static void no_stand(edict_t *p){(void)p;stands++;}
static int start_walk(edict_t *p){(void)p;walks++;return 1;}
static void plan_route(edict_t *p){(void)p;plans++;}
%(stand)s
%(focus)s
%(here)s
static void keys_tail(edict_t *p){
    float short_by=0;int stand;
%(tail)s
static int bad;
static void check(int ok,const char *what){printf("%s %s\n",ok?"PASS":"FAIL",what);if(!ok)bad++;}
static void door(void){
    memset(&ix,0,sizeof(ix));ix.use=ix.path=ix.measured=1;ix.kind=AW_TPI_DOOR;ix.reference=148757;
    ix.aim[0]=2598;ix.aim[1]=1355;ix.aim[2]=189;ix.half=4;
    ix.lo[0]=2583;ix.lo[1]=1333;ix.lo[2]=168;ix.hi[0]=2599;ix.hi[1]=1356;ix.hi[2]=200;
    eye_at[0]=2613;eye_at[1]=1367;eye_at[2]=202;gap=21;reach_is=56;blocked=1;
    focus_kind=AW_FOCUS_DOOR;focus_ref=148757;focus_actor=NULL;at_try=0;
    asks=walks=plans=faces=stands=0;said[0]=0;cl.viewangles[0]=21;cl.viewangles[1]=219;
}
int main(void){
    edict_t *p=&edicts[1];
    door();keys_tail(p);
    check(faces==1 && !walks && !plans,"in reach, the doorway in the line, the use key's focus on it: used at once, no search");
    check(asks==1 && strstr(said,"21 from it")!=NULL,"asked once, and the line says how far it is");
    check(cl.viewangles[0]==21 && cl.viewangles[1]==219,"the player's view is not moved by the asking");
    door();at_try=2;keys_tail(p);
    check(faces==1 && !walks,"its focus from another aim point over the box: used at once too");
    door();focus_kind=AW_FOCUS_THING;focus_ref=5;keys_tail(p);
    check(!faces && walks==1 && plans==1,"the focus on another thing: the walk, as before");
    door();focus_kind=AW_FOCUS_NONE;focus_ref=0;keys_tail(p);
    check(!faces && walks==1 && plans==1 && asks==AW_IX_AIM_TRIES,"no focus: the walk, after one round of the aim points");
    door();gap=57;keys_tail(p);
    check(!faces && walks==1 && !asks,"out of the use key's reach: the walk, nothing asked");
    door();eye_at[0]=2644;gap=48;blocked=0;keys_tail(p);
    check(faces==1 && !walks,"past the walk's own stop, in the use key's reach and its focus: used at once");
    door();blocked=0;keys_tail(p);
    check(faces==1 && !asks && !strcmp(said,"(in reach where the player stands: no walk)"),"a clear line: as before");
    door();ix.use=0;keys_tail(p);
    check(!faces && walks==1 && !asks,"goto: the walk, as before");
    door();ix.being=1;ix.kind=0;ix.edict=2;focus_kind=AW_FOCUS_ACTOR;focus_actor=&edicts[2];eye_at[0]=2660;gap=55;reach_is=72;
    blocked=0;keys_tail(p);
    check(!faces && walks==1,"a person past the walk's stop may walk on: walked to");
    door();ix.being=1;ix.kind=0;ix.edict=2;focus_kind=AW_FOCUS_ACTOR;focus_actor=&edicts[2];keys_tail(p);
    check(faces==1 && !walks,"a person behind a counter within that stop, the focus on him: at once");
    printf("VERDICT %d failed\n",bad);
    return bad!=0;
}
"""


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class FromWhereHeStands(unittest.TestCase):
    """DBG-INTERACT-SEARCHES-BEFORE-USE-79: in play dbg interact ... path stood 21 from a load door, in its use reach of 56,
    and searched a walk to it for 28 seconds, because the doorway's placement meets the line to the door's box; then it
    walked 0 units and used the door from the same place. The engine's own functions, compiled alone with made-up
    neighbours; an engine without the ask fails these checks."""

    def test_a_target_the_use_key_takes_from_here_is_used_at_once(self):
        glue = code('aw_interact.c')
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        text = FROM_HERE
        for name, part in (
                ('stand', function(glue, 'static int stand_now(edict_t *p){')),
                ('focus', function(glue, 'static int focus_is_it(edict_t *p,const float *eye){')
                 if 'static int focus_is_it(edict_t *p,const float *eye){' in glue else ''),
                ('here', function(glue, 'static int use_from_here(edict_t *p){')
                 if 'static int use_from_here(edict_t *p){' in glue else ''),
                ('tail', keys[keys.index('    stand=stand_now(p);'):])):
            text = text.replace('%(' + name + ')s', part, 1)
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'here.c', Path(tmp) / 'here'
            source.write_text(text, encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *UBSAN, '-ffunction-sections', '-Wl,--gc-sections',
                                    '-I' + str(SRC), str(source), str(SRC / 'aw_interact_rules.c'), '-lm', '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual(ran.stdout.count('PASS '), 12, ran.stdout)

    def test_it_stands_before_the_walk_and_never_presses_the_key_itself(self):
        glue = uncommented(code('aw_interact.c'))
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        ask = 'if((stand==AW_IX_STAND_OK || (stand==AW_IX_STAND_NEARER && !ix.being)) && use_from_here(p))return;'
        self.assertLess(keys.index('if(stand==AW_IX_STAND_OK && !line_blocker(p,&short_by))'), keys.index(ask))
        self.assertLess(keys.index(ask), keys.index('if(start_walk(p) && ix.path)plan_route(p);\n}'))
        self.assertEqual(glue.count('use_from_here(p))return;'), 1)
        here = function(glue, 'static int use_from_here(edict_t *p){')
        for word in ('+use', 'press_use', 'viewangles', 'forwardmove', 'Cbuf_AddText'):
            self.assertNotIn(word, here)

    def test_documented(self):
        page = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn("and the use key's focus is it from here: no walk)", page)


if __name__ == '__main__':
    unittest.main()
