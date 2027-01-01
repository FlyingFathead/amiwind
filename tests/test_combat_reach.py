# SPDX-License-Identifier: GPL-3.0-only
"""A hostile actor on open walkable ground chases the player and attacks (CREATURE-HOSTILE-FLEES-67).

Seen in play (v0.0.75-dev13, Solstheim, cell -22,18, Hirstaang Forest; the places off the HUD in frame-local units):
two grey wolves at -1366 3691 208 and -1228 4101 228 printed "cannot reach you and flees" at gaps of 1186 and 868 while
the player stood at -522 4576 236 on open, nearly flat forest ground, and never moved.

The cause: a CHIM world holds the collision of the chunks around the player only (the active radius: the view distance
plus the world's hysteresis, 396 units at the default view distance). A fighter farther out stands where nothing
collides: each of its steps finds no ground and fails, the path finder gives up, and the chase took that as "cannot
reach you". OpenMW keeps every actor it moves on loaded collision (the cell grid around the player, and the actors
processing range of 7168 original units: apps/openmw/mwmechanics/actors.cpp 1574-1576, files/settings-default.cfg 276),
and a path it cannot build there is what makes it flee (apps/openmw/mwmechanics/aicombat.cpp 307-354); where it has no
navigation mesh at all it walks straight at its target and leaves the obstacles to its physics
(apps/openmw/mwmechanics/pathfinding.cpp 186-189, 410-416).

The change: beyond the collision a walking fighter goes straight at its target (aw_combat.c offground_move), its height
the far terrain layer's surface where the frame has one, else toward the target's feet at the walk's steepest slope and
within the chunk's own ground range (the frame's chunk directory); it does not step onto water (the layer's surface at
the water level, or a chunk that is all water) or up a rise steeper than the walk takes. Where it steps onto the held
ground it is set on the floor there, and the path finder judges the rest on the real collision, so a target on a roof,
across deep water or up a cliff still ends in the flight. Refused steps count as the path finder's stalls do: after as
many it gives up and flees.

On a bridge (FIGHTER-DROPS-OFF-BRIDGE-FAR-78, v0.0.78): Snowy Granius on the Dwemer bridge before Arkngthand saw the
player from 620 units, and his first step set his feet from 623 to 391, the valley floor: the step took the terrain's
height whatever he stood on. Now a fighter whose feet are over the terrain by more than a stair stays level, or goes
down toward the target's feet at the walk's slope, never up and never under the terrain, over water too. Against the
engine before that change the checks D1 to D4 fail (over land and over water, with and without a terrain layer).

The behaviour runs natively (tests/aga_combat_reach_test.c around the combat fixture's synthetic server, with the real
terrain heights of the chunks between the wolves and the player). AMIWIND_RUNTIME_SOURCE selects another engine tree:
against the engine before the change the fixture fails at its checks A1 to A5 and B1 (6 of 21): both wolves say
"cannot reach you and flees" within the first second and never move; its roof, water, cliff, flyer and swimmer checks
pass there as on the change."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'
COMPILER = os.environ.get('CC') or shutil.which('cc') or shutil.which('gcc')


def function(text, head):
    """The C definition starting at HEAD, to its closing brace at column 0."""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 3]


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def compile_and_run(test):
    with tempfile.TemporaryDirectory(prefix='amiwind-combatreach-') as tmp:
        tmp = Path(tmp)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'check'
        sources = [SRC / n for n in ('aw_combat.c', 'aw_combat_rules.c', 'aw_move_rules.c', 'aw_npcpath.c', 'mathlib.c',
                                     'aw_anim.c', 'aw_cast_rules.c', 'aw_effects.c', 'aw_format.c', 'aw_debuguse.c')]
        cmd = [COMPILER, '-fsanitize=undefined', '-fno-sanitize-recover=all', '-DAW_ANIM_HOST_TEST', '-std=gnu89',
               '-ffunction-sections', '-fdata-sections', '-include', str(ROOT / 'tests/aga_test_files.h'),
               '-Wl,--gc-sections', '-I' + str(tmp), '-I' + str(SRC), '-I' + str(ROOT / 'tests'),
               str(ROOT / 'tests/aga_combat_reach_test.c'), *[str(p) for p in sources],
               str(ROOT / 'tests/aga_hook_stubs.c'), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        test.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        return subprocess.run([str(exe)], cwd=tmp, capture_output=True, text=True, timeout=300)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class CombatReachNativeTests(unittest.TestCase):
    def test_a_hostile_beyond_the_collision_chases_and_the_unreachable_still_flee(self):
        run = compile_and_run(self)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        for line in ('PASS  T4 at the default view distance the collision does not hold the ground under either wolf',
                     'PASS  A1 off the held ground the chase traces nothing (no step, sweep or cell probe of the path '
                     'finder)',
                     'PASS  A2 neither prints "cannot reach you and flees" (41 s)',
                     'PASS  A3 both come to you over the open ground',
                     'PASS  A4 and attack you',
                     'PASS  B2 beyond the collision their feet keep to the layer\'s surface',
                     'PASS  R2 one from beyond the collision comes to the roof, cannot reach you either and flees; it is '
                     'never on the roof',
                     'PASS  W2 without a layer: it does not walk into the water (its chunk is all water), cannot reach '
                     'you and flees',
                     'PASS  C1 it cannot climb to you and flees',
                     'PASS  W4 on a steep bank it stands on the ground: it does not cross the water, cannot reach you and flees',
                     'PASS  D1a a bridge over land, level: he waits on it while you are far',
                     'PASS  D1b and when you come near he comes to you over it and attacks',
                     'PASS  D2a a bridge over land, level, no layer: he waits on it while you are far',
                     'PASS  D2b and when you come near he comes to you over it and attacks',
                     'PASS  D3a a bridge over water, level: he waits on it while you are far',
                     'PASS  D3b and when you come near he comes to you over it and attacks',
                     'PASS  D4a a bridge over water, level, no layer: he waits on it while you are far',
                     'PASS  D4b and when you come near he comes to you over it and attacks',
                     'PASS  D5a a bridge over land, going down to you: he waits on it while you are far',
                     'PASS  D5b and when you come near he comes to you over it and attacks',
                     'PASS  D6a a bridge over land, going down to you, no layer: he waits on it while you are far',
                     'PASS  D6b and when you come near he comes to you over it and attacks',
                     'PASS  D7a a bridge over water, going down to you: he waits on it while you are far',
                     'PASS  D7b and when you come near he comes to you over it and attacks',
                     'PASS  D8a a bridge over water, going down to you, no layer: he waits on it while you are far',
                     'PASS  D8b and when you come near he comes to you over it and attacks',
                     'PASS  D9a a bridge over land, going up to you: he waits on it while you are far',
                     'PASS  D9b and when you come near he comes to you over it and attacks',
                     'PASS  D10a a bridge over land, going up to you, no layer: he waits on it while you are far',
                     'PASS  D10b and when you come near he comes to you over it and attacks',
                     'PASS  D11a a bridge over water, going up to you: he waits on it while you are far',
                     'PASS  D11b and when you come near he comes to you over it and attacks',
                     'PASS  D12a a bridge over water, going up to you, no layer: he waits on it while you are far',
                     'PASS  D12b and when you come near he comes to you over it and attacks',
                     'PASS  D13 a bridge that is broken before him: he stays on it, over no gap and no water',
                     'PASS  D14 a flight from a bridge out there does not take him off its end',
                     'PASS  D15 his feet 16 in the deck: he is set on it',
                     'PASS  D16 his feet 17 in it: no floor for the landing, his next step takes him up on it',
                     'PASS  D17 his feet 24 in it: no floor, he stays as he was and the landing is asked for again',
                     'PASS  D18 and the landing that finds one is taken',
                     'PASS  F1 control: it flies to you from beyond the collision and attacks, never flees',
                     'PASS  S1 control: it swims to you from beyond the collision and attacks, never flees'):
            self.assertIn(line, run.stdout)
        self.assertIn('VERDICT: 52 passed, 0 failed', run.stdout)


class CombatReachContractTests(unittest.TestCase):
    def test_the_chase_asks_the_collision_before_the_path_finder(self):
        combat = code('aw_combat.c')
        think = function(combat, 'static void think(slot_t *s,edict_t *p,float dt) {')
        # a walker beyond the collision moves by offground_move, never by the path finder there
        at = think.index('if(aw_chim_ground && !aw_chim_ground(s->e->v.origin)){')
        self.assertLess(at, think.index('if(AW_PathThink(&s->path,&io,self,goal,step,&heading)){'))
        self.assertIn('offground_move(s,p->v.origin[0],p->v.origin[1],p->v.origin[2]+p->v.mins[2],(float)step)', think)
        self.assertIn('if((lost || s->path.mode==AW_PATH_LOST) && !way_goal(s,p,dz,1,goal)){', think)
        # the flyers and swimmers keep their own straight chase before it
        self.assertLess(think.index('if(AW_AmbientFlags(s->e)&(AW_AMBIENT_FLYER|AW_AMBIENT_SWIMMER)){'), at)
        move = function(combat, 'static int offground_move(slot_t *s,float tx,float ty,float tfeet,float step) {')
        self.assertNotIn('SV_Move', move)           # no trace beyond the collision: nothing collides there
        self.assertIn('aw_chim_floor(at,&lowest,&surface)', move)
        self.assertIn('aw_chim_ground_span(at,&zmin,&zmax)', move)
        # on something built it waits, before any step is worked out; the wait is no stall
        self.assertLess(move.index('if(offground_over(e)){offground_waits++;return -1;}'), move.index('climb='))
        self.assertIn('if(moved)s->off_stalls=0;', think)
        self.assertIn('moved=moved>0;', think)
        self.assertIn('AW_ActorGroundSettle(e,up,down)', function(combat, 'static int offground_land(slot_t *s,int over) {'))
        self.assertIn('#define OFFGROUND_STALLS (AW_PATH_STALL*(AW_PATH_PINGS+2))', combat)

    def test_the_hooks_are_set_by_the_chim_world_and_answer_in_a_fixture(self):
        world = code('chim/chim_world.c')
        self.assertIn('aw_chim_ground_span = GroundSpan;', world)
        self.assertIn('int (*aw_chim_ground_span)(const float *origin, float *zmin, float *zmax);', code('aw_walk.c'))
        self.assertIn('WEAK int (*aw_chim_ground_span)(const float *origin,float *zmin,float *zmax);',
                      (ROOT / 'tests/aga_hook_stubs.c').read_text(encoding='utf-8'))

    def test_the_combat_page_says_it(self):
        page = (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8')
        self.assertIn('Chases beyond the collision', page)


if __name__ == '__main__':
    unittest.main()
