# SPDX-License-Identifier: GPL-3.0-only
"""A dead body rests on the ground where its death's fall takes it (CORPSE-SINKS-INTO-GROUND-70).

Seen on the v0.0.70-dev7 image: the Dark Brotherhood assassin killed on a slope of the Ascadian Isles lay mostly under
the ground, and a body in the Ulummusa mine partly under its floor. Measured on the v0.0.71-dev1 build's own files: the
death poses are not below their origin (the humanoid death1 lies from -0.8 to +5.4 map units over it), but every death
group's root travels with the fall, 21 to 32 map units for the humanoid deaths and up to 51 for a creature's, and the
engine drew that travel while it kept the origin at the height where the actor fell: on the assassin's slope the ground
22 units back is 7.4 higher, all of a lying body's thickness. The original carries a dead actor by its death's root and
keeps it on the ground (OpenMW: character.cpp setAccumulation, isMovementAnimationControlled; actors.cpp
setActorCollisionMode; physicssystem.cpp inert; movementsolver.cpp the ground test).

Seen again on the v0.0.71-dev2 image: the first rule (28f47fa8c) set the body's height from the actor's standing box
where the walk ended, and the box stands on its uphill corner and on anything higher under its footprint: on the
maintainer's slope the body floated 5 to 7.5 units over the ground under its root. The height now comes from the ground
under the drawn root itself (a point traced down from the box's floor), the box still carrying the walk.

The rules (aw_corpse_rest_rules.c) run natively on tables the builder's own writer makes and in a small world of boxes,
slopes and water (tests/aga_corpse_rest_test.c); the fight's side (aw_combat.c: the rest asked while the death plays,
dbg combat bodyrest) runs in the combat harness (tests/aga_combat_test.c, tests/test_combat.py); the engine's glue is
checked as source contracts."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
# src before tools (TEST-WORKER-SYSPATH-32): tools/mwad.py would otherwise shadow the src/mwad package for the modules
# the discovery imports after this one
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import skeletal_actor as S  # noqa: E402

UBSAN = ['-fsanitize=undefined,address', '-fno-sanitize-recover=all']
FRAMES = 17                     # idle 0..2, death1 3..16
FALL_START = (2.6, -2.6, 73.7)  # the humanoid death1's root at its first and last frame (original units)
FALL_END = (12.9, -87.3, 6.9)
EPS = 0.03125                   # the test world's stop short of a surface (Quake's DIST_EPSILON)
BOX = (7.32, 7.12)


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(name, start):
    text = code(name)
    at = text.index(start)
    depth, i = 0, text.index('{', at)
    for j in range(i, len(text)):
        depth += {'{': 1, '}': -1}.get(text[j], 0)
        if depth == 0:
            return text[at:j + 1]
    raise AssertionError('unbalanced ' + start)


def root_track():
    """The root's positions: standing (0, 1.8, 76) for the idle, then the fall from FALL_START to FALL_END."""
    track = np.zeros((FRAMES, 3))
    track[0:3] = (0.0, 1.8, 76.0)
    for i in range(3, FRAMES):
        u = (i - 3) / (FRAMES - 4)
        track[i] = np.array(FALL_START) * (1 - u) + np.array(FALL_END) * u
    return track


def table(parents, moving):
    """A table of identity rotations whose bone MOVING carries root_track(); the others stand at the origin."""
    rot = np.zeros((FRAMES, len(parents), 4))
    rot[..., 0] = 1
    pos = np.zeros((FRAMES, len(parents), 3))
    pos[:, moving] = root_track()
    q, p, scale = S.quantise_table(rot, pos)
    return S.write_table(parents, {'idle': (0, 2), 'death1': (3, FRAMES - 1)}, q, p, scale)


def rested_on_slope(travel, g):
    """The origin height on a ground rising g per unit toward the travel: the ground under the drawn root, a quarter
    unit over it (and the test world's stop short of a surface)."""
    return g * math.hypot(*travel) + EPS + 0.25


def box_corner_on_slope(travel, g):
    """Where the box's own floor stands on that ground: on its uphill corner, the height 28f47fa8c gave the origin
    (CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.71-dev2: the body floated over the slope)."""
    t = math.hypot(*travel)
    ux, uy = travel[0] / t, travel[1] / t
    return g * (t + BOX[0] * abs(ux) + BOX[1] * abs(uy)) + EPS + 0.25


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CorpseRestNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-corpse-rest-'))
        (cls.tmp / 'human.awsk').write_bytes(table([-1, 0], 0))           # the root is the first bone (bip01)
        (cls.tmp / 'creature.awsk').write_bytes(table([-1, 0, 1], 1))     # under the file's own root node
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', *UBSAN, '-I' + str(SRC),
                                str(ROOT / 'tests' / 'aga_corpse_rest_test.c'), str(SRC / 'aw_corpse_rest_rules.c'),
                                str(SRC / 'aw_skel.c'), '-lm', '-o', str(cls.tmp / 'rest')],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        run = subprocess.run([str(cls.tmp / 'rest'), str(cls.tmp / 'human.awsk'), str(cls.tmp / 'creature.awsk')],
                             capture_output=True, text=True)
        assert run.returncode == 0, run.stdout + run.stderr
        cls.out = run.stdout.splitlines()
        cls.walks = {}
        cls.knocks = {}
        for line in cls.out:
            w = line.split()
            if w[0] == 'walk':
                cls.walks[w[1]] = (int(w[3]), np.array([float(v) for v in w[5:8]]), float(w[9]), int(w[11]))
            elif w[0] == 'knock':
                # ACTOR-KNOCKOUT-DRAWN-AWAY-71: kind, the lying origin, where it stands up
                cls.knocks[w[1]] = (int(w[3]), np.array([float(v) for v in w[5:8]]),
                                    np.array([float(v) for v in w[9:12]]))
        cls.line = {line.split()[0]: line for line in cls.out}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def numbers(self, key):
        return [float(v) for v in self.line[key].split()[1:] if re.match(r'^-?\d', v)]

    def test_the_root_is_the_first_bone_that_moves(self):
        self.assertEqual(self.line['root'], 'root human 0 creature 1')

    def test_the_root_is_drawn_where_the_table_puts_it(self):
        for who in ('human', 'creature'):
            idle_x, idle_y, end_x, end_y, mid_x, mid_y = self.numbers(who)
            np.testing.assert_allclose((idle_x, idle_y), (0, 1.8), atol=0.01)
            np.testing.assert_allclose((end_x, end_y), FALL_END[:2], atol=0.01)
            np.testing.assert_allclose((mid_x, mid_y), (np.array(FALL_START[:2]) + FALL_END[:2]) / 2, atol=0.01)

    def test_the_travel_turns_with_the_yaw(self):
        np.testing.assert_allclose(self.numbers('turn'), (3, -22, 22, 3), atol=1e-4)

    def test_on_flat_ground_the_body_stays_where_it_fell(self):
        kind, out, walked, _ = self.walks['flat']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out, (0, 0, EPS + 0.25), atol=0.01)
        self.assertAlmostEqual(walked, math.hypot(*np.array(FALL_END[:2]) * 0.25), places=2)

    def test_uphill_the_body_rests_on_the_ground_where_it_lies(self):
        # the maintainer's slope (cell -2 -6): the ground under the drawn root 7.4 over where the assassin fell
        travel = self.numbers('travel')
        np.testing.assert_allclose(travel, np.array(FALL_END[:2]) * 0.25, atol=0.01)
        g = 7.4 / 22.0
        before = g * math.hypot(*travel)          # the earlier method: the origin stays at 0
        self.assertGreater(before, 6.0)           # the drawn root that far under the ground, more than the body is thick
        kind, out, _, sweeps = self.walks['uphill']
        self.assertEqual(kind, 1)
        self.assertAlmostEqual(out[2], rested_on_slope(travel, g), places=2)
        self.assertGreater(out[2] - before, 0)    # the root over the ground under it now
        np.testing.assert_allclose(out[:2], (0, 0), atol=0.01)
        # 3 strides of 3 sweeps, the first lift out of the slope one more, the point under the root one more
        self.assertLessEqual(sweeps, 3 * 3 + 2)

    def test_on_a_slope_the_root_lies_on_the_ground_not_the_box_corner(self):
        # CORPSE-SINKS-INTO-GROUND-70 seen again in v0.0.71-dev2: 28f47fa8c set the origin from the box's floor, which
        # stands on its uphill corner, 2.7 units over the ground under the root on this slope (10.43, not 7.70); the
        # lying body's lowest point (about 1.1 under the origin) floated over the slope. Now the ground under the root.
        travel = self.numbers('travel')
        g = 7.4 / 22.0
        for name, sign in (('uphill', 1), ('downhill', -1)):
            out = self.walks[name][1]
            ground_under_root = sign * g * math.hypot(*travel)
            self.assertGreaterEqual(out[2] - ground_under_root, 0.25)
            self.assertLess(out[2] - ground_under_root, 0.5, name)
        self.assertGreater(box_corner_on_slope(travel, g) - rested_on_slope(travel, g), 2.5)

    def test_the_maintainers_slope_as_the_engine_measured_it(self):
        # the v0.0.71-dev2 session (cell -2 -6): the ground under the drawn root 8.12 over where the assassin fell; the
        # box's floor stood 7.28 over that ground (something under its uphill corner: here a stone), so 28f47fa8c set
        # the origin 7.53 over it, the engine's own number. Now 0.28: the root on the ground under it.
        ground = self.numbers('stone-ground')[0]
        kind, out, _, _ = self.walks['stone']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out[:2], (0, 0), atol=0.01)
        self.assertAlmostEqual(out[2] - ground, EPS + 0.25, places=2)

    def test_a_gap_narrower_than_the_box_keeps_the_box_height(self):
        # the ground under the root 20 below, deeper than a box on walkable ground stands over its middle: the body
        # bridges the gap
        kind, out, _, _ = self.walks['gap']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out, (0, 0, EPS + 0.25), atol=0.01)

    def test_downhill_the_body_lies_lower(self):
        travel = self.numbers('travel')
        kind, out, _, _ = self.walks['downhill']
        self.assertEqual(kind, 1)
        g = 7.4 / 22.0
        self.assertAlmostEqual(out[2], -g * math.hypot(*travel) + EPS + 0.25, places=2)

    def test_a_wall_stops_the_body_and_the_origin_moves_back(self):
        travel = self.numbers('travel')
        kind, out, walked, _ = self.walks['wall']
        self.assertEqual(kind, 2)
        # the box's back face meets the wall's face (y -10) at y -2.88: the drawn root there, the origin moved forward
        root = out[:2] + travel
        self.assertAlmostEqual(root[1], -10 + BOX[1], delta=0.05)
        self.assertGreater(out[1], 15)
        self.assertAlmostEqual(out[2], EPS + 0.25, places=2)
        self.assertLess(walked, 3.5)

    def test_off_a_ledge_the_body_falls_to_the_ground_below(self):
        kind, out, _, _ = self.walks['ledge']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out, (0, 0, -20 + EPS + 0.25), atol=0.01)

    def test_water_ends_the_walk_and_a_body_in_water_stays(self):
        travel = self.numbers('travel')
        kind, out, _, _ = self.walks['water-edge']
        self.assertEqual(kind, 2)
        self.assertGreater((out[:2] + travel)[1], -12)       # the drawn root stays on the shore
        kind, out, _, sweeps = self.walks['in-water']
        self.assertEqual((kind, sweeps), (5, 0))
        np.testing.assert_allclose(out, (0, -30, 0))

    def test_a_body_in_the_ground_is_taken_out_of_it(self):
        # an actor stood on a slope by its middle has the box's uphill edge in the slope: the walk lifts it whole
        kind, out, _, _ = self.walks['embedded']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out, (0, 0, EPS + 0.25), atol=0.01)

    def test_inside_solid_no_travel_and_no_ground_leave_the_origin(self):
        self.assertEqual(self.walks['stuck'][0], 3)
        np.testing.assert_allclose(self.walks['stuck'][1], (0, 0, 0))
        self.assertEqual(self.walks['still'][0], 0)
        self.assertEqual(self.walks['still'][3], 0)
        np.testing.assert_allclose(self.walks['still'][1], (0, 0, 0))
        self.assertEqual(self.walks['void'][0], 4)
        np.testing.assert_allclose(self.walks['void'][1], (0, 0, 0))

    def test_a_creature_rests_the_same_way(self):
        travel = self.numbers('creature-travel')
        np.testing.assert_allclose(travel, (-FALL_END[1] * 0.25, FALL_END[0] * 0.25), atol=0.01)   # turned by 90
        kind, out, _, _ = self.walks['creature-uphill']
        self.assertEqual(kind, 1)
        self.assertAlmostEqual(out[2], rested_on_slope(travel, 7.4 / 22.0), places=2)
        self.assertEqual(self.out[-1], 'rest ok')

    # ACTOR-KNOCKOUT-DRAWN-AWAY-71: a knocked-down or knocked-out actor (the humanoid knockout's end, 18.2 map units from
    # where the group starts) lies as a body does and stands up where its drawn root lies. Before, the engine kept its
    # origin where it was knocked and stood it up there: the drawn body jumped back by the whole travel. The walk's
    # standing place (AW_CorpseRestWalkTo) is new: the test fails to build on the code before.
    KNOCK_TRAVEL = (-9.78, 15.38)

    def test_a_knocked_actor_gets_up_where_its_body_lies(self):
        kind, out, place = self.knocks['flat']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out, (0, 0, EPS + 0.25), atol=0.01)            # lying: drawn from where it was knocked
        np.testing.assert_allclose(place, (*self.KNOCK_TRAVEL, EPS + 0.25), atol=0.01)
        self.assertGreater(math.hypot(*place[:2]), 18)                           # the jump the code before made

    def test_on_a_slope_a_knocked_actor_lies_on_the_ground_and_stands_on_its_box(self):
        g = 7.4 / 22.0
        kind, out, place = self.knocks['uphill']
        self.assertEqual(kind, 1)
        np.testing.assert_allclose(out[:2], (0, 0), atol=0.01)
        self.assertAlmostEqual(out[2], rested_on_slope(self.KNOCK_TRAVEL, g), places=2)   # the root on the ground there
        np.testing.assert_allclose(place[:2], self.KNOCK_TRAVEL, atol=0.01)
        # standing, its box rests on its uphill corner, as every standing actor's does
        self.assertAlmostEqual(place[2], box_corner_on_slope(self.KNOCK_TRAVEL, g), places=2)

    def test_a_wall_stops_a_knocked_actor_and_it_gets_up_there(self):
        kind, out, place = self.knocks['wall']
        self.assertEqual(kind, 2)
        # the box's front face meets the wall (y 10) at y 2.88: it stands there, its drawn root kept there while it lay
        self.assertAlmostEqual(place[1], 10 - BOX[1], delta=0.05)
        np.testing.assert_allclose(place[:2] - out[:2], self.KNOCK_TRAVEL, atol=0.01)
        self.assertLess(out[1], -12)

    def test_no_travel_or_water_leaves_a_knocked_actor_where_it_was(self):
        for name, kind in (('still', 0), ('water', 5)):
            k, out, place = self.knocks[name]
            self.assertEqual(k, kind, name)
            np.testing.assert_allclose(out, (0, 0, 0))
            np.testing.assert_allclose(place, (0, 0, 0))


class CorpseRestWiringTests(unittest.TestCase):
    def test_every_death_starts_the_rest_from_where_the_actor_fell(self):
        state = body('aw_combat.c', 'static void set_state(')
        self.assertIn('if(state==S_DEAD && s->e){VectorCopy(s->e->v.origin,s->rest_base);s->rest=1;', state)
        self.assertIn('else s->rest=0;', state)
        physics = body('aw_combat.c', 'void AW_CombatPhysics(void) {')
        self.assertLess(physics.index('animate(s);'), physics.index('if(s->state==S_DEAD)body_rest(s);'))
        rest = body('aw_combat.c', 'static void body_rest(slot_t *s) {')
        self.assertIn('!aw_combat_body_rest || !body_rest_on || s->rest!=1 || s->rolled', rest)
        self.assertIn('if(frame==s->rest_frame && !ended)return;', rest)
        self.assertIn('aw_combat_body_rest(s->e,s->rest_base,s->base[G_DEATH],out)', rest)
        # the earlier method stays selectable, on by default
        self.assertIn('static int body_rest_on=1;', code('aw_combat.c'))
        self.assertIn('!Q_strcasecmp(a,"bodyrest")', body('aw_combat.c', 'static void command(void) {'))

    def test_the_engine_rest_walks_the_drawn_root_through_the_world(self):
        glue = code('aw_corpse_rest.c')
        self.assertIn('MOVE_NOMONSTERS', body('aw_corpse_rest.c', 'static int sweep('))
        root = body('aw_corpse_rest.c', 'static int death_root(')
        # the pick's death first, else the fight's own frame on the model's table; never a model read from disk
        self.assertIn('Cache_Check(&m->cache)', root)
        self.assertLess(root.index('AW_AnimKitDeathPose(e, &picked, &f0, &f)'), root.index('picked = h->aw_skel_table;'))
        self.assertIn('model[k] = at[k] * md->scale[k] / block.pose_step[k] * s;', root)
        self.assertIn('h->frames[f].bboxmin.v', root)                     # a baked model by its frame's box
        self.assertIn('turn(e, model, travel);', body('aw_corpse_rest.c', 'static int body_rest('))
        # the engine's own sine and cosine: the C library's cos reaches instructions the 68040 does not have
        self.assertIn('AW_CorpseRestTurn(Q_CosRad(yaw), Q_SinRad(yaw), model, travel);',
                      body('aw_corpse_rest.c', 'static void turn('))
        rules = code('aw_corpse_rest_rules.c')
        self.assertIsNone(re.search(r'\b(cos|sin|tan|atan2|fmod|pow)\s*\(', rules))
        init = body('aw_corpse_rest.c', 'void AW_CorpseRestInit(void)')
        self.assertIn('aw_combat_body_rest = body_rest;', init)
        self.assertIn('aw_corpse_rest_report = report;', init)
        self.assertIn('AW_AnimKitInit();AW_CorpseRestInit();', code('aw_debug.c'))
        self.assertIn('if(aw_corpse_rest_report)aw_corpse_rest_report(best);', code('aw_corpse.c'))
        self.assertNotIn('Mod_Extradata', glue)

    def test_the_pick_keeps_the_death_it_showed(self):
        drive = body('aw_animkit.c', 'static void drive(')
        self.assertIn('if(s.event==AW_PE_DEATH){p->death_first=p->from;p->death_frame=out;}else p->death_first=-1;',
                      drive)
        pose = body('aw_animkit.c', 'int AW_AnimKitDeathPose(edict_t *e,const void **table,int *first,int *frame) {')
        self.assertIn('p->death_first<0', pose)

    def test_the_files_are_built_and_shipped(self):
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_corpse.c aw_corpse_rest_rules.c aw_corpse_rest.c', make)
        files = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('engine/aga/src/aw_corpse_rest.c', 'engine/aga/src/aw_corpse_rest.h',
                     'engine/aga/src/aw_corpse_rest_rules.c', 'tests/aga_corpse_rest_test.c',
                     'tests/test_corpse_rest.py'):
            self.assertIn(name, files)

    def test_the_switch_is_listed(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('bodyrest', [r for r in rows.splitlines() if r.startswith('PLAYTESTING|combat|')][0])
        self.assertIn('bodyrest', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))


class KnockRestWiringTests(unittest.TestCase):
    """ACTOR-KNOCKOUT-DRAWN-AWAY-71: the knocked actor's rest in the engine (the fight's side runs in the combat harness,
    tests/aga_combat_test.c; the walk natively above)."""

    def test_a_knock_starts_its_rest_where_the_actor_stood_and_a_death_while_down_too(self):
        state = body('aw_combat.c', 'static void set_state(')
        self.assertIn('int was_knock=s->state==S_KNOCK && s->knock_rest;', state)
        self.assertIn('if(state==S_DEAD && s->e && was_knock)VectorCopy(s->knock_base,s->rest_base);', state)
        self.assertIn('VectorCopy(s->e->v.origin,s->knock_base);s->knock_rest=1;', state)
        # the body's own rest line stays as it was (CORPSE-SINKS-INTO-GROUND-70), before the knock's
        self.assertLess(state.index('VectorCopy(s->e->v.origin,s->rest_base);'),
                        state.index('VectorCopy(s->knock_base,s->rest_base);'))

    def test_the_rest_follows_the_knock_and_the_get_up_stands_where_it_lies(self):
        physics = body('aw_combat.c', 'void AW_CombatPhysics(void) {')
        self.assertLess(physics.index('animate(s);'), physics.index('if(s->state==S_KNOCK)knock_rest(s,0);'))
        think = body('aw_combat.c', 'static void think(')
        self.assertLess(think.index('knock_stand(s);'), think.index('s->f.knocked=0;set_state(s,S_CHASE,G_IDLE);'))
        release = body('aw_combat.c', 'static void release(slot_t *s) {')
        self.assertIn('VectorCopy(s->knock_stand,alive->v.origin);', release)
        self.assertLess(release.index('knock_stand'), release.index('memset(s,0,sizeof(*s));'))
        self.assertIn('static int knock_rest_on=1;', code('aw_combat.c'))
        self.assertIn('!Q_strcasecmp(a,"knockrest")', body('aw_combat.c', 'static void command(void) {'))

    def test_the_engine_walks_the_drawn_knock_root(self):
        pose = body('aw_corpse_rest.c', 'static int knock_pose(')
        self.assertIn('Cache_Check(&m->cache)', pose)
        self.assertLess(pose.index('AW_AnimKitKnockPose(e, &picked, f0, f)'), pose.index('picked = h->aw_skel_table;'))
        root = body('aw_corpse_rest.c', 'static int knock_root(')
        # from where the group starts, not from the table's origin
        self.assertIn('model[k] = (at[k] - at0[k]) * md->scale[k] / block.pose_step[k] * s;', root)
        self.assertIn('h->frames[f0].bboxmin.v', root)
        rest = body('aw_corpse_rest.c', 'static int knock_rest(')
        self.assertIn('if (!force && key == *frame_seen)', rest)
        self.assertLess(rest.index('return -2;'), rest.index('knock_root(e, h, t, f0, f, model)'))
        self.assertIn('AW_CorpseRestWalkTo(&w, base, mins, maxs, travel, out, NULL, stand)', rest)
        # alive and solid: its walk meets the other actors (a knockout falls toward its attacker), a body's does not
        self.assertIn('w.sweep = sweep_actors;', rest)
        self.assertIn('MOVE_NORMAL', body('aw_corpse_rest.c', 'static int sweep_actors('))
        self.assertIn('aw_combat_knock_rest = knock_rest;', body('aw_corpse_rest.c', 'void AW_CorpseRestInit(void)'))

    def test_the_pick_keeps_the_knock_it_showed(self):
        drive = body('aw_animkit.c', 'static void drive(')
        self.assertIn('if(s.event==AW_PE_KNOCKOUT || s.event==AW_PE_KNOCKDOWN){p->knock_first=p->from;'
                      'p->knock_frame=out;}else p->knock_first=-1;', drive)
        pose = body('aw_animkit.c', 'int AW_AnimKitKnockPose(edict_t *e,const void **table,int *first,int *frame) {')
        self.assertIn('p->knock_first<0', pose)

    def test_the_switch_is_listed(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('knockrest', [r for r in rows.splitlines() if r.startswith('PLAYTESTING|combat|')][0])
        self.assertIn('knockrest', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('knockrest', (ROOT / 'docs' / 'COMBAT.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
