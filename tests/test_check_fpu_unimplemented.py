"""The builder's 68040-unimplemented FPU check (ENGINE-FPU-UNIMPL-31) on synthetic
objdump -d -r output and linker maps: classification, call graph, allowlist; and on
pre-made objdump output of linked code: data in .text (FPU-CHECK-STRING-AS-DIV64-73), and a switch's jump
table read only to its real end (FPU-CHECK-TABLE-OVERREAD-75)."""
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

# A switch's jump table and the code after it (FPU-CHECK-TABLE-OVERREAD-75), assembled with the SDK and linked like the
# engine (m68k-amigaos-as -m68060; m68k-amigaos-ld -s -Map; objdump -d -r -m m68k:68040), as the v0.0.75-dev6 engine
# has it: AW_DialSwitch (moveq #2; cmpl; bcs: a table of 3 words) and AW_DialSwitchReg (its bound in a register: no
# bound check to read) each keep, after their table, the default path "pea 0x52.w" / "pea 0x22.w"; read as table
# offsets, that word points at 0x64 in tkeys.o, the strings "s", "OK", "FAILED" after AW_KeysResult's rts, which no
# code reaches. The walk from that false case reached the bytes "LED" and a NUL (4c45 4400 at 0x6c) and counted
# them as a 64-bit DIVU.L, like gate 18131's "2367ae divul d5,d0,d4" in aw_winkeys.o.
TABLE_THEN_TEXT_MAP = ''' .text          0x00000000       0x60 tdial.o
                0x00000000                AW_DialSwitch
                0x0000002e                AW_DialSwitchReg
 .text          0x00000060       0x14 tkeys.o
                0x00000060                AW_KeysResult
                0x00000070                AW_KeysNext
'''
TABLE_THEN_TEXT_DIS = dis(
    '   0:\t206f 0004      \tmoveal sp@(4),a0',
    '   4:\t7002           \tmoveq #2,d0',
    '   6:\tb088           \tcmpl a0,d0',
    '   8:\t650e           \tbcss 0x18',
    '   a:\t303b 8a06      \tmovew %pc@(0x12,a0:l:2),d0',
    '   e:\t4efb 0002      \tjmp %pc@(0x12,d0:w)',
    '  12:\t0010 0014      \torib #20,a0@',
    '  16:\t0018 4878      \torib #120,a0@+',
    '  1a:\t0052 588f      \toriw #22671,a2@',
    '  1e:\t70ff           \tmoveq #-1,d0',
    '  20:\t4e75           \trts',
    '  22:\t700a           \tmoveq #10,d0',
    '  24:\t4e75           \trts',
    '  26:\t700b           \tmoveq #11,d0',
    '  28:\t4e75           \trts',
    '  2a:\t700c           \tmoveq #12,d0',
    '  2c:\t4e75           \trts',
    '  2e:\t206f 0004      \tmoveal sp@(4),a0',
    '  32:\t7402           \tmoveq #2,d2',
    '  34:\t2202           \tmovel d2,d1',
    '  36:\tb488           \tcmpl a0,d2',
    '  38:\t650e           \tbcss 0x48',
    '  3a:\t303b 8a06      \tmovew %pc@(0x42,a0:l:2),d0',
    '  3e:\t4efb 0002      \tjmp %pc@(0x42,d0:w)',
    '  42:\t0010 0014      \torib #20,a0@',
    '  46:\t0018 4878      \torib #120,a0@+',
    '  4a:\t0022 588f      \torib #-113,a2@-',
    '  4e:\t70ff           \tmoveq #-1,d0',
    '  50:\t4e75           \trts',
    '  52:\t7014           \tmoveq #20,d0',
    '  54:\t4e75           \trts',
    '  56:\t7015           \tmoveq #21,d0',
    '  58:\t4e75           \trts',
    '  5a:\t7016           \tmoveq #22,d0',
    '  5c:\t4e71           \tnop',
    '  5e:\t4e75           \trts',
    '  60:\t7000           \tmoveq #0,d0',
    '  62:\t4e75           \trts',
    '  64:\t7300           \t.short 0x7300',
    '  66:\t4f4b           \t.short 0x4f4b',
    '  68:\t0046 4149      \toriw #16713,d6',
    '  6c:\t4c45 4400      \tdivul d5,d0,d4',
    '  70:\t7001           \tmoveq #1,d0',
    '  72:\t4e75           \trts',
)

# Switches with their own bound check, made the same way. AW_Pick (moveq #2; cmpl d1,d0; bcs: 3 words) keeps its
# default path between the table and its first case: an FScc at 0x20; its case 0 (0x26) is "LED" and a NUL run as a
# 64-bit DIVU.L, which only the table reaches. AW_PickByte (cmpib #3; bhis; andil #255: 4 words) has a 64-bit MULU.L
# right after its table (0x54), whose words point forward inside the function (the last of the map).
BOUNDED_TABLES_MAP = ''' .text          0x00000000       0x6c tpick.o
                0x00000000                AW_Pick
                0x00000034                AW_PickByte
'''
BOUNDED_TABLES_DIS = dis(
    '   0:\t222f 0004      \tmovel sp@(4),d1',
    '   4:\t7002           \tmoveq #2,d0',
    '   6:\tb081           \tcmpl d1,d0',
    '   8:\t650e           \tbcss 0x18',
    '   a:\t303b 1a06      \tmovew %pc@(0x12,d1:l:2),d0',
    '   e:\t4efb 0002      \tjmp %pc@(0x12,d0:w)',
    '  12:\t0014 001a      \torib #26,a4@',
    '  16:\t001e f201      \torib #1,a6@+',
    '  1a:\t4400           \tnegb d0',
    '  1c:\tf200 0438      \tfcmpx %fp1,%fp0',
    '  20:\tf240 0012      \tfsgt d0',
    '  24:\t4e75           \trts',
    '  26:\t4c45 4400      \tdivul d5,d0,d4',
    '  2a:\t4e75           \trts',
    '  2c:\t7001           \tmoveq #1,d0',
    '  2e:\t4e75           \trts',
    '  30:\t7002           \tmoveq #2,d0',
    '  32:\t4e75           \trts',
    '  34:\t102f 0007      \tmoveb sp@(7),d0',
    '  38:\t0c00 0003      \tcmpib #3,d0',
    '  3c:\t6216           \tbhis 0x54',
    '  3e:\t0280 0000 00ff \tandil #255,d0',
    '  44:\t303b 0a06      \tmovew %pc@(0x4c,d0:l:2),d0',
    '  48:\t4efb 0002      \tjmp %pc@(0x4c,d0:w)',
    '  4c:\t0010 0014      \torib #20,a0@',
    '  50:\t0018 001c      \torib #28,a0@+',
    '  54:\t4c00 1402      \tmulul d0,d2,d1',
    '  58:\t2001           \tmovel d1,d0',
    '  5a:\t4e75           \trts',
    '  5c:\t7000           \tmoveq #0,d0',
    '  5e:\t4e75           \trts',
    '  60:\t7001           \tmoveq #1,d0',
    '  62:\t4e75           \trts',
    '  64:\t7002           \tmoveq #2,d0',
    '  66:\t4e75           \trts',
    '  68:\t7003           \tmoveq #3,d0',
    '  6a:\t4e75           \trts',
)

# The bound-check forms of the v0.0.75-dev6 engine's 153 switches (objdump -d -r -m m68k:68040 of the 68060 engine),
# from the row before the compare to the jmp, and the table length each gives: N + 1, or None where the bound is
# not an immediate the rows show (held in a register, set before other rows, or a table read through a register).
BOUND_FORMS = (
    (74, ('22ea54:\t41ea ff81      \tlea a2@(-127),a0',              # gate 18131's table in aw_dialwin.o
          '22ea58:\t7049           \tmoveq #73,d0',
          '22ea5a:\tb088           \tcmpl a0,d0',
          '22ea5c:\t6500 07da      \tbcsw 0x22f238',
          '22ea60:\t303b 8a06      \tmovew %pc@(0x22ea68,a0:l:2),d0',
          '22ea64:\t4efb 0002      \tjmp %pc@(0x22ea68,d0:w)')),
    (12, ('2162f6:\t2800           \tmovel d0,d4',
          '2162f8:\t0c03 000b      \tcmpib #11,d3',
          '2162fc:\t6200 0178      \tbhiw 0x216476',
          '216300:\t0283 0000 00ff \tandil #255,d3',
          '216306:\t303b 3a06      \tmovew %pc@(0x21630e,d3:l:2),d0',
          '21630a:\t4efb 0002      \tjmp %pc@(0x21630e,d0:w)')),
    (39, ('1795a0:\t3003           \tmovew d3,d0',
          '1795a2:\t0640 ffd8      \taddiw #-40,d0',
          '1795a6:\t0c40 0026      \tcmpiw #38,d0',
          '1795aa:\t6200 00d8      \tbhiw 0x179684',
          '1795ae:\t0280 0000 ffff \tandil #65535,d0',
          '1795b4:\t303b 0a06      \tmovew %pc@(0x1795bc,d0:l:2),d0',
          '1795b8:\t4efb 0002      \tjmp %pc@(0x1795bc,d0:w)')),
    (491, ('1a7eb0:\t200b           \tmovel a3,d0',
           '1a7eb2:\t5d80           \tsubql #6,d0',
           '1a7eb4:\t0c80 0000 01ea \tcmpil #490,d0',
           '1a7eba:\t62cc           \tbhis 0x1a7e88',
           '1a7ebc:\t303b 0a06      \tmovew %pc@(0x1a7ec4,d0:l:2),d0',
           '1a7ec0:\t4efb 0002      \tjmp %pc@(0x1a7ec4,d0:w)')),
    (142, ('b5f5e:\td1ef 0054      \taddal sp@(84),a0',
           'b5f62:\tb0fc 008d      \tcmpaw #141,a0',
           'b5f66:\t6200 0478      \tbhiw 0xb63e0',
           'b5f6a:\t303b 8a06      \tmovew %pc@(0xb5f72,a0:l:2),d0',
           'b5f6e:\t4efb 0002      \tjmp %pc@(0xb5f72,d0:w)')),
    (8, ('2207a8:\t7007           \tmoveq #7,d0',
         '2207aa:\tb0ac 0008      \tcmpl a4@(8),d0',
         '2207ae:\t6500 0200      \tbcsw 0x2209b0',
         '2207b2:\t202c 0008      \tmovel a4@(8),d0',
         '2207b6:\t303b 0a06      \tmovew %pc@(0x2207be,d0:l:2),d0',
         '2207ba:\t4efb 0002      \tjmp %pc@(0x2207be,d0:w)')),
    (5, ('18446c:\t102a 0002      \tmoveb a2@(2),d0',
         '184470:\t49c0           \textbl d0',
         '184472:\t0c2a 0004 0001 \tcmpib #4,a2@(1)',
         '184478:\t6200 006c      \tbhiw 0x1844e6',
         '18447c:\t4284           \tclrl d4',
         '18447e:\t182a 0001      \tmoveb a2@(1),d4',
         '184482:\t327b 4a06      \tmoveaw %pc@(0x18448a,d4:l:2),a1',
         '184486:\t4efb 9002      \tjmp %pc@(0x18448a,a1:w)')),
    (6, ('2ee99e:\t41ee ffe5      \tlea a6@(-27),a0',
         '2ee9a2:\t7005           \tmoveq #5,d0',
         '2ee9a4:\tb088           \tcmpl a0,d0',
         '2ee9a6:\t6500 068a      \tbcsw 0x2ef032',
         '2ee9aa:\t6500 0652      \tbcsw 0x2eeffe',
         '2ee9ae:\t303b 8a06      \tmovew %pc@(0x2ee9b6,a0:l:2),d0',
         '2ee9b2:\t4efb 0002      \tjmp %pc@(0x2ee9b6,d0:w)')),
    (13, ('2002d2:\t4fef 000c      \tlea sp@(12),sp',
          '2002d6:\t0c00 000c      \tcmpib #12,d0',
          '2002da:\t6200 0612      \tbhiw 0x2008ee',
          '2002de:\t4281           \tclrl d1',
          '2002e0:\t1200           \tmoveb d0,d1',
          '2002e2:\t323b 1a06      \tmovew %pc@(0x2002ea,d1:l:2),d1',
          '2002e6:\t4efb 1002      \tjmp %pc@(0x2002ea,d1:w)')),
    (13, ('203ea:\t41f9 0000 065c \tlea 0x65c,a0',
          '203f0:\t700c           \tmoveq #12,d0',
          '203f2:\tb090           \tcmpl a0@,d0',
          '203f4:\t6500 ff6a      \tbcsw 0x20360',
          '203f8:\t2010           \tmovel a0@,d0',
          '203fa:\t303b 0a06      \tmovew %pc@(0x20402,d0:l:2),d0',
          '203fe:\t4efb 0002      \tjmp %pc@(0x20402,d0:w)')),
    (None, ('32f7ba:\tb882           \tcmpl d2,d4',
            '32f7bc:\t6700 009e      \tbeqw 0x32f85c',
            '32f7c0:\tb682           \tcmpl d2,d3',
            '32f7c2:\t6586           \tbcss 0x32f74a',
            '32f7c4:\t303b 2a06      \tmovew %pc@(0x32f7cc,d2:l:2),d0',
            '32f7c8:\t4efb 0002      \tjmp %pc@(0x32f7cc,d0:w)')),
    (None, ('11f8c0:\t7011           \tmoveq #17,d0',
            '11f8c2:\tb088           \tcmpl a0,d0',
            '11f8c4:\t6568           \tbcss 0x11f92e',
            '11f8c6:\t307c ff9e      \tmoveaw #-98,a0',
            '11f8ca:\td1ef 0008      \taddal sp@(8),a0',
            '11f8ce:\tb088           \tcmpl a0,d0',
            '11f8d0:\t6544           \tbcss 0x11f916',
            '11f8d2:\t303b 8a06      \tmovew %pc@(0x11f8da,a0:l:2),d0',
            '11f8d6:\t4efb 0002      \tjmp %pc@(0x11f8da,d0:w)')),
    (None, ('73eee:\t5282           \taddql #1,d2',
            '73ef0:\tb082           \tcmpl d2,d0',
            '73ef2:\t6700 1548      \tbeqw 0x7543c',
            '73ef6:\tb682           \tcmpl d2,d3',
            '73ef8:\t65e0           \tbcss 0x73eda',
            '73efa:\t3233 2a00      \tmovew a3@(0,d2:l:2),d1',
            '73efe:\t4efb 1002      \tjmp %pc@(0x73f02,d1:w)')),
    (None, ('15ae06:\t1004           \tmoveb d4,d0',
            '15ae08:\t0600 00bf      \taddib #-65,d0',
            '15ae0c:\tbc00           \tcmpb d0,d6',
            '15ae0e:\t65ce           \tbcss 0x15adde',
            '15ae10:\t0280 0000 00ff \tandil #255,d0',
            '15ae16:\t303b 0a06      \tmovew %pc@(0x15ae1e,d0:l:2),d0',
            '15ae1a:\t4efb 0002      \tjmp %pc@(0x15ae1e,d0:w)')),
)

# host_call's switch (MW-CONSOLE-COMMANDS-62, v0.0.63) in a function that holds its cases, as host_call held them:
# 0xf210 reaches 0xdf0 bytes back from the table, 0x159e that far on.
HOST_CALL_MAP = ''' .text          0x00000000     0x3000 obj/host_cmd.o
                0x00000000                Host_Commands
'''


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
        # at that case still fails. The table sits 0x1000 into a function that holds its cases (HOST_CALL_MAP):
        # a word pointing outside its function is the code after a table, never a case (FPU-CHECK-TABLE-OVERREAD-75).
        table = dis(
            ' 1040:\t4efb 0002      \tjmp %pc@(0x1044,d0:w)',
            ' 1044:\tf210           \t.short 0xf210',
            ' 1046:\tf210 159e      \tfgetexpx %fp5,%fp3',
            ' 104a:\t000c           \torib #12,d0',
            ' 104c:\t0010           \t.short 0x0010',
            ' 1050:\tf203 0003      \tfintrzx %fp0,%fp0')
        result = check.check(table, HOST_CALL_MAP, {'allowed': []})
        self.assertEqual(result['unimplemented_instructions'], 1, result)   # only the case code at 0x1050
        self.assertEqual(result['engine_failures'][0]['instructions'], ['1050 fintrzx %fp0,%fp0'])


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


def listed(*lines):
    """check_fpu_unimplemented.decoder() with objdump's listing given: what the SDK's objdump prints for these pieces."""
    return lambda chunks: check.read_starts(dis(*lines), chunks)


class TextInCodeTests(unittest.TestCase):
    """Data in .text (FPU-CHECK-STRING-AS-DIV64-73): text that no code reaches is never an instruction; a trap
    that code reaches, or whose bytes are not text, still counts (the module docstring)."""

    def run_check(self, disassembly, map_text, cpu='68060', decode=None):
        return check.check(disassembly, map_text, {'allowed': []}, cpu, decode)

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
        result = self.run_check(TRAPS_DIS, TRAPS_MAP, decode=listed('       0:\tf240 0012      \tfsgt d0', '       4:\t4e75           \trts'))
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
            'after_odd_text': ['b2 fsgt d0'],                       # its start is inside a decoded row
        })
        self.assertEqual(result['trap_kinds'], {'div64': 3, 'fmovem-dynamic': 2, 'fpu': 1, 'fscc': 3, 'mul64': 1})
        # Only the text between a function's parts and after an rts, which no code reaches, is dropped.
        self.assertEqual([(d['function'], d['site'], d['text']) for d in result['text_sites_dropped']], [
            ('branch_over_text', '54 divul d5,d0,d4', 'FAILED\\0'),
            ('text_after_rts', '72 divul d5,d0,d4', 'FAILED\\0')])
        self.assertNotIn('text_after_rts', failures)

    def test_a_trap_at_a_start_decoded_across_is_found(self):
        # odd_text's "FAILED", its NUL and the pad byte: objdump decodes "0000 f240" across after_odd_text's start at 0xb2,
        # so the fsgt there is read out of step (FPU-CHECK-MISALIGNED-DECODE-73). It is decoded again from its own bytes.
        result = self.run_check(TRAPS_DIS, TRAPS_MAP, decode=listed('       0:\tf240 0012      \tfsgt d0', '       4:\t4e75           \trts'))
        self.assertEqual((result['function_starts_decoded_across'], result['starts_unresolved']), (1, []))
        self.assertEqual({r['function']: r['instructions'] for r in result['engine_failures']}['after_odd_text'], ['b2 fsgt d0'])
        self.assertNotIn('odd_text', [d['function'] for d in result['text_sites_dropped']])
        # without an objdump to ask nothing is dropped as text, for what that start leads to is not known
        blind = self.run_check(TRAPS_DIS, TRAPS_MAP)
        self.assertEqual((blind['starts_unresolved'], blind['text_sites_dropped'], blind['passed']), (['b2'], [], False))

    def test_a_row_decoded_across_a_start_leads_nowhere(self):
        # "o" and its NUL before a function that begins with 487a (pea): objdump reads 6f00 487a as a branch to 0x487e,
        # where another object keeps "FAILED" (FPU-CHECK-SPLIT-ROW-FOLLOWED-78).
        maps = (' .text          0x00000000     0x487a a.o\n                0x00000000                first\n'
                '                0x00000004                second\n'
                ' .text          0x0000487a       0x10 b.o\n                0x0000487a                third\n')
        rows = dis('    0:\t4e75           \trts', '    2:\t6f00 487a      \tblew 0x487e', '    6:\tfff8           \t.short 0xfff8',
                   '    8:\t4e75           \trts', ' 487a:\t7001           \tmoveq #1,d0', ' 487c:\t4e75           \trts',
                   ' 487e:\t0046 4149      \toriw #16713,d6', ' 4882:\t4c45 4400      \tdivul d5,d0,d4')
        pea = listed('       0:\t487a fff8      \tpea %pc@(0xfffffffa)', '       4:\t4e75           \trts')

        def outcome(text):
            result = self.run_check(text, maps, decode=pea)
            return ({r['function']: r['instructions'] for r in result['engine_failures']},
                    [d['site'] for d in result['text_sites_dropped']], result['starts_unresolved'])

        self.assertEqual(outcome(rows), ({}, ['4882 divul d5,d0,d4'], []))
        # first runs on into that row: then it is a branch, and what it leads to is code
        ran_on = rows.replace('    0:\t4e75           \trts', '    0:\t4e71           \tnop')
        self.assertNotEqual(ran_on, rows)
        self.assertEqual(outcome(ran_on), ({'third': ['4882 divul d5,d0,d4']}, [], []))

    def test_what_stands_at_a_start_decoded_across_is_followed(self):
        # The review's counterexample: second begins with a call, bsrw 0x6104, whose first word objdump took into the row
        # before it (6f00 6100 60fe); the divide it leads to has the bytes of "LED" and a NUL.
        maps = (' .text          0x00000000     0x610a a.o\n                0x00000000                first\n'
                '                0x00000004                second\n')
        rows = dis('       0:\t4e75           \trts', '       2:\t6f00 6100      \tblew 0x6104', '       6:\t60fe           \tbras 0x6',
                   '       8:\t4e75           \trts', '       a:\t4e71           \tnop', '    6102:\t4e71           \tnop',
                   '    6104:\t4c45 4400      \tdivul d5,d0,d4', '    6108:\t4e75           \trts')
        call = listed('       0:\t6100 60fe      \tbsrw 0x6100', '       4:\t4e75           \trts', '       6:\t4e71           \tnop')
        for decode, unresolved in ((call, []), (None, ['4'])):
            result = self.run_check(rows, maps, decode=decode)
            self.assertEqual([r['instructions'] for r in result['engine_failures']], [['6104 divul d5,d0,d4']])
            self.assertEqual((result['text_sites_dropped'], result['starts_unresolved']), ([], unresolved))

    def test_two_starts_in_one_piece_and_a_table_at_a_start(self):
        maps = (' .text          0x00000000       0x20 a.o\n                0x00000000                first\n'
                '                0x00000004                second\n                0x0000000a                third\n'
                ' .text          0x00000020       0x10 b.o\n                0x00000020                fourth\n')
        rows = dis('    0:\t4e75           \trts', '    2:\t2f3c 4e71 4e71 \tmovel #1316048497,sp@-', '    8:\t2f3c 4e71 4e75 \tmovel #1316048501,sp@-',
                   '    e:\t4e75           \trts', '   20:\t4e75           \trts', '   22:\t4641           \tnotw d1',
                   '   24:\t494c           \t.short 0x494c', '   26:\t4c45 4400      \tdivul d5,d0,d4')
        both = listed('       0:\t4e71           \tnop', '       2:\t4e71           \tnop', '       4:\t2f3c 4e71 4e75 \tmovel #1316048501,sp@-',
                      '      80:\t4e71           \tnop', '      82:\t4e75           \trts')
        result = self.run_check(rows, maps, decode=both)
        self.assertEqual((result['passed'], result['starts_unresolved'], [d['site'] for d in result['text_sites_dropped']]),
                         (True, [], ['26 divul d5,d0,d4']))
        # two starts in one row: the first one's piece reads the second too, which is not asked for again
        near = maps.replace('0x0000000a                third', '0x00000006                third')
        self.assertNotEqual(near, maps)
        row = rows.replace('    8:\t2f3c 4e71 4e75 \tmovel #1316048501,sp@-', '    8:\t4e75           \trts')
        self.assertNotEqual(row, rows)
        one = listed('       0:\t4e71           \tnop', '       2:\t4e71           \tnop', '       4:\t4e75           \trts')
        self.assertEqual(self.run_check(row, near, decode=one)['starts_unresolved'], [])
        # a table jump there: its table was read as instructions, so nothing is known of its cases
        table = listed('       0:\t4efb 0002      \tjmp %pc@(0x4,d0:w)', '      80:\t4e71           \tnop', '      82:\t4e75           \trts')
        result = self.run_check(rows, maps, decode=table)
        self.assertEqual((result['passed'], result['starts_unresolved'], result['text_sites_dropped']), (False, ['4'], []))

    def test_the_pieces_listing_is_read_back_in_the_engines_addresses(self):
        text = dis('', 'starts.bin:     file format binary', '', '00000000 <.data>:', '       0:\t6100 60fe      \tbsrw 0x6100',
                   '       4:\t51c8 fffa      \tdbf d0,0x0', '       8:\t23fc 0000 0001 \tmovel #1,0x12345678', '       e:\t1234 5678 ',
                   '      12:\t4eb9 0000 6100 \tjsr 0x6100', '      80:\t4eba 0010      \tjsr %pc@(0x92)', '      84:\t203c 0000 0001 \tmovel #1,d0')
        chunks = [(0x1004, bytes(24)), (0x2000, bytes(8))]
        self.assertEqual(check.read_starts(text, chunks), {
            0x1004: [[0x1004, 4, 'bsrw', '0x7104', '6100 60fe'], [0x1008, 4, 'dbf', 'd0,0x1004', '51c8 fffa'],
                     [0x100c, 10, 'movel', '#1,0x12345678', '23fc 0000 0001 1234 5678'],
                     [0x1016, 6, 'jsr', '0x6100', '4eb9 0000 6100']],       # an absolute address stays
            0x2000: [[0x2000, 4, 'jsr', '%pc@(0x2012)', '4eba 0010']]})     # the next one's bytes run past the piece

    def test_an_odd_target_is_no_entry(self):
        rows = dis('    0:\t6601           \tbnes 0x3', '    2:\t4e71           \tnop', '    4:\t4e75           \trts')
        maps = ' .text          0x00000000       0x10 a.o\n                0x00000000                first\n'
        self.assertEqual(self.run_check(rows, maps)['starts_unresolved'], [])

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


class JumpTableEndTests(unittest.TestCase):
    """A switch's jump table is read to its real end (FPU-CHECK-TABLE-OVERREAD-75): the N + 1 words of its own bound
    check, never a word that cannot be a case. The code after a table is code: its words are never cases, and its
    instructions and calls count."""

    def run_check(self, disassembly, map_text, cpu='68060', decode=None):
        return check.check(disassembly, map_text, {'allowed': []}, cpu, decode)

    def tables(self, disassembly, map_text):
        tables = {}
        check.analyse(disassembly, check.read_map(map_text), '68060', tables=tables)
        return tables

    # The review's switches (FPU-CHECK-SPLIT-ROW-FOLLOWED-78), from their raw bytes by the SDK's objdump: three words of a
    # table and its three cases. DIVIDE is the 64-bit divide of one case, NOP what stands there in the control.
    DIVIDE, NOP = ('4c45', '4400'), ('4e71', '4e71')
    PIECE = {DIVIDE: ('       0:\t4c45 4400      \tdivul d5,d0,d4',), NOP: ('       0:\t4e71           \tnop', '       2:\t4e71           \tnop')}

    def outcome(self, lines, size, piece):
        maps = ' .text          0x00000000       0x%x a.o\n                0x00000000                first\n' % size
        result = self.run_check(dis(*lines), maps, decode=piece and listed(*piece, '       4:\t4e75           \trts'))
        return (result['passed'], [r['instructions'] for r in result['engine_failures']], result['text_sites_dropped'],
                result['cases_unread'], self.tables(dis(*lines), maps)[0x1c if size == 0x24 else 0x10]['cases'])

    def test_a_case_in_the_line_of_the_tables_last_word_is_read(self):
        # "0c80 0000 0002 6214 303b 0a06 4efb 0002 000a 000c 0006 4c45 4400 4e75 4e75": objdump reads the last word of the
        # table, 0006, and the divide's first as one orib. The case at 0x16 begins inside that line.
        for words, passed, traps in ((self.DIVIDE, False, [['16 divul d5,d0,d4']]), (self.NOP, True, [])):
            lines = ['   0:\t0c80 0000 0002 \tcmpil #2,d0', '   6:\t6214           \tbhis 0x1c',
                     '   8:\t303b 0a06      \tmovew %pc@(0x10,d0:l:2),d0', '   c:\t4efb 0002      \tjmp %pc@(0x10,d0:w)',
                     '  10:\t000a           \t.short 0x000a', '  12:\t000c           \t.short 0x000c',
                     '  14:\t0006 %s      \torib #%d,d6' % (words[0], int(words[0][2:], 16)),
                     '  18:\t%s           \t%s' % (words[1], 'negb d0' if words[1] == '4400' else 'nop'),
                     '  1a:\t4e75           \trts', '  1c:\t4e75           \trts']
            self.assertEqual(self.outcome(lines, 0x1e, self.PIECE[words]), (passed, traps, [], [], [0x1a, 0x1c, 0x16]))
            # with no objdump to ask the case is not read, and that is no pass
            self.assertEqual(self.outcome(lines, 0x1e, None)[::3], (False, ['16']))

    def test_a_case_in_the_rest_of_a_long_line_is_read(self):
        # The table's three words end one line of objdump's, an oril, whose last word stands in the line after it ("the
        # rest of a long instruction"): the first word of the case at 0x16.
        for words, passed, traps in ((self.DIVIDE, False, [['16 divul d5,d0,d4']]), (self.NOP, True, [])):
            lines = ['   0:\t0c80 0000 0002 \tcmpil #2,d0', '   6:\t62b0           \tbhis 0xffffffb8',
                     '   8:\t303b 0a06      \tmovew %pc@(0x10,d0:l:2),d0', '   c:\t4efb 0002      \tjmp %pc@(0x10,d0:w)',
                     '  10:\t00a8 0006 00aa \toril #393386,a0@(%d)' % int(words[0], 16), '  16:\t%s ' % words[0],
                     '  18:\t%s           \t%s' % (words[1], 'negb d0' if words[1] == '4400' else 'nop')]
            lines += ['  %x:\t4e75           \trts' % a for a in range(0x1a, 0xbc, 2)]
            self.assertEqual(self.outcome(lines, 0xbc, self.PIECE[words]), (passed, traps, [], [], [0xb8, 0x16, 0xba]))
            self.assertEqual(self.outcome(lines, 0xbc, None)[::3], (False, ['16']))

    def test_a_case_before_its_table_is_walked(self):
        # "600a 4e75 4c45 4400 4e75 4e75 0c80 0000 0002 62f6 303b 0a06 4efb 0002 ffe8 ffe6 ffee 4e75": all three cases stand
        # before the table. The divide has the bytes of "LE" and "D" with a NUL, after an rts: text, if no case led to it.
        for words, passed, traps in ((self.DIVIDE, False, [['4 divul d5,d0,d4']]), (self.NOP, True, [])):
            there = ['   4:\t4c45 4400      \tdivul d5,d0,d4'] if words == self.DIVIDE else [
                '   4:\t4e71           \tnop', '   6:\t4e71           \tnop']
            lines = ['   0:\t600a           \tbras 0xc', '   2:\t4e75           \trts', *there, '   8:\t4e75           \trts',
                     '   a:\t4e75           \trts', '   c:\t0c80 0000 0002 \tcmpil #2,d0', '  12:\t62f6           \tbhis 0xa',
                     '  14:\t303b 0a06      \tmovew %pc@(0x1c,d0:l:2),d0', '  18:\t4efb 0002      \tjmp %pc@(0x1c,d0:w)',
                     '  1c:\tffe8           \t.short 0xffe8', '  1e:\tffe6           \t.short 0xffe6',
                     '  20:\tffee           \t.short 0xffee', '  22:\t4e75           \trts']
            for piece in (self.PIECE[words], None):          # every case begins a line: nothing to ask for
                self.assertEqual(self.outcome(lines, 0x24, piece), (passed, traps, [], [], [4, 2, 0xa]))

    def test_what_no_case_leads_to_after_a_table_counts_and_a_case_past_the_end_fails(self):
        # An fsgt right after the table, in the line of its last word, that no case and no path leads to: it is no text, so
        # it counts. The third case, 0x24, is past the last row: not read, so the check fails without a trap too.
        def lines(first, second, mnemonic, operands):
            return ['   0:\t0c80 0000 0002 \tcmpil #2,d0', '   6:\t6218           \tbhis 0x20',
                    '   8:\t303b 0a06      \tmovew %pc@(0x10,d0:l:2),d0', '   c:\t4efb 0002      \tjmp %pc@(0x10,d0:w)',
                    '  10:\t0010 0012      \torib #18,a0@', '  14:\t0014 %s      \torib #%d,a4@' % (first, int(first[2:], 16)),
                    '  18:\t%s           \t%s %s' % (second, mnemonic, operands)] + [
                        '  %x:\t4e75           \trts' % a for a in range(0x1a, 0x24, 2)]
        fscc = ('       0:\tf240 0012      \tfsgt d0',)
        cases = [0x20, 0x22, 0x24]
        self.assertEqual(self.outcome(lines('f240', '0012', '.short', '0x0012'), 0x26, fscc), (False, [['16 fsgt d0']], [], ['24'], cases))
        self.assertEqual(self.outcome(lines('4e71', '4e71', 'nop', ''), 0x26, self.PIECE[self.NOP]), (False, [], [], ['24'], cases))
        full = lines('4e71', '4e71', 'nop', '') + ['  24:\t4e75           \trts']
        self.assertEqual(self.outcome(full, 0x26, self.PIECE[self.NOP]), (True, [], [], [], cases))

    def test_code_after_a_table_never_points_a_case_into_text(self):
        # The parent read the code after both tables as table words: "pea 0x52.w" / "pea 0x22.w" gave the false case
        # 0x64, and the walk from there counted "LED" and its NUL as a 64-bit DIVU.L in AW_KeysResult. Each default path
        # begins in the line of its table's last word: 0x18 and 0x48 are read again from their own first byte.
        defaults = listed('       0:\t4878 0052      \tpea 0x52', '       4:\t588f           \taddql #4,sp',
                          '       6:\t70ff           \tmoveq #-1,d0', '       8:\t4e75           \trts',
                          '      80:\t4878 0022      \tpea 0x22', '      84:\t588f           \taddql #4,sp',
                          '      86:\t70ff           \tmoveq #-1,d0', '      88:\t4e75           \trts')
        blind = self.run_check(TABLE_THEN_TEXT_DIS, TABLE_THEN_TEXT_MAP)     # no objdump: nothing is dropped as text
        self.assertEqual((blind['passed'], blind['starts_unresolved'], blind['text_sites_dropped']), (False, ['18', '48'], []))
        result = self.run_check(TABLE_THEN_TEXT_DIS, TABLE_THEN_TEXT_MAP, decode=defaults)
        self.assertEqual(result['starts_unresolved'], [])
        self.assertTrue(result['passed'], result['engine_failures'])
        self.assertEqual(result['trap_kinds'], {})
        self.assertEqual(result['text_sites_dropped'], [dict(
            function='AW_KeysResult', site='6c divul d5,d0,d4', kind='div64', text='FAILED\\0')])
        tables = self.tables(TABLE_THEN_TEXT_DIS, TABLE_THEN_TEXT_MAP)
        # AW_DialSwitch: its bound check gives 3 words, so the table ends where its default path begins (0x18).
        self.assertEqual(tables[0x12], dict(end=0x18, cases=[0x22, 0x26, 0x2a], bound=3, outside=None))
        # AW_DialSwitchReg: no bound to read; 0x4878 (the pea) points outside the function and ends the table.
        self.assertEqual(tables[0x42], dict(end=0x48, cases=[0x52, 0x56, 0x5a], bound=None, outside=0x48))
        self.assertEqual(result['jump_tables'], dict(read=2, bounded=1, ended_at_a_non_case_word=1))
        # The same text reached by code still fails (the rule is about the false case, not about the text).
        reached = TABLE_THEN_TEXT_DIS.replace('  62:\t4e75           \trts', '  62:\t4e71           \tnop')
        self.assertNotEqual(reached, TABLE_THEN_TEXT_DIS)
        self.assertEqual([r['instructions'] for r in self.run_check(reached, TABLE_THEN_TEXT_MAP, decode=defaults)['engine_failures']],
                         [['6c divul d5,d0,d4']])

    def test_a_tables_cases_are_found_and_walked_and_the_code_after_it_counts(self):
        # The parent took AW_Pick's default path (0x18-0x23) and the MULU.L after AW_PickByte's table for table words,
        # so it saw neither the FScc at 0x20 nor the 64-bit multiply at 0x54.
        result = self.run_check(BOUNDED_TABLES_DIS, BOUNDED_TABLES_MAP)
        self.assertEqual({r['function']: r['instructions'] for r in result['engine_failures']}, {
            'AW_Pick': ['20 fsgt d0', '26 divul d5,d0,d4'],     # the default path, and case 0 (only the table reaches it)
            'AW_PickByte': ['54 mulul d0,d2,d1']})              # right after the table
        self.assertEqual(result['trap_kinds'], {'div64': 1, 'fscc': 1, 'mul64': 1})
        self.assertEqual(result['text_sites_dropped'], [])     # case 0's "LED" and NUL are walked: code, not text
        tables = self.tables(BOUNDED_TABLES_DIS, BOUNDED_TABLES_MAP)
        self.assertEqual(tables[0x12], dict(end=0x18, cases=[0x26, 0x2c, 0x30], bound=3, outside=None))

    def test_a_bound_check_gives_exactly_n_plus_one_words(self):
        # cmpib #3,d0; bhis; andil #255,d0: 4 words. The words after them point forward inside the function, so only
        # the bound ends the table; the instruction right after it is read as one.
        result = self.run_check(BOUNDED_TABLES_DIS, BOUNDED_TABLES_MAP)
        self.assertIn(['54 mulul d0,d2,d1'], [r['instructions'] for r in result['engine_failures']])
        tables = self.tables(BOUNDED_TABLES_DIS, BOUNDED_TABLES_MAP)
        self.assertEqual(tables[0x4c], dict(end=0x4c + 2 * 4, cases=[0x5c, 0x60, 0x64, 0x68], bound=4, outside=None))
        # Every bound-check form of the v0.0.75-dev6 engine, read from its own rows.
        for expected, lines in BOUND_FORMS:
            rows = []
            for line in lines:
                words = check.WORDS.match(line)
                mnemonic, operands = (line[words.end():].split(None, 1) + [''])[:2]
                hexwords = words.group(2)
                rows.append([int(words.group(1), 16), (len(hexwords) - hexwords.count(' ')) // 2, mnemonic, operands,
                             hexwords])
            self.assertEqual(check.table_length(rows), expected, lines[-1])
            if expected:
                # rows that do not follow one another are no bound check
                gap = [list(row) for row in rows]
                gap[-2][0] -= 2
                self.assertIsNone(check.table_length(gap), lines[-1])

    def test_a_word_that_cannot_be_a_case_ends_an_unbounded_table(self):
        # Without a bound to read: a word pointing outside the function, at an odd address, or into the table
        # itself ends the table; the words before it are the table, as before.
        map_text = ''' .text          0x00000000       0x80 obj/aw_t.o
                0x00000000                AW_T
 .text          0x00000080       0x10 obj/aw_u.o
                0x00000080                AW_U
'''
        # Two words, then the default path: an FScc whose first word (0xf240) points 0xdc0 bytes before the table.
        default_path = dis('   0:\t4e71           \tnop', '   2:\t4e71           \tnop', '   4:\t4e71           \tnop',
                           '   6:\t4efb 0002      \tjmp %pc@(0xa,d0:w)',
                           '   a:\t0008           \t.short 0x0008', '   c:\t000a           \t.short 0x000a',
                           '   e:\tf240 0012      \tfsgt d0',
                           '  12:\t4e75           \trts', '  14:\t4e75           \trts', '  80:\t4e75           \trts')
        self.assertEqual([r['instructions'] for r in self.run_check(default_path, map_text)['engine_failures']],
                         [['e fsgt d0']])

        def read(*words):
            lines = ['   0:\t4e71           \tnop', '   2:\t4e71           \tnop', '   4:\t4e71           \tnop',
                     '   6:\t4efb 0002      \tjmp %pc@(0xa,d0:w)']
            lines += ['  %x:\t%s           \t.short 0x%s' % (0xa + 2 * k, w, w) for k, w in enumerate(words)]
            lines += ['  %x:\t4e75           \trts' % (0xa + 2 * k) for k in range(len(words), 59)]
            lines += ['  80:\t4e75           \trts']
            table = self.tables(dis(*lines), map_text)[0xa]
            return table['end'], table['cases'], table['outside']
        self.assertEqual(read('0006', '0008', '000a'), (0x10, [0x10, 0x12, 0x14], None))  # up to the first case
        self.assertEqual(read('0006', '0080', '000a'), (0xc, [0x10], 0xc))        # 0x8a: in AW_U, not in AW_T
        self.assertEqual(read('0006', 'fff0', '000a'), (0xc, [0x10], 0xc))        # -0x6: before AW_T
        self.assertEqual(read('0006', '0009', '000a'), (0xc, [0x10], 0xc))        # odd: no instruction starts there
        self.assertEqual(read('0006', '0002', '000a'), (0xc, [0x10], 0xc))        # 0xc: the word itself
        self.assertEqual(read('0006', '0000', '000a'), (0xc, [0x10], 0xc))        # 0xa: the table's start
        self.assertEqual(read('0006', 'fffc', '000a'), (0x10, [0x10, 0x6, 0x14], None))  # 0x6: the jmp, inside AW_T: a case too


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
