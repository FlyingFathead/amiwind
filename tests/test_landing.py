# SPDX-License-Identifier: GPL-3.0-only
"""dbg landing on|off|now (LANDING-SANITY-75): the landing check, a development diagnostic, off by default. The rules
natively (tests/aga_landing_test.c: the change that begins a check, which check a newer one replaces, settling with
TRANSITION, the air and an unloaded floor waited for, noclip not judged, the time limit, the verdicts, a load's missed
arrival per kind with each line tested below, at and above it); here the engine's wiring: the frame hook NULL while off,
the arrival record at the spawn (before a being arrival's step, only while on), the read-only engine side (it never
moves the player, presses a key or fails a step: a warning, never a failure), one traced look per judgement, the
WARNING line's place rows, the catalogue row, the console page, the docs and the cost row. Fails on an engine without
the command."""
import os
import re
import shutil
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


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start) + 3]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_changes_the_settling_the_verdicts_and_the_arrivals(self):
        native.NativeSourceTests().compile_run('aga_landing_test.c', [SRC / 'aw_landing_rules.c'], cflags=UBSAN)


class EngineWiring(unittest.TestCase):
    def test_off_by_default_one_pointer_test_a_frame(self):
        glue = code('aw_landing.c')
        self.assertIn('Cmd_AddCommand("aw_landing",command);', glue)
        self.assertIn('aw_landing_tick=NULL;                   /* off by default', glue)
        self.assertIn('{void AW_LandingInit(void);AW_LandingInit();}', code('aw_debug.c'))
        tick = function(uncommented(code('aw_scene.c')), 'void AW_SceneTick(void) {')
        self.assertIn('if(aw_landing_tick)aw_landing_tick();', tick)
        # the hook comes before the scene tick's first return (a door or a Recall waiting), so it runs every frame
        self.assertLess(tick.index('aw_landing_tick()'), tick.index('return'))
        # on sets the frame hook, off clears it; nothing else sets it
        command = function(uncommented(glue), 'static void command(void){')
        self.assertIn('aw_landing_tick=tick;', command)
        self.assertIn('aw_landing_tick=NULL;', command)
        self.assertEqual(uncommented(glue).count('aw_landing_tick=tick;'), 1)

    def test_the_arrival_is_recorded_where_the_spawn_placed_him_only_while_on(self):
        scene = uncommented(code('aw_scene.c'))
        record = function(scene, 'static void arrival_record(edict_t *p,int kind) {')
        self.assertIn('if(!aw_landing_tick)return;', record)
        self.assertLess(record.index('if(!aw_landing_tick)return;'), record.index('arrived.count++;'))
        # nothing in it moves him: it copies his origin, never writes it
        self.assertNotRegex(record, r'p->v\.\w+\s*=|SV_LinkEdict|install_spot')
        spawn = function(scene, 'void AW_SceneSpawn(edict_t *p) {')
        # the kind is taken before map_jump is cleared, from the same numbers the placement uses
        self.assertIn('int asked=map_jump==3 || (!map_jump && region_crossing)?AW_LAND_ASKED_EXACT:'
                      'map_jump==2?AW_LAND_ASKED_HEIGHT:\n                  map_jump==1?AW_LAND_ASKED_XY:'
                      'AW_LAND_ASKED_MARKER;', spawn)
        self.assertLess(spawn.index('int asked='), spawn.index('map_jump=0;'))
        # recorded after every placement (a map jump with its hold, a crossing, a door's arrival) and before a being
        # arrival's step beside its being, so that step is never read as a missed arrival
        self.assertLess(spawn.index('arrival_hold_begin(p,next.arrival);'), spawn.index('arrival_record(p,asked);'))
        self.assertLess(spawn.index('}else placed=arrival_place(p,next.arrival,0);'),
                        spawn.index('arrival_record(p,asked);'))
        self.assertLess(spawn.index('arrival_record(p,asked);'), spawn.index('aw_tp_being_arrive();'))
        # a saved game, a start, a typed map: recorded with nothing asked
        self.assertIn('else AW_PlacePlayer(p,p->v.origin);\n        arrival_record(p,AW_LAND_ASKED_NONE);', spawn)
        self.assertEqual(scene.count('arrival_record(p,'), 2)

    def test_read_only_a_warning_never_a_failure(self):
        glue = uncommented(code('aw_landing.c'))
        # never moves him, turns him, changes his movement or presses a key
        self.assertNotRegex(glue, r'->v\.\w+(\[\d\])?\s*=[^=]')
        for word in ('SV_LinkEdict', 'Cbuf_AddText', 'Cbuf_InsertText', 'install_spot', 'AW_Unstuck', 'aw_teleport',
                     'movetype=', 'velocity[0]=', 'origin[0]='):
            self.assertNotIn(word, glue)
        # never ends a walk or fails a step
        for word in ('AW_ExecStuck', 'AW_InteractStuck', 'AW_ExecFail', 'fail(', 'Host_Error'):
            self.assertNotIn(word, glue)
        judge = function(glue, 'static void judge(edict_t *p){')
        # one traced look per judgement, the untraced one a frame
        self.assertEqual(judge.count('AW_BodyStateOf(p,&b,1);'), 1)
        tick = function(glue, 'static void tick(void){')
        self.assertIn('AW_BodyStateOf(p,&b,0);', tick)
        self.assertNotIn('AW_BodyStateOf(p,&b,1);', tick)
        # a line only for an anomaly: an ordinary landing returns before any text is made
        self.assertLess(judge.index('if(!AW_LandingWarns(v))return;'), judge.index('say(line);'))
        self.assertIn('"Landing: WARNING: %s, after %s (%s %.1f s after it began): %s%s; a warning only: "\n'
                      '               "nothing moved, the run goes on"', judge)
        # the miss is a load's only, judged from where the spawn placed him and where he settled
        self.assertIn('if(ld.check.event==AW_LAND_LOAD)miss=AW_LandingMiss(ld.kind,ld.asked,ld.placed,p->v.origin,'
                      'p->v.mins[2],&by);', judge)
        # a load in flight is never judged: its own check begins once it has arrived
        self.assertLess(tick.index('if(AW_SceneStarting())return;'), tick.index('AW_BodyStateOf'))

    def test_the_warning_carries_the_place_rows(self):
        glue = uncommented(code('aw_landing.c'))
        rows = function(glue, 'static void evidence(edict_t *p,const aw_body_t *b,char *out,int size){')
        # the place as the debug HUD writes it (map, Interior or Exterior, cell and region, local and global XYZ,
        # facing and tilt), then the feet, the state, the surface, the water, the velocity, Levitate, Water Walking
        self.assertIn('AW_InteractPlaceWords(at,sizeof(at))', rows)
        for part in ('feet local %.1f %.1f %.1f', 'body %s (traced)', 'surface: %s, ground entity %d',
                     'water level %d, contents %d%s', 'velocity %.0f %.0f %.0f', 'Levitate %s, Water Walking %.0f'):
            self.assertIn(part, rows)
        interact = uncommented(code('aw_interact.c'))
        self.assertIn('place_words(p,out,size);', function(interact, 'int AW_InteractPlaceWords(char *out,int size){'))
        place = function(interact, 'static void place_words(edict_t *p,char *out,int size){')
        for part in ('Exterior, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, facing %s',
                     'Interior, cell \\"%s\\", local %ld %ld %ld, facing %s'):
            self.assertIn(part, place)

    def test_command_catalogue_console_page_docs_and_cost(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_stucktest_rules.c aw_stucktest.c aw_landing_rules.c aw_landing.c', makefile)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [r for r in catalogue.splitlines() if r.startswith('PLAYTESTING|landing|aw_landing|')]
        self.assertEqual(len(row), 1)
        for part in ('[on / off / now]', 'off by default', 'WARNING', 'never a failure', 'never moves him',
                     '(cost: off, none)'):
            self.assertIn(part, row[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg landing` |', page)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Landing check', dev)
        self.assertIn('[Landing check](#landing-check)', dev)
        for part in ('Landing: WARNING:', 'never a failure', 'TRANSITION', '`dbg landing now`', '`dbg landing off`'):
            self.assertIn(part, dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('../FS-UAE-DEVELOPMENT.md#landing-check', cost)
        self.assertIn('`dbg landing on`', cost)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_landing.c', 'engine/aga/src/aw_landing.h', 'engine/aga/src/aw_landing_rules.c',
                     'tests/aga_landing_test.c', 'tests/test_landing.py'):
            self.assertIn('"%s"' % name, files)

    def test_the_query_is_the_walkers_own(self):
        # the same physical-state query the walker's credit and the stuck test read (aw_body.c), never a copy of it
        glue = code('aw_landing.c')
        self.assertIn('#include "aw_pathfind.h"', glue)
        self.assertNotIn('SV_Move', glue)
        self.assertNotIn('SV_PointContents', glue)
        self.assertIn('int AW_BodyStateOf(edict_t *e,aw_body_t *b,int trace){', code('aw_body.c'))


if __name__ == '__main__':
    unittest.main()
