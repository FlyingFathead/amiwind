# SPDX-License-Identifier: GPL-3.0-only
"""--scene-palette (PALETTE-CLEAN-ROOM-OPTION-76, docs/PALETTE_PER_AREA.md "Two choices of scene palette"): the
default build is unchanged, command for command and key for key; clean-room changes the scene stage's command only,
so the scene stage and the stages after it are keyed apart, and no default stage reaches the formula's code."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]
import build  # noqa: E402
import build_cache  # noqa: E402
from build_parallel import stage_dependencies  # noqa: E402
from test_build_defaults import steps, TOOLS, RUN  # noqa: E402

FORMULA = 'tools/clean_room_palette.py'


def dependents(plan, stage):
    """STAGE and every stage that waits for it, directly or through others."""
    deps = stage_dependencies(plan)
    found, grew = {stage}, True
    while grew:
        grew = False
        for name, before in deps.items():
            if name not in found and found & set(before):
                found.add(name)
                grew = True
    return found


class Plans(unittest.TestCase):
    def test_originals_is_the_default(self):
        self.assertEqual(build.parser().parse_args([]).scene_palette, 'originals')
        self.assertEqual(steps(), steps('--scene-palette', 'originals'))

    def test_the_default_scene_stage_runs_prepare_quake_as_before(self):
        scene = dict(steps())['scene']
        self.assertTrue(str(scene[1]).endswith('tools/prepare_quake.py'), scene)
        self.assertNotIn('--palette', scene)

    def test_clean_room_changes_the_scene_command_only(self):
        default, clean = dict(steps()), dict(steps('--scene-palette', 'clean-room'))
        self.assertEqual(list(default), list(clean))
        changed = [name for name in default if default[name] != clean[name]]
        self.assertEqual(changed, ['scene'])
        scene = [str(part) for part in clean['scene']]
        self.assertTrue(scene[1].endswith(FORMULA), scene)
        self.assertEqual(scene[2], 'scene')
        self.assertEqual(scene[3:], [str(part) for part in default['scene'][2:]])

    def test_palette_given_whole_still_runs_prepare_quake(self):
        scene = [str(part) for part in dict(steps('--palette', '/own/palette.lmp'))['scene']]
        self.assertTrue(scene[1].endswith('tools/prepare_quake.py'))
        self.assertEqual(scene[-2:], ['--palette', '/own/palette.lmp'])

    def test_clean_room_and_palette_together_are_refused(self):
        with self.assertRaises(ValueError):
            steps('--scene-palette', 'clean-room', '--palette', '/own/palette.lmp')
        args = build.parser().parse_args(['--scene-palette', 'clean-room', '--palette', '/own/palette.lmp'])
        self.assertIn('give one of them', build.scene_palette_problem(args))
        self.assertIsNone(build.scene_palette_problem(build.parser().parse_args(['--scene-palette', 'clean-room'])))

    def test_an_unknown_choice_is_refused(self):
        with self.assertRaises(SystemExit), mock.patch('sys.stderr'):
            build.parser().parse_args(['--scene-palette', 'mine'])


class Keys(unittest.TestCase):
    """The stage keys (tools/build_cache.py), as tests/test_build_option_keys.py keys the default plan."""

    @classmethod
    def setUpClass(cls):
        cls.index = build_cache.SourceIndex(top_format=build_cache.STAGE_TOP_FORMAT)
        cls.default_plan = steps()
        cls.clean_plan = steps('--scene-palette', 'clean-room')
        cls.default = cls.keys(cls.default_plan)
        cls.clean = cls.keys(cls.clean_plan)

    @classmethod
    def keys(cls, plan):
        return build_cache.fingerprint_steps(plan, RUN, {'tools': TOOLS}, cls.index)[0]

    def test_clean_room_rekeys_the_scene_stage_and_the_stages_after_it(self):
        changed = {name for name in self.default if self.default[name] != self.clean[name]}
        self.assertIn('scene', changed)
        self.assertEqual(changed, dependents(self.clean_plan, 'scene'))
        for name in ('setup', 'terrain', 'scenery'):
            self.assertEqual(self.default[name], self.clean[name], name)

    def test_the_formula_is_in_the_clean_room_scene_key_only(self):
        for name, command in self.default_plan:
            script = build_cache.stage_script([str(part) for part in command])
            if script is not None and script.is_file():
                python, data, uncertain = self.index.closure(script)
                self.assertNotIn(FORMULA, python, name)
        script = build_cache.stage_script([str(part) for part in dict(self.clean_plan)['scene']])
        python, data, uncertain = self.index.closure(script)
        self.assertIn(FORMULA, python)
        self.assertIn('tools/prepare_quake.py', python)
        self.assertIn('config/scene-palette-ramp.json', data)
        self.assertIn('config/scene-palette-red-ramp.json', data)


if __name__ == '__main__':
    unittest.main()
