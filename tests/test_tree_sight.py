# SPDX-License-Identifier: GPL-3.0-only
"""The plant's aim beside a sprite tree (TREES-DEPTH-56, HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47): the source contracts
of the eye's sight. aw_scene.c's three harvest wrappers set aw_sight (aw_scenery.c) for their one call and put the old
value back; every harvest call of aw_scene.c goes through them; while it is set, AW_SceneryClip asks chim_room.c's sight
clip, which skips only a placement whose model has no faces and a flora name (the builder's own rule,
tools/chim/frame_map.py flora_wall_model) and otherwise clips as ChimChunks_Clip and ChimRoom_Clip do; world.c, walking
and shots never see it. The behaviour is played in host C: tests/aga_chim_world_test.c 'sight' and 'roomsight'
(test_chim_engine_native.py) and the wrappers in tests/aga_scene_test.c (test_aga_native_source.py)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
if str(ROOT / 'tools') not in sys.path:
    sys.path.insert(0, str(ROOT / 'tools'))


def code(name):
    """The C file without its comments."""
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, start):
    at = text.index(start)
    depth, i = 0, text.index('{', at)
    for j in range(i, len(text)):
        depth += {'{': 1, '}': -1}.get(text[j], 0)
        if depth == 0:
            return text[at:j + 1]
    raise AssertionError('unbalanced ' + start)


HARVEST_CALLS = ('AW_HarvestAimDistance()', 'AW_HarvestHint()', 'AW_HarvestUse()')
WRAPPERS = ('sight_plant_aim()', 'sight_plant_hint()', 'sight_plant_use()')


class TreeSightSourceTests(unittest.TestCase):
    def test_every_harvest_call_of_the_scene_goes_through_a_wrapper(self):
        scene = code('aw_scene.c')
        for call in HARVEST_CALLS:
            # once: inside its wrapper
            self.assertEqual(scene.count(call), 1, call)
        self.assertEqual(scene.count('sight_plant_aim()'), 3)   # AW_ActivateActor, focus_kind, AW_SceneUse
        self.assertEqual(scene.count('sight_plant_hint()'), 2)  # AW_SceneTargetName, AW_SceneDraw
        self.assertEqual(scene.count('sight_plant_use()'), 2)   # AW_SceneUse, both orders
        # nothing else in the engine asks the plant's aim (aw_harvest_runtime.c's own crosshair cue aside)
        for path in sorted(SRC.rglob('*.c')):
            if path.name in ('aw_scene.c', 'aw_harvest_runtime.c'):
                continue
            text = re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8', errors='replace'), flags=re.S)
            for call in HARVEST_CALLS:
                self.assertNotIn(call, text, '%s calls %s without the sight' % (path.name, call))

    def test_each_wrapper_sets_the_sight_for_its_call_and_puts_the_old_value_back(self):
        scene = code('aw_scene.c')
        for start, call in (('static float sight_plant_aim(void)', 'd=AW_HarvestAimDistance();'),
                            ('static const char *sight_plant_hint(void)', 's=AW_HarvestHint();'),
                            ('static int sight_plant_use(void)', 'done=AW_HarvestUse();')):
            fn = body(scene, start)
            self.assertIn('int was=aw_sight', fn)
            self.assertIn('aw_sight=1;' + call + 'aw_sight=was;', fn)
            self.assertNotIn('return', fn[:fn.index('aw_sight=was;')])     # no way out with it set
        use = body(scene, 'static int sight_plant_use(void)')
        # the theft's witnesses (aw_crime.c through aw_harvest_theft) look with it clear; the hook is put back
        self.assertIn('if(theft)aw_harvest_theft=sight_theft;', use)
        self.assertIn('aw_harvest_theft=theft;return done;', use)
        theft = body(scene, 'static void sight_theft(')
        self.assertIn('aw_sight=0;if(sight_theft_next)sight_theft_next(owner,id,amount);aw_sight=was;', theft)

    def test_only_the_wrappers_write_the_sight_and_only_the_scenery_clip_reads_it(self):
        writes = {}
        for path in sorted(SRC.rglob('*.c')):
            text = re.sub(r'/\*.*?\*/', '', path.read_text(encoding='utf-8', errors='replace'), flags=re.S)
            if re.search(r'\baw_sight\s*=[^=]', text):
                writes[path.name] = len(re.findall(r'\baw_sight\s*=[^=]', text))
            if 'aw_sight' in text:
                self.assertIn(path.name, ('aw_scene.c', 'aw_scenery.c'), path.name)
        self.assertEqual(list(writes), ['aw_scene.c'])
        self.assertNotIn('aw_sight', code('world.c'))       # walking, shots, every other trace: unchanged
        scenery = code('aw_scenery.c')
        self.assertIn('\nint aw_sight;', scenery)
        clip = body(scenery, 'void AW_SceneryClip(')
        self.assertIn('if(aw_sight && aw_chim_sight_clip)aw_chim_sight_clip(start,mins,maxs,end,best);\n'
                      '        else aw_chim_clip(start,mins,maxs,end,best);', clip)
        # the legacy towns' scenery catalogue clips as always
        self.assertEqual(clip.count('aw_sight'), 1)

    def test_the_sight_clip_skips_only_flora_collision_and_clips_the_rest_as_the_plain_clip(self):
        room = code('chim/chim_room.c')
        passes = body(room, 'static int SightPasses (const chim_place_t *p)')
        self.assertIn('if (!p->ent.model || p->ent.model->nummodelsurfaces > 0)\n\t\treturn 0;', passes)
        self.assertIn('ChimRoom_SightFlora (name)', passes)
        self.assertIn('void (*aw_chim_sight_clip)(vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, trace_t *best) = '
                      'SightClip;', room)
        sight = body(room, 'static void SightClip (')
        frame = body(code('chim/chim_chunks.c'), 'void ChimChunks_Clip (vec3_t start')
        plain = body(room, 'void ChimRoom_Clip (vec3_t start')
        for part in ('if (e->state != CHIM_STATE_ACTIVE)', 'if (low[k] > c->maxs[k] || high[k] < c->mins[k])',
                     'if (!p->linked)', 'if (low[k] > p->maxs[k] || high[k] < p->mins[k])', 'if (best->allsolid)'):
            self.assertIn(part, frame)
            self.assertIn(part, sight)
        self.assertIn('ChimChunks_ClipPlace (p, room.rot + 9*i, start, mins, maxs, end, best);', plain)
        self.assertIn('ChimChunks_ClipPlace (p, room.rot + 9*i, start, mins, maxs, end, best);', sight)
        self.assertIn('ChimChunks_ClipPlace (p, c->rot ? c->rot + 9*j : NULL, start, mins, maxs, end, best);', sight)
        self.assertIn('if (low[k] > room.maxs[k] || high[k] < room.mins[k])', plain)
        self.assertIn('if (low[k] > room.maxs[k] || high[k] < room.mins[k])', sight)
        # the verdicts by model id go with the map (a model id names another model in another store)
        self.assertIn('SightForget ();', body(room, 'void ChimRoom_End (void)'))

    def test_the_engine_flora_rule_is_the_builders(self):
        # chim_room.c ChimRoom_SightFlora: under f/, a name starting "flora", or the sprite recipe's mark; the names the
        # host C test (aga_chim_world_test.c sight_names) asks, against tools/chim/frame_map.py flora_wall_model
        from chim.frame_map import flora_wall_model
        flora = ['f/flora_tree_ac_01@s1#collision_only', 'x/flora_ashtree_04@s2#2', 'F\\Flora_Tree_03@s0.5',
                 'f/flora_tree_ai_05@s1.48']
        other = ['i/in_v_arena_01@s1@tile5,0', 'i/in_akulacave00@s1@tile8,7#3', 'c/c_ring_common05@s1',
                 'x/ex_common_wall_01@s1', 'm0']
        for name in flora:
            self.assertFalse(flora_wall_model(name), name)
        for name in other:
            self.assertTrue(flora_wall_model(name), name)
        fixture = (ROOT / 'tests' / 'aga_chim_world_test.c').read_text(encoding='utf-8')
        names = body(fixture, 'static void sight_names(void)')
        for name in flora:
            self.assertIn('assert(ChimRoom_SightFlora("%s"))' % name.replace('\\', '\\\\'), names)
        for name in other:
            self.assertIn('!ChimRoom_SightFlora("%s")' % name, names)


if __name__ == '__main__':
    unittest.main()
