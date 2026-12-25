"""The body reducer of the seam locks (tools/npc_seams.py simplify_body): a reduction made once in a process is handed
out again for the same inputs, as a copy, byte for byte what the reducer gives (RESIDENT-BAKE-VIVEC-COST-59)."""
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import numpy as np  # noqa: E402

import mold_shell  # noqa: E402
import npc_seams  # noqa: E402
from static_lod import LOCKED_MAX_TURN  # noqa: E402


def sphere(rings=8, sides=12, radius=1.0):
    """A closed UV sphere (synthetic): points and faces."""
    points = [(0.0, 0.0, radius)]
    for r in range(1, rings):
        t = np.pi * r / rings
        for s in range(sides):
            a = 2 * np.pi * s / sides
            points.append((radius * np.sin(t) * np.cos(a), radius * np.sin(t) * np.sin(a) * 0.8, radius * np.cos(t)))
    points.append((0.0, 0.0, -radius))
    bottom = len(points) - 1
    faces = []
    for s in range(sides):
        faces.append((0, 1 + s, 1 + (s + 1) % sides))
    for r in range(rings - 2):
        for s in range(sides):
            a, b = 1 + r * sides + s, 1 + r * sides + (s + 1) % sides
            c, d = a + sides, b + sides
            faces += [(a, c, b), (b, c, d)]
    last = 1 + (rings - 2) * sides
    for s in range(sides):
        faces.append((last + s, bottom, last + (s + 1) % sides))
    return np.array(points, float), np.array(faces, np.int32)


class Counted:
    """mold_shell._clean counted: the reducer calls it for every mesh it hands back, so a reduction that was made
    shows as a call (the reducer and its plane quadric stay the module's own)."""

    def __init__(self):
        self.calls = 0
        self.original = mold_shell._clean

    def __call__(self, *args, **kwargs):
        self.calls += 1
        return self.original(*args, **kwargs)


class SimplifyBodyTests(unittest.TestCase):
    def setUp(self):
        getattr(npc_seams, '_REDUCED', {}).clear()
        self.points, self.faces = sphere()
        self.locked = {1, 5, 9, 40}
        self.counted = Counted()
        patcher = mock.patch.object(mold_shell, '_clean', self.counted)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(getattr(npc_seams, '_REDUCED', {}).clear)

    def direct(self, points, faces, quota, locked):
        """What the reducer itself gives for these inputs (the values simplify_body hands back)."""
        v, f = mold_shell.quadric_simplify(points, faces, [quota], max_turn=LOCKED_MAX_TURN, locked=locked,
                                           anchored=True, boundary_weight=npc_seams.BOUNDARY_WEIGHT)[quota]
        return np.asarray(v, float), np.asarray(f, np.int32)

    def assertSameMesh(self, got, want):
        for g, w in zip(got, want):
            self.assertEqual(g.dtype, w.dtype)
            self.assertEqual(g.shape, w.shape)
            self.assertEqual(g.tobytes(), w.tobytes())

    def test_a_repeated_reduction_is_made_once_in_a_process(self):
        first = npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        made = self.counted.calls
        self.assertGreater(made, 0)
        again = npc_seams.simplify_body(self.points.copy(), self.faces.astype(np.int64), 40, set(self.locked))
        self.assertEqual(self.counted.calls, made, 'the same reduction was made again')
        self.assertSameMesh(again, first)
        self.assertLessEqual(len(first[1]), len(self.faces))

    def test_the_reduction_handed_out_is_the_reducers_own_output(self):
        got = npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        self.assertSameMesh(got, self.direct(self.points, self.faces, 40, self.locked))
        again = npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        self.assertSameMesh(again, self.direct(self.points, self.faces, 40, self.locked))

    def test_a_handed_out_copy_can_be_changed_without_changing_the_next(self):
        first = npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        want = (first[0].copy(), first[1].copy())
        first[0][:] = 99.0
        first[1][:] = 0
        self.assertSameMesh(npc_seams.simplify_body(self.points, self.faces, 40, self.locked), want)

    def test_other_inputs_are_reduced_again(self):
        npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        moved = self.points.copy()
        moved[7, 2] += 1e-9
        for points, quota, locked in ((self.points, 30, self.locked), (self.points, 40, self.locked | {60}),
                                      (moved, 40, self.locked)):
            before = self.counted.calls
            got = npc_seams.simplify_body(points, self.faces, quota, locked)
            self.assertGreater(self.counted.calls, before, 'a reduction with other inputs was taken from an earlier one')
            self.assertSameMesh(got, self.direct(points, self.faces, quota, locked))

    def test_a_changed_setting_between_two_calls_reduces_again(self):
        prefix = ''.join(('AMIWIND', chr(95)))
        names = [prefix + 'NPC' + chr(95) + 'BODY' + chr(95) + 'REDUCER', prefix + 'MODEL' + chr(95) + 'HULL',
                 prefix + 'TEST' + chr(95) + 'ANY']
        for name in names:
            with self.subTest(setting=name):
                getattr(npc_seams, '_REDUCED', {}).clear()
                with mock.patch.dict('os.environ', {name: 'one'}):
                    npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
                    before = self.counted.calls
                    npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
                    self.assertEqual(self.counted.calls, before)          # the same setting: kept
                    with mock.patch.dict('os.environ', {name: 'two'}):
                        npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
                    self.assertGreater(self.counted.calls, before, 'a reduction made under another setting was kept')
                before = self.counted.calls
                npc_seams.simplify_body(self.points, self.faces, 40, self.locked)   # the setting unset: another key
                self.assertGreater(self.counted.calls, before)

    def test_a_changed_module_setting_reduces_again(self):
        npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        for target, name, value in ((npc_seams, 'BOUNDARY_WEIGHT', 2.0), ('static_lod', 'LOCKED_MAX_TURN', 0.4)):
            with self.subTest(setting=name):
                before = self.counted.calls
                patcher = (mock.patch.object(target, name, value) if not isinstance(target, str)
                           else mock.patch(target + '.' + name, value))
                with patcher:
                    got = npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
                    self.assertGreater(self.counted.calls, before, 'a reduction made with another %s was kept' % name)
                    turn = value if name == 'LOCKED_MAX_TURN' else LOCKED_MAX_TURN
                    v, f = mold_shell.quadric_simplify(self.points, self.faces, [40], max_turn=turn, locked=self.locked,
                                                       anchored=True, boundary_weight=npc_seams.BOUNDARY_WEIGHT)[40]
                    self.assertSameMesh(got, (np.asarray(v, float), np.asarray(f, np.int32)))

    def test_a_replaced_reducer_is_never_kept(self):
        calls = []
        original = mold_shell.quadric_simplify

        def stand_in(*args, **kwargs):
            calls.append(1)
            return original(*args, **kwargs)
        with mock.patch.object(mold_shell, 'quadric_simplify', stand_in):
            npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
            npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(getattr(npc_seams, '_REDUCED', {})), 0)

    def test_a_replaced_plane_quadric_reduces_every_time(self):
        plain = npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
        original = mold_shell._plane_quadric

        def weighted(p0, p1, p2):
            return 3.0 * original(p0, p1, p2)
        with mock.patch.object(mold_shell, '_plane_quadric', weighted):
            before = self.counted.calls
            npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
            npc_seams.simplify_body(self.points, self.faces, 40, self.locked)
            self.assertGreaterEqual(self.counted.calls, before + 2)
        self.assertSameMesh(npc_seams.simplify_body(self.points, self.faces, 40, self.locked), plain)

    def test_the_kept_reductions_are_bounded(self):
        with mock.patch.object(npc_seams, 'REDUCTIONS_KEPT', 2, create=True):
            for quota in (50, 45, 40, 35):
                npc_seams.simplify_body(self.points, self.faces, quota, self.locked)
            self.assertLessEqual(len(getattr(npc_seams, '_REDUCED', {})), 2)
            before = self.counted.calls
            npc_seams.simplify_body(self.points, self.faces, 35, self.locked)   # the newest is still kept
            self.assertEqual(self.counted.calls, before)
            npc_seams.simplify_body(self.points, self.faces, 50, self.locked)   # the oldest is gone
            self.assertGreater(self.counted.calls, before)


# The code of tools/npc_seams.py the reduction memo's unit cache rows (tools/unit_store.py LEGACY_SOURCES) and stage
# pairs (tools/build_cache.py PROVEN_EQUAL_SOURCES) were proven on, unit by unit (build_cache.SourceIndex.unit_hashes,
# stage top format; a constant is part of '<top>'): every unit cache this change re-keyed was compared unit by unit
# with the code before it (39af4b348, v0.0.76-dev3), byte for byte. The equality was shown for this text only.
PROVEN_UNITS = {
    '<top>': '0bac2131b9d58733a995d34921184f5525d19d199632f4a8398bbd09c34f177a',
    'BOUNDARY_WEIGHT': None, 'DP_TOL': None, 'NEAR': None, 'REDUCTIONS_KEPT': None, '_SETTING_PREFIX': None,
    '_REDUCED': '334a11fadbc4767a0fc3e4012e6c00ef695c7fed0d048368f6ee3e144ba82c4c',
    '_own_reducer': 'a3578065d0675f4b7bbd6fa267826501bb183199f9386caf60ea9323c4f4b086',
    'douglas_peucker': 'de4ba19d0652f24536477e03f800be8a099b9d16a9874dea65626f002a0beb93',
    'joint_locks': '85ebe2c446715da54656cef9f85cac0c98a5dedc16965a108fe64d5ee7009995',
    'lock_mode': '2be9674eeeda8f27d13f6abfaeeb6c70ef67f399f838d6ab5d27348f4c7fbb92',
    'reduction_key': '78c84a13c668f16b24ff8a774d4a9cbe546d93827692d8da100c0490b2c88957',
    'rim_loops': '193eb23759cf926fb27832071d3fe30df4158e41378c487330095c4e728877f0',
    'seam_quotas': '8cd8667d18d279a0aa550cbc593315937b689d5cadafeb089debf5069cf07af9',
    'simplify_body': 'fa0b9e711cce95d2392229aa07eebafa82c9046a958c69c6aa2b90f3d1b03f68',
    'weld': 'ed667e8de29a8df3ede0500ae178a1828a32b140233694804f70a46d0ee27133',
}
# The unit caches the rows are for: {cache: (this line's key code digest, 39af4b348's own)}, measured in the container
ROW_KEYS = {
    'arena-fighter': ('c8ca8abc04e939243ed3e4762ec32ef3f69fc8bfa1abb9444599ce74de32cf79',
        '22818b6ca8fdf64a23226118d31d33bdd24f82c6c61813a38dcdcfe41aa106f3'),
    'creature-model': ('94989108828f0a22b7561947c36408806f627f6177146c69704245506a36c439',
        '3cee1882f0cfb684d048297cd64a2c0adef51921ef138a98bbb516459b9c14fe'),
    'guard-torch-skip': ('d6e28388b1e8103d5ccfb834f8fffa28a444d75c2d7bd3c3e1a6e54b40013bf2',
        '3a805d00e3d96563e0aa3f4e628862b11b8a9403f60bbff1b77929d2fc5f5ff2'),
    'npc-appearance': ('d50e7d948957f8f61da404e6c0ef5dc7df7ac7ccf0c10f18e9665df5e08cf2c8',
        '0373c0f6c19a679a0b585bc67396f9546e3010d470eb90ff76b481bc2c08d88d'),
    'npc-scene-actor': ('6d6782a69429e659ab33ec2630d751559197394a8ea3481759f65baba627988e',
        'f270af47400cf1f200890f8991435b1c5a7ace25b108ebbceadaa8ff1cbf5856'),
    'resident-bake': ('b9dfc21985b72ba40303e77e463a6c1036b3c97c3911bdf479dfce2d55e3b558',
        '20e0249463c764ba258c33a0e209f09cc31dd0763e98da5ab73acae72ecb1927'),
}
# The stages the v0.0.76-dev2 build's recorded tools/npc_seams.py value would rebuild without a pair
# (PROVEN_EQUAL_SOURCES): {stage: the value here}. mwscript, actor-contact and world-scenery are kept by narrowed
# reuse (what they used is unchanged) and need none.
SEAMS_STAGE_VALUES = {
    'actor-library':
        'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0',
    'actor-methods':
        'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0',
    'area':
        'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0',
    'balmora-interiors':
        'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0',
    'character':
        'units4:314ff072ead01d56398aec3e2ffbf7d37e381260b5d9692f9c721d9834f02e32',
    'chim-room-batches':
        'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0',
    'chim-rooms-vivec_city':
        'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0',
    'hand-catalog':
        'units4:314ff072ead01d56398aec3e2ffbf7d37e381260b5d9692f9c721d9834f02e32',
    'hands':
        'units4:314ff072ead01d56398aec3e2ffbf7d37e381260b5d9692f9c721d9834f02e32',
    'intro':
        'units4:314ff072ead01d56398aec3e2ffbf7d37e381260b5d9692f9c721d9834f02e32',
    'item-models':
        'units4:314ff072ead01d56398aec3e2ffbf7d37e381260b5d9692f9c721d9834f02e32',
}


def module_units(path):
    """Every top-level unit of the module at PATH (functions, classes, assigned names) and '<top>'."""
    import ast
    units = {'<top>'}
    for node in ast.parse(path.read_text(encoding='utf-8')).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            units.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                if isinstance(target, ast.Name):
                    units.add(target.id)
    return units


class RowsHoldOnlyForTheProvenCode(unittest.TestCase):
    """RESIDENT-BAKE-VIVEC-COST-59: the units stored before simplify_body kept its reductions are taken again
    (tools/unit_store.py LEGACY_SOURCES, tools/build_cache.py PROVEN_EQUAL_SOURCES) because they were shown byte for
    byte the same as this code makes. That holds for this text of tools/npc_seams.py only: a change of it keys those
    caches and stages anew, and this test fails until the new code is compared again (new rows, pairs and pins) or the
    rows are taken out, so the equality claim never outlives the code it was proven on."""

    def test_npc_seams_is_the_code_the_rows_were_proven_on(self):
        import build_cache
        index = build_cache.SourceIndex(ROOT, scope=build_cache.DEFAULT_SCOPE, top_format=build_cache.STAGE_TOP_FORMAT)
        units = module_units(ROOT / 'tools' / 'npc_seams.py')
        self.assertEqual(index.unit_hashes('tools/npc_seams.py', units), PROVEN_UNITS,
                         'tools/npc_seams.py changed after the reduction memo rows were proven: compare the units of '
                         'the caches it re-keys again, base against the new code, and write new rows, pairs and pins, '
                         'or take the rows out')

    def test_the_rows_look_up_what_the_code_before_looked_up(self):
        import unit_store
        self.assertEqual(sorted(ROW_KEYS), ['arena-fighter', 'creature-model', 'guard-torch-skip', 'npc-appearance',
                                            'npc-scene-actor', 'resident-bake'])
        for cache, (key, before) in ROW_KEYS.items():
            older = unit_store.legacy_sources(cache, key)
            self.assertEqual(older[:1], (before,), cache)
            self.assertEqual(len(older), len(set(older)), cache)
            self.assertNotIn(key, older, cache)

    def test_the_stage_pairs_end_at_this_code(self):
        import build_cache
        values = set(SEAMS_STAGE_VALUES.values())
        for stage, value in SEAMS_STAGE_VALUES.items():
            pairs = build_cache.PROVEN_EQUAL_SOURCES.get(stage, {}).get('tools/npc_seams.py', ())
            self.assertIn(value, [pair[1] for pair in pairs], stage)
        # every pair of tools/npc_seams.py ends at one of the values of this text
        for stage, files in build_cache.PROVEN_EQUAL_SOURCES.items():
            for pair in files.get('tools/npc_seams.py', ()):
                self.assertIn(pair[1], values, stage)


# The code before the reduction memo: the two files whose change the rows and pairs cover, as v0.0.76-dev3 (39af4b348)
# had them, by the SHA-256 of their text (read from git there)
EARLIER_COMMIT = '39af4b348'
EARLIER_TEXTS = {'tools/npc_seams.py': '5f5f9c103c0bf798177df1b1ba36e4e58f0826aabb85f5d390757ff9edc4c4fe',
                 'tools/unit_store.py': '80fb37d737a1f19920c9a7b4f3e64223ca6ea75feca3eb1462c83f67fb005031'}


def earlier_tree(target):
    """TARGET: a copy of this checkout (no .git, no __pycache__) with the files of EARLIER_TEXTS at their earlier text,
    so every other file, the merges after 39af4b348 included, is this checkout's."""
    import hashlib
    import shutil
    import subprocess
    shutil.copytree(ROOT, target, ignore=shutil.ignore_patterns('.git', '__pycache__'), symlinks=True)
    for path, digest in EARLIER_TEXTS.items():
        text = subprocess.run(['git', '-C', str(ROOT), 'show', f'{EARLIER_COMMIT}:{path}'], capture_output=True,
                              check=True).stdout
        assert hashlib.sha256(text).hexdigest() == digest, path
        (Path(target) / path).write_bytes(text)
    return Path(target)


# One prediction in its own process, with the tools of the checkout it runs in (build_cache.ROOT is that checkout), so
# no memo of one checkout's prediction reaches the other's. ARGV: the run, then files whose PROVEN_EQUAL_SOURCES pairs
# it takes out (none in the test; the check that a change without pairs fails it).
PREDICT_CHILD = '''
import json, sys
from pathlib import Path
import build, build_cache
for files in build_cache.PROVEN_EQUAL_SOURCES.values():
    for path in sys.argv[2:]:
        files.pop(path, None)
build.reuse_plan_environment(sys.argv[1])
print(json.dumps(build_cache.predict(Path(sys.argv[1]), build_cache.DEFAULT_SCOPE)))
'''


def start_prediction(run, root, drop_pairs=()):
    """A process that prints build_cache.predict of the build RUN with the checkout ROOT and its tools, in the
    environment the build recorded (the input lock AW_PREDICT_INPUTS_LOCK names, the build's masters and options);
    DROP_PAIRS: files whose PROVEN_EQUAL_SOURCES pairs it takes out. Read it with prediction()."""
    import json
    import os
    import subprocess
    root = Path(root)
    state = json.loads((Path(run) / 'build-state.json').read_text())
    env = dict(os.environ, AMIWIND_INPUTS_LOCK=os.environ.get('AW_PREDICT_INPUTS_LOCK', ''),
               AMIWIND_MASTERS=','.join(state['expansion_layers']['masters']), PYTHONDONTWRITEBYTECODE='1',
               PYTHONPATH=os.pathsep.join(str(root / part) for part in ('src', 'tools', 'tests')))
    return subprocess.Popen([sys.executable, '-B', '-c', PREDICT_CHILD, str(run), *drop_pairs], cwd=root, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def prediction(process):
    """(the stages kept, {stage: None or the reason it is rebuilt}) of a start_prediction process."""
    import json
    out, err = process.communicate()
    assert process.returncode == 0, err[-4000:]
    result = json.loads(out.strip().splitlines()[-1])
    return {name for name, reason in result.items() if reason is None}, result


class PredictKeepsWhatTheCodeBeforeKept(unittest.TestCase):
    """build_cache.predict of the v0.0.76-dev2 full build keeps every stage with this code that it keeps with the two
    files of the rows (tools/npc_seams.py and tools/unit_store.py) at their text before the reduction memo (39af4b348)
    and every other file as it is here: the rows and pairs hold for the text the rows were proven on
    (RowsHoldOnlyForTheProvenCode pins it). A stage another merge's own change rebuilds is rebuilt both ways, so it does
    not fail the test; a change of either file without new rows and pairs does. Needs that build's run folder (read
    only) and the git object of 39af4b348, so it is skipped unless AW_PREDICT_DEV2_RUN names the run, and
    AW_PREDICT_INPUTS_LOCK the input lock it was built with:

      AW_PREDICT_DEV2_RUN=/vol/ws8/build/RUN AW_PREDICT_INPUTS_LOCK=/vol/ws8/amiwind-inputs.lock \\
        PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_npc_seams.py"""

    def test_every_stage_the_code_before_kept_is_kept(self):
        import os
        import tempfile
        import build_cache
        run = os.environ.get('AW_PREDICT_DEV2_RUN')
        if not run:
            self.skipTest('AW_PREDICT_DEV2_RUN names no build run')
        with tempfile.TemporaryDirectory(prefix='aw-predict-before-') as folder:
            earlier = start_prediction(run, earlier_tree(Path(folder) / 'repo'))
            current = start_prediction(run, ROOT)
            before, _ = prediction(earlier)
            now, result = prediction(current)
        lost = sorted(before - now)
        self.assertEqual(lost, [], {name: result[name] for name in lost})
        paired = {stage for stage, files in build_cache.PROVEN_EQUAL_SOURCES.items() if set(files) & set(EARLIER_TEXTS)}
        if not before & paired:
            self.skipTest('no stage the code before keeps on this run has a pair of the two files: the rows are not '
                          'judged; name a newer run')


if __name__ == '__main__':
    unittest.main()
