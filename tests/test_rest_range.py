# SPDX-License-Identifier: GPL-3.0-only
"""A rest or a wait is refused for enemies by the original's rule, through one check (REST-REFUSED-AT-ANY-DISTANCE-76,
REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75, WAIT-DURING-COMBAT-36).

Before: the rest window (T, the wait window, dbg rest, dbg wait) and a bed refused while any actor fought the player at
any distance (aw_wait.c asked AW_CombatHostiles()>0 beside AW_PlayerInCombat()), a pure water creature's fight
included, and the console named no fighter.

The original's rule (OpenMW 0.51, read): apps/openmw/mwworld/worldimp.cpp canRest 2281-2310 (Rest_EnemiesAreNearby at
2303-2304) for T and the wait window (apps/openmw/mwgui/waitdialog.cpp setPtr 88-108: sNotifyMessage2), and
apps/openmw/mwmechanics/mechanicsmanagerimp.cpp sleepInBed 927-939 for a bed (after the werewolf's refusal), both ask
apps/openmw/mwworld/player.cpp enemiesNearby 234-236, which is apps/openmw/mwmechanics/actors.cpp getEnemiesNearby
2297-2318: the actors within the actors processing range (getObjectsInRange 2125-2134, the whole 3D distance, the range
counted; 7168 original units, files/settings-default.cfg, components/settings/categories/game.hpp 30-31), not dead and
not a pure water creature (2309, before the combat test), that fight the player (aisequence.cpp isInCombat; a fleeing
fighter keeps its combat package, aicombat.cpp 201-204 and 345-354) or would attack him (combat.cpp isAggressive
623-647, the Fight term of getFightTerm 556-565 at 100 or more; a follower never by that). The game's settings:
iFightDistanceBase 20, fFightDistanceMultiplier 0.005 and fFightDispMult 0.2 (Morrowind.esm), iWerewolfFightMod 100
(Tribunal.esm, Bloodmoon.esm). The engine's distances are a quarter of the original's (aw_combat.c SCALE,
aw_move.h AW_MOVE_UNIT_SCALE): the range is 1792 of the engine's units.

The change: one check, aw_wait.c AW_RestEnemiesNear, asked by every rest and wait (AW_RestOpen for T, the wait window,
dbg rest, dbg wait and a bed; the earlier wait-only window and its Enter; dbg levelup rest), reads the player's fighters
(aw_combat.c AW_CombatPlayerFighter) and the actors near who would attack him (aw_ambient.c AW_AmbientEnemiesNearby)
with the one rule (aw_rest_rules.c AW_RestEnemyNear), and the console names the nearest.

The behaviour runs natively (tests/aga_rest_range_test.c around the combat fixture's synthetic server, with the real
rest window). AMIWIND_RUNTIME_SOURCE selects another engine tree: against the engine before the change the fixture
fails at its checks R2, R5, R6, R7, N1, N2, F3, W2, A4, A5 and A6 (11 of its 23)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def compile_and_run(test):
    with tempfile.TemporaryDirectory(prefix='amiwind-restrange-') as tmp:
        tmp = Path(tmp)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'check'
        sources = [SRC / n for n in ('aw_combat.c', 'aw_combat_rules.c', 'aw_move_rules.c', 'aw_npcpath.c', 'mathlib.c',
                                     'aw_anim.c', 'aw_cast_rules.c', 'aw_effects.c', 'aw_format.c', 'aw_wait.c',
                                     'aw_rest_rules.c', 'aw_debuguse.c')]
        cmd = [COMPILER, '-fsanitize=undefined', '-fno-sanitize-recover=all', '-DAW_ANIM_HOST_TEST', '-std=gnu89',
               '-ffunction-sections', '-fdata-sections', '-include', str(ROOT / 'tests/aga_test_files.h'),
               '-Wl,--gc-sections', '-I' + str(tmp), '-I' + str(SRC), '-I' + str(ROOT / 'tests'),
               str(ROOT / 'tests/aga_rest_range_test.c'), *[str(p) for p in sources],
               str(ROOT / 'tests/aga_hook_stubs.c'), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        test.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        return subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=120)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class RestRangeNativeTests(unittest.TestCase):
    def test_a_rest_is_refused_by_the_originals_rule(self):
        run = compile_and_run(self)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for line in ('PASS  R2 the console names the fighter, its reference and its distance',
                     'PASS  R4 one 7160 units away still refuses T and a bed',
                     'PASS  R5 one 7180 units away does not refuse T; its fight goes on (its slot)',
                     'PASS  R6 nor a bed',
                     'PASS  R7 one 12,000 units away (a dbg tp) refuses neither',
                     'PASS  N1 two fighters, 800 and about 2800 units away: the nearer is named',
                     'PASS  F2 fleeing 1000 units away: T is refused',
                     'PASS  F3 fleeing 7180 units away: T opens',
                     'PASS  W2 it does not stop T or a bed (getEnemiesNearby skips a pure water creature)',
                     'PASS  A1 2000 units away (Fight term 100): T is refused, and the console names it',
                     'PASS  A3 2001 units away (Fight term 99): T and a bed open',
                     'PASS  A6 a fighter within the range is named before an actor who would attack',
                     'PASS  D1 control: a fighter killed 800 units away does not refuse T'):
            self.assertIn(line, run.stdout)
        self.assertIn('VERDICT: 23 passed, 0 failed', run.stdout)


class RestRangeContractTests(unittest.TestCase):
    def test_every_rest_and_wait_asks_the_one_check(self):
        """WAIT-DURING-COMBAT-36's prevention: a rule the original applies in several places is one check every place
        asks. The callers, and nothing else in the rest and the wait about enemies."""
        calls = {}
        for path in sorted(SRC.glob('*.c')):
            n = code(path.name).count('AW_RestEnemiesNear(')
            if n:
                calls[path.name] = n
        # aw_wait.c: its prototype and definition, AW_RestOpen, wait_open and the wait-only window's Enter;
        # aw_levelup.c: its declaration and dbg levelup rest; aw_fight.c: its declaration and dbg autorest's wait for
        # the enemies near to go before it asks the rest again (PLAYTHROUGH-HEALTH-CHECK-REST-77), the same check
        self.assertEqual(calls, {'aw_wait.c': 5, 'aw_levelup.c': 2, 'aw_fight.c': 2})
        wait = code('aw_wait.c')
        self.assertIn('AW_RestEnemiesNear(p,enemy,sizeof(enemy))>0,bed_reference!=0);',
                      function(wait, 'int AW_RestOpen(unsigned long bed_reference)'))
        self.assertIn('if(AW_RestEnemiesNear(svs.clients?svs.clients[0].edict:NULL,NULL,0)>0){enemies_notice();return;}',
                      function(wait, 'static void wait_open(void) {'))
        self.assertIn('if(!allowed() || daynight_hold || AW_RestEnemiesNear(svs.clients[0].edict,NULL,0)>0){close_modal();'
                      'return 1;}', wait)
        for name in ('AW_PlayerInCombat', 'AW_CombatHostiles'):
            self.assertNotIn(name, wait)
        rest = code('aw_levelup.c')
        rest = rest[rest.index('if(!Q_strcasecmp((char *)w,"rest")){'):]
        rest = rest[:rest.index('if(!Q_strcasecmp((char *)w,"bed")){')]
        self.assertIn('if(AW_RestEnemiesNear(svs.clients?svs.clients[0].edict:NULL,NULL,0)>0){', rest)
        self.assertNotIn('AW_PlayerInCombat', rest)

    def test_the_check_reads_the_fighters_and_the_actors_near_with_the_one_rule(self):
        wait = code('aw_wait.c')
        check = function(wait, 'int AW_RestEnemiesNear(edict_t *p,char *first,int size)\n{')
        self.assertIn('(name=AW_CombatPlayerFighter(i,&distance,&water,&reference))!=NULL', check)
        self.assertIn('a.distance=distance;a.fighting=1;a.pure_water=(unsigned char)(water!=0);', check)
        self.assertIn('if(!AW_RestEnemyNear(&a))continue;', check)
        self.assertIn('"%s (reference %lu, fighting you at %.0f units)"', check)
        self.assertIn('return n+AW_AmbientEnemiesNearby(p,n?NULL:first,size);', check)
        combat = code('aw_combat.c')
        fighter = function(combat, 'const char *AW_CombatPlayerFighter(int n,float *distance,int *pure_water,'
                                   'unsigned long *reference) {')
        # the same fighters as AW_CombatHostiles counts (alive, the player's, able to fight), at any distance: the
        # rule (aw_rest_rules.c) takes the range
        self.assertIn('if(!s->e || s->e->free || s->f.dead || s->target_num || s->passive)continue;', fighter)
        self.assertIn('*distance=(float)sqrt(dx*dx+dy*dy+dz*dz)/SCALE;', fighter)        # original units, 3D
        self.assertIn('*pure_water=PURE(move_kinds(s),MOVES_SWIM);', fighter)          # isPureWaterCreature
        self.assertIn('#define SCALE .25f', combat)
        rules = code('aw_rest_rules.c')
        near = function(rules, 'int AW_RestEnemyNear(const aw_rest_actor_t *a)')
        self.assertIn('if(!a || a->dead || a->pure_water || !(a->distance<=AW_REST_ENEMY_RANGE))return 0;', near)
        self.assertIn('if(a->fighting)return 1;', near)
        self.assertIn('#define AW_REST_ENEMY_RANGE 7168.0f', (SRC / 'aw_rest.h').read_text(encoding='utf-8'))
        # declared by the callers: aw_combat.h and aw_rest.h are read by the CHIM world stage's keys
        for header in ('aw_combat.h', 'aw_rest.h', 'aw_ambient.h'):
            text = (SRC / header).read_text(encoding='utf-8')
            self.assertNotIn('AW_CombatPlayerFighter', text)
            self.assertNotIn('AW_RestEnemiesNear', text)

    def test_the_rest_page_says_the_rule(self):
        page = (ROOT / 'docs/RESTING.md').read_text(encoding='utf-8')
        self.assertIn('7,168 units', page)
        self.assertIn('fighting you at', page)
        self.assertIn('pure water creature', page)


if __name__ == '__main__':
    unittest.main()
