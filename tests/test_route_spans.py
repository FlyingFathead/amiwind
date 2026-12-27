# SPDX-License-Identifier: GPL-3.0-only
"""The walked evidence span by span (tools/route_spans.py, GOTO-VALIDATED-ROUTE-RECOVERY-77): from the credit of one
point to the credit of the next, the footsteps a run's console log holds (the trail's rows and the goto lines' places),
matched to the saved route by its file, bytes and FNV-1a; a failure at point N keeps the spans up to N-1 and its failed
approach apart; a world seam whose handoff kept the place is continuous, a load, a jump, a lost stretch, a door or a
step of the session inside the walk is a break; a walk backwards gives reverse spans; the help a session declared marks
its spans assisted; a run read twice adds nothing. Synthetic runs in temporary folders only, never the game's."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'src', ROOT / 'tools'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import awpoint  # noqa: E402
import route_spans as S  # noqa: E402

POINTS = [(0, 0, 100), (500, 0, 100), (1000, 0, 100), (1500, 0, 100), (2000, 0, 100)]
WHERE = 'cell 0,0 (A Region), local 1 2 3'


def place(m, p):
    return 'at map %s, Exterior, %s, global %d %d %d, facing N 000 P:0' % (m, WHERE, p[0], p[1], p[2])


def awpoint_text(points):
    return '\n'.join(['AWPOINT 1', 'TITLE A road', 'EXTERIOR', 'FOLLOWGROUND on'] +
                     ['%d %d %d' % p for p in points]) + '\n'


class Walk:
    """A console log's lines for a walk of STEM, written step by step."""

    def __init__(self, stem, raw, a=1, b=None, n=None):
        self.t, self.map, self.lines = 0.0, 'seyda', []
        n = n or len(POINTS)
        b = b or n
        self.n = n
        self.lines.append('wmap: on,0.00,1.1.427 09:00,seyda,Exterior,"0,0",0,0,100,0,0,0,0,0,dbg writemap on x')
        self.lines.append('goto: route "A road": %d points from waypoints/%s.awpoint: points %d to %d of its %d (the '
                          'open world), by run, path; file %d bytes, fnv1a %08x' % (
                              abs(b - a) + 1, stem, a, b, n, len(raw), awpoint.fnv1a(raw)))

    def row(self, p, kind='point', dt=0.7):
        self.t += dt
        self.lines.append('wmap: %s,%.2f,1.1.427 09:00,%s,Exterior,"0,0",%d,%d,%d,0,0,0,0,0,' % (
            kind, self.t, self.map, p[0], p[1], p[2]))

    def go(self, a, b, step=250):
        """Rows from A toward B every STEP units, B itself not included"""
        d = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        k = int(d // step)
        for i in range(1, k + 1):
            f = i * step / d
            if f < 1:
                self.row((round(a[0] + f * (b[0] - a[0])), round(a[1] + f * (b[1] - a[1])), a[2]))

    def credit(self, k, p):
        self.lines.append('goto: waypoint: point %d of %d reached: point %d %d %d (waypoint %d of %d) (walked 1 units '
                          'in 1 s; 16 above it, GROUND); %s' % (k, self.n, p[0], p[1], p[2], k, self.n,
                                                                place(self.map, (p[0], p[1], p[2] + 16))))
        self.lines.append('goto: start: point (waypoint %d of %d)' % (k + 1, self.n))
        self.lines.append('goto: walk (running) to point (waypoint %d of %d) from map %s' % (k + 1, self.n, self.map))
        self.row(p, 'road-point', 0.1)

    def walk_points(self, ks):
        last = None
        for k in ks:
            p = POINTS[k - 1]
            if last is not None:
                self.go(last, p)
            self.credit(k, p)
            last = p
        return last

    def fail(self, k, at):
        self.lines.append('goto: done: failed: blocked: point %d %d %d (waypoint %d of %d) no way to it; %s' % (
            POINTS[k - 1] + (k, self.n, place(self.map, at))))
        self.lines.append('wmap: off,%.2f,1.1.427 09:00,%s,Exterior,"0,0",%d,%d,%d,0,0,0,0,0,off' % (
            self.t, self.map, at[0], at[1], at[2]))

    def reach(self, k):
        p = POINTS[k - 1]
        self.lines.append('goto: done: reached: point %d %d %d (waypoint %d of %d) (walked 1 units in 1 s; 2 above '
                          'it, WADING); %s' % (p + (k, self.n, place(self.map, p))))

    def text(self):
        return '\n'.join(self.lines) + '\n'


class Spans(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.saved = self.dir / 'saved'
        self.saved.mkdir()
        self.raw = awpoint_text(POINTS).encode()
        (self.saved / 'a_road.awpoint').write_bytes(self.raw)
        (self.saved / 'index.txt').write_text('# awpoint index v1\nr001\ta_road.awpoint\tA road\tHere\tThere\t\t\n',
                                              encoding='ascii', newline='\n')
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def run_folder(self, walk, script=(), report=None):
        self.n += 1
        run = self.dir / 'runs' / ('r%03d' % self.n)
        (run / 'logs').mkdir(parents=True)
        (run / 'logs' / 'console.log').write_text(walk.text(), encoding='latin-1', newline='\n')
        steps = ['until loaded 180', 'cmd dbg tp 0 0 164', 'until loaded 120'] + list(script) + [
            'cmd dbg writemap on a_road', 'mark', 'cmd dbg goto waypoint a_road run path', 'saw 1800 goto: done',
            'cmd dbg writemap off']
        (run / 'script.txt').write_text('\n'.join(steps) + '\n', encoding='latin-1', newline='\n')
        rep = report or {'job': 'routewalks', 'tag': 'r001', 'stamp_start': '2026-12-26 10:%02d' % self.n,
                         'image': 'ws8/build/2026_12_26_v0.0.77-dev2_full-v0.0.77-dev2_67e0a78/image',
                         'engine_sha256': 'ab' * 32}
        (run / 'SESSION-REPORT.json').write_text(json.dumps(rep), encoding='utf-8')
        return run

    def walks(self, *runs):
        return S.read_runs(self.saved, list(runs))

    def test_a_failure_at_point_n_keeps_the_spans_to_n_minus_1_and_its_approach_apart(self):
        w = Walk('a_road', self.raw)
        last = w.walk_points([1, 2, 3])
        w.go(last, (1200, 300, 100))
        w.fail(4, (1200, 300, 100))
        runs, walks, notes = self.walks(self.run_folder(w))
        self.assertEqual(len(walks), 1)
        x = walks[0]
        self.assertEqual((x['route'], x['revision'], x['outcome'], x['failed_point']), ('r001', 'current', 'failed', 4))
        self.assertEqual((x['credits'], x['eligible_through']), ([1, 2, 3], 3))
        self.assertEqual([(s['from'], s['to'], s['direction'], s['grade']) for s in x['spans']],
                         [(1, 2, 'forward', 'validated'), (2, 3, 'forward', 'validated')])
        self.assertEqual(x['spans'][0]['path'][0], [0, 0, 116])
        self.assertEqual(x['spans'][0]['path'][-1], [500, 0, 116])
        sp = x['spans'][0]
        self.assertEqual((sp['drawn'], sp['stood'], sp['surface'], sp['mode']),
                         ([500, 0, 100], [500, 0, 116], 'GROUND', ['running']))   # where he stood, apart from the hint
        self.assertLessEqual(x['spans'][0]['max_step'], 250)
        f = x['failed_approach']
        self.assertEqual((f['point'], f['from'], f['end']), (4, 3, [1200, 300, 100]))
        self.assertFalse(any(s['to'] == 4 for s in x['spans']))                       # never promoted
        self.assertEqual(runs[0]['build'], '2026_12_26_v0.0.77-dev2_full-v0.0.77-dev2_67e0a78')

    def test_a_passed_walk_credits_its_last_point_by_the_done_line(self):
        w = Walk('a_road', self.raw)
        last = w.walk_points([1, 2, 3, 4])
        w.go(last, POINTS[4])
        w.reach(5)
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual((x['outcome'], x['credits'], x['eligible_through']), ('reached', [1, 2, 3, 4, 5], 5))
        self.assertEqual([s['to'] for s in x['spans']], [2, 3, 4, 5])
        self.assertEqual((x['spans'][-1]['drawn'], x['spans'][-1]['surface']), ([2000, 0, 100], 'WADING'))
        self.assertIsNone(x['failed_approach'])

    def test_a_seam_the_handoff_kept_is_continuous_a_bare_load_is_not(self):
        for border, grade, why in ((True, 'validated', []), (False, 'uncertain', ['load'])):
            w = Walk('a_road', self.raw)
            w.walk_points([1, 2])
            w.row((750, 0, 100))
            w.lines.append('Loading AmiWind v0.0.77-dev2: vf0930...')
            w.map = 'vf0930'
            w.row((800, 0, 100), dt=5.0)
            if border:
                w.lines.append("goto: map border: seyda to vf0930 by the engine's handoff, the player's place kept "
                               "(40 from where he stood); the walk goes on from map vf0930, Exterior, %s, global 800 "
                               "0 100, facing N 000 P:0" % WHERE)
            w.credit(3, POINTS[2])
            w.fail(4, POINTS[2])
            x = self.walks(self.run_folder(w))[1][-1]
            self.assertEqual([(s['from'], s['to'], s['grade'], s['breaks']) for s in x['spans']],
                             [(1, 2, 'validated', []), (2, 3, grade, why)], border)

    def test_a_jump_a_lost_stretch_and_a_door_are_breaks(self):
        w = Walk('a_road', self.raw)
        w.walk_points([1])
        w.row((100, 0, 100))
        w.row((400, 0, 100))                                     # 300 apart: within one trail step and a half
        w.credit(2, POINTS[1])
        w.row((1050, 0, 100))                                    # 550 apart in 0.7 s: a jump
        w.credit(3, POINTS[2])
        w.row((1250, 0, 100), dt=9.0)                            # 250 moved over 9 s: nothing lost
        w.row((1500, 0, 100), dt=9.0)
        w.credit(4, POINTS[3])
        w.row((1750, 0, 100))
        w.lines.append('wmap: point,%.2f,1.1.427 09:00,room1,Interior,"A room",,,,10,20,30,0,0,' % (w.t + 1))
        w.lines.append('wmap: point,%.2f,1.1.427 09:00,seyda,Exterior,"0,0",1900,0,100,0,0,0,0,0,' % (w.t + 2))
        w.t += 2
        w.reach(5)
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual([(s['to'], s['breaks']) for s in x['spans']],
                         [(2, []), (3, ['jump']), (4, []), (5, ['transition'])])

    def test_rows_missing_while_he_moved_are_a_gap(self):
        w = Walk('a_road', self.raw)
        w.walk_points([1])
        w.row((250, 0, 100))
        w.row((500, 0, 100), dt=0.5)
        w.credit(2, POINTS[1])
        w.row((760, 0, 100))
        w.row((1000, 0, 100), dt=8.0)                            # 8 s and 240 moved: nothing lost
        w.credit(3, POINTS[2])
        w.fail(4, POINTS[2])
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual([s['breaks'] for s in x['spans']], [[], []])
        w = Walk('a_road', self.raw)
        w.walk_points([1, 2])
        w.lines.append('goto: path: local route walked toward it; %s' % place('seyda', (600, 0, 100)))
        w.row((1000, 0, 100), dt=8.0)                            # 400 since the last place said, over 8 s
        w.credit(3, POINTS[2])
        w.fail(4, POINTS[2])
        x = self.walks(self.run_folder(w))[1][-1]
        self.assertEqual([s['breaks'] for s in x['spans']], [[], ['gap']])

    def test_a_walk_backwards_gives_reverse_spans(self):
        w = Walk('a_road', self.raw, a=5, b=1)
        last = None
        for k in (5, 4, 3):
            p = POINTS[k - 1]
            if last:
                w.go(last, p)
            w.credit(k, p)
            last = p
        w.fail(2, last)
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual((x['direction'], x['eligible_through']), ('reverse', 3))
        self.assertEqual([(s['from'], s['to'], s['direction']) for s in x['spans']],
                         [(5, 4, 'reverse'), (4, 3, 'reverse')])

    def test_declared_help_marks_spans_assisted_a_step_inside_the_walk_breaks_them(self):
        w = Walk('a_road', self.raw)
        w.walk_points([1, 2, 3])
        w.fail(4, POINTS[2])
        x = self.walks(self.run_folder(w, script=['cmd dbg god on', 'cmd dbg fightallhostiles on 2048']))[1][0]
        self.assertEqual(x['help'], ['god mode', 'the fight helper'])
        self.assertEqual({s['grade'] for s in x['spans']}, {'assisted'})
        run = self.run_folder(w)
        steps = (run / 'script.txt').read_text(encoding='latin-1').replace(
            'cmd dbg goto waypoint a_road run path\n', 'cmd dbg goto waypoint a_road run path\ncmd dbg tp 9 9 9\n')
        (run / 'script.txt').write_text(steps, encoding='latin-1', newline='\n')
        x = self.walks(run)[1][0]
        self.assertEqual(x['interventions'], ['cmd dbg tp 9 9 9'])
        self.assertEqual({(s['grade'], tuple(s['breaks'])) for s in x['spans']}, {('uncertain', ('intervention',))})

    def test_another_revision_of_the_file_is_kept_apart(self):
        w = Walk('a_road', self.raw + b'# changed since\n')
        w.walk_points([1, 2])
        w.fail(3, POINTS[1])
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual(x['revision'], 'other')
        w = Walk('no_such_road', self.raw)
        w.walk_points([1, 2])
        w.fail(3, POINTS[1])
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual((x['route'], x['revision']), (None, 'unknown route'))

    def test_a_run_read_twice_adds_nothing(self):
        w = Walk('a_road', self.raw)
        w.walk_points([1, 2, 3])
        w.fail(4, POINTS[2])
        run = self.run_folder(w)
        copy = self.dir / 'elsewhere' / 'r001'
        shutil.copytree(run, copy)
        runs, walks, notes = self.walks(run, copy, run.parent)
        self.assertEqual(len(walks), 1)
        self.assertEqual(sum(1 for r in runs if r['duplicate_of']), 2)
        self.assertEqual(len(notes), 2)
        self.assertEqual(S.summary(walks)['r001']['validated'], 2)

    def test_a_failed_find_keeps_every_span(self):
        w = Walk('a_road', self.raw)
        last = w.walk_points([1, 2, 3, 4])
        w.go(last, POINTS[4])
        w.lines.append('goto: find: FAILED: no door ref 99 within reach')
        w.lines.append('goto: done: failed: the find: door ref 99 not found; %s' % place('seyda', POINTS[4]))
        x = self.walks(self.run_folder(w))[1][0]
        self.assertEqual((x['outcome'], x['find'], [s['to'] for s in x['spans']]), ('failed', 'failed', [2, 3, 4]))

    def test_the_command_line_writes_the_file_and_the_report(self):
        w = Walk('a_road', self.raw)
        w.walk_points([1, 2, 3])
        w.fail(4, POINTS[2])
        run = self.run_folder(w)
        out = self.dir / 'spans.json'
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(S.main([str(self.saved), str(run.parent), '--out', str(out)]), 0)
        d = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(d['format'], S.FORMAT)
        self.assertNotIn('path', d['walks'][0]['spans'][0])
        self.assertIn('2 span(s): 2 validated', buf.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(S.main([str(self.saved), str(self.dir / 'empty')]), 2)


if __name__ == '__main__':
    unittest.main()
