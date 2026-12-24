# SPDX-License-Identifier: GPL-3.0-only
"""A debug kill reaches the actor record at once (DEBUG-KILL-DEATH-LATE-TO-RECORD-73).

The debug kill (chim actors kill, dbg kill) of a calm person or creature laid the body down while the actor record
stayed alive: GetDeadCount stayed 0 and no death reached the record until a script read that actor, because the kill
only marked the fighter sheet, and the record learned it from the fighters' sync, which runs only while a fight is
on. Since the actor health states, the kill's dead branch ends with the same record death a blow's death gives: the
sheet stored at once (actor_died, the sheet store). The wiring is checked here; the record half runs natively on the
real actor record (tests/aga_debug_kill_record_test.c), with the real sheet-to-record step cut out of aw_actorhealth.c."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


def sheet_slice():
    """aw_actorhealth.c's sheet_values and AW_ActorSheetToRecord, as they are"""
    health = (SRC / 'aw_actorhealth.c').read_text(encoding='latin-1')
    return (function(health, 'static void sheet_values(aw_actor_t *a,const aw_fighter_t *f){', '\n}\n') +
            function(health, 'void AW_ActorSheetToRecord(aw_actor_t *a,const aw_fighter_t *f){', '\n}\n'))


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class RecordNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_actorstate import build
        _, raw, _ = build()
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-debug-kill-'))
        (cls.tmp / 'a.awm').write_bytes(raw)
        (cls.tmp / 'sheet_slice.c').write_text(sheet_slice(), encoding='latin-1')
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wno-unused-parameter', '-Wshadow',
                                '-fsanitize=undefined,address', '-fno-sanitize-recover=all', '-I' + str(cls.tmp),
                                '-I' + str(SRC), str(ROOT / 'tests/aga_debug_kill_record_test.c'),
                                str(SRC / 'aw_actorstate.c'), '-lm', '-o', str(cls.tmp / 'kill')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        run = subprocess.run([str(cls.tmp / 'kill'), str(cls.tmp / 'a.awm')], capture_output=True, text=True)
        assert run.returncode == 0, run.stdout + run.stderr
        cls.line = {l.split()[0]: l for l in run.stdout.splitlines()}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_a_calm_actor_killed_is_dead_on_its_record_in_the_same_call(self):
        self.assertEqual(self.line['calm'], 'calm dead 0 count 0 health %s ondeath 0 0 reports 0 lines 0'
                         % self.line['calm'].split()[6])
        self.assertEqual(self.line['kill'], 'kill dead 1 count 1 health 0.00 ondeath 1 0 reports 1 lines 1')

    def test_the_next_store_is_no_second_death(self):
        self.assertEqual(self.line['again'], 'again dead 1 count 1 health 0.00 ondeath 0 0 reports 1 lines 1')

    def test_a_living_sheet_stores_no_death(self):
        self.assertEqual(self.line['alive'], 'alive dead 0 count 1 health 5.00 ondeath 0 0 reports 1 lines 1')


class Wiring(unittest.TestCase):
    def test_the_debug_kill_stores_the_death_at_once(self):
        combat = code('aw_combat.c')
        engage = function(combat, 'int AW_CombatTestEngage(edict_t *t,int dead) {', '\n}\n')
        branch = engage[engage.index('if(dead){s->f.dead=1;s->f.health=0;'):engage.index('return 1;')]
        # in the kill's own frame: the record death and the change list, as a fight's death (never waiting for the
        # fighters' sync, which runs only while a fight is on)
        self.assertIn('actor_died(s);', branch)
        self.assertLess(branch.index('s->f.dead=1;s->f.health=0;'), branch.index('actor_died(s);'))
        for later in ('AW_CombatHostiles', 'AW_CombatPassives', 'actors_from_fights'):
            self.assertNotIn(later, branch)
        died = function(combat, 'static void actor_died(slot_t *s) {', '\n}\n')
        self.assertIn('sheet_store(s,"death");', died)
        self.assertIn('if(aw_combat_actor_died)aw_combat_actor_died(s->e);', died)
        self.assertIn('aw_combat_sheet_store(s->e,&s->f);', function(combat, 'static void sheet_store(slot_t *s,const char *why) {'))

    def test_the_store_makes_the_record_and_kills_it(self):
        self.assertIn('aw_combat_sheet_store=AW_ActorSheetStore;', code('aw_mwhost.c'))
        health = code('aw_actorhealth.c')
        store = function(health, 'int AW_ActorSheetStore(edict_t *e,const aw_fighter_t *sheet){')
        # a calm actor no script has read has no record yet: the store makes it (make 1)
        self.assertIn('!(a=AW_ActorHealthRecord(e,1))', store)
        self.assertIn('AW_ActorSheetToRecord(a,sheet);', store)
        self.assertIn('if(f->dead && !(a->flags&AWL_DEAD))AW_ActorKill(a);',
                      function(health, 'void AW_ActorSheetToRecord(aw_actor_t *a,const aw_fighter_t *f){'))

    def test_both_debug_kills_take_that_branch(self):
        actors = code('aw_actors.c')
        self.assertIn('AW_CombatTestEngage (e, 1)', actors)              # chim actors kill REF (dbg kill REF)
        self.assertIn("AW_CombatTestEngage (e, a[0] == 'k')", actors)    # chim actors kill, the nearest
        self.assertIn('|kill|chim|', (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8'))

    def test_the_macro_waits_for_the_death_line_in_the_kills_frames(self):
        macro = (ROOT / 'tests' / 'macros' / 'mechanics' / 'death-corpses' / 'debug_kill_counts_at_once.awdbg').read_text(
            encoding='utf-8')
        self.assertIn('dbg events on death', macro)
        self.assertIn('dbg kill 128962', macro)
        kill = macro.index('dbg kill 128962')
        # the record's dead count (waitfor dead reads AW_ActorDeadCount) and its death line, two seconds each
        for wait in ('waitfor dead "vodunius nuccius" timeout 2',
                     'waitfor line "Event: Death (id: vodunius nuccius, reference 128962)" timeout 2'):
            self.assertIn(wait, macro)
            self.assertLess(kill, macro.index(wait))
        self.assertIn('dead=AW_ActorDeadCount(row);', code('aw_exec_values.c'))


if __name__ == '__main__':
    unittest.main()
