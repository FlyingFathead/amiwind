# SPDX-License-Identifier: GPL-3.0-only
"""Save and load equivalence (SAVE-LOAD-EQUIVALENCE-REGRESSION-76; tests/macros/README.md "Save and load equivalence").

The comparison (tools/save_equivalence.py) on console logs made here: two equal runs pass; a real difference fails with
its stage, part, entry and field (the Ring of Azura its own script disabled again after a load, a quest index, an item
count); a difference the game makes by itself passes only by its named allowance and within its tolerance; a field the
two runs already differed in before the save is not judged; a list that is missing or cut fails. The allowances file of
the repo passes its rules, and allowances that would take a whole part or a whole entry are refused. The harness
(tools/macro_library.py): a session written with --equiv runs the point's variant under the point's own name, the
library check judges each entry with a point in both forms, and the three rungs wired to it pass.
"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library as ml   # noqa: E402
import save_equivalence as se   # noqa: E402

# a game's state as dbg savecheck list prints it (engine/aga/src/aw_savecmd.c check_list): part, key, fields
STATE = [
    ('place', 'player', 'map=ri71c3339d8b x=1010 y=1320 z=3570 yaw=90'),
    ('bars', 'health', 'cur=210 max=210'),
    ('bars', 'fatigue', 'cur=300 max=320'),
    ('character', 'skill:8', 'v=30 progress=120'),
    ('inventory', 'item:keening', 'count=1 flags=0 cond=0 charge=0'),
    ('inventory', 'item:gold_001', 'count=287 flags=0 cond=0 charge=0'),
    ('journal', 'index:C3_DestroyDagoth', 'v=50'),
    ('journal', 'index:A1_SleepersAwake', 'v=50'),
    ('globals', 'global:GameHour', 'f=13.500'),
    ('globals', 'global:fargothwalk', 'v=2'),
    ('objects', 'ref:481184', 'fields=01 at=0 lock=0 last=0 where=0'),
    ('locals', '481184:ringAzuraScript:0', 'b=00000001 var=1a2b3c4d'),
    ('actors', 'here:425529', 'x=1000 y=1300 z=3570 yaw=90 health=100 dead=0 fight=0 follow=0'),
    ('effects', 'fx:player:3:-1:12', 'mag=10 left=300 kind=1'),
    ('clock', 'now', 'minutes=12345'),
]


def listing(label, state, cut=0):
    lines = ['dbg savecheck list %s: begin' % label]
    lines += ['sc|%s|%s|%s' % row for row in state]
    lines.append('dbg savecheck list %s: end, %d entries' % (label, len(state) + cut))
    return lines


def change(state, part, key, fields=None, drop=False):
    """STATE with the entry (PART, KEY) given FIELDS (a dict merged into its own), or dropped, or added."""
    out, found = [], False
    for p, k, f in state:
        if (p, k) == (part, key):
            found = True
            if drop:
                continue
            have = se.parse_fields(f)
            have.update(fields or {})
            f = ' '.join('%s=%s' % kv for kv in have.items())
        out.append((p, k, f))
    if not found and not drop:
        out.append((part, key, ' '.join('%s=%s' % kv for kv in (fields or {}).items())))
    return out


def run_log(point, lists, final=True):
    """A console log with the game's own lines around the lists LISTS ({name: state})."""
    lines = ['Game restored: equiv-%s.' % point, 'ladder road: leg 1 of 9']
    for name in ('before', 'at', 'later', 'final'):
        if name == 'final' and not final:
            continue
        if name in lists:
            lines += listing('%s-%s' % (point, name), lists[name])
        lines.append('some other line of the game')
    return '\n'.join(lines) + '\n'


def both(point='azura', straight=None, reloaded=None, final=True, **kw):
    """(passed, lines) of the comparison of two runs, each a {name: state} with STATE where it gives none."""
    s = {n: STATE for n in ('before', 'at', 'later', 'final')}
    r = dict(s)
    s.update(straight or {})
    r.update(reloaded or {})
    allow, errs = se.load_allowances()
    assert not errs, errs
    passed, lines, _ = se.compare(run_log(point, s, final), run_log(point, r, final), point, allow, **kw)
    return passed, lines


class Logs(unittest.TestCase):
    def test_a_list_is_read_entry_by_entry_and_a_cut_one_is_named(self):
        text = '\n'.join(listing('p-before', STATE) + listing('p-at', STATE, cut=1) + listing('p-later', STATE)[:-1])
        snaps = se.snapshots(text)
        self.assertEqual(snaps['p-before']['count'], len(STATE))
        self.assertEqual(snaps['p-before']['entries'][('journal', 'index:C3_DestroyDagoth')], {'v': '50'})
        self.assertIn('15 entry lines read, its end line counts 16', snaps['p-at']['cut'])
        self.assertIn('no end line', snaps['p-later']['cut'])

    def test_a_run_folder_is_read_by_its_console_log(self):
        d = Path(tempfile.mkdtemp(prefix='equiv-'))
        self.addCleanup(shutil.rmtree, d, True)
        (d / 'logs').mkdir()
        (d / 'logs' / 'console.log').write_text('\n'.join(listing('p-before', STATE)) + '\n', encoding='latin-1')
        self.assertIn('p-before', se.snapshots(se.log_text(d)))
        with self.assertRaises(se.EquivError):
            se.log_text(d / 'nothing-here')
        # a run stopped before its end copied the log: the game's own under awctl/
        stopped = d / 'stopped'
        (stopped / 'awctl').mkdir(parents=True)
        (stopped / 'awctl' / 'console.log').write_text('\n'.join(listing('p-at', STATE)) + '\n', encoding='latin-1')
        self.assertIn('p-at', se.snapshots(se.log_text(stopped)))


class Comparison(unittest.TestCase):
    def test_equal_runs_pass(self):
        passed, lines = both()
        self.assertTrue(passed, lines)
        self.assertTrue(lines[-1].startswith('SAVE EQUIVALENCE RESULT PASS point azura: 0 differences'), lines[-1])

    def test_the_ring_its_script_disabled_again_after_the_load_fails_by_part_and_entry(self):
        """The review's example (MWSCRIPT-CELLCHANGED-ON-LOAD-75): after the load the Ring of Azura's own script ran its
        cell-change branch again and disabled the ring; the load, the later list and the end all name it."""
        gone = change(change(STATE, 'objects', 'ref:481184', {'fields': '03'}), 'locals', '481184:ringAzuraScript:0',
                      {'b': '00000002'})
        passed, lines = both(reloaded={'at': gone, 'later': gone, 'final': gone})
        self.assertFalse(passed)
        text = '\n'.join(lines)
        self.assertIn('DIFF    load  objects ref:481184 fields: 01 before the save, 03 after the load', text)
        self.assertIn('DIFF    later objects ref:481184 fields: 01 straight, 03 reloaded', text)
        self.assertIn('DIFF    load  locals 481184:ringAzuraScript:0 (script ringAzuraScript, local variable 0 in its '
                      'declared order) b: 00000001 before the save, 00000002 after the load', text)
        self.assertTrue(lines[-1].startswith('SAVE EQUIVALENCE RESULT FAIL point azura: 8 differences (load 2, at 2, '
                                             'later 2, final 2)'), lines[-1])

    def test_a_quest_index_and_an_item_count_are_named(self):
        later = change(change(STATE, 'journal', 'index:A1_SleepersAwake', {'v': '20'}), 'inventory', 'item:gold_001',
                       {'count': '487'})
        passed, lines = both(reloaded={'final': later})
        self.assertFalse(passed)
        text = '\n'.join(lines)
        self.assertIn('DIFF    final journal index:A1_SleepersAwake v: 50 straight, 20 reloaded', text)
        self.assertIn('DIFF    final inventory item:gold_001 count: 287 straight, 487 reloaded', text)

    def test_an_entry_the_load_lost_or_added_is_named(self):
        passed, lines = both(reloaded={'at': change(STATE, 'actors', 'here:425529', drop=True)})
        self.assertFalse(passed)
        self.assertIn('DIFF    load  actors here:425529: only before the save (dead=0 fight=0 follow=0 health=100 '
                      'x=1000 y=1300 yaw=90 z=3570)', '\n'.join(lines))
        passed, lines = both(reloaded={'later': change(STATE, 'inventory', 'item:ring_azura', {'count': '1'})})
        self.assertFalse(passed)
        self.assertIn('DIFF    later inventory item:ring_azura: only reloaded (count=1)', '\n'.join(lines))

    def test_what_the_game_changes_by_itself_passes_by_its_named_allowance_only(self):
        settled = change(change(change(STATE, 'bars', 'fatigue', {'cur': '303'}), 'clock', 'now',
                                {'minutes': '12347'}), 'actors', 'here:425529', {'x': '1100', 'yaw': '270'})
        passed, lines = both(reloaded={'at': settled})
        self.assertTrue(passed, lines)
        text = '\n'.join(lines)
        self.assertIn('ALLOWED load  bars fatigue cur: 300 before the save, 303 after the load [allowed: '
                      'fatigue-returns]', text)
        self.assertIn('[allowed: clock-runs-on]', text)
        self.assertIn('[allowed: people-walk-on]', text)
        # beyond the tolerance, or a field no allowance names: a difference
        passed, lines = both(reloaded={'at': change(STATE, 'bars', 'fatigue', {'cur': '320'})})
        self.assertFalse(passed)
        self.assertIn('DIFF    load  bars fatigue cur: 300 before the save, 320 after the load', '\n'.join(lines))
        passed, lines = both(reloaded={'at': change(STATE, 'actors', 'here:425529', {'health': '50'})})
        self.assertFalse(passed)
        self.assertIn('here:425529 health: 100 before the save, 50 after the load', '\n'.join(lines))

    def test_an_effect_that_ran_out_between_the_lists_is_allowed_one_with_time_left_is_not(self):
        ending = change(STATE, 'effects', 'fx:player:3:-1:12', {'left': '20'})
        passed, lines = both(reloaded={'before': ending, 'at': change(STATE, 'effects', 'fx:player:3:-1:12',
                                                                      drop=True)})
        self.assertIn('ALLOWED load  effects fx:player:3:-1:12: only before the save', '\n'.join(lines))
        passed, lines = both(reloaded={'at': change(STATE, 'effects', 'fx:player:3:-1:12', drop=True)})
        self.assertFalse(passed)
        self.assertIn('DIFF    load  effects fx:player:3:-1:12: only before the save', '\n'.join(lines))

    def test_a_field_the_runs_differed_in_before_the_save_is_not_judged_across_them(self):
        apart = change(STATE, 'character', 'skill:8', {'progress': '180'})
        passed, lines = both(reloaded={'before': apart, 'at': apart, 'later': apart, 'final': apart})
        self.assertTrue(passed, lines)
        text = '\n'.join(lines)
        self.assertIn('NOT JUDGED character skill:8 (Athletics) progress: the runs differed before the save (straight '
                      '120, reloaded 180)', text)
        self.assertIn('1 not judged', lines[-1])
        # the same entry's other fields still are
        passed, lines = both(reloaded={'before': apart, 'at': apart, 'later': change(apart, 'character', 'skill:8',
                                                                                    {'v': '29'})})
        self.assertFalse(passed)
        self.assertIn('DIFF    later character skill:8 (Athletics) v: 30 straight, 29 reloaded', '\n'.join(lines))

    def test_a_missing_or_cut_list_fails_never_passes(self):
        s = {n: STATE for n in ('before', 'at', 'later', 'final')}
        allow, _ = se.load_allowances()
        passed, lines, _ = se.compare(run_log('azura', s), run_log('azura', {'before': STATE}), 'azura', allow)
        self.assertFalse(passed)
        self.assertIn('MISSING the reloaded run has no list azura-at: not reached', '\n'.join(lines))
        cut = run_log('azura', s).replace('dbg savecheck list azura-later: end, 15 entries',
                                          'dbg savecheck list azura-later: end, 16 entries')
        passed, lines, _ = se.compare(run_log('azura', s), cut, 'azura', allow)
        self.assertFalse(passed)
        self.assertIn('MISSING the reloaded run\'s list azura-later is cut: 15 entry lines read, its end line counts '
                      '16', '\n'.join(lines))
        # the end: required with --final, and one run without it fails either way
        passed, lines = both(final=False)
        self.assertTrue(passed)
        self.assertTrue(any(x.startswith('NOTE no azura-final in either run') for x in lines))
        passed, lines, _ = se.compare(run_log('azura', s, False), run_log('azura', s, False), 'azura', allow,
                                      final=True)
        self.assertFalse(passed)
        passed, lines, _ = se.compare(run_log('azura', s), run_log('azura', s, False), 'azura', allow)
        self.assertFalse(passed)
        self.assertIn('the reloaded run has no list azura-final and the straight run has', '\n'.join(lines))

    def test_the_command_line(self):
        d = Path(tempfile.mkdtemp(prefix='equiv-'))
        self.addCleanup(shutil.rmtree, d, True)
        s = {n: STATE for n in ('before', 'at', 'later', 'final')}
        (d / 'a.log').write_text(run_log('caius', s), encoding='latin-1')
        (d / 'b.log').write_text(run_log('caius', s), encoding='latin-1')
        (d / 'c.log').write_text(run_log('caius', dict(s, later=change(STATE, 'journal', 'index:C3_DestroyDagoth',
                                                                        {'v': '20'}))), encoding='latin-1')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(se.main(['compare', str(d / 'a.log'), str(d / 'b.log'), '--point', 'caius', '--final',
                                      '--json', str(d / 'found.json')]), 0)
            self.assertEqual(se.main(['compare', str(d / 'a.log'), str(d / 'c.log'), '--point', 'caius']), 1)
            self.assertEqual(se.main(['compare', str(d / 'a.log'), str(d / 'nothing.log'), '--point', 'caius']), 1)
            self.assertEqual(se.main(['snapshots', str(d / 'a.log')]), 0)
            self.assertEqual(se.main(['check']), 0)
        text = out.getvalue()
        self.assertIn('SAVE EQUIVALENCE RESULT PASS point caius', text)
        self.assertIn('SAVE EQUIVALENCE RESULT FAIL point caius: 1 difference (later 1)', text)
        self.assertEqual(text.count('SAVE EQUIVALENCE RESULT FAIL point caius: '), 2)
        self.assertIn('no console log there', text)
        self.assertIn('caius-final: 15 entries', text)
        self.assertEqual(json.loads((d / 'found.json').read_text(encoding='utf-8'))['passed'], True)


class Allowances(unittest.TestCase):
    def test_the_repo_file_passes_and_every_allowance_says_why(self):
        data = json.loads((ROOT / se.ALLOWANCES).read_text(encoding='utf-8'))
        self.assertEqual(se.allowance_problems(data), [])
        self.assertTrue(data['allow'])
        for a in data['allow']:
            self.assertGreaterEqual(len(a['reason'].split()), 8, a['id'])
        self.assertIn('save-equivalence.json', ml.LIBRARY_DOCS)
        self.assertIn(se.ALLOWANCES, json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))

    def refused(self, **change_):
        a = {'id': 'x-y', 'part': 'actors', 'key': 'here:*', 'fields': {'x': {'within': 10}}, 'stages': ['load'],
             'reason': 'a reason that says in a sentence why the game does it'}
        a.update(change_)
        a = {k: v for k, v in a.items() if v is not None}
        return se.allowance_problems({'schema': se.SCHEMA, 'about': 'x' * 50, 'allow': [a]})

    def test_an_allowance_that_takes_a_whole_part_or_entry_is_refused(self):
        self.assertEqual(self.refused(), [])
        self.assertTrue(self.refused(part='*'))                       # every part
        self.assertTrue(self.refused(key='*'))                        # every entry of a part
        self.assertTrue(self.refused(key='here:*', fields={f: {'within': 9999} for f in se.FORMS['actors']['here']}))
        self.assertTrue(self.refused(key='here:*', fields={'x': {'any': True}}))    # any with a pattern
        self.assertTrue(self.refused(part='journal', key='index:*', fields={'v': {'within': 1}}))   # quests by name
        self.assertTrue(self.refused(part='globals', key='global:*', fields={'f': {'within': 1}}))
        self.assertTrue(self.refused(part='inventory', key='item:gold_001',
                                     fields={f: {'any': True} for f in se.FORMS['inventory']['item']}))
        self.assertTrue(self.refused(part='locals', key='*:*:*', fields={'b': {'float_within': 1}}))
        self.assertEqual(self.refused(part='locals', key='*:timerscript:*', fields={'b': {'float_within': 1}}), [])
        self.assertTrue(self.refused(fields={'x': {'float_within': 1}}))   # bits are a local's
        self.assertTrue(self.refused(fields={'mana': {'within': 1}}))      # no such field
        self.assertTrue(self.refused(reason='because'))
        self.assertTrue(self.refused(reason=None))
        self.assertTrue(self.refused(stages=['load', 'sometime']))
        self.assertTrue(self.refused(presence={'field': 'x'}))
        self.assertEqual(se.allowance_problems({'schema': se.SCHEMA, 'about': 'x' * 50, 'allow': [
            {'id': 'a', 'part': 'clock', 'key': 'now', 'fields': {'minutes': {'within': 5}}, 'stages': ['load'],
             'reason': 'the clock runs on while the lists are printed'}] * 2})[0], 'allow a: the id twice')


EQUIV = ('equiv_point', 'equiv_point_straight', 'equiv_point_reload', 'equiv_final', 'equiv_final_list')


def rung(*steps):
    return ['#% macro 1', '#% what: A rung with an equivalence point, a test of the harness', '#% feature: saves',
            '#% register: none', '#% kind: full-gameplay', '#% level: A', '#% shortcuts: none', '#% start: in-play',
            '#% place: anywhere', '#% expect: in-play', '#% budget: 60', '#% last-pass: unrecorded', '#% end'] + \
        list(steps)


class Harness(unittest.TestCase):
    def library(self, steps):
        d = Path(tempfile.mkdtemp(prefix='macros-'))
        self.addCleanup(shutil.rmtree, d, True)
        for name in EQUIV:
            (d / 'mechanics/saves').mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / 'tests/macros/mechanics/saves' / (name + '.awdbg'),
                            d / 'mechanics/saves' / (name + '.awdbg'))
        (d / 'smoke').mkdir()
        (d / 'smoke/rung.awdbg').write_text('\n'.join(rung(*steps)) + '\n', encoding='utf-8', newline='\n')
        return ml.Library(ROOT, library=d)

    def test_a_session_with_equiv_runs_the_variant_under_the_point_s_own_name(self):
        lib = self.library(['waitfor loaded timeout 10', 'call mechanics/saves/equiv_point demo', 'echo macro test',
                            'call mechanics/saves/equiv_final demo'])
        self.assertEqual(lib.check(), [])
        plain, _ = lib.session_text('smoke/rung')
        self.assertIn('echo save equivalence point $1 off in this run', plain)
        self.assertNotIn('dbg savecheck list', plain)
        self.assertIn('script smoke/rung timeout 60', plain)
        for mode, body in (('straight', 'equiv_point_straight'), ('reload', 'equiv_point_reload')):
            text, _ = lib.session_text('smoke/rung', equiv=mode)
            lines = text.split('\n')
            at = lines.index(next(x for x in lines if x.startswith('awdbg mechanics/saves/equiv_point ')))
            want = (ROOT / 'tests/macros/mechanics/saves' / (body + '.awdbg')).read_text(encoding='utf-8')
            self.assertEqual(lines[at], 'awdbg mechanics/saves/equiv_point %d' % len(want.split('\n')[:-1]))
            self.assertEqual('\n'.join(lines[at + 1:at + 1 + len(want.split('\n')[:-1])]) + '\n', want)
            self.assertIn('dbg savecheck list $1-final', text)
            self.assertIn('# --equiv %s:' % mode, text)
            self.assertIn('script smoke/rung timeout %d' % (60 + ml.EQUIV_EXTRA), text)
            self.assertNotIn('awdbg mechanics/saves/%s ' % body, text)   # never under its own name
        self.assertIn('dbg savegame file equiv-$1', lib.session_text('smoke/rung', equiv='reload')[0])
        self.assertNotIn('dbg savegame', lib.session_text('smoke/rung', equiv='straight')[0])

    def test_an_entry_without_a_point_or_with_a_bad_one_is_refused(self):
        lib = self.library(['waitfor loaded timeout 10', 'echo macro test'])
        with self.assertRaises(ml.MacroError):
            lib.session_text('smoke/rung', equiv='reload')
        for steps, why in (
                (['call mechanics/saves/equiv_point Demo'], 'takes one LABEL'),
                (['call mechanics/saves/equiv_point a-label-far-too-long'], 'takes one LABEL'),
                (['call mechanics/saves/equiv_point a', 'call mechanics/saves/equiv_point b'], '2 calls of'),
                (['call mechanics/saves/equiv_final a', 'call mechanics/saves/equiv_point a'], 'ends no point'),
                (['call mechanics/saves/equiv_point a', 'call mechanics/saves/equiv_final b'], 'ends no point')):
            errs = self.library(['waitfor loaded timeout 10'] + steps).check()
            self.assertTrue(any(why in e for e in errs), (steps, errs))

    def test_the_check_judges_the_executor_s_parts_with_each_variant_in_place(self):
        """The executor's cut of 64 steps (aw_script.c fill_part) judged with each variant in place of the point.
        Since the recorder parts change (302bf84797) the game keeps a line wait with the plain command right before
        it, so a command and its wait across the cut are one part and pass; a wait after a wait across the cut is a
        real split, and is refused for the form that puts the cut there only."""
        # the reload variant's 14 steps from step 2 put the command at step 64 and its wait at 65: fill_part moves the
        # command into the next part with its wait, as the library's cut does, so nothing is refused
        kept = ['waitfor loaded timeout 10', 'call mechanics/saves/equiv_point demo'] + \
            ['echo pad %d' % i for i in range(48)] + \
            ['dbg quest A1_1_FindSpymaster', 'waitfor line "stage 1 now" timeout 10'] + \
            ['echo tail %d' % i for i in range(5)]
        self.assertEqual(self.library(kept).check(), [])
        # one pad fewer and a second wait: in the reload form the command is step 63, its wait 64 and the next wait 65,
        # a wait after a wait across the cut; the plain point's 1 step and the straight variant's 8 keep all three in
        # the first part
        split = ['waitfor loaded timeout 10', 'call mechanics/saves/equiv_point demo'] + \
            ['echo pad %d' % i for i in range(47)] + \
            ['dbg quest A1_1_FindSpymaster', 'waitfor line "quest set" timeout 10',
             'waitfor line "stage 1 now" timeout 1'] + \
            ['echo tail %d' % i for i in range(5)]
        errs = self.library(split).check()
        self.assertTrue(errs)
        self.assertTrue(all('(with --equiv reload, the variants in place of the point)' in e for e in errs), errs)
        self.assertIn('opens a part of its own', errs[0])

    def test_the_wired_rungs_pass_in_both_forms(self):
        lib = ml.Library(ROOT)
        for name, label in (('quests/main/opening_restart_to_seyda', 'released'),
                            ('quests/main/opening_seyda_to_caius', 'caius'),
                            ('quests/main/from_heart_to_the_end', 'azura')):
            e = lib.get(name)
            found, errs = lib.equiv_points(e)
            self.assertEqual(errs, [], name)
            self.assertEqual(sorted((n, l) for n, l, _ in found), [(ml.EQUIV_FINAL, label), (ml.EQUIV_POINT, label)])
            self.assertEqual(lib.equiv_problems(e), [], name)
        smoke = (ROOT / 'tools/engine_smoke.py').read_text(encoding='utf-8')
        self.assertIn("ap.add_argument('--equiv', choices=('straight', 'reload')", smoke)
        self.assertIn('lib.session_text(args.macro, saves=args.saves_in, equiv=args.equiv)', smoke)


if __name__ == '__main__':
    unittest.main()
