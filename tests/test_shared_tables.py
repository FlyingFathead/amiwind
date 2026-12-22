# SPDX-License-Identifier: GPL-2.0-or-later
"""ENGINE-STATIC-BUFFER-AUDIT-75: the maps' names, titles and save IDs and the towns' rows are in the engine once
(aw_maps.c), where they were compiled into up to eleven units. tests/aga_shared_tables_test.c compares every answer with
the functions of the header; here: that the engine's Makefile builds it so and that the tools which read the names from
the header still find them. That no table comes back into two units: tests/test_repeated_tables.py."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'src'), str(ROOT / 'tools')]
import door_audit  # noqa: E402
import test_aga_native_source as native  # noqa: E402

AGA = Path(native.SOURCE)
SRC = AGA / 'src'


class SharedTables(unittest.TestCase):
    def test_every_answer_is_the_header_functions_own(self):
        native.NativeSourceTests().compile_run(
            'aga_shared_tables_test.c', [ROOT / 'tests/aga_shared_tables_own.c', SRC / 'aw_maps.c'],
            defines=['AW_SHARED_TABLES=1'],
            cflags=['-I%s' % (ROOT / 'tests'), '-Wall', '-Werror', '-Wno-unused-function', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all'])

    def test_the_engine_build_shares_them_and_a_native_test_does_not(self):
        make = (AGA / 'Makefile').read_text(encoding='utf-8')
        self.assertRegex(make, r'(?m)^AW_SHARED_TABLES \?= 1$')
        self.assertRegex(make, r'(?m)^ENGINE_DEFINES = -DAW_SHARED_TABLES=\$\(AW_SHARED_TABLES\)$')
        self.assertEqual(len(re.findall(r'\baw_maps\.c\b', make.split('\nSRCS = ', 1)[1].split('\n\n', 1)[0])), 1)
        owners = [p.name for p in SRC.rglob('*.c') if 'AW_MAPS_OWNER' in p.read_text(encoding='latin-1')]
        self.assertEqual(owners, ['aw_maps.c'])
        for header in ('aw_maps.h', 'aw_town.h'):
            self.assertIn('#ifndef AW_SHARED_TABLES\n#define AW_SHARED_TABLES 0\n#endif\n',
                          (SRC / header).read_text(encoding='utf-8'), header)

    def test_the_tools_still_read_the_names_from_the_header(self):
        header = (SRC / 'aw_maps.h').read_text(encoding='utf-8')
        names = door_audit.engine_map_names(header, (SRC / 'aw_town_table.h').read_text(encoding='utf-8'))
        self.assertEqual(len(names['fixed']), int(re.search(r'#define AW_MAP_COUNT (\d+)', header).group(1)))
        self.assertEqual(len(names['interior']), int(re.search(r'#define AW_INTERIOR_MAP_COUNT (\d+)', header).group(1)))
        for kind in ('extra', 'town_interior', 'room_batch'):
            self.assertTrue(names[kind], kind)


if __name__ == '__main__':
    unittest.main()
