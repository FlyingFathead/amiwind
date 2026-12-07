"""The Heart of Lorkhan drawn and animated as the original (HEART-OF-LORKHAN-LOOK-62): its table's rate keeps the death1
spin's turn direction and speed (creature_tables RATES, the bake refuses an aliased spin), its Root Bone's visibility
rides a scale track, a scripted group that does not loop holds its last frame, and its 'sound: ID' keys play."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(Path(__file__).resolve().parent)]
import creature_tables as C  # noqa: E402
import skeletal_actor as S  # noqa: E402
from mwscript import objectsound as O  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
HEART = 'Meshes\\r\\xheart_akulakhan.nif'


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


class SpinRig:
    """A rig whose one bone 'heart' turns about z at SPEED degrees a second (creature_pose.CreatureRig's fields the
    turn check reads: model, nodes, sources' channels, local)."""

    def __init__(self, model, speed):
        self.model, self.speed = model, speed
        self.nodes = [('heart', -1, np.eye(4), 1.0, 'heart')]
        self.sources = [{'channels': {'heart': {'rotation': True}}}]

    def local(self, index, source, time):
        a = np.radians(self.speed * time)
        m = np.eye(4)
        m[:2, :2] = [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]
        return m


def report_at(rate, seconds=1.0):
    return {'bone_names': ['heart'], 'times': list(np.arange(0.0, seconds + 1e-9, 1.0 / rate))}


class TableRate(unittest.TestCase):
    def test_the_heart_is_sampled_at_24_and_every_other_model_at_the_table_rate(self):
        self.assertEqual(C.table_rate(SimpleNamespace(model=HEART)), 24.0)
        self.assertEqual(C.table_rate(SimpleNamespace(model='meshes/r/cliffracer.nif')), S.TABLE_RATE)
        self.assertIn('meshes/r/xheart_akulakhan.nif', C.VIS_MODELS)
        self.assertLess(C.TURN_STEP_LIMIT, 180.0)

    def test_an_aliased_spin_is_refused(self):
        # 2,700 degrees a second, the death1 spin's order: at 8 frames a second a step turns 337.5 degrees and the
        # two frames show 22.5 the other way; the bake stops
        rig = SpinRig(HEART, 2700.0)
        with self.assertRaisesRegex(ValueError, 'aliases a turn'):
            C._check_turns(rig, report_at(8.0), {})

    def test_a_spin_the_rate_keeps_passes_with_its_steps_reported(self):
        rig = SpinRig(HEART, 2700.0)
        report = report_at(24.0)
        C._check_turns(rig, report, {})
        step, at = report['turn_steps']['heart']
        self.assertAlmostEqual(step, 112.5, delta=0.2)
        self.assertGreater(at, 0.0)

    def test_steps_of_hidden_frames_are_left_out(self):
        # a scale track at 0 (the Root Bone hidden): those frames draw nothing, their steps are not judged
        rig = SpinRig(HEART, 2700.0)
        report = report_at(8.0)
        C._check_turns(rig, report, {0: [1.0] + [0.0] * (len(report['times']) - 1)})
        self.assertNotIn('heart', report['turn_steps'])

    def test_other_models_are_not_judged(self):
        report = report_at(8.0)
        C._check_turns(SpinRig('meshes/r/cliffracer.nif', 2700.0), report, {})
        self.assertNotIn('turn_steps', report)

    def test_the_table_and_its_own_form_take_the_rate_and_the_tracks(self):
        text = (ROOT / 'tools/creature_tables.py').read_text(encoding='utf-8')
        self.assertEqual(text.count('rate=table_rate(rig)'), 2)
        self.assertEqual(text.count('        _check_turns(rig, report, tracks)\n'), 2)       # the two calls, not the def


class FlatRig:
    """A rig kit() reads: its model path and its plan (no own speeds or hit fractions)."""
    model = HEART

    def plan(self, groups):
        return None, []


def spin_table(idle, death, rate=24.0):
    """A one-bone table with an IDLE-frame idle loop and a DEATH-frame death1 (hold) after it, at RATE, and its times
    (the Heart of Lorkhan at 24 frames a second: idle 102, death 103)."""
    frames = idle + 1 + death
    q = np.zeros((frames, 1, 4), int)
    q[..., 0] = 32767
    p = np.zeros((frames, 1, 3), int)
    # a text key is its phase, its group the index (as build_table writes them; tests/test_creature_tables.py)
    keys = [('start', 0, 0), ('stop', 0, idle), ('start', 1, idle + 1), ('stop', 1, frames - 1)]
    data = S.write_table([-1], {'idle': (0, idle), 'death1': (idle + 1, frames - 1)}, q, p, 1.0, rate=rate, keys=keys)
    return data, [i / rate for i in range(frames)], frames


class LayoutGroupLimit(unittest.TestCase):
    """HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72: at 24 frames a second the Heart's idle is 102 table frames and its death
    103, over the 64 a layout group took; a creature table's group may now run to the engine's own limit, 255 (an
    unsigned char count), in the engine, the creature kit and the payload's frame check of a skeletal actor. An alias
    model's group and an NPC table's group keep 64 (actor_frames.of_model, npc_anim.table_groups: their stages keep
    their build keys). The real Heart is baked from the game data by the build's early check creature-table-rates in
    the first minutes of every build (the gate has no game data); here the same kit and frame check run on a table of
    the Heart's shape."""

    def test_the_builders_limits_are_the_engines(self):
        import re
        import actor_frames
        header = code('aw_anim.h')
        limit = int(re.search(r'#define\s+AW_ANIM_GROUP_FRAMES\s+(\d+)', header).group(1))
        self.assertEqual(limit, 255)
        self.assertIn('unsigned char count, present;', header)        # the count's range is the limit
        self.assertIn('v[1]>AW_ANIM_GROUP_FRAMES)return 0;', code('aw_anim.c'))
        self.assertEqual(C.LAYOUT_MAX, limit)
        self.assertIn('table_group_frames = %d\n' % limit, (ROOT / 'tools/actor_frames.py').read_text(encoding='utf-8'))
        self.assertEqual(actor_frames.MAX_GROUP_FRAMES, 64)

    def test_the_crossed_mask_never_shifts_past_its_32_bits(self):
        self.assertIn('if(before<32)*crossed|=1UL<<before;', code('aw_anim.c'))

    def test_a_table_of_the_hearts_shape_gets_its_layout(self):
        from unittest import mock
        import actor_frames
        data, times, frames = spin_table(102, 103)
        groups = {g['name']: g for g in C.kit(FlatRig(), data, times)}
        self.assertEqual((groups['idle']['base'], groups['idle']['count']), (0, 102))
        self.assertEqual((groups['death']['base'], groups['death']['count']), (103, 103))
        self.assertAlmostEqual(groups['death']['step'], 1 / 24.0, places=6)
        # the payload's frame check of the image (actor_frames.audit_payload) takes the layout beside a skeletal model
        with tempfile.TemporaryDirectory() as tmp:
            progs = Path(tmp) / 'progs'
            progs.mkdir()
            (Path(tmp) / 'maps').mkdir()
            (progs / 'heart.mdl').write_bytes(b'')
            (progs / 'heart.anm').write_text(C.layout(list(groups.values())) + '\n', encoding='ascii')
            with mock.patch.object(actor_frames, 'skeletal_frames', lambda raw: frames), \
                    mock.patch.object(actor_frames, 'numframes', lambda raw: 1):
                self.assertEqual(actor_frames.audit_payload(tmp)['layouts'], 1)

    def test_a_group_past_the_limit_is_refused(self):
        data, times, _ = spin_table(256, 8)
        with self.assertRaisesRegex(ValueError, 'group idle is 256 table frames, the layout takes at most 255'):
            C.kit(FlatRig(), data, times)
        data, times, _ = spin_table(8, 255)
        self.assertEqual({g['name']: g['count'] for g in C.kit(FlatRig(), data, times)}['death'], 255)


class RatesEarlyCheck(unittest.TestCase):
    """The early check creature-table-rates (tools/build_preflight.py EARLY_CHECKS, phase 'inputs') bakes every model of
    RATES through the room residents' unit, census path, from the selected game files, before the first stage."""

    RECORD = {'heart_akulakhan': {'mesh': 'r\\heart_akulakhan.nif', 'biped': False}}

    def run_check(self, result, masters=('Morrowind.esm',), recs=None):
        import build_preflight
        from unittest import mock
        calls, lines = [], []

        def unit(task):
            calls.append(task)
            return result(task)
        with tempfile.TemporaryDirectory() as tmp:
            for name in masters:
                (Path(tmp) / name).write_bytes(b'TES3')
            with mock.patch.object(C, 'records', lambda m: self.RECORD if recs is None else recs), \
                    mock.patch.object(C, 'unit', unit):
                context = build_preflight.EarlyContext('inputs', SimpleNamespace(data_files=Path(tmp), workspace=None),
                                                       masters=list(masters), log=lines.append)
                problems = C.rates_early(context)
            return problems, calls, lines, tmp

    def test_registered_with_the_inputs_before_any_stage(self):
        import build_preflight
        self.assertIn(('creature-table-rates', 'inputs', 'creature_tables:rates_early'), build_preflight.EARLY_CHECKS)
        self.assertIn('meshes/r/xheart_akulakhan.nif', C.rates_keys('r\\Heart_Akulakhan.nif'))

    def test_a_model_that_bakes_passes_with_its_numbers_logged(self):
        problems, calls, lines, tmp = self.run_check(
            lambda task: (task[0], {'report': {'frames': 618, 'table_bytes': 29680}, 'layout': 'idle:0:102:0.0417'}, None))
        self.assertEqual(problems, [])
        self.assertEqual(calls, [('r\\heart_akulakhan.nif', tmp, None, False, True)])     # census: no model bake
        self.assertIn('at 24 frames a second: 618 table frames, 29680 bytes', lines[-1])

    def test_a_rate_that_cannot_bake_stops_the_build(self):
        error = 'ValueError: meshes/r/xheart_akulakhan.nif: group idle is 102 table frames, the layout takes at most 64'
        problems, _, _, _ = self.run_check(lambda task: (task[0], None, error))
        self.assertEqual(len(problems), 1)
        self.assertIn('r\\heart_akulakhan.nif (meshes/r/xheart_akulakhan.nif, 24 frames a second): ' + error, problems[0])

    def test_a_stale_entry_is_a_problem_only_with_every_master(self):
        every = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
        problems, calls, _, _ = self.run_check(lambda task: None, masters=every, recs={})
        self.assertEqual((len(problems), calls), (1, []))
        self.assertIn('stale RATES entry', problems[0])
        problems, _, lines, _ = self.run_check(lambda task: None, recs={})
        self.assertEqual(problems, [])
        self.assertIn('is not in the selected masters', lines[0])

    def test_without_game_data_nothing_is_baked_and_the_build_goes_on(self):
        # as the phase's other checks (table-readers, hot-oil-layers): a build or a plan check without game data
        # (build.py --check in the builder's tests) is not stopped here; it bakes no creature at all
        import build_preflight
        lines = []
        context = build_preflight.EarlyContext('inputs', SimpleNamespace(data_files=None, workspace=None),
                                               masters=['Morrowind.esm'], log=lines.append)
        self.assertEqual(C.rates_early(context), [])
        self.assertIn('no game data folder, the models of RATES (meshes/r/xheart_akulakhan.nif) are not baked',
                      lines[0])
        # a folder without Morrowind.esm: the preflight's game data check (build_preflight.data_problems) stops it
        with tempfile.TemporaryDirectory() as tmp:
            context = build_preflight.EarlyContext('inputs', SimpleNamespace(data_files=Path(tmp), workspace=None),
                                                   masters=['Morrowind.esm'], log=lines.append)
            self.assertEqual(C.rates_early(context), [])
            self.assertIn('no Morrowind.esm in', lines[-1])
            self.assertIn('has no Morrowind.esm', build_preflight.data_problems(tmp)[0])


class KeySounds(unittest.TestCase):
    def test_the_hearts_sound_keys_are_interned(self):
        rows = []

        def sound(ident, where):
            rows.append({'id': ident, 'resolved': ident != 'heartdead'})
            return len(rows) - 1
        program = SimpleNamespace(sound=sound, sounds=SimpleNamespace(rows=rows))
        report = O.actor_key_sounds(program)
        self.assertEqual(O.ACTOR_KEY_SOUNDS, ('hearthit1', 'hearthit2', 'hearthit3', 'hearthit4', 'heartdead'))
        self.assertEqual(report, {'sounds': ['hearthit1', 'hearthit2', 'hearthit3', 'hearthit4'],
                                  'not_mapped': ['heartdead']})
        self.assertIn("'actor_key_sounds': key_sound_report", (ROOT / 'tools/prepare_mwscript.py').read_text(
            encoding='utf-8'))

    def test_the_engine_plays_a_groups_sound_keys_once_and_holds_a_group_that_does_not_loop(self):
        kit = code('aw_animkit.c')
        self.assertIn('over_sounds(p,e,t,out);', kit)
        self.assertIn('else if(!p->over_hold)p->over_from=-1;', kit)
        self.assertIn('p->over_hold=(unsigned char)AW_AnimKitScriptHolds(gg.name,AW_SkelKeyFrame(t,g,"loop start")>=0);',
                      kit)
        self.assertIn('if(j)AW_MwscriptKeySound(e,id);', kit)
        host = code('aw_mwhost.c')
        self.assertIn('int AW_MwscriptKeySound(edict_t *e,const char *id){', host)
        self.assertIn('S_StartSound(NUM_FOR_EDICT(e),CHAN_SCRIPT,s,e->v.origin,gain,attenuation);', host)
        self.assertIn('int AW_AnimKitScriptHolds(const char *group,int has_loop_start);', code('aw_animkit.h'))

    def test_the_changed_engine_files_compile(self):
        # aw_mwhost.c whole, with the engine's headers (aw_animkit.c's own static sync() meets the host's unistd.h
        # here, so its syntax is left to the pregate's step for the changed engine files)
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as tmp:
            native.tree_project_version().generate_native(ROOT / 'VERSION', Path(tmp))
            for name in ('aw_mwhost.c',):
                r = subprocess.run(['cc', '-fsyntax-only', '-std=gnu89', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                    '-I' + tmp, '-I' + str(SRC), str(SRC / name)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, '%s:\n%s' % (name, r.stderr[-3000:]))


if __name__ == '__main__':
    unittest.main()
