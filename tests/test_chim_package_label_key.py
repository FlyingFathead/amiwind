# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM label read only by the chim package's import counts in no key (tools/build_cache.py CHIM_PACKAGE_READ;
BUILD-SCENE-KEY-CHIM-VERSION-76).

tools/chim/__init__.py reads the CHIM_VERSION file at import to set the package's CHIM_VERSION name. The scene stage
(tools/prepare_quake.py) imports chim.land_fit for the terrain land fit, which never reads the label, and so keyed the
file: a new CHIM compatibility line would have re-run the scene stage. A key whose reach reads the file only through
the package's import, and in which nothing outside the package uses the package's CHIM_VERSION name, now counts it
nowhere; a reach that uses the name, or reads the file any other way, keys its line as before. Stage records made
before the rule are compared as they hold the file, and unit keys of the earlier form are an older key form."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import build_cache  # noqa: E402
import pass_cache  # noqa: E402

PACKAGE = '''"""A package that reads its label at import."""
from pathlib import Path as _Path


def _chim_version():
    import re
    value = (_Path(__file__).resolve().parents[2] / 'CHIM_VERSION').read_text().strip()
    if not re.fullmatch(r'[0-9]+\\.[0-9]+\\.[0-9]+', value):
        raise ValueError('bad label')
    return value


CHIM_VERSION = _chim_version()
FORMAT_VERSION = (0, 5)
'''
LAND_FIT = '''def tile_over(points):
    return max(points)
'''
WORLD = '''from chim import CHIM_VERSION, FORMAT_VERSION


def header():
    return {'chim': CHIM_VERSION, 'format': FORMAT_VERSION}
'''
SCENE = '''def terrain(points):
    from chim.land_fit import tile_over
    return tile_over(points)


def main():
    print(terrain([1, 2, 3]))


if __name__ == '__main__':
    main()
'''
WORLD_STAGE = '''from chim.world import header


def main():
    print(header())


if __name__ == '__main__':
    main()
'''
TABLE = {'versions': [{'version': '0.2.1', 'line': '0.2.1', 'reason': 'a line.'},
                      {'version': '0.2.2', 'line': '0.2.1', 'reason': 'a label.'}]}


class Repo:
    """A repository of the rule's shape: a package that reads its label at import, a module of it that never reads the
    label (land_fit), one that uses the package's CHIM_VERSION name (world), and two stage scripts."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'tools/chim').mkdir(parents=True)
        (self.root / 'config').mkdir()
        self.write('CHIM_VERSION', '0.2.2\n')
        self.write('config/chim-compatibility.json', json.dumps(TABLE, indent=1) + '\n')
        self.write('tools/chim/__init__.py', PACKAGE)
        self.write('tools/chim/land_fit.py', LAND_FIT)
        self.write('tools/chim/world.py', WORLD)
        self.write('tools/scene.py', SCENE)
        self.write('tools/world_stage.py', WORLD_STAGE)

    def write(self, rel, text):
        (self.root / rel).write_text(text, encoding='utf-8')

    def bump(self, version, line):
        table = json.loads((self.root / 'config/chim-compatibility.json').read_text(encoding='utf-8'))
        table['versions'].append({'version': version, 'line': line, 'reason': 'a bump.'})
        self.write('config/chim-compatibility.json', json.dumps(table, indent=1) + '\n')
        self.write('CHIM_VERSION', version + '\n')

    def stage(self, script, **options):
        selected, uncertain = build_cache.SourceIndex(self.root, top_format=build_cache.STAGE_TOP_FORMAT,
                                                      **options).selection(self.root / 'tools' / script)
        assert not uncertain
        return selected

    def unit(self, script, function, **options):
        index = build_cache.SourceIndex(self.root, top_format=pass_cache.PASS_KEY_FORM, **options)
        value, _, uncertain = index.entry_digest(self.root / 'tools' / script, function)
        assert not uncertain
        return value

    def close(self):
        self.tmp.cleanup()


class ChimPackageLabelTests(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.close()

    def test_the_package_import_alone_keys_no_label(self):
        self.assertNotIn('CHIM_VERSION', self.repo.stage('scene.py'))
        self.assertIn('tools/chim/__init__.py', self.repo.stage('scene.py'))
        self.assertIn('CHIM_VERSION', self.repo.stage('world_stage.py'))
        # the earlier form keyed it
        self.assertIn('CHIM_VERSION', self.repo.stage('scene.py', chim_package_label=False))

    def test_a_new_line_keeps_the_scene_key_and_moves_the_world_key(self):
        scene, world = self.repo.stage('scene.py'), self.repo.stage('world_stage.py')
        scene_unit = self.repo.unit('scene.py', 'terrain')
        self.repo.bump('0.3.0', '0.3.0')
        self.assertEqual(self.repo.stage('scene.py'), scene)
        self.assertEqual(self.repo.unit('scene.py', 'terrain'), scene_unit)
        self.assertNotEqual(self.repo.stage('world_stage.py')['CHIM_VERSION'], world['CHIM_VERSION'])

    def test_a_label_bump_keeps_both_as_before(self):
        scene, world = self.repo.stage('scene.py'), self.repo.stage('world_stage.py')
        self.repo.bump('0.2.3', '0.2.1')
        self.assertEqual(self.repo.stage('scene.py'), scene)
        self.assertEqual(self.repo.stage('world_stage.py'), world)

    def test_a_use_of_the_name_keys_the_label(self):
        self.repo.write('tools/scene.py', SCENE.replace(
            "    from chim.land_fit import tile_over\n",
            "    import chim\n    from chim.land_fit import tile_over\n    print(chim.CHIM_VERSION)\n", 1))
        self.assertIn('CHIM_VERSION', self.repo.stage('scene.py'))

    def test_another_read_of_the_file_keys_the_label(self):
        self.repo.write('tools/scene.py', SCENE.replace(
            "    return tile_over(points)\n",
            "    from pathlib import Path\n    print((Path(__file__).parents[1] / 'CHIM_VERSION').read_text())\n"
            "    return tile_over(points)\n", 1))
        self.assertIn('CHIM_VERSION', self.repo.stage('scene.py'))

    def test_unit_keys_of_the_earlier_form_are_looked_up(self):
        self.assertNotEqual(self.repo.unit('scene.py', 'terrain'),
                            self.repo.unit('scene.py', 'terrain', chim_package_label=False))
        self.assertEqual(self.repo.unit('world_stage.py', 'main'),
                         self.repo.unit('world_stage.py', 'main', chim_package_label=False))
        self.assertIn('chim_package_label', build_cache.LATER_UNIT_KEY_RULES)
        # every older form keys the label wherever the reach names it, as its keys did then
        for form in build_cache.OLDER_UNIT_KEY_FORMS:
            options = dict(form)
            top = options.pop('form', pass_cache.PASS_KEY_FORM)
            with self.subTest(form=form):
                self.assertIs(build_cache.SourceIndex(ROOT, top_format=top, **options).chim_package_label, False)
        self.assertTrue(build_cache.SourceIndex(ROOT, top_format=pass_cache.PASS_KEY_FORM).chim_package_label)
        self.assertTrue(build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT).chim_package_label)
        # the v0.0.76-dev3 line's form gives the key it had before the rule
        self.assertEqual(self.repo.unit('scene.py', 'terrain', nested_keys='recorded v0.0.76-dev3'),
                         self.repo.unit('scene.py', 'terrain', chim_package_label=False))

    def test_a_stage_record_made_before_the_rule_compares_as_it_holds_the_label(self):
        new = {'sources': {'by_file': self.repo.stage('scene.py'), 'digest': 'x', 'files': 0}}
        earlier = self.repo.stage('scene.py', chim_package_label=False)
        old = {'sources': {'by_file': earlier, 'digest': build_cache.digest_json(earlier), 'files': len(earlier)}}
        compared = build_cache.chim_label_as_recorded(old, new)
        self.assertEqual(compared['sources']['by_file'], earlier)
        self.assertEqual(compared['sources']['digest'], old['sources']['digest'])
        # a record that holds no label, or a key that holds it: unchanged
        self.assertIs(build_cache.chim_label_as_recorded(new, new), new)


class RepositoryChimPackageLabelTests(unittest.TestCase):
    def test_the_scene_stage_keys_no_label_and_the_chim_stage_its_line(self):
        index = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        scene, uncertain = index.selection(ROOT / 'tools/prepare_quake.py')
        self.assertFalse(uncertain)
        self.assertIn('tools/chim/land_fit.py', scene)
        self.assertNotIn('CHIM_VERSION', scene)
        chim, uncertain = index.selection(ROOT / 'tools/chim_build.py')
        self.assertFalse(uncertain)
        self.assertEqual(chim.get('CHIM_VERSION'), index.chim_line_digest())


if __name__ == '__main__':
    unittest.main()
