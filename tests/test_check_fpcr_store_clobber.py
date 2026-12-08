"""The engine build's check for float-to-integer stores through a clobbered register (ENGINE-FLOAT-INT-STORE-CLOBBER-72,
tools/check_fpcr_store_clobber.py), on objdump -d output. The two failing fixtures are the v0.0.72-dev7 engine's own
code (objdump of its aw_magic_rules.o and aw_mwhost.o): the check fails on them, so it fails on the old engine."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import check_fpcr_store_clobber as check  # noqa: E402


def dis(*lines):
    return '\n'.join(lines) + '\n'


# v0.0.72-dev7 AW_MagicLine: fx->mgef=(int)v[0]. d1 indexes the table slot (a0 = a2 + d1*4), then the conversion builds
# the round-to-zero mode in d1 and stores through a2@(18,d1:l:4): every effect number went to one wrong place
MAGIC_LINE_DEV7 = dis(
    '0000071a <_AW_MagicLine>:',
    '     932:\t41f2 1c00      \tlea a2@(0,d1:l:4),a0',
    '     936:\tf207           \t.short 0xf207',
    '     938:\t4444           \tnegw d4',
    '     93a:\tf200 b000      \tfmovel fpcr,d0',
    '     93e:\t7210           \tmoveq #16,d1',
    '     940:\t8280           \torl d0,d1',
    '     942:\t0241 ffdf      \tandiw #-33,d1',
    '     946:\tf201 9000      \tfmovel d1,fpcr',
    '     94a:\tf232 6000 1c18 \tfmovel %fp0,a2@(18,d1:l:4)',
    '     950:\tf200 9000      \tfmovel d0,fpcr',
    '     954:\t2146 001c      \tmovel d6,a0@(28)')
# v0.0.72-dev7 start_keep: starts[i].ref=(uint32_t)v->_float. d0 holds the slot's offset, then the saved FPCR
START_KEEP_DEV7 = dis(
    '000025d8 <_start_keep>:',
    '    263c:\t2009           \tmovel a1,d0',
    '    263e:\te588           \tlsll #2,d0',
    '    2650:\tf200 b000      \tfmovel fpcr,d0',
    '    2654:\t7210           \tmoveq #16,d1',
    '    2656:\t8280           \torl d0,d1',
    '    2658:\t0241 ffdf      \tandiw #-33,d1',
    '    265c:\tf201 9000      \tfmovel d1,fpcr',
    '    2660:\tf230 6000 0800 \tfmovel %fp0,a0@(0,d0:l)',
    '    2666:\tf200 9000      \tfmovel d0,fpcr')
# the same switch storing through a register it did not touch (dev7 AW_MagicLine's flags store): a correct store
FLAGS_STORE_DEV7 = dis(
    '0000071a <_AW_MagicLine>:',
    '     a5a:\tf200 b000      \tfmovel fpcr,d0',
    '     a5e:\t7210           \tmoveq #16,d1',
    '     a60:\t8280           \torl d0,d1',
    '     a62:\t0241 ffdf      \tandiw #-33,d1',
    '     a66:\tf201 9000      \tfmovel d1,fpcr',
    '     a6a:\tf232 6000 4820 \tfmovel %fp0,a2@(20,d4:l)',
    '     a70:\tf200 9000      \tfmovel d0,fpcr')
# a conversion into a register, then a store after the FPCR is restored: correct
TO_REGISTER = dis(
    '00001300 <_whole>:',
    '    1350:\tf202 9000      \tfmovel fpcr,d2',
    '    1352:\t7210           \tmoveq #16,d1',
    '    1354:\t8282           \torl d2,d1',
    '    1356:\t0241 ffdf      \tandiw #-33,d1',
    '    1358:\tf201 9000      \tfmovel d1,fpcr',
    '    135c:\tf200 6000      \tfmovel %fp0,d0',
    '    1360:\tf202 9000      \tfmovel d2,fpcr',
    '    1364:\t2380 1c00      \tmovel d0,a1@(0,d1:l:4)')


class CheckTests(unittest.TestCase):
    def test_the_dev7_magic_table_store_fails(self):
        result = check.check(MAGIC_LINE_DEV7)
        self.assertFalse(result['passed'])
        self.assertEqual(len(result['hits']), 1)
        hit = result['hits'][0]
        self.assertEqual((hit['function'], hit['address'], hit['registers']), ('_AW_MagicLine', '94a', ['d1']))

    def test_the_dev7_set_at_start_store_fails(self):
        result = check.check(START_KEEP_DEV7)
        self.assertFalse(result['passed'])
        self.assertEqual([(h['function'], h['registers']) for h in result['hits']], [('_start_keep', ['d0'])])

    def test_a_store_through_an_untouched_register_passes(self):
        result = check.check(FLAGS_STORE_DEV7)
        self.assertTrue(result['passed'])
        self.assertEqual(result['switches'], 1)

    def test_a_conversion_into_a_register_passes(self):
        self.assertTrue(check.check(TO_REGISTER)['passed'])

    def test_percent_spellings_and_relocation_lines(self):
        text = MAGIC_LINE_DEV7.replace('fpcr', '%fpcr').replace(' d1', ' %d1').replace(',d1', ',%d1').replace('d0,', '%d0,')
        text = text.replace('a2@(18,d1:l:4)', '%a2@(18,%d1:l:4)') + '\t\t\t94c: RELOC32\t.text\n'
        result = check.check(text)
        self.assertEqual([h['registers'] for h in result['hits']], [['d1']])

    def test_every_hit_is_reported(self):
        result = check.check(MAGIC_LINE_DEV7 + START_KEEP_DEV7 + FLAGS_STORE_DEV7)
        self.assertEqual([h['function'] for h in result['hits']], ['_AW_MagicLine', '_start_keep'])
        self.assertEqual(result['switches'], 3)

    def test_main_exit_codes_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad, good, report = Path(tmp) / 'bad.dis', Path(tmp) / 'good.dis', Path(tmp) / 'r.json'
            bad.write_text(START_KEEP_DEV7, encoding='utf-8', newline='\n')
            good.write_text(TO_REGISTER, encoding='utf-8', newline='\n')
            self.assertEqual(check.main(['--disassembly', str(bad), '--report', str(report)]), 1)
            self.assertFalse(json.loads(report.read_text(encoding='utf-8'))['passed'])
            self.assertEqual(check.main(['--disassembly', str(good)]), 0)


class BuildWiringTests(unittest.TestCase):
    def test_the_engine_build_refuses_a_hit(self):
        import build_aga
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with self.assertRaises(SystemExit) as stop:
                build_aga.check_fpcr_stores(MAGIC_LINE_DEV7, out)
            self.assertIn('_AW_MagicLine at 94a (d1)', str(stop.exception))
            self.assertFalse(json.loads((out / 'fpcr-store-clobber.json').read_text(encoding='utf-8'))['passed'])
            summary = build_aga.check_fpcr_stores(TO_REGISTER, out)
            self.assertEqual(summary, {'passed': True, 'switches': 1, 'report': 'fpcr-store-clobber.json'})

    def test_the_fpu_check_runs_it(self):
        source = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        body = source.split('def check_engine_fpu(', 1)[1].split('\ndef ', 1)[0]
        self.assertIn("summary['fpcr_store_clobber']=check_fpcr_stores(disassembly,out)", body)


if __name__ == '__main__':
    unittest.main()
