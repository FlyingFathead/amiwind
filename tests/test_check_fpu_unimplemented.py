"""The builder's 68040-unimplemented FPU check (ENGINE-FPU-UNIMPL-31) on synthetic
objdump -d -r output and linker maps: classification, call graph, allowlist; and on
pre-made objdump output of linked code: data in .text (FPU-CHECK-STRING-AS-DIV64-73)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import check_fpu_unimplemented as check  # noqa: E402

MAP = '''Linker script and memory map

 .text          0x00000000      0x100 obj/r_bsp.o
                0x00000000                R_RotateBmodel
                0x00000040                R_Other
 .text          0x00000100       0x80 obj/aw_profile.o
                0x00000100                AW_Print
 .text          0x00000180       0x40 /sdk/lib/libm.a(lib_a-cexp.o)
                0x00000180                cexp
 .text          0x000001c0       0x40 /sdk/lib/libc.a(lib_a-svfprintf.o)
                0x000001c0                _svfprintf_r
 .data          0x00000000       0x10 obj/r_bsp.o
'''


def dis(*lines):
    return '\n'.join(lines) + '\n'


# The gate-17936 case (FPU-CHECK-STRING-AS-DIV64-73), as the build reads it: the linked 68060 engine of
# v0.0.73-dev6 (c profile), objdump -d -r -m m68k:68040 of the stripped binary, and its link map. From the end of
# AW_FightCountsAdd to the first instructions of AW_FightResultLine, and the call from aw_fight.o. After
# AW_FightCountsAdd's rts lie AW_FightResultLine's strings "s", "OK", "FAILED", " (reference %lu)", ...; the end
# of "FAILED" and its NUL (4c45 4400) decode as a 64-bit DIVU.L at d3cc, which stopped that build.
GATE_17936_MAP = ''' .text          0x0000c3b4     0x168c obj/aw_fight_rules.o
                0x0000c774                AW_FightArgs
                0x0000d29c                AW_FightEndWords
                0x0000d2b8                AW_FightEndOk
                0x0000d2ca                AW_FightCountsAdd
                0x0000d47c                AW_FightResultLine
                0x0000d66e                AW_FightSummaryLine
                0x0000d744                AW_FightViewWords
 .text          0x0000da40     0x4138 obj/aw_fight.o
                0x00011a60                AW_FightInit
'''
GATE_17936_DIS = dis(
    '    d3b6:\t4cdf 0c1c      \tmoveml sp@+,d2-d4/a2-a3',
    '    d3ba:\tf21f d020      \tfmovemx sp@+,%fp2',
    '    d3be:\t4fef 001c      \tlea sp@(28),sp',
    '    d3c2:\t4e75           \trts',
    '    d3c4:\t7300           \t.short 0x7300',
    '    d3c6:\t4f4b           \t.short 0x4f4b',
    '    d3c8:\t0046 4149      \toriw #16713,d6',
    '    d3cc:\t4c45 4400      \tdivul d5,d0,d4',
    '    d3d0:\t2028 7265      \tmovel a0@(29285),d0',
    '    d3d4:\t6665           \tbnes 0xd43b',
    '    d3d6:\t7265           \tmoveq #101,d1',
    '    d3d8:\t6e63           \tbgts 0xd43d',
    '    d3da:\t6520           \tbcss 0xd3fc',
    '    d3dc:\t256c 7529 003b \tmovel a4@(29993),a2@(59)',
    '    d3e2:\t206c 6f6f      \tmoveal a4@(28527),a0',
    '    d3e6:\t7465           \tmoveq #101,d2',
    '    d3e8:\t6420           \tbccs 0xd40a',
    '    d3ea:\t2564 2069      \tmovel a4@-,a2@(8297)',
    '    d3ee:\t7465           \tmoveq #101,d2',
    '    d3f0:\t6d25           \tblts 0xd417',
    '    d3f2:\t7320           \t.short 0x7320',
    '    d3f4:\t2825           \tmovel a5@-,d4',
    '    d3f6:\t6420           \tbccs 0xd418',
    '    d3f8:\t6b69           \tbmis 0xd463',
    '    d3fa:\t6e64           \tbgts 0xd460',
    '    d3fc:\t2573 2900 6462 \tmovel a3@(0,d2:l),a2@(25698)',
    '    d402:\t6720           \tbeqs 0xd424',
    '    d404:\t2573 3a20 2573 \tmovel a3@(20,d3:l:2),a2@(9587)',
    '    d40a:\t3a20           \tmovew a0@-,d5',
    '    d40c:\t2573 2573 2025 \tmovel a3@(20257320)@(61667465),a2@(29216)',
    '    d412:\t7320 6166 7465 ',
    '    d418:\t7220 ',
    '    d41a:\t252e 3166      \tmovel a6@(12646),a2@-',
    '    d41e:\t2073 3a20      \tmoveal a3@(20,d3:l:2),a0',
    '    d422:\t2564 2073      \tmovel a4@-,a2@(8307)',
    '    d426:\t7769           \t.short 0x7769',
    '    d428:\t6e67           \tbgts 0xd491',
    '    d42a:\t732c           \t.short 0x732c',
    '    d42c:\t2025           \tmovel a5@-,d0',
    '    d42e:\t6420           \tbccs 0xd450',
    '    d430:\t6869           \tbvcs 0xd49b',
    '    d432:\t7473           \tmoveq #115,d2',
    '    d434:\t2c20           \tmovel a0@-,d6',
    '    d436:\t2564 206d      \tmovel a4@-,a2@(8301)',
    '    d43a:\t6973           \tbvss 0xd4af',
    '    d43c:\t7365           \t.short 0x7365',
    '    d43e:\t732c           \t.short 0x732c',
    '    d440:\t2025           \tmovel a5@-,d0',
    '    d442:\t2e30 6620      \tmovel a0@(20,d6:w:8),d7',
    '    d446:\t6865           \tbvcs 0xd4ad',
    '    d448:\t616c           \tbsrs 0xd4b6',
    '    d44a:\t7468           \tmoveq #104,d2',
    '    d44c:\t2064           \tmoveal a4@-,a0',
    '    d44e:\t6561           \tbcss 0xd4b1',
    '    d450:\t6c74           \tbges 0xd4c6',
    '    d452:\t2c20           \tmovel a0@-,d6',
    '    d454:\t252e 3066      \tmovel a6@(12390),a2@-',
    '    d458:\t2074 616b 656e \tmoveal a4@(656e)@(2c202564),a0',
    '    d45e:\t2c20 2564 ',
    '    d462:\t2062           \tmoveal a2@-,a0',
    '    d464:\t6c6f           \tbges 0xd4d5',
    '    d466:\t636b           \tblss 0xd4d3',
    '    d468:\t6564           \tbcss 0xd4ce',
    '    d46a:\t2c20           \tmovel a0@-,d6',
    '    d46c:\t2564 2068      \tmovel a4@-,a2@(8296)',
    '    d470:\t6561           \tbcss 0xd4d3',
    '    d472:\t6c73           \tbges 0xd4e7',
    '    d474:\t2573 3b20 2573 \tmovel a3@(2573,d3:l:2),a2@(0)',
    '    d47a:\t0000 ',
    '    d47c:\t4fef ff80      \tlea sp@(-128),sp',
    '    d480:\tf227 e004      \tfmovemx %fp2,sp@-',
    '    d484:\t48e7 3f2e      \tmoveml d2-d7/a2/a4-a6,sp@-',
    '    d488:\t246f 00d4      \tmoveal sp@(212),a2',
    '    d48c:\t262f 00d8      \tmovel sp@(216),d3',
    '    d490:\t422f 0034      \tclrb sp@(52)',
    '    d494:\t422f 0084      \tclrb sp@(132)',
    '    d498:\t4aaf 00c8      \ttstl sp@(200)',
    '    d49c:\t6600 00ea      \tbnew 0xd588',
    '    d4a0:\t4a83           \ttstl d3',
    '    ea60:\t4eb9 0000 d2ca \tjsr 0xd2ca',
    '\t\t\tea62: RELOC32\t.text',
)

# Functions assembled with the SDK and linked like the engine (m68k-amigaos-as -m68060; m68k-amigaos-ld -s -Map),
# read as the build reads the engine (objdump -d -r -m m68k:68040 of the stripped binary, and the map). In order:
# reached_div64 runs the bytes 4c45 4400 ("LED" and a NUL) as its 64-bit DIVU.L; reached_mul64, reached_fscc,
# reached_fsin and reached_fmovem (fmovemx d0,sp@- and back: a dynamic register list) run their trap;
# branch_over_text keeps "s", "OK", "FAILED" between a bras and its target, then runs 4c45 4400; text_after_rts
# is the gate's case; uses_pointer calls a static function (fsgt) only through a pointer kept in .data;
# noreturn_then_text falls from a call that never returns into the same text; odd_text ends with "FAILED", NUL
# and a pad byte, which objdump decodes together with the start of after_odd_text (fsgt).
TRAPS_MAP = ''' .text          0x00000000       0xbc traps.o
                0x00000000                reached_div64
                0x0000000e                reached_mul64
                0x0000001a                reached_fscc
                0x0000002e                reached_fsin
                0x0000003a                reached_fmovem
                0x00000046                branch_over_text
                0x00000062                text_after_rts
                0x00000076                uses_pointer
                0x00000092                noreturn_then_text
                0x000000a2                odd_text
                0x000000b2                after_odd_text
                0x000000b8                last
'''
TRAPS_DIS = dis(
    '   0:\t282f 0004      \tmovel sp@(4),d4',
    '   4:\t2a2f 0008      \tmovel sp@(8),d5',
    '   8:\t4c45 4400      \tdivul d5,d0,d4',
    '   c:\t4e75           \trts',
    '   e:\t202f 0004      \tmovel sp@(4),d0',
    '  12:\t4c2f 0401 0008 \tmulul sp@(8),d1,d0',
    '  18:\t4e75           \trts',
    '  1a:\tf22f 4400 0004 \tfmoves sp@(4),%fp0',
    '  20:\tf22f 4438 0008 \tfcmps sp@(8),%fp0',
    '  26:\tf240 0012      \tfsgt d0',
    '  2a:\t49c0           \textbl d0',
    '  2c:\t4e75           \trts',
    '  2e:\tf22f 4400 0004 \tfmoves sp@(4),%fp0',
    '  34:\tf200 000e      \tfsinx %fp0,%fp0',
    '  38:\t4e75           \trts',
    '  3a:\t7030           \tmoveq #48,d0',
    '  3c:\tf227 e800      \tfmovemx d0,sp@-',
    '  40:\tf21f d800      \tfmovemx sp@+,d0',
    '  44:\t4e75           \trts',
    '  46:\t41fa 0004      \tlea %pc@(0x4c),a0',
    '  4a:\t600c           \tbras 0x58',
    '  4c:\t7300           \t.short 0x7300',
    '  4e:\t4f4b           \t.short 0x4f4b',
    '  50:\t0046 4149      \toriw #16713,d6',
    '  54:\t4c45 4400      \tdivul d5,d0,d4',
    '  58:\t282f 0004      \tmovel sp@(4),d4',
    '  5c:\t4c45 4400      \tdivul d5,d0,d4',
    '  60:\t4e75           \trts',
    '  62:\t203c 0000 006a \tmovel #106,d0',
    '\t\t\t64: RELOC32\t.text',
    '  68:\t4e75           \trts',
    '  6a:\t7300           \t.short 0x7300',
    '  6c:\t4f4b           \t.short 0x4f4b',
    '  6e:\t0046 4149      \toriw #16713,d6',
    '  72:\t4c45 4400      \tdivul d5,d0,d4',
    '  76:\t2079 0000 0000 \tmoveal 0x0,a0',
    '\t\t\t78: RELOC32\t.data',
    '  7c:\t4e90           \tjsr a0@',
    '  7e:\t4e75           \trts',
    '  80:\tf22f 4400 0004 \tfmoves sp@(4),%fp0',
    '  86:\tf22f 4438 0008 \tfcmps sp@(8),%fp0',
    '  8c:\tf240 0012      \tfsgt d0',
    '  90:\t4e75           \trts',
    '  92:\t4eba ff9a      \tjsr %pc@(0x2e)',
    '  96:\t7300           \t.short 0x7300',
    '  98:\t4f4b           \t.short 0x4f4b',
    '  9a:\t0046 4149      \toriw #16713,d6',
    '  9e:\t4c45 4400      \tdivul d5,d0,d4',
    '  a2:\t203c 0000 00aa \tmovel #170,d0',
    '\t\t\ta4: RELOC32\t.text',
    '  a8:\t4e75           \trts',
    '  aa:\t4641           \tnotw d1',
    '  ac:\t494c           \t.short 0x494c',
    '  ae:\t4544           \t.short 0x4544',
    '  b0:\t0000 f240      \torib #64,d0',
    '  b4:\t0012 4e75      \torib #117,a2@',
    '  b8:\t4e75           \trts',
    '\t...',
)


class ClassificationTests(unittest.TestCase):
    def test_full_68040_unimplemented_list_and_packed_operands(self):
        for name in ('fint', 'fintrz', 'fmovecr', 'fsincos', 'fsin', 'fcos', 'ftan', 'fatan', 'fasin',
                     'facos', 'fetox', 'fetoxm1', 'ftwotox', 'ftentox', 'flogn', 'flognp1', 'flog10',
                     'flog2', 'fsinh', 'fcosh', 'ftanh', 'fatanh', 'fgetexp', 'fgetman', 'fmod',
                     'frem', 'fscale'):
            for spelling in (name, name + 'x', name + 'd', name + 's'):
                self.assertTrue(check.unimplemented(spelling), spelling)
        for packed in ('fmovep', 'faddp', 'fmulp'):
            self.assertTrue(check.unimplemented(packed), packed)

    def test_implemented_instructions_pass(self):
        for name in ('fmovex', 'fmoves', 'fmoved', 'fmovel', 'fmovemx', 'fmoveml', 'faddx', 'fsadds',
                     'fdmuld', 'fdivx', 'fsqrtx', 'fssqrts', 'fabsx', 'fnegx', 'fcmpx', 'ftstx',
                     'fbeq', 'fbolt', 'fsave', 'frestore', 'fnop', 'movel', 'jsr', 'fsglmulx'):
            self.assertFalse(check.unimplemented(name), name)


class GraphTests(unittest.TestCase):
    def run_check(self, disassembly, allowed=()):
        return check.check(disassembly, MAP, {'allowed': list(allowed)})

    def test_engine_call_into_trapping_library_fails_with_path(self):
        result = self.run_check(dis(
            '   10:\t4eb9 0000 0180 \tjsr 0x180',
            '\t\t\t12: RELOC32\t.text',
            '  184:\tf200 5c0f      \tfmovecrx #15,%fp1'))
        self.assertFalse(result['passed'])
        row = [r for r in result['engine_failures'] if r['function'] == 'R_RotateBmodel'][0]
        self.assertEqual(row['path'], ['R_RotateBmodel', 'cexp'])
        self.assertEqual(result['unimplemented_instructions'], 1)

    def test_register_loaded_and_pc_relative_references_count(self):
        for line in ('   44:\t47f9 0000 0180 \tlea 0x180,a3', '   44:\t4eba 0140      \tjsr %pc@(0x180)'):
            lines = [line]
            if 'lea' in line:
                lines.append('\t\t\t46: RELOC32\t.text')
            result = self.run_check(dis(*lines, '  190:\tf200 0003      \tfintrzx %fp0,%fp0'))
            self.assertIn('R_Other', [r['function'] for r in result['engine_failures']], line)

    def test_data_addresses_are_not_code_references(self):
        result = self.run_check(dis(
            '   10:\t2039 0000 0180 \tmovel 0x180,d0',
            '\t\t\t12: RELOC32\t.bss',
            '   20:\t2f3c 0000 0180 \tmovel #0x180,sp@-',
            '  184:\tf200 5c0f      \tfmovecrx #15,%fp1'))
        self.assertTrue(result['passed'], result['engine_failures'])

    def test_allowlist_cuts_named_callers_only(self):
        lines = ('   10:\t4eb9 0000 01c0 \tjsr 0x1c0', '\t\t\t12: RELOC32\t.text',
                 '  104:\t4eb9 0000 01c0 \tjsr 0x1c0', '\t\t\t106: RELOC32\t.text',
                 '  1c4:\tf200 0003      \tfintrzx %fp0,%fp1')
        everyone = self.run_check(dis(*lines), [{'function': '_svfprintf_r', 'callers': '*', 'why': 't'}])
        self.assertTrue(everyone['passed'])
        one = self.run_check(dis(*lines), [{'function': '_svfprintf_r', 'callers': ['AW_Print'], 'why': 't'}])
        self.assertEqual([r['function'] for r in one['engine_failures']], ['R_RotateBmodel'])
        unused = self.run_check(dis('  1c4:\tf200 0003      \tfintrzx %fp0,%fp1'),
                                [{'function': 'cexp', 'callers': '*', 'why': 't'}])
        self.assertEqual(unused['allowlist_unused'], ['cexp'])

    def test_unimplemented_instruction_in_engine_object_fails(self):
        result = self.run_check(dis('  108:\tf200 0001      \tfintx %fp0,%fp0'))
        self.assertEqual([r['function'] for r in result['engine_failures']], ['AW_Print'])

    def test_pointer_table_in_text_is_not_an_instruction(self):
        # ENGINE-FPU-DATA-DECODE-33: a constant table of .text pointers (0x0003f2xx) decodes as
        # fintrz; the opcode lies inside a relocated longword, so it is data, not code.
        table = dis(
            '   44:\t0000 0003      \torib #3,%d0',
            '\t\t\t46: RELOC32\t.text',
            '   48:\tf202 0003      \tfintrzx %fp0,%fp0',
            '\t\t\t4a: RELOC32\t.text',
            '   4c:\tf210 0003      \tfintrzx %fp0,%fp0')
        result = self.run_check(table)
        self.assertTrue(result['passed'], result)
        self.assertEqual(result['unimplemented_instructions'], 0)
        # A real instruction keeps failing, even right after a relocated operand.
        real = dis(
            '   44:\t4eb9 0000 0040 \tjsr 0x40',
            '\t\t\t46: RELOC32\t.text',
            '   4a:\tf203 0003      \tfintrzx %fp0,%fp0')
        result = self.run_check(real)
        self.assertFalse(result['passed'])
        self.assertEqual(result['unimplemented_instructions'], 1)

    def test_a_switch_jump_table_is_data(self):
        # v0.0.63 (MW-CONSOLE-COMMANDS-62): host_call's switch table: 16-bit offsets after "jmp %pc@(T,d0:w)" decode
        # as fgetexp (0xf210 0x159e); the words up to the first case past the table are data. A real instruction
        # at that case still fails.
        table = dis(
            '   40:\t4efb 0002      \tjmp %pc@(0x44,d0:w)',
            '   44:\tf210           \t.short 0xf210',
            '   46:\tf210 159e      \tfgetexpx %fp5,%fp3',
            '   4a:\t000c           \torib #12,d0',
            '   4c:\t0010           \t.short 0x0010',
            '   50:\tf203 0003      \tfintrzx %fp0,%fp0')
        result = self.run_check(table)
        self.assertEqual(result['unimplemented_instructions'], 1, result)   # only the case code at 0x50


class Cpu68060Tests(unittest.TestCase):
    """--cpu 68060 (docs/68060.md, ENGINE-060-FSCC-41): the 68060's unimplemented set, in the objdump
    spelling of this SDK (registers without %)."""

    def kind(self, mnemonic, operands=''):
        return check.trap_kind(mnemonic, operands, '68060')

    def test_fpu_conditionals_trap(self):
        for m in ('fsgt', 'fsne', 'fseq', 'fslt', 'fsugt', 'fsngle', 'fsst', 'fssf', 'fsogl'):
            self.assertEqual(self.kind(m, 'd0'), 'fscc', m)
        self.assertEqual(self.kind('fdbne', 'd1,0x40'), 'fdbcc')
        for m in ('ftrapne', 'ftrapnew', 'ftrapeql'):
            self.assertEqual(self.kind(m, '#1'), 'ftrapcc', m)
        # arithmetic with an s (single) prefix, and other fs... mnemonics, are not FScc
        for m, ops in (('fsnegx', '%fp0,%fp1'), ('fsaddx', '%fp1,%fp0'), ('fsglmulx', '%fp1,%fp0'),
                       ('fsgldivx', '%fp1,%fp0'), ('fsqrtx', '%fp0'), ('fsubx', '%fp1,%fp0'), ('fsave', 'sp@-'),
                       ('fsmoves', 'd0,%fp0'), ('fsabsx', '%fp0')):
            self.assertIsNone(self.kind(m, ops), m)

    def test_fint_runs_on_the_68060_only(self):
        self.assertIsNone(self.kind('fintrzx', '%fp0,%fp1'))
        self.assertIsNone(self.kind('fintx', '%fp0,%fp1'))
        self.assertEqual(check.trap_kind('fintrzx', '%fp0,%fp1', '68040'), 'fpu')
        for m in ('fsinx', 'fmovecrx', 'fetoxx', 'fmodx', 'fgetexpx', 'fscalex'):
            self.assertEqual(self.kind(m, '%fp0,%fp1'), 'fpu', m)
        self.assertEqual(self.kind('fmovep', '%fp0,a0@'), 'fpu')

    def test_effective_address_forms(self):
        self.assertEqual(self.kind('fmovemx', 'a0@,d1'), 'fmovem-dynamic')
        self.assertEqual(self.kind('fmovemx', '%d0,%a0@'), 'fmovem-dynamic')
        self.assertIsNone(self.kind('fmovemx', '%fp0-%fp2,sp@-'))
        self.assertIsNone(self.kind('fmovemx', 'sp@+,%fp2'))
        self.assertEqual(self.kind('fmoveml', '#0,fpsr/fpcr'), 'fmovem-control-immediate')
        self.assertIsNone(self.kind('fmovel', '#0,fpcr'))
        self.assertEqual(self.kind('fmovex', '#0x3fff0000800000000000,%fp0'), 'fpu-immediate')
        self.assertIsNone(self.kind('fmoves', '#0x3f800000,%fp0'))
        self.assertIsNone(self.kind('fmoved', '#0x3ff0000000000000,%fp0'))

    def test_integer_instructions(self):
        self.assertEqual(self.kind('mulsl', 'd1,d2,d0'), 'mul64')
        self.assertEqual(self.kind('mulul', '#-858993459,d0,d1'), 'mul64')
        self.assertIsNone(self.kind('mulsl', 'd1,d0'))
        # commas inside an indexed operand are not operand separators
        self.assertIsNone(self.kind('mulsl', 'a0@(0,d0:l:4),d1'))
        self.assertEqual(self.kind('divsl', 'd1,d2,d0'), 'div64')
        self.assertEqual(self.kind('divul', 'd3,d1,d0'), 'div64')
        self.assertIsNone(self.kind('divsll', 'd1,d2,d0'))
        self.assertIsNone(self.kind('divull', 'd1,d0,d0'))
        for m, kind in (('movepw', 'movep'), ('movepl', 'movep'), ('chk2l', 'chk2'), ('cmp2b', 'cmp2'),
                        ('cas2w', 'cas2')):
            self.assertEqual(self.kind(m, 'd0,a0@(2)'), kind, m)
        self.assertIsNone(check.trap_kind('mulsl', 'd1,d2,d0', '68040'))
        self.assertIsNone(self.kind('movel', 'd0,d1'))

    def test_operands_split_at_top_level(self):
        self.assertEqual(check.operands_of('a0@(0,d0:l:4),d1'), ['a0@(0,d0:l:4)', 'd1'])
        self.assertEqual(check.operands_of(' d1,d2,d0 '), ['d1', 'd2', 'd0'])
        self.assertEqual(check.operands_of(''), [])

    def test_check_reports_kinds_per_function_and_fails_on_engine_traps(self):
        disassembly = dis(
            '   10:\tf240 0012      \tfsgt d0',
            '   14:\t4c01 0c02      \tmulsl d1,d2,d0',
            '   18:\t0d0a 0073      \tmovepw a2@(115),d6',
            '  108:\tf200 0083      \tfintrzx %fp0,%fp1')
        result = check.check(disassembly, MAP, {'allowed': []}, '68060')
        self.assertFalse(result['passed'])
        self.assertEqual(result['cpu'], '68060')
        self.assertEqual(result['trap_kinds'], {'fscc': 1, 'movep': 1, 'mul64': 1})
        row = result['functions_by_kind']['R_RotateBmodel']
        self.assertEqual(row['kinds'], {'fscc': 1, 'movep': 1, 'mul64': 1})
        self.assertTrue(row['engine'])
        self.assertEqual(result['unimplemented_instructions'], 2)   # movep: decoded data, not counted
        self.assertEqual([r['function'] for r in result['engine_failures']], ['R_RotateBmodel'])
        # the same binary in 68040 mode: FINTRZ fails, the rest runs in hardware
        result = check.check(disassembly, MAP, {'allowed': []})
        self.assertEqual([r['function'] for r in result['engine_failures']], ['AW_Print'])
        self.assertNotIn('trap_kinds', result)

    def test_decoded_data_alone_passes(self):
        result = check.check(dis('   18:\t0d0a 0073      \tmovepw a2@(115),d6'), MAP, {'allowed': []}, '68060')
        self.assertTrue(result['passed'])
        self.assertEqual(result['trap_kinds'], {'movep': 1})

    def test_68060_allowlist_is_justified(self):
        self.assertEqual(check.allowlist_path('68060').name, 'fpu-unimplemented-allowlist-68060.json')
        self.assertEqual(check.allowlist_path('68040'), check.ALLOWLIST)
        data = json.loads(check.ALLOWLIST_68060.read_text(encoding='utf-8'))
        names = [row['function'] for row in data['allowed']]
        self.assertEqual(len(names), len(set(names)))
        for row in data['allowed']:
            self.assertEqual(set(row), {'function', 'callers', 'why'})
            self.assertGreater(len(row['why']), 30, row['function'])
        # engine code itself is never allowlisted: only C library and libgcc functions
        for name in names:
            self.assertFalse(name[:1].isupper() or name.startswith(('AW_', 'R_', 'D_', 'CHIM_')), name)
        self.assertNotIn('cexp', names)


class TextInCodeTests(unittest.TestCase):
    """Data in .text (FPU-CHECK-STRING-AS-DIV64-73): text that no code reaches is never an instruction; a trap
    that code reaches, or whose bytes are not text, still counts (the module docstring)."""

    def run_check(self, disassembly, map_text, cpu='68060'):
        return check.check(disassembly, map_text, {'allowed': []}, cpu)

    def test_gate_17936_strings_after_an_rts_pass(self):
        result = self.run_check(GATE_17936_DIS, GATE_17936_MAP)
        self.assertTrue(result['passed'], result['engine_failures'])
        self.assertEqual(result['unimplemented_instructions'], 0)
        self.assertEqual(result['trap_kinds'], {})
        self.assertEqual(result['text_sites_dropped'], [dict(
            function='AW_FightCountsAdd', site='d3cc divul d5,d0,d4', kind='div64', text='FAILED\\0')])
        self.assertEqual(result['function_starts_decoded_across'], 0)

    def test_the_same_bytes_reached_by_code_fail(self):
        # Without the rts, AW_FightCountsAdd falls through into the bytes: they are code, and 4c45 4400 is a
        # 64-bit DIVU.L the 68060 traps.
        fallthrough = GATE_17936_DIS.replace('4e75           \trts', '4e71           \tnop')
        self.assertNotEqual(fallthrough, GATE_17936_DIS)
        result = self.run_check(fallthrough, GATE_17936_MAP)
        self.assertFalse(result['passed'])
        self.assertEqual(result['text_sites_dropped'], [])
        row = [r for r in result['engine_failures'] if r['function'] == 'AW_FightCountsAdd'][0]
        self.assertEqual(row['instructions'], ['d3cc divul d5,d0,d4'])
        self.assertEqual(result['trap_kinds'], {'div64': 1})

    def test_traps_in_linked_functions_still_fail(self):
        result = self.run_check(TRAPS_DIS, TRAPS_MAP)
        self.assertFalse(result['passed'])
        failures = {r['function']: r['instructions'] for r in result['engine_failures']}
        self.assertEqual(failures, {
            'reached_div64': ['8 divul d5,d0,d4'],                 # the bytes of "LED" and a NUL, run as code
            'reached_mul64': ['12 mulul sp@(8),d1,d0'],
            'reached_fscc': ['26 fsgt d0'],
            'reached_fsin': ['34 fsinx %fp0,%fp0'],
            'reached_fmovem': ['3c fmovemx d0,sp@-', '40 fmovemx sp@+,d0'],
            'branch_over_text': ['5c divul d5,d0,d4'],             # the branch target after the text is code
            'uses_pointer': ['8c fsgt d0'],                         # unreached (a pointer in .data), not text
            'noreturn_then_text': ['9e divul d5,d0,d4'],           # fall-through after a call: counted as code
        })
        self.assertEqual(result['trap_kinds'], {'div64': 3, 'fmovem-dynamic': 2, 'fpu': 1, 'fscc': 2, 'mul64': 1})
        # Only the text between a function's parts and after an rts, which no code reaches, is dropped.
        self.assertEqual([(d['function'], d['site'], d['text']) for d in result['text_sites_dropped']], [
            ('branch_over_text', '54 divul d5,d0,d4', 'FAILED\\0'),
            ('text_after_rts', '72 divul d5,d0,d4', 'FAILED\\0')])
        self.assertNotIn('text_after_rts', failures)

    def test_function_starts_decoded_across_are_counted(self):
        # odd_text's "FAILED", its NUL and the pad byte: objdump decodes "0000 f240" across after_odd_text's start
        # at 0xb2, so the fsgt there is read out of step (FPU-CHECK-MISALIGNED-DECODE-73). The row counts as
        # reached, so nothing in it is taken for text.
        result = self.run_check(TRAPS_DIS, TRAPS_MAP)
        self.assertEqual(result['function_starts_decoded_across'], 1)
        self.assertNotIn('odd_text', [d['function'] for d in result['text_sites_dropped']])

    def test_unreached_bytes_that_are_not_text_still_count(self):
        def failures(*lines):
            result = self.run_check(dis('    0:\t4e75           \trts', *lines), MAP)
            return [r['instructions'] for r in result['engine_failures']], result['text_sites_dropped']
        # 0x01 is not text: a 64-bit divide with d1 as its high register
        self.assertEqual(failures('    2:\t4c45 4401      \tdivul d5,d1,d4'),
                         ([['2 divul d5,d1,d4']], []))
        # "L|D", a NUL, then "ABCD" with no NUL after it: not closed, so not text
        lines = ('    2:\t4c7c 4400 4142 \tdivul #1094861636,d0,d4', '    8:\t4344 ',
                 '    a:\tf240 0012      \tfsgt d0')
        self.assertEqual(failures(*lines), ([['2 divul #1094861636,d0,d4', 'a fsgt d0']], []))
        # the same with zero bytes after it (left out by objdump as "..."): closed, so text
        result = self.run_check(dis('    0:\t4e75           \trts', *lines[:2], '\t...',
                                    '   10:\tf240 0012      \tfsgt d0'), MAP)
        self.assertEqual([r['instructions'] for r in result['engine_failures']], [['10 fsgt d0']])
        self.assertEqual([d['site'] for d in result['text_sites_dropped']], ['2 divul #1094861636,d0,d4'])

    def test_68040_check_is_unchanged(self):
        # The 68040's list has no integer traps; FSIN fails in its function and in the one that calls it.
        result = self.run_check(TRAPS_DIS, TRAPS_MAP, '68040')
        self.assertEqual({r['function']: r['path'] for r in result['engine_failures']},
                         {'reached_fsin': ['reached_fsin'], 'noreturn_then_text': ['noreturn_then_text', 'reached_fsin']})
        self.assertEqual(result['unimplemented_instructions'], 1)
        self.assertEqual(result['text_sites_dropped'], [])
        self.assertTrue(self.run_check(GATE_17936_DIS, GATE_17936_MAP, '68040')['passed'])

    def test_continuation_lines_and_zero_runs_are_not_instructions(self):
        # The rest of a long instruction ("ADDR:\tWORDS", no mnemonic) was once read with its last word as the
        # mnemonic ("fdbf": an FDBcc); "\t..." stands for a run of zero bytes objdump left out.
        result = self.run_check(dis('    0:\t23fc 0000 0001 \tmovel #1,0x1234fdbf', '    6:\t1234 fdbf ',
                                    '    a:\t4e75           \trts', '\t...', '   20:\t4e75           \trts'), MAP)
        self.assertTrue(result['passed'], result['engine_failures'])
        self.assertEqual(result['trap_kinds'], {})


class RepositoryTests(unittest.TestCase):
    def test_allowlist_is_justified_line_by_line(self):
        data = json.loads(check.ALLOWLIST.read_text(encoding='utf-8'))
        names = [row['function'] for row in data['allowed']]
        self.assertEqual(len(names), len(set(names)))
        for row in data['allowed']:
            self.assertEqual(set(row), {'function', 'callers', 'why'})
            self.assertTrue(row['callers'] == '*' or (isinstance(row['callers'], list) and row['callers']))
            self.assertGreater(len(row['why']), 30, row['function'])
        for banned in ('sin', 'cos', 'cexp', 'atan', 'atan2', 'tan', 'exp', '__kernel_sin', '__kernel_cos'):
            self.assertNotIn(banned, names, 'trigonometry must stay unlinked, not allowlisted')
        for banned in ('pow', '__ieee754_pow'):
            # ENGINE-GAMMA-POW-35: the gamma table uses Q_GammaPow (mathlib.c).
            self.assertNotIn(banned, names, 'pow must stay unlinked, not allowlisted')
        for banned in ('_strtod_l', '_dtoa_r', '_svfprintf_r', '_vfprintf_r', '__fixdfdi', '__fixunsdfdi'):
            self.assertNotIn(banned, names, 'C library float parsing/printing must stay unlinked (aw_format.c)')

    def test_engine_uses_its_own_text_number_conversion(self):
        # ENGINE-FPSP-MISSING-31: the C library's atof/strtod/scanf and printf
        # float code execute FINTRZ; the engine parses with Q_atof/Q_strtod/
        # Q_sscanf/Q_fscanf and links the printf family to Q_vsnprintf.
        import re
        call = re.compile(r'(?<![\w.])(atof|strtod|strtof|sscanf|fscanf|vsscanf|vfscanf|scanf)\s*\(')
        bad = []
        for p in sorted((ROOT / 'engine/aga/src').glob('*.c')):
            if p.name == 'aw_format.c':
                continue
            for n, line in enumerate(p.read_text(encoding='latin-1').splitlines(), 1):
                code = line.split('//')[0]
                if call.search(code) and not code.lstrip().startswith(('*', '/*')):
                    bad.append(f'{p.name}:{n}: {line.strip()}')
        self.assertEqual(bad, [])
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        wraps = set(re.findall(r'-Wl,--wrap=(\w+)', makefile))
        self.assertTrue({'sprintf', 'snprintf', 'vsprintf', 'vsnprintf',
                         'fprintf', 'vfprintf', 'printf', 'vprintf'} <= wraps, wraps)
        self.assertIn('$(FORMAT_WRAPS)', makefile)

    def test_no_star_field_widths_in_engine_format_strings(self):
        # The Amiga C library prints "%0*ld" literally (REMOTE-STATE-WIDTH-31).
        import re
        star = re.compile(r'"[^"]*%[-+ #0]*\*[^"]*"')
        bad = [f'{p.name}:{n}' for p in sorted((ROOT / 'engine/aga/src').glob('*.c'))
               for n, line in enumerate(p.read_text(encoding='latin-1').splitlines(), 1)
               if 'printf' in line and star.search(line)]
        self.assertEqual(bad, [])

    def test_engine_build_runs_the_check_and_links_a_map(self):
        builder = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertIn('check_fpu_unimplemented.check(', builder)
        self.assertIn("'-d','-r','-m','m68k:68040'", builder)
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertIn('-Wl,-Map,build/AmiQuakeGCC.map', makefile)
        self.assertIn('-fno-builtin-sin -fno-builtin-cos', makefile)


if __name__ == '__main__':
    unittest.main()
