# SPDX-License-Identifier: GPL-3.0-only
"""dbg route record / stop / list / play (DBG-INTERACT-ROUTES-73 part 2; docs/FS-UAE-DEVELOPMENT.md "Routes that
worked"): a way walked, kept by name and walked again by the player's own movement.

Natively (tests/aga_route_test.c over engine/aga/src/aw_route_rules.c alone): the points a walk keeps (a straight road,
a corner, a ramp), every walked place within the side and height limits of the kept line, a door and a gap between
places, the file written and read back to the same text, the files refused, the legs a play walks (16 points a dbg
goto route line), the limits. Here too: the engine's half (aw_route.c) walks with dbg goto route and uses doors with
dbg interact ref, never a teleport; it runs only while asked (host.c's one pointer test, NULL); New Game ends it; the
build, release, catalogue, page and cost lists name it."""
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
OWN_WARNINGS = ['-Wall', '-Wextra', '-Wformat-security', '-Wno-missing-field-initializers', '-Wunused',
                '-Wno-unused-parameter', '-Wsign-compare', '-Wshadow', '-Wmissing-prototypes', '-Werror']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head):
    at = text.index(head)
    end = text.index('\n}\n', at)
    return text[at:end + 2]


class Rules(unittest.TestCase):
    def test_the_rules_natively(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'check'
            cmd = ['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC), str(ROOT / 'tests' / 'aga_route_test.c'),
                   str(SRC / 'aw_route_rules.c'), '-lm', '-o', str(exe)]
            built = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=300)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn('aga_route_test: ok', ran.stdout)

    def test_no_engine_and_no_float_printing_in_the_rules(self):
        rules = uncommented(code('aw_route_rules.c'))
        self.assertEqual(re.findall(r'#include\s+"([^"]+)"', rules), ['aw_route_rules.h'])
        # numbers are written by hand, one decimal (the engine's printf family: ENGINE-FPSP-MISSING-31)
        self.assertNotRegex(rules, r'%[0-9.]*[fge]')
        self.assertNotRegex(rules, r'\b(malloc|calloc|free|strtod|atof)\s*\(')


class Engine(unittest.TestCase):
    def setUp(self):
        self.route = uncommented(code('aw_route.c'))

    def test_off_costs_one_pointer_test(self):
        host = code('host.c')
        self.assertIn('    if (aw_route_frame)\n        aw_route_frame ();', host)
        frame = host[host.index('void _Host_Frame (float time)'):]
        self.assertLess(frame.index('AW_ExecFrame ();'), frame.index('aw_route_frame ();'))
        self.assertLess(frame.index('aw_route_frame ();'), frame.index('Cbuf_Execute ()'))
        # set only while a recording, a play or dbg writemap's trail runs (DBG-WRITEMAP-ROUTE-77: one pointer, one
        # dispatcher), NULL again at every end, at the boot and at New Game
        self.assertEqual(sorted(set(re.findall(r'aw_route_frame=(\w+);', self.route))), ['NULL', 'route_frame'])
        sets = function(self.route, 'static void frame_set(void){')
        self.assertIn('if(aw_trail_on || rt.mode!=RT_OFF)aw_route_frame=route_frame;\n    else aw_route_frame=NULL;', sets)
        frame = function(self.route, 'static void route_frame(void){')
        self.assertIn('if(aw_trail_on)trail_frame();', frame)
        self.assertIn('if(rt.mode==RT_RECORD)record_frame();\n    else if(rt.mode==RT_PLAY)play_frame();', frame)
        end = function(self.route, 'static void end_run(void){')
        self.assertIn('free(rt.r);', end)
        self.assertIn('frame_set();', end)
        self.assertIn('end_run();', function(self.route, 'static void route_reset(int new_game){'))
        init = function(self.route, 'void AW_DbgRouteInit(void){')
        self.assertIn('AW_ResetRegister("dbg route",route_reset,NULL);', init)
        self.assertIn('{void AW_DbgRouteInit(void);AW_DbgRouteInit();}', code('aw_debug.c'))

    def test_a_play_walks_and_uses_doors_never_teleports(self):
        play = function(self.route, 'static void play_frame(void){')
        self.assertIn('AW_DbgRouteLegLine(rt.r,rt.seg,rt.leg,rt.run,rt.path,line,sizeof(line)-1)', play)
        self.assertIn('"aw_goto_use ref %lu %s%s\\n",s->door', play)
        for word in ('aw_tp', 'aw_teleport', 'setpos', 'position', ' tp ', 'coc'):
            self.assertNotIn(word, self.route)
        # a leg counts only when its goto said reached; a door only when its interact said door used; a gap ends it
        self.assertIn('strncmp(done,"reached",7)', play)
        self.assertIn('strncmp(done,"door used",9)', play)
        self.assertIn('if(s->left!=1){', play)
        start = function(self.route, 'static void play_start(const char *name,int run,int path){')
        self.assertIn('if(!seg_here(s)){', start)   # not at the route's start: refused, no teleport there

    def test_the_interact_end_is_counted_once_a_run(self):
        ix = uncommented(code('aw_interact.c'))
        finish = function(ix, 'static void finish(const char *outcome,const char *detail){')
        self.assertEqual(finish.count('done_said(outcome);'), 1)
        # after the done line (the route's point lines are no end, nor a waypoint walk's last point before its FIND,
        # DBG-READMAP-ROUTE-77), the done line's own text left as it was
        self.assertLess(finish.index('say("%s: done: %s'), finish.index('if(!next && !find_next)done_said(outcome);'))
        self.assertIn('done_said("failed: not reached");', function(ix, 'static void route_next(void){'))

    def test_the_door_is_the_one_aimed_before_the_load(self):
        # one watch of the place for the recording and dbg writemap's trail alike (DBG-WRITEMAP-ROUTE-77)
        watch = function(self.route, 'static int watch_frame(watch_t *w,int *world,float at[3],int *by_door,'
                                     'unsigned long *door_used){')
        self.assertIn('if(AW_SceneAimedLoadDoor(&door,NULL,NULL,0) && door){w->door=door;w->door_at=realtime;}', watch)
        self.assertIn('*by_door=w->door && w->last_play-w->door_at<=DOOR_SEEN;', watch)
        self.assertIn('if(!in_play()){w->loaded=1;return -1;}', watch)
        rec = function(self.route, 'static void record_frame(void){')
        self.assertIn('if((changed=watch_frame(&rt.w,&world,at,&by_door,&door))<0)return;', rec)
        self.assertIn('watch_keep(&rt.w,world,at);', rec)
        trail = function(self.route, 'static void trail_frame(void){')
        self.assertIn('if((changed=watch_frame(&tr.w,&world,at,&by_door,&door))<0)return;', trail)
        self.assertIn('watch_keep(&tr.w,world,at);', trail)
        self.assertEqual(self.route.count('AW_SceneAimedLoadDoor('), 1)

    def test_the_lists_name_it(self):
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn('\taw_route_rules.c aw_route.c \\\n', make)
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for f in ('engine/aga/src/aw_route.c', 'engine/aga/src/aw_route.h', 'engine/aga/src/aw_route_rules.c',
                  'engine/aga/src/aw_route_rules.h', 'tests/aga_route_test.c', 'tests/test_route.py',
                  'tests/macros/mechanics/tooling/route_record_play_gym.awdbg'):
            self.assertIn(f, listed)
        rows = [r for r in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if r.startswith('PLAYTESTING|route|aw_route|')]
        self.assertEqual(len(rows), 1)
        self.assertLessEqual(len(rows[0].encode('utf-8')), 382)
        for word in ('record NAME', 'stop', 'list', 'play NAME', 'run', 'path', 'status'):
            self.assertIn(word, rows[0])
        page = (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Routes that worked', page)
        self.assertIn('`dbg route', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| Routes that worked ([Routes that worked](../FS-UAE-DEVELOPMENT.md#routes-that-worked)) ', cost)


if __name__ == '__main__':
    unittest.main()
