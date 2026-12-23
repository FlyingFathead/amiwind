# SPDX-License-Identifier: GPL-3.0-only
"""FAST-RAM-FALLS-ON-REPEATED-VISITS-75 (v0.0.76): free Fast RAM fell on every later visit of the same place that met a
new kind of actor. The animation table store (engine/aga/src/aw_skel_load.c) kept every table a session met, with its
file open, the C library's 16 KiB stdio buffer of that open file and every frame chunk read, until a room's growth gave
them all back; nothing was given back at a map change.

Natively: the real store over two places visited in turn, four rounds and a fifth arrival, on the builder's own tables
(tests/aga_skel_visits_test.c): each place reads the same at its start from the second round on, an open table file
holds no stdio buffer, a table given back loads again into its own slot and poses the same. Then the wiring the native
test cannot reach: the map change in r_main.c R_NewMap after the new map's models are loaded, the model scan in
aw_skel_release.c, the unbuffered open in common.c, and the dbg memcensus line. Each fails on the engine before v0.0.76."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
sys.path.insert(2, str(Path(__file__).resolve().parent))

import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine/aga/src'
SANITIZE = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
COMPILER = shutil.which('cc')


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, head):
    at = text.index(head)
    return text[at:text.index('\n}\n', at)]


def write_tables(folder):
    """The builder's tables: the common table (100 frames, 7 chunks of 16) with a woman's view group, two creatures of
    the two places, one met only on a third visit, and an appended table resting on the common table."""
    import skeletal_actor as S
    import creature_tables as T
    from test_skeletal_actor import Chain
    bones = S.bone_order(Chain.parents, ['fore'])
    parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
    times = S.table_frames(0.0, 9.9, rate=10.0)
    rot, pos = S.sample_table(Chain(), bones, times)
    q, p, scale = S.quantise_table(rot, pos)
    assert len(times) == 100

    def table(frames, reverse=False):
        qq, pp = (q[::-1], p[::-1]) if reverse else (q, p)
        last = frames - 1
        return S.write_table(parents, {'idle': (0, last)}, qq[:frames].copy(), pp[:frames].copy(), scale,
                             keys=[('start', 0, 0), ('stop', 0, last)])
    human = S.write_table(parents, {'idle': (0, 47), 'f:idle': (48, 99)}, q, p, scale,
                          keys=[('start', 0, 0), ('stop', 0, 47), ('start', 1, 48), ('stop', 1, 99)])
    progs = Path(folder) / 'progs'
    progs.mkdir()
    (progs / 'human.awsk').write_bytes(human)
    (progs / 'crab.awsk').write_bytes(table(40))
    (progs / 'rat.awsk').write_bytes(table(40, reverse=True))
    (progs / 'guar.awsk').write_bytes(table(60))
    (progs / 'beast.awsk').write_bytes(T.to_appended(table(13, reverse=True), 'progs/human.awsk'))


def run_visits(case):
    """Builds tests/aga_skel_visits_test.c on the real store and runs it; returns (exit code, output)."""
    with tempfile.TemporaryDirectory(prefix='aw-skel-visits-') as tmp:
        tmp = Path(tmp)
        tables = tmp / 'id1'
        tables.mkdir()
        write_tables(tables)
        native.tree_project_version().generate_native(ROOT / 'VERSION', tmp)
        exe = tmp / 'visits'
        built = subprocess.run(['cc', *SANITIZE, '-std=gnu89', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                '-I' + str(tmp), '-I' + str(SRC), str(ROOT / 'tests/aga_skel_visits_test.c'),
                                str(SRC / 'aw_skel.c'), str(SRC / 'aw_skel_load.c'), str(SRC / 'aw_fopenbuf.c'),
                                '-Wl,--wrap=malloc,--wrap=free,--wrap=fclose', '-lm', '-o', str(exe)],
                               capture_output=True, text=True)
        case.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        run = subprocess.run([str(exe), str(tables)], cwd=str(tmp), capture_output=True, text=True, timeout=120)
        return run.returncode, run.stdout + run.stderr


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(COMPILER, 'a host C compiler is required')
class VisitsNative(unittest.TestCase):
    def test_two_places_in_turn_read_the_same_from_the_second_round(self):
        rc, out = run_visits(self)
        self.assertEqual(rc, 0, out)
        self.assertIn('the store\'s map change: present', out)
        self.assertIn('passed: 0 checks failed', out)
        for line in ('A round 3 start against round 2: +0 bytes, +0 files',
                     'A round 4 start against round 2: +0 bytes, +0 files',
                     'A round 5 start against round 2: +0 bytes, +0 files',
                     'B round 3 start against round 2: +0 bytes, +0 files',
                     'B round 4 start against round 2: +0 bytes, +0 files'):
            self.assertIn(line, out)
        # A's census: the common table and A's creature held, their files open, the last change's give-back named
        self.assertRegex(out, r'Memory census \(a\): animation tables 2 held, 2 files open, index \d+ KiB, frames \d+ '
                              r'KiB read; the last map change gave back \d+ tables and \d+ frame chunks')
        self.assertRegex(out, r'whole store given back: (\d+) files opened, \1 closed, 0 heap bytes, 0 stdio bytes')


class MapChangeWiring(unittest.TestCase):
    """What the native test cannot reach: where the engine runs the store's map change, which tables it keeps, the
    unbuffered open, and the census line."""

    def test_the_map_change_runs_after_the_new_maps_models_load(self):
        main = code('r_main.c')
        newmap = body(main, 'void R_NewMap (void)')
        self.assertLess(newmap.index('R_AliasPoseCacheRelease ();'), newmap.index('if (r_skel_newmap)\n        r_skel_newmap ();'))
        self.assertIn('void (*r_skel_newmap) (void);', main)
        parse = code('cl_parse.c')
        self.assertLess(parse.index('Mod_ForName (name, false);'), parse.index('R_NewMap ();'))
        release = code('aw_skel_release.c')
        self.assertIn('r_skel_newmap = AW_SkelNewMap;', body(release, 'void AW_SkelReleaseInit (void)'))
        newmap = body(release, 'static void AW_SkelNewMap (void)')
        # in use: a model whose header is in memory points into the table, read without touching the cache's order
        # (the scan its own function since v0.0.76: the slots' make-room reads the models in memory the same way)
        scan = body(release, 'static void skel_used_scan (void)')
        self.assertLess(newmap.index('skel_used_scan ();'), newmap.index('given = AW_SkelTablesNewMap (AW_SkelUsed);'))
        self.assertIn('h = (const aliashdr_t *)m->cache.data', scan)
        self.assertNotIn('Cache_Check', scan)
        self.assertIn('skel_used_all = 1;', scan)        # more tables than the list holds: every table kept
        load = code('aw_skel_load.c')
        change = body(load, 'long AW_SkelTablesNewMap (int (*in_use) (const aw_skel_table_t *t))\n{')
        # a table goes only through the one-table release (its views and the tables resting on it decide), its slot
        # keeping its name; the chunks of a kept table go when the stay that ended did not pose them
        self.assertIn('(one = AW_SkelTableRelease (tables[i].name, in_use)) > 0', change)
        self.assertIn('if (p->chunk[c] && p->stamp[c] != skel_map)', change)
        self.assertIn('p->stamp[c] = skel_map;', body(load, 'static const unsigned char *paged_row (const aw_skel_table_t *t, int frame)'))

    def test_a_kept_table_file_is_opened_without_a_stdio_buffer(self):
        load = code('aw_skel_load.c')
        lookup = body(load, 'const aw_skel_table_t *AW_SkelTableFor (const char *name)')
        self.assertIn('com_fopen_buffer = aw_skel_paged ? -1 : 0;\n\tsize = COM_FOpenFile ((char *)name, &f);\n'
                      '\tcom_fopen_buffer = 0;', lookup)
        common = code('common.c')
        self.assertEqual(common.count('setvbuf (*file, NULL, _IONBF, 0);'), 2)
        self.assertEqual(common.count('com_fopen_buffer < 0'), 2)
        self.assertIn('-1: none', code('aw_fopenbuf.c'))

    def test_memcensus_names_the_tables(self):
        census = code('aw_census.c')
        self.assertIn('AW_SkelTablesCensusPrint(sv.active ? sv.name : "no map");', census)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        line = next(x for x in catalogue.splitlines() if x.startswith('PLAYTESTING|memcensus|aw_memcensus|'))
        self.assertIn('the animation tables held', line)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn(line.split('|', 3)[3], page)


if __name__ == '__main__':
    unittest.main()
