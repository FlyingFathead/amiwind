# SPDX-License-Identifier: GPL-3.0-only
"""tools/failure_clip.py, the failure clips of a test session (RUN-FAILURE-CLIP-AUTO-77; docs/FAILURE_CLIPS.md).

A made-up console of each kind (a step tried again until it gives up, a wait that timed out, a script with no batch
lines) gives the failing step's first stall and not an earlier one of another step, its place, its target and tries.
The clock maps a console line to its time through the step records and the clock samples. With ffmpeg, the clips are
cut from a generated whole-run video whose brightness counts the seconds, so a frame of a clip shows which second of
the run it is: the first stall's and the final failure's moments land where the notice says. The probe's own lines run
in a shell with an ffmpeg test pattern for the screen: the watcher keeps the first stall's window apart, the rolling
buffer is closed after the failure, and the cut makes both clips from the buffer and its kept window. Fails on a tool
that picks the first stall of another step, cuts at the wrong second or writes no notice."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import engine_smoke  # noqa: E402
import failure_clip as fc  # noqa: E402

HAVE_FFMPEG = bool(shutil.which('ffmpeg'))
RATE = 20   # the test videos' brightness rises RATE levels a second (geq), so a frame tells its second

MACRO = '''#% title: A test walk
#% register: none
#% todo: TEST-WALK-ITEM-77, TEST-OTHER-ITEM-77
#% start: save test_start from quests/test/start
#% end
echo ladder road: leg 2 of 3, the bridge, cell 1,1
call quests/test/seg_point 0 0 0
call quests/test/seg_point 100 200 300
call quests/test/seg_point 110 210 310
'''
WHERE = 'at map testmap, Exterior, cell 1,1 (Test Region), local %s, global %s, facing %s P:%d'
UNTIL = [
    'batch b1 accepted: 20 steps, on error stop',                                                          # 1
    'batch b1 step 1/20 completed in 0.000 s: echo ladder road: leg 2 of 3, the bridge, cell 1,1 at quests/test/walk.awdbg:6',
    'ladder road : leg 2 of 3, the bridge, cell 1,1',                                                      # 3
    'batch b1 step 2/20 completed in 0.000 s: end (false after try 1 of 4, again: map testmap) at quests/test/walk.awdbg:7',
    'goto: done: reached:  (walked 10 units in 1 s); ' + WHERE % ('10 20 30', '8202 8212 30', 'N 000', 0),  # 5
    'batch b1 step 3/20 completed in 1.000 s: waitfor line "goto: done" timeout 300 (map testmap) at quests/test/walk.awdbg:7',
    'batch b1 step 4/20 completed in 0.000 s: until line "goto: done: reached" tries 2 (up to 2 tries) at quests/test/walk.awdbg:8',
    'batch b1 step 5/20 completed in 0.000 s: dbg goto point 100 200 300 run path at quests/test/walk.awdbg:8',  # 8
    'goto: no nearer for a second and a half, in the way: a rock (stall 1 of 8); '
    + WHERE % ('50 60 70', '8242 8252 70', 'E 090', 0),                                                      # 9
    'goto: path: local plan 3 (a stalled walk), lattice 48 by 48: no way, 0 route points',                 # 10
    'goto: done: failed: blocked:  no way to it; ' + WHERE % ('51 61 71', '8243 8253 71', 'E 091', -5),     # 11
    'batch b1 step 6/20 completed in 2.000 s: waitfor line "goto: done" timeout 300 (map testmap) at quests/test/walk.awdbg:8',
    'batch b1 step 7/20 completed in 0.000 s: end (false after try 1 of 2, again: map testmap) at quests/test/walk.awdbg:8',
    'batch b1 step 5/20 completed in 0.000 s: try 2/2: dbg goto point 100 200 300 run path at quests/test/walk.awdbg:8',
    'goto: done: failed: blocked:  no way to it; ' + WHERE % ('52 62 72', '8244 8254 72', 'E 092', -5),     # 15
    'batch b1 step 6/20 completed in 0.100 s: try 2/2: waitfor line "goto: done" timeout 300 (map testmap) at quests/test/walk.awdbg:8',
    'batch b1 step 7/20 failed in 0.000 s: try 2/2: end (until line "goto: done: reached" tries 2: not true after 2 tries: '
    'map testmap, scene testmap, screen game, in play) at quests/test/walk.awdbg:8',                        # 17
    'batch b1 step 8/20 not-run: dbg goto point 110 210 310 run path',
    'batch b1 done: failed (6 completed, 1 failed, 0 timed-out, 0 hang, 0 cancelled, 13 not-run, 0 skipped) in 9.000 s',
    'dbgscript quests/test/walk.awdbg done: failed (step 7 of 20)',                                        # 20
]
WAITFOR = [
    'batch b2 accepted: 5 steps, on error stop',
    'batch b2 step 1/5 completed in 0.000 s: dbg goto point 5 6 7 run path at quests/test/w2.awdbg:3',
    'goto: no nearer for a second and a half, in the way: a door (stall 1 of 8); '
    + WHERE % ('1 2 3', '8193 8194 3', 'S 180', 0),                                                         # 3
    'batch b2 step 2/5 completed in 0.000 s: dbg goto point 8 9 10 run path at quests/test/w2.awdbg:5',
    'goto: no nearer for a second and a half, in the way: a table (stall 1 of 8); '
    + WHERE % ('4 5 6', '8196 8197 6', 'W 270', 0),                                                         # 5
    'goto: no nearer for a second and a half, in the way: a table (stall 2 of 8); '
    + WHERE % ('4 5 6', '8196 8197 6', 'W 271', 0),                                                         # 6
    'batch b2 step 3/5 timed-out in 30.000 s: waitfor line "goto: done: reached" timeout 30 at quests/test/w2.awdbg:6',
    'batch b2 done: timed-out (2 completed, 0 failed, 1 timed-out) in 30.000 s',
]
NOBATCH = [
    'goto: no nearer for a second and a half, in the way: a crate (stall 1 of 8); '
    + WHERE % ('1 1 1', '8193 8193 1', 'N 001', 0),
    'goto: done: reached:  (walked 99 units in 3 s); ' + WHERE % ('2 2 2', '8194 8194 2', 'N 002', 0),
    'goto: no nearer for a second and a half, in the way: a wall (stall 1 of 8); '
    + 'at map inn, Interior, cell "Test Inn, Cellar", local 3 3 3, global not known here, facing SW 225 P:10',   # 3
    'goto: no nearer for a second and a half, in the way: a wall (stall 2 of 8); '
    + 'at map inn, Interior, cell "Test Inn, Cellar", local 3 3 4, global not known here, facing SW 226 P:10',
    'goto: done: failed: not reached: 40 away; at map inn, Interior, cell "Test Inn, Cellar", local 3 3 5, '
    'global not known here, facing SW 227 P:10',
    'dbgscript quests/test/inn.awdbg done: failed (goto not reached)',                                     # 6
]


def read(lines):
    r = fc.Reader()
    for line in lines:
        r.feed(line)
    return r


def make_run(tmp, console, macro=None, name='quests/test/walk.awdbg'):
    run = Path(tmp, 'run')
    (run / 'awctl' / 'awdbg' / Path(name).parent).mkdir(parents=True, exist_ok=True)
    (run / 'logs').mkdir(exist_ok=True)
    (run / 'shots').mkdir(exist_ok=True)
    (run / 'awctl' / 'console.log').write_text('\n'.join(console) + '\n', encoding='latin-1', newline='\n')
    if macro:
        (run / 'awctl' / 'awdbg' / name).write_text(macro, encoding='utf-8', newline='\n')
    return run


def counting_video(path, seconds, size='64x48'):
    """A video whose brightness is RATE x its time (mod 256): a frame says its second."""
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-nostdin', '-y', '-f', 'lavfi', '-i',
                    "nullsrc=s=%s:r=10:d=%g,geq=lum='mod(T*%d,256)':cb=128:cr=128" % (size, seconds, RATE),
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-g', '10',
                    str(path)], check=True, capture_output=True, timeout=120)


def brightness(path, at):
    """The mean brightness of the frame of PATH at AT seconds (the Y plane of the decoded frame)."""
    w, h = (int(v) for v in (fc.probe(path)['width'], fc.probe(path)['height']))
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-nostdin', '-ss', '%.3f' % at, '-i', str(path), '-frames:v', '1',
                          '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], check=True, capture_output=True, timeout=60).stdout
    y = raw[:w * h]
    return sum(y) / float(len(y))


class Console(unittest.TestCase):
    def test_a_step_tried_again_until_it_gives_up(self):
        r = read(UNTIL)
        f = r.failure()
        self.assertEqual(f['step']['line'], 17)
        self.assertEqual(f['step']['loc'], 'quests/test/walk.awdbg:8')
        self.assertEqual(f['final_line'], 17)
        self.assertEqual(f['end']['line'], 19)                  # the batch's end comes before the script's
        self.assertEqual(f['boundary'], 6)                       # the last line of another macro line
        self.assertEqual(f['first']['line'], 9)                  # not line 4: a retry of the step before
        self.assertEqual(f['first']['kind'], 'stall')
        # the live reading agrees: line 9 is the first stall of its stretch, line 4 that of the one before
        self.assertIn(9, [x['line'] for x in r.firsts.values()])
        self.assertIn(4, [x['line'] for x in r.firsts.values()])
        self.assertEqual(r.legs, [(3, 2, 3, 'leg 2 of 3, the bridge, cell 1,1')])
        self.assertEqual(r.goto_points[-1], (14, [100, 200, 300]))

    def test_a_wait_that_timed_out(self):
        f = read(WAITFOR).failure()
        self.assertEqual(f['step']['state'], 'timed-out')
        self.assertEqual(f['boundary'], 4)                       # the goto of line :5 before the wait of :6
        self.assertEqual(f['first']['line'], 5)                  # not line 3 (the step before) nor 6 (the second)

    def test_a_script_with_no_batch_lines(self):
        r = read(NOBATCH)
        f = r.failure()
        self.assertIsNone(f['step'])
        self.assertEqual(f['final_line'], 6)
        self.assertEqual(f['boundary'], 2)                       # the goto that reached its point
        self.assertEqual(f['first']['line'], 3)
        self.assertEqual(r.goto_ends, [(5, 'not reached')])
        self.assertEqual([n for n, k, t in r.stalls], [1, 3, 4, 5])

    def test_place_lines(self):
        p = fc.place_of(UNTIL[8])
        self.assertEqual(p, {'map': 'testmap', 'type': 'Exterior', 'cell': '1,1', 'region': 'Test Region',
                             'local': [50, 60, 70], 'global': [8242, 8252, 70], 'compass': 'E', 'facing': 90, 'tilt': 0})
        q = fc.place_of(NOBATCH[2])
        self.assertEqual((q['type'], q['cell'], q['global'], q['facing'], q['tilt']),
                         ('Interior', 'Test Inn, Cellar', None, 225, 10))
        self.assertIsNone(fc.place_of('goto: done: reached: nowhere'))

    def test_lines_split_at_line_feeds_only(self):
        self.assertEqual(fc.split_lines('a\x1cb\nc\r\nd\n'), ['a\x1cb', 'c', 'd'])


class Clock(unittest.TestCase):
    def test_a_console_line_s_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(tmp, UNTIL)
            # the steps' realtime: step 5 at 10.0, step 6 (took 2 s) at 13.0; the clock: realtime 0 = 1000000.0
            trace = ['awx1 b1 1/20 completed t=1.000 f=1 took=0.000 | x', 'awx1 b1 2/20 completed t=2.000 f=2 took=0.000 | x',
                     'awx1 b1 3/20 completed t=4.000 f=3 took=1.000 | x', 'awx1 b1 4/20 completed t=9.000 f=4 took=0.000 | x',
                     'awx1 b1 5/20 completed t=10.000 f=5 took=0.000 | x', 'awx1 b1 6/20 completed t=13.000 f=6 took=2.000 | x',
                     'awx1 b1 7/20 completed t=13.500 f=7 took=0.000 | x', 'awx1 b1 5/20 completed t=14.000 f=8 took=0.000 | x',
                     'awx1 b1 6/20 completed t=15.000 f=9 took=0.100 | x', 'awx1 b1 7/20 failed t=15.500 f=10 took=0.000 | x']
            (run / 'awctl' / 'exec-trace.txt').write_text('\n'.join(trace) + '\n', encoding='utf-8')
            (run / 'logs' / 'clock.log').write_text('1000000.0 0.0 0 20 x game 1 1\n1000020.0 20.0 0 20 x game 1 1\n',
                                                    encoding='utf-8')
            r = read(UNTIL)
            c = fc.Clock(run, r)
            t, give = c.line(17)
            self.assertAlmostEqual(t, 1000015.5)
            self.assertLess(give, 0.2)
            t, give = c.line(9)                                   # between step 5 (line 8) and step 6 (line 12)
            self.assertTrue(1000011.0 <= t <= 1000013.0, t)       # within step 6's own 2 s, never before them
            self.assertGreater(give, 0.5)
        self.assertEqual(fc.day_epoch('00:00:05', 86400 * 10 - 3), 86400 * 10 + 5)   # past midnight: the next day
        self.assertEqual(fc.day_epoch('23:59:58', 86400 * 10 + 3), 86400 * 10 - 2)


class Notice(unittest.TestCase):
    def test_the_notice_and_its_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(tmp, UNTIL, MACRO)
            (run / fc.RETRY).write_text(json.dumps({'format': 'aw-retry-options', 'options': [
                {'id': 'bridge', 'label': 'the bridge', 'play': 'quests/test/start', 'save': 'test_start',
                 'path': '/somewhere/else'},
                {'id': '../bad', 'label': 'refused'}]}), encoding='utf-8')
            n = fc.run_cut(run, 'FAIL script quests/test/walk', run_id='walk-1', tools=tmp)
            text = (run / fc.NOTICE_TEXT).read_text(encoding='utf-8')
            again = json.loads((run / fc.NOTICE).read_text(encoding='utf-8'))
        self.assertEqual(again, n)
        self.assertEqual(n['format'], 'aw-failure-notice')
        self.assertEqual(n['item'], {'id': 'TEST-WALK-ITEM-77', 'register': [],
                                     'todo': ['TEST-WALK-ITEM-77', 'TEST-OTHER-ITEM-77']})
        self.assertEqual(n['macro']['name'], 'quests/test/walk')
        self.assertEqual((n['leg']['n'], n['leg']['of'], n['point']), (2, 3, {'n': 2, 'of': 3}))
        self.assertEqual(n['target'], {'global': [100, 200, 300]})
        self.assertEqual((n['previous'], n['rise']), ({'global': [0, 0, 0]}, 300))
        self.assertEqual(n['last']['local'], [52, 62, 72])
        self.assertEqual(n['last']['from'], 'console line 15')
        self.assertEqual(n['height_to_target'], 300 - 72)
        self.assertEqual(n['tries'], {'n': 2, 'of': 2})
        self.assertIn('in the way: a rock', n['what'])
        self.assertIn('blocked', n['what'])
        self.assertEqual(n['inspect'], 'http://localhost:8090/amiwind-toolkit/map.html?run=walk-1')
        self.assertEqual(n['retry'], [{'id': 'bridge', 'label': 'the bridge', 'play': 'quests/test/start',
                                       'save': 'test_start', 'how': None}])            # no path, no bad id
        self.assertIsNone(n['map_still'])
        self.assertIn('tools/game_map.py', n['map_still_why'])
        self.assertEqual(n['clips'], [])
        self.assertTrue(n['clips_why'])
        self.assertEqual(text.splitlines(), [
            'FAILED  TEST-WALK-ITEM-77',
            'A test walk, leg 2 of 3, waypoint 2 of 3: movement stalled (in the way: a rock); the walk ended: blocked',
            'Target 100 200 300, previous Z 0, rise +300; tries 2 of 2',
            'Map testmap, Exterior, cell 1,1, local 52 62 72, facing 92, tilt -5',
            '[no clip: %s] [no map still: the map drawing (tools/game_map.py) is not in this build]' % n['clips_why'],
            'Inspect route: http://localhost:8090/amiwind-toolkit/map.html?run=walk-1',
            "Console log: the run folder's awctl/console.log",
            "Retry from the bridge: the Toolkit run page's button"])

    def test_a_waitfor_s_target_and_an_interior(self):
        with tempfile.TemporaryDirectory() as tmp:
            n = fc.run_cut(make_run(tmp, WAITFOR, None, 'quests/test/w2.awdbg'), tools=tmp)
            self.assertEqual(n['target'], {'global': [8, 9, 10]})
            self.assertIsNone(n['point'])
            self.assertEqual(n['item']['id'], 'quests/test/w2')          # no macro file: its name
            self.assertIn('step 3 of 5', fc.notice_text(n))
        with tempfile.TemporaryDirectory() as tmp:
            n = fc.run_cut(make_run(tmp, NOBATCH, None, 'quests/test/inn.awdbg'), tools=tmp)
            self.assertEqual(n['last']['type'], 'Interior')
            self.assertIn('Map inn, Interior, cell "Test Inn, Cellar", local 3 3 5, facing 227, tilt 10',
                          fc.notice_text(n))
            self.assertIn('Retry: no saved part', fc.notice_text(n))

    def test_the_text_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(tmp, UNTIL, MACRO)
            fc.run_cut(run, tools=tmp)
            r = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'failure_clip.py'), 'text',
                                str(run / fc.NOTICE)], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, (run / fc.NOTICE_TEXT).read_text(encoding='utf-8'))

    def test_a_retry_s_own_line(self):
        n = {'item': {'id': 'X'}, 'retry': [{'id': 'm', 'label': 'Fort Moonmoth', 'how': 'macro_batch.py run B.json'},
                                            {'id': 'n', 'label': 'the start'}]}
        lines = fc.notice_text(n).splitlines()
        self.assertEqual(lines[-2:], ['Retry from Fort Moonmoth: macro_batch.py run B.json',
                                      "Retry from the start: the Toolkit run page's button"])


HEAD = '#% macro 1\n#% what: {what}\n#% title: {title}\n#% feature: quest-main\n#% register: none\n#% todo: none\n' \
       '#% kind: waypoint-assisted\n#% level: A\n#% shortcuts: waypoint\n#% start: {start}\n#% budget: 60\n' \
       '#% last-pass: unrecorded\n#% end\necho {title}\n'


class RetryPlan(unittest.TestCase):
    """The retry options of a run of a library entry: the entry again from its start, and every entry that starts
    from a save its run leaves (tools/macro_library.py's start row)."""

    def library(self, tmp):
        lib = Path(tmp) / 'lib'
        for name, title, start in (('quests/main/walk', 'Seyda to Caius', 'map seyda'),
                                   ('quests/main/from_moon', 'Fort Moonmoth on', 'save file moonmoth from quests/main/walk'),
                                   ('quests/guilds/from_orders', 'The orders on', 'save orders from quests/main/walk'),
                                   ('quests/main/later', 'Later still', 'save file later from quests/main/from_moon')):
            f = lib / (name + '.awdbg')
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(HEAD.format(what='a test entry', title=title, start=start), encoding='utf-8', newline='\n')
        return lib

    def test_the_parts_a_run_leaves(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = fc.plan_retries('quests/main/walk', root=ROOT, library=self.library(tmp))
        self.assertEqual(doc['format'], 'aw-retry-options')
        by = {o['id']: o for o in doc['options']}
        self.assertEqual([o['id'] for o in doc['options']],
                         ['quests.main.walk', 'quests.guilds.from_orders', 'quests.main.from_moon'])
        self.assertEqual(by['quests.main.walk'], {'id': 'quests.main.walk', 'label': 'the start of Seyda to Caius',
                                                  'play': 'quests/main/walk', 'how': "the Toolkit run page's button"})
        self.assertEqual((by['quests.main.from_moon']['saves'], by['quests.main.from_moon']['file'],
                          by['quests.main.from_moon']['label']), ('this-run', 'moonmoth', 'the save moonmoth (Fort Moonmoth on)'))
        self.assertNotIn('file', by['quests.guilds.from_orders'])          # the quicksave form names no file

    def test_a_part_again_from_the_save_it_started_from(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = self.library(tmp)
            r = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'failure_clip.py'), 'options',
                                'quests/main/from_moon', '--again-saves', '/runs/walk/saves', '--library', str(lib),
                                '--how', 'the batch again'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            doc = json.loads(r.stdout)
            bad = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'failure_clip.py'), 'options', 'quests/none',
                                  '--library', str(lib)], capture_output=True, text=True, timeout=120)
        again, later = doc['options']
        self.assertEqual((again['saves'], again['file'], again['save'], again['how']),
                         ('/runs/walk/saves', 'moonmoth', 'moonmoth', 'the batch again'))
        self.assertEqual((later['play'], later['saves']), ('quests/main/later', 'this-run'))
        self.assertEqual(bad.returncode, 2)
        self.assertIn('no library entry', json.loads(bad.stdout)['error'])


@unittest.skipUnless(HAVE_FFMPEG, 'ffmpeg is required')
class Clips(unittest.TestCase):
    def test_two_clips_from_the_whole_run_video_at_their_seconds(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(tmp, UNTIL, MACRO)
            counting_video(run / 'shots' / 'walk.mp4', 12)
            t0 = 2000000.0
            (run / fc.FOLDER).mkdir()
            fc.write_json(run / fc.FOLDER / fc.MOMENTS, {
                'format': 'aw-failure-moments', 'videos': {'walk': t0}, 'ring': {'off': 'test'},
                'first_stalls': [{'line': 9, 't': t0 + 3.0}], 'final': {'line': 17, 't': t0 + 9.0}})
            n = fc.run_cut(run, run_id='walk-1', before=2, after=1, tools=tmp)
            clips = {c['file']: c for c in n['clips']}
            self.assertEqual(set(clips), {fc.CLIP_FIRST, fc.CLIP_FINAL})
            for name, at in ((fc.CLIP_FIRST, 3.0), (fc.CLIP_FINAL, 9.0)):
                c = clips[name]
                self.assertEqual(c['probe']['codec'], 'h264')
                self.assertAlmostEqual(c['probe']['seconds'], 3.0, delta=0.25)
                self.assertAlmostEqual(c['at'][c['covers'][0]], 2.0, places=2)
                self.assertIsNone(c['short'])
                self.assertIn('whole-run video', c['source'])
                self.assertAlmostEqual(brightness(run / name, c['at'][c['covers'][0]]), at * RATE, delta=6)
            self.assertIn('[clip: first stall] [clip: final failure]', fc.notice_text(n))
            # the windows overlap with 5 s before: one clip covers both, and starts where the video does
            n = fc.run_cut(run, before=5, after=1, tools=tmp)
            self.assertEqual(len(n['clips']), 1)
            c = n['clips'][0]
            self.assertEqual((c['file'], c['covers']), (fc.CLIP_FINAL, ['first_stall', 'final']))
            self.assertIn('one clip covers both', c['note'])
            self.assertIn('first stall and final failure', fc.notice_text(n))
            # 9 s after the final failure: past the end of the 12 s video, said so
            n = fc.run_cut(run, before=1, after=9, tools=tmp)
            short = [c['short'] for c in n['clips'] if c['file'] == fc.CLIP_FINAL][0]
            self.assertIn('ends 6.0 s before', short)

    def test_the_times_from_the_step_records_without_the_watcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = make_run(tmp, UNTIL, MACRO)
            counting_video(run / 'shots' / 'walk.mp4', 12)
            t0 = 86400 * 20000 + 3600 * 10 + 60 * 5 + 7          # 10:05:07 UTC on a day
            (run / 'logs' / 'steps.log').write_text('10:05:06 cmd x\n10:05:07 rec walk\n', encoding='utf-8')
            # the clock samples: realtime 100.0 is t0 + 0.5, where the tool puts the video's start (the rec line's
            # second plus a half)
            (run / 'logs' / 'clock.log').write_text('%.1f 100.0 0 20 x game 1 1\n%.1f 120.0 0 20 x game 1 1\n' % (
                t0 + 0.5, t0 + 20.5), encoding='utf-8')
            # the failing step at realtime 109.0: 9.0 s into the video
            trace = ['awx1 b1 6/20 completed t=108.900 f=9 took=0.100 | x', 'awx1 b1 7/20 failed t=109.000 f=10 took=0.000 | x']
            (run / 'awctl' / 'exec-trace.txt').write_text('\n'.join(trace) + '\n', encoding='utf-8')
            n = fc.run_cut(run, before=2, after=1, tools=tmp)
            final = [c for c in n['clips'] if 'final' in c['covers']][0]
            self.assertEqual(n['moments']['final']['from'], 'the step records')
            self.assertEqual(final['times_good_to_s'], 1.0)      # the rec line's second
            self.assertAlmostEqual(brightness(run / fc.CLIP_FINAL, final['at']['final']), 9.0 * RATE, delta=6)


@unittest.skipUnless(HAVE_FFMPEG and shutil.which('sh'), 'ffmpeg and a POSIX shell are required')
class ProbeDryRun(unittest.TestCase):
    """The probe's clip lines (CLIPS_HEAD, fc_stop, fc_cut) in a shell: the screen an ffmpeg pattern whose brightness
    counts the seconds, the rolling buffer 5 segments of 1 s, a window of 2 s before and 1 s after. The first stall comes
    at about 1.5 s and the failure at about 8 s, so the buffer no longer holds the first stall's window when it closes:
    only the window kept apart does."""

    def test_the_buffer_the_kept_window_and_both_clips(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp, 'out')
            for d in ('logs', 'shots', 'awctl/awdbg/quests/test'):
                (r / d).mkdir(parents=True)
            shutil.copyfile(ROOT / 'tools' / 'failure_clip.py', r / 'failure_clip.py')
            (r / 'awctl' / 'awdbg' / 'quests' / 'test' / 'walk.awdbg').write_text(MACRO, encoding='utf-8')
            con = '$R/awctl/console.log'
            put = lambda lines: '\n'.join("printf '%%s\\n' '%s' >> %s" % (l.replace("'", "'\\''"), con)  # noqa: E731
                                          for l in lines)
            sh = '\n'.join([
                'R=%s; N=99' % r,
                'log(){ echo "$(date -u +%T) $*" >> $R/logs/steps.log; }',
                'alive(){ return 0; }',
                engine_smoke.CLIPS_HEAD,
                'w=0; while [ ! -s $R/failclip/ring/r00.ts ] && [ $w -lt 80 ]; do sleep 0.1; w=$((w+1)); done',
                put(UNTIL[:8]),
                'sleep 1.5', put(UNTIL[8:9]), 'date +%s.%N > $R/stall-written',
                'sleep 6.5', put(UNTIL[9:]), 'date +%s.%N > $R/failure-written',
                'w=0; while ! grep -q closed_why $R/failclip/moments.json && [ $w -lt 100 ]; do sleep 0.1; w=$((w+1)); done',
                'set -- "FAIL script quests/test/walk: dbgscript done: failed"',
                engine_smoke.CLIPS_STOP.rstrip('\n'),
                engine_smoke.CLIPS_CUT.rstrip('\n'),
            ]) + '\n'
            (r / 'dry.sh').write_text(sh, encoding='utf-8', newline='\n')
            env = dict(os.environ, RING='1', RING_TESTSRC="nullsrc=s=64x48:r=10,geq=lum='mod(T*%d\\,256)':cb=128:cr=128" % RATE,
                       FAILCLIP_WATCH_ARGS='--segment 1 --wrap 5 --before 2 --after 1',
                       FAILCLIP_CUT_ARGS='--before 2 --after 1')
            done = subprocess.run(['sh', str(r / 'dry.sh')], env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            watch_log = (r / 'failclip' / 'watch.log').read_text(encoding='utf-8')
            self.assertEqual(watch_log, '')
            moments = json.loads((r / 'failclip' / 'moments.json').read_text(encoding='utf-8'))
            keep = json.loads((r / 'failclip' / 'keep.json').read_text(encoding='utf-8'))
            n = json.loads((r / fc.NOTICE).read_text(encoding='utf-8'))
            steps = (r / 'logs' / 'steps.log').read_text(encoding='utf-8')
            t_stall = float((r / 'stall-written').read_text())
            t_fail = float((r / 'failure-written').read_text())
            t0 = moments['ring']['t0']
            ring = fc.ring_segments(r / 'failclip' / 'ring')
            clips = {c['file']: c for c in n['clips']}
            bright = {name: brightness(r / name, c['at'][c['covers'][0]]) for name, c in clips.items()}
        self.assertIn('failure clips: FAILURE CLIPS TEST-WALK-ITEM-77', steps)
        self.assertNotIn('smoke RESULT', steps)
        self.assertEqual(moments['stop']['result'], 'FAIL')
        self.assertIn('1 s after the failure', moments['ring']['closed_why'])
        self.assertEqual([f['line'] for f in moments['first_stalls']], [4, 9])
        self.assertEqual(keep['slots'][keep['newest']]['stall_line'], 9)
        self.assertGreater(ring[0][0] + t0, t_stall + 1)       # the buffer itself lost the first stall's window
        self.assertEqual(set(clips), {fc.CLIP_FIRST, fc.CLIP_FINAL})
        self.assertIn('kept apart', clips[fc.CLIP_FIRST]['source'])
        self.assertIn('rolling buffer', clips[fc.CLIP_FINAL]['source'])
        for name, written in ((fc.CLIP_FIRST, t_stall), (fc.CLIP_FINAL, t_fail)):
            self.assertEqual(clips[name]['probe']['codec'], 'h264')
            self.assertGreater(clips[name]['seconds'], 2.0)
            # the frame at the moment shows the second the line was written (0.25 s polling, 0.3 s the ring's start)
            self.assertAlmostEqual(bright[name], ((written - t0) * RATE) % 256, delta=0.7 * RATE)


class ProbeText(unittest.TestCase):
    def test_the_clip_lines_only_with_clips(self):
        self.assertEqual(engine_smoke.probe_text(), engine_smoke.PROBE)
        for word in ('failure_clip.py', 'fc_stop', 'fc_cut', 'RING_TESTSRC'):
            self.assertNotIn(word, engine_smoke.PROBE)
        text = engine_smoke.probe_text(clips=True)
        for part in (engine_smoke.CLIPS_HEAD, engine_smoke.CLIPS_STOP, engine_smoke.CLIPS_CUT):
            self.assertEqual(text.count(part), 1)
        # fc_stop right after finish's recstop, fc_cut after the console is copied and before the emulator is ended
        self.assertLess(text.index(engine_smoke._FINISH_START), text.index(engine_smoke.CLIPS_STOP))
        self.assertLess(text.index(engine_smoke._FINISH_SHOT), text.index(engine_smoke.CLIPS_CUT))
        self.assertLess(text.index(engine_smoke.CLIPS_CUT), text.index('log "smoke RESULT $1'))
        self.assertLess(text.index('Xvfb :$N'), text.index(engine_smoke.CLIPS_HEAD))
        both = engine_smoke.probe_text(live=True, watch=True, clips=True)
        self.assertLess(both.index(engine_smoke.CLIPS_CUT), both.index(engine_smoke.LIVE_FINISH))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_probes_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            for flags in ({'clips': True}, {'live': True, 'watch': True, 'clips': True}):
                probe = Path(tmp, 'probe.sh')
                probe.write_text(engine_smoke.probe_text(**flags), encoding='utf-8', newline='\n')
                result = subprocess.run(['sh', '-n', str(probe)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, (flags, result.stderr))

    def test_the_smoke_tool_s_flags(self):
        sys.path.insert(0, str(ROOT / 'tests'))
        import test_engine_smoke_live as live
        with tempfile.TemporaryDirectory() as tmp:
            calls, code, out = live.run_main(tmp)
            self.assertFalse((out / 'failure_clip.py').exists())
            self.assertNotIn('RING=1', live.run_call(calls))
            calls, code, out = live.run_main(tmp, '--failure-clips')
            self.assertEqual((out / 'probe.sh').read_text(encoding='utf-8'), engine_smoke.probe_text(clips=True))
            self.assertEqual((out / 'failure_clip.py').read_bytes(), (ROOT / 'tools' / 'failure_clip.py').read_bytes())
            self.assertNotIn('RING=1', live.run_call(calls))
            self.assertIn('FAILCLIP_RUN_ID=run-a', live.run_call(calls))
            calls, code, out = live.run_main(tmp, '--ring')
            self.assertEqual((out / 'probe.sh').read_text(encoding='utf-8'), engine_smoke.probe_text(clips=True))
            self.assertIn('RING=1', live.run_call(calls))


class Bounds(unittest.TestCase):
    def test_the_watch_command_refuses_a_ring_that_cannot_hold_the_window(self):
        for extra in (['--ring'], ['--ring', '--testsrc', 'x', '--wrap', '2'],
                      ['--ring', '--testsrc', 'x', '--segment', '5', '--wrap', '7']):
            r = subprocess.run([sys.executable, '-B', str(ROOT / 'tools' / 'failure_clip.py'), 'watch', '--run', '.']
                               + extra, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 2, extra)
        self.assertGreaterEqual(fc.WRAP * fc.SEGMENT_S, fc.BEFORE_S + fc.AFTER_S + 2 * fc.SEGMENT_S)


if __name__ == '__main__':
    unittest.main()
