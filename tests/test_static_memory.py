"""The engine's static memory check (tools/static_memory.py, ENGINE-STATIC-BUFFER-AUDIT-75): every .bss and .data
reservation of 4 KiB or more in the engine objects is listed in config/engine-static-memory.json with its bytes and a
one-line reason, and the default engine build refuses a new one, a grown one and a row without a reason; a shrunk or
gone one passes with a note to lower its row. The planted growths below must fail; the build's own baseline must be
well formed; build_aga's engine check must run it."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import static_memory  # noqa: E402

# the compiler on PATH, else in the SDK folder the other compiler tests use: a skip here would hide the check
TOOLS_PATH = os.pathsep.join([os.environ.get('PATH', ''),
                              str(Path(os.environ.get('AMIWIND_SDK', '/opt/amiwind-tools/sdk')) / 'bin')])
NM = shutil.which('m68k-amigaos-nm', path=TOOLS_PATH)
GCC = shutil.which('m68k-amigaos-gcc', path=TOOLS_PATH)


def nm_line(obj, size, kind, sym, value=0):
    return f'{obj}:{value:08d} {size:08d} {kind} {sym}'


NM_TEXT = '\n'.join([
    nm_line('obj/aw_fog.o', 32768, 'b', '_depths'),
    nm_line('obj/aw_fog.o', 64, 'b', '_level'),
    nm_line('obj/aw_fog.o', 900, 'T', '_AW_FogDraw'),
    nm_line('obj/aw_save.o', 30432, 'b', '_candidate.0'),
    nm_line('obj/aw_save.o', 30432, 'b', '_other.1'),
    nm_line('obj/cl_main.o', 131072, 'B', '_cl_efrags'),
    nm_line('obj/chim/chim_thgt.o', 147456, 'b', '_arena'),
    nm_line('obj/aw_table.o', 5000, 'd', '_rows'),
    'obj/aw_fog.o:         U _vid',
    'not an nm line',
])


def rows_of(text=NM_TEXT):
    symbols = [(unit, static_memory.c_name(sym), static_memory.SECTIONS[kind], size)
               for unit, sym, kind, size in ((o.replace('obj/', 'src/').replace('.o', '.c'), s, k, n)
                                             for o, s, k, n in static_memory.parse_nm(text))
               if kind in static_memory.SECTIONS]
    return static_memory.reservations(symbols)


def baseline_of(rows, reason='held every frame'):
    return {'schema': 1, 'threshold': 4096, 'rows': [dict(r, reason=reason) for r in rows]}


class ParseTests(unittest.TestCase):
    def test_reads_sized_data_and_bss_symbols_by_their_c_names(self):
        rows, totals = rows_of()
        self.assertEqual([(r['unit'], r['symbol'], r['section'], r['bytes']) for r in rows], [
            ('src/aw_fog.c', 'depths', '.bss', 32768),
            ('src/aw_save.c', 'candidate', '.bss', 30432),
            ('src/aw_save.c', 'other', '.bss', 30432),
            ('src/aw_table.c', 'rows', '.data', 5000),
            ('src/chim/chim_thgt.c', 'arena', '.bss', 147456),
            ('src/cl_main.c', 'cl_efrags', '.bss', 131072)])
        self.assertEqual(totals, {'.bss': 32768 + 64 + 2 * 30432 + 131072 + 147456, '.data': 5000})

    def test_a_function_static_is_listed_by_its_name(self):
        self.assertEqual(static_memory.c_name('_spans.0'), 'spans')
        self.assertEqual(static_memory.c_name('_rows.35'), 'rows')
        self.assertEqual(static_memory.c_name('_cl_efrags'), 'cl_efrags')

    def test_an_empty_or_unread_object_folder_is_never_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                static_memory.read_objects(Path(tmp) / 'obj', nm='m68k-amigaos-nm')
            obj = Path(tmp) / 'obj'
            obj.mkdir()
            (obj / 'a.o').write_bytes(b'not an object')
            fake = Path(tmp) / 'nm'
            fake.write_text('#!/bin/sh\nexit 0\n')
            fake.chmod(0o755)
            if os.name != 'nt':
                with self.assertRaises(ValueError):    # nm listed nothing for the objects: unread
                    static_memory.read_objects(obj, nm=str(fake))
            self.assertEqual(static_memory.main(['check', str(Path(tmp) / 'none')]), 2)


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.rows, _ = rows_of()
        self.base = baseline_of(self.rows)

    def verdict(self, rows, base=None, judged=True):
        return static_memory.check(rows, base or self.base, judged)

    def test_the_same_build_passes(self):
        result = self.verdict(self.rows)
        self.assertTrue(result['passed'], result['messages'])

    def test_a_planted_growth_is_refused(self):
        grown = [dict(r) for r in self.rows]
        grown[0]['bytes'] += 2
        result = self.verdict(grown)
        self.assertFalse(result['passed'])
        self.assertEqual([(p['kind'], p['symbol'], p['bytes'], p['baseline']) for p in result['problems']],
                         [('grown', 'depths', 32770, 32768)])
        self.assertIn('GROWN src/aw_fog.c depths (.bss): 32,770 bytes, the baseline holds 32,768', result['messages'][0])

    def test_a_planted_new_reservation_is_refused_until_its_row_has_a_reason(self):
        new = self.rows + [{'unit': 'src/aw_new.c', 'symbol': 'scratch', 'section': '.bss', 'bytes': 4096}]
        result = self.verdict(new)
        self.assertFalse(result['passed'])
        self.assertEqual([p['kind'] for p in result['problems']], ['new'])
        self.assertIn('AW_TryMalloc', result['messages'][0])
        base = baseline_of(new)
        base['rows'][-1]['reason'] = ''
        self.assertEqual([p['kind'] for p in self.verdict(new, base)['problems']], ['no reason'])
        base['rows'][-1]['reason'] = '   '
        self.assertFalse(self.verdict(new, base)['passed'])
        base['rows'][-1]['reason'] = 'the new feature reads it every frame'
        self.assertTrue(self.verdict(new, base)['passed'])

    def test_just_under_the_threshold_is_not_listed_and_at_it_is(self):
        under = self.rows + [{'unit': 'src/aw_new.c', 'symbol': 'small', 'section': '.bss', 'bytes': 4095}]
        self.assertTrue(self.verdict(under)['passed'])
        at = self.rows + [{'unit': 'src/aw_new.c', 'symbol': 'small', 'section': '.bss', 'bytes': 4096}]
        self.assertFalse(self.verdict(at)['passed'])

    def test_a_shrunk_or_gone_reservation_passes_with_a_note_to_lower_its_row(self):
        smaller = [dict(r) for r in self.rows]
        smaller[0]['bytes'] = 16384
        result = self.verdict(smaller)
        self.assertTrue(result['passed'])
        self.assertEqual(result['problems'], [])
        self.assertEqual([(p['kind'], p['bytes']) for p in result['notes']], [('smaller', 16384)])
        self.assertIn('passes; write 16384 into its row', result['messages'][0])
        gone = [r for r in self.rows if r['symbol'] != 'arena']
        result = self.verdict(gone)
        self.assertTrue(result['passed'])
        self.assertEqual([(p['kind'], p['symbol']) for p in result['notes']], [('gone', 'arena')])

    def test_one_build_with_a_grown_row_and_a_shrunk_row_is_refused_for_the_grown_one(self):
        rows = [dict(r) for r in self.rows]
        rows[0]['bytes'] += 4      # depths grows
        rows[1]['bytes'] -= 4      # the save candidate shrinks
        result = self.verdict(rows)
        self.assertFalse(result['passed'])
        self.assertEqual([(p['kind'], p['symbol']) for p in result['problems']], [('grown', 'depths')])
        self.assertEqual([(p['kind'], p['symbol']) for p in result['notes']], [('smaller', 'candidate')])

    def test_two_function_statics_of_one_name_pair_largest_first(self):
        rows = [{'unit': 'src/u.c', 'symbol': 'text', 'section': '.bss', 'bytes': n} for n in (8192, 4100)]
        self.assertTrue(self.verdict(rows, baseline_of(rows))['passed'])
        swapped = [{'unit': 'src/u.c', 'symbol': 'text', 'section': '.bss', 'bytes': n} for n in (4100, 8192)]
        self.assertTrue(self.verdict(swapped, baseline_of(rows))['passed'])
        grown = [{'unit': 'src/u.c', 'symbol': 'text', 'section': '.bss', 'bytes': n} for n in (8192, 8192)]
        self.assertEqual([p['kind'] for p in self.verdict(grown, baseline_of(rows))['problems']], ['grown'])

    def test_a_build_the_baseline_does_not_describe_gets_the_list_without_a_verdict(self):
        grown = [dict(r) for r in self.rows]
        grown[0]['bytes'] += 2
        result = self.verdict(grown, judged=False)
        self.assertIsNone(result['passed'])
        self.assertEqual(len(result['problems']), 1)

    def test_write_baseline_keeps_the_reasons_and_leaves_new_rows_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'b.json'
            new = self.rows + [{'unit': 'src/aw_new.c', 'symbol': 'scratch', 'section': '.bss', 'bytes': 8192}]
            data = static_memory.write_baseline(new, out, self.base, 'abc123')
            self.assertEqual(json.loads(out.read_text(encoding='utf-8')), data)
            reasons = {(r['unit'], r['symbol']): r['reason'] for r in data['rows']}
            self.assertEqual(reasons[('src/aw_new.c', 'scratch')], '')
            self.assertEqual(reasons[('src/aw_fog.c', 'depths')], 'held every frame')
            self.assertFalse(self.verdict(new, static_memory.load_baseline(out))['passed'])
            # a rewrite after a shrink lowers the row and keeps its reason
            smaller = [dict(r) for r in self.rows]
            smaller[0]['bytes'] = 16384
            data = static_memory.write_baseline(smaller, out, self.base)
            self.assertIn({'unit': 'src/aw_fog.c', 'symbol': 'depths', 'section': '.bss', 'bytes': 16384,
                           'reason': 'held every frame'}, data['rows'])
            grown = [dict(r) for r in smaller]
            grown[0]['bytes'] = 20000
            self.assertEqual([p['kind'] for p in self.verdict(grown, data)['problems']], ['grown'])

    def test_the_command_line_refuses_a_growth_and_passes_a_shrink(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base.json'
            base.write_text(json.dumps(self.base), encoding='utf-8')
            def run(rows):
                symbols = [(r['unit'], r['symbol'], r['section'], r['bytes']) for r in rows]
                with patch.object(static_memory, 'read_objects', return_value=symbols), patch('sys.stdout'):
                    return static_memory.main(['check', tmp, '--baseline', str(base)])
            grown = [dict(r) for r in self.rows]
            grown[0]['bytes'] += 2
            smaller = [dict(r) for r in self.rows]
            smaller[0]['bytes'] -= 2
            self.assertEqual(run(self.rows), 0)
            self.assertEqual(run(grown), 1)
            self.assertEqual(run(smaller), 0)


class BaselineFileTests(unittest.TestCase):
    def test_the_engine_baseline_is_well_formed(self):
        data = static_memory.load_baseline(static_memory.BASELINE)
        self.assertEqual(data['threshold'], static_memory.THRESHOLD)
        keys = []
        for row in data['rows']:
            with self.subTest(row=row):
                self.assertTrue(row['reason'].strip(), 'a row without a reason')
                self.assertNotIn('\n', row['reason'])
                self.assertGreaterEqual(row['bytes'], data['threshold'])
                self.assertIn(row['section'], ('.bss', '.data'))
                self.assertTrue((ROOT / 'engine/aga' / row['unit']).is_file(), row['unit'])
            keys.append((row['unit'], row['symbol'], row['section'], -row['bytes']))
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(static_memory.check(data['rows'], data)['problems'], [])


class BuildWiringTests(unittest.TestCase):
    def test_the_engine_build_runs_the_check(self):
        source = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        body = source.split('def check_engine_fpu(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn("summary['static_memory']=check_static_memory(", body)
        compile_body = source.split('def compile_engine(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn('static_memory_judged', compile_body)

    def test_the_build_check_refuses_and_writes_its_report(self):
        import build_aga
        rows, _ = rows_of()
        base = baseline_of(rows)
        grown = [dict(r) for r in rows]
        grown[0]['bytes'] += 2
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'base.json').write_text(json.dumps(base), encoding='utf-8')
            fake = [(r['unit'], r['symbol'], r['section'], r['bytes']) for r in grown]
            from unittest.mock import patch
            with patch.object(static_memory, 'read_objects', return_value=fake), \
                    patch.object(static_memory, 'BASELINE', out / 'base.json'):
                with self.assertRaises(SystemExit) as stop:
                    build_aga.check_static_memory(out / 'obj', out, out, True)
                self.assertIn('GROWN src/aw_fog.c depths', str(stop.exception))
                report = json.loads((out / 'static-memory.json').read_text(encoding='utf-8'))
                self.assertFalse(report['passed'])
                summary = build_aga.check_static_memory(out / 'obj', out, out, False)
                self.assertIsNone(summary['passed'])
            with patch.object(static_memory, 'read_objects', return_value=[(r['unit'], r['symbol'], r['section'],
                                                                             r['bytes']) for r in rows]), \
                    patch.object(static_memory, 'BASELINE', out / 'base.json'):
                self.assertTrue(build_aga.check_static_memory(out / 'obj', out, out, True)['passed'])


@unittest.skipUnless(NM and GCC, 'the m68k cross compiler is not on PATH')
class CompiledObjectTests(unittest.TestCase):
    def test_a_compiled_static_is_found_and_its_growth_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            aga = Path(tmp) / 'engine/aga'
            (aga / 'src').mkdir(parents=True)
            (aga / 'obj').mkdir()
            def build(size):
                # both buffers escape through the returned pointer, so the compiler keeps them as reservations
                (aga / 'src/aw_probe.c').write_text(
                    'static char table[%d];\nchar *probe(int i){static char lines[5000];lines[i]=1;table[i]=2;'
                    'return i&1?lines:table;}\n' % size, encoding='utf-8')
                subprocess.run([GCC, '-O1', '-c', '-o', str(aga / 'obj/aw_probe.o'), str(aga / 'src/aw_probe.c')],
                               check=True)
                return static_memory.reservations(static_memory.read_objects(aga / 'obj', NM))[0]
            rows = build(6000)
            names = {(r['unit'], r['symbol']): r['bytes'] for r in rows}
            self.assertEqual(set(names), {('src/aw_probe.c', 'table'), ('src/aw_probe.c', 'lines')})
            self.assertGreaterEqual(names[('src/aw_probe.c', 'table')], 6000)
            base = baseline_of(rows)
            self.assertTrue(static_memory.check(build(6000), base)['passed'])
            self.assertEqual([p['kind'] for p in static_memory.check(build(6400), base)['problems']], ['grown'])


if __name__ == '__main__':
    unittest.main()
