# SPDX-License-Identifier: GPL-2.0-or-later
"""ENGINE-STATIC-BUFFER-AUDIT-75: the engine build refuses a table compiled into more than one unit
(tools/repeated_tables.py: 512 or more equal bytes in two engine objects)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import repeated_tables  # noqa: E402

SRC = ROOT / 'engine/aga/src'
# the compiler on PATH, else in the SDK folder the other compiler tests use: a skip here would hide the check
TOOLS_PATH = os.pathsep.join([os.environ.get('PATH', ''),
                              str(Path(os.environ.get('AMIWIND_SDK', '/opt/amiwind-tools/sdk')) / 'bin')])
GCC = shutil.which('m68k-amigaos-gcc', path=TOOLS_PATH)
OBJCOPY = shutil.which('m68k-amigaos-objcopy', path=TOOLS_PATH)


def table(seed, count):
    """COUNT bytes of a table's numbers: no short repeats, another seed another table."""
    out, x = bytearray(), seed
    for _ in range(count):
        x = (x * 1103515245 + 12345) & 0x7fffffff
        out.append(x >> 16 & 255)
    return bytes(out)


class RepeatedTables(unittest.TestCase):
    def verdict(self, *units, limit=repeated_tables.LIMIT):
        return repeated_tables.check(list(units), limit)

    def test_a_table_in_two_units_is_refused_wherever_it_lies(self):
        names = b''.join(b'mi%010x\0' % (n * 7919) for n in range(80))
        for before, after in ((0, 0), (1, 5), (63, 64), (101, 2)):
            result = self.verdict(('src/a.c', table(1, before) + names + table(2, 300), b''),
                                  ('src/b.c', table(3, 700 + after) + names + table(4, 90), b''))
            self.assertFalse(result['passed'])
            self.assertGreaterEqual(result['repeated'], len(names))
            self.assertIn('src/b.c holds the same table as src/a.c', result['messages'][0])
            self.assertIn('"mi0000000000"', result['messages'][0])

    def test_its_length_against_the_limit(self):
        for size, passes in ((511, True), (512, False), (513, False)):
            result = self.verdict(('src/a.c', table(5, size), b''), ('src/b.c', table(6, 97) + table(5, size), b''))
            self.assertEqual(result['passed'], passes, size)

    def test_data_and_a_third_unit_are_seen(self):
        rows = table(9, 1500)
        result = self.verdict(('src/a.c', b'', rows), ('src/b.c', table(1, 40) + rows, b''), ('src/c.c', b'', b'x' + rows))
        self.assertEqual([(r['first'], r['unit'], r['bytes']) for r in result['runs']],
                         [('src/a.c', 'src/b.c', 1500), ('src/a.c', 'src/c.c', 1500)])
        self.assertIn('src/b.c, src/c.c hold the same table as src/a.c', result['messages'][0])

    def test_what_is_no_repeated_table_passes(self):
        self.assertTrue(self.verdict(('src/a.c', table(1, 4000), bytes(3000)), ('src/b.c', table(2, 4000), bytes(3000)))['passed'])
        twice = table(3, 900)      # twice in one unit: the compiler's own business
        self.assertTrue(self.verdict(('src/a.c', twice + twice, b''), ('src/b.c', table(4, 900), b''))['passed'])

    def test_an_unread_build_is_never_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp, patch('sys.stderr'):
            self.assertEqual(repeated_tables.main([tmp]), 2)
            (Path(tmp) / 'one.o').write_bytes(b'x')
            self.assertEqual(repeated_tables.main([tmp, '--objcopy', str(Path(tmp) / 'none')]), 2)
            self.assertEqual(repeated_tables.main([tmp, '--objcopy', shutil.which('true')]), 2)     # writes nothing

    def test_the_engine_build_runs_the_check_and_stops_on_a_refusal(self):
        import build_aga
        source = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        body = source.split('def check_engine_fpu(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn("summary['repeated_tables']=check_repeated_tables(", body)
        rows = table(9, 1500)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with patch.object(repeated_tables, 'read_objects', return_value=[('src/a.c', rows, b''), ('src/b.c', rows, b'')]), \
                    patch('sys.stdout'):
                with self.assertRaises(SystemExit) as stop:
                    build_aga.check_repeated_tables(out / 'obj', out, out, True)
                self.assertIn('src/b.c holds the same table as src/a.c', str(stop.exception))
                self.assertFalse(json.loads((out / 'repeated-tables.json').read_text(encoding='utf-8'))['passed'])
                self.assertIsNone(build_aga.check_repeated_tables(out / 'obj', out, out, False)['passed'])
            with patch.object(repeated_tables, 'read_objects', return_value=[('src/a.c', rows, b''), ('src/b.c', b'', b'')]):
                self.assertTrue(build_aga.check_repeated_tables(out / 'obj', out, out, True)['passed'])
            with patch.object(repeated_tables, 'read_objects', side_effect=ValueError('no object files')):
                with self.assertRaises(SystemExit):
                    build_aga.check_repeated_tables(out / 'obj', out, out, True)


@unittest.skipUnless(GCC and OBJCOPY, 'the m68k cross compiler is not on PATH')
class CompiledObjects(unittest.TestCase):
    def objects(self, folder, units, shared):
        (folder / 'src').mkdir()
        (folder / 'obj').mkdir()
        for unit in units:
            text = '#include "aw_maps.h"\n#include "aw_town.h"\n'
            if unit != 'aw_maps':
                text += 'int %s(int n){return AW_MapName(n)[0]+AW_MapTitle(n)[0]+AW_MapId("seyda")+AW_Town(n&7)->flags;}\n' % unit
            else:
                text = (SRC / 'aw_maps.c').read_text(encoding='utf-8')
            (folder / 'src' / (unit + '.c')).write_text(text, encoding='utf-8')
            subprocess.run([GCC, '-std=gnu89', '-O1', '-m68040', '-m68881', '-DAW_SHARED_TABLES=%d' % shared, '-I' + str(SRC),
                            '-c', '-o', str(folder / 'obj' / (unit + '.o')), str(folder / 'src' / (unit + '.c'))], check=True)
        return repeated_tables.check(repeated_tables.read_objects(folder / 'obj', OBJCOPY))

    def test_the_header_alone_is_refused_and_the_shared_unit_passes(self):
        units = ('aw_maps', 'one', 'two')
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'own').mkdir()
            (Path(tmp) / 'shared').mkdir()
            own = self.objects(Path(tmp) / 'own', units, 0)
            self.assertFalse(own['passed'])
            self.assertGreater(own['repeated'], 15000)
            self.assertIn('src/two.c holds the same table as src/one.c', own['messages'][0])
            shared = self.objects(Path(tmp) / 'shared', units, 1)
            self.assertTrue(shared['passed'], shared['messages'])


if __name__ == '__main__':
    unittest.main()
