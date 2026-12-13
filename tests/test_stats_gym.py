# SPDX-License-Identifier: GPL-3.0-only
"""The stats gym (STATS-GYM-73, DBG-GYM-KITS-73; docs/STATS_GYM.md).

The engine side read as source: the gym is entered and left as the same character, its hooks cost one pointer test
each while it is off, its driver goes through the game's own paths (the strike key's pick and probe, the use key's
open) and never works out a result itself, its log writes no float through the C library, its New Game reset is
registered, and the room the image step builds matches the engine's numbers. The reference model
(tools/gym_reference.py) passes a log made by the rules and fails each deliberately broken one: a result against its
roll, a missing or extra skill use, a wrong progress gain, a wrong chance, a biased roll stream, a state that changed on
the way back, a cut log; no log and missing game values are UNVERIFIED, never a pass. The room compiles where the BSP
tools are (ERICW_BIN). The formula check (FormulaCheck) holds the engine's skill-gain and level-progress functions to
the actions a point and a level take by the original's rules, and fails each of four deliberately wrong rules. The kits
(Kits) run the kits' rules on the kits file and made-up rows and on the masters' armour against the reference's sets,
and tell three deliberately wrong rules apart; the engine gives gym copies only, worn by the game's own equip rule with
its sounds. The kits file (KitsFile, config/gym-kits.txt) is read from the disk when a kit command runs and freed when it
ends, nothing of it resident: the engine's reader and tools/gym_kits.py read the shipped file the same way and refuse the
same made-up files at the same line, and the builder refuses a file they refuse."""
import math
import os
import random
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import gym_kits  # noqa: E402
import gym_reference as ref  # noqa: E402

SRC = ROOT / 'engine/aga/src'
TOOLS = Path(os.environ['ERICW_BIN']) if os.environ.get('ERICW_BIN') else None


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


VALUES = {'gmst': {'fPickLockMult': -1.0, 'fTrapCostMult': 0.0, 'fFatigueBase': 1.25, 'fFatigueMult': 0.5,
                   'fMajorSkillBonus': 0.75, 'fMinorSkillBonus': 1.0, 'fMiscSkillBonus': 1.25,
                   'fSpecialSkillBonus': 0.8},
          'skills': {'18': {'specialization': 2, 'use': [2.0, 1.0, 0.0, 0.0]}}}
CLASS_SKILLS = [8, 18, 22, 21, 23, 24, 20, 19, 17, 4]   # Security (18) at an odd place: a major skill


def make_log(tries=400, seed=7, level=10, bias=0, mode='gym', fatigue=(300.0, 300.0), arrive_health=None):
    """A gym log as the engine writes it, its numbers made by the rules (the reference's, written out again here)."""
    rng = random.Random(seed)
    lines = ['# AWGYM1,stats gym log', '# engine,v0.0.73-test', '# image,test', '# tag,unit', '# seed,7,dbg gym seed',
             '# setting,fPickLockMult,-1.000000', '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS))]
    seq = [0]

    def row(kind, *fields):
        seq[0] += 1
        lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), mode] + [str(f) for f in fields]))

    def state(tag, checksum, security, progress, health=100.0):
        row('state', tag, 1, 0, checksum, '40 40 40 40 40 40 40 40', ' '.join(['5'] * 18 + [str(security)] + ['5'] * 8),
            '%.6f' % progress, '%.1f' % health, '50.0', '300.0')
    skill, progress, uses_left = 15, 0.0, 25
    state('enter', '0000aaaa', skill, progress, 93.0 if arrive_health is not None else 100.0)
    if arrive_health is not None:
        state('arrive', '0000aaaa', skill, progress, arrive_health)
    term = 1.25 - 0.5 * (1 - fatigue[0] / fatigue[1])
    for _ in range(tries):
        chance = (0.2 * 40 + 0.1 * 40 + skill) * 1.0 * term - level
        roll = min(99, max(0, rng.randrange(100) - bias))
        result = 'impossible' if chance <= 0 else 'success' if roll <= chance else 'fail'
        row('try', 'pick', 'aw_gym_pick_apprentice_01', '1.0000', uses_left, 25, 16776960, level, '', 0,
            '40.000', '40.000', '%.3f' % skill, '%.6f' % term, '%.3f' % fatigue[0], '%.3f' % fatigue[1],
            '%.5f' % chance, roll, result)
        uses_left = uses_left - 1 if uses_left > 1 else 25
        if result == 'success':
            if skill >= 100:
                row('skilluse', 18, 1, '1.000', skill, '%.6f' % progress, skill, '%.6f' % progress, -1, 1)
                continue
            need = (skill + 1) * 0.75 * 0.8                                  # major, and Stealth is the class's own
            before, after = progress, progress + 1.0 / need
            raised = after >= 1
            skill, progress = (skill + 1, 0.0) if raised else (skill, after)
            row('skilluse', 18, 1, '1.000', skill - raised, '%.6f' % before, skill, '%.6f' % progress, int(raised), 1)
    state('leave', '0000bbbb', skill, progress)
    row('event', 'leave', 'back to seyda_neen, with a comma')
    state('back', '0000bbbb', skill, progress)
    state('reload', '0000bbbb', skill, progress)
    lines.append('# end,0000bbbb,%d' % (len(lines) + 1))
    return '\n'.join(lines) + '\n'


class Reference(unittest.TestCase):
    def judge(self, text):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-001.csv'
            path.write_text(text, encoding='utf-8', newline='\n')
            return ref.judge(path, VALUES)

    def test_a_log_made_by_the_rules_passes(self):
        report = self.judge(make_log())
        self.assertEqual(report['verdict'], 'pass', report)
        self.assertEqual(report['mechanical']['faults'], 0)
        self.assertGreater(report['mechanical']['successes'], 20)
        self.assertEqual(report['mechanical']['successes'], report['mechanical']['skilluses'])
        self.assertEqual([c['check'] for c in report['persistence']['checks']], ['leave = back', 'back = reload'])
        self.assertEqual(report['gym_world']['verdict'], 'unverified')        # no try at a real lock in this log

    def test_a_result_against_its_roll_fails(self):
        text = make_log()
        bad = re.sub(r'^(try,.*,)(\d+),fail$', lambda m: m.group(1) + m.group(2) + ',success', text, count=1, flags=re.M)
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_missing_skill_use_fails(self):
        text = make_log()
        bad = re.sub(r'^skilluse,.*\n', '', text, count=1, flags=re.M)
        report = self.judge(bad)
        self.assertEqual(report['mechanical']['verdict'], 'fail')
        self.assertTrue(any('without its skill use' in f for f in report['mechanical']['first_faults']))

    def test_a_wrong_progress_gain_fails(self):
        text = make_log()

        def tenth(m):
            return '%s%.6f%s' % (m.group(1), float(m.group(2)) * 1.1 + 0.001, m.group(3))
        bad = re.sub(r'^(skilluse,(?:[^,]*,){9})([0-9.]+)(,0,1)$', tenth, text, count=1, flags=re.M)
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_wrong_chance_fails(self):
        text = make_log(level=10)
        bad = text.replace(',10,,0,40.000', ',30,,0,40.000', 1)                # the lock level logged is not the one used
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_tool_that_spends_no_use_fails(self):
        bad = make_log().replace(',aw_gym_pick_apprentice_01,1.0000,24,', ',aw_gym_pick_apprentice_01,1.0000,25,', 1)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_biased_roll_stream_fails_the_statistics_only(self):
        report = self.judge(make_log(tries=1500, bias=12))
        self.assertEqual(report['mechanical']['verdict'], 'pass')
        self.assertEqual(report['statistical']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')

    def test_a_changed_state_on_the_way_back_fails(self):
        text = make_log()
        lines = text.split('\n')
        at = next(i for i, line in enumerate(lines) if line.startswith('state,') and ',back,' in line)
        lines[at] = lines[at].replace('0000bbbb', '0000cccc')
        report = self.judge('\n'.join(lines))
        self.assertEqual(report['persistence']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')

    def test_the_arrival_keeps_the_entry_health(self):
        # entered at 93 of 100: an arrival at 93 passes, an arrival at the maximum (the sheet's value) fails
        report = self.judge(make_log(arrive_health=93.0))
        self.assertEqual(report['persistence']['verdict'], 'pass', report['persistence'])
        self.assertIn('enter = arrive', [c['check'] for c in report['persistence']['checks']])
        report = self.judge(make_log(arrive_health=100.0))
        self.assertEqual(report['persistence']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')
        check = next(c for c in report['persistence']['checks'] if c['check'] == 'enter = arrive')
        self.assertEqual(check['differ'], ['health'])

    def test_a_cut_log_fails_and_no_log_is_unverified(self):
        text = make_log()
        cut = text[:text.index('# end,')]
        self.assertEqual(self.judge(cut)['integrity']['verdict'], 'fail')
        self.assertEqual(ref.judge(Path('/nonexistent/gym-404.csv'), VALUES)['verdict'], 'unverified')
        self.assertEqual(self.judge('not a log\n')['verdict'], 'unverified')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-001.csv'
            path.write_text(text, encoding='utf-8')
            self.assertEqual(ref.judge(path, {'gmst': {}, 'skills': {}})['verdict'], 'unverified')

    def test_tired_tries_use_the_fatigue_term(self):
        self.assertEqual(self.judge(make_log(fatigue=(75.0, 300.0)))['verdict'], 'pass')
        self.assertAlmostEqual(ref.fatigue_term(VALUES['gmst'], 0.4, 0.5), 1.25)   # a maximum under 1 counts as full

    def test_the_plan_sizes_a_run(self):
        self.assertEqual(ref.plan(None, 0.05), math.ceil(3.29 ** 2 * 0.25 / 0.0025))
        self.assertEqual(ref.plan(0.2, 0.05), math.ceil(3.29 ** 2 * 0.16 / 0.0025))
        self.assertEqual(ref.success_probability(23.75), 0.24)
        self.assertEqual(ref.success_probability(0), 0.0)
        self.assertEqual(ref.success_probability(150), 1.0)


# The masters' values the formula check uses, as Morrowind.esm holds them (Tribunal and Bloodmoon change none of them):
# the game settings and the SKIL records' governing attribute, specialization and four use values of Athletics (8),
# Security (18) and Acrobatics (20). The single-precision numbers are written as the doubles they are.
MASTER_VALUES = {
    'gmst': {'fMajorSkillBonus': 0.75, 'fMinorSkillBonus': 1.0, 'fMiscSkillBonus': 1.25,
             'fSpecialSkillBonus': 0.800000011920929, 'iLevelupTotal': 10, 'iLevelupMajorMult': 1,
             'iLevelupMinorMult': 1, 'iLevelupMajorMultAttribute': 1, 'iLevelupMinorMultAttribute': 1,
             'iLevelupMiscMultAttriubte': 1, 'iLevelupSpecialization': 1},
    'skills': {'8': {'attribute': 4, 'specialization': 0, 'use': [0.019999999552965164, 0.029999999329447746, 1.0, 1.0]},
               '18': {'attribute': 1, 'specialization': 2, 'use': [3.0, 2.0, 1.0, 1.0]},
               '20': {'attribute': 0, 'specialization': 2, 'use': [0.15000000596046448, 3.0, 1.0, 1.0]}}}


def master_files():
    """The game's masters when this machine has them (AMIWIND_DATA_FILES, or the game data folder of the project
    containers), else []."""
    for folder in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if folder and Path(folder, 'Morrowind.esm').is_file():
            return [Path(folder, n) for n in ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm') if Path(folder, n).is_file()]
    return []


class FormulaCheck(unittest.TestCase):
    """The check that decides (STATS-GYM-73): the actions a skill point and a level take for Acrobatics, Athletics and
    Security, worked out by tools/gym_reference.py formula_table from the original's rules (OpenMW 0.53
    playerskillhandlers.lua 20-38, 40-68, 70-117 and 154-171, skillhandlers.lua 59-71, loadskil.hpp 65-77) and the
    masters' values, against the engine's own AW_LevelupSkillUsed, AW_LevelupSkillRaise and AW_LevelupDue
    (tests/aga_gym_formula_test.c): every case for a major, minor and miscellaneous skill, in a class of the skill's
    own specialization and of another, at skill values 5 to 99. Each of four deliberately wrong rules must fail."""

    def test_the_values_are_the_masters(self):
        # never a skip: the committed values are whole; with the masters on this machine they are what the masters say
        for name in ref.FORMULA_SETTINGS:
            self.assertIn(name, MASTER_VALUES['gmst'])
        for skill in ref.FORMULA_SKILLS:
            row = MASTER_VALUES['skills'][str(skill)]
            self.assertEqual(len(row['use']), 4)
            self.assertIn(row['specialization'], (0, 1, 2))
        files = master_files()
        if files:
            read = ref.read_masters(files)
            self.assertEqual({n: read['gmst'][n] for n in ref.FORMULA_SETTINGS}, MASTER_VALUES['gmst'])
            self.assertEqual({str(s): read['skills'][str(s)] for s in ref.FORMULA_SKILLS}, MASTER_VALUES['skills'])

    def test_the_reference_by_hand(self):
        rows = {(r['skill'], r['use'], r['place'], r['matched'], r['base']): r for r in ref.formula_table(MASTER_VALUES)}
        self.assertEqual(len(rows), 3 * 2 * 3 * 2 * len(ref.FORMULA_BASES))
        # Security, a pick, major in a Stealth class, at 15: (15 + 1) x 0.75 x 0.8 / 2 = 4.8 picks: the 5th raises it;
        # the next level from 15 (10 points of a major skill at 1 each, iLevelupTotal 10) takes 66 or 67 picks
        r = rows[18, 1, 'major', True, 15]
        self.assertAlmostEqual(float(r['exact']), 4.8, places=6)
        self.assertEqual(r['bounds'], (5, 5))
        self.assertEqual((r['level_progress'], r['attribute_count'], r['specialization_count']), (1, 1, 1))
        self.assertEqual(r['level'], (10, 66, 67))
        # Acrobatics, a jump, miscellaneous in a class of another specialization, at 5: 6 x 1.25 / 0.15 = 50 jumps
        # (0.15 as the master stores it is a hair above 0.15, so the 50th jump lands a hair below 1 in exact numbers:
        # a single-precision count may be 50 or 51); no level progress from a miscellaneous skill
        r = rows[20, 0, 'misc', False, 5]
        self.assertEqual(math.ceil(r['exact']), 50)
        self.assertEqual(r['bounds'], (50, 51))
        self.assertEqual((r['level_progress'], r['level']), (0, None))
        # Athletics, a second of running, major in a Combat class, at 30: 31 x 0.75 x 0.8 / 0.02 = 930 seconds
        r = rows[8, 0, 'major', True, 30]
        self.assertEqual(r['bounds'], (930, 931))
        # Acrobatics, a fall, minor in another class, at 50: 51 x 1 / 3 = 17 falls (that cost health and do not knock
        # down); a level from 50 takes 188 to 192 such falls
        r = rows[20, 1, 'minor', False, 50]
        self.assertEqual((r['exact'], r['bounds'], r['level']), (17, (17, 18), (10, 188, 192)))
        # Athletics, a second of swimming, miscellaneous, at 99: 100 x 1.25 / 0.03 = 4166.7 seconds; the single
        # precision sum is then good to about a second either way
        r = rows[8, 1, 'misc', False, 99]
        self.assertEqual(r['bounds'], (4166, 4168))

    def test_each_wrong_rule_changes_the_table(self):
        rows = ref.formula_table(MASTER_VALUES)
        counts = {m: ref.disjoint(rows, ref.formula_table(MASTER_VALUES, mutant=m)) for m in ref.MUTANTS}
        self.assertEqual(counts, {'major and minor swapped': 144, 'no specialization bonus': 105,
                                  'use types swapped': 214, 'misc skills count for the level': 72})
        self.assertEqual(ref.disjoint(rows, ref.formula_table(MASTER_VALUES)), 0)
        with self.assertRaises(ValueError):
            ref.formula_values(MASTER_VALUES, 'no such rule')

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_engine_counts_as_the_formula(self):
        import test_aga_native_source as native
        rows = ref.formula_table(MASTER_VALUES)
        with tempfile.TemporaryDirectory() as temp:
            good = Path(temp, 'formula.txt')
            good.write_text(ref.formula_lines(MASTER_VALUES, rows), encoding='utf-8', newline='\n')
            runs = [(str(good),)]
            for at, mutant in enumerate(ref.MUTANTS):
                wrong = ref.formula_table(MASTER_VALUES, mutant=mutant)
                path = Path(temp, 'wrong-%d.txt' % at)
                path.write_text(ref.formula_lines(MASTER_VALUES, wrong), encoding='utf-8', newline='\n')
                runs.append((str(path), 'mismatch', str(ref.disjoint(rows, wrong))))
            native.NativeSourceTests().compile_run('aga_gym_formula_test.c', [SRC / 'aw_levelup_rules.c'],
                                                   cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                                   argument_sets=runs)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Kits(unittest.TestCase):
    """The gym kits' rules (DBG-GYM-KITS-73, engine/aga/src/aw_gym_kits.c) run on the host: on the kits file and made-up
    catalogue rows (tests/aga_gym_kits_test.c), and on the masters' armour, where the set each class kit gives must be the
    one tools/gym_reference.py works out again by the same rule, and three deliberately wrong rules must be told apart."""
    def run_native(self, *argument_sets):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_gym_kits_test.c', [SRC / 'aw_gym_kits.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                               argument_sets=list(argument_sets))

    def test_the_rules_on_made_up_rows(self):
        # with the shipped kits file (its kits found, searched and taken as the rules read them) and without it
        self.run_native((str(gym_kits.PUBLIC),), ())

    def test_the_masters_sets(self):
        masters = master_files()
        if not masters:
            self.skipTest("requires the tester's own Morrowind data")   # AMIWIND_DATA_FILES or /owned
        rows, settings = ref.read_armour(masters)
        sets = ref.kit_sets(rows, settings)
        # what the rule gives with the game's records: Netch Leather, Bear and Iron, a piece in each of the nine slots
        self.assertEqual([sets[c]['word'] for c in (0, 1, 2)], ['netch', 'bear', 'iron'])
        self.assertEqual([sets[c]['total'] for c in (0, 1, 2)], [137, 660, 266])
        for c in (0, 1, 2):
            self.assertNotIn(None, sets[c]['pieces'])
            self.assertLess(sets[c]['sets'], ref.SETS_MAX)       # the engine's table holds every set of the masters
        self.assertEqual(sets[2]['pieces'][6], 'iron_bracer_left')  # the cheaper of a bracer and a gauntlet
        with tempfile.TemporaryDirectory() as temp:
            table, expect = ref.kit_lines(rows, settings)
            Path(temp, 'rows.txt').write_text(table, encoding='cp1252', errors='replace', newline='\n')
            Path(temp, 'expect.txt').write_text(expect, encoding='utf-8', newline='\n')
            runs = [(str(Path(temp, 'rows.txt')), str(Path(temp, 'expect.txt')))]
            for at, mutant in enumerate(ref.KIT_MUTANTS):
                wrong = ref.kit_lines(rows, settings, mutant)[1]
                self.assertNotEqual(wrong, expect, mutant)          # each wrong rule gives another set somewhere
                path = Path(temp, 'wrong-%d.txt' % at)
                path.write_text(wrong, encoding='utf-8', newline='\n')
                runs.append((str(Path(temp, 'rows.txt')), str(path), 'differ'))
            self.run_native(*runs)
        with self.assertRaises(ValueError):
            ref.kit_sets(rows, settings, 'no such rule')

    def test_the_class_rule_reads_the_settings(self):
        settings = {'iHelmWeight': 5, 'iCuirassWeight': 30, 'iPauldronWeight': 10, 'iGreavesWeight': 15,
                    'iBootsWeight': 20, 'iGauntletWeight': 5, 'iShieldWeight': 15, 'fLightMaxMod': 0.6000000238418579,
                    'fMedMaxMod': 0.8999999761581421}
        # a helmet: light up to 3 (5 x 0.6), medium up to 4.5, heavy above; the 0.0005 of the rule at the edge
        self.assertEqual([ref.armour_class(0, w, settings) for w in (3.0, 3.0004, 3.001, 4.5, 4.501, 15)], [0, 0, 1, 1, 2, 2])
        self.assertEqual(ref.armour_class(9, 1.5, settings), 0)  # a bracer by the gauntlets' setting
        self.assertIsNone(ref.armour_class(11, 1, settings))
        self.assertEqual([ref.set_word(n) for n in ('Left Glass Bracer', 'Netch Leather Boots', 'R  Iron', 'Left')],
                         ['glass', 'netch', 'iron', None])


def kits_cases():
    """Made-up kits files and what both readers must make of them: (bytes, kits or -1, the line refused, what)."""
    kit = b'abc|g|18|tools|-|h|w'
    long_kit = b'abc|g|18|tools|-|' + b'h' * (gym_kits.LINE_LIMIT - 19) + b'|w'
    many = b'AWGK1\n' + b''.join(b'k%d|g|1|tools|-|h|w\n' % k for k in range(gym_kits.KITS_MAX + 1))
    most = many[:many.index(b'k%d|' % gym_kits.KITS_MAX)]
    size = bytearray(b'#' * (gym_kits.FILE_LIMIT + 1))
    size[:26] = b'AWGK1\nabc|g|1|tools|-|h|w\n'
    for at in range(26, len(size), 200):
        size[at] = 10
    return [
        (b'AWGK1\r\n# a comment | with bars\n\n' + kit + b'\r\nxyz9|armour|21|set|heavy|a set|\nhands|weapons|26|strip|'
         b'hand|nothing|fists', 3, 0, 'comments, an empty line, \\r\\n, no last line end'),
        (b'AWGK1\nabc|g|0|weapons|-|h|w\n', 1, 0, 'a weapons kit'),
        (b'AWGK1\nabc|g|07|strip|armour|h|w\n', 1, 0, 'a skill with a leading 0'),
        (b'AWGK2\n' + kit, -1, 1, 'another format'),
        (b' AWGK1\n' + kit, -1, 1, 'the format word with a space'),
        (kit + b'\n', -1, 1, 'no format line'),
        (b'\n' + kit, -1, 1, 'an empty first line'),
        (b'AWGK1\n', -1, 0, 'no kit'),
        (b'AWGK1\n# only a comment\n\n', -1, 0, 'a comment only'),
        (b'', -1, 0, 'an empty file'),
        (b'AWGK1\nabc|g|18|tools|-|h\n', -1, 2, 'six fields'),
        (b'AWGK1\n' + kit + b'|x\n', -1, 2, 'eight fields'),
        (b'AWGK1\nAbc|g|18|tools|-|h|w\n', -1, 2, 'a capital in a name'),
        (b'AWGK1\nab_c|g|18|tools|-|h|w\n', -1, 2, 'another character in a name'),
        (b'AWGK1\n|g|18|tools|-|h|w\n', -1, 2, 'no name'),
        (b'AWGK1\n' + b'a' * 16 + b'|g|18|tools|-|h|w\n', -1, 2, 'a name of 16'),
        (b'AWGK1\n' + b'a' * 15 + b'|g|18|tools|-|h|w\n', 1, 0, 'a name of 15'),
        (b'AWGK1\nabc||18|tools|-|h|w\n', -1, 2, 'no training type'),
        (b'AWGK1\nabc|' + b'g' * 32 + b'|18|tools|-|h|w\n', -1, 2, 'a training type of 32'),
        (b'AWGK1\nabc|' + b'g' * 31 + b'|18|tools|-|h|w\n', 1, 0, 'a training type of 31'),
        (b'AWGK1\nabc|g|27|tools|-|h|w\n', -1, 2, 'skill 27'),
        (b'AWGK1\nabc|g|26|tools|-|h|w\n', 1, 0, 'skill 26'),
        (b'AWGK1\nabc|g||tools|-|h|w\n', -1, 2, 'no skill'),
        (b'AWGK1\nabc|g|1a|tools|-|h|w\n', -1, 2, 'a skill that is no number'),
        (b'AWGK1\nabc|g|-1|tools|-|h|w\n', -1, 2, 'a skill below 0'),
        (b'AWGK1\nabc|g|100|tools|-|h|w\n', -1, 2, 'a skill of three digits'),
        (b'AWGK1\nabc|g|18|tool|-|h|w\n', -1, 2, 'another source'),
        (b'AWGK1\nabc|g|18|Tools|-|h|w\n', -1, 2, 'a source in capitals'),
        (b'AWGK1\nabc|g|21|set|-|h|w\n', -1, 2, 'a set without its class'),
        (b'AWGK1\nabc|g|21|set|hand|h|w\n', -1, 2, 'a set with a strip word'),
        (b'AWGK1\nabc|g|17|strip|light|h|w\n', -1, 2, 'a strip with a class'),
        (b'AWGK1\nabc|g|18|tools|light|h|w\n', -1, 2, 'a tools kit with a class'),
        (b'AWGK1\nabc|g|5|weapons||h|w\n', -1, 2, 'a weapons kit without its -'),
        (b'AWGK1\nabc|g|18|tools|-||w\n', -1, 2, 'nothing it holds'),
        (b'AWGK1\n' + kit + b'\n\nabc|g|1|tools|-|h|w\n', -1, 4, 'the same name twice'),
        (b'AWGK1\n' + kit + b'\n# a\ttab\n', -1, 3, 'a tab in a comment'),
        (b'AWGK1\nabc|g|18|tools|-|h\r|w\n', -1, 2, 'a \\r inside a line'),
        (b'AWGK1\n' + kit + b'\r\r\n', -1, 2, 'two \\r before a line end'),
        (b'AWGK1\n' + kit + b'\x7f\n', -1, 2, 'a byte past 126'),
        (b'AWGK1\n' + kit + 'é'.encode('utf-8') + b'\n', -1, 2, 'a byte past 127'),
        (b'AWGK1\n' + long_kit + b'\r\n', 1, 0, 'a line of the most characters'),
        (b'AWGK1\n' + long_kit + b'h\r\n', -1, 2, 'a line one character longer'),
        (most, gym_kits.KITS_MAX, 0, 'the most kits'),
        (many, -1, gym_kits.KITS_MAX + 2, 'a kit past the most'),
        (bytes(size[:-1]), 1, 0, 'a file of the most bytes'),
        (bytes(size), -1, 0, 'a file one byte over'),
    ]


def python_verdict(raw):
    try:
        return len(gym_kits.parse(raw)), 0
    except gym_kits.KitsError as error:
        return -1, error.line


class KitsFile(unittest.TestCase):
    """The kits file (config/gym-kits.txt, id1/gym-kits.txt on the disk) instead of a table kept in memory: the engine
    reads it when dbg gym kits, give or ditch runs and frees it when the command ends (aw_gym.c kits_read), its reader
    (aw_gym_kits.c AW_GymKitsParse) and tools/gym_kits.py read the shipped file the same way and refuse the same made-up
    files at the same line, and the builder stages it checked."""
    def test_the_shipped_file(self):
        kits = gym_kits.parse(gym_kits.PUBLIC.read_bytes())
        self.assertEqual(len(kits), 15)
        self.assertEqual(len({kit['name'] for kit in kits}), 15)
        self.assertEqual([kit['name'] for kit in kits], [
            'lightarmor', 'mediumarmor', 'heavyarmor', 'unarmored', 'block', 'shortblade', 'longblade', 'blunt', 'axe',
            'spear', 'marksman', 'handtohand', 'security', 'armorer', 'alchemy'])
        import contextlib
        import io
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            self.assertEqual(gym_kits.main([]), 0)
        self.assertIn('15 kits', shown.getvalue())
        self.assertLessEqual(len(gym_kits.PUBLIC.read_bytes()), gym_kits.FILE_LIMIT)

    def test_the_python_reader_refuses_with_the_line(self):
        for raw, rows, line, what in kits_cases():
            with self.subTest(what):
                self.assertEqual(python_verdict(raw), (rows, line if rows < 0 else 0))
        with self.assertRaisesRegex(gym_kits.KitsError, 'line 2: the source'):
            gym_kits.parse(b'AWGK1\nabc|g|18|tool|-|h|w\n')

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_both_readers_read_the_same(self):
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as temp:
            runs = []
            for at, (raw, rows, line, what) in enumerate(kits_cases()):
                path = Path(temp, 'case-%02d.txt' % at)
                path.write_bytes(raw)
                runs.append(('parse', str(path), str(rows), str(line)))
            expect = Path(temp, 'expect.txt')
            expect.write_text(''.join(gym_kits.row_line(kit) + '\n'
                                      for kit in gym_kits.parse(gym_kits.PUBLIC.read_bytes())),
                              encoding='ascii', newline='\n')
            runs.append(('same', str(gym_kits.PUBLIC), str(expect)))
            # a reference that differs in one field must be told apart
            wrong = Path(temp, 'wrong.txt')
            wrong.write_text(expect.read_text(encoding='ascii').replace('|18|0|', '|19|0|', 1), encoding='ascii',
                             newline='\n')
            self.assertNotEqual(wrong.read_text(encoding='ascii'), expect.read_text(encoding='ascii'))
            runs.append(('same', str(gym_kits.PUBLIC), str(wrong), 'differ'))
            native.NativeSourceTests().compile_run('aga_gym_kits_test.c', [SRC / 'aw_gym_kits.c'],
                                                   cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                                   argument_sets=runs)

    def test_the_builder_stages_it_checked(self):
        import build_aga
        import release
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'config').mkdir()
            for name in ('debug-commands.txt', 'shroompicker.txt', 'camera-marks.txt', 'teleport-names.txt',
                         'mwconsole-help.txt', 'mwconsole-functions.txt', 'gym-kits.txt'):
                shutil.copyfile(ROOT / 'config' / name, root / 'config' / name)
            staged, refused = root / 'id1', root / 'id1-refused'
            staged.mkdir()
            refused.mkdir()
            with patch.object(build_aga, 'ROOT', root):
                receipt = build_aga.stage_debug_catalogues(staged)
                self.assertEqual((staged / 'gym-kits.txt').read_bytes(), gym_kits.PUBLIC.read_bytes())
                self.assertEqual(receipt['gym-kits.txt']['bytes'], len(gym_kits.PUBLIC.read_bytes()))
                (root / 'config/gym-kits.txt').write_bytes(b'AWGK1\nabc|g|18|tool|-|h|w\n')
                with self.assertRaisesRegex(ValueError, 'Invalid gym kits: line 2'):
                    build_aga.stage_debug_catalogues(refused)
                self.assertEqual(list(refused.iterdir()), [])          # nothing staged from a refused set
        self.assertIn('config/gym-kits.txt', release.DEBUG_CATALOGUES)


class Engine(unittest.TestCase):
    def test_built_and_registered(self):
        self.assertIn('aw_gym.c aw_gym_kits.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        self.assertIn('AW_CycleItemsInit();AW_GymInit();', code('aw_debug.c'))
        gym = code('aw_gym.c')
        self.assertIn('Cmd_AddCommand("aw_gym",command);', gym)
        self.assertIn('AW_ResetRegister("gym",gym_reset,gym_digest);', gym)
        # the settings a New Game puts back (pace) are reset and in the digest
        reset = gym[gym.index('static void gym_reset('):]
        self.assertIn('pace=1;', reset[:reset.index('\n}\n')])
        digest = gym[gym.index('gym_digest('):]
        self.assertIn('=pace;', digest[:digest.index('\n}\n')])
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym|aw_gym|', catalogue)
        self.assertIn('`dbg gym`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_off_costs_one_pointer_test_a_hook(self):
        self.assertIn('if(!aw_security_try)return;', code('aw_security.c'))
        self.assertIn('if(aw_levelup_use_seen)aw_levelup_use_seen(', code('aw_levelup.c'))
        self.assertIn('if(aw_gym_spawn)aw_gym_spawn(p);', code('aw_scene.c'))
        self.assertEqual(code('aw_animkit.c').count('if(aw_gym_frame)aw_gym_frame();'), 2)
        self.assertIn('aw_gym_key && aw_gym_key(key)', code('keys.c'))
        self.assertIn('if(!t)return aw_trap_extra?aw_trap_extra(reference):NULL;', code('aw_hinged_door.c'))
        self.assertIn('if(aw_inventory_gym_item && !strncmp(id,"aw_gym_",7))', code('aw_inventory.c'))
        gym = code('aw_gym.c')
        init = gym[gym.index('void AW_GymInit(void){'):]
        self.assertNotIn('chain()', init)                                    # the game's hooks chained at a visit only
        self.assertNotRegex(init, r'aw_\w+=(gym_spawn|frame|gym_key|on_try|on_use|box_trap|gym_item|own_rows);')
        arm = gym[gym.index('static void arm(void){'):gym.index('void AW_GymInit(void){')]
        for hook, when in (('aw_gym_spawn', 'session'), ('aw_gym_key', 'session'), ('aw_trap_extra', 'session'),
                           ('aw_inventory_gym_item', 'session'), ('aw_focus_own_rows', 'session'),
                           ('aw_gym_frame', 'listen'), ('aw_security_try', 'listen'), ('aw_levelup_use_seen', 'listen')):
            self.assertRegex(arm, r'%s=%s\?\w+:NULL;' % (hook, when))
        self.assertIn('int listen=wo.on || log_file;', arm)
        for where in ('log_on', 'log_off', 'workout_start', 'world_start', 'workout_end', 'session_end', 'enter',
                      'gym_reset'):
            body = gym[gym.index('static void %s(' % where):]
            body = body[:body.index('\n}\n')]
            self.assertIn('arm();', body, where)

    def test_the_driver_goes_through_the_games_own_paths(self):
        gym = code('aw_gym.c')
        self.assertIn('AW_SecurityStrike();', gym)
        self.assertIn('"aw_placed container %u open"', gym)
        for rule in ('AW_SecurityPickChance', 'AW_SecurityProbeChance', 'AW_SecurityRoll', 'AW_Roll(',
                     'AW_LevelupSkillUsed', 'AW_LevelupRequirement', 'AW_LevelupUse('):
            self.assertNotIn(rule, gym)                                      # the gym never works out a result
        self.assertIn('int AW_SecurityStrike(void){return tool_strike();}', code('aw_security.c'))
        security = code('aw_security.c')
        self.assertLess(security.index('tried(it,t,0,s,roll,r,0);'), security.index('AW_LevelupUse(SKILL_SECURITY,USE_PICK_LOCK,1)'))
        self.assertLess(security.index('tried(it,t,1,s,roll,r,cost);'), security.index('AW_LevelupUse(SKILL_SECURITY,USE_DISARM_TRAP,1)'))

    def test_sound_parity_every_action_asks_for_its_sound(self):
        security = code('aw_security.c')
        self.assertIn('sound_at(r==AW_SEC_SUCCESS?S_OPEN:S_OPEN_FAIL,t->origin);', security)
        self.assertIn('sound_at(r==AW_SEC_SUCCESS?S_DISARM:S_DISARM_FAIL,t->origin);', security)
        self.assertIn('if(aw_trap_sound)aw_trap_sound(reference,1);', code('aw_hinged_door.c'))
        self.assertIn('if(aw_container_locked){', code('aw_inventory.c'))
        from prepare_security import SOUNDS
        for pair in (('open', 'Open Lock'), ('open_fail', 'Open Lock Fail'), ('disarm', 'Disarm Trap'),
                     ('disarm_fail', 'Disarm Trap Fail'), ('locked_chest', 'LockedChest')):
            self.assertIn(pair, SOUNDS)

    def test_the_log_is_written_without_c_library_floats_and_flushed_per_frame(self):
        gym = code('aw_gym.c')
        self.assertIn('Q_vsnprintf(line,sizeof(line),format,ap)', gym)
        self.assertNotRegex(gym, r'[^_]vsnprintf\(|[^_]sscanf\(')
        self.assertIn('"%s/gym-%03d.csv"', gym)
        self.assertIn('if(wo.on)workout_frame();\n    log_flush();', gym)
        joined = re.sub(r'"\s*\n\s*"', '', gym)                               # the C string literals joined
        for name, columns in ref.COLUMNS.items():                             # the engine's header names the same columns
            self.assertIn('"# columns,%s,%s\\n"' % (name, ','.join(columns)), joined)

    def test_kits_are_gym_copies_and_taken_out(self):
        gym = code('aw_gym.c')
        self.assertIn('snprintf(name,sizeof(name),"Gym: %.80s",out->name);', gym)
        self.assertIn('out->value=0;', gym)
        for why in ('clean("leave");', 'clean("reset");', 'session_end("left",1);'):
            self.assertIn(why, gym)

    def body(self, gym, head):
        part = gym[gym.index(head):]
        return part[:part.index('\n}\n')]

    def test_every_kit_gives_gym_copies_worn_by_the_games_rule(self):
        gym = code('aw_gym.c')
        # every item a kit gives goes through give() (a gym copy, aw_gym_ + its id); nothing gives an original
        for head in ('static int give_tools(', 'static int give_set(', 'static int give_weapons('):
            body = self.body(gym, head)
            self.assertIn('give(', body, head)
            self.assertNotIn('AW_ItemAdd', body, head)
            self.assertNotIn('AW_InventoryGive', body, head)
        give = self.body(gym, 'static int give(')
        self.assertIn('gym_id(base,id,sizeof(id));', give)
        self.assertIn('it.health>0 && !KIT_NO_CONDITION(it)', give)
        # thrown weapons, arrows and bolts have no condition (OpenMW's weapon types without HasHealth): 12, 13, 14
        self.assertIn('#define KIT_NO_CONDITION(it) ((it).category==AW_INV_WEAPON && (it).weapon>=12 && (it).weapon<=14)',
                      gym)
        # worn only by the game's own equip rule (a beast race's refusal, a broken piece), the player's gear noted first
        wear = self.body(gym, 'static const char *wear(')
        self.assertLess(wear.index('AW_InventoryCanEquip(&it)'), wear.index('AW_InventoryEquip(&aw_state,&it)'))
        kit = self.body(gym, 'static void give_kit(')
        self.assertLess(kit.index('gear_remember();'), kit.index('switch(kit->source)'))
        self.assertIn('if(!AW_GymActive())', kit)
        # ditch takes out gym copies only (items_out walks the aw_gym_ rows) and puts the player's own gear back on
        out = self.body(gym, 'static long items_out(')
        self.assertIn('strncmp(x,AW_GYM_ITEM_PREFIX,PREFIX_LEN)', out)
        ditch = self.body(gym, 'static void ditch(')
        self.assertIn('items_out(', ditch)
        self.assertIn('gear_fill(&snd)', ditch)
        fill = self.body(gym, 'static int gear_fill(')
        self.assertIn('(stripped&(1U<<k))', fill)
        self.assertIn('AW_InventoryEquipConflict', fill)
        # the strip kits' slots are forgotten at a New Game, a load and the visit's end
        for head in ('static void gym_reset(', 'static void load_started(', 'static void gear_back('):
            self.assertIn('stripped=0;', self.body(gym, head), head)
        self.assertIn('s[5]=(int)stripped;', self.body(gym, 'static unsigned long gym_digest('))

    def test_kits_sound_as_the_game_equips(self):
        gym = code('aw_gym.c')
        self.assertIn('sound_add(snd,AW_InventoryItemSound(&it,1));', self.body(gym, 'static const char *wear('))
        self.assertIn('sound_add(snd,AW_InventoryItemSound(&it,0));', self.body(gym, 'static int strip('))
        self.assertIn('sound_add(snd,AW_InventoryItemSound(&it,1));', self.body(gym, 'static int gear_fill('))
        self.assertIn('if(aw_worldui_sound)aw_worldui_sound(s->id[i]);', gym)
        for head in ('static void give_kit(', 'static void ditch('):
            self.assertIn('sounds_play(&snd);', self.body(gym, head), head)

    def test_the_kits_rules_are_pure_and_every_kit_is_documented(self):
        kits = code('aw_gym_kits.c')
        self.assertEqual(re.findall(r'#include "([^"]+)"', kits), ['aw_gym_kits.h'])
        self.assertNotRegex(kits, r'\b(fopen|COM_FOpenFile|aw_state|Con_Printf|malloc)\b')
        # no kit table in the engine: the kits are the file's (KitsFile)
        self.assertNotRegex(kits, r'aw_gym_kit_t\s+\w+\s*\[')
        names = [kit['name'] for kit in gym_kits.parse(gym_kits.PUBLIC.read_bytes())]
        self.assertEqual(len(names), 15)
        page = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for name in names:
            self.assertIn('`%s`' % name, page, name)
        self.assertIn('config/gym-kits.txt', page)

    def test_the_kits_file_is_read_per_command_and_freed(self):
        gym = code('aw_gym.c')
        read = self.body(gym, 'static aw_gym_kits_t *kits_read(')
        self.assertIn('COM_FOpenFile(AW_GYM_KITS_FILE,&f);', read)
        self.assertIn('AW_TryMalloc(sizeof(*table)+(size_t)size+1)', read)       # one block, a refusal is a line
        self.assertIn('AW_GymKitsParse(text,size,table,&bad)', read)
        # every return after the file is read and before it is handed on frees it
        self.assertEqual(read.count('return NULL;'), read.count('free(table);') + 2)
        for head in ('static void give_kit(', 'static void kits(', 'static void ditch('):
            body = self.body(gym, head)
            after = body[body.index('kits_read()))return;') + len('kits_read()))return;'):]
            self.assertIn('free(table);', after, head)
            for at in [m.start() for m in re.finditer(r'\breturn;', after)]:
                self.assertTrue(re.search(r'free\(table\);\s*$', after[:at]), '%s: a return without free' % head)
        # ditch all reads no file; the security workouts take their row without the file
        self.assertIn('if(Q_strcasecmp(word,"all")){', self.body(gym, 'static void ditch('))
        security = self.body(gym, 'static int security_tools(')
        self.assertNotIn('kits_read', security)
        self.assertIn('security.skill=18;security.source=AW_GK_TOOLS;', security)
        # nothing of it is kept between commands: no table or kit in a variable of the file's scope
        self.assertNotRegex(gym, r'(?m)^(static\s+)?(const\s+)?aw_gym_kits?_t\s+\*?\s*\w+\s*(;|=|\[)')

    def test_the_help_fits_its_box(self):
        gym = code('aw_gym.c')
        body = gym[gym.index('static const char help_text[]='):]
        text = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', body[:body.index(';\n')])).replace('\\n', '\n')
        limit = int(re.search(r'#define AW_MSGBOX_TEXT (\d+)', (SRC / 'aw_msgbox.h').read_text(encoding='latin-1'))[1])
        self.assertLess(len(text), limit)                                    # the message box keeps the whole help
        self.assertIn('kits [WORD]', text)
        self.assertIn('give KIT [cond N] / ditch KIT|all', text)

    def test_the_arrival_keeps_the_health_he_came_with(self):
        # the health recorded on the way in is the one the first gym frame reads: the arrival sets the entity and the
        # sheet to it after the scene's spawn has set the sheet's health or its maximum (a map without a door)
        gym = code('aw_gym.c')
        enter = gym[gym.index('static void enter('):]
        self.assertIn('entry_health=p->v.health;', enter[:enter.index('\n}\n')])
        spawn = gym[gym.index('static void gym_spawn('):]
        spawn = spawn[:spawn.index('\n}\n')]
        arrival = spawn[spawn.index('if(!strcmp(sv.name,AW_GYM_MAP)){'):]
        arrival = arrival[:arrival.index('return;')]
        self.assertIn('if(entry_health>0){p->v.health=entry_health;if(aw_character.valid)aw_character.current[0]='
                      'entry_health;}', arrival)
        self.assertLess(arrival.index('p->v.health=entry_health;'), arrival.index('state_row("arrive");'))
        scene = code('aw_scene.c')
        self.assertLess(scene.index('p->v.health=aw_character.current[0]>0 && aw_character.current[0]<='),
                        scene.index('if(aw_gym_spawn)aw_gym_spawn(p);'))

    def test_the_room_matches_the_engine(self):
        from build_gym import BOX, BOX_REF, STATION
        header = (SRC / 'aw_gym.h').read_text(encoding='latin-1')
        self.assertIn('#define AW_GYM_BOX_REF %du' % BOX_REF, header)
        centre = [(BOX[0][i] + BOX[1][i]) // 2 for i in range(3)]
        for axis, value in zip('XYZ', centre):
            self.assertRegex(header, r'#define AW_GYM_BOX_%s \(?%d\)?\n' % (axis, value))
        for axis, value in zip('XYZ', STATION):
            self.assertRegex(header, r'#define AW_GYM_STATION_%s \(?%d\)?\n' % (axis, value))
        self.assertEqual(float(BOX_REF), BOX_REF)
        self.assertLess(BOX_REF, 1 << 24)                                     # exact as an entity field
        self.assertGreaterEqual(BOX_REF, 3 << 22)                             # above every master's references
        build = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertLess(build.index('build_lighttest('), build.index('build_gym('))
        self.assertIn("'stats_gym':gym_report", build)
        self.assertIn("('torchtest', 'lighttest', 'gym')", build)
        self.assertIn('!strcmp(sv.name,"gym")', code('aw_scene.c'))          # a room, as the other test rooms

    def test_no_engine_header_includes_the_gym(self):
        # the CHIM world's stage keys follow the include closure of the engine files their readers name
        # (tools/build_cache.py C_HEADER_READERS; chim/chim_world.c): the headers the gym added to or changed are
        # included by .c files only
        for path in SRC.rglob('*.h'):
            for header in ('"aw_gym.h"', '"aw_security.h"', '"aw_gym_kits.h"'):
                self.assertNotIn(header, path.read_text(encoding='latin-1'), path.name)
        users = sorted(p.name for p in SRC.rglob('*.c') if '"aw_gym.h"' in p.read_text(encoding='latin-1'))
        self.assertEqual(users, ['aw_debug.c', 'aw_gym.c'])
        users = sorted(p.name for p in SRC.rglob('*.c') if '"aw_gym_kits.h"' in p.read_text(encoding='latin-1'))
        self.assertEqual(users, ['aw_gym.c', 'aw_gym_kits.c'])


@unittest.skipIf(os.name == 'nt', 'compiler checks run in Linux Docker')
@unittest.skipUnless(TOOLS and all((TOOLS / name).is_file() for name in ('qbsp', 'vis', 'light')),
                     'set ERICW_BIN to the cached BSP tools')
class Room(unittest.TestCase):
    def test_compiled_lit_room_with_its_box(self):
        from build_gym import BOX_REF, build, validate
        from player_hull import lumps, pack_lumps
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            palette = root / 'palette.lmp'
            palette.write_bytes(bytes(v for i in range(256) for v in (i, i, i)))
            output = root / 'id1/maps/gym.bsp'
            report = build(palette, output, root / 'work', *(TOOLS / name for name in ('qbsp', 'vis', 'light')))
            data = lumps(output.read_bytes())
            self.assertTrue(data[8] and any(data[8]))                       # lit
            self.assertEqual(len(data[14]) // 64, 2)                         # the world and the box
            self.assertIn(b'"aw_ref" "%d"' % BOX_REF, bytes(data[0]))
            self.assertEqual(report['box_reference'], BOX_REF)
            data[8] = bytearray(len(data[8]))
            with self.assertRaisesRegex(ValueError, 'must be lit'):
                validate(pack_lumps(data))


if __name__ == '__main__':
    unittest.main()
