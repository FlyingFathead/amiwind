# SPDX-License-Identifier: GPL-3.0-only
"""NPC companion test (dbg companion): the budgeted navigation core, the
engine glue with a synthetic server, and the source contracts that keep it
cheap, unsaved and wired in."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def text(name):
    return (SRC / name).read_text(encoding='utf-8')


def code(name):
    """Source without comments."""
    return re.sub(r'/\*.*?\*/', '', text(name), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CompanionNativeTests(unittest.TestCase):
    def test_ping_flood_budget_speed_and_state_size(self):
        native.NativeSourceTests().compile_run('aga_npcpath_test.c', [SRC / 'aw_npcpath.c'], cflags=UBSAN)

    def test_commands_pick_mode_follow_release_and_saves(self):
        native.NativeSourceTests().compile_run(
            'aga_companion_test.c', [SRC / n for n in ('aw_companion.c', 'aw_npcpath.c', 'mathlib.c', 'aw_anim.c')],
            defines=['AW_ANIM_HOST_TEST'], cflags=UBSAN)

    def test_a_follower_keeps_up_on_the_escort_walk(self):
        # FOLLOWER-FALLS-BEHIND-ON-WALK-74: the escort's last leg in the Lower Waistworks (two runs' player points,
        # the room's standing room on both levels and the resident where the runs met it,
        # tests/aga_follow_walk_test.c): at the door the follower is on the player's level and well within the door's
        # reach of followers (before: held in the corridor's mouth, or down the stairs on the level below), and a
        # follower held for good says so, with its place, again and again
        native.NativeSourceTests().compile_run(
            'aga_follow_walk_test.c', [SRC / n for n in ('aw_companion.c', 'aw_npcpath.c', 'mathlib.c', 'aw_anim.c')],
            defines=['AW_ANIM_HOST_TEST'], cflags=UBSAN)


class CompanionSourceContractTests(unittest.TestCase):
    def test_the_follow_measures_feet_to_feet_and_runs_as_openmw(self):
        # FOLLOWER-FALLS-BEHIND-ON-WALK-74: OpenMW's positions are at the feet (aifollow.cpp 120-122); the player's origin
        # is its box's middle, so the follow's gap takes the two boxes' bottoms; the follow's run flag is OpenMW
        # AiFollow's (aifollow.cpp 217-228: run beyond 450 original units, walk under 325, kept between), at our speeds
        ambient = code('aw_ambient.c')
        follow = ambient[ambient.index('static void follow_think(slot_t *s,float dt) {'):]
        follow = follow[:follow.index('\n}\n')]
        self.assertIn('VectorSubtract(t->v.origin,e->v.origin,d);d[2]+=t->v.mins[2]-e->v.mins[2];dist2=DotProduct(d,d);',
                      follow)
        rules = 'r.distance=(int)fd;r.kind=AW_ACTOR_FOLLOWER;r.mimic=AW_FOLLOW_SPEED_AIFOLLOW;r.place=0;r.name="Follower";'
        self.assertIn(rules, follow)
        # the walk fixture mirrors follow_think's rules and its measure
        fixture = (ROOT / 'tests' / 'aga_follow_walk_test.c').read_text(encoding='utf-8')
        self.assertEqual(fixture.count(rules), 2)
        self.assertIn('dz=a->v.origin[2]+a->v.mins[2]-b->v.origin[2]-b->v.mins[2];', fixture)
        self.assertNotIn('dist3(', fixture)
        companion = code('aw_companion.c')
        think = companion[companion.index('int AW_FollowThink(aw_follow_t *f,'):]
        self.assertIn('if(r->mimic==AW_FOLLOW_SPEED_AIFOLLOW){', think)
        self.assertIn('f->run=(unsigned char)AW_PathFollowRun(f->run,dx,dy,dz);', think)
        self.assertIn('speed=AW_PathSpeedRun(f->run,gap,near);', think)
        header = text('aw_npcpath.h')
        self.assertIn('#define AW_PATH_FOLLOW_RUN 450', header)
        self.assertIn('#define AW_PATH_FOLLOW_WALK 325', header)
        self.assertIn('#define AW_FOLLOW_SPEED_AIFOLLOW 2', text('aw_follow.h'))

    def test_the_walk_fixture_judges_by_the_doors_reach(self):
        # the walk's check is the door's reach of followers (aw_ambient.h; OpenMW's 800 of the original's)
        self.assertRegex(text('aw_ambient.h'), r'#define AW_FOLLOWER_RANGE\s+200\.0f')
        self.assertIn('#define AW_FOLLOWER_RANGE_TEST 200.0f',
                      (ROOT / 'tests' / 'aga_follow_walk_test.c').read_text(encoding='utf-8'))

    def test_the_follow_walks_the_way_and_evades_as_openmw(self):
        # FOLLOWER-FALLS-BEHIND-ON-WALK-74: OpenMW's follow walks straight at the followed actor only while the way is
        # clear, else a path to it (aipackage.cpp pathTo: shortcutPath, buildLimitedPath); ours walks the followed
        # actor's trail then, keeping to that level, and runs obstacle.cpp's check and evade (its 7 directions, kept
        # in turn as obstacle.cpp intends); keep trying keeps the search's count of failed detours (the flood fill
        # comes), and every stuck or evade line carries the place
        companion = code('aw_companion.c')
        think = companion[companion.index('int AW_FollowThink(aw_follow_t *f,'):]
        self.assertLess(think.index('trail_note(f,goal);'), think.index('stuck_response(f,e,p,far_now,gap,r)'))
        self.assertLess(think.index('straight=way_to(f,e,self,goal,sub);'), think.index('obstacle(f,e,r,self,sub,'))
        self.assertLess(think.index('obstacle(f,e,r,self,sub,'), think.index('AW_PathThink(&f->path,&io,self,sub,'))
        self.assertIn('leaves_level(was[2]+e->v.mins[2],e->v.origin[2]+e->v.mins[2],sub[2])', think)
        self.assertIn('static const signed char evade_turn[7]={-4,-8,-12,16,12,8,4};', companion)
        for value in ('#define OB_STUCK 1.5f', '#define OB_EVADE 1.0f', '#define OB_SAME_SPOT 2'):
            self.assertIn(value, companion)
        response = companion[companion.index('static int stuck_response('):companion.index('static int way_to(')]
        keep = response[response.index('default:'):]
        self.assertIn('AW_PathResume(&f->path,', keep)
        self.assertNotIn('AW_PathReset(', keep)
        self.assertIn('f->evade_dir=6;', companion[companion.index('void AW_FollowStart('):])
        self.assertIn('void AW_PathResume(aw_path_t *s, int x, int y);', text('aw_npcpath.h'))
        for line in ('"%s stuck (%s): %s, %s; at %ld %ld %ld, %d away, its search %s\\n"',
                     '"%s evades (no nearer for a second and a half, evade %d): %s; at %ld %ld %ld, %d away, its search "'):
            self.assertIn(line, companion)

    def test_no_allocation_and_integer_navigation(self):
        for name in ('aw_npcpath.c', 'aw_companion.c'):
            with self.subTest(name=name):
                self.assertIsNone(re.search(r'\b(malloc|calloc|realloc|Hunk_\w+|Z_Malloc|Cache_Alloc)\s*\(', code(name)))
        self.assertIsNone(re.search(r'\b(float|double)\b', code('aw_npcpath.c') + code('aw_npcpath.h')))
        self.assertIsNone(re.search(r'\b(sqrt|sin|cos|atan2|Q_atan2)\s*\(', code('aw_companion.c')))
        header = code('aw_npcpath.h')
        self.assertIn('#define AW_PATH_TRACES 2', header)

    def test_spawned_companion_is_not_a_resident_and_not_saved(self):
        companion = code('aw_companion.c')
        self.assertIn('companion_class[]="aw_companion"', companion)
        self.assertNotIn('"aw_npc";', companion)
        host = code('host_cmd.c')
        self.assertIn('AW_CompanionSkipSave (EDICT_NUM(i))', host)
        self.assertLess(host.index('AW_CompanionSaveSwap (1)'), host.index('AW_CompanionSkipSave (EDICT_NUM(i))'))
        self.assertIn('AW_CompanionSaveSwap (0)', host)
        self.assertIn('aw_companion_home(e,a->position,a->angles)', code('aw_save.c'))

    def test_think_runs_from_server_physics_and_hooks_are_wired(self):
        physics = code('sv_phys.c')
        loop = physics.index('SV_Physics: bad movetype')
        self.assertGreater(physics.index('AW_CompanionPhysics ()'), loop)
        self.assertIn('aw_companion_crosshair (x, y)', code('view.c'))
        self.assertIn('if (crosshair.value)', code('view.c'))
        self.assertIn('bits = aw_companion_buttons (bits)', code('cl_input.c'))
        self.assertIn('if(aw_companion_scene)aw_companion_scene(p);', code('aw_scene.c'))
        self.assertIn('AW_CompanionInit();', code('aw_debug.c'))
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_npcpath.c aw_companion.c', makefile)

    def test_the_floods_cells_hold_a_water_walker_on_the_surface(self):
        # ACTOR-WATER-WALKING-NOT-APPLIED-75 (slice 1b): the follow's flood (aw_companion.c standing, also its
        # placement) and the fight's (aw_combat.c cell) count the water's surface as a floor for an actor with Water
        # Walking where it lies over the ground, as its step does (aw_walk.c AW_WalkWaterCell, tested natively in
        # tests/aga_waterwalk_test.c); the fixtures without aw_walk.c get tests/aga_hook_stubs.c's "none"
        for name, head in (('aw_companion.c', 'static int standing(edict_t *e,float x,float y,float z,int *floor_z,'
                                              'float *exact) {'),
                           ('aw_combat.c', 'static int cell(void *context,int x,int y,int z,int *floor_z) {')):
            with self.subTest(name=name):
                text = code(name)
                body = text[text.index(head):]
                body = body[:body.index('\n}\n')]
                self.assertIn('AW_WalkWaterCell(e,', body)
                self.assertIn('(!ground || water>tr.endpos[2])', body)
                self.assertLess(body.index('AW_WalkWaterCell(e,'), body.index('if(!ground)return 0;'))
        self.assertIn('WEAK int AW_WalkWaterCell(edict_t *e,float x,float y,float z,float span,float *floor_z)',
                      (ROOT / 'tests' / 'aga_hook_stubs.c').read_text(encoding='utf-8'))

    def test_actor_steps_leave_the_chim_ring_to_the_player(self):
        # CHIM-ACTOR-RING-33: an actor stepping first in a frame centred the ring on itself.
        walk = code('aw_walk.c')
        body = walk[walk.index('qboolean AW_ActorStep'):]
        self.assertLess(body.index('aw_chim_player=NULL;'), body.index('AW_WalkPlayer(p);'))
        self.assertLess(body.index('AW_WalkPlayer(p);'), body.index('aw_chim_player=ring;'))

    def test_catalogue_routes_and_docs(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        routes = {line.split('|')[1]: line.split('|')[2] for line in catalogue.splitlines()
                  if line.count('|') == 3 and not line.startswith('#')}
        self.assertEqual(routes['companion'], 'aw_companion')
        self.assertEqual(routes['companiontest'], 'aw_companiontest')
        self.assertEqual(routes['pickcompanion'], 'aw_pickcompanion')
        self.assertEqual(routes['choosecompanion'], 'aw_pickcompanion')
        companion = code('aw_companion.c')
        for handler in ('aw_companion', 'aw_companiontest', 'aw_pickcompanion'):
            self.assertIn('Cmd_AddCommand("%s",' % handler, companion)
        docs = (ROOT / 'docs' / 'DEBUG_OVERLAYS.md').read_text(encoding='utf-8')
        section = docs[docs.index('## NPC companion test'):]
        for words in ('dbg companion pick', 'dbg companion choose', 'dbg companion test', 'dbg companion off',
                      'dbg companion distance', 'dbg companion mimic speed', 'dbg companiontest on/off',
                      'dbg pickcompanion', 'dbg choosecompanion', '48..512', 'default 96'):
            self.assertIn(words, section)


if __name__ == '__main__':
    unittest.main()
