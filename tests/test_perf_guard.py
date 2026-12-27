"""Perf guard (tools/perf_guard.py, docs/BUILD_PROFILE.md "Perf guard"): parallelization never regresses."""
import argparse
import contextlib
import datetime
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import perf_guard  # noqa: E402

TODAY = '2026-10-11'
# s of CPU per Vivec resident on a busy host with the fixed bake (RESIDENT-BAKE-VIVEC-COST-59): the 39 Vivec
# residents baked through the stage's own map on 3 processes with the v0.0.76-dev2 build's inputs, the old and the
# fixed code side by side on the same host, took 129.5 and 82.0 s of CPU per unit (0.633 of the old); the same
# share of the v0.0.76-dev2 build's 165.6 s is 104.9 s
FIXED_CPU = 104.9
POLICY = {'independent_units': {'Image: stair walk': 'maps'}, 'waivers': []}


def section(name, wall, cores, items=None, phase=False):
    row = {'name': name, 'wall': wall, 'cores_avg': cores, 'cpu': round(wall * cores, 1), 'min_depth': 0, 'calls': 1}
    if items is not None:
        row['items'] = items
    if phase:
        row['phase'] = True
    return row


def profile(run, sections, stage='image', jobs=24, busy=False, other=0.0, fingerprint='f1', busy_percent=50.0):
    host = {'cpus': 24, 'busy_percent': busy_percent, 'other_percent': other, 'host_busy': busy, 'samples': 9}
    return {'schema': 'amiwind-build-profile-v1', 'run': 'out/build/' + run, 'version': '0.0.36-dev5',
            'budget': jobs, 'started_at': '2026-10-11T10:00:00',
            'stages': [{'name': stage, 'status': 'passed', 'jobs': jobs, 'jobs_mean': jobs, 'fingerprint': fingerprint,
                        'host': host, 'sections': sections}]}


def records(prof):
    return perf_guard.baseline_records(prof, 'sha-' + perf_guard.run_name(prof), POLICY)


def judge(prof, baseline_profiles=(), policy=POLICY, today=TODAY, fixed=()):
    recs = [record for other in baseline_profiles for record in records(other)]
    return perf_guard.judge(prof, recs, policy, today, set(fixed))


def verdicts(result):
    return {row['section']: row['verdict'] for row in result['rows']}


class PerfGuardTests(unittest.TestCase):
    def test_a_serial_regression_of_a_parallel_section_fails(self):
        before = profile('old', [section('parallel map: walk', 900, 11.6, items=270)])
        now = profile('new', [section('parallel map: walk', 950, 1.1, items=132)])
        result = judge(now, [before])
        self.assertEqual(result['verdict'], 'failed')
        row = result['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.FAIL)
        self.assertEqual(row['baseline']['tier'], 'saturating')
        self.assertTrue(any(text.startswith('parallel -> serial') for text in row['reasons']), row['reasons'])

    def test_a_saturated_host_is_judged_on_cpu_per_unit_with_room_for_the_load(self):
        # PERF-GUARD-RESIDENT-BUSY-HOST-57: the v0.0.57-dev5 chim-town stages, host 92.9 % busy (this build's own
        # stages beside them), other work 22.4 %: the same 15 units 129 s, was 52 s, the same code; not a failure.
        # A busy host is judged on CPU per unit, with room for what the load adds against a quiet baseline.
        before = profile('old', [section('parallel map: build_resident', 52, 5.0, items=15)], stage='chim-town-balmora')
        now = profile('new', [section('parallel map: build_resident', 129, 4.67, items=15)], stage='chim-town-balmora',
                      other=22.4, busy_percent=92.9)
        row = judge(now, [before])['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
        self.assertTrue(any(r.startswith('basis: CPU per unit (busy host in this run,') for r in row['reasons']),
                        row['reasons'])
        # the same run on a quiet host is still judged on its time
        quiet = profile('new2', [section('parallel map: build_resident', 129, 4.67, items=15)], stage='chim-town-balmora')
        self.assertEqual(judge(quiet, [before])['rows'][0]['verdict'], perf_guard.FAIL)

    def test_fewer_cores_than_the_baseline_are_judged_on_cpu_per_unit(self):
        # PERF-GUARD-RESIDENT-BUSY-HOST-57: the chim-town build_resident rows ran on about half their baseline's cores
        # (beside the build's own stages and the gates) with less CPU, and failed on wall time in three builds.
        # Baseline v0.0.57-dev4: balmora 15 units 52 s, 536 s CPU; vivec_city 39 units 62 s, 1,270 s CPU.
        def town(run, stage, wall, cpu, units, held=None):
            # held: the cores the stage held (its share beside the build's other stages), default all 24
            return profile(run, [section('parallel map: build_resident', wall, round(cpu / wall, 2), items=units)],
                           stage=stage, jobs=held or 24)
        cases = [('chim-town-balmora', 52, 536, 15, [('rel', 86, 488), ('dev5', 129, 520), ('dev1', 101, 500)]),
                 ('chim-town-vivec_city', 62, 1270, 39, [('rel', 98, 1076), ('dev5', 147, 1200), ('dev1', 118, 1150)])]
        # the release figures are the measured ones; dev5's and dev1's CPU are taken at about the release's (their
        # run files hold the wall time only), the same code on fewer cores
        for stage, wall, cpu, units, builds in cases:
            before = town('dev4', stage, wall, cpu, units)
            for run, now_wall, now_cpu in builds:
                with self.subTest(stage=stage, run=run):
                    held = int(now_cpu / now_wall) + 1           # the share it held: about the cores it used
                    row = judge(town(run, stage, now_wall, now_cpu, units, held), [before])['rows'][0]
                    self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
                    self.assertTrue(any(r.startswith('basis: CPU per unit') for r in row['reasons']), row['reasons'])
            # a real slowdown: more CPU per unit (50 % more) on the fewer cores fails
            row = judge(town('slow', stage, wall * 3, cpu * 1.5, units, int(cpu * 1.5 / (wall * 3)) + 1),
                        [before])['rows'][0]
            self.assertEqual(row['verdict'], perf_guard.FAIL, row['reasons'])
            self.assertTrue(any(r.startswith('slower in CPU per unit') for r in row['reasons']), row['reasons'])
        # the same cores as the baseline: wall time, named so
        before = profile('old', [section('parallel map: bake', 100, 10.0, items=40)])
        row = judge(profile('new', [section('parallel map: bake', 102, 10.5, items=40)]), [before])['rows'][0]
        self.assertTrue(any(r.startswith('basis: wall time') for r in row['reasons']), row['reasons'])

    def test_the_same_work_staying_parallel_passes(self):
        before = profile('old', [section('parallel map: walk', 300, 11.6, items=270)])
        now = profile('new', [section('parallel map: walk', 310, 12.0, items=270)])
        self.assertEqual(verdicts(judge(now, [before])), {'parallel map: walk': perf_guard.OK})

    def test_different_work_is_not_compared(self):
        # fewer units than cores in the baseline: it could not fill the machine, so its cores say nothing here
        before = profile('old', [section('parallel map: walk', 40, 9.0, items=10)])
        now = profile('new', [section('parallel map: walk', 45, 1.2, items=500)])
        self.assertEqual(verdicts(judge(now, [before])), {'parallel map: walk': perf_guard.NO_BASELINE})
        # another stage or another section is other work too
        other = profile('old2', [section('parallel map: walk', 40, 12.0, items=500)], stage='chim')
        renamed = profile('old3', [section('parallel map: other', 40, 12.0, items=500)])
        self.assertEqual(verdicts(judge(now, [other, renamed])), {'parallel map: walk': perf_guard.NO_BASELINE})
        # time is compared only with the same units
        before = profile('old4', [section('parallel map: walk', 40, 12.0, items=400)])
        result = judge(profile('new2', [section('parallel map: walk', 400, 12.0, items=4000)]), [before])
        self.assertEqual(result['rows'][0]['verdict'], perf_guard.OK)
        self.assertIsNone(result['rows'][0]['baseline']['wall'])

    def test_a_write_is_never_judged_against_a_cache_take(self):
        """IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77: the v0.0.77-dev2 build's two partition writes (1m01s at 2.03 cores) were
        judged against a build whose two partitions were cache takes (38.5 s at 1.56 cores: a copy and its SHA-256
        each) and failed at +106 % CPU per unit. The ledger says which work a record was; the two never meet, in
        either direction, and a record without a work never meets a row with one."""
        name = 'parallel map: _layout_partition_task'

        def run(run_name, wall, cores, work):
            row = section(name, wall, cores, items=2)
            if work:
                row['work'] = work
            return profile(run_name, [row], fingerprint=run_name)
        take = run('take', 38.5, 1.56, 'cache take DH0; cache take DW0')
        write = run('write', 60.9, 2.03, 'write DH0; write DW0')
        # the v0.0.77-dev2 pairing: the writes judged against the takes failed; now there is no baseline
        result = judge(write, [take])
        self.assertIsNone(result['rows'][0]['baseline'], 'a write was judged against a cache take')
        self.assertEqual(result['rows'][0]['verdict'], perf_guard.NO_BASELINE)
        row = perf_guard.judged_sections(write)[0]
        self.assertIsNone(perf_guard.pick_baseline(row, records(take)))
        self.assertIsNone(perf_guard.pick_baseline(perf_guard.judged_sections(take)[0], records(write)))
        # the ledger says which work each record was
        self.assertEqual(records(take)[0]['work'], 'cache take DH0; cache take DW0')
        self.assertEqual(records(write)[0]['work'], 'write DH0; write DW0')
        self.assertEqual(row['work'], 'write DH0; write DW0')
        # a record written before the work was recorded (the dev2 baseline's own record) is no baseline of a write
        unnamed = run('unnamed', 38.5, 1.56, None)
        self.assertNotIn('work', records(unnamed)[0])
        self.assertIsNone(perf_guard.pick_baseline(row, records(unnamed)))
        # one partition taken, one written is other work again: only the same mix is compared
        mixed = run('mixed', 40.0, 1.5, 'cache take DW0; write DH0')
        self.assertIsNone(perf_guard.pick_baseline(row, records(mixed)))
        # the same work is compared as before: two writes against two writes
        later = run('later', 140.0, 2.0, 'write DH0; write DW0')
        base = perf_guard.pick_baseline(perf_guard.judged_sections(later)[0], records(write) + records(take))
        self.assertEqual(base['time_run'], perf_guard.run_name(write))
        self.assertEqual(judge(later, [write, take])['rows'][0]['verdict'], perf_guard.FAIL)

    def test_slower_with_the_same_units_fails(self):
        before = profile('old', [section('parallel map: bake', 100, 10.0, items=40)])
        result = judge(profile('new', [section('parallel map: bake', 200, 10.0, items=40)]), [before])
        self.assertEqual(result['rows'][0]['verdict'], perf_guard.FAIL)
        self.assertIn('slower with the same 40 units', ' '.join(result['rows'][0]['reasons']))
        # within the tolerance: fine
        result = judge(profile('new2', [section('parallel map: bake', 110, 10.0, items=40)]), [before])
        self.assertEqual(result['rows'][0]['verdict'], perf_guard.OK)

    def test_a_busy_host_is_marked_never_silently_compared(self):
        before = profile('old', [section('parallel map: bake', 100, 10.0, items=40)])
        # busy, and other work left fewer cores than the baseline used: the cores are not compared, the time is,
        # on CPU per unit
        busy = profile('new', [section('parallel map: bake', 200, 8.0, items=40)], busy=True, other=75.0)
        row = judge(busy, [before])['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
        self.assertTrue(any('cores not compared' in text for text in row['reasons']), row['reasons'])
        self.assertTrue(any(text.startswith('basis: CPU per unit (busy host') for text in row['reasons']))
        # a busy section whose time cannot be put on CPU per unit (no units): marked, not compared
        phase = [section('Image: drives', 100, 10.0, phase=True)]
        busy = profile('new4', [section('Image: drives', 200, 8.0, phase=True)], busy=True, other=75.0)
        row = judge(busy, [profile('old4', phase)])['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.BUSY, row['reasons'])
        self.assertTrue(any('time not compared: busy host in this run' in text for text in row['reasons']))
        # busy, but the section left most of its free cores idle: compared anyway, and said so
        idle = profile('new2', [section('parallel map: bake', 200, 1.0, items=40)], busy=True, other=50.0)
        row = judge(idle, [before])['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.FAIL)
        self.assertTrue(any('cores compared anyway' in text for text in row['reasons']))
        # a busy baseline is used only when no quiet one exists, and then marked; a quiet run is judged against it
        # on CPU per unit with the quiet tolerance (a quiet host never makes a unit costlier)
        busy_base = profile('old2', [section('parallel map: bake', 100, 10.0, items=40)], busy=True)
        row = judge(profile('new3', [section('parallel map: bake', 100, 10.0, items=40)]), [busy_base])['rows'][0]
        self.assertTrue(row['baseline']['busy'])
        self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
        self.assertTrue(any(text.startswith('basis: CPU per unit (busy host in the baseline,') for text in row['reasons']))
        row = judge(profile('new5', [section('parallel map: bake', 130, 10.0, items=40)]), [busy_base])['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.FAIL, row['reasons'])

    def test_the_town_resident_bake_on_a_busy_host_is_decided_on_cpu_per_unit(self):
        # RESIDENT-BAKE-VIVEC-COST-59, PERF-GUARD-RESIDENT-BUSY-HOST-57: every chim-town-vivec_city build of
        # v0.0.72 to v0.0.76-dev2 ran on a busy host and was marked BUSY HOST and passed, at 143 to 166 s of CPU per
        # resident. The ledger's figures (39 units, wall, cores), the newest last; then a build with the fixed bake
        # (FIXED_CPU s per unit on a busy host) and the old cost coming back.
        def town(run, wall, cores, started, busy=True):
            prof = profile(run, [section('parallel map: build_resident', wall, cores, items=39)],
                           stage='chim-town-vivec_city', jobs=12, busy=busy, other=33.9, busy_percent=70.1,
                           fingerprint=run)
            prof['started_at'] = started
            return prof
        ledger = [town('v0.0.72-dev2', 799.9, 6.98, '2026-12-04T10:20:52'),
                  town('v0.0.75-dev12', 722.1, 7.99, '2026-12-21T11:04:22'),
                  town('v0.0.76-dev2', 725.0, 8.91, '2026-12-22T23:07:10')]
        old_cost = (725.0, 8.91)                     # 165.6 s of CPU per unit
        fixed = (FIXED_CPU * 39 / 8.91, 8.91)
        # the first build with the fix: judged against the newest busy record (v0.0.76-dev2), faster, passes
        row = judge(town('fix', *fixed, '2026-12-24T10:00:00'), ledger)['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
        self.assertEqual(row['baseline']['time_run'], 'v0.0.76-dev2')
        self.assertTrue(any(r.startswith('basis: CPU per unit (busy host in this run and the baseline')
                            for r in row['reasons']), row['reasons'])
        # once it is the newest record, the old cost coming back fails on the same busy host, never marked BUSY
        ledger.append(town('fix', *fixed, '2026-12-24T10:00:00'))
        row = judge(town('regressed', *old_cost, '2026-12-25T10:00:00'), ledger)['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.FAIL, row['reasons'])
        self.assertEqual(row['baseline']['time_run'], 'fix')
        self.assertTrue(any(r.startswith('slower in CPU per unit with the same 39 units') for r in row['reasons']))
        # and a build at the fixed cost passes again
        row = judge(town('again', *fixed, '2026-12-25T10:00:00'), ledger)['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
        # the line itself (busy host in both: +50 %, a failure only above it): just under passes, just over fails
        for share, verdict in ((1.49, perf_guard.OK), (1.51, perf_guard.FAIL)):
            row = judge(town('edge', FIXED_CPU * share * 39 / 8.91, 8.91, '2026-12-25T10:00:00'), ledger)['rows'][0]
            self.assertEqual(row['verdict'], verdict, (share, row['reasons']))
        # the jump of v0.0.64-dev3 (18 s of CPU per unit on a quiet host, then 104 s on a busy one) fails against a
        # quiet baseline too, beyond the room a busy host gets
        quiet = town('v0.0.62-quiet', 50.8, 13.94, '2026-11-07T03:48:22', busy=False)
        row = judge(town('v0.0.64-dev3', 39 * 104 / 5.68, 5.68, '2026-11-10T12:50:57'), [quiet])['rows'][0]
        self.assertEqual(row['verdict'], perf_guard.FAIL, row['reasons'])

    def test_the_time_baseline_is_the_newest_comparable_record(self):
        # PERF-GUARD-RESIDENT-BASELINE-STALE-72: the median of every quiet record judged the town residents against
        # measurements seven weeks and many bake changes old (7.1 s of CPU per unit) and failed a build faster than
        # the recent ones. The time baseline is one record: of the newest RECENT_RUNS, the newest on a host as busy
        # as this run's, else the newest.
        def run(name, started, wall, busy):
            prof = profile(name, [section('parallel map: build_resident', wall, 8.0, items=39)],
                           stage='chim-town-vivec_city', busy=busy)
            prof['started_at'] = started
            return prof
        ledger = [run('oct-quiet', '2026-10-25T00:55:31', 39 * 7.1 / 8.0, False),
                  run('dec-a', '2026-12-04T10:20:52', 39 * 143.2 / 8.0, True),
                  run('dec-b', '2026-12-21T11:04:22', 39 * 147.9 / 8.0, True),
                  run('dec-c', '2026-12-22T23:07:10', 39 * 165.6 / 8.0, True)]
        quiet_now = run('quiet-now', '2026-12-23T10:00:00', 39 * 150.0 / 8.0, False)
        row = judge(quiet_now, ledger)['rows'][0]
        self.assertEqual(row['baseline']['time_run'], 'dec-c')     # not the October median
        self.assertEqual(row['verdict'], perf_guard.OK, row['reasons'])
        busy_now = run('busy-now', '2026-12-23T10:00:00', 39 * 150.0 / 8.0, True)
        self.assertEqual(judge(busy_now, ledger)['rows'][0]['baseline']['time_run'], 'dec-c')
        # among the newest records the one of the same load is taken: a quiet run against the newest quiet one
        ledger.append(run('quiet-recent', '2026-12-20T09:00:00', 39 * 100.0 / 8.0, False))
        row = judge(quiet_now, ledger)['rows'][0]
        self.assertEqual(row['baseline']['time_run'], 'quiet-recent')
        self.assertEqual(row['verdict'], perf_guard.FAIL, row['reasons'])   # 150 s, was 100 s on a quiet host
        self.assertTrue(any(r.startswith('slower') for r in row['reasons']), row['reasons'])
        # an exact record (the same stage inputs) is the time baseline before any same-units one, however old
        exact = run('exact-old', '2026-10-01T00:00:00', 39 * 150.0 / 8.0, False)
        exact['stages'][0]['fingerprint'] = 'same-inputs'
        now = run('now', '2026-12-23T12:00:00', 39 * 150.0 / 8.0, False)
        now['stages'][0]['fingerprint'] = 'same-inputs'
        row = judge(now, ledger + [exact])['rows'][0]
        self.assertEqual((row['baseline']['time_tier'], row['baseline']['time_run']), ('exact', 'exact-old'))

    def test_fix_now_without_a_baseline(self):
        now = profile('new', [section('parallel map: walk', 900, 1.7, items=132),
                              section('Image: stair walk', 905, 1.7, phase=True),
                              section('Image: drives', 120, 1.0, phase=True),
                              section('parallel map: pack', 90, 1.4, items=2)])
        result = judge(now)
        self.assertEqual(verdicts(result), {'parallel map: walk': perf_guard.FIX_NOW,
                                            'Image: stair walk': perf_guard.FIX_NOW,   # declared per-unit
                                            'Image: drives': perf_guard.NO_BASELINE,   # no independent units known
                                            'parallel map: pack': perf_guard.NO_BASELINE})  # 2 units, 1.4 cores
        self.assertEqual(result['failed'], 2)
        # under a minute is not a fix-now finding
        self.assertEqual(judge(profile('n2', [section('parallel map: walk', 50, 1.0, items=132)]))['failed'], 0)

    def test_waivers_are_visible_and_expire(self):
        waiver = {'id': 'BUILD-X-36', 'owner': 'stairs-rc1', 'stage': 'image',
                  'sections': ['Image: stair walk', 'parallel map: walk'], 'expires': '2026-10-14'}
        policy = dict(POLICY, waivers=[waiver])
        now = profile('new', [section('parallel map: walk', 900, 1.7, items=132)])
        result = judge(now, policy=policy)
        self.assertEqual((result['verdict'], result['waived']), ('passed', 1))
        self.assertIn('waived by BUILD-X-36 until 2026-10-14 (stairs-rc1)', ' '.join(result['rows'][0]['reasons']))
        self.assertIn('WAIVED', '\n'.join(perf_guard.table_lines(result)))
        expired = judge(now, policy=policy, today='2026-10-15')
        self.assertEqual(expired['verdict'], 'failed')
        self.assertIn('expired 2026-10-14', ' '.join(expired['rows'][0]['reasons']))
        fixed = judge(now, policy=policy, fixed={'BUILD-X-36'})
        self.assertEqual(fixed['verdict'], 'failed')
        self.assertIn('marked fixed', ' '.join(fixed['rows'][0]['reasons']))

    def test_the_table_ends_with_totals(self):
        lines = perf_guard.table_lines(judge(profile('new', [section('parallel map: a', 60, 10.0, items=30),
                                                             section('parallel map: b', 40, 4.0, items=8)])))
        body = [line for line in lines if not line.startswith('  ')]
        self.assertTrue(body[-1].startswith('TOTALS'), lines)
        self.assertIn('2 sections', body[-1])
        self.assertIn('38', body[-1])        # units
        self.assertIn('1m40s', body[-1])     # time
        self.assertIn('7.6 avg', body[-1])   # (600 + 160) / 100 cores

    def test_reused_stages_and_short_sections_are_not_judged(self):
        prof = profile('new', [section('parallel map: a', 20, 1.0, items=30), section('exec qbsp', 90, 1.0)])
        prof['stages'].append(dict(prof['stages'][0], name='chim', reused={'from': 'x'},
                                   sections=[section('parallel map: c', 900, 1.0, items=300)]))
        self.assertEqual(judge(prof)['rows'], [])

    def test_check_writes_the_run_files_and_records_only_passed_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            run = base / 'ws' / 'build' / 'run1'
            run.mkdir(parents=True)
            good = profile('run1', [section('parallel map: a', 300, 12.0, items=300)])
            (run / 'build-profile.json').write_text(json.dumps(good), encoding='utf-8')
            policy = base / 'policy.json'
            policy.write_text(json.dumps(POLICY), encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                result = perf_guard.check(run, policy=policy, record=True, today=TODAY)
            ledger = base / 'ws' / 'cache' / 'perf-guard' / 'baselines.jsonl'   # the build pool's cache
            self.assertEqual((result['verdict'], result['recorded']), ('passed', 1))
            self.assertTrue((run / 'perf-guard.json').is_file() and (run / 'perf-guard.txt').is_file())
            self.assertEqual(len(perf_guard.read_baselines(ledger)), 1)
            with contextlib.redirect_stdout(io.StringIO()):
                again = perf_guard.check(run, policy=policy, record=True, today=TODAY)
            self.assertEqual(again['recorded'], 0)          # the same profile SHA-256 is never added twice
            run2 = base / 'ws' / 'build' / 'run2'
            run2.mkdir()
            bad = profile('run2', [section('parallel map: a', 900, 1.0, items=300)])
            (run2 / 'build-profile.json').write_text(json.dumps(bad), encoding='utf-8')
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = perf_guard.main(['check', str(run2), '--policy', str(policy), '--record', '--today', TODAY,
                                        '--json'])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue().splitlines()[-1])['verdict'], 'failed')
            self.assertEqual(len(perf_guard.read_baselines(ledger)), 1)   # a failed run is never a baseline
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(perf_guard.main(['show', str(run2), '--json']), 1)
                self.assertEqual(perf_guard.main(['show', str(run), '--json']), 0)

    def test_build_ends_with_exit_3_when_the_guard_fails(self):
        import build
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'ws' / 'build' / 'run'
            run.mkdir(parents=True)
            (run / 'build-profile.json').write_text(json.dumps(
                profile('run', [section('parallel map: a', 900, 1.0, items=300)])), encoding='utf-8')
            args = argparse.Namespace(perf_guard='fail', perf_guard_baselines=Path(tmp) / 'b.jsonl', dry_run=False,
                                      no_profile=False)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(build.perf_guard_step(args, run), build.PERF_GUARD_EXIT)
            self.assertIn('PERF GUARD FAILED', out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build.perf_guard_step(argparse.Namespace(**dict(vars(args), perf_guard='warn')),
                                                       run), 0)
                self.assertEqual(build.perf_guard_step(argparse.Namespace(**dict(vars(args), dry_run=True)), run), 0)

    def test_the_policy_names_registered_bugs_owners_and_dates(self):
        policy = perf_guard.load_policy()
        bugs = {row['id'] for row in json.loads((ROOT / 'docs/bugs/bugs.json').read_text(encoding='utf-8'))}
        for waiver in policy['waivers']:
            self.assertIn(waiver['id'], bugs, waiver)
            self.assertTrue(waiver.get('owner') and waiver.get('reason') and waiver.get('sections'), waiver)
            since = datetime.date.fromisoformat(waiver['since'])
            expires = datetime.date.fromisoformat(waiver['expires'])
            self.assertLessEqual((expires - since).days, 14, 'a waiver is short-lived: %s' % waiver['id'])
        for name, unit in policy['independent_units'].items():
            self.assertTrue(isinstance(name, str) and isinstance(unit, str) and unit)


if __name__ == '__main__':
    unittest.main()
