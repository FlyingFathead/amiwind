"""Stage fingerprints and --reuse-from: exact invalidation, byte-identical reuse, refusals."""
import contextlib
import hashlib
import io
import json
import os
import re
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build  # noqa: E402
import build_cache  # noqa: E402
import build_profile  # noqa: E402
from build_parallel import execute_parallel  # noqa: E402

MANIFESTS = os.name == 'posix'

STAGE_A = '''
import sys
from pathlib import Path
def main():
    from helper import payload
    out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
    (out / 'a.txt').write_text(payload('a'))
    (out / 'deep').mkdir()
    (out / 'deep' / 'blob.bin').write_bytes(bytes(range(256)) * 512)
    (out / 'scratch.tmp').write_text('removed by stage c')
main()
'''
STAGE_B = '''
import sys
from pathlib import Path
from helper import payload
scene = Path(sys.argv[sys.argv.index('--scene') + 1]); out = Path(sys.argv[sys.argv.index('--out') + 1])
out.mkdir(parents=True)
(out / 'b.txt').write_text(payload('b') + (scene / 'a.txt').read_text())
'''
STAGE_C = '''
import sys
from pathlib import Path
scene = Path(sys.argv[sys.argv.index('--scene') + 1]); other = Path(sys.argv[sys.argv.index('--other') + 1])
(scene / 'c.txt').write_text('c:' + (other / 'b.txt').read_text())
(scene / 'scratch.tmp').unlink()
'''
STAGE_D = '''
import sys
from pathlib import Path
other = Path(sys.argv[sys.argv.index('--other') + 1]); out = Path(sys.argv[sys.argv.index('--out') + 1])
out.mkdir(parents=True)
(out / 'd.txt').write_text('d:' + (other / 'b.txt').read_text())
'''
HELPER = '''
import json
def payload(name):
    settings = json.loads(open(__file__.replace('tools/helper.py', 'config/settings.json')).read())
    return name + ':' + settings['value'] + '\\n'
CONFIG = 'config/settings.json'
def unused():
    import heavy
    return heavy.VALUE
'''
STAIR = '''
import os
VARIABLE = 'AMIWIND_STAIR_MITIGATION'
def mode():
    return os.environ.get(VARIABLE, 'on')
'''
STAGE_E = '''
import sys
from pathlib import Path
from stair import mode
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'e.txt').write_text(mode())
'''
DYNAMIC = '''
import os
def option(name):
    return os.environ.get(f'AMIWIND_{name}')
'''
STAGE_F = '''
import sys
from dynamic import option
print(option('ANY'))
'''
# Reads a repository file through a path no static scan can see: the read trace must catch it.
STAGE_HIDDEN = '''
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
name = ''.join(['hid', 'den.json'])  # built at run time: no static scan sees it (literal parts are folded)
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'h.txt').write_text((root / ''.join(['con', 'fig']) / name).read_text())
'''

# A town registry: config/registry.json rows name the town files (BUILD-CACHE-OVERBROAD-33).
TOWNS = '''
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
REGISTRY = 'registry.json'
def load():
    rows = json.loads((ROOT / 'config' / REGISTRY).read_text())
    return [json.loads((ROOT / 'config' / row['config']).read_text())['name'] for row in rows]
'''
STAGE_G = '''
import sys
from pathlib import Path
from towns import load
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'g.txt').write_text(','.join(load()))
'''
# Runs helper.unused() through a name no static scan can see: the call trace must catch it.
STAGE_CALL = '''
import sys
from pathlib import Path
helper = __import__('helper')
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'u.txt').write_text(str(getattr(helper, 'un' + 'used')()))
'''


def make_repository(root):
    (root / 'tools').mkdir(parents=True)
    (root / 'config').mkdir()
    (root / 'engine').mkdir()
    (root / 'docs').mkdir()
    for name, text in (('stage_a.py', STAGE_A), ('stage_b.py', STAGE_B), ('stage_c.py', STAGE_C), ('stage_d.py', STAGE_D),
                       ('helper.py', HELPER), ('unrelated.py', 'VALUE = 1\n'), ('heavy.py', 'VALUE = 1\n'),
                       ('stair.py', STAIR), ('stage_e.py', STAGE_E), ('dynamic.py', DYNAMIC), ('stage_f.py', STAGE_F),
                       ('stage_hidden.py', STAGE_HIDDEN), ('towns.py', TOWNS), ('stage_g.py', STAGE_G),
                       ('stage_call.py', STAGE_CALL)):
        (root / 'tools' / name).write_text(text)
    (root / 'config' / 'settings.json').write_text('{"value": "one"}')
    (root / 'config' / 'registry.json').write_text('[{"id": "a", "config": "town_a.json"}]')
    (root / 'config' / 'town_a.json').write_text('{"name": "Balmora"}')
    (root / 'config' / 'town_b.json').write_text('{"name": "Vivec"}')
    (root / 'config' / 'release.json').write_text('{"features": []}')
    (root / 'config' / 'hidden.json').write_text('hidden')
    (root / 'engine' / 'engine.c').write_text('int main(void) { return 0; }\n')
    (root / 'docs' / 'NOTES.md').write_text('# Notes\n')
    return build_cache.SourceIndex(root)


def steps_for(repository, run, data, jobs=2):
    tools = repository / 'tools'
    return [('alpha', [sys.executable, str(tools / 'stage_a.py'), '--data-files', str(data), '--out', str(run / 'alpha'),
                       '--jobs', str(jobs)]),
            ('beta', [sys.executable, str(tools / 'stage_b.py'), '--scene', str(run / 'alpha'), '--out', str(run / 'beta')]),
            ('gamma', [sys.executable, str(tools / 'stage_c.py'), '--scene', str(run / 'alpha'), '--other', str(run / 'beta')]),
            ('delta', [sys.executable, str(tools / 'stage_d.py'), '--other', str(run / 'beta'), '--out', str(run / 'delta')])]


def metadata(inputs=None):
    return {'compiler_jobs': 1, 'input_sha256': inputs or {'Morrowind.esm': 'aa'}, 'tools': {}, 'tool_sha256': {},
            'version_comparison': []}


def tree(run):
    return {p.relative_to(run).as_posix(): p.read_bytes() for p in sorted(Path(run).rglob('*'))
            if p.is_file() and p.relative_to(run).parts[0] in ('alpha', 'beta', 'delta')}


class FingerprintTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / 'repo'
        self.data = self.root / 'data'
        self.data.mkdir()
        make_repository(self.repository)

    def tearDown(self):
        self.temp.cleanup()

    def fingerprints(self, run='run', jobs=2, inputs=None, env=None, steps=None, scope=build_cache.DEFAULT_SCOPE):
        index = build_cache.SourceIndex(self.repository, scope=scope)
        steps = steps or steps_for(self.repository, self.root / run, self.data, jobs)
        with patch.dict(os.environ, env or {}):
            return build_cache.fingerprint_steps(steps, self.root / run, metadata(inputs), index)[0]

    def test_unchanged_inputs_give_the_same_fingerprint(self):
        first = self.fingerprints()
        self.assertEqual(first, self.fingerprints())
        self.assertEqual(first, self.fingerprints(run='another-run'))   # run folder normalized
        self.assertEqual(first, self.fingerprints(jobs=16))              # worker count normalized
        (self.repository / 'tools' / 'unrelated.py').write_text('VALUE = 2\n')
        (self.repository / 'engine' / 'engine.c').write_text('int main(void) { return 1; }\n')
        (self.repository / 'docs' / 'NOTES.md').write_text('# Changed notes\n')
        self.assertEqual(first, self.fingerprints(env={'UNRELATED': 'x', 'AMIWIND_BUILD_JOBS': '7'}))

    def test_any_input_tool_source_or_argument_changes_it(self):
        first = self.fingerprints()
        changed = self.fingerprints(inputs={'Morrowind.esm': 'bb'})
        self.assertNotEqual(first['alpha'], changed['alpha'])            # game input (alpha reads --data-files)
        self.assertNotEqual(first['gamma'], changed['gamma'])            # ... and everything after it
        (self.repository / 'tools' / 'helper.py').write_text(HELPER + 'EDITED = 1\n')
        helper = self.fingerprints()
        self.assertNotEqual(first['alpha'], helper['alpha'])             # imported inside a function
        self.assertNotEqual(first['beta'], helper['beta'])
        (self.repository / 'tools' / 'helper.py').write_text(HELPER)
        self.assertEqual(first, self.fingerprints())
        (self.repository / 'config' / 'settings.json').write_text('{"value": "two"}')
        self.assertNotEqual(first['alpha'], self.fingerprints()['alpha'])  # data folder named in the code
        (self.repository / 'config' / 'settings.json').write_text('{"value": "one"}')
        (self.repository / 'tools' / 'stage_c.py').write_text(STAGE_C + 'EDITED = 1\n')
        edited = self.fingerprints()
        self.assertEqual(first['alpha'], edited['alpha'])
        self.assertEqual(first['beta'], edited['beta'])
        self.assertNotEqual(first['gamma'], edited['gamma'])
        (self.repository / 'tools' / 'stage_c.py').write_text(STAGE_C)
        steps = steps_for(self.repository, self.root / 'run', self.data)
        steps[1][1].append('--extra')
        argument = self.fingerprints(steps=steps)
        self.assertEqual(first['alpha'], argument['alpha'])
        self.assertNotEqual(first['beta'], argument['beta'])
        self.assertNotEqual(first['gamma'], argument['gamma'])           # through its dependency
        # Environment: only the variables a stage's code names count (BUILD-ENV-FINGERPRINT-GLOBAL-33).
        self.assertEqual(first['alpha'], self.fingerprints(env={'AMIWIND_SCENERY_REDUCE': '0.5'})['alpha'])
        external = self.root / 'captions.json'
        external.write_text('[1]')
        steps = steps_for(self.repository, self.root / 'run', self.data)
        steps[0] = (steps[0][0], steps[0][1] + ['--intro-captions', str(external)])
        with_file = self.fingerprints(steps=steps)
        external.write_text('[2]')
        self.assertNotEqual(with_file['alpha'], self.fingerprints(steps=steps)['alpha'])

    def extra_steps(self, run='run', root=None):
        tools = (root or self.repository) / 'tools'
        run = self.root / run
        return [('alpha', [sys.executable, str(tools / 'stage_a.py'), '--data-files', str(self.data), '--out', str(run / 'alpha')]),
                ('epsilon', [sys.executable, str(tools / 'stage_e.py'), '--out', str(run / 'epsilon')]),
                ('zeta', [sys.executable, str(tools / 'stage_f.py'), '--out', str(run / 'zeta')]),
                ('eta', [sys.executable, str(tools / 'stage_d.py'), '--other', str(run / 'epsilon'), '--out', str(run / 'eta')])]

    def test_stair_rule_reaches_only_the_stages_that_read_it(self):
        """BUILD-ENV-FINGERPRINT-GLOBAL-33: a build-wide setting invalidates only its readers."""
        dependencies = {'alpha': (), 'epsilon': (), 'zeta': (), 'eta': ('epsilon',)}
        index = build_cache.SourceIndex(self.repository)
        run = self.root / 'run'

        def prints(env):
            with patch.dict(os.environ, env):
                return build_cache.fingerprint_steps(self.extra_steps(), run, metadata(), index, dependencies)[0]
        on, off = prints({'AMIWIND_STAIR_MITIGATION': 'on'}), prints({'AMIWIND_STAIR_MITIGATION': 'off'})
        self.assertEqual(on['alpha'], off['alpha'])          # never reads it
        self.assertNotEqual(on['epsilon'], off['epsilon'])   # reads it (through a module constant)
        self.assertNotEqual(on['eta'], off['eta'])           # depends on a stage that reads it
        self.assertNotEqual(on['zeta'], off['zeta'])         # builds AMIWIND_ names at run time: every variable
        self.assertEqual(index.environment_names(self.repository / 'tools' / 'stage_e.py'), {'AMIWIND_STAIR_MITIGATION'})
        self.assertEqual(index.environment_names(self.repository / 'tools' / 'stage_f.py'), {build_cache.ENV_ANY})
        self.assertEqual(index.environment_names(self.repository / 'tools' / 'stage_a.py'), set())
        # Bookkeeping and worker-count variables never count.
        self.assertEqual(on, prints({'AMIWIND_STAIR_MITIGATION': 'on', 'AMIWIND_BUILD_BUDGET': '3',
                                     'AMIWIND_ACTIVE_ENV': '/somewhere/venv', 'AMIWIND_STAGE_TRACE': '/x'}))

    def test_real_stages_read_the_stair_rule_only_where_it_is_used(self):
        index = build_cache.SourceIndex()
        variable = 'AMIWIND_STAIR_MITIGATION'
        for script in ('prepare_media_assets.py', 'prepare_music.py', 'prepare_dialogue_lookup.py', 'mwad.py',
                       'world_scenery.py', 'prepare_tree_sprites.py'):
            names = index.environment_names(ROOT / 'tools' / script)
            self.assertNotIn(variable, names, script)
            self.assertNotIn(build_cache.ENV_ANY, names, script)
        for script in ('prepare_mesh_bsp.py', 'prepare_interior.py', 'import_town.py', 'build_aga.py'):
            self.assertIn(variable, index.environment_names(ROOT / 'tools' / script), script)
        with patch.dict(os.environ, {variable: 'on'}):
            media_on = build_cache.stage_environment(ROOT / 'tools' / 'prepare_media_assets.py', index)
            bsp_on = build_cache.stage_environment(ROOT / 'tools' / 'prepare_mesh_bsp.py', index)
        with patch.dict(os.environ, {variable: 'off'}):
            self.assertEqual(media_on, build_cache.stage_environment(ROOT / 'tools' / 'prepare_media_assets.py', index))
            self.assertNotEqual(bsp_on, build_cache.stage_environment(ROOT / 'tools' / 'prepare_mesh_bsp.py', index))

    def test_unrelated_code_does_not_count(self):
        """BUILD-CACHE-CLOSURE-WIDE-33: a module imported only by code the stage never reaches is not an input."""
        first = self.fingerprints()
        (self.repository / 'tools' / 'heavy.py').write_text('VALUE = 2\n')
        self.assertEqual(first, self.fingerprints())
        python, _, _ = build_cache.SourceIndex(self.repository).closure(self.repository / 'tools' / 'stage_a.py')
        self.assertNotIn('tools/heavy.py', python)
        # The earlier method stays selectable and still counts it.
        python, _, _ = build_cache.SourceIndex(self.repository, scope='modules').closure(self.repository / 'tools' / 'stage_a.py')
        self.assertIn('tools/heavy.py', python)
        # Once the stage reaches the function, the module counts.
        (self.repository / 'tools' / 'stage_a.py').write_text(STAGE_A + 'from helper import unused\nunused()\n')
        reached = self.fingerprints()
        (self.repository / 'tools' / 'heavy.py').write_text('VALUE = 3\n')
        self.assertNotEqual(reached['alpha'], self.fingerprints()['alpha'])

    def test_instrumentation_modules_never_count(self):
        """Profiler/progress edits keep reuse; a converter edit does not (explicit, reviewed list)."""
        self.assertEqual(build_cache.INSTRUMENTATION_MODULES,
                         {'tools/build_profile.py', 'tools/build_progress.py', 'tools/build_cache.py',
                          'tools/unit_tree.py', 'tools/progress_line.py', 'tools/cache_provenance.py',
                          'tools/resource_plan.py', 'tools/pool_status.py', 'tools/stage_watch.py',
                          'tools/build_digest.py', 'tools/code_key.py',
                          # loaded only by the cache key code (BUILD-REUSE-RC1-RECORDS-REFUSED-48)
                          'tools/chim_compat.py',
                          # what a stage key counts of an engine C file (BUILD-STAGE-KEY-ENGINE-HEADERS-54)
                          'tools/engine_facts.py'})
        tools = self.repository / 'tools'
        (tools / 'build_progress.py').write_text('def show(text):\n    print(text)\n')
        (tools / 'build_profile.py').write_text('from build_progress import show\ndef instrument(stage):\n    show(stage)\n')
        (tools / 'stage_a.py').write_text(STAGE_A.replace('def main():', 'import build_profile\nbuild_profile.instrument("a")\n'
                                                          'def main():'))
        first = self.fingerprints()
        python, _, _ = build_cache.SourceIndex(self.repository).closure(tools / 'stage_a.py')
        self.assertFalse(python & build_cache.INSTRUMENTATION_MODULES)
        (tools / 'build_progress.py').write_text('def show(text):\n    print("[progress]", text)\n')
        (tools / 'build_profile.py').write_text('from build_progress import show\nimport unrelated\ndef instrument(stage):\n'
                                                '    show(stage)\n')
        self.assertEqual(first, self.fingerprints())
        (tools / 'helper.py').write_text(HELPER + 'CONVERTER_EDIT = 1\n')
        self.assertNotEqual(first['alpha'], self.fingerprints()['alpha'])
        # On this repository: a profiler edit keeps every converter's fingerprint.
        index = build_cache.SourceIndex()
        scripts = [ROOT / 'tools' / name for name in ('prepare_world_regions.py', 'prepare_mesh_bsp.py', 'prepare_music.py')]
        before = [index.digest(script) for script in scripts]
        for module in build_cache.INSTRUMENTATION_MODULES:
            if module in index.files:
                index.files[module] = 'edited'
        self.assertEqual(before, [index.digest(script) for script in scripts])

    def test_progress_line_edit_keeps_every_stage_key(self):
        """tools/progress_line.py only prints: an edit keeps the fingerprint of every tool that prints with it
        (stair walk, hidden-surface cull, CHIM build, the image step)."""
        index = build_cache.SourceIndex()
        scripts = [ROOT / 'tools' / name for name in ('stair_walk.py', 'hidden_surface_build.py', 'chim/build.py',
                                                     'build_aga.py')]
        before = [index.digest(script) for script in scripts]
        index.files['tools/progress_line.py'] = 'edited'
        self.assertEqual(before, [index.digest(script) for script in scripts])
        python, _, _ = index.closure(scripts[0])
        self.assertNotIn('tools/progress_line.py', python)   # never in a closure, so never in a key

    def test_real_closures_leave_unrelated_tools_out(self):
        """Editing a tool a stage cannot reach keeps its fingerprint (measured on this repository)."""
        index = build_cache.SourceIndex(scope='symbols')  # whole files: an edit is a changed hash
        media = ROOT / 'tools' / 'prepare_media_assets.py'
        python, data, uncertain = index.closure(media)
        self.assertFalse(uncertain)
        for unrelated in ('tools/build_aga.py', 'tools/prepare_world_regions.py', 'tools/mesh_geometry.py',
                          'tools/stair_walk.py', 'tools/project_version.py'):
            self.assertNotIn(unrelated, python)
        self.assertFalse([path for path in data if path.startswith(('engine/', 'docs/', 'config/'))], data)
        before = index.digest(media)
        index.files['tools/build_aga.py'] = 'edited'
        index.files['tools/mesh_geometry.py'] = 'edited'
        self.assertEqual(before, index.digest(media))
        self.assertNotEqual(index.digest(ROOT / 'tools' / 'prepare_mesh_bsp.py'),
                            build_cache.SourceIndex(scope='symbols').digest(ROOT / 'tools' / 'prepare_mesh_bsp.py'))

    def test_moved_workspace_and_checkout_keep_fingerprints(self):
        """BUILD-CACHE-ABSOLUTE-PATHS-33: fingerprints hold content, not locations."""
        def prints(base, captions_text='[1]'):
            repository, data = base / 'repo', base / 'data'
            if not repository.exists():
                shutil.copytree(self.repository, repository)
                data.mkdir()
                (base / 'bin').mkdir()
                (base / 'bin' / 'qbsp').write_text('tool')
            (base / 'captions.json').write_text(captions_text)
            run = base / 'workspace' / 'build' / 'dev-a'
            steps = steps_for(repository, run, data)
            steps[0] = (steps[0][0], steps[0][1] + ['--qbsp', str(base / 'bin' / 'qbsp'), '--bindir', str(base / 'bin'),
                                                    '--cache', str(base / 'workspace' / 'cache' / 'models'),
                                                    '--intro-captions', str(base / 'captions.json')])
            meta = dict(metadata(), data_files=str(data), tools={'qbsp': str(base / 'bin' / 'qbsp')},
                        tool_sha256={'qbsp': 'same'})
            (base / 'workspace' / 'cache' / 'models').mkdir(parents=True, exist_ok=True)
            return build_cache.fingerprint_steps(steps, run, meta, build_cache.SourceIndex(repository))[:2]
        first, components = prints(self.root / 'one')
        second, _ = prints(self.root / 'elsewhere' / 'two')
        self.assertEqual(first, second)
        command = components['alpha']['command']
        self.assertIn('{REPO}/tools/stage_a.py', command)
        self.assertIn('{DATA}', command)
        self.assertIn('{TOOL:qbsp}', command)
        self.assertIn('{TOOLDIR:qbsp}', command)
        self.assertIn('{WORKSPACE}/cache/models', command)
        self.assertIn('{EXTERNAL}', command)
        self.assertFalse([part for part in json.dumps(components) .split('"') if str(self.root) in part])
        # Content still counts.
        self.assertNotEqual(first['alpha'], prints(self.root / 'one', '[2]')[0]['alpha'])

    def test_functions_a_stage_never_reaches_do_not_count(self):
        """BUILD-CACHE-OVERBROAD-33: scope 'units' hashes a module's import-time code and the functions a stage
        reaches; an edit elsewhere in a module every stage imports keeps every fingerprint."""
        helper = self.repository / 'tools' / 'helper.py'
        first, whole = self.fingerprints(), self.fingerprints(scope='symbols')
        helper.write_text(HELPER.replace('return heavy.VALUE', 'return heavy.VALUE + 1'))
        self.assertEqual(first, self.fingerprints())                       # unused() is never reached
        self.assertNotEqual(whole['alpha'], self.fingerprints(scope='symbols')['alpha'])  # whole files: still selectable
        helper.write_text(HELPER.replace("name + ':'", "name + '='"))
        self.assertNotEqual(first['alpha'], self.fingerprints()['alpha'])  # payload() is reached
        self.assertNotEqual(first['beta'], self.fingerprints()['beta'])
        helper.write_text(HELPER + 'EXTRA = 1\n')
        self.assertNotEqual(first['alpha'], self.fingerprints()['alpha'])  # import-time code always counts
        helper.write_text(HELPER.replace('def unused():', 'def unused(value=print(1)):'))
        self.assertNotEqual(first['alpha'], self.fingerprints()['alpha'])  # default values run on import
        helper.write_text(HELPER)
        self.assertEqual(first, self.fingerprints())
        index = build_cache.SourceIndex(self.repository)
        reached = index.reached_units(self.repository / 'tools' / 'stage_a.py')['tools/helper.py']
        self.assertIn('payload', reached)
        self.assertNotIn('unused', reached)
        # explain names the file that changed
        steps = steps_for(self.repository, self.root / 'run', self.data)
        _, before, _, _ = build_cache.fingerprint_steps(steps, self.root / 'run', metadata(), index)
        helper.write_text(HELPER.replace("name + ':'", "name + '='"))
        _, after, _, _ = build_cache.fingerprint_steps(steps, self.root / 'run', metadata(),
                                                       build_cache.SourceIndex(self.repository))
        self.assertEqual(build_cache.explain(before['alpha'], after['alpha']), ['sources (tools/helper.py)'])

    def test_registry_named_files_and_whole_path_chains(self):
        """BUILD-CACHE-OVERBROAD-33: ROOT / 'config' / row['config'] counts the files the registry rows name,
        and ROOT / 'config' / NAME one file, not the whole config folder."""
        index = build_cache.SourceIndex(self.repository)
        stage = self.repository / 'tools' / 'stage_g.py'
        _, data, uncertain = index.closure(stage)
        self.assertFalse(uncertain)
        self.assertEqual(data, {'config/registry.json', 'config/town_a.json'})
        _, wide, _ = build_cache.SourceIndex(self.repository, scope='symbols').closure(stage)
        self.assertIn('config/release.json', wide)                     # the earlier rule: the whole folder
        steps = [('gee', [sys.executable, str(stage), '--out', str(self.root / 'run' / 'gee')])]
        first = self.fingerprints(steps=steps)
        (self.repository / 'config' / 'release.json').write_text('{"features": [1]}')
        (self.repository / 'config' / 'town_b.json').write_text('{"name": "Vivec!"}')
        self.assertEqual(first, self.fingerprints(steps=steps))        # files no row names
        (self.repository / 'config' / 'town_a.json').write_text('{"name": "Balmora!"}')
        self.assertNotEqual(first, self.fingerprints(steps=steps))     # a named town file
        (self.repository / 'config' / 'town_a.json').write_text('{"name": "Balmora"}')
        (self.repository / 'config' / 'registry.json').write_text('[{"config": "town_a.json"}, {"config": "town_b.json"}]')
        second = self.fingerprints(steps=steps)
        self.assertNotEqual(first, second)                             # the registry itself
        _, data, _ = build_cache.SourceIndex(self.repository).closure(stage)
        self.assertIn('config/town_b.json', data)                      # ... and the file it now names
        (self.repository / 'config' / 'town_b.json').write_text('{"name": "Vivec"}')
        self.assertNotEqual(second, self.fingerprints(steps=steps))

    def test_closure_and_explanations(self):
        index = build_cache.SourceIndex(self.repository)
        python, data, uncertain = index.closure(self.repository / 'tools' / 'stage_a.py')
        self.assertEqual(python, {'tools/stage_a.py', 'tools/helper.py'})
        self.assertEqual(data, {'config/settings.json'})
        self.assertFalse(uncertain)
        self.assertNotIn('docs/NOTES.md', index.files)
        old = {'command': ['x'], 'sources': {'digest': '1'}, 'dependencies': {'a': '1', 'b': '2'}}
        new = {'command': ['x'], 'sources': {'digest': '2'}, 'dependencies': {'a': '1', 'b': '3'}}
        self.assertEqual(build_cache.explain(old, new), ['dependency b', 'sources'])
        # a name that joined IGNORED_ENV after the old run recorded it: no change of the stage's own inputs
        old = {'command': ['x'], 'environment': {'AMIWIND_LOCAL_UTC_OFFSET': '+0300', 'AMIWIND_LAVA': 'on'}}
        self.assertEqual(build_cache.explain(old, {'command': ['x'], 'environment': {'AMIWIND_LAVA': 'on'}}), [])
        self.assertEqual(build_cache.explain(old, {'command': ['x'], 'environment': {'AMIWIND_LAVA': 'off'}}),
                         ['environment'])

    def stage3(self, name, text):
        """(script, digest function) of a stage script NAME in form 3 (the stage keys)."""
        script = self.repository / 'tools' / name
        script.write_text(text)

        def digest():
            return build_cache.SourceIndex(self.repository, top_format=3).digest(script)[0]
        return script, digest

    def test_python_files_read_by_a_folder_glob_are_in_the_key(self):
        # BUILD-MWSCRIPT-KEY-UNDERDECLARED-48: prepare_mwscript.compiler_identity hashes every tools/mwscript/*.py,
        # measure.py too, which the stage never imports; data files of a folder never counted .py files.
        package = self.repository / 'tools' / 'compiler'
        package.mkdir()
        (package / '__init__.py').write_text('')
        (package / 'parse.py').write_text('def parse():\n    return 1\n\n\ndef spare():\n    return 3\n')
        (package / 'measure.py').write_text('def measure():\n    return 2\n')
        script, digest = self.stage3('stage_glob.py', (
            'import hashlib\nfrom pathlib import Path\nfrom compiler.parse import parse\n'
            "ROOT = Path(__file__).resolve().parents[1]\n\n\ndef identity():\n    h = hashlib.sha256()\n"
            "    for path in sorted((ROOT / 'tools' / 'compiler').glob('*.py')):\n        h.update(path.read_bytes())\n"
            '    return h.hexdigest()\n\n\nprint(identity(), parse())\n'))
        python, data, uncertain = build_cache.SourceIndex(self.repository, top_format=3).closure(script)
        self.assertFalse(uncertain)
        self.assertIn('tools/compiler/measure.py', data)
        self.assertNotIn('tools/compiler/measure.py', build_cache.SourceIndex(self.repository, top_format=2).closure(script)[1])
        first = digest()
        (package / 'measure.py').write_text('def measure():\n    return 22\n')
        self.assertNotEqual(first, digest())
        second = digest()
        # read as bytes: the whole file counts, also the function the stage never runs
        (package / 'parse.py').write_text('def parse():\n    return 1\n\n\ndef spare():\n    return 4\n')
        self.assertNotEqual(second, digest())

    def test_code_handed_to_a_cache_key_is_in_the_key(self):
        # BUILD-ROOM-BATCHES-KEY-UNDERDECLARED-48: the room stage keyed its resident bakes with
        # UnitCache.open(..., __file__) of prepare_area.py, whose key reads that tool's whole script reach.
        tools = self.repository / 'tools'
        (tools / 'deep.py').write_text("import json\nfrom pathlib import Path\n\n\ndef table():\n"
                                       "    return json.loads((Path(__file__).resolve().parents[1] / 'config' / 'deep.json').read_text())\n")
        (self.repository / 'config' / 'deep.json').write_text('{"a": 1}')
        (tools / 'area_tool.py').write_text(
            'from pathlib import Path\n\n\ndef resident_unit():\n    from pass_cache import UnitCache\n'
            "    return UnitCache.open('resident', {}, __file__)\n\n\ndef worker_unit():\n"
            "    from pass_cache import PassCache\n    return PassCache.open('w', {}, (__file__, 'work'))\n\n\n"
            'def work():\n    return 1\n\n\n'
            "if __name__ == '__main__':\n    import deep\n    print(deep.table())\n")
        script, digest = self.stage3('stage_keyed.py', 'from area_tool import resident_unit\nresident_unit()\n')
        index = build_cache.SourceIndex(self.repository, top_format=3)
        python, data, _ = index.closure(script)
        # the keyed script's main reach, by the units it runs (BUILD-KEY-KEYED-REACH-WHOLE-51), as the cache key
        # itself hashes it (pass_cache.source_digest: index.digest)
        self.assertIn('tools/deep.py', python)
        self.assertNotIn('tools/deep.py', data)
        self.assertIn('table', index.reached_units(script)['tools/deep.py'])
        self.assertIn('config/deep.json', data)
        old = build_cache.SourceIndex(self.repository, top_format=2).closure(script)
        self.assertNotIn('tools/deep.py', old[0] | old[1])
        first = digest()
        (self.repository / 'config' / 'deep.json').write_text('{"a": 2}')
        self.assertNotEqual(first, digest())
        second = digest()
        # a helper added to the keyed code's module keeps the key (v0.0.50: map_files.town_map_present rebuilt the
        # CHIM world); an edit of a function the keyed reach runs changes it
        deep = (tools / 'deep.py').read_text()
        (tools / 'deep.py').write_text(deep + '\n\ndef helper():\n    return 2\n')
        self.assertEqual(second, digest())
        (tools / 'deep.py').write_text(deep.replace('    return json.loads', '    edited = 1\n    return json.loads'))
        self.assertNotEqual(second, digest())
        # (module, function): only that function's reach
        script, _ = self.stage3('stage_keyed2.py', 'from area_tool import worker_unit\nworker_unit()\n')
        python, data, _ = build_cache.SourceIndex(self.repository, top_format=3).closure(script)
        self.assertNotIn('tools/deep.py', python | data)

    def test_a_method_a_stage_never_reaches_keeps_its_key(self):
        # BUILD-STAGE-KEY-WHOLE-CLASS-48: commit 62827968 edited one method of actor_grounding._Fitter (_scene); the
        # class was import-time code of its module, so every stage importing the module was rekeyed.
        tools = self.repository / 'tools'
        fitter = ('import json\n\n\nclass Fitter:\n    """Support fitting."""\n    LIMIT = 4\n\n'
                  '    def __init__(self, maps):\n        self.maps = maps\n\n'
                  '    def scene(self, name):\n        return json.dumps(name)\n\n'
                  '    @staticmethod\n    def contact(s, point):\n        return s + point\n\n\n'
                  'def state(identifier):\n    return identifier\n')
        (tools / 'grounding.py').write_text(fitter)
        static, static_digest = self.stage3('stage_static.py', 'from grounding import Fitter, state\n'
                                                                'print(Fitter.contact(1, 2), state(3))\n')
        whole, whole_digest = self.stage3('stage_whole.py', 'from grounding import Fitter\nprint(Fitter(1).scene(2))\n')
        other, other_digest = self.stage3('stage_other.py', 'from grounding import state\nprint(state(3))\n')
        reached = build_cache.SourceIndex(self.repository, top_format=3).reached_units(static)['tools/grounding.py']
        self.assertEqual(reached, {'<top>', 'Fitter', 'Fitter.contact', 'state'})
        first = (static_digest(), whole_digest(), other_digest())
        two = build_cache.SourceIndex(self.repository, top_format=2).digest(other)[0]
        (tools / 'grounding.py').write_text(fitter.replace('json.dumps(name)', "json.dumps(name) + '!'"))
        second = (static_digest(), whole_digest(), other_digest())
        self.assertEqual(second[0], first[0])                # Fitter.contact only
        self.assertNotEqual(second[1], first[1])             # an instance: every method
        self.assertEqual(second[2], first[2])                # the class is not named at all
        self.assertNotEqual(two, build_cache.SourceIndex(self.repository, top_format=2).digest(other)[0])  # form 2
        (tools / 'grounding.py').write_text(fitter.replace('s + point', 's - point'))
        self.assertNotEqual(static_digest(), first[0])       # the static method it calls
        # a class that registers itself or runs code on its definition stays import-time code
        (tools / 'grounding.py').write_text(fitter.replace('    LIMIT = 4\n', '    LIMIT = len(json.dumps(4))\n'))
        reached = build_cache.SourceIndex(self.repository, top_format=3).reached_units(other)['tools/grounding.py']
        self.assertNotIn('Fitter', reached)
        self.assertNotEqual(other_digest(), first[2])

    def test_stage_keys_of_the_older_form_are_compared_in_that_form(self):
        # A reuse source keyed in form 2 is compared in form 2: the change of form rebuilds nothing.
        (self.repository / 'tools' / 'grounding.py').write_text(
            'class Fitter:\n    def scene(self):\n        return 1\n\n\ndef state():\n    return 2\n')
        script, _ = self.stage3('stage_form.py', 'from grounding import state\nprint(state())\n')
        steps = [('form', [sys.executable, str(script), '--out', str(self.root / 'run' / 'form')])]
        run = self.root / 'run'
        _, old, _, _ = build_cache.fingerprint_steps(steps, run, metadata(),
                                                     build_cache.SourceIndex(self.repository, top_format=2))
        _, new, _, _ = build_cache.fingerprint_steps(steps, run, metadata(),
                                                     build_cache.SourceIndex(self.repository, top_format=3))
        self.assertEqual(build_cache.source_format(old['form']), 2)
        self.assertEqual(build_cache.source_format(new['form']), 3)
        self.assertNotEqual(old['form']['sources'], new['form']['sources'])
        self.assertEqual(build_cache.explain(old['form'], build_cache.comparable(old['form'], new['form'], run, 'form')),
                         [])
        (self.repository / 'tools' / 'grounding.py').write_text(
            'class Fitter:\n    def scene(self):\n        return 3\n\n\ndef state():\n    return 2\n')
        _, edited, _, _ = build_cache.fingerprint_steps(steps, run, metadata(),
                                                        build_cache.SourceIndex(self.repository, top_format=3))
        self.assertEqual(edited['form']['sources'], new['form']['sources'])     # form 3: unchanged
        self.assertEqual(build_cache.explain(old['form'], build_cache.comparable(old['form'], edited['form'], run, 'form')),
                         ['sources (tools/grounding.py)'])                       # form 2 sees the edit

    def test_real_stage_closures_leave_engine_sources_to_the_engine_and_image(self):
        """An engine C edit must not invalidate the conversion stages (measured on this repository)."""
        index = build_cache.SourceIndex()
        for script in ('prepare_world_scenery.py', 'prepare_world_regions.py', 'prepare_scenery.py', 'prepare_music.py'):
            python, data, uncertain = index.closure(ROOT / 'tools' / script)
            self.assertFalse(uncertain, script)
            self.assertIn('tools/' + script, python)
            self.assertFalse([path for path in data if path.startswith('engine/aga/src/')], script)
        python, data, _ = index.closure(ROOT / 'tools' / 'build_aga.py')
        self.assertTrue([path for path in data if path.startswith('engine/aga/src/')])
        self.assertIn('tools/optimize_world_maps.py', python)   # imported inside a function


# A unit that writes command lines naming a script it never runs (a run plan), and the script, whose import-time code
# runs exec (so a closure that follows it as a run is uncertain).
PLANS = '''
def commands(name):
    return [' '.join(['python3', 'tools/runner.py', '--macro', name])]
'''
PLANS_TOP = '''
ROOT = 'repo'
class Plans:
    def __init__(self, root=ROOT):
        self.root = root
    def commands(self, name):
        return [' '.join(['python3', 'tools/runner.py', '--macro', name])]
def commands(name):
    return Plans().commands(name)
'''
RUNNER = '''
exec('VALUE = 1')
'''
STAGE_PLAN = '''
from plans import commands
print(commands('x'))
'''


HASHED = '''import hashlib
from multiprocessing import get_context
from pathlib import Path
from helper import value

ROOT = Path('.')
FILES = ('tools/hashed.py', 'tools/runner.py', 'tools/helper.py', 'src/mwad/masters.py')


def key(root=ROOT):
    h = hashlib.sha256()
    for name in FILES:
        p = Path(root) / name
        h.update(name.encode() + b'\\0' + (hashlib.sha256(p.read_bytes()).digest() if p.is_file() else b'-'))
    return h.digest()


if __name__ == '__main__':
    print(key('.'), value(), get_context())
'''


class HashedListTests(unittest.TestCase):
    """HASHED_LISTS: the files of a list that its module only hashes count whole in a stage key, and none is followed as a
    run (GAME-MAP-KEY-FOLLOWS-CLI-DEFAULT-77: the game map's list named tools/world_mechanisms.py, whose main() took
    docs/mwscript-features.json into the map stage's key)."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repository = Path(self.temp.name) / 'repo'
        make_repository(self.repository)
        for name, text in (('hashed.py', HASHED), ('runner.py', RUNNER), ('helper.py', 'def value():\n    return 1\n')):
            (self.repository / 'tools' / name).write_text(text)
        self.script = self.repository / 'tools' / 'hashed.py'
        self.reader = self.repository / 'src' / 'mwad' / 'masters.py'       # a content-keyed reader
        self.reader.parent.mkdir(parents=True, exist_ok=True)
        self.reader.write_text('def merged():\n    return 1\n')

    def tearDown(self):
        self.temp.cleanup()

    def index(self, form=None):
        return build_cache.SourceIndex(self.repository, top_format=form or build_cache.STAGE_TOP_FORMAT)

    def declared(self):
        return patch.object(build_cache, 'HASHED_LISTS', frozenset({('tools/hashed.py', 'FILES')}))

    def test_an_undeclared_list_is_followed_as_runs(self):
        python, _, uncertain = self.index().closure(self.script)
        self.assertIn('tools/runner.py', python)
        self.assertTrue(uncertain)

    def test_a_declared_list_counts_its_files_whole_and_runs_none(self):
        with self.declared():
            python, data, uncertain = self.index().closure(self.script)
            before, _ = self.index().selection(self.script)
            (self.repository / 'tools/runner.py').write_text(RUNNER + '# a comment\n')
            after, _ = self.index().selection(self.script)
            (self.repository / 'tools/helper.py').write_text('def value():\n    return 1\n\n\ndef other():\n    return 2\n')
            helper, _ = self.index().selection(self.script)
        self.assertNotIn('tools/runner.py', python)
        self.assertIn('tools/helper.py', python)                # a real import is followed as before
        self.assertFalse(uncertain)
        self.assertLessEqual({'tools/runner.py', 'tools/helper.py', 'tools/hashed.py'}, data)
        self.assertNotEqual(before, after)                      # every byte of a hashed file counts, as in the list's hash
        self.assertNotEqual(after, helper)                      # of an imported one too, beyond the function it reaches

    def test_a_content_keyed_reader_in_the_list_counts_by_its_bytes(self):
        """The list's own hash holds the reader's bytes, so the stage's key does: as its fixed text alone an edit of it kept
        the key while the product's own key moved, and the old product was reused."""
        self.assertIn('src/mwad/masters.py', build_cache.CONTENT_KEYED_READERS)
        with self.declared():
            before, _ = self.index().selection(self.script)
            self.reader.write_text(self.reader.read_text() + '# a comment\n')
            index = self.index()
            after, _ = index.selection(self.script)
            self.assertEqual({path: index.files[path] for path in index.hashed_files(self.script)},
                             {path: after[path] for path in ('tools/hashed.py', 'tools/runner.py', 'tools/helper.py',
                                                             'src/mwad/masters.py')})
        self.assertNotEqual(before, after)
        self.assertEqual({path for path in after if after[path] != before.get(path)}, {'src/mwad/masters.py'})
        self.assertNotIn(build_cache.CONTENT_KEYED_READERS['src/mwad/masters.py'], after.values())

    def test_a_list_put_to_another_use_is_followed_again(self):
        update = 'h.update(name.encode()'
        self.assertEqual(HASHED.count(update), 1)
        variants = {
            'other bytes': HASHED.replace('p.read_bytes()', 'open(p).read()'),
            'a name beside the digest': HASHED.replace('return h.digest()', 'return (h.digest(), name)'),
            'a nested function': HASHED.replace('    return h.digest()', '    def last():\n        return name\n    return last'),
            'a call under a hash call\'s name': HASHED.replace('    h = hashlib.sha256()', '    h = hashlib.sha256()\n    update = get_context')
            .replace(update, 'update(name);' + update),
            'a call with the name': HASHED.replace(update, 'get_context(name);' + update),
            'another reader': HASHED + '\n\ndef run():\n    return [get_context(n) for n in FILES]\n',
            'an alias': HASHED + '\nCOPY = FILES\n',
            'a second binding': HASHED + "\nFILES = ('tools/runner.py',)\n",
            'an addition': HASHED + "\nFILES += ('tools/runner.py',)\n",
            'a binding in a function': HASHED + "\n\ndef put():\n    global FILES\n    FILES = ()\n",
            'its name as text': HASHED + "\nCOPY = getattr(__import__('hashed'), 'FILES')\n",
            'an attribute': HASHED + '\nimport hashed\nCOPY = hashed.FILES\n',
            'names by text': HASHED + "\nCOPY = globals()\n",
            'a star import': HASHED + '\nfrom helper import *\n',
            'another hashlib': HASHED + '\nimport helper as hashlib\n',
            'another Path': HASHED + '\n\ndef Path(name):\n    return name\n',
            'another sha256': HASHED + '\nhashlib.sha256 = value\n',
            'hashlib twice and no Path': HASHED.replace('from pathlib import Path', 'import hashlib'),
            'the rest of a match': HASHED + '\nmatch {}:\n    case {**FILES}:\n        pass\n',
            'the rest of a match, a call\'s name': HASHED + '\nmatch {}:\n    case {**hashlib}:\n        pass\n',
            'a decorated reader': HASHED.replace('def key(', '@value\ndef key('),
            'a computed list': HASHED.replace("'src/mwad/masters.py')", "'src/mwad/masters.py', str(value()))"),
        }
        for what, text in variants.items():
            with self.subTest(what):
                self.assertNotEqual(text, HASHED)
                compile(text, what, 'exec')
                self.assertFalse(build_cache.hashes_only(text, 'FILES'))
                self.script.write_text(text)
                with self.declared():
                    python, _, _ = self.index().closure(self.script)
                    self.assertEqual(self.index().hashed_files(self.script), set())
                self.assertIn('tools/runner.py', python)
        self.assertTrue(build_cache.hashes_only(HASHED, 'FILES'))

    def test_the_unit_keys_keep_their_reach(self):
        with self.declared():
            python, _, _ = self.index(2).closure(self.script)
        self.assertIn('tools/runner.py', python)

    def test_the_game_map(self):
        """The map stage's key: the page's data is not in it, every file of the map's own key is, whole; the tool run by
        itself still reads the page's data."""
        import game_map
        for path, unit in build_cache.HASHED_LISTS:
            self.assertTrue(build_cache.hashes_only((ROOT / path).read_text(encoding='utf-8'), unit), path)
        index = build_cache.SourceIndex(top_format=build_cache.STAGE_TOP_FORMAT)
        python, data, uncertain = index.closure(ROOT / 'tools/game_map.py')
        self.assertFalse(uncertain)
        self.assertNotIn('docs/mwscript-features.json', data)
        self.assertLessEqual(set(game_map.CODE), data)
        # each by its bytes, as code_digest has it, the two content-keyed readers too
        selected, _ = index.selection(ROOT / 'tools/game_map.py')
        self.assertLessEqual({'src/mwad/masters.py', 'src/mwad/archives.py'}, set(game_map.CODE))
        self.assertEqual({path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in game_map.CODE},
                         {path: selected.get(path) for path in game_map.CODE})
        # and no other module of the repository reads the list: hashes_only sees its own module only
        for path in index.files:
            if path.endswith('.py') and path != 'tools/game_map.py' and not path.startswith('tests/'):
                text = (ROOT / path).read_text(encoding='utf-8', errors='replace')
                if 'game_map' in text:
                    self.assertNotRegex(text, r'\bgame_map\.CODE\b|import[^\n]*\bCODE\b', path)
        self.assertIn('tools/world_mechanisms.py', python)      # imported by the map: followed as an import
        self.assertNotIn('main', index.reached_units(ROOT / 'tools/game_map.py')['tools/world_mechanisms.py'])
        self.assertIn('docs/mwscript-features.json', index.closure(ROOT / 'tools/world_mechanisms.py')[1])


class ScriptLabelTests(unittest.TestCase):
    """RUN_PLAN_LABELS: a declared unit names scripts only as the text of the command lines it writes, so the closure does
    not follow them as runs, while its module cannot start a process (runs_no_files). Origin: the image step reached the
    macro library's run plans, which name tools/engine_smoke.py, and every stage of tools/build_aga.py read every file
    and every setting (the v0.0.76-dev3 line, gate 18213)."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repository = Path(self.temp.name) / 'repo'
        make_repository(self.repository)
        for name, text in (('plans.py', PLANS), ('runner.py', RUNNER), ('stage_plan.py', STAGE_PLAN)):
            (self.repository / 'tools' / name).write_text(text)

    def tearDown(self):
        self.temp.cleanup()

    def closure(self):
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        script = self.repository / 'tools' / 'stage_plan.py'
        python, _, uncertain = index.closure(script)
        return python, uncertain, index.environment_names(script)

    def test_an_undeclared_script_name_is_followed_as_a_run(self):
        python, uncertain, names = self.closure()
        self.assertIn('tools/runner.py', python)
        self.assertTrue(uncertain)
        self.assertEqual(names, {build_cache.ENV_ANY})

    def test_a_declared_label_is_not_followed(self):
        with patch.object(build_cache, 'RUN_PLAN_LABELS', frozenset({('tools/plans.py', 'commands')})):
            python, uncertain, names = self.closure()
        self.assertIn('tools/plans.py', python)            # the unit's own code still counts
        self.assertNotIn('tools/runner.py', python)
        self.assertFalse(uncertain)
        self.assertNotIn(build_cache.ENV_ANY, names)

    def test_a_declared_import_time_label_is_not_followed(self):
        """A class whose __init__ default is no literal is import-time code (<top>), as the macro library's Library."""
        (self.repository / 'tools' / 'plans.py').write_text(PLANS_TOP)
        python, uncertain, _ = self.closure()
        self.assertIn('tools/runner.py', python)
        self.assertTrue(uncertain)
        with patch.object(build_cache, 'RUN_PLAN_LABELS', frozenset({('tools/plans.py', '<top>')})):
            python, uncertain, _ = self.closure()
        self.assertNotIn('tools/runner.py', python)
        self.assertFalse(uncertain)

    def test_a_label_in_a_module_that_can_run_a_file_is_followed_again(self):
        for text in ('import subprocess\n' + PLANS, PLANS + 'import sys\nRUN = sys.executable\n'):
            (self.repository / 'tools' / 'plans.py').write_text(text)
            with patch.object(build_cache, 'RUN_PLAN_LABELS', frozenset({('tools/plans.py', 'commands')})):
                python, uncertain, _ = self.closure()
            self.assertIn('tools/runner.py', python, text)
            self.assertTrue(uncertain, text)

    def test_the_declared_units_exist_name_scripts_and_run_nothing(self):
        """Each entry is a unit of its module that names a repository script, in the stage form or in form 1 (where a
        class is import-time code), in a module that runs no file; a renamed unit or a module that gains a process call
        fails here, not as an over-wide or under-declared key."""
        forms = [build_cache.SourceIndex(top_format=build_cache.STAGE_TOP_FORMAT), build_cache.SourceIndex()]

        def named(index, path, unit):
            facts = index._module_symbols(path)['units'].get(unit)
            return {text for text, _ in (facts or {}).get('constants') or ()
                    if isinstance(text, str) and text.endswith('.py') and (ROOT / text).is_file()}
        for path, unit in sorted(build_cache.RUN_PLAN_LABELS):
            self.assertTrue(any(named(index, path, unit) for index in forms), (path, unit))
            self.assertTrue(build_cache.runs_no_files((ROOT / path).read_text(encoding='utf-8')), path)
        # the reason of the macro library's entries: its Library's run plan writes the harness's command, a unit of
        # its own in the stage form and import-time code in form 1
        self.assertIn('tools/engine_smoke.py', named(forms[0], 'tools/macro_library.py', 'Library._plan'))
        self.assertIn('tools/engine_smoke.py', named(forms[1], 'tools/macro_library.py', '<top>'))

    def test_the_image_step_reads_the_library_as_the_catalogue_does(self):
        """BUILD-AGA-KEY-UNCERTAIN-SCRIPT-CATALOGUE-76: the image step (tools/build_aga.py stage_script_catalogue)
        reads the macro library through CatalogueLibrary, so its stage key (the stage form) reaches none of the
        library's rules that read the register and the feature rows, and of the docs only the walked-cells list."""
        index = build_cache.SourceIndex(top_format=build_cache.STAGE_TOP_FORMAT)
        script = ROOT / 'tools' / 'build_aga.py'
        python, data, uncertain = index.closure(script)
        self.assertFalse(uncertain)
        self.assertEqual(sorted(path for path in set(python) | set(data) if path.startswith('docs/')),
                         ['docs/trackers/checked.json'])
        units = index.reached_units(script)['tools/macro_library.py']
        self.assertIn('CatalogueLibrary', units)
        self.assertIn('catalogue_problems', units)
        self.assertFalse({unit for unit in units if unit == 'Library' or unit.startswith('Library.')}, units)
        for path in ('tools/complete_game.py', 'tools/bug_register.py', 'tools/engine_smoke.py', 'tools/lookbook.py'):
            self.assertNotIn(path, python)


class ReuseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / 'repo'
        self.data = self.root / 'data'
        self.data.mkdir()
        make_repository(self.repository)

    def tearDown(self):
        self.temp.cleanup()

    def build(self, name, reuse_from=None, parallel=False, mode='copy', pool=None, forced=()):
        run = self.root / 'workspace' / name
        index = build_cache.SourceIndex(self.repository)
        meta = metadata()
        meta['compiler_jobs'] = 2 if parallel else 1
        meta['runtime_version'] = '0.0.0-dev1'
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            steps = build_cache.prepare(steps_for(self.repository, run, self.data), run, meta, reuse_from, mode, index,
                                        pool=pool, forced=forced)
            if parallel:
                execute_parallel(steps, run, meta, self.repository)
            else:
                build.execute(steps, run, meta)
        state = json.loads((run / 'build-state.json').read_text())
        return run, state, output.getvalue()

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_forced_stage_runs_again_and_the_stages_after_it_follow_their_keys(self):
        # --rebuild-stage (docs/BUILD_CACHE.md): the forced stage writes the same outputs, so the stages after it
        # are reused; nothing else runs.
        first, _, _ = self.build('first')
        second, state, _ = self.build('second', reuse_from=first, forced=['alpha'])
        cache = state['stage_cache']
        self.assertEqual(cache['forced'], ['alpha'])
        self.assertEqual(cache['not_reused']['alpha'], build_cache.FORCED_REASON)
        reused = sorted(name for name, row in cache['reused'].items() if not row.get('refused'))
        self.assertEqual(reused, ['beta', 'delta', 'gamma'])
        for name in ('beta', 'gamma', 'delta'):
            self.assertEqual(build_cache.load_manifest(second, name)['files'],
                             build_cache.load_manifest(first, name)['files'])

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_reused_outputs_are_byte_identical_to_a_fresh_build(self):
        first, state, _ = self.build('first')
        self.assertEqual(state['status'], 'passed')
        manifest = build_cache.load_manifest(first, 'alpha')
        self.assertEqual(set(manifest['files']), {'alpha/a.txt', 'alpha/deep/blob.bin', 'alpha/scratch.tmp'})
        self.assertEqual(build_cache.load_manifest(first, 'gamma')['deleted'], ['alpha/scratch.tmp'])
        second, state, printed = self.build('second', reuse_from=first)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'delta', 'gamma'])
        for entry in state['steps']:
            self.assertTrue(entry['reused'].startswith('reused (fingerprint '), entry)
            self.assertIn('build_cache.py', ' '.join(entry['command']))
        self.assertIn('reused  alpha', printed)
        self.assertIn('Reused stage alpha from', (second / 'logs' / '01-alpha.log').read_text())
        fresh, _, _ = self.build('fresh')
        self.assertEqual(tree(second), tree(fresh))
        self.assertEqual(tree(second), tree(first))
        self.assertFalse((second / 'alpha' / 'scratch.tmp').exists())
        self.assertEqual((second / 'alpha' / 'c.txt').read_text(), (fresh / 'alpha' / 'c.txt').read_text())
        profile = json.loads((second / 'build-profile.json').read_text())
        self.assertEqual([row['reused']['from'] for row in profile['stages']], [str(first)] * 4)
        # A reused run is itself a reuse source, also for the parallel scheduler.
        third, state, _ = self.build('third', reuse_from=second, parallel=True)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'delta', 'gamma'])
        self.assertEqual(tree(third), tree(fresh))

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_changed_stage_and_its_dependents_rebuild(self):
        first, _, _ = self.build('first')
        (self.repository / 'tools' / 'stage_d.py').write_text(STAGE_D.replace("'d:'", "'D:'"))
        second, state, _ = self.build('second', reuse_from=first)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'gamma'])
        self.assertIn('changed: sources', state['stage_cache']['not_reused']['delta'])
        self.assertEqual((second / 'delta' / 'd.txt').read_text(), 'D:b:one\na:one\n')
        # gamma deletes alpha's scratch file in place: when gamma rebuilds, alpha's version is
        # needed but no longer exists in the old run, so alpha rebuilds too; beta is reused once
        # alpha has written the same files again (BUILD-CACHE-NO-CUTOFF-33).
        (self.repository / 'tools' / 'stage_c.py').write_text(STAGE_C.replace("'c:'", "'C:'"))
        second, state, _ = self.build('second-c', reuse_from=first)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['beta'])
        reasons = state['stage_cache']['not_reused']
        self.assertIn('changed: ', reasons['gamma'])
        self.assertIn('alpha/scratch.tmp was replaced later', reasons['alpha'])
        self.assertFalse((second / 'profile' / 'reuse-fallback').exists())
        self.assertTrue((second / 'alpha' / 'c.txt').read_text().startswith('C:'))
        (self.repository / 'tools' / 'helper.py').write_text(HELPER.replace("':'", "'='"))
        third, state, _ = self.build('third', reuse_from=first)
        self.assertEqual(state['stage_cache']['reused'], {})
        self.assertIn('changed: sources', state['stage_cache']['not_reused']['alpha'])
        self.assertEqual((third / 'beta' / 'b.txt').read_text(), 'b=one\na=one\n')

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_damaged_old_outputs_are_never_copied(self):
        first, _, _ = self.build('first')
        (first / 'delta' / 'd.txt').write_text('tampered')
        second, state, _ = self.build('second', reuse_from=first)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'gamma'])
        self.assertIn('old output delta/d.txt changed or missing', state['stage_cache']['not_reused']['delta'])
        fresh, _, _ = self.build('fresh')
        self.assertEqual(tree(second), tree(fresh))
        self.assertFalse(list(second.rglob('*' + build_cache.TEMPORARY_SUFFIX)))

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_the_plan_is_the_same_on_any_number_of_threads(self):
        """BUILD-CHECK-ONE-CORE-66: the SHA-256 check of the earlier run's files runs on the cores the build may use
        (verify_threads); the plan, a damaged file included, is the one a single thread makes."""
        first, _, _ = self.build('first')
        (first / 'delta' / 'd.txt').write_text('tampered')
        run = self.root / 'workspace' / 'threads'
        (run / 'profile').mkdir(parents=True)
        index = build_cache.SourceIndex(self.repository)
        steps = steps_for(self.repository, run, self.data)
        fingerprints, components, problems, dependencies = build_cache.fingerprint_steps(steps, run, metadata(), index)
        answers = {}
        for threads in ('1', '3', '16'):
            with patch.dict(os.environ, {build_cache.VERIFY_THREADS_ENV: threads}):
                self.assertEqual(build_cache.verify_threads(), int(threads))
                answers[threads] = build_cache.plan_reuse(steps, fingerprints, dependencies, components, problems,
                                                          first)
        self.assertEqual(answers['3'], answers['1'])
        self.assertEqual(answers['16'], answers['1'])
        plans, reasons = answers['1']
        self.assertEqual(sorted(plans), ['alpha', 'beta', 'gamma'])
        self.assertIn('old output delta/d.txt changed or missing', reasons['delta'])

    @unittest.skipUnless(MANIFESTS and build_cache._fork_context() is not None, 'worker processes are forked (POSIX)')
    def test_the_plan_is_the_same_when_worker_processes_check_the_files(self):
        """BUILD-REUSE-VERIFY-UNDER-CORES-72 (v0.0.72-dev6: the chim stage's 205,966 files checked on about 1.5 of 24
        cores): many files are checked in worker processes; every file is still read and its SHA-256 compared, and
        the plan, a damaged file included, is the one a single thread makes."""
        first, _, _ = self.build('first')
        (first / 'delta' / 'd.txt').write_text('tampered')
        run = self.root / 'workspace' / 'processes'
        (run / 'profile').mkdir(parents=True)
        index = build_cache.SourceIndex(self.repository)
        steps = steps_for(self.repository, run, self.data)
        fingerprints, components, problems, dependencies = build_cache.fingerprint_steps(steps, run, metadata(), index)
        answers = {}
        for name, environment in (('thread', {build_cache.VERIFY_THREADS_ENV: '1', build_cache.HASH_PROCESSES_ENV: '0'}),
                                  ('processes', {build_cache.HASH_PROCESSES_ENV: '2'})):
            with patch.dict(os.environ, environment), patch.object(build_cache, 'HASH_PROCESS_MIN_FILES', 1), \
                    patch.object(build_cache, 'digest_paths', wraps=build_cache.digest_paths) as spy:
                answers[name] = build_cache.plan_reuse(steps, fingerprints, dependencies, components, problems, first)
                self.assertEqual(spy.called, name == 'processes', name)
        self.assertEqual(answers['processes'], answers['thread'])
        plans, reasons = answers['processes']
        self.assertEqual(sorted(plans), ['alpha', 'beta', 'gamma'])
        self.assertIn('old output delta/d.txt changed or missing', reasons['delta'])

    def test_verify_threads_follow_the_cores_this_process_may_use(self):
        import fingerprint_prefetch
        with patch.dict(os.environ, {build_cache.VERIFY_THREADS_ENV: ''}), \
                patch.object(fingerprint_prefetch, 'usable_cores', return_value=4):
            self.assertEqual(build_cache.verify_threads(), 8)          # a 4-core check container keeps its 8
        with patch.dict(os.environ, {build_cache.VERIFY_THREADS_ENV: ''}), \
                patch.object(fingerprint_prefetch, 'usable_cores', return_value=24):
            self.assertEqual(build_cache.verify_threads(), 24)         # the 24-core build: 24, not 8
        with patch.dict(os.environ, {build_cache.VERIFY_THREADS_ENV: ''}), \
                patch.object(fingerprint_prefetch, 'usable_cores', return_value=96):
            self.assertEqual(build_cache.verify_threads(), build_cache.VERIFY_THREADS_MAX)
        with patch.dict(os.environ, {build_cache.VERIFY_THREADS_ENV: '8'}):
            self.assertEqual(build_cache.verify_threads(), 8)           # the method before, by name

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_damage_found_while_copying_rebuilds_or_stops(self):
        first, _, _ = self.build('first')
        run = self.root / 'workspace' / 'manual'
        (run / 'profile').mkdir(parents=True)
        index = build_cache.SourceIndex(self.repository)
        steps = steps_for(self.repository, run, self.data)
        fingerprints, components, problems, dependencies = build_cache.fingerprint_steps(steps, run, metadata(), index)
        plans, _ = build_cache.plan_reuse(steps, fingerprints, dependencies, components, problems, first)
        self.assertEqual(plans['gamma']['rebuild_hazard'], ['alpha/scratch.tmp'])
        self.assertEqual(plans['delta']['rebuild_hazard_count'], 0)
        (run / 'profile' / build_cache.PLAN_NAME).write_text(json.dumps(plans))
        # The old run is damaged after planning: delta can still rebuild itself ...
        (first / 'delta' / 'd.txt').write_text('tampered')
        (run / 'beta').mkdir()
        (run / 'beta' / 'b.txt').write_text('b:one\na:one\n')
        target = run / 'delta'
        rebuild = [sys.executable, '-c',
                   'import sys; from pathlib import Path; p = Path(sys.argv[1]); p.mkdir(); (p / "d.txt").write_text("rebuilt")',
                   str(target)]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build_cache.apply_stage(run, 'delta', rebuild), 0)
        self.assertEqual((run / 'delta' / 'd.txt').read_text(), 'rebuilt')
        self.assertIn('SHA-256', (run / 'profile' / 'reuse-fallback' / 'delta.txt').read_text())
        self.assertFalse(list(run.rglob('*' + build_cache.TEMPORARY_SUFFIX)))
        # ... but gamma, whose replaced file alpha left out, must stop the build instead.
        (run / 'alpha').mkdir()
        (first / 'alpha' / 'c.txt').write_text('tampered')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(build_cache.apply_stage(run, 'gamma', ['false']), 1)
        self.assertIn('cannot be rebuilt in this run either', output.getvalue())

    @unittest.skipUnless(MANIFESTS and hasattr(os, 'geteuid') and os.geteuid() != 0, 'hard links need a non-root POSIX user')
    def test_hard_links_are_verified_and_read_only(self):
        first, _, _ = self.build('first')
        second, state, _ = self.build('second', reuse_from=first, mode='hardlink')
        self.assertEqual(state['stage_cache']['reuse_mode'], 'hardlink')
        blob = second / 'alpha' / 'deep' / 'blob.bin'
        self.assertEqual(os.stat(blob).st_ino, os.stat(first / 'alpha' / 'deep' / 'blob.bin').st_ino)
        with self.assertRaises(PermissionError):
            blob.open('r+b')

    @unittest.skipUnless(MANIFESTS and hasattr(os, 'geteuid') and os.geteuid() != 0, 'hard links need a non-root POSIX user')
    def test_pool_mode_links_reused_files_to_one_pooled_object(self):
        import storage_pool
        pool = self.root / 'workspace' / 'pool'
        first, _, _ = self.build('first')
        second, state, _ = self.build('second', reuse_from=first, mode='pool', pool=pool)
        third, third_state, _ = self.build('third', reuse_from=second, mode='pool', pool=pool)
        self.assertEqual(state['stage_cache']['reuse_mode'], 'pool')
        relative = Path('alpha') / 'deep' / 'blob.bin'
        digest = build_cache.sha256_file(first / relative)
        blob = storage_pool.object_path(pool, digest)
        inodes = {os.stat(path).st_ino for path in (first / relative, second / relative, third / relative, blob)}
        self.assertEqual(len(inodes), 1, [(str(path), os.stat(path).st_ino, os.stat(path).st_nlink, os.stat(path).st_dev,
                                          oct(os.stat(path).st_mode)) for path in (first / relative, second / relative,
                                                                                 third / relative, blob)]
                         + [third_state['stage_cache'].get('not_reused')])  # stored once, never copied
        self.assertIn('links to the storage pool', (second / 'logs' / '01-alpha.log').read_text())
        with self.assertRaises(PermissionError):
            (third / relative).open('r+b')
        fresh, _, _ = self.build('fresh')
        self.assertEqual(build_cache.sha256_file(third / relative), build_cache.sha256_file(fresh / relative))

    def test_pool_mode_needs_a_pool_folder(self):
        with self.assertRaises(ValueError):
            build_cache.prepare([], self.root / 'workspace' / 'nopool', metadata(), self.root / 'other', 'pool',
                                build_cache.SourceIndex(self.repository))

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_concurrent_stages_touching_one_path_are_never_reused(self):
        run = self.root / 'workspace' / 'parallel'
        shared = 'import sys, time\nfrom pathlib import Path\np = Path(sys.argv[1]); p.mkdir(exist_ok=True)\n' \
                 'time.sleep(.3); (p / sys.argv[2]).write_text(sys.argv[2]); (p / "shared.txt").write_text(sys.argv[2])\ntime.sleep(.3)\n'
        steps = [('media', [sys.executable, '-c', shared, str(run / 'together'), 'media']),
                 ('music', [sys.executable, '-c', shared, str(run / 'together'), 'music']),
                 ('world-survey', [sys.executable, '-c', shared, str(run / 'alone'), 'survey'])]
        meta = metadata()
        meta['compiler_jobs'] = 3
        with contextlib.redirect_stdout(io.StringIO()):
            steps = build_cache.prepare(steps, run, meta, index=build_cache.SourceIndex(self.repository))
            execute_parallel(steps, run, meta, self.repository)
        index = json.loads((run / 'profile' / 'manifests' / 'index.json').read_text())
        self.assertFalse(index['media']['reusable'])
        self.assertFalse(index['music']['reusable'])
        self.assertIn('while', index['media']['reasons'][0])
        self.assertTrue(index['world-survey']['reusable'])

    def test_reuse_temporaries_of_declared_roots_are_not_undeclared_outputs(self):
        # BUILD-REUSE-TMP-UNDECLARED-33: a reused stage's copy (voice-lookup.json + TEMPORARY_SUFFIX) appeared in
        # the run folder while setup ran, and setup became non-reusable.
        run = self.root / 'workspace' / 'recorder'
        run.mkdir(parents=True)
        steps = [('setup', [sys.executable, 'tools/x.py', str(run / 'setup.json')]),
                 ('dialogue-lookup', [sys.executable, 'tools/y.py', str(run / 'voice-lookup.json')])]
        recorder = build_cache.Recorder(run, steps, {})
        recorder.before('setup', steps[0][1])
        (run / 'setup.json').write_text('{}')
        (run / ('voice-lookup.json' + build_cache.TEMPORARY_SUFFIX)).write_text('partial copy')
        self.assertTrue(recorder.after('setup', {})['reusable'])
        recorder.before('setup', steps[0][1])
        (run / 'stray.txt').write_text('x')
        (run / ('stray.txt' + build_cache.TEMPORARY_SUFFIX)).write_text('x')
        manifest = recorder.after('setup', {})
        self.assertFalse(manifest['reusable'])
        self.assertIn('stray.txt', manifest['reasons'][0])

    def test_reuse_temporaries_under_a_stage_root_are_never_its_deletions(self):
        # BUILD-REUSE-TMP-RECORDED-DELETED-48: in the v0.0.48-dev2 MiniWind A build chim-town-balmora (roots include
        # intro-scene) ran while balmora-interiors was reused into intro-scene/area-work; its record listed 665 of
        # those in-flight '.amiwind-reuse-tmp' copies as deleted, and the B build reusing it removed balmora-interiors'
        # temporaries mid-copy (FileNotFoundError at os.replace).
        run = self.root / 'workspace' / 'tmp-deleted'
        work = run / 'intro-scene' / 'area-work' / 'bmastius'
        work.mkdir(parents=True)
        steps = [('chim-town-balmora', [sys.executable, 'tools/x.py', str(run / 'intro-scene'), str(run / 'town')])]
        recorder = build_cache.Recorder(run, steps, {})
        temporary = work / ('base.bsp' + build_cache.TEMPORARY_SUFFIX)
        temporary.write_text('partial copy')                         # the other stage's copy, in flight
        recorder.before('chim-town-balmora', steps[0][1])
        temporary.replace(work / 'base.bsp')                          # ... renamed into place while this stage runs
        (work / ('room.bsp' + build_cache.TEMPORARY_SUFFIX)).write_text('next copy')
        (run / 'town').mkdir()
        (run / 'town' / 'frame.chim').write_text('town')
        manifest = recorder.after('chim-town-balmora', {})
        self.assertEqual(manifest['deleted'], [])
        self.assertFalse([path for path in manifest['files'] if path.endswith(build_cache.TEMPORARY_SUFFIX)])
        self.assertIn('town/frame.chim', manifest['files'])
        # a record made before the repair is not replayed against another stage's temporaries
        old = self.root / 'workspace' / 'tmp-deleted-old'
        old.mkdir()
        target = self.root / 'workspace' / 'tmp-deleted-new'
        (target / 'profile').mkdir(parents=True)
        live = target / 'intro-scene' / 'area-work' / 'bmastius' / ('base.bsp' + build_cache.TEMPORARY_SUFFIX)
        live.parent.mkdir(parents=True)
        live.write_text('balmora-interiors copy in flight')
        plan = {'from': str(old), 'fingerprint': 'f', 'files': {}, 'links': {}, 'directories': [],
                'deleted': ['intro-scene/area-work/bmastius/base.bsp' + build_cache.TEMPORARY_SUFFIX],
                'deleted_directories': [], 'inputs': {}, 'ancestors': [], 'rebuilt_ancestors': [], 'mode': 'copy'}
        (target / 'profile' / build_cache.PLAN_NAME).write_text(json.dumps({'chim-town-balmora': plan}))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build_cache.apply_stage(target, 'chim-town-balmora', ['false']), 0)
        self.assertTrue(live.is_file())

    def test_unshared_pool_links_are_not_outputs_of_an_in_place_stage(self):
        # BUILD-REUSE-OUTPUTS-DIFFER-48: door audio (an in-place scene stage) ran after reused stages had linked
        # intro-scene from the storage pool; its unshare_tree copy of every read-only file was recorded as 2,124
        # outputs, the next build (earlier stages run, files writable) wrote 18, and seven stages after it were
        # refused as "outputs differ".
        from mwad.paths import unshare_tree
        run = self.root / 'workspace' / 'build' / 'unshare-run'
        pool = self.root / 'workspace' / 'cache' / 'asset-pool-v1'
        scene = run / 'intro-scene' / 'id1'
        scene.mkdir(parents=True)
        linked = {}
        for name, data in (('a.dat', b'pooled a'), ('b.dat', b'pooled b')):
            digest = hashlib.sha256(data).hexdigest()
            blob = pool / 'objects' / digest[:2] / digest
            blob.parent.mkdir(parents=True, exist_ok=True)
            blob.write_bytes(data)
            os.chmod(blob, 0o444)
            os.link(blob, scene / name)                 # what a reused stage leaves (apply_stage, pool mode)
            linked[name] = blob
        (scene / 'own.dat').write_bytes(b'written by an earlier stage that ran')
        steps = [('door-audio', [sys.executable, 'tools/x.py', '--scene', str(run / 'intro-scene')])]
        recorder = build_cache.Recorder(run, steps, {})
        recorder.before('door-audio', steps[0][1])
        self.assertEqual(unshare_tree(run / 'intro-scene')[0], 2)
        (scene / 'b.dat').write_bytes(b'rewritten by the stage')     # a real edit of an unshared file
        (run / 'intro-scene' / 'door-audio.json').write_text('{}')
        manifest = recorder.after('door-audio', {})
        self.assertEqual(sorted(manifest['files']), ['intro-scene/door-audio.json', 'intro-scene/id1/b.dat'])
        self.assertEqual(manifest['unshared'], 1)
        self.assertTrue(manifest['reusable'], manifest['reasons'])
        for blob in linked.values():
            os.chmod(blob, 0o644)

    def test_the_builder_scratch_folder_is_not_an_undeclared_output(self):
        # BUILD-REUSE-SCRATCH-UNDECLARED-33: RUN/scratch (AMIWIND_SCRATCH for every stage) appeared while the first
        # stages ran; they became non-reusable and the rc1c rerun reused 1 of 33 stages.
        from build_scratch import ENV as SCRATCH_ENV, stage_environment
        run = self.root / 'workspace' / 'scratch-run'
        run.mkdir(parents=True)
        with patch.dict(os.environ, {SCRATCH_ENV: ''}):
            os.environ.pop(SCRATCH_ENV)
            scratch = Path(stage_environment(run)[SCRATCH_ENV])
        self.assertEqual(scratch.parent, run)
        self.assertIn(scratch.name, build_cache.RUN_PRIVATE)
        steps = [('terrain', [sys.executable, 'tools/x.py', str(run / 'terrain.json')])]
        recorder = build_cache.Recorder(run, steps, {})
        recorder.before('terrain', steps[0][1])
        (run / 'terrain.json').write_text('{}')
        (scratch / 'scratch-1234').mkdir(parents=True)
        manifest = recorder.after('terrain', {})
        self.assertTrue(manifest['reusable'], manifest['reasons'])
        self.assertEqual(list(manifest['files']), ['terrain.json'])

    def test_old_records_refused_only_for_scratch_are_reusable(self):
        # Runs recorded before the fix (rc1c, rc1d) marked stages non-reusable only for RUN/scratch: requalified
        # when read; any other reason still refuses.
        run = self.root / 'workspace' / 'old-record'
        folder = run / 'profile' / 'manifests'
        folder.mkdir(parents=True)
        base = {'schema': build_cache.MANIFEST_SCHEMA, 'stage': 'terrain', 'status': 'complete', 'fingerprint': 'f',
                'files': {'terrain.json': {'size': 2, 'sha256': 'a' * 64, 'mode': 420}}, 'links': {}, 'deleted': []}
        cases = {'scratch-only': ([build_cache.SCRATCH_ONLY_REASON], True),
                 'scratch-and-more': (['created run-folder entries outside every declared stage path: scratch, stray'],
                                      False),
                 'two-reasons': ([build_cache.SCRATCH_ONLY_REASON, 'ran 1 Python files from outside the checkout'],
                                 False),
                 'other': (['changed x (and 0 more) while y ran; outputs cannot be attributed'], False),
                 # BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72: the records of v0.0.72-dev5 and dev6 refused only for
                 # the outer-hull verdicts, or for the progress display's temporary (v0.0.70-dev6)
                 'outer-hull-only': (['created run-folder entries outside every declared stage path: outer-hull'],
                                     True),
                 'progress-temporary': ([build_cache.UNDECLARED_REASON + 'build-progress.json.tmp'], True),
                 'outer-hull-and-stray': ([build_cache.UNDECLARED_REASON + 'outer-hull, stray'], False),
                 # a list cut at five names may have held a sixth that is not run-private
                 'five-named': ([build_cache.UNDECLARED_REASON + 'build-progress.json, build-progress.json.tmp, '
                                 'outer-hull, scratch, underused.jsonl'], False)}
        for name, (reasons, expected) in cases.items():
            (folder / f'{name}.json').write_text(json.dumps(dict(base, stage=name, reusable=False, reasons=reasons)))
            manifest = build_cache.load_manifest(run, name)
            self.assertIs(manifest['reusable'], expected, name)
            self.assertEqual(manifest['files'], base['files'])
        self.assertIn('outer-hull', build_cache.load_manifest(run, 'outer-hull-only')['requalified'])
        (folder / 'fresh.json').write_text(json.dumps(dict(base, reusable=True, reasons=[])))
        self.assertNotIn('requalified', build_cache.load_manifest(run, 'fresh'))

    def test_the_builders_own_run_entries_are_run_private(self):
        # BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72 and BUILD-PROGRESS-TMP-REFUSES-STAGE-RECORD-70: what the builder's
        # own process writes at the run folder's top while stages run (the outer-hull verdicts of its checks right
        # after a stage, the progress display and its temporary) is never a stage's output
        import actor_hull_check
        import build_progress
        for entry in (actor_hull_check.ROWS, build_progress.PROGRESS_NAME, build_progress.PROGRESS_NAME + '.tmp'):
            self.assertIn(entry, build_cache.RUN_PRIVATE)

    def test_checks_after_a_stage_leave_a_stage_running_beside_them_reusable(self):
        # BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72: the outer-hull check right after chim-room-batches runs in the
        # builder's own process and wrote RUN/outer-hull while player-view ran; player-view's record counted the new
        # folder as its own undeclared output and was refused (v0.0.72-dev5 and dev6). Every after:STAGE check the
        # builder has (tools/build_preflight.py EARLY_CHECKS) runs here on a run beside a recorded stage, and the
        # progress display's temporary appears: none of it may refuse that stage's record. A check that writes a new
        # entry at the run folder's top fails here until the entry is run-private (build_cache.RUN_PRIVATE).
        import build_preflight
        import build_progress
        run = self.root / 'workspace' / 'after-checks-run'
        data = self.root / 'workspace' / 'no-game-data'
        data.mkdir(parents=True)
        stages = sorted({phase[len(build_preflight.AFTER):] for _name, phase, _target in build_preflight.EARLY_CHECKS
                         if phase.startswith(build_preflight.AFTER)})
        self.assertIn('chim-room-batches', stages)
        for stage in stages:
            (run / stage).mkdir(parents=True)        # each stage's (empty) output, there before the recorded stage
        (run / 'build-state.json').write_text(json.dumps({'data_files': str(data)}))
        steps = [('player-view', [sys.executable, 'tools/x.py', '--out', str(run / 'player-view')])]
        recorder = build_cache.Recorder(run, steps, {})
        recorder.before('player-view', steps[0][1])
        (run / 'player-view').mkdir()
        (run / 'player-view' / 'view.json').write_text('{}')
        logged = []
        with patch.dict(os.environ, {'AMIWIND_DATA_FILES': str(data), 'AMIWIND_CHIM_NATIVE_TOWNS': ''}):
            os.environ.pop('AMIWIND_ACTOR_HULL_STOP', None)
            for stage in stages:
                build_preflight.after_stage_problems(stage, run, log=lambda *args, **kwargs: logged.append(args))
        (run / (build_progress.PROGRESS_NAME + '.tmp')).write_text('{}')      # the progress display mid-write
        # the case of the fault: the check wrote its verdicts while the recorded stage ran
        self.assertTrue((run / 'outer-hull' / 'chim-room-batches.json').is_file(), logged)
        manifest = recorder.after('player-view', {})
        self.assertTrue(manifest['reusable'], manifest['reasons'])
        self.assertEqual(list(manifest['files']), ['player-view/view.json'])

    @unittest.skipUnless(MANIFESTS, 'the read trace runs with the stage wrapper on POSIX')
    def test_read_trace_catches_an_input_the_fingerprint_missed(self):
        first, state, _ = self.build('first')
        reads = build_cache.load_manifest(first, 'alpha')['reads']
        self.assertTrue(reads['traced'])
        self.assertEqual((reads['misses'], reads['uncovered'], reads['outside']), ([], [], []))
        self.assertIn('config/settings.json', (first / 'profile' / 'reads' / '01-alpha.txt').read_text().split())
        run = self.root / 'workspace' / 'hidden'
        steps = [('hidden', [sys.executable, str(self.repository / 'tools' / 'stage_hidden.py'), '--out', str(run / 'hidden')])]
        _, data, _ = build_cache.SourceIndex(self.repository).closure(self.repository / 'tools' / 'stage_hidden.py')
        self.assertNotIn('config/hidden.json', data)  # invisible to the static scan ...
        meta = metadata()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            steps = build_cache.prepare(steps, run, meta, index=build_cache.SourceIndex(self.repository))
            build.execute(steps, run, meta)
        manifest = build_cache.load_manifest(run, 'hidden')
        self.assertFalse(manifest['reusable'])            # ... so the run is never a reuse source for it
        self.assertEqual(manifest['reads']['misses'], ['config/hidden.json'])
        self.assertIn('left out', manifest['reasons'][0])
        self.assertIn('register a bug', output.getvalue())
        with patch.dict(os.environ, {build_cache.TRACE_ENV: 'off'}), contextlib.redirect_stdout(io.StringIO()):
            off = self.root / 'workspace' / 'untraced'
            steps = build_cache.prepare([('hidden', [sys.executable, str(self.repository / 'tools' / 'stage_hidden.py'),
                                                     '--out', str(off / 'hidden')])], off, meta,
                                        index=build_cache.SourceIndex(self.repository))
            build.execute(steps, off, meta)
        self.assertIsNone(build_cache.load_manifest(off, 'hidden')['reads'])

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_unreached_edit_reuses_every_stage_byte_identically(self):
        """BUILD-CACHE-OVERBROAD-33 (d): an edit outside every stage's reached code reuses all stages, and the
        reused outputs equal a fresh build's byte for byte; a reached edit still rebuilds (c)."""
        first, _, _ = self.build('first')
        (self.repository / 'tools' / 'helper.py').write_text(HELPER.replace('return heavy.VALUE', 'return 2'))
        second, state, _ = self.build('second', reuse_from=first)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'delta', 'gamma'])
        fresh, _, _ = self.build('fresh')
        self.assertEqual(tree(second), tree(fresh))
        (self.repository / 'tools' / 'helper.py').write_text(HELPER.replace("name + ':'", "name + '='"))
        third, state, _ = self.build('third', reuse_from=second)
        self.assertFalse({'alpha', 'beta'} & set(state['stage_cache']['reused']))
        self.assertIn('changed: sources (tools/helper.py)', state['stage_cache']['not_reused']['alpha'])
        # gamma's own parts are unchanged: planned as reused, run because beta's output changed.
        self.assertTrue((third / 'profile' / 'reuse-fallback' / 'gamma.txt').is_file())
        self.assertEqual((third / 'beta' / 'b.txt').read_text(), 'b=one\na=one\n')

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_rebuilt_stage_with_unchanged_outputs_keeps_later_stages(self):
        """BUILD-CACHE-NO-CUTOFF-33: a stage whose code changed but whose outputs come out the same no longer
        rebuilds every stage after it; outputs that do change still do."""
        first, _, _ = self.build('first')
        stage_a = self.repository / 'tools' / 'stage_a.py'
        stage_a.write_text(STAGE_A.replace("    out = Path(", "    # same outputs, new code\n    out = Path("))
        second, state, printed = self.build('second', reuse_from=first)
        cache = state['stage_cache']
        self.assertIn('changed: sources', cache['not_reused']['alpha'])
        self.assertEqual(sorted(cache['reused']), ['beta', 'delta', 'gamma'])
        plan = json.loads((second / 'profile' / build_cache.PLAN_NAME).read_text())
        self.assertTrue(plan['beta']['conditional'])
        self.assertEqual(plan['gamma']['rebuilt_ancestors'], ['alpha'])
        self.assertFalse((second / 'profile' / 'reuse-fallback').exists())
        self.assertIn('ran again with outputs identical', (second / 'logs' / '02-beta.log').read_text())
        fresh, _, _ = self.build('fresh')
        self.assertEqual(tree(second), tree(fresh))
        self.assertEqual((second / 'alpha' / 'c.txt').read_text(), (fresh / 'alpha' / 'c.txt').read_text())
        self.assertFalse((second / 'alpha' / 'scratch.tmp').exists())
        # The reused run is a source again, and a real output change rebuilds what follows.
        stage_a.write_text(STAGE_A.replace("payload('a')", "payload('A')"))
        third, state, _ = self.build('third', reuse_from=second)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['beta', 'delta', 'gamma'])
        fallback = third / 'profile' / 'reuse-fallback'
        self.assertEqual(sorted(path.stem for path in fallback.glob('*.txt')), ['beta', 'delta', 'gamma'])
        self.assertIn('outputs differ', (fallback / 'beta.txt').read_text())
        self.assertEqual((third / 'beta' / 'b.txt').read_text(), 'b:one\nA:one\n')
        self.assertEqual((third / 'alpha' / 'c.txt').read_text(), 'c:b:one\nA:one\n')
        clean, _, _ = self.build('clean')
        self.assertEqual(tree(third), tree(clean))

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_reuse_preflight_stops_an_unexplained_rebuild_before_any_stage_runs(self):
        """BUILD-REUSE-KEYS-TOO-BROAD-35: with --reuse-from, a stage rebuilt for a source key change that no changed
        file explains stops the build before any stage runs, unless --accept-rebuild; --reuse-plan says the same,
        read only. A real edit is explained and named. (With the whole key: a narrowed reuse (B7) reuses alpha,
        whose record of what it used is unchanged; NarrowedReuseTests.)"""
        with patch.dict(os.environ, {build_cache.NARROWING_ENV: 'off'}):
            self._reuse_preflight_stops_an_unexplained_rebuild()

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_the_standalone_reuse_plan_keys_stages_in_the_build_environment(self):
        """BUILD-REUSE-PLAN-ENV-36: `build.py --reuse-plan OLD_RUN` of an unchanged tree against a run built with
        the default options reuses every stage. The build sets AMIWIND_* from its options before any stage; the
        standalone plan returned before that and keyed the stages with an empty environment (31 of 39 stages of
        the v0.0.45 release run planned as rebuilt for 'environment' alone)."""
        (self.repository / 'tools' / 'stage_b.py').write_text(
            STAGE_B + "import os\nRULE = os.environ.get('AMIWIND_NPC_ROOT_RULE')\n")
        default_rule = build.parser().parse_args([]).npc_root_rule
        with patch.dict(os.environ, {'AMIWIND_NPC_ROOT_RULE': default_rule}):
            first, _, _ = self.build('first')   # the stage environment a default build sets
        details = json.loads((first / 'profile' / 'fingerprints.json').read_text())
        self.assertEqual(details['beta']['environment'], {'AMIWIND_NPC_ROOT_RULE': default_rule})
        saved = self.root / 'plan.json'
        predict = build_cache.predict_preflight
        with patch.dict(os.environ), \
                patch.object(build_cache, 'predict_preflight',
                             lambda old_run, scope='units': predict(old_run, scope, root=self.repository)), \
                contextlib.redirect_stdout(io.StringIO()) as printed:
            os.environ.pop('AMIWIND_NPC_ROOT_RULE', None)   # a fresh shell, as the plan is run from one
            code = build.main(['--reuse-plan', str(first), '--json', str(saved)])
        self.assertEqual(code, 0, printed.getvalue())
        result = json.loads(saved.read_text())
        self.assertEqual([row['stage'] for row in result['rows']], [], printed.getvalue())
        self.assertEqual(result['reused'], 4)
        self.assertIn('Stage environment: the build defaults', printed.getvalue())

    def _reuse_preflight_stops_an_unexplained_rebuild(self):
        first, _, _ = self.build('first')
        index = build_cache.SourceIndex(self.repository)
        state_path = first / 'build-state.json'
        state = json.loads(state_path.read_text())
        state['source_sha256'] = {path: index.files[path] for path in index.files}
        details_path = first / 'profile' / 'fingerprints.json'
        details = json.loads(details_path.read_text())
        # A key that changed with no file changed: the recorded per-file part of alpha differs from today's.
        details['alpha']['sources']['by_file']['tools/stage_a.py'] = 'units:recorded-differently'
        state['stage_cache']['fingerprints']['alpha'] = build_cache.digest_json(details['alpha'])
        state_path.write_text(json.dumps(state))
        details_path.write_text(json.dumps(details))
        with self.assertRaisesRegex(ValueError, 'Reuse preflight: 1 stage'):
            with contextlib.redirect_stdout(io.StringIO()):
                build_cache.prepare(steps_for(self.repository, self.root / 'workspace' / 'refused', self.data),
                                    self.root / 'workspace' / 'refused', metadata(), first, 'copy', index)
        self.assertFalse((self.root / 'workspace' / 'refused').exists())
        result = build_cache.predict_preflight(first, root=self.repository)
        self.assertEqual([row['stage'] for row in result['rows'] if row['class'] == 'UNEXPECTED'], ['alpha'])
        run = self.root / 'workspace' / 'accepted'
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            build_cache.prepare(steps_for(self.repository, run, self.data), run, metadata(), first, 'copy', index,
                                accept_rebuild=True)
        self.assertIn('accepted with --accept-rebuild', output.getvalue())
        # A real edit: explained by the source diff, which names the file; the stages after it stay reusable.
        details['alpha']['sources']['by_file']['tools/stage_a.py'] = index.selection(
            self.repository / 'tools' / 'stage_a.py')[0]['tools/stage_a.py']
        state['stage_cache']['fingerprints']['alpha'] = build_cache.digest_json(details['alpha'])
        state_path.write_text(json.dumps(state))
        details_path.write_text(json.dumps(details))
        (self.repository / 'tools' / 'stage_d.py').write_text(STAGE_D.replace("'d:'", "'D:'"))
        result = build_cache.predict_preflight(first, root=self.repository)
        self.assertEqual(result['unexpected'], 0)
        self.assertEqual([(row['stage'], row['diff_files']) for row in result['rows']], [('delta', ['tools/stage_d.py'])])
        self.assertEqual(result['reused'], 3)

    @unittest.skipUnless(MANIFESTS and hasattr(sys, 'monitoring'), 'the call trace needs POSIX and Python 3.12+')
    def test_call_trace_catches_a_function_the_fingerprint_missed(self):
        """Scope 'units': a function that ran although no static scan reached it makes the outputs not reusable."""
        first, _, _ = self.build('first')
        reads = build_cache.load_manifest(first, 'alpha')['reads']
        self.assertEqual(reads['call_misses'], [])
        self.assertGreater(reads['calls'], 0)
        self.assertIn('@tools/helper.py\tpayload', (first / 'profile' / 'reads' / '01-alpha.txt').read_text().splitlines())
        run = self.root / 'workspace' / 'calls'
        stage = self.repository / 'tools' / 'stage_call.py'
        self.assertNotIn('unused', build_cache.SourceIndex(self.repository).reached_units(stage).get('tools/helper.py', ()))
        meta = metadata()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            steps = build_cache.prepare([('calls', [sys.executable, str(stage), '--out', str(run / 'calls')])], run, meta,
                                        index=build_cache.SourceIndex(self.repository))
            build.execute(steps, run, meta)
        manifest = build_cache.load_manifest(run, 'calls')
        self.assertFalse(manifest['reusable'])
        self.assertEqual(manifest['reads']['call_misses'], ['tools/helper.py:unused'])
        self.assertIn('functions its fingerprint left out', ' '.join(manifest['reasons']))
        self.assertIn('register a bug', output.getvalue())
        self.assertEqual(build_cache.check_calls(['@tools/helper.py\tunused', '@tools/helper.py\t<module>',
                                                  '@tools/helper.py\tpayload', '@out/run/x.py\tf'],
                                                 {'tools/helper.py': ['<top>', 'payload']},
                                                 {'tools/helper.py': ['payload', 'unused']}, 'out/run'),
                         ['tools/helper.py:unused'])
        # BUILD-REUSE-RC1-RECORDS-REFUSED-48: the idle-worker watcher, a scheduling unit an instrumentation hook
        # starts, refused 24 stages of the v0.0.48-rc1 build; scheduling units never refuse a record
        modules = {'tools/build_parallel.py': ['_watch_stage_pool', 'completed_map', 'worker_environment']}
        self.assertEqual(build_cache.check_calls(['@tools/build_parallel.py\t_watch_stage_pool',
                                                  '@tools/build_parallel.py\tworker_environment'],
                                                 {'tools/build_parallel.py': ['completed_map']}, modules),
                         ['tools/build_parallel.py:worker_environment'])
        self.assertIn(('tools/build_parallel.py', '_watch_stage_pool'), build_cache.SCHEDULING_UNITS)
        # the CHIM label's key line module is key machinery: its read refuses no stage
        self.assertIn('tools/chim_compat.py', build_cache.OUTPUT_NEUTRAL)

    @unittest.skipUnless(MANIFESTS, 'the read trace runs with the stage wrapper on POSIX')
    def test_reuse_chain_with_another_checkout_on_pythonpath(self):
        """Gate 450: with PYTHONPATH naming another checkout (as the gate and the builder image do),
        `build_cache.py apply` of a reused stage loads the builder's instrumentation from there;
        that must not stop the reused run from being a reuse source. Stage code from outside the
        checkout still must."""
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'extlib.py').write_text('VALUE = "x"\n')
        with patch.dict(os.environ, {'PYTHONPATH': os.pathsep.join([str(ROOT / 'src'), str(ROOT / 'tools'), str(outside)])}):
            first, _, _ = self.build('first')
            second, state, _ = self.build('second', reuse_from=first)
            self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'delta', 'gamma'])
            third, state, _ = self.build('third', reuse_from=second, parallel=True)
            self.assertEqual(sorted(state['stage_cache']['reused']), ['alpha', 'beta', 'delta', 'gamma'])
            self.assertEqual(tree(third), tree(first))
            (self.repository / 'tools' / 'stage_d.py').write_text('import extlib\n' + STAGE_D)
            fourth, state, _ = self.build('fourth', reuse_from=first)
        manifest = build_cache.load_manifest(fourth, 'delta')
        self.assertFalse(manifest['reusable'])
        self.assertEqual([Path(path).name for path in manifest['reads']['outside']], ['extlib.py'])
        # the dry run (the entry check's reuse preflight) refuses that record too, as the build will: the
        # v0.0.51-dev2 entry check printed 0 unexpected rebuilds where the build's preflight found 6
        predicted = build_cache.predict(fourth, root=self.repository)
        self.assertTrue(predicted['delta'].startswith('old outputs not reusable: '), predicted['delta'])
        self.assertEqual([name for name, reason in predicted.items() if reason is None], ['alpha', 'beta', 'gamma'])

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_old_schema_runs_and_predict(self):
        first, _, _ = self.build('first')
        self.assertEqual(build_cache.predict(first, root=self.repository), {name: None for name in ('alpha', 'beta', 'gamma', 'delta')})
        (self.repository / 'tools' / 'stage_d.py').write_text(STAGE_D.replace("'d:'", "'D:'"))
        predicted = build_cache.predict(first, root=self.repository)
        self.assertEqual([name for name, reason in predicted.items() if reason is None], ['alpha', 'beta', 'gamma'])
        self.assertIn('sources (tools/stage_d.py)', predicted['delta'])
        state = json.loads((first / 'build-state.json').read_text())
        state['stage_cache']['schema'] = 'amiwind-stage-cache-v1'
        (first / 'build-state.json').write_text(json.dumps(state))
        _, state, _ = self.build('second', reuse_from=first)
        self.assertEqual(state['stage_cache']['reused'], {})
        self.assertIn('amiwind-stage-cache-v1 fingerprints', state['stage_cache']['not_reused']['alpha'])

    def test_release_versions_refuse_reuse(self):
        with patch.dict(os.environ):  # build.main sets AMIWIND_* switches (TEST-ENV-LEAK-HULL-33)
            self._release_versions_refuse_reuse()

    def _release_versions_refuse_reuse(self):
        for version in ('0.0.32', '0.0.32-rc1', '1.0.0', '0.0.33'):
            with self.assertRaisesRegex(ValueError, 'from scratch'):
                build_cache.require_reuse_allowed(version)
            build_cache.require_reuse_allowed(version, allow_release=True)
        build_cache.require_reuse_allowed('0.0.32-dev1')
        with patch.object(build, 'VERSION', '0.0.32-rc1'), contextlib.redirect_stderr(io.StringIO()), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stop:
            build.main(['--stage', 'terrain', '--data-files', str(self.data), '--reuse-from', str(self.root),
                        '--workspace', str(self.root / 'workspace')])
        self.assertEqual(stop.exception.code, 1)
        with contextlib.redirect_stderr(io.StringIO()) as error, contextlib.redirect_stdout(io.StringIO()), \
                self.assertRaises(SystemExit):
            build.main(['--dry-run', '--reuse-from', str(self.root)])
        self.assertIn('--reuse-from needs', error.getvalue())

    def test_unknown_or_unfinished_old_runs(self):
        with self.assertRaisesRegex(ValueError, 'no build-state.json'):
            self.build('first', reuse_from=self.root / 'missing')
        if not MANIFESTS:
            return
        first, _, _ = self.build('first-real')
        state = json.loads((first / 'build-state.json').read_text())
        state['steps'][1]['status'] = 'failed'
        (first / 'build-state.json').write_text(json.dumps(state))
        (first / 'profile' / 'manifests' / 'alpha.json').unlink()
        _, state, _ = self.build('second', reuse_from=first)
        self.assertFalse({'alpha', 'beta'} & set(state['stage_cache']['reused']))
        self.assertIn('no output manifest', state['stage_cache']['not_reused']['alpha'])
        self.assertIn('not passed', state['stage_cache']['not_reused']['beta'])

    def test_engine_and_image_always_run(self):
        self.assertEqual(set(build_cache.NON_REUSABLE), {'engine', 'image', 'dry-run-image'})
        roots = build_cache.output_roots(['python', '/w/run/a/x.bin', '/w/run/a', '/w/run/logs/1.log', '/w/run/b/c'], Path('/w/run'))
        self.assertEqual(roots, ['a', 'b/c'])
        self.assertEqual(build_cache.normalize_command(['p', '--out', '/w/run/x', '--jobs', '12'], Path('/w/run')),
                         ['p', '--out', '{RUN}/x', '--jobs', '{JOBS}'])


@unittest.skipUnless(build_cache._fork_context() is not None, 'worker processes are forked (POSIX)')
class ProcessHashingTests(unittest.TestCase):
    """BUILD-REUSE-VERIFY-UNDER-CORES-72: a reused stage's files are hashed and staged in worker processes (threads of
    one process took turns at the interpreter: the v0.0.72-dev6 chim reuse ran on about 1.5 of 24 cores). The same
    digests, the same staged bytes, the same refusal of a damaged file as the threads of before."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.old = self.root / 'old'
        self.files = {}
        for number in range(150):
            relative = 'stage/%02d/file-%03d.bin' % (number % 7, number)
            content = (b'%d' % number) * (number * 37 % 5000 + 1) if number % 10 else b'same content'
            path = self.old / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            self.files[relative] = hashlib.sha256(content).hexdigest()

    def tearDown(self):
        self.temp.cleanup()

    def processes(self):
        return patch.dict(os.environ, {build_cache.HASH_PROCESSES_ENV: '3'})

    def small(self):
        """Worker processes for this handful of files too."""
        return patch.object(build_cache, 'HASH_PROCESS_MIN_FILES', 1)

    def damage(self, blob):
        """Replace a (read-only, hard-linked) pool object by other bytes; the earlier run's file keeps its own."""
        other = blob.with_name('damaged')
        other.write_bytes(b'a damaged pool object')
        os.replace(other, blob)

    def items(self):
        return [(relative, {'sha256': digest, 'mode': 0o644}) for relative, digest in sorted(self.files.items())]

    def new_run(self, name):
        run = self.root / name
        for relative in self.files:
            (run / relative).parent.mkdir(parents=True, exist_ok=True)
        return run

    def test_hash_files_in_worker_processes_gives_the_digests_of_the_threads(self):
        paths = sorted(self.files)
        with self.processes(), self.small(), patch.object(build_cache, '_in_processes',
                                                         wraps=build_cache._in_processes) as spy:
            self.assertEqual(build_cache.hash_processes(len(paths)), 3)
            found = build_cache.hash_files(self.old, paths)
            self.assertTrue(spy.called)
            with self.assertRaises(FileNotFoundError):
                build_cache.hash_files(self.old, paths + ['stage/missing.bin'])
        self.assertEqual(found, self.files)
        self.assertEqual(build_cache.hash_files(self.old, paths, workers=4), self.files)
        with patch.dict(os.environ, {build_cache.HASH_PROCESSES_ENV: '0'}), self.small():
            self.assertEqual(build_cache.hash_processes(len(paths)), 0)      # the threads of before, by name
        with patch.dict(os.environ, {build_cache.HASH_PROCESSES_ENV: ''}):
            self.assertEqual(build_cache.hash_processes(999), 0)             # a handful: no processes started

    def test_staging_in_worker_processes_places_the_bytes_the_threads_place(self):
        staged = {}
        for name, environment in (('threads', {build_cache.APPLY_THREADS_ENV: '4'}),
                                  ('processes', {build_cache.APPLY_THREADS_ENV: '', build_cache.HASH_PROCESSES_ENV: '3'})):
            run = self.new_run(name)
            with patch.dict(os.environ, environment), self.small():
                self.assertEqual(build_cache.apply_workers(len(self.files))[1], 'thread' if name == 'threads' else 'process')
                pairs = build_cache._stage_files(self.items(), run, self.old, None, False)
            self.assertEqual([target for _, target in pairs], [run / relative for relative, _ in self.items()])
            staged[name] = [(target.relative_to(run), temporary.read_bytes()) for temporary, target in pairs]
        self.assertEqual(staged['processes'], staged['threads'])
        self.assertEqual({str(relative): hashlib.sha256(raw).hexdigest() for relative, raw in staged['processes']},
                         self.files)

    def test_a_damaged_file_is_refused_in_worker_processes_with_what_was_staged(self):
        damaged = sorted(self.files)[40]
        (self.old / damaged).write_bytes(b'damaged after it was recorded')
        run = self.new_run('damaged')
        with patch.dict(os.environ, {build_cache.APPLY_THREADS_ENV: ''}), self.processes(), self.small():
            with self.assertRaisesRegex(ValueError, 'has SHA-256') as caught:
                build_cache._stage_files(self.items(), run, self.old, None, False)
        staged = caught.exception.staged
        self.assertTrue(staged)
        self.assertNotIn(run / damaged, [target for _, target in staged])
        for temporary, target in staged:
            self.assertTrue(temporary.is_file(), temporary)      # every temporary made is listed, for the clean-up
        self.assertFalse((run / damaged).with_name((run / damaged).name + build_cache.TEMPORARY_SUFFIX).exists())

    @unittest.skipUnless(hasattr(os, 'geteuid') and os.geteuid() != 0, 'hard links need a non-root POSIX user')
    def test_a_damaged_pool_object_is_pooled_again_when_checked_once(self):
        """AMIWIND_APPLY_POOL_CHECK 'once' (the default) reads an intact pooled file one time; a damaged pool object
        fails that check and is pooled again from the earlier run's file, then checked again."""
        import storage_pool
        pool = self.root / 'pool'
        relative = sorted(self.files)[3]
        digest = self.files[relative]
        item = [(relative, {'sha256': digest, 'mode': 0o644})]
        with patch.dict(os.environ, {build_cache.APPLY_THREADS_ENV: '1'}):
            first = build_cache._stage_files(item, self.new_run('first'), self.old, pool, True)
        blob = storage_pool.object_path(pool, digest)
        self.assertEqual(os.stat(first[0][0]).st_ino, os.stat(blob).st_ino)
        for check in ('once', 'twice'):
            self.damage(blob)
            self.assertNotEqual(build_cache.sha256_file(blob), digest)
            with patch.dict(os.environ, {build_cache.APPLY_THREADS_ENV: '1', build_cache.APPLY_POOL_CHECK_ENV: check}):
                pairs = build_cache._stage_files(item, self.new_run('again-' + check), self.old, pool, True)
            self.assertEqual(hashlib.sha256(pairs[0][0].read_bytes()).hexdigest(), digest, check)
            self.assertEqual(build_cache.sha256_file(blob), digest, check)
        self.assertEqual(build_cache.sha256_file(self.old / relative), digest)


class StageKeyCoverageTests(unittest.TestCase):
    """BUILD-KEY-OVERBROAD-33: an import search path entry (sys.path.insert(0, str(ROOT / 'tools'))) named
    every non-Python file under tools/, so a new bug page (tools/release-files.json) rebuilt interior,
    census, harvest, chim and chim-town. The key stays complete: a computed read under tools/ still counts."""

    IDIOMS = (
        "import sys\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\n"
        "sys.path.insert(0, str(ROOT / 'tools'))\n"
        "sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]\n"
        "for p in (ROOT / 'tools', ROOT / 'src'):\n"
        "    while str(p) in sys.path:\n"
        "        sys.path.remove(str(p))\n"
        "    sys.path.insert(0, str(p))\n"
        "def main():\n    return 1\n"
        "main()\n")

    def repository(self, root, extra=''):
        (root / 'tools').mkdir(parents=True)
        (root / 'src').mkdir()
        (root / 'tools' / 'stage.py').write_text(self.IDIOMS + extra)
        (root / 'tools' / 'release-files.json').write_text('[]\n')
        (root / 'tools' / 'table.json').write_text('{}\n')
        (root / 'src' / 'notes.json').write_text('{}\n')
        return build_cache.SourceIndex(root)

    def test_import_search_paths_are_not_data_reads(self):
        with tempfile.TemporaryDirectory() as temp:
            index = self.repository(Path(temp))
            _, data, uncertain = index.closure(Path(temp) / 'tools' / 'stage.py')
            self.assertFalse(uncertain)
            self.assertEqual(data, set())

    def test_a_computed_read_under_tools_still_counts(self):
        with tempfile.TemporaryDirectory() as temp:
            extra = "def load(name):\n    return (ROOT / 'tools' / name).read_text()\nload('table.json')\n"
            index = self.repository(Path(temp), extra)
            _, data, _ = index.closure(Path(temp) / 'tools' / 'stage.py')
            self.assertIn('tools/table.json', data)
            self.assertIn('tools/release-files.json', data)   # an open-ended read of the folder: all of it

    def test_no_builder_stage_keys_the_release_file_list_or_the_tracker(self):
        """Editing tools/release-files.json or adding a bug page rebuilds no stage (the real repository)."""
        import re
        # tool( and its script may sit on two lines (the chim stage: BUILD-REUSE-KEYS-TOO-BROAD-35)
        scripts = sorted(set(re.findall(r"tool\(\s*[\"']([a-z_]+\.py)", (ROOT / 'tools' / 'build.py').read_text())))
        self.assertIn('prepare_interior.py', scripts)
        self.assertIn('chim_build.py', scripts)
        index = build_cache.SourceIndex(ROOT)
        for script in scripts:
            if script == 'build_aga.py':
                continue  # engine (never reused: BUILD-ENGINE-KEY-SDK-33) and image (always assembled)
            _, data, _ = index.closure(ROOT / 'tools' / script)
            tracker = sorted(path for path in data if path == 'tools/release-files.json' or path.startswith('docs/bugs/')
                             or path == 'docs/BUGS.md')
            self.assertEqual(tracker, [], script)


class WriteAttributionTests(unittest.TestCase):
    """BUILD-REUSE-ATTRIBUTION-33: two stages ran at the same time (character and chim-town); both saw
    intro-scene/id1/character/*.awh change and both were refused. The read trace now records each stage's
    writes into the run folder, and a file only one of them wrote is that stage's output."""

    def run_pair(self, run, character_writes, town_writes, character_native=(), town_native=()):
        steps = [('character', [sys.executable, 'tools/x.py', '--scene', str(run / 'scene')]),
                 ('town', [sys.executable, 'tools/y.py', '--scene', str(run / 'scene'), '--out', str(run / 'town')])]
        (run / 'scene').mkdir(parents=True)
        recorder = build_cache.Recorder(run, steps, {})
        recorder.traced = True
        recorder.before('character', steps[0][1])
        recorder.before('town', steps[1][1])
        import time
        time.sleep(0.01)  # windows are kept in milliseconds: make the two runs overlap on a fast host
        (run / 'scene' / 'h106.awh').write_bytes(b'head')
        (run / 'town').mkdir()
        (run / 'town' / 'entities.json').write_text('{}')
        traces = {}
        for name, writes, native in (('character', character_writes, character_native),
                                     ('town', town_writes, town_native)):
            if writes is None:
                traces[name] = None
                continue
            traces[name] = run.parent / f'{name}.txt'
            traces[name].write_text(''.join('>' + path + '\n' for path in writes)
                                    + ''.join('~' + folder + '\n' for folder in native) + 'tools/x.py\n')
        recorder.after('town', {}, traces['town'])
        recorder.after('character', {}, traces['character'])
        recorder.close({'status': 'passed'})
        return build_cache.load_manifest(run, 'character'), build_cache.load_manifest(run, 'town')

    def test_the_traced_writer_owns_the_file(self):
        with tempfile.TemporaryDirectory() as temp:
            character, town = self.run_pair(Path(temp) / 'run', ['scene/h106.awh'], ['town/entities.json'])
            self.assertTrue(character['reusable'], character['reasons'])
            self.assertTrue(town['reusable'], town['reasons'])
            self.assertIn('scene/h106.awh', character['files'])
            self.assertNotIn('scene/h106.awh', town['files'])
            self.assertIn('town/entities.json', town['files'])
            self.assertEqual(town['attributed'][0]['stage'], 'character')

    def test_unknown_or_shared_writers_still_refuse_both(self):
        for character_writes, town_writes in ((None, ['town/entities.json']),            # not traced
                                              ([], ['town/entities.json']),              # a native tool wrote it
                                              (['scene/h106.awh'], ['scene/h106.awh'])):  # both wrote it
            with tempfile.TemporaryDirectory() as temp:
                character, town = self.run_pair(Path(temp) / 'run', character_writes, town_writes)
                self.assertFalse(character['reusable'])
                self.assertFalse(town['reusable'])
                self.assertIn('outputs cannot be attributed', town['reasons'][-1])

    def test_a_compiler_pointed_at_the_folder_makes_its_stage_the_writer(self):
        """BUILD-REUSE-INTRO-CENSUS-REPLACED-48: balmora-interiors' room compiler wrote room.prt and its logs (not
        traced) while chim-town-balmora, which names the same scene folder, ran; both were refused and the refusal
        took intro, census, actor-library and four more stages with it. The run folders an untraced process was
        pointed at ('~' lines) make the compiling stage the writer."""
        with tempfile.TemporaryDirectory() as temp:
            # the shared file was written by a compiler started in scene/ (no '>' line), the town stage's own
            # untraced process (ffmpeg) was pointed at town/ only
            character, town = self.run_pair(Path(temp) / 'run', [], ['town/entities.json'],
                                            character_native=['scene'], town_native=['town'])
            self.assertTrue(character['reusable'], character['reasons'])
            self.assertTrue(town['reusable'], town['reasons'])
            self.assertIn('scene/h106.awh', character['files'])
            self.assertNotIn('scene/h106.awh', town['files'])
            self.assertEqual(town['attributed'][0]['stage'], 'character')

    def test_a_compiler_of_either_stage_in_the_folder_still_refuses_both(self):
        for character_native, town_native in ((['scene'], ['scene']),     # both pointed a compiler there
                                              (['scene'], ['']),          # the town's at the whole run folder
                                              (['other'], ['town'])):     # nobody's compiler was there
            with tempfile.TemporaryDirectory() as temp:
                character, town = self.run_pair(Path(temp) / 'run', [], ['town/entities.json'],
                                                character_native=character_native, town_native=town_native)
                self.assertFalse(character['reusable'], (character_native, town_native))
                self.assertFalse(town['reusable'])

    def test_the_writer_owns_the_folders_it_filled(self):
        """BUILD-REUSE-FOREIGN-DIRS-52: chim-room-batches ran beside the area stage and kept the folders the area
        stage's rooms were written into (their files went to the area stage); reusing it made them empty before
        the area stage ran, and its room build stopped on the folder it creates."""
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / 'run'
            steps = [('area', [sys.executable, 'tools/x.py', '--scene', str(run / 'scene')]),
                     ('batches', [sys.executable, 'tools/y.py', '--scene', str(run / 'scene'), '--out', str(run / 'batches')])]
            (run / 'scene').mkdir(parents=True)
            recorder = build_cache.Recorder(run, steps, {})
            recorder.traced = True
            recorder.before('area', steps[0][1])
            recorder.before('batches', steps[1][1])
            import time
            time.sleep(0.01)
            (run / 'scene' / 'area-work' / 'room' / 'source').mkdir(parents=True)
            (run / 'scene' / 'area-work' / 'room' / 'source' / 'part.bin').write_bytes(b'room')
            (run / 'scene' / 'mine' / 'empty').mkdir(parents=True)
            (run / 'batches').mkdir()
            (run / 'batches' / 'out.json').write_text('{}')
            traces = {name: run.parent / f'{name}.txt' for name in ('area', 'batches')}
            traces['area'].write_text('>scene/area-work/room/source/part.bin\ntools/x.py\n')
            traces['batches'].write_text('>batches/out.json\ntools/y.py\n')
            recorder.after('batches', {}, traces['batches'])
            recorder.after('area', {}, traces['area'])
            recorder.close({'status': 'passed'})
            area, batches = build_cache.load_manifest(run, 'area'), build_cache.load_manifest(run, 'batches')
            self.assertTrue(batches['reusable'], batches['reasons'])
            self.assertIn('scene/area-work/room/source', area['directories'])
            for folder in ('scene/area-work', 'scene/area-work/room', 'scene/area-work/room/source'):
                self.assertNotIn(folder, batches['directories'])
            # an empty folder both saw goes with the writer's record; the observer's own folders stay its own
            self.assertIn('scene/mine/empty', area['directories'])
            self.assertNotIn('scene/mine/empty', batches['directories'])
            self.assertIn('batches', batches['directories'])

    def beside(self, run, overlap):
        """CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76, the v0.0.76 final's case: a short stage (area, reused: its reuse
        step links its files) writes into the scene folder while the long room stage, whose roots hold that folder,
        runs (OVERLAP), or before it starts. Both have finished; the build has not ended (no close)."""
        steps = [('area', [sys.executable, 'tools/x.py', '--scene', str(run / 'scene')]),
                 ('batches', [sys.executable, 'tools/y.py', '--scene', str(run / 'scene'), '--out', str(run / 'batches')])]
        (run / 'scene').mkdir(parents=True)
        recorder = build_cache.Recorder(run, steps, {})
        recorder.traced = True
        traces = {name: run.parent / f'{run.name}-{name}.txt' for name in ('area', 'batches')}
        traces['area'].write_text('>scene/area-work/room.bin\ntools/x.py\n')
        traces['batches'].write_text('>batches/room-batches.json\ntools/y.py\n')
        import time

        def area():
            recorder.before('area', steps[0][1])
            time.sleep(0.01)      # windows are kept in milliseconds
            (run / 'scene' / 'area-work').mkdir()
            (run / 'scene' / 'area-work' / 'room.bin').write_bytes(b'room')
            time.sleep(0.01)
            recorder.after('area', {}, traces['area'])
        if not overlap:
            area()
            time.sleep(0.01)
        recorder.before('batches', steps[1][1])
        time.sleep(0.01)
        if overlap:
            area()
        (run / 'batches').mkdir()
        (run / 'batches' / 'room-batches.json').write_text('{}')
        time.sleep(0.01)
        recorder.after('batches', {}, traces['batches'])
        return recorder

    def test_a_record_is_settled_when_its_stage_finishes_not_when_the_build_ends(self):
        """The record a later stage's reuse step reads in the same run (apply_stage: same_outputs, output_delta) is
        the settled one: the v0.0.76 final's room stage record still held the 1,506 files eight reused stages linked
        into intro-scene beside it when chim-interiors was decided, and chim-interiors was refused as '1506 added'."""
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / 'run'
            recorder = self.beside(run, overlap=True)
            batches = build_cache.load_manifest(run, 'batches')      # on disk, before the build's end
            self.assertNotIn('scene/area-work/room.bin', batches['files'])
            self.assertNotIn('scene/area-work', batches['directories'])
            self.assertIn('batches/room-batches.json', batches['files'])
            self.assertEqual([row['stage'] for row in batches.get('attributed', [])], ['area'])
            self.assertTrue(batches['reusable'], batches['reasons'])
            self.assertIn('scene/area-work/room.bin', build_cache.load_manifest(run, 'area')['files'])
            recorder.close({'status': 'passed'})
            closed = build_cache.load_manifest(run, 'batches')
            self.assertEqual(closed['files'], batches['files'])                 # close() settles it no further
            self.assertEqual(len(closed['attributed']), 1)

    def test_a_later_reuse_step_finds_the_same_outputs_as_a_run_without_the_overlap(self):
        with tempfile.TemporaryDirectory() as temp:
            old = Path(temp) / 'old'
            self.beside(old, overlap=False).close({'status': 'passed'})
            self.assertNotIn('scene/area-work/room.bin', build_cache.load_manifest(old, 'batches')['files'])
            new = Path(temp) / 'new'
            self.beside(new, overlap=True)                                      # not closed: mid-build
            self.assertTrue(build_cache.same_outputs(new, old, 'batches'))
            self.assertEqual(build_cache.output_delta(build_cache.load_manifest(new, 'batches'),
                                                      build_cache.ran_manifest(old, 'batches')), ([], None))

    def test_an_unattributable_pair_is_still_judged_at_the_end(self):
        """Settling at a stage's end leaves a pair no trace can give to either stage to close(): both refused."""
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / 'run'
            steps = [('area', [sys.executable, 'tools/x.py', '--scene', str(run / 'scene')]),
                     ('batches', [sys.executable, 'tools/y.py', '--scene', str(run / 'scene'), '--out',
                                  str(run / 'batches')])]
            (run / 'scene').mkdir(parents=True)
            recorder = build_cache.Recorder(run, steps, {})
            recorder.traced = True
            import time
            recorder.before('batches', steps[1][1])
            recorder.before('area', steps[0][1])
            time.sleep(0.01)
            (run / 'scene' / 'room.bin').write_bytes(b'room')
            (run / 'batches').mkdir()
            (run / 'batches' / 'room-batches.json').write_text('{}')
            time.sleep(0.01)
            for name in ('area', 'batches'):
                trace = Path(temp) / f'{name}.txt'
                trace.write_text('tools/x.py\n')                                  # traced, no write named
                recorder.after(name, {}, trace)
            # mid-build both still hold the shared file (nothing could settle it)
            self.assertIn('scene/room.bin', build_cache.load_manifest(run, 'batches')['files'])
            recorder.close({'status': 'passed'})
            for name in ('area', 'batches'):
                manifest = build_cache.load_manifest(run, name)
                self.assertFalse(manifest['reusable'], name)
                self.assertIn('outputs cannot be attributed', manifest['reasons'][-1])

    def test_foreign_directories(self):
        found = build_cache.foreign_directories(
            ['scene/area-work', 'scene/area-work/room', 'scene/area-work/room/source', 'batches', 'scene/own'],
            ['batches/out.json', 'scene/own/x.bin'], ['scene/area-work/room/source/part.bin'], ['scene/area-work'])
        self.assertEqual(found, {'scene/area-work', 'scene/area-work/room', 'scene/area-work/room/source'})
        self.assertEqual(build_cache.foreign_directories(['a/b'], [], [], []), set())

    def test_attribute_reads_native_folders(self):
        shared = ['intro-scene/area-work/bmbalyn/room.prt', 'intro-scene/area-work/bmbalyn/base.bsp']
        writes = {'intro-scene/area-work/bmbalyn/base.bsp'}
        self.assertIsNone(build_cache.attribute(shared, writes, set()))
        self.assertEqual(build_cache.attribute(shared, writes, set(), {'intro-scene/area-work/bmbalyn'}, set()), 0)
        self.assertEqual(build_cache.attribute(shared, set(), writes, {'chim-town-balmora'},
                                               {'intro-scene/area-work'}), 1)
        # a folder name that only starts the same is not the folder
        self.assertIsNone(build_cache.attribute(shared, writes, set(), {'intro-scene/area-work/bmbal'}, set()))

    @unittest.skipUnless(MANIFESTS, 'the read trace runs with the stage wrapper on POSIX')
    def test_the_trace_hook_records_the_folders_of_untraced_processes(self):
        """A native process started with a working folder or a run path on its command line lists that folder ('~');
        one started with neither lists nothing."""
        import shutil
        import subprocess
        true = shutil.which('true')
        if true is None:
            self.skipTest('no true executable')
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / 'run'
            (run / 'profile').mkdir(parents=True)
            (run / 'scene' / 'room').mkdir(parents=True)
            (run / 'scene' / 'room' / 'room.map').write_text('{}')
            (run / 'out').mkdir()
            self.assertTrue(build_cache.write_trace_hook(run, ROOT))
            target = run / 'profile' / build_profile.READS_FOLDER / 'stage.txt'
            code = ("import os, subprocess\nfrom pathlib import Path\nr = Path(os.environ['R'])\nt = os.environ['T']\n"
                    "subprocess.run([t, '-nopercent', 'room.map'], cwd=r / 'scene' / 'room', check=True)\n"
                    "subprocess.run([t, '-i', '/nonexistent/in.wav', str(r / 'out' / 'a.wav')], check=True)\n"
                    "subprocess.run([t, '-version'], check=True)\n")
            env = dict(os.environ, R=str(run), T=true, PYTHONPATH=str(run / 'profile' / build_profile.TRACE_HOOK_FOLDER),
                       **{build_profile.TRACE_ENV: str(target)})
            subprocess.run([sys.executable, '-c', code], env=env, check=True, cwd=str(ROOT))
            recorder = build_cache.Recorder.__new__(build_cache.Recorder)
            recorder.traced = True
            self.assertEqual(recorder.traced_native_folders(target), {'scene/room', 'out'})
            # the '~' lines are not repository reads
            lines = target.read_text().splitlines()
            self.assertTrue(any(line.startswith('~') for line in lines))
            self.assertEqual([line for line in lines if line.startswith('~')
                              and not line.startswith(build_cache.TRACE_MARKS)], [])

    @unittest.skipUnless(MANIFESTS, 'the read trace runs with the stage wrapper on POSIX')
    def test_the_trace_hook_records_run_folder_writes(self):
        """The generated hook, run in a child process, lists opens for writing, renames and removals in the run."""
        import subprocess
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / 'run'
            (run / 'profile').mkdir(parents=True)
            self.assertTrue(build_cache.write_trace_hook(run, ROOT))
            target = run / 'profile' / build_profile.READS_FOLDER / 'stage.txt'
            code = ("import os\nfrom pathlib import Path\nr = Path(os.environ['R'])\n"
                    "(r / 'a.txt').write_text('x')\nopen(r / 'b.tmp', 'wb').close()\nos.replace(r / 'b.tmp', r / 'b.txt')\n"
                    "(r / 'a.txt').read_text()\nos.remove(r / 'a.txt')\n"
                    "(r / 'x.log').write_text('t')\n(r / 'x.log').read_text()\n")
            env = dict(os.environ, R=str(run), PYTHONPATH=str(run / 'profile' / build_profile.TRACE_HOOK_FOLDER),
                       **{build_profile.TRACE_ENV: str(target)})
            subprocess.run([sys.executable, '-c', code], env=env, check=True)
            recorder = build_cache.Recorder.__new__(build_cache.Recorder)
            recorder.traced = True
            self.assertEqual(recorder.traced_writes(target), {'a.txt', 'b.tmp', 'b.txt', 'x.log'})
            self.assertEqual(recorder.diagnostic_reads(target), ['x.log'])


class DiagnosticOutputTests(unittest.TestCase):
    """BUILD-OUTPUTS-NOT-REPRODUCIBLE-33: tool logs ("0.306 seconds elapsed") and timing reports made a rerun
    stage's outputs differ, which refused every stage after it. They are diagnostics: not compared, and no stage
    may read one."""

    def manifests(self, run, old, new_files, old_files, modes=(420, 420)):
        for folder, files, mode in ((run, new_files, modes[0]), (old, old_files, modes[1])):
            target = folder / 'profile' / 'manifests'
            target.mkdir(parents=True)
            (folder / 'build-state.json').write_text('{}')
            (target / 'census.json').write_text(json.dumps({
                'schema': build_cache.MANIFEST_SCHEMA, 'stage': 'census', 'status': 'complete', 'reusable': True,
                'reasons': [], 'files': {k: {'size': 1, 'sha256': v, 'mode': mode} for k, v in files.items()},
                'links': {}, 'deleted': [], 'directories': [], 'deleted_directories': []}))

    def test_outputs_that_differ_only_in_diagnostics_are_the_same(self):
        same = {'scene/census.txt': 'a' * 64}
        cases = (({'scene/light.log': 'b' * 64}, {'scene/light.log': 'c' * 64}, True),
                 ({'chim-world/chim-stats.json': 'b' * 64}, {'chim-world/chim-stats.json': 'c' * 64}, True),
                 ({'scene/light.log': 'b' * 64}, {}, True),
                 ({'scene/table.json': 'b' * 64}, {'scene/table.json': 'c' * 64}, False))
        for new_extra, old_extra, expected in cases:
            with tempfile.TemporaryDirectory() as temp:
                run, old = Path(temp) / 'new', Path(temp) / 'old'
                self.manifests(run, old, dict(same, **new_extra), dict(same, **old_extra))
                self.assertIs(build_cache.same_outputs(run, old, 'census'), expected, new_extra)

    def test_a_read_only_reused_copy_has_the_same_outputs(self):
        """BUILD-REUSE-CUTOFF-MODE-36: the old run reused the stage by hard link (0o444); this run wrote the same
        bytes fresh (0o644). Same outputs; an executable bit that differs is still a difference."""
        files = {'bsp-scene/id1/maps/a.bsp': 'a' * 64}
        for modes, expected in (((0o644, 0o444), True), ((0o444, 0o644), True), ((0o755, 0o644), False)):
            with tempfile.TemporaryDirectory() as temp:
                run, old = Path(temp) / 'new', Path(temp) / 'old'
                self.manifests(run, old, files, files, modes)
                self.assertIs(build_cache.same_outputs(run, old, 'census'), expected, modes)

    def test_a_stage_that_reads_another_stages_diagnostic_is_not_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / 'run'
            steps = [('reader', [sys.executable, 'tools/x.py', '--scene', str(run / 'scene')])]
            (run / 'scene').mkdir(parents=True)
            recorder = build_cache.Recorder(run, steps, {})
            recorder.traced = True
            recorder.before('reader', steps[0][1])
            (run / 'scene' / 'out.txt').write_text('x')
            trace = Path(temp) / 'reads.txt'
            trace.write_text('>scene/out.txt\n<scene/own.log\n<other/compile.log\n')
            (run / 'scene' / 'own.log').write_text('mine')
            manifest = recorder.after('reader', {}, trace)
            self.assertFalse(manifest['reusable'])
            self.assertIn('read build diagnostics written by other stages', manifest['reasons'][-1])
            self.assertIn('other/compile.log', manifest['reasons'][-1])
            self.assertNotIn('own.log', manifest['reasons'][-1])

    def test_no_repository_code_reads_a_log_file(self):
        """Static half of the rule (the stage trace is the run-time half): every '.log' literal in tools/ is in a
        write, a removal, a message, or one of the reviewed uses below (none reads a stage's log)."""
        import re
        writes = re.compile(r"""open\([^)]*['"](w|a|ab|wb|w\+|x)['"]|\.open\(['"](w|a|ab|wb)['"]|write_text|write_bytes|"""
                            r"""stdout=|stderr=|unlink|help=|print\(|^\s*#|Error\(""")
        reviewed = {  # path: why it is not a stage reading another stage's log
            'tools/build.py': 'the builder names its own per-stage log under RUN/logs (run-private)',
            'tools/build_parallel.py': 'the scheduler names its own per-stage log under RUN/logs (run-private)',
            'tools/build_summary.py': 'the summary reads the engine log under RUN/logs (run-private) for warnings',
            'tools/build_cache.py': 'the diagnostic rule itself',
            'tools/build_aga.py': 'names the engine runtime log on the Amiga disk',
            'tools/prepare_world_regions.py': 'a region unit cache copy of its own logs',
            'tools/build_docker.py': 'host-side image build log', 'tools/run_docker.py': 'host-side logs',
            'tools/fsuae_headless_probe.py': 'emulator probe logs', 'tools/engine_smoke.py': 'the engine smoke (not a builder stage) reads the game console of its own emulator run', 'tools/package_opening.py': 'opening package',
            'tools/profile_demo.py': 'demo profiler', 'tools/capture_opening.py': 'opening capture',
            'tools/crossing_route.py': 'the crossing route (not a builder stage) reads the game console of its own emulator run',
            'tools/journey_smoke.py': 'the gameplay journey judge (not a builder stage) reads the step and console logs of its own emulator sessions',
            'tools/playthrough_report.py': 'the playthrough report (not a builder stage) reads the step and console '
                                           'logs of finished emulator runs, read-only, into one summary '
                                           '(PLAYTHROUGH-REPORT-FILES-73)',
            'tools/console_step_gaps.py': 'the console step measurement (not a builder stage) reads the step logs of '
                                          'earlier test sessions, read-only, to time their console commands',
            'tools/run_tests.py': 'test runner log', 'tools/world_estimate_sample.py': 'estimate sample tool logs',
            'tools/chimport.py': 'the island conversion tool (not a builder stage) quotes a failed cell process log',
            'tools/aw.py': 'the master builder command line (not a builder stage) names its own gate console log',
            'tools/aw_service.py': 'the build server (not a builder stage) names its own build console log',
            'tools/build_profile.py': 'the builder heartbeat (Heartbeat.check) only stats the size of a stage log under RUN/logs (run-private) to see whether it is silent; it never reads it',
            'tools/build_progress.py': 'the live progress (in the builder, not a stage) reads the last counted progress line of a running stage log under RUN/logs (run-private) for the ETA; never a stage input or output',
            'tools/toolkit_serve.py':'the Toolkit Monitor (not a builder stage) shows logs to a person, read-only',
            'tools/playtest_folder.py': 'the Toolkit Playtest page (not a builder stage) shows the game log of its own '
                                        'playtest to a person, read-only (TOOLKIT-PLAYTEST-LAUNCHER-75)',
            'tools/failure_clip.py': 'the failure clips of a test session (not a builder stage) read the game console of '
                                     'its own emulator run and write their own watch and cut logs (RUN-FAILURE-CLIP-AUTO-77)',
            'tools/monitor_read.py': 'the Toolkit Monitor reader (not a builder stage) shows logs to a person, read-only',
            'tools/chim_visibility_forecast.py': 'the start-up plan\'s forecast of the CHIM visibility units (in the '
                                                 'builder before the first stage, not a stage) reads the unit lines '
                                                 'of the chim log of an EARLIER run for their cost when that run has '
                                                 'no timing record; never a stage input or output '
                                                 '(BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76)',
            'tools/resource_plan.py': 'the resource plan (in the builder before the first stage, not a stage) reads '
                                      'the stair gate worker line in the log of an EARLIER run for its memory model; '
                                      'never a stage input or output',
            'tools/face_gallery.py': 'the face gallery page (not a builder stage) reads the game console of its own '
                                     'emulator session, read-only, to pair each still with its framing record',
            'tools/macro_library.py': 'the seen-in-play sweep verdict (not a builder stage) reads the game console of '
                                      'a sweep entry\'s own emulator session, read-only, for its place and proof lines '
                                      '(SEEN-IN-PLAY-SWEEP-73)',
            'tools/lookbook.py': 'the look book judge (not a builder stage) reads the prep.log of its own emulator '
                                 'session, read-only, to check that the composed camera marks were placed '
                                 '(RENDER-OVERFLOW-GUARD-73)',
            'tools/magic_casting.py': 'the casting tracker (not a builder stage) reads the game console of a finished '
                                      'casting session, read-only, for its cast and effect reads (MAGIC-CAST-TRACKER-74)',
            'tools/save_equivalence.py': 'the save and load equivalence comparison (not a builder stage) reads the '
                                         'game console of two finished emulator runs, read-only, for their state '
                                         'lists (SAVE-LOAD-EQUIVALENCE-REGRESSION-76)',
            'tools/save_ancestry.py': 'the save ancestry record (not a builder stage) reads the game console of a '
                                      'finished run, read-only, for the steps its batches completed '
                                      '(SAVE-ANCESTRY-75)',
            'tools/run_trail.py': 'the run trail (not a builder stage) reads the game console of a finished emulator '
                                  'run, read-only, for the walked route\'s points, stops and failures '
                                  '(DBG-WRITEMAP-ROUTE-77)',
            'tools/waypoint_presets.py': 'the waypoint library\'s walks command (not a builder stage) reads the game '
                                         'console of a finished emulator run, read-only, for which route files were '
                                         'walked to their end (DBG-READMAP-ROUTE-77)',
            'tools/route_spans.py': 'the route spans (not a builder stage) read the game console of finished walk '
                                    'runs, read-only, for the walked evidence of the saved routes; the image step '
                                    'reads only the committed digest config/route-stretches-walks.json '
                                    '(ROUTE-PIECES-NETWORK-77)',
            'tools/adf_image.py': 'the floppy exchange tool (not a builder stage) judges the game\'s logs on a floppy '
                                  'image by their names and first bytes for its content check, read-only, and never '
                                  'reads a stage\'s log (ADF-BOOTBLOCK-GUARD-77)'}
        found = []
        for path in sorted((ROOT / 'tools').rglob('*.py')):
            relative = path.relative_to(ROOT).as_posix()
            for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                # The Serial page names a fresh console capture for the bridge. Only this output
                # name is exempt. Any log read added elsewhere in the helper must still fail.
                if relative == 'tools/toolkit_serial.py' and line.strip() == (
                        'name = datetime.now(timezone.utc).strftime("serial-%Y%m%dT%H%M%SZ-") + '
                        'secrets.token_hex(4) + ".log"'):
                    continue
                if re.search(r"""\.log['"]""", line) and not writes.search(line) and relative not in reviewed:
                    found.append(f'{relative}:{number}: {line.strip()}')
        self.assertEqual(found, [])


# The keys of the ReuseCascadeTests fixture per stage key form: [the stage's sources digest, its setting names]
# (test_key_rules_are_pinned_to_the_key_form, BUILD-KEY-RULE-NO-FORM-51).
PINNED_KEY_RULES = {
    3: {'alpha': ['b84d2fd763575b0a', []], 'beta': ['b52506690b85fe52', []], 'delta': ['93d99519ee6e67fe', []],
        'gamma': ['4e83df8d84b34f8d', []]},
    # form 4 (BUILD-KEY-TOP-DEFAULTS-NAME-54): the import-time code lists only the defaults that run code, by name
    4: {'alpha': ['1cd1a3cd865af94c', []], 'beta': ['7fe8d18c1067045d', []], 'delta': ['e33a05cf3fae3a75', []],
        'gamma': ['a29f0b846cc94518', []]},
}


class ReuseCascadeTests(unittest.TestCase):
    """BUILD-REUSE-CASCADE-36: a fix that only added functions to a shared module rebuilt most of a build. Causes:
    BUILD-KEY-FUNCTION-DEFAULTS-TOP-36 (a new function changed every importer's key), BUILD-REUSE-RECORD-RETIRED-36
    (early cutoff found no record once the run a stage was reused from was retired),
    BUILD-DIAGNOSTIC-INPUT-REFUSED-36 (a stage reading another stage's report was never reusable)."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / 'repo'
        self.data = self.root / 'data'
        self.data.mkdir()
        make_repository(self.repository)

    def tearDown(self):
        self.temp.cleanup()

    def keys(self, top_format):
        index = build_cache.SourceIndex(self.repository, top_format=top_format)
        steps = steps_for(self.repository, self.root / 'run', self.data)
        return build_cache.fingerprint_steps(steps, self.root / 'run', metadata(), index)[0]

    def build(self, name, reuse_from=None, top_format=build_cache.STAGE_TOP_FORMAT):
        run = self.root / 'workspace' / name
        meta = dict(metadata(), runtime_version='0.0.0-dev1')
        index = build_cache.SourceIndex(self.repository, top_format=top_format)
        with contextlib.redirect_stdout(io.StringIO()):
            steps = build_cache.prepare(steps_for(self.repository, run, self.data), run, meta, reuse_from, 'copy', index)
            build.execute(steps, run, meta)
        state = json.loads((run / 'build-state.json').read_text())
        return run, state

    def reused(self, state):
        return sorted(name for name, row in state['stage_cache']['reused'].items() if not row.get('refused'))

    def test_a_new_function_with_literal_defaults_keeps_every_key(self):
        helper = self.repository / 'tools' / 'helper.py'
        before, before_1 = self.keys(2), self.keys(1)
        helper.write_text(HELPER + '\ndef added(path, flag=False, count=-1, names=("a", "b")):\n    return path\n')
        self.assertEqual(before, self.keys(2))                  # nothing reaches added(): no key changes
        self.assertNotEqual(before_1['alpha'], self.keys(1)['alpha'])  # format 1 (unit caches): still counted
        helper.write_text(HELPER + '\ndef added(path=print(1)):\n    return path\n')
        self.assertNotEqual(before['alpha'], self.keys(2)['alpha'])  # a default that runs code on import counts
        helper.write_text(HELPER.replace("name + ':'", "name + '='"))
        self.assertNotEqual(before['alpha'], self.keys(2)['alpha'])  # a reached edit still counts

    def test_key_rules_are_pinned_to_the_key_form(self):
        # BUILD-KEY-RULE-NO-FORM-51: a change of what the stage keys count (the files a stage reaches, how code is
        # cut into units, the setting names it reads) changed every record's key in place, so unchanged stages
        # rebuilt once. The keys this fixture gets are pinned per STAGE_TOP_FORMAT: a rule change fails here until
        # it raises the form and keeps the older form comparable (build_cache.comparable).
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        steps = steps_for(self.repository, self.root / 'run', self.data)
        components = build_cache.fingerprint_steps(steps, self.root / 'run', metadata(), index)[1]
        seen = {name: [build_cache.digest_json((parts.get('sources') or {}).get('by_file') or {})[:16],
                       sorted(parts.get('environment') or {})] for name, parts in sorted(components.items())}
        pinned = PINNED_KEY_RULES.get(build_cache.STAGE_TOP_FORMAT)
        self.assertIsNotNone(pinned, 'a new key form: pin its keys here: %s' % json.dumps(seen))
        self.assertEqual(seen, pinned, 'the stage key rules changed without a new key form: raise STAGE_TOP_FORMAT '
                         'and keep the older form comparable (or, for an edit of this fixture alone, pin again): '
                         + json.dumps(seen))

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_reuse_source_in_the_old_key_form_is_reused_whole(self):
        # form 3 -> 4 (BUILD-KEY-TOP-DEFAULTS-NAME-54), 2 -> 3 (BUILD-STAGE-KEY-WHOLE-CLASS-48), as 1 -> 2 before it
        first, _ = self.build('first-3', top_format=3)
        _, state = self.build('second-3', reuse_from=first)
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'delta', 'gamma'])
        self.assertEqual(state['stage_cache']['preflight']['unexpected_stages'], [])
        first, _ = self.build('first-2', top_format=2)
        _, state = self.build('second-2', reuse_from=first)
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'delta', 'gamma'])
        self.assertEqual(state['stage_cache']['preflight']['unexpected_stages'], [])
        first, _ = self.build('first', top_format=1)
        second, state = self.build('second', reuse_from=first)
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'delta', 'gamma'])
        self.assertEqual(state['stage_cache']['preflight']['unexpected_stages'], [])
        details = json.loads((second / 'profile' / 'fingerprints.json').read_text())
        self.assertEqual(build_cache.source_format(details['alpha']), build_cache.STAGE_TOP_FORMAT)  # the new form
        # A real edit against the old form is still seen.
        (self.repository / 'tools' / 'stage_d.py').write_text(STAGE_D.replace("'d:'", "'D:'"))
        _, state = self.build('third', reuse_from=first)
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'gamma'])
        self.assertIn('sources (tools/stage_d.py)', state['stage_cache']['not_reused']['delta'])

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_early_cutoff_survives_a_retired_reuse_source(self):
        first, _ = self.build('first')
        second, state = self.build('second', reuse_from=first)
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'delta', 'gamma'])
        kept = second / 'profile' / build_cache.RAN_FOLDER / 'beta.json'
        self.assertEqual(json.loads(kept.read_text())['files'], build_cache.load_manifest(first, 'beta')['files'])
        original = build_cache.load_manifest(first, 'alpha')
        shutil.rmtree(first)                                     # the first run is retired
        self.assertEqual(build_cache.ran_manifest(second, 'alpha')['files'], original['files'])
        # alpha runs again with the same outputs: the stages after it are still reused.
        stage_a = self.repository / 'tools' / 'stage_a.py'
        stage_a.write_text(STAGE_A.replace("    out = Path(", "    # same outputs, new code\n    out = Path("))
        third, state = self.build('third', reuse_from=second)
        self.assertEqual(self.reused(state), ['beta', 'delta', 'gamma'])
        self.assertFalse((third / 'profile' / 'reuse-fallback').exists())
        # A run made before the kept copy existed: the record comes from its reuse plan when nothing was left out.
        shutil.rmtree(second / 'profile' / build_cache.RAN_FOLDER)
        planned = build_cache.ran_manifest(second, 'beta')
        self.assertTrue(planned['from_plan'])
        self.assertEqual(planned['tree']['stage_hash'], build_cache.load_manifest(third, 'beta')['tree']['stage_hash'])
        self.assertIsNone(build_cache.planned_manifest(second, 'alpha'))  # gamma replaces one of its files

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_reused_stage_restores_its_whole_output_when_a_later_stage_runs_again(self):
        # BUILD-REUSE-REDUCED-RECORD-36: the second run reuses alpha without scratch.tmp (gamma, reused too,
        # deletes it) and records that reduced list; when gamma must run again in a third run, alpha has to come
        # back whole (from the record of the run where it really ran) or run again; never with a file missing.
        first, _ = self.build('first')
        second, state = self.build('second', reuse_from=first)
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'delta', 'gamma'])
        self.assertNotIn('alpha/scratch.tmp', build_cache.load_manifest(second, 'alpha')['files'])
        stage_c = self.repository / 'tools' / 'stage_c.py'
        stage_c.write_text(STAGE_C.replace("(scene / 'scratch.tmp').unlink()",
                                           "(scene / 'scratch.tmp').unlink()\nnew_code = 1"))
        third, state = self.build('third', reuse_from=second)        # gamma failed here: scratch.tmp missing
        self.assertEqual(state['status'], 'passed')
        self.assertNotIn('gamma', self.reused(state))
        self.assertTrue((third / 'alpha' / 'c.txt').is_file())
        self.assertFalse((third / 'alpha' / 'scratch.tmp').exists())    # gamma deleted it again

    @unittest.skipUnless(MANIFESTS, 'stage wrapper and manifests are exercised on POSIX')
    def test_a_short_record_is_checked_when_the_stage_key_changed_between_the_runs(self):
        # BUILD-REUSE-REDUCED-RECORD-36, second case: the v0.0.36-dev3 resume reused intro again because the full
        # record (key of the run where it ran) and the short one (key of the run that reused it) differed.
        first, _ = self.build('first', top_format=1)                       # old key form
        second, state = self.build('second', reuse_from=first)              # new key form, everything reused
        self.assertEqual(self.reused(state), ['alpha', 'beta', 'delta', 'gamma'])
        self.assertNotEqual(build_cache.ran_manifest(second, 'alpha')['fingerprint'],
                            build_cache.load_manifest(second, 'alpha')['fingerprint'])
        stage_c = self.repository / 'tools' / 'stage_c.py'
        stage_c.write_text(STAGE_C.replace("(scene / 'scratch.tmp').unlink()",
                                           "(scene / 'scratch.tmp').unlink()\nnew_code = 1"))
        third, state = self.build('third', reuse_from=second)
        self.assertEqual(state['status'], 'passed')
        self.assertNotIn('alpha', self.reused(state))
        # The reuse audit reads this reason as an explained rebuild (BUILD-REUSE-AUDIT-WITHOUT-REASON-36).
        import reuse_report
        reason = state['stage_cache']['not_reused'].get('alpha') or state['stage_cache']['reused']['alpha']['refused']
        self.assertRegex(reason, reuse_report.REDUCED_RECORD)
        self.assertEqual(reuse_report.classify('alpha', reason, {})[:2], ('FOLLOWS', 'reduced record'))
        audit = {row['stage']: row['class'] for row in reuse_report.report(third)['rows']}
        self.assertEqual(audit['alpha'], 'EXPECTED', audit)

    def test_a_read_of_another_stages_diagnostic_is_a_hashed_input(self):
        run = self.root / 'run'
        steps = [('reader', [sys.executable, 'tools/x.py', '--scene', str(run / 'scene')])]
        (run / 'scene').mkdir(parents=True)
        (run / 'chim-world').mkdir()
        (run / 'chim-world' / 'chim-stats.json').write_text('{"chunks": 3}')
        recorder = build_cache.Recorder(run, steps, {})
        recorder.traced = True
        recorder.before('reader', steps[0][1])
        (run / 'scene' / 'out.txt').write_text('x')
        trace = self.root / 'reads.txt'
        trace.write_text('>scene/out.txt\n<chim-world/chim-stats.json\n')
        manifest = recorder.after('reader', {}, trace)
        self.assertTrue(manifest['reusable'], manifest['reasons'])
        self.assertEqual(manifest['inputs']['chim-world/chim-stats.json'],
                         build_cache.sha256_file(run / 'chim-world' / 'chim-stats.json'))

    def test_seyda_build_records_and_flora_receipt_carry_no_run_path_or_time(self):
        import inspect
        import prepare_bounded_world
        import prepare_seyda_regions
        import prepare_world_flora
        run = self.root / 'workspace' / '2026_10_10_v0.0.0-dev1_full_abc1234'
        report = {'inputs': {'source_map': {'path': str(run / 'intro-scene' / 'seyda.map')}},
                  'candidate_path': str(run / 'actor-contact' / 'bounded-seyda' / 'sn000' / 'candidate.bsp'),
                  'tool': '/opt/tools/qbsp'}
        self.assertEqual(prepare_seyda_regions.neutral_paths(report, run),
                         {'inputs': {'source_map': {'path': 'intro-scene/seyda.map'}},
                          'candidate_path': 'actor-contact/bounded-seyda/sn000/candidate.bsp', 'tool': '/opt/tools/qbsp'})
        self.assertIn('neutral_paths(report, path_root)', inspect.getsource(prepare_bounded_world.build_candidate))
        convert = inspect.getsource(prepare_seyda_regions.convert)
        self.assertIn('path_root=path_root', convert)
        self.assertIn("full=neutral_paths(report,path_root)", convert)
        self.assertIn("path_root=task.get('path_root')", inspect.getsource(prepare_seyda_regions._build_region))
        self.assertNotIn("'seconds':", inspect.getsource(prepare_world_flora.prepare))


class ApplyTraceTests(unittest.TestCase):
    def test_storage_pool_loaded_by_the_reuse_step_is_not_outside_code(self):
        """The pool-mode reuse step loads tools/storage_pool.py; a third run must still reuse the second."""
        _, _, outside = build_cache.check_reads(['!/elsewhere/tools/storage_pool.py',
                                                 '!/elsewhere/tools/__pycache__/storage_pool.cpython-312.pyc',
                                                 '!/elsewhere/tools/converter.py'], None, set(), '/repo')
        self.assertEqual(sorted(outside), ['/elsewhere/tools/converter.py'])


class SharedParseTests(unittest.TestCase):
    """Every SourceIndex of a process shares one parse per source text (_PARSE_MEMO / _SYMBOL_MEMO): a shared
    result is the one a fresh parse gives, and an edited file (new text) is parsed again."""

    def test_shared_parse_equals_a_fresh_parse_and_an_edit_parses_again(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'tools').mkdir()
            (root / 'config').mkdir()
            (root / 'tools' / 'stage.py').write_text('import helper\nhelper.run()\n', encoding='utf-8')
            text = "def run():\n    open('config/a.json')\n"
            (root / 'tools' / 'helper.py').write_text(text, encoding='utf-8')
            (root / 'tools' / 'other.py').write_text('X = 1\n', encoding='utf-8')
            (root / 'config' / 'a.json').write_text('{}', encoding='utf-8')
            stage = root / 'tools' / 'stage.py'
            first = build_cache.SourceIndex(root)
            closure = first.closure(stage)
            self.assertEqual(first._parse('tools/helper.py'), build_cache._parse_text(text))
            self.assertEqual(build_cache.SourceIndex(root).closure(stage), closure)
            self.assertEqual(build_cache.SourceIndex(root).digest(stage), first.digest(stage))
            (root / 'tools' / 'helper.py').write_text('import other\n' + text, encoding='utf-8')
            edited = build_cache.SourceIndex(root)
            self.assertNotIn('tools/other.py', closure[0])
            self.assertIn('tools/other.py', edited.closure(stage)[0])
            self.assertNotEqual(edited.digest(stage), first.digest(stage))


class SchedulingKeysTest(unittest.TestCase):
    """BUILD-REUSE-SCHEDULER-TOP-45: an edit to the pool scheduling functions of tools/build_parallel.py (their bodies,
    their default values, adding or removing one) keys no stage, NPC gallery face or stair walk; an edit to code the
    stage really reaches still does."""

    STAGE = 'from build_parallel import ordered_map, governed_map\nordered_map(print, [])\ngoverned_map(print, [])\n'

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'tools').mkdir()
        self.source = (ROOT / 'tools' / 'build_parallel.py').read_text(encoding='utf-8')
        (self.root / 'tools' / 'stage.py').write_text(self.STAGE, encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def key(self, source, top_format):
        (self.root / 'tools' / 'build_parallel.py').write_text(source, encoding='utf-8', newline='\n')
        index = build_cache.SourceIndex(self.root, scope='units', top_format=top_format)
        selected, uncertain = index.selection(self.root / 'tools' / 'stage.py')
        self.assertFalse(uncertain)
        return selected['tools/build_parallel.py']

    def test_scheduling_edits_keep_the_key(self):
        source = self.source
        edits = {
            'scheduling body': source.replace('    return 1.0\n', '    return 0.25\n', 1),
            'scheduling default added': source.replace("label='pool', cost=None, item_mib=None):",
                                                       "label='pool', cost=None, item_mib=None, spare=2):", 1),
            'scheduling default on a new parameter': source.replace('def _grow_seconds():\n',
                                                                    'def _grow_seconds(step=1.0):\n', 1),
        }
        for top_format in build_cache.TOP_FORMATS:
            base = self.key(source, top_format)
            for name, edited in edits.items():
                self.assertNotEqual(edited, source, name)
                self.assertEqual(self.key(edited, top_format), base, '%s rekeyed (top format %d)' % (name, top_format))

    def test_v044_scheduler_matches_v045(self):
        """The v0.0.44 -> v0.0.45 change itself: no _grow_seconds, no _sized_map, no item_mib."""
        source = self.source
        start, end = source.index('def _grow_seconds():'), source.index('# Results an ordered map may hold')
        older = source[:start] + source[end:]
        start, end = older.index('def _sized_map('), older.index('\nDEPENDENCIES = {')
        older = older[:start] + older[end + 1:]
        older = older.replace(', cost=None, item_mib=None):', ', cost=None):', 1)
        self.assertNotEqual(older, source)
        for top_format in build_cache.TOP_FORMATS:
            self.assertEqual(self.key(older, top_format), self.key(source, top_format), 'top format %d' % top_format)

    def test_reached_code_still_rekeys(self):
        source = self.source
        base = self.key(source, 1)
        constant = source.replace('\nWINDOW = 4\n', '\nWINDOW = 5\n', 1)
        self.assertNotEqual(constant, source)
        self.assertNotEqual(self.key(constant, 1), base, 'an import-time constant must still rekey')
        start = source.index('def ordered_map(')
        body = source.index('\n', start)
        reached = source[:body] + '\n    _changed = 1' + source[body:]
        self.assertNotEqual(self.key(reached, 1), base, 'a reached function must still rekey')


class SchedulingConstantsTest(unittest.TestCase):
    """BUILD-REUSE-SCHEDULER-TOP-45 part 2: the legacy-map stair walk key changed between v0.0.44 (c84f8506) and v0.0.45
    (c9099fb8) only through the import-time code of tools/stair_parallel.py, where v0.0.45 added two pool sizing
    constants (UNIT_MIN_HEAVY, COST_POOL). A sizing constant (SCHEDULING_CONSTANTS) keys no walk; any other
    import-time edit there still does."""
    WALKER = 'from stair_parallel import walk_unit\nwalk_unit(None)\n'
    PATH = 'tools/stair_parallel.py'
    READERS = {'unit_size', 'plan_units', 'check'}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'tools').mkdir()
        self.source = (ROOT / self.PATH).read_text(encoding='utf-8')
        (self.root / 'tools' / 'walker.py').write_text(self.WALKER, encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def key(self, source, top_format=2):
        (self.root / self.PATH).write_text(source, encoding='utf-8', newline='\n')
        index = build_cache.SourceIndex(self.root, scope='units', top_format=top_format)
        selected, uncertain = index.selection(self.root / 'tools' / 'walker.py')
        self.assertFalse(uncertain)
        return selected[self.PATH]

    def test_v044_stair_pool_matches_v045(self):
        source = self.source
        older = '\n'.join(line for line in source.split('\n')
                          if not line.startswith(('UNIT_MIN_HEAVY', 'COST_POOL'))
                          and not line.lstrip().startswith('# room walking about a second a step'))
        self.assertNotEqual(older, source)
        for top_format in build_cache.TOP_FORMATS:
            self.assertEqual(self.key(older, top_format), self.key(source, top_format), 'top format %d' % top_format)

    def test_sizing_constants_keep_the_key_other_top_level_edits_change_it(self):
        source = self.source
        base = self.key(source)
        for old, new in (('\nUNIT_MAX = 128 ', '\nUNIT_MAX = 64 '), ('\nUNIT_MIN = 16 ', '\nUNIT_MIN = 8 '),
                         ("\nCOST_POOL = 'image-stair-walk'", "\nCOST_POOL = 'stair-walk-2'")):
            self.assertIn(old, source)
            self.assertEqual(self.key(source.replace(old, new, 1)), base, old)
        self.assertIn('\n_SCENES_KEPT = 2\n', source)
        self.assertNotEqual(self.key(source.replace('\n_SCENES_KEPT = 2\n', '\n_SCENES_KEPT = 3\n', 1)), base)
        start = source.index('def walk_unit(')
        body = source.index('\n', start)
        self.assertNotEqual(self.key(source[:body] + '\n    _changed = 1' + source[body:]), base)

    def test_every_sizing_constant_is_a_one_line_literal_read_only_by_the_pool_sizing(self):
        import ast
        tree = ast.parse(self.source)
        listed = {name for path, name in build_cache.SCHEDULING_CONSTANTS if path == self.PATH}
        self.assertEqual({path for path, _ in build_cache.SCHEDULING_CONSTANTS}, {self.PATH})
        found = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                found[node.targets[0].id] = node
        for name in sorted(listed):
            node = found.get(name)
            self.assertIsNotNone(node, name)
            self.assertEqual(node.lineno, node.end_lineno, name)
            ast.literal_eval(node.value)
        readers = set()
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                if any(isinstance(n, ast.Name) and n.id in listed for n in ast.walk(node)):
                    readers.add(node.name)
        self.assertLessEqual(readers, self.READERS)
        # no other module names them
        pattern = re.compile(r'\b(%s)\b' % '|'.join(sorted(listed)))
        for folder in ('tools', 'src'):
            for path in (ROOT / folder).rglob('*.py'):
                relative = path.relative_to(ROOT).as_posix()
                if relative in (self.PATH, 'tools/build_cache.py'):
                    continue
                self.assertIsNone(pattern.search(path.read_text(encoding='utf-8', errors='replace')), relative)


if __name__ == '__main__':
    unittest.main()


NARROW = '''
import os
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def run(mode):
    if mode == 'list':
        return ','.join(sorted(os.listdir(ROOT / 'config')))
    if mode == 'child':
        env = {'PATH': os.environ.get('PATH', '')}
        return subprocess.run([sys.executable, '-c', 'print(7)'], env=env, capture_output=True, text=True).stdout
    return fast() if mode == 'fast' else slow()
def fast():
    return 'fast:' + (ROOT / 'config' / 'fast.json').read_text()
def slow():
    return 'slow:' + (ROOT / 'config' / 'slow.json').read_text()
'''
STAGE_N = '''
import sys
from pathlib import Path
import narrow
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'n.txt').write_text(narrow.run(sys.argv[sys.argv.index('--mode') + 1]))
'''


@unittest.skipUnless(MANIFESTS, 'stage wrapper, trace and manifests are exercised on POSIX')
class NarrowedReuseTests(unittest.TestCase):
    """B7 (v0.0.42), BUILD-REUSE-KEYS-TOO-BROAD-35: a stage whose key changed only in code or files it never ran or
    read is reused (its record of what it used is unchanged); a change to what it used rebuilds it."""
    # in this order each stage waits for the one before it (the default chain): a stage after a rebuilt one
    # whose outputs changed runs again (early cutoff), so the narrowed ones come first
    MODES = ('fast', 'list', 'slow', 'child')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / 'repo'
        make_repository(self.repository)
        (self.repository / 'tools' / 'narrow.py').write_text(NARROW)
        (self.repository / 'tools' / 'stage_n.py').write_text(STAGE_N)
        (self.repository / 'config' / 'fast.json').write_text('"f1"')
        (self.repository / 'config' / 'slow.json').write_text('"s1"')

    def tearDown(self):
        self.temp.cleanup()

    def steps(self, run):
        return [(mode, [sys.executable, str(self.repository / 'tools' / 'stage_n.py'), '--mode', mode,
                        '--out', str(run / mode)]) for mode in self.MODES]

    def build(self, name, reuse_from=None):
        run = self.root / 'workspace' / name
        meta = dict(metadata(), runtime_version='0.0.0-dev1')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            steps = build_cache.prepare(self.steps(run), run, meta, reuse_from, 'copy',
                                        build_cache.SourceIndex(self.repository))
            build.execute(steps, run, meta)
        state = json.loads((run / 'build-state.json').read_text())
        self.assertEqual(state['status'], 'passed')
        return run, state, output.getvalue()

    def reused(self, state):
        return sorted(name for name, row in state['stage_cache']['reused'].items() if not row.get('refused'))

    def outputs(self, run):
        return {mode: (run / mode / 'n.txt').read_text() for mode in self.MODES}

    def edit(self, relative, old, new):
        path = self.repository / relative
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def test_records_name_what_each_stage_used(self):
        first, _, _ = self.build('first')
        fast = build_cache.load_manifest(first, 'fast')['used']
        self.assertTrue(fast['complete'], fast)
        self.assertIn('fast', fast['units']['tools/narrow.py'])
        self.assertNotIn('slow', fast['units']['tools/narrow.py'])
        self.assertEqual(sorted(fast['data']), ['config/fast.json'])
        self.assertEqual(list(build_cache.load_manifest(first, 'list')['used']['listed']), ['L:config'])
        child = build_cache.load_manifest(first, 'child')['used']
        self.assertFalse(child['complete'])
        self.assertIn('without the trace', child['why'][0])

    def test_unused_code_change_reuses_byte_identically_and_used_change_rebuilds(self):
        first, _, _ = self.build('first')
        # every key changes (each stage can reach slow()), but only the slow stage ran it
        self.edit('tools/narrow.py', "'slow:'", "'SLOW:'")
        second, state, printed = self.build('second', reuse_from=first)
        self.assertEqual(self.reused(state), ['fast', 'list'])
        self.assertIn('sources (tools/narrow.py)', state['stage_cache']['not_reused']['slow'])
        self.assertIn('sources (tools/narrow.py)', state['stage_cache']['not_reused']['child'])   # incomplete record
        self.assertEqual(sorted(state['stage_cache']['narrowed']), ['fast', 'list'])
        self.assertIn('never ran or read: tools/narrow.py', printed)
        fresh, _, _ = self.build('fresh')
        self.assertEqual(self.outputs(second), self.outputs(fresh))
        self.assertEqual(self.outputs(second)['slow'], 'SLOW:"s1"')
        # the reused run is a source again (its record is the one where the stage ran)
        self.edit('config/slow.json', 's1', 's2')
        third, state, _ = self.build('third', reuse_from=second)
        self.assertEqual(self.reused(state), ['fast', 'list'])
        self.assertEqual(self.outputs(third)['slow'], 'SLOW:"s2"')
        # a change to what the fast stage used rebuilds it
        self.edit('tools/narrow.py', "'fast:'", "'FAST:'")
        fourth, state, _ = self.build('fourth', reuse_from=third)
        self.assertIn('sources (tools/narrow.py)', state['stage_cache']['not_reused']['fast'])
        self.assertEqual(self.outputs(fourth)['fast'], 'FAST:"f1"')

    def test_a_new_file_in_a_listed_folder_rebuilds_the_lister(self):
        first, _, _ = self.build('first')
        (self.repository / 'config' / 'new.json').write_text('{}')
        self.edit('tools/narrow.py', "'slow:'", "'SLOW:'")
        second, state, _ = self.build('second', reuse_from=first)
        self.assertEqual(self.reused(state), ['fast'])
        self.assertIn('new.json', self.outputs(second)['list'])

    def test_off_and_predict(self):
        first, _, _ = self.build('first')
        self.edit('tools/narrow.py', "'slow:'", "'SLOW:'")
        predicted = build_cache.predict(first, root=self.repository)
        self.assertEqual(sorted(name for name, reason in predicted.items() if reason is None), ['fast', 'list'])
        with patch.dict(os.environ, {build_cache.NARROWING_ENV: 'off'}):
            _, state, _ = self.build('off', reuse_from=first)
        self.assertEqual(self.reused(state), [])

    def test_a_file_a_cache_keyed_counts_whole(self):
        """BUILD-KEY-UNIT-RESTORED-CODE-52: a stage that took a result from a cache used the code the cache keys,
        though none of it ran ('=' lines, pass_cache.covered_lines): the file counts whole in its record, also when
        some of its code did run, so an edit anywhere in it is seen."""
        index = build_cache.SourceIndex(self.repository)
        record = build_cache.used_record(['#v2', '@tools/narrow.py\tfast', '=tools/narrow.py'], index)
        self.assertTrue(record['complete'], record.get('why'))
        self.assertEqual(record['data'].get('tools/narrow.py'), index.files['tools/narrow.py'])
        self.assertNotIn('=tools/narrow.py', record['data'])
        plain = build_cache.used_record(['#v2', '@tools/narrow.py\tfast'], index)
        self.assertNotIn('tools/narrow.py', plain['data'])

    def test_trace_form_one_records_are_never_narrowed(self):
        index = build_cache.SourceIndex(self.repository)
        record = build_cache.used_record(['tools/narrow.py', '@tools/narrow.py\tfast'], index)
        self.assertFalse(record['complete'])
        self.assertIn('trace form 1', record['why'][0])


# the slow stage's code edited so that it writes the same output (a local name for the text it reads)
SLOW_BEFORE = "    return 'slow:' + (ROOT / 'config' / 'slow.json').read_text()\n"
SLOW_AFTER = "    text = (ROOT / 'config' / 'slow.json').read_text()\n    return 'slow:' + text\n"


@unittest.skipUnless(MANIFESTS, 'stage wrapper, trace and manifests are exercised on POSIX')
class ProvenEqualSourcesTests(unittest.TestCase):
    """BUILD-STAGE-KEY-EQUAL-EDITS-66: a stage whose sources differ only by edits build_cache.PROVEN_EQUAL_SOURCES
    lists for it, each from exactly the recorded value to exactly this checkout's, is reused (the stage-key twin of
    unit_store.LEGACY_SOURCES); any other value, file or key part rebuilds it as before. The v0.0.66-dev3 line: the
    chim stage's key moved for a renamed local import and for engine structure fields no size it reads depends on."""
    MODES = NarrowedReuseTests.MODES
    setUp = NarrowedReuseTests.setUp
    tearDown = NarrowedReuseTests.tearDown
    steps = NarrowedReuseTests.steps
    build = NarrowedReuseTests.build
    reused = NarrowedReuseTests.reused
    outputs = NarrowedReuseTests.outputs
    edit = NarrowedReuseTests.edit

    def recorded(self, run, stage, path='tools/narrow.py'):
        details = json.loads((run / 'profile' / 'fingerprints.json').read_text())
        return details[stage]['sources']['by_file'][path]

    def test_a_proven_edit_reuses_the_stage_with_the_outputs_of_a_fresh_build(self):
        first, _, _ = self.build('first')
        self.edit('tools/narrow.py', SLOW_BEFORE, SLOW_AFTER)
        # without an entry the slow stage ran the edited code: it runs again (narrowing cannot take it)
        second, state, _ = self.build('second', reuse_from=first)
        self.assertEqual(self.reused(state), ['fast', 'list'])
        self.assertIn('sources (tools/narrow.py)', state['stage_cache']['not_reused']['slow'])
        old, new = self.recorded(first, 'slow'), self.recorded(second, 'slow')
        self.assertNotEqual(old, new)
        table = {'slow': {'tools/narrow.py': ((old, new),)}}
        with patch.dict(build_cache.PROVEN_EQUAL_SOURCES, table):
            third, state, printed = self.build('third', reuse_from=first)
            predicted = build_cache.predict(first, root=self.repository)
        self.assertEqual(self.reused(state), ['fast', 'list', 'slow'])
        self.assertEqual(state['stage_cache']['proven'], {'slow': ['tools/narrow.py']})
        self.assertIn('proven to change none of its outputs (PROVEN_EQUAL_SOURCES): tools/narrow.py', printed)
        self.assertIsNone(predicted['slow'])
        self.assertIn('child', state['stage_cache']['not_reused'])     # no entry: compared as before
        fresh, _, _ = self.build('fresh')
        self.assertEqual(self.outputs(third), self.outputs(fresh))
        self.assertEqual(self.outputs(third), self.outputs(first))

    def test_any_other_value_file_or_stage_rebuilds(self):
        first, _, _ = self.build('first')
        old = self.recorded(first, 'slow')
        self.edit('tools/narrow.py', SLOW_BEFORE, SLOW_AFTER)
        other = 'units4:' + '0' * 64
        for table in ({'slow': {'tools/narrow.py': ((old, other),)}},             # another new value
                      {'slow': {'tools/narrow.py': ((other, old),)}},             # another recorded value
                      {'slow': {'tools/stage_n.py': ((old, other),)}},            # another file
                      {'fast-and-slow': {'tools/narrow.py': ((old, other),)}}):   # another stage
            with patch.dict(build_cache.PROVEN_EQUAL_SOURCES, table):
                _, state, _ = self.build('try-%d' % len(list((self.root / 'workspace').iterdir())), reuse_from=first)
            self.assertNotIn('slow', self.reused(state), table)
            self.assertNotIn('proven', state['stage_cache'], table)

    def test_only_listed_source_pairs_count(self):
        def parts(by_file, **other):
            return dict({'sources': {'by_file': by_file}, 'stage': 's'}, **other)
        table = {'s': {'a.py': (('a1', 'a2'),), 'b.h': (('b1', 'b2'),)}}
        files = build_cache.proven_equal_files
        self.assertEqual(files('s', parts({'a.py': 'a1', 'c': 'c'}), parts({'a.py': 'a2', 'c': 'c'}), table), ['a.py'])
        self.assertEqual(files('s', parts({'a.py': 'a1', 'b.h': 'b1'}), parts({'a.py': 'a2', 'b.h': 'b2'}), table),
                         ['a.py', 'b.h'])
        # a changed file the table does not list, a reversed pair, an unchanged key, another key part
        self.assertIsNone(files('s', parts({'a.py': 'a1', 'c': 'c'}), parts({'a.py': 'a2', 'c': 'd'}), table))
        self.assertIsNone(files('s', parts({'a.py': 'a2'}), parts({'a.py': 'a1'}), table))
        self.assertIsNone(files('s', parts({'a.py': 'a1'}), parts({'a.py': 'a1'}), table))
        self.assertIsNone(files('s', parts({'a.py': 'a1'}, environment={'X': '1'}),
                                parts({'a.py': 'a2'}, environment={'X': '2'}), table))
        self.assertIsNone(files('t', parts({'a.py': 'a1'}), parts({'a.py': 'a2'}), table))
        # a file that appears or goes is no pair either
        self.assertIsNone(files('s', parts({}), parts({'a.py': 'a2'}), table))

    def test_the_table_names_files_of_the_repository_in_pairs(self):
        for stage, files in build_cache.PROVEN_EQUAL_SOURCES.items():
            self.assertTrue(stage and files, stage)
            for path, pairs in files.items():
                self.assertTrue((ROOT / path).is_file(), path)
                self.assertTrue(pairs, path)
                for pair in pairs:
                    self.assertEqual(len(pair), 2, path)
                    self.assertTrue(all(isinstance(value, str) and value for value in pair), path)
                    self.assertNotEqual(pair[0], pair[1], path)


TABLED = '''HOST = {'raiserank', 'showmap'}
EFFECTS = {'showmap'}


def lookup(name):
    return name in HOST
'''
TABLE_USER = '''from tabled import EFFECTS
import tabled


def effect(name):
    return name in EFFECTS


def known(name):
    return tabled.lookup(name)
'''
WHOLE_STAGE = '''import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from tabled import lookup  # noqa: E402


def identity():
    h = hashlib.sha256()
    for path in sorted((ROOT / 'tools' / 'compiler').glob('*.py')):
        h.update(path.read_bytes())
    return h.hexdigest()


if __name__ == '__main__':
    print(identity(), lookup('raiserank'))
'''


class TableAndWholeReadTests(unittest.TestCase):
    """BUILD-MWSCRIPT-STAGE-REUSED-COMPILER-CHANGED-59: the mwscript stage was reused from 1 November to the v0.0.59
    release although its compiler changed (functions.HOST gained RaiseRank, ShowRestMenu, ...): its record of what it
    used held only the functions that ran, and a literal table is a unit of its own that no call names. A table the
    recorded code names is in the record; a stage whose code reads .py files whole (compiler_identity) is narrowed
    only by a record that has them whole."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repository = Path(self.temp.name) / 'repo'
        make_repository(self.repository)
        (self.repository / 'tools' / 'tabled.py').write_text(TABLED)
        (self.repository / 'tools' / 'table_user.py').write_text(TABLE_USER)
        (self.repository / 'tools' / 'compiler').mkdir()
        (self.repository / 'tools' / 'compiler' / 'functions.py').write_text(TABLED)
        (self.repository / 'tools' / 'whole_stage.py').write_text(WHOLE_STAGE)

    def tearDown(self):
        self.temp.cleanup()

    def index(self):
        return build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)

    def edit(self, relative, old, new):
        path = self.repository / relative
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def test_a_table_the_code_names_is_recorded(self):
        record = build_cache.used_record(['#v2', '@tools/tabled.py\t<module>', '@tools/tabled.py\tlookup'], self.index())
        self.assertTrue(record['complete'], record.get('why'))
        self.assertIn('HOST', record['units']['tools/tabled.py'])
        self.assertNotIn('EFFECTS', record['units']['tools/tabled.py'])       # no recorded code names it

    def test_a_table_imported_from_another_module_is_recorded(self):
        record = build_cache.used_record(['#v2', '@tools/table_user.py\t<module>', '@tools/table_user.py\teffect',
                                          '@tools/tabled.py\t<module>'], self.index())
        self.assertIn('EFFECTS', record['units']['tools/tabled.py'])
        record = build_cache.used_record(['#v2', '@tools/table_user.py\t<module>', '@tools/table_user.py\tknown',
                                          '@tools/tabled.py\t<module>', '@tools/tabled.py\tlookup'], self.index())
        self.assertIn('HOST', record['units']['tools/tabled.py'])

    def test_a_table_edit_in_code_that_ran_changes_the_record(self):
        lines = ['#v2', '@tools/whole_stage.py\t<module>', '@tools/whole_stage.py\tidentity',
                 '@tools/tabled.py\t<module>', '@tools/tabled.py\tlookup']
        record = build_cache.used_record(lines, self.index())
        with patch.object(build_cache, 'ran_manifest', return_value={'used': record}):
            self.assertEqual(build_cache.narrowed_unchanged(Path('old'), 'stage', self.index()), (True, None))
            self.edit('tools/tabled.py', "'raiserank', ", "'raiserank', 'lowerrank', ")
            same, why = build_cache.narrowed_unchanged(Path('old'), 'stage', self.index())
        self.assertFalse(same)
        self.assertIn('tools/tabled.py', why)

    def test_code_read_whole_needs_a_record_that_has_it_whole(self):
        script = self.repository / 'tools' / 'whole_stage.py'
        import stage_record
        self.assertEqual(stage_record.whole_code_reads(self.index(), script), {'tools/compiler/functions.py'})
        ran = ['#v2', '@tools/whole_stage.py\t<module>', '@tools/whole_stage.py\tidentity',
               '@tools/tabled.py\t<module>', '@tools/tabled.py\tlookup', 'tools/compiler/functions.py']
        # the file was imported somewhere and read whole: as an import only, the record does not narrow the key
        old = build_cache.used_record(ran + ['@tools/compiler/functions.py\t<module>'], self.index())
        with patch.object(build_cache, 'ran_manifest', return_value={'used': old}):
            same, why = build_cache.narrowed_unchanged(Path('old'), 'stage', self.index(), script)
        self.assertFalse(same)
        self.assertIn('tools/compiler/functions.py', why)
        # with the stage's '=' line (prepare_mwscript.note_compiler_read) it does, until that file changes
        new = build_cache.used_record(ran + ['@tools/compiler/functions.py\t<module>', '=tools/compiler/functions.py'],
                                      self.index())
        with patch.object(build_cache, 'ran_manifest', return_value={'used': new}):
            self.assertEqual(build_cache.narrowed_unchanged(Path('old'), 'stage', self.index(), script), (True, None))
            self.edit('tools/compiler/functions.py', "'showmap'}\nEFFECTS", "'showmap', 'getpcsleep'}\nEFFECTS")
            same, why = build_cache.narrowed_unchanged(Path('old'), 'stage', self.index(), script)
        self.assertFalse(same)
        self.assertIn('tools/compiler/functions.py', why)


class KeyWalkListingTests(unittest.TestCase):
    """BUILD-REUSE-KEY-WALK-LISTED-51: the CHIM world stages' records listed almost every folder of the checkout (the
    SourceIndex walk behind an in-stage cache key), so a new bug page refused their narrowed reuse. A listing whose
    innermost checkout frame is an OUTPUT_NEUTRAL module is not a listing of the stage; any other still is."""

    def test_a_listing_by_the_key_code_is_not_the_stages(self):
        import subprocess
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            root, run = temp / 'repo', temp / 'run'
            for folder in ('tools', 'config', 'docs'):
                (root / folder).mkdir(parents=True)
            (root / 'tools' / 'build_cache.py').write_text("import os\ndef walk():\n    return os.listdir('config')\n")
            (root / 'tools' / 'stage.py').write_text(
                "import os, sys\nsys.path.insert(0, 'tools')\nimport build_cache\nbuild_cache.walk()\n"
                "print(os.listdir('docs'))\n")
            self.assertTrue(build_cache.write_trace_hook(run, root))
            target = run / 'profile' / 'reads' / 'stage.txt'
            hook = run / 'profile' / build_profile.TRACE_HOOK_FOLDER
            environment = dict(os.environ, PYTHONPATH=str(hook), **{build_profile.TRACE_ENV: str(target)})
            subprocess.run([sys.executable, 'tools/stage.py'], cwd=root, env=environment, check=True,
                           capture_output=True)
            lines = target.read_text().splitlines()
        self.assertIn('#Ldocs', lines)
        self.assertNotIn('#Lconfig', lines)

    def test_an_open_by_the_key_code_is_not_the_stages(self):
        # BUILD-STAGE-READS-UNFINGERPRINTED-48 (v0.0.51): an in-stage unit cache key hashes the source text it
        # reaches (SourceIndex in build_cache.py); those opens were stage reads, so the area and room stages were
        # refused on every reuse. The stage's own opens, and its later real import of a file the key opened, count.
        import subprocess
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            root, run = temp / 'repo', temp / 'run'
            for folder in ('tools', 'config'):
                (root / folder).mkdir(parents=True)
            (root / 'tools' / 'build_cache.py').write_text(
                "def digest(path):\n    with open(path) as f:\n        return len(f.read())\n")
            (root / 'tools' / 'hashed.py').write_text("VALUE = 1\n")
            (root / 'tools' / 'later.py').write_text("VALUE = 2\n")
            (root / 'config' / 'own.json').write_text("{}\n")
            (root / 'tools' / 'stage.py').write_text(
                "import sys\nsys.path.insert(0, 'tools')\nimport build_cache\n"
                "build_cache.digest('tools/hashed.py')\nbuild_cache.digest('tools/later.py')\n"
                "open('config/own.json').read()\nimport later\n")
            self.assertTrue(build_cache.write_trace_hook(run, root))
            target = run / 'profile' / 'reads' / 'stage.txt'
            hook = run / 'profile' / build_profile.TRACE_HOOK_FOLDER
            environment = dict(os.environ, PYTHONPATH=str(hook), **{build_profile.TRACE_ENV: str(target)})
            subprocess.run([sys.executable, 'tools/stage.py'], cwd=root, env=environment, check=True,
                           capture_output=True)
            lines = target.read_text().splitlines()
        self.assertNotIn('tools/hashed.py', lines)       # hashed by the key code only
        self.assertIn('config/own.json', lines)          # the stage's own read
        self.assertIn('tools/later.py', lines)           # hashed, then imported for real by the stage


class CompilerReadsTests(unittest.TestCase):
    """BUILD-CHIM-RECORD-COMPILER-INCOMPLETE-51: a stage that started a C compiler on checkout files had an
    incomplete record ("started cc with a checkout path"), so it was never reused when only its key's sources changed.
    The hook now writes what the compiler reads of the checkout ('^': the sources on its command line and their
    #include "..." closure through its -I folders), and the record counts them as data."""

    @unittest.skipUnless(os.name == 'posix' and shutil.which('cc'), 'a POSIX C compiler')
    def test_a_compiler_run_is_recorded_with_what_it_reads(self):
        import subprocess
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            root, run = temp / 'repo', temp / 'run'
            for folder in ('tools', 'engine/inc', 'engine/src'):
                (root / folder).mkdir(parents=True)
            (root / 'engine/src/zone.c').write_text('#include "zone.h"\nint zone(void){return SIZE;}\n')
            (root / 'engine/inc/zone.h').write_text('#include "common.h"\n#define SIZE 4\n')
            (root / 'engine/inc/common.h').write_text('/* nothing */\n')
            (root / 'engine/src/unrelated.c').write_text('int unrelated;\n')
            (root / 'tools/stage.py').write_text(
                "import subprocess, sys\nsubprocess.run(['cc', '-fsyntax-only', '-Iengine/inc', 'engine/src/zone.c'],"
                " check=True)\n")
            self.assertTrue(build_cache.write_trace_hook(run, root))
            target = run / 'profile' / 'reads' / 'stage.txt'
            hook = run / 'profile' / build_profile.TRACE_HOOK_FOLDER
            environment = dict(os.environ, PYTHONPATH=str(hook), **{build_profile.TRACE_ENV: str(target)})
            subprocess.run([sys.executable, 'tools/stage.py'], cwd=root, env=environment, check=True, capture_output=True)
            lines = target.read_text().splitlines()
            self.assertIn('^engine/src/zone.c', lines)
            self.assertIn('^engine/inc/zone.h', lines)
            self.assertIn('^engine/inc/common.h', lines)
            self.assertNotIn('^engine/src/unrelated.c', lines)
            record = build_cache.used_record(lines, build_cache.SourceIndex(root))
            self.assertTrue(record['complete'], record.get('why'))
            self.assertEqual(sorted(p for p in record['data'] if p.startswith('engine/')),
                             ['engine/inc/common.h', 'engine/inc/zone.h', 'engine/src/zone.c'])

    def test_a_process_that_is_no_compiler_still_makes_it_incomplete(self):
        index = build_cache.SourceIndex(Path(tempfile.gettempdir()))
        record = build_cache.used_record(['#v2', '$ffmpeg\trepo'], index)
        self.assertFalse(record['complete'])
        self.assertIn('started ffmpeg with a checkout path', record['why'][0])


class ParallelApplyTests(unittest.TestCase):
    """B8 (v0.0.42): a reused stage's files are staged by several threads (same digests one after another);
    the same temporaries, in the same order, as the method before (AMIWIND_APPLY_THREADS=1)."""

    def setUp(self):
        import hashlib
        self.temp = tempfile.TemporaryDirectory()
        self.old = Path(self.temp.name) / 'old'
        self.items = []
        for i in range(300):
            relative = 'stage/%03d/f%d.bin' % (i % 7, i)
            data = b'same' if i % 5 == 0 else ('file %d' % i).encode() * 50
            (self.old / relative).parent.mkdir(parents=True, exist_ok=True)
            (self.old / relative).write_bytes(data)
            self.items.append((relative, {'sha256': hashlib.sha256(data).hexdigest(), 'mode': 0o644,
                                          'size': len(data)}))

    def tearDown(self):
        self.temp.cleanup()

    def stage(self, name, threads):
        run = Path(self.temp.name) / name
        for relative, _ in self.items:
            (run / relative).parent.mkdir(parents=True, exist_ok=True)
        with patch.dict(os.environ, {build_cache.APPLY_THREADS_ENV: str(threads)}):
            staged = build_cache._stage_files(self.items, run, self.old, None, False)
        return run, [(t.relative_to(run).as_posix(), t.read_bytes()) for t, _ in staged]

    def test_threads_stage_the_same_files_in_the_same_order(self):
        self.assertGreater(build_cache.apply_threads(len(self.items)), 1)
        _, serial = self.stage('serial', 1)
        _, threaded = self.stage('threaded', 8)
        self.assertEqual(threaded, serial)
        self.assertEqual(len(threaded), 300)

    def test_a_damaged_file_lists_every_temporary_for_cleanup(self):
        (self.old / self.items[150][0]).write_bytes(b'damaged')
        run = Path(self.temp.name) / 'damaged'
        for relative, _ in self.items:
            (run / relative).parent.mkdir(parents=True, exist_ok=True)
        with patch.dict(os.environ, {build_cache.APPLY_THREADS_ENV: '8'}):
            with self.assertRaises(ValueError) as caught:
                build_cache._stage_files(self.items, run, self.old, None, False)
        staged = caught.exception.staged
        self.assertTrue(staged)
        self.assertTrue(all(t.is_file() for t, _ in staged))
        self.assertIn('SHA-256', str(caught.exception))


class _StageEnvironmentSeen(Exception):
    """Stops build.main() where its stage environment is complete (at the prerequisites, before any stage)."""


class ReusePlanEnvironmentTests(unittest.TestCase):
    """BUILD-REUSE-PLAN-ENV-36: the reuse plan's stage environment is the build's, option for option, so the
    plan cannot drift from the build again (an AMIWIND_* export added to main() alone fails here)."""

    ARGVS = ([], ['--developer-mode'], ['--builder', 'legacy'], ['--anim-kit', 'off'], ['--npc-root-rule', 'morrowind'],
             ['--actor-search', 'near'], ['--coord-range', 'narrow', '--builder', 'legacy'], ['--stair-walk', 'all'], ['--lava', 'static'],
             ['--model-hull', 'compiled'], ['--chim-frame-ext', 'bsp'], ['--npc-anim-type', '1'])

    @staticmethod
    def keyed():
        return {key: value for key, value in os.environ.items()
                if key.startswith(build_cache.ENV_PREFIX) and key not in build_cache.IGNORED_ENV}

    def build_environment(self, argv):
        import build_preflight
        import previous_release
        seen = {}

        def stop(*_args, **_kwargs):
            seen.update(self.keyed())
            raise _StageEnvironmentSeen()
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(build, 'prerequisites', side_effect=stop), \
                patch.object(build, 'dependencies_first', return_value=True), \
                patch.object(build_preflight, 'run', return_value=[]), \
                patch.object(build_preflight, 'grounding_problems', return_value=[]), \
                patch.object(build_preflight, 'free_space_problems', return_value=[]), \
                patch.object(previous_release, 'require_previous_release', return_value=None), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(_StageEnvironmentSeen):
                build.main([*argv, '--workspace', tmp, '--check'])
        return seen

    def plan_environment(self, argv):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            build.plan_stage_environment([*argv, '--workspace', tmp, '--check'])
        return self.keyed()

    def test_the_plan_sets_the_stage_environment_the_build_sets(self):
        for argv in self.ARGVS:
            with self.subTest(argv=argv):
                with patch.dict(os.environ, {}, clear=False):
                    for key in [key for key in os.environ if key.startswith(build_cache.ENV_PREFIX)]:
                        del os.environ[key]
                    built = self.build_environment(argv)
                with patch.dict(os.environ, {}, clear=False):
                    for key in [key for key in os.environ if key.startswith(build_cache.ENV_PREFIX)]:
                        del os.environ[key]
                    planned = self.plan_environment(argv)
                self.assertTrue(built)
                self.assertEqual(planned, built)

    def test_the_plan_takes_the_recorded_command_then_the_flags_after_the_separator(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / 'build-state.json').write_text(json.dumps({'build_argv': ['--npc-root-rule', 'morrowind']}))
            with patch.dict(os.environ):
                source = build.reuse_plan_environment(run)
                self.assertEqual(os.environ['AMIWIND_NPC_ROOT_RULE'], 'morrowind')
                self.assertIn('recorded', source)
                source = build.reuse_plan_environment(run, ['--npc-root-rule', 'legacy'])
                self.assertEqual(os.environ['AMIWIND_NPC_ROOT_RULE'], 'legacy')
                self.assertIn('after --', source)
            (run / 'build-state.json').write_text('{}')
            with patch.dict(os.environ):
                self.assertIn('defaults', build.reuse_plan_environment(run))
            with self.assertRaises(ValueError):
                build.reuse_plan_environment(run, ['--no-such-option'])


# The CHIM label in the keys (BUILD-CHIM-LABEL-IN-KEYS-48): a stage that writes the label into a receipt, a stage that
# shows it (project_version.chim_version, as the engine header does), and one that reaches the shown unit only through
# the zone gate's library build (CHIM_LABEL_HIDDEN_UNITS).
CHIM_PACKAGE = '''
from pathlib import Path
def _label():
    return (Path(__file__).resolve().parents[1] / 'CHIM_VERSION').read_text().strip()
LABEL = _label()
'''
STAGE_RECEIPT = '''
import sys
from pathlib import Path
from chimlabel import LABEL
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'receipt.txt').write_text('chim_version ' + LABEL)
'''
PROJECT_VERSION = '''
from pathlib import Path
def read_chim_version(path):
    return Path(path).read_text().strip()
def chim_version(version_file):
    return read_chim_version(Path(version_file).parent / 'CHIM_VERSION')
def generate_native(version_file, out):
    (Path(out) / 'chim_version.h').write_text('#define CHIM_VERSION "%s"\\n' % chim_version(version_file))
'''
STAGE_SHOWN = '''
import sys
from pathlib import Path
from project_version import generate_native
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
generate_native(Path(__file__).resolve().parents[1] / 'VERSION', out)
'''
ZONE_SIM = '''
from pathlib import Path
def build_library(out):
    from project_version import generate_native
    generate_native(Path(__file__).resolve().parents[2] / 'VERSION', out)
    return Path(out) / 'zone.so'
'''
STAGE_ZONE = '''
import sys
from pathlib import Path
from chimlabel import LABEL
from chim.zone_sim import build_library
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
build_library(out)
(out / 'world.txt').write_text('chim_version ' + LABEL)
'''
CHIM_TABLE = {'versions': [
    {'version': '0.2.1', 'line': '0.2.1', 'reason': 'output change'},
    {'version': '0.2.2', 'line': '0.2.1', 'reason': 'label only'},
    {'version': '0.3.0', 'line': '0.3.0', 'reason': 'new world format'}]}


class ChimLabelKeyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / 'repo'
        make_repository(self.repository)
        tools = self.repository / 'tools'
        (tools / 'chim').mkdir()
        for name, text in (('chim/__init__.py', ''), ('chimlabel.py', CHIM_PACKAGE), ('stage_receipt.py', STAGE_RECEIPT),
                           ('project_version.py', PROJECT_VERSION), ('stage_shown.py', STAGE_SHOWN),
                           ('chim/zone_sim.py', ZONE_SIM), ('stage_zone.py', STAGE_ZONE)):
            (tools / name).write_text(text)
        (self.repository / 'VERSION').write_text('0.0.48\n')
        self.label('0.2.1')
        self.table(CHIM_TABLE)

    def tearDown(self):
        self.temp.cleanup()

    def label(self, value):
        (self.repository / 'CHIM_VERSION').write_bytes((value + '\n').encode())

    def table(self, document):
        (self.repository / 'config' / 'chim-compatibility.json').write_text(json.dumps(document))

    def steps(self):
        tools = self.repository / 'tools'
        (self.root / 'data').mkdir(exist_ok=True)
        return steps_for(self.repository, self.root / 'run', self.root / 'data') + [
            (name, [sys.executable, str(tools / script), '--out', str(self.root / 'run' / name)])
            for name, script in (('receipt', 'stage_receipt.py'), ('shown', 'stage_shown.py'),
                                 ('zone', 'stage_zone.py'))]

    def fingerprints(self, **options):
        # no dependencies: each stage's own key (a rekeyed stage rekeys the stages after it through them)
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT, **options)
        return build_cache.fingerprint_steps(self.steps(), self.root / 'run', metadata(), index, {})[0]

    def test_the_label_files_are_reached(self):
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        for script in ('stage_receipt.py', 'stage_shown.py', 'stage_zone.py'):
            selected, uncertain = index.selection(self.repository / 'tools' / script)
            self.assertFalse(uncertain, script)
            self.assertIn('CHIM_VERSION', selected, script)
            self.assertNotIn('config/chim-compatibility.json', selected, script)
        self.assertFalse(index.shows_chim_label(self.repository / 'tools' / 'stage_receipt.py'))
        self.assertTrue(index.shows_chim_label(self.repository / 'tools' / 'stage_shown.py'))
        self.assertFalse(index.shows_chim_label(self.repository / 'tools' / 'stage_zone.py'))

    def test_a_label_bump_within_its_line_keeps_every_key(self):
        before = self.fingerprints()
        self.label('0.2.2')
        after = self.fingerprints()
        changed = sorted(name for name in before if before[name] != after[name])
        self.assertEqual(changed, ['shown'])      # only the stage that writes the label into its output

    def test_a_new_line_rekeys_every_stage_that_reaches_the_label(self):
        before = self.fingerprints()
        self.label('0.3.0')
        after = self.fingerprints()
        changed = sorted(name for name in before if before[name] != after[name])
        self.assertEqual(changed, ['receipt', 'shown', 'zone'])

    def test_a_label_that_is_its_own_line_keys_as_the_raw_file(self):
        # keys made before the table (the v0.0.48-dev2 runs at 0.2.1) still match
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        self.assertEqual(index.chim_line_digest(), hashlib.sha256(b'0.2.1\n').hexdigest())
        self.label('0.2.2')
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        self.assertEqual(index.chim_line_digest(), hashlib.sha256(b'0.2.1\n').hexdigest())
        self.assertEqual(index.files['CHIM_VERSION'], hashlib.sha256(b'0.2.2\n').hexdigest())

    def test_a_table_edit_keeps_every_key(self):
        before = self.fingerprints()
        self.table({'versions': CHIM_TABLE['versions'] + [{'version': '0.3.1', 'line': '0.3.0', 'reason': 'x'}]})
        self.assertEqual(before, self.fingerprints())

    def test_an_unlisted_label_is_refused(self):
        self.label('0.9.9')
        with self.assertRaises(ValueError):
            self.fingerprints()

    def test_no_table_keys_the_raw_label(self):
        (self.repository / 'config' / 'chim-compatibility.json').unlink()
        before = self.fingerprints()
        self.label('0.2.2')
        self.assertNotEqual(before['receipt'], self.fingerprints()['receipt'])

    def test_the_earlier_method_keys_the_raw_label(self):
        before = self.fingerprints(chim_label_keys=True)
        self.label('0.2.2')
        after = self.fingerprints(chim_label_keys=True)
        self.assertEqual(sorted(name for name in before if before[name] != after[name]), ['receipt', 'shown', 'zone'])

    def test_unit_cache_keys_take_the_line_too(self):
        def key():
            index = build_cache.SourceIndex(self.repository)
            return (index.entry_digest(self.repository / 'tools' / 'chimlabel.py', '_label')[0],
                    index.entry_digest(self.repository / 'tools' / 'project_version.py', 'chim_version')[0])
        label, shown = key()
        self.label('0.2.2')
        self.assertEqual(key()[0], label)
        self.assertNotEqual(key()[1], shown)

    def test_a_table_read_is_covered_by_the_label(self):
        files = {'CHIM_VERSION': 'x', 'config/chim-compatibility.json': 'y'}
        misses, _, _ = build_cache.check_reads(['config/chim-compatibility.json'], ['CHIM_VERSION'], files,
                                                self.repository)
        self.assertEqual(misses, [])
        misses, _, _ = build_cache.check_reads(['config/chim-compatibility.json'], [], files, self.repository)
        self.assertEqual(misses, ['config/chim-compatibility.json'])

    def test_the_label_unit_lists_name_real_units(self):
        # a rename in project_version, miniwind, build_aga or zone_sim must update CHIM_LABEL_SHOWN_UNITS or
        # CHIM_LABEL_HIDDEN_UNITS, or a stage that shows the label would key its line
        index = build_cache.SourceIndex(ROOT, top_format=build_cache.STAGE_TOP_FORMAT)
        for path, unit in build_cache.CHIM_LABEL_SHOWN_UNITS | build_cache.CHIM_LABEL_HIDDEN_UNITS:
            self.assertIn(unit, index._module_symbols(path)['units'], (path, unit))
        self.assertEqual({path for path, _ in build_cache.CHIM_LABEL_SHOWN_UNITS}, build_cache.CHIM_LABEL_SHOWN)


# BUILD-STAGE-READS-UNFINGERPRINTED-48: a stage that hands code to a cache key and takes a result from that cache
SHARED_K = '''
def digest_json(value):
    return 'digest'


def bake():
    return 'baked'


class Store:
    def key(self):
        return digest_json(1)
'''
KEYED_TOOL = '''
import shared


def open_cache():
    from pass_cache import PassCache
    return PassCache.open('k', {}, (__file__, 'work'))


def work():
    return shared.bake()
'''
STAGE_K = '''
import os
import sys
from pathlib import Path
import keyed_tool
opener = keyed_tool.open_cache     # hands keyed_tool.work to a cache key (the stage never opens it here)
covered = Path(sys.argv[sys.argv.index('--covered') + 1]).read_text()
trace = os.environ.get('AMIWIND_STAGE_TRACE', '')
if covered and os.path.isabs(trace):
    # what pass_cache.note_covered appends to the stage's trace on a cache hit
    handle = os.open(trace, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    os.write(handle, covered.encode())
    os.close(handle)
out = Path(sys.argv[sys.argv.index('--out') + 1]); out.mkdir(parents=True)
(out / 'k.txt').write_text(keyed_tool.work())
'''


@unittest.skipUnless(MANIFESTS, 'stage wrapper, trace and manifests are exercised on POSIX')
class CacheHitCoverageTests(unittest.TestCase):
    """BUILD-STAGE-READS-UNFINGERPRINTED-48: a cache hit writes what the cache keys into the stage's trace
    (pass_cache.covered_lines, BUILD-KEY-UNIT-RESTORED-CODE-52). Those lines were in the cache key's own form (2),
    whose import-time code holds every class body, so they named functions the stage key (form 3) leaves out: the
    trace check refused the record of every stage with a hit (chim 12, area and the room stages 29, character 2), and
    the v0.0.52 final, a VERSION-only build, rebuilt the CHIM world. The lines are now the stage key's own view of the
    keyed code, so the record is kept and the next build reuses it."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repository = self.root / 'repo'
        make_repository(self.repository)
        tools = self.repository / 'tools'
        for name, text in (('shared.py', SHARED_K), ('keyed_tool.py', KEYED_TOOL), ('stage_k.py', STAGE_K)):
            (tools / name).write_text(text)
        (self.repository / 'VERSION').write_text('0.0.53-dev1\n')
        self.covered = self.root / 'data' / 'covered.txt'
        self.covered.parent.mkdir()
        self.covered.write_text('')

    def tearDown(self):
        self.temp.cleanup()

    def lines(self, top_format):
        """The trace lines a hit of keyed_tool.work's cache writes (pass_cache._covered_lines), in TOP_FORMAT."""
        import pass_cache
        index = build_cache.SourceIndex(self.repository, top_format=top_format)
        return pass_cache._covered_lines(index, [(self.repository / 'tools' / 'keyed_tool.py', 'work')],
                                         pass_cache.PASS_KEY_NEUTRAL)

    def build(self, name, reuse_from=None):
        run = self.root / 'workspace' / name
        meta = dict(metadata(), runtime_version='0.0.53-dev1')
        steps = [('keyed', [sys.executable, str(self.repository / 'tools' / 'stage_k.py'), '--covered',
                            str(self.covered), '--out', str(run / 'keyed')])]
        with contextlib.redirect_stdout(io.StringIO()):
            steps = build_cache.prepare(steps, run, meta, reuse_from, 'copy',
                                        build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT))
            build.execute(steps, run, meta)
        state = json.loads((run / 'build-state.json').read_text())
        self.assertEqual(state['status'], 'passed')
        return run, state

    def test_the_cache_key_form_names_code_the_stage_key_leaves_out(self):
        # the cause: form 2 counts the class body (Store.key -> digest_json) as import-time code of shared.py
        self.assertIn('@tools/shared.py\tdigest_json', self.lines(2))
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        script = self.repository / 'tools' / 'stage_k.py'
        self.assertNotIn('digest_json', index.reached_units(script)['tools/shared.py'])
        steps = [('keyed', [sys.executable, str(script)])]
        reached, modules = build_cache.stage_units(steps, index)
        self.assertEqual(build_cache.check_calls(self.lines(2), reached['keyed'], modules),
                         ['tools/shared.py:digest_json'])
        # the fix: a hit names the stage key's own view of the code it handed to the cache
        lines = self.lines(build_cache.STAGE_TOP_FORMAT)
        self.assertIn('@tools/shared.py\tbake', lines)
        self.assertIn('@tools/keyed_tool.py\twork', lines)
        self.assertNotIn('@tools/shared.py\tdigest_json', lines)
        self.assertEqual(build_cache.check_calls(lines, reached['keyed'], modules), [])

    def test_a_record_with_a_cache_hit_is_kept_and_a_version_only_build_reuses_it(self):
        import pass_cache
        with patch.multiple(pass_cache, ROOT=self.repository, _DIGESTS={}, _COVERED={}):
            lines = pass_cache.covered_lines((self.repository / 'tools' / 'keyed_tool.py', 'work'))
        self.assertEqual(lines, self.lines(build_cache.STAGE_TOP_FORMAT))
        self.covered.write_text(''.join(line + '\n' for line in lines))
        first, _ = self.build('dev1')
        manifest = build_cache.load_manifest(first, 'keyed')
        self.assertTrue(manifest['reusable'], manifest.get('reasons'))
        self.assertIn('tools/shared.py', manifest['used']['units'])
        # a VERSION-only change (dev to rc to final) refuses no record and reruns nothing
        (self.repository / 'VERSION').write_text('0.0.53\n')
        second, state = self.build('final', reuse_from=first)
        self.assertEqual(sorted(state['stage_cache']['reused']), ['keyed'])
        self.assertFalse([name for name, row in state['stage_cache']['reused'].items() if row.get('refused')])
        self.assertEqual((second / 'keyed' / 'k.txt').read_text(), 'baked')
        # the old lines (the cache key's form 2) refuse it, as in the v0.0.52 final
        self.covered.write_text(''.join(line + '\n' for line in self.lines(2)))
        third, _ = self.build('form2')
        manifest = build_cache.load_manifest(third, 'keyed')
        self.assertFalse(manifest['reusable'])
        self.assertIn('ran 1 repository functions its fingerprint left out (first: tools/shared.py:digest_json)',
                      manifest['reasons'])

    def test_a_file_a_hit_keys_whole_must_be_in_the_stage_key(self):
        # '=' lines are checked like reads: a cache that gave a result from a file the stage key leaves out
        self.covered.write_text('=config/hidden.json\n')
        run, _ = self.build('hidden')
        manifest = build_cache.load_manifest(run, 'keyed')
        self.assertFalse(manifest['reusable'])
        self.assertIn('read 1 repository files its fingerprint left out (first: config/hidden.json)', manifest['reasons'])

    def test_code_the_keyed_code_hands_to_a_cache_key_counts_too(self):
        # keyed_tool.work keys inner.run in turn: the stage key follows it (keyed_coverage), and a hit of either
        # cache names only what that key counts
        tools = self.repository / 'tools'
        (tools / 'inner.py').write_text("from pathlib import Path\n\n\ndef run():\n"
                                        "    return (Path(__file__).resolve().parents[1] / 'config' / 'inner.json').read_text()\n"
                                        "\n\ndef spare():\n    return 2\n")
        (self.repository / 'config' / 'inner.json').write_text('{}')
        (tools / 'keyed_tool.py').write_text(KEYED_TOOL.replace(
            "    return shared.bake()\n",
            "    import inner\n    from pass_cache import PassCache\n"
            "    PassCache.open('i', {}, (inner.__file__, 'run'))\n    return shared.bake()\n"))
        index = build_cache.SourceIndex(self.repository, top_format=build_cache.STAGE_TOP_FORMAT)
        script = tools / 'stage_k.py'
        python, data, uncertain = index.closure(script)
        self.assertFalse(uncertain)
        self.assertIn('run', index.reached_units(script)['tools/inner.py'])
        self.assertNotIn('spare', index.reached_units(script)['tools/inner.py'])
        self.assertIn('config/inner.json', data)
        reached, modules = build_cache.stage_units([('keyed', [sys.executable, str(script)])], index)
        lines = self.lines(build_cache.STAGE_TOP_FORMAT)
        self.assertIn('@tools/inner.py\trun', lines)
        self.assertEqual(build_cache.check_calls(lines, reached['keyed'], modules), [])
        self.assertEqual([line for line in lines if line.startswith('=') and line[1:] not in python | data], [])
