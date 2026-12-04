# SPDX-License-Identifier: GPL-3.0-only
"""MESH-SEAM-METHOD-62: the A/B gallery's method copies of the actor models (tools/actor_methods.py) and the builder's
test-only option --actor-methods. A build without the option has no such stage and an unchanged image command; with
it, the stage sits after the actor library and the image installs its output as the actor library. Every method is
baked by the stage without the unit cache; a model whose method-1 bake differs from the actor library's file gets a
method-1 copy, a method-N copy is written where its model differs from that bake, under methods/N/<its path>, with its
layout's mover named as the same method's copy."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import actor_methods as M  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import env_guard  # noqa: E402


def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.write_bytes if isinstance(data, bytes) else path.write_text)(data)
    return path


class MethodNumberTests(unittest.TestCase):
    def test_methods_are_numbers_of_the_config_other_than_one(self):
        self.assertEqual(M.parse_methods('6,5, 5'), [5, 6])
        for bad in ('1', '5,1', '0', '10', 'x', '', ','):
            with self.assertRaises(ValueError, msg=bad):
                M.parse_methods(bad)


class SelectTests(unittest.TestCase):
    def library(self, folder):
        write(folder / 'creature-library.json', json.dumps({
            'models': {'r/guar.nif': {'model': 'progs/c_g_k.mdl'}, 'r/guar.nif#dead': {'model': 'progs/c_gd.mdl'}},
            'left_out': {'r/broken.nif': 'ValueError: no shapes'}}))
        write(folder / 'npc-library.json', json.dumps({'npcs': {'fargoth': {'key': 'f1'}}, 'models': {
            'f1': {'model': 'progs/n_f1.mdl'}}}))
        return folder

    def test_listed_named_and_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = self.library(Path(tmp))
            meshes = {'r/guar.nif': ['guar'], 'r/broken.nif': ['broken'], 'r/alit.nif': ['alit']}
            npcs = ['fargoth', 'nobody']
            chosen, ids, left = M.select('r/guar.nif,Fargoth,r/broken.nif,nobody,ten-tongues_weerhat', meshes, npcs,
                                         lib)
            self.assertEqual((chosen, ids), ({'r/guar.nif': ['guar']}, ['fargoth']))
            self.assertIn('no standing model', left['r/broken.nif'])
            self.assertIn('ValueError', left['r/broken.nif'])
            self.assertIn('no model', left['nobody'])
            self.assertIn('its own stage', left['ten-tongues_weerhat'])
            chosen, ids, left = M.select('all', meshes, npcs, lib)
            self.assertEqual((chosen, ids, left), ({'r/guar.nif': ['guar']}, ['fargoth'], {}))
            # the listed models: every one is a creature mesh or a record id the actor library makes
            chosen, ids, left = M.select('listed', meshes, npcs, lib)
            self.assertEqual((chosen, ids), ({'r/guar.nif': ['guar']}, ['fargoth']))
            self.assertEqual(set(left), set(M.LISTED) - {'r/guar.nif', 'fargoth'})


class CopyTests(unittest.TestCase):
    def test_layout_movers_name_the_same_methods_copy(self):
        text = 'idle:0:8:0.1500 walk:13:8:0.1250 >progs/c_m.mdl\n'
        self.assertEqual(M.method_layout(text, 5, {'progs/c_m.mdl'}),
                         'idle:0:8:0.1500 walk:13:8:0.1250 >methods/5/progs/c_m.mdl\n')
        self.assertEqual(M.method_layout(text, 5, set()), text)          # no copy of the mover: the image's own

    def test_copies_only_eligible_changed_models_with_their_companions(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            lib, work, out = tmp / 'library/id1', tmp / 'work/id1', tmp / 'out/id1'
            # the image's own files
            write(lib / 'progs/c_a_k.mdl', b'IDPO own a')
            write(lib / 'progs/k_a.awsk', b'table a')
            write(lib / 'progs/c_b_k.mdl', b'IDPO own b')
            write(lib / 'progs/c_c_k.mdl', b'IDPO own c')
            write(lib / 'progs/k_c.awsk', b'table c')
            write(lib / 'progs/n_d.mdl', b'IDPO own d')
            # method 5's bake: a changed (with layout and tags), b unchanged, c with another table, d not eligible
            write(work / 'progs/c_a_k.mdl', b'IDPO method 5 a')
            write(work / 'progs/c_a_k.anm', 'idle:0:8:0.1500 >progs/c_a_k.mdl\n')
            write(work / 'progs/c_a_k.tag', b'tags')
            write(work / 'progs/k_a.awsk', b'table a')
            write(work / 'progs/c_b_k.mdl', b'IDPO own b')
            write(work / 'progs/c_c_k.mdl', b'IDPO method 5 c')
            write(work / 'progs/k_c.awsk', b'table c, other bones')
            write(work / 'progs/n_d.mdl', b'IDPO method 5 d')
            models = {
                'r/a.nif': {'kind': 'creature', 'mesh': 'r/a.nif', 'model': 'progs/c_a_k.mdl',
                            'table': 'progs/k_a.awsk', 'triangles': 500, 'vertices': 400},
                'r/b.nif': {'kind': 'creature', 'mesh': 'r/b.nif', 'model': 'progs/c_b_k.mdl', 'table': None},
                'r/c.nif': {'kind': 'creature', 'mesh': 'r/c.nif', 'model': 'progs/c_c_k.mdl',
                            'table': 'progs/k_c.awsk'},
                'dee': {'kind': 'npc', 'ident': 'dee', 'model': 'progs/n_d.mdl', 'table': None}}
            written, left = M.write_copies(5, models, {'r/a.nif', 'r/b.nif', 'r/c.nif'}, work, lib, lib, out)
            self.assertEqual(sorted(written), ['r/a.nif'])
            self.assertEqual(written['r/a.nif']['path'], 'methods/5/progs/c_a_k.mdl')
            self.assertEqual((written['r/a.nif']['bytes'], written['r/a.nif']['files']), (15, 3))
            self.assertEqual((out / 'methods/5/progs/c_a_k.mdl').read_bytes(), b'IDPO method 5 a')
            self.assertEqual((out / 'methods/5/progs/c_a_k.anm').read_text(),
                             'idle:0:8:0.1500 >methods/5/progs/c_a_k.mdl\n')
            self.assertTrue((out / 'methods/5/progs/c_a_k.tag').is_file())
            self.assertFalse((out / 'methods/5/progs/k_a.awsk').exists())   # the table is the image's own
            self.assertIn('same model as method 1', left['r/b.nif'])
            self.assertIn('animation table differs', left['r/c.nif'])
            self.assertNotIn('dee', left)
            self.assertFalse((out / 'methods/5/progs/n_d.mdl').exists())
            self.assertEqual(sorted(p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()),
                             ['methods/5/progs/c_a_k.anm', 'methods/5/progs/c_a_k.mdl', 'methods/5/progs/c_a_k.tag'])

    def test_method_one_rebake_against_the_librarys_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            lib, work = tmp / 'library/id1', tmp / 'work/id1'
            write(lib / 'progs/c_a_k.mdl', b'same')
            write(work / 'progs/c_a_k.mdl', b'same')
            write(lib / 'progs/k_a.awsk', b'table')
            write(work / 'progs/k_a.awsk', b'table, other bones')
            write(lib / 'progs/n_b.mdl', b'same')
            write(work / 'progs/n_b.mdl', b'same')
            write(lib / 'progs/n_b.anm', 'idle:0:8:0.1500\n')
            write(work / 'progs/n_b.anm', 'idle:0:4:0.1500\n')
            models = {'r/a.nif': {'model': 'progs/c_a_k.mdl', 'table': 'progs/k_a.awsk'},
                      'bee': {'model': 'progs/n_b.mdl'}}
            # a model or its layout that differs: a method-1 copy; a table that differs: out of every method
            differ = M.compare_own(models, work, lib)
            self.assertEqual(list(differ), ['bee'])
            self.assertIn('progs/n_b.anm', differ['bee'])
            tables = M.table_differs(models, work, lib)
            self.assertEqual(list(tables), ['r/a.nif'])
            self.assertIn('progs/k_a.awsk', tables['r/a.nif'])

    def test_method_one_copy_and_the_methods_of_a_model_that_has_one(self):
        """This build's method-1 bake of 'r/a.nif' differs from the image's model: method 1 gets a copy, and a method
        whose model equals that bake gets one too (the gallery would otherwise show the image's model as method N)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            lib, own, m5, out = tmp / 'library/id1', tmp / 'm1/id1', tmp / 'm5/id1', tmp / 'out/id1'
            for root, a, b in ((lib, b'image a', b'image b'), (own, b'today a', b'image b'), (m5, b'today a', b'image b')):
                write(root / 'progs/c_a_k.mdl', a)
                write(root / 'progs/c_b_k.mdl', b)
            models = {'r/a.nif': {'kind': 'creature', 'mesh': 'r/a.nif', 'model': 'progs/c_a_k.mdl', 'table': None},
                      'r/b.nif': {'kind': 'creature', 'mesh': 'r/b.nif', 'model': 'progs/c_b_k.mdl', 'table': None}}
            differs = M.compare_own(models, own, lib)
            self.assertEqual(list(differs), ['r/a.nif'])
            ones, left = M.write_copies(1, models, set(differs), own, lib, lib, out)
            self.assertEqual(sorted(ones), ['r/a.nif'])
            self.assertEqual((out / 'methods/1/progs/c_a_k.mdl').read_bytes(), b'today a')
            fives, left = M.write_copies(5, models, set(models), m5, own, lib, out, keep=set(differs))
            self.assertEqual(sorted(fives), ['r/a.nif'])
            self.assertEqual((out / 'methods/5/progs/c_a_k.mdl').read_bytes(), b'today a')
            self.assertIn('same model as method 1', left['r/b.nif'])

    def test_models_of_both_libraries(self):
        creatures = {'r/a.nif': {'model': 'progs/c_a_k.mdl', 'table': 't', 'triangles': 5, 'vertices': 4},
                     'r/a.nif@1.2': {'model': 'progs/c_a2.mdl'}, 'r/a.nif#dead': {'model': 'progs/c_ad.mdl'}}
        manifest = {'npcs': {'bee': {'key': 'k1'}, 'gone': {'key': 'k9'}},
                    'models': {'k1': {'model': 'progs/n_k1.mdl', 'triangles': 7, 'vertices': 6}}}
        out = M.models_of(creatures, manifest)
        self.assertEqual(sorted(out), ['bee', 'r/a.nif'])
        self.assertEqual(out['bee'], {'kind': 'npc', 'ident': 'bee', 'model': 'progs/n_k1.mdl', 'table': None,
                                      'triangles': 7, 'vertices': 6})

    def test_the_variables_are_restored_after_a_bake(self):
        saved = {name: os.environ.pop(name, None) for name in (M.ENV, M.CACHE_ENV)}
        try:
            with tempfile.TemporaryDirectory() as tmp:
                M.bake_method(5, Path(tmp), b'', {}, [], {}, Path(tmp) / 'w', 1, log=lambda *a, **k: None)
                self.assertNotIn(M.ENV, os.environ)
                self.assertNotIn(M.CACHE_ENV, os.environ)
                os.environ[M.ENV], os.environ[M.CACHE_ENV] = '3', '/cache'
                M.bake_method(1, Path(tmp), b'', {}, [], {}, Path(tmp) / 'w', 1, log=lambda *a, **k: None)
                self.assertEqual((os.environ[M.ENV], os.environ[M.CACHE_ENV]), ('3', '/cache'))
        finally:
            for name, value in saved.items():
                os.environ.pop(name, None)
                if value is not None:
                    os.environ[name] = value

    def test_the_bakes_run_without_the_unit_cache(self):
        import creature_library
        seen = []
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(creature_library, 'bake',
                                  side_effect=lambda *a, **k: seen.append(os.environ.get(M.CACHE_ENV)) or ({}, {})):
            M.bake_method(5, Path(tmp), b'', {'r/a.nif': ['a']}, [], {}, Path(tmp) / 'w', 1,
                          log=lambda *a, **k: None)
        self.assertEqual(seen, ['off'])


@env_guard.isolated  # build.main exports AMIWIND_* switches
class BuilderOptionTests(unittest.TestCase):
    def plan(self, argv):
        import build
        import build_font_options as options
        args = build.parser().parse_args(argv)
        args.data_files, args.sdk, args.workspace = Path('/owned'), Path('/sdk'), Path('/private/ws')
        args.builder_options = options.resolve_builder(args)
        return build.commands(args, {name: '/tools/' + name for name in (
            'qbsp', 'vis', 'light', 'qcc', 'ffmpeg', 'xdftool', 'rdbtool')}, Path('/private/run'))

    def test_off_by_default_and_the_stage_with_the_option(self):
        run = Path('/private/run')
        default = self.plan(['--jobs', '4'])
        self.assertNotIn('actor-methods', [name for name, _ in default])
        image = [str(part) for part in dict(default)['image']]
        self.assertEqual(image[image.index('--actor-library') + 1], str(run / 'actor-library'))
        steps = self.plan(['--jobs', '4', '--actor-methods', '6,5'])
        names = [name for name, _ in steps]
        self.assertLess(names.index('actor-library'), names.index('actor-methods'))
        self.assertLess(names.index('actor-methods'), names.index('image'))
        command = [str(part) for part in dict(steps)['actor-methods']]
        self.assertTrue(command[1].endswith('tools/actor_methods.py'))
        self.assertEqual(command[command.index('--methods') + 1], '5,6')
        self.assertEqual(command[command.index('--models') + 1], 'listed')
        self.assertEqual(command[command.index('--library') + 1], str(run / 'actor-library'))
        self.assertEqual(command[command.index('--out') + 1], str(run / 'actor-methods'))
        image = [str(part) for part in dict(steps)['image']]
        self.assertEqual(image[image.index('--actor-library') + 1], str(run / 'actor-methods'))
        # every other stage's command is the default build's
        others = {name: command for name, command in steps if name not in ('actor-methods', 'image')}
        self.assertEqual(others, {name: command for name, command in default if name != 'image'})
        # the image waits for the stage, the stage for the actor library
        import build_parallel
        deps = build_parallel.stage_dependencies(steps)
        self.assertIn('actor-methods', deps['image'])
        self.assertIn('actor-library', deps['actor-methods'])
        with self.assertRaises(ValueError):
            self.plan(['--jobs', '4', '--actor-methods', '1'])


if __name__ == '__main__':
    unittest.main()
