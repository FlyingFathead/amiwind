"""The benchmark result file (BENCH-RESULT-FILE-62): tools/bench_result.py reads what aw bench halloween writes."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
import bench_result as br  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'


def fixed_frames():
    """The fixed list of tests/aga_halloween_test.c: 600 frames of 0.2 s, five slow drawn frames, three disk frames."""
    times = [.2] * 600
    disk = [0.0] * 600
    for i, t in ((100, .4), (200, .5), (300, .6), (400, .8), (500, 1.0)):
        times[i] = t
    for i, t, d in ((11, 2.5, 2.3), (50, .7, .5), (599, .25, .01)):
        times[i], disk[i] = t, d
    return times, disk


def result_text(times, disk):
    """The file as the engine writes it (aw_halloween.c bench_write), its figures from the reader's own rule."""
    every = br.figures(times)
    drawing = br.figures(times, lambda i: not disk[i] > 0)
    waited = [i for i, d in enumerate(disk) if d > 0]
    worst = max(waited, key=lambda i: disk[i]) if waited else -1
    slowest = sorted(range(len(times)), key=lambda i: -times[i])[:br.SLOWEST]
    lines = [br.MAGIC, 'scene dagoth', 'build 0.0.62-dev1', 'title AmiWind v0.0.62-dev1 test', 'cpu 68040',
             'fast_ram_mb 32', 'settings screen 320x256 viewsize 100 fov 90 fog 1', 'step_s 0.100',
             'summary HALLOWEEN BENCH dagoth: avg %.1f fps, min %.1f, 1%% low %.1f, %d frames, %.1f s, Fast RAM 32 MB, '
             'CPU 68040, AmiWind v0.0.62-dev1 test' % (every['avg'], every['min'], every['low1'], every['frames'],
                                                       every['seconds'])]
    for key, f in (('all', every), ('drawing', drawing)):
        lines.append('%s frames %d seconds %.3f avg %.2f min %.2f low1 %.2f' % (key, f['frames'], f['seconds'],
                                                                                 f['avg'], f['min'], f['low1']))
    lines.append('disk frames %d ms %.2f worst_ms %.2f worst_frame %d lookups 14 reads 30' % (
        len(waited), sum(disk) * 1000, disk[worst] * 1000 if waited else 0, worst + 1))
    lines += ['slowest %d %.2f %.2f' % (i + 1, times[i] * 1000, disk[i] * 1000) for i in slowest]
    lines.append('times frame ms disk_ms')
    lines += ['%d %.2f %.2f' % (i + 1, t * 1000, d * 1000) for i, (t, d) in enumerate(zip(times, disk))]
    lines.append('end')
    return '\n'.join(lines) + '\n'


class Figures(unittest.TestCase):
    def test_the_same_figures_as_the_engine_test(self):
        # the numbers asserted in tests/aga_halloween_test.c for the same list
        times, disk = fixed_frames()
        every = br.figures(times)
        self.assertEqual(every['frames'], 600)
        self.assertAlmostEqual(every['seconds'], 125.15, places=6)
        self.assertAlmostEqual(every['avg'], 600 / 125.15, places=6)
        self.assertAlmostEqual(every['min'], .4, places=6)
        self.assertAlmostEqual(every['low1'], 6 / 6.1, places=6)
        drawing = br.figures(times, lambda i: not disk[i] > 0)
        self.assertEqual(drawing['frames'], 597)
        self.assertAlmostEqual(drawing['avg'], 597 / 121.7, places=6)
        self.assertAlmostEqual(drawing['min'], 1.0, places=6)
        self.assertAlmostEqual(drawing['low1'], 5 / 3.3, places=6)
        self.assertEqual(br.figures([])['frames'], 0)


class Reader(unittest.TestCase):
    def test_a_file_becomes_one_row(self):
        times, disk = fixed_frames()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'halloween-0.0.62-dev1-001.txt'
            path.write_text(result_text(times, disk), encoding='ascii', newline='\n')
            row = br.row_of(path, commit='abc1234', machine='Pi 4B, Amiberry')
            self.assertEqual((row['build'], row['commit'], row['scene'], row['cpu'], row['fast_ram_mb']),
                             ('0.0.62-dev1', 'abc1234', 'dagoth', '68040', 32))
            self.assertEqual(row['settings'], 'screen 320x256 viewsize 100 fov 90 fog 1')
            self.assertEqual(row['drawing']['frames'], 597)
            self.assertAlmostEqual(row['drawing']['avg'], 4.91, places=2)
            self.assertEqual(row['disk'], {'frames': 3, 'ms': 2810.0, 'worst_ms': 2300.0, 'worst_frame': 12,
                                           'lookups': 14, 'reads': 30})
            self.assertEqual([s['frame'] for s in row['slowest']], [12, 501, 401, 51, 301])
            self.assertNotIn('times_ms', row)
            self.assertEqual(len(br.row_of(path, frames=True)['times_ms']), 600)
            # added once: the same file again adds nothing
            target = Path(d) / 'rows.jsonl'
            self.assertEqual(len(br.append([row], target)), 1)
            self.assertEqual(br.append([row], target), [])
            self.assertEqual(json.loads(target.read_text().splitlines()[0])['sha256'], row['sha256'])
            self.assertEqual(br.main([str(path), '--commit', 'abc1234']), 0)

    def test_damaged_files_are_refused(self):
        times, disk = fixed_frames()
        good = result_text(times, disk)
        cases = {'not a benchmark result file': 'hello\n',
                 'cut short': good[:good.index('\n300 ')],
                 'expected frame 2': good.replace('\n2 200.00 0.00\n', '\n'),
                 'all avg': good.replace('all frames 600 seconds 125.150 avg 4.79', 'all frames 600 seconds 125.150 avg 9.79'),
                 'unknown line': good.replace('step_s 0.100', 'speed 0.100')}
        for said, text in cases.items():
            with self.subTest(said), self.assertRaisesRegex(ValueError, said):
                br.parse(text)

    def test_the_engine_writes_what_the_reader_reads(self):
        # every line the reader takes is one the engine writes, in the same words (aw_halloween.c bench_write)
        engine = (SRC / 'aw_halloween.c').read_text(encoding='utf-8')
        body = engine[engine.index('static int bench_write('):]
        body = body[:body.index('\n}\n')]
        written = re.findall(r'put_line\(f,"([a-z_0-9A-Z]+)', body)
        self.assertEqual(written, ['AWBENCH1', 'scene', 'build', 'title', 'cpu', 'fast_ram_mb', 'settings', 'step_s',
                                   'summary', 'all', 'drawing', 'disk', 'slowest', 'times', 'end'])
        self.assertIn('put_line(f,"' + br.MAGIC + '\\n")', body)
        for words in ('all frames %d seconds %.3f avg %.2f min %.2f low1 %.2f',
                      'drawing frames %d seconds %.3f avg %.2f min %.2f low1 %.2f',
                      'disk frames %d ms %.2f worst_ms %.2f worst_frame %d lookups %lu reads %lu',
                      'slowest %d %.2f %.2f', '%d %.2f %.2f'):
            self.assertIn('"' + words + '\\n"', body)
        header = (SRC / 'aw_halloween.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_HW_BENCH_SLOWEST\t\t%d' % br.SLOWEST, header)
        self.assertIn('#define AW_HW_BENCH_FOLDER\t\t"bench"', header)


# BENCH-READER-ACCEPTS-INCONSISTENT-SPLIT-77: the figures must agree with the file's own samples
ALL = 'all frames 600 seconds 125.150 avg 4.79 min 0.40 low1 0.98'
DRAWING = 'drawing frames 597 seconds 121.700 avg 4.91 min 1.00 low1 1.52'
DISK = 'disk frames 3 ms 2810.00 worst_ms 2300.00 worst_frame 12 lookups 14 reads 30'


def changed(text, *swaps):
    """TEXT with each (old, new) of SWAPS made; each old text must be in the file once, so no case tests nothing."""
    for old, new in swaps:
        if text.count(old) != 1:
            raise AssertionError(f'{old!r} is not in the file once')
        text = text.replace(old, new)
    return text


class SamplesDecide(unittest.TestCase):
    def setUp(self):
        self.good = result_text(*fixed_frames())

    def refused(self, said, *swaps):
        with self.assertRaisesRegex(ValueError, said):
            br.parse(changed(self.good, *swaps))

    def test_a_split_moved_with_a_wrong_drawing_average_is_refused(self):
        # the samples show three waits; the counts still add to 600 with two, and the drawing average was raised
        text = changed(self.good, (DRAWING, 'drawing frames 598 seconds 121.700 avg 99.99 min 1.00 low1 1.52'),
                       ('disk frames 3 ms', 'disk frames 2 ms'))
        with tempfile.TemporaryDirectory() as d:
            path, target = Path(d) / 'halloween-0.0.62-dev1-001.txt', Path(d) / 'rows.jsonl'
            path.write_text(text, encoding='ascii', newline='\n')
            self.assertEqual(br.main([str(path), '--append', str(target)]), 1)
            self.assertFalse(target.exists())
        with self.assertRaisesRegex(ValueError, 'disk frames: 3 frames show a wait in the times, 2 in the summary'):
            br.parse(text)
        # the split moved alone, every figure left as it was
        self.refused('3 frames show a wait', (DRAWING, DRAWING.replace('597', '598')),
                     ('disk frames 3 ms', 'disk frames 2 ms'))

    def test_the_drawing_and_disk_frames_are_all_the_frames(self):
        self.refused('drawing frames 597 and disk frames 4 are not the 600 frames',
                     ('disk frames 3 ms', 'disk frames 4 ms'))

    def test_the_counts_are_within_the_run(self):
        self.refused('drawing frames: -1 is outside 0 to 600', (DRAWING, DRAWING.replace('597', '-1')),
                     ('disk frames 3 ms', 'disk frames 601 ms'))

    def test_each_average_is_its_own_frames_over_its_own_seconds(self):
        # a fourth wait under 0.005 ms would leave 596 drawing frames in 121.5 s: an average of 99.99 is not that
        self.refused('drawing avg: 99.99 is not its 596 frames over its 121.500 s',
                     (DRAWING, 'drawing frames 596 seconds 121.500 avg 99.99 min 1.00 low1 1.52'),
                     ('disk frames 3 ms', 'disk frames 4 ms'))

    def test_the_seconds_are_the_frame_times(self):
        cases = {'all seconds: 125.150 from the times, 125.300': [(ALL, ALL.replace('125.150', '125.300'))],
                 'drawing seconds: 121.700 from the times, 121.500': [(DRAWING, DRAWING.replace('121.700', '121.500'))],
                 'drawing seconds: 121.700 is outside the 120.700 to 121.500':
                     [(DRAWING, 'drawing frames 596 seconds 121.700 avg 4.90 min 1.00 low1 1.52'),
                      ('disk frames 3 ms', 'disk frames 4 ms')]}
        for said, swaps in cases.items():
            with self.subTest(said):
                self.refused(said, *swaps)

    def test_a_value_that_is_not_a_finite_number_is_refused(self):
        cases = {'drawing avg': (DRAWING, DRAWING.replace('avg 4.91', 'avg nan')),
                 'all low1': (ALL, ALL.replace('low1 0.98', 'low1 inf')),
                 'line 20': ('\n2 200.00 0.00\n', '\n2 200.00 nan\n')}
        for said, swap in cases.items():
            with self.subTest(said):
                self.refused(said + ".*not a finite number", swap)
        with tempfile.TemporaryDirectory() as d:
            path, target = Path(d) / 'halloween-0.0.62-dev1-001.txt', Path(d) / 'rows.jsonl'
            path.write_text(changed(self.good, cases['drawing avg']), encoding='ascii', newline='\n')
            self.assertEqual(br.main([str(path), '--append', str(target)]), 1)
            self.assertFalse(target.exists())

    def test_rows_are_written_as_strict_json(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / 'rows.jsonl'
            with self.assertRaises(ValueError):
                br.append([{'sha256': 'a' * 64, 'drawing': {'avg': float('nan')}}], target)
            self.assertFalse(target.exists())

    def test_one_row_per_result_file_when_it_is_named_twice(self):
        with tempfile.TemporaryDirectory() as d:
            first, second = Path(d) / 'halloween-0.0.62-dev1-001.txt', Path(d) / 'copy-of-001.txt'
            for path in (first, second):
                path.write_text(self.good, encoding='ascii', newline='\n')
            target = Path(d) / 'rows.jsonl'
            self.assertEqual(br.main([str(first), str(second), '--append', str(target)]), 0)
            self.assertEqual(len(target.read_text(encoding='utf-8').splitlines()), 1)
            row = br.row_of(first)
            self.assertEqual(br.append([row, dict(row)], Path(d) / 'again.jsonl'), [row])

    def test_a_wait_too_short_to_print_is_accepted_and_the_split_marked(self):
        # a real wait of 0.004 ms prints as 0.00: the engine counts it, the samples cannot show which frame it was
        for frames in ((250,), (500,), (250, 500)):
            with self.subTest(frames=frames):
                times, disk = fixed_frames()
                for i in frames:
                    disk[i] = .000004
                text = result_text(times, disk)
                self.assertIn('\n%d %.2f 0.00\n' % (frames[0] + 1, times[frames[0]] * 1000), text)
                row = br.parse(text)
                self.assertEqual((row['disk']['frames'], row['drawing']['frames']),
                                 (3 + len(frames), 597 - len(frames)))
                self.assertEqual((row['drawing_split'], row['hidden_waits']), ('unproven', len(frames)))
        self.assertEqual((br.parse(self.good)['drawing_split'], br.parse(self.good)['hidden_waits']), ('proven', 0))
        # a wait printed as -0.00 is no wait
        self.assertEqual(br.parse(changed(self.good, ('\n2 200.00 0.00\n', '\n2 200.00 -0.00\n')))['drawing_split'],
                         'proven')

    def test_only_a_proven_split_is_compared(self):
        times, disk = fixed_frames()
        disk[250] = .000004
        with tempfile.TemporaryDirectory() as d:
            proven, unproven = Path(d) / 'proven.txt', Path(d) / 'unproven.txt'
            proven.write_text(self.good, encoding='ascii', newline='\n')
            unproven.write_text(result_text(times, disk), encoding='ascii', newline='\n')
            self.assertTrue(br.comparable(br.row_of(proven)))
            self.assertFalse(br.comparable(br.row_of(unproven)))
            self.assertEqual(br.row_of(unproven)['hidden_waits'], 1)
        # a row written before the field existed
        self.assertFalse(br.comparable({'drawing': {'avg': 4.91}}))

    def test_the_disk_side_and_the_slowest_frames_are_the_times(self):
        cases = {'disk ms: 2810.00 from the times, 2900.00': ('disk frames 3 ms 2810.00', 'disk frames 3 ms 2900.00'),
                 'disk worst_ms: 2400.00': ('worst_ms 2300.00', 'worst_ms 2400.00'),
                 'disk worst_ms: 2300.00 ms at frame 13': ('worst_frame 12 ', 'worst_frame 13 '),
                 'slowest: frame 501 with 1100.00': ('slowest 501 1000.00 0.00', 'slowest 501 1100.00 0.00'),
                 'slowest: frame 502': ('slowest 501 1000.00 0.00', 'slowest 502 1000.00 0.00'),
                 'slowest: 4 frames listed, 5': ('slowest 301 600.00 0.00\n', ''),
                 'frame 2: a negative time or wait': ('\n2 200.00 0.00\n', '\n2 200.00 -0.50\n')}
        for said, swap in cases.items():
            with self.subTest(said):
                self.refused(said, swap)

    def test_a_figure_line_without_one_of_its_names_is_refused(self):
        cases = {'drawing: the line has no low1': (DRAWING, DRAWING.replace(' low1 1.52', '')),
                 'disk: the line has no reads': (DISK, DISK.replace(' reads 30', ''))}
        for said, swap in cases.items():
            with self.subTest(said):
                self.refused(said, swap)


class MalformedIsRefused(unittest.TestCase):
    """Each case is refused by the reader, main() exits 1 and nothing is appended."""

    def setUp(self):
        times, disk = fixed_frames()
        self.good = result_text(times, disk)
        self.no_wait = result_text(times, [0.0] * len(times))      # no frame waited on the disk
        self.all_disk = result_text(times, [.001] * len(times))    # every frame waited 1 ms

    def refused(self, said, text):
        with self.assertRaisesRegex(ValueError, said):
            br.parse(text)
        with tempfile.TemporaryDirectory() as d:
            path, target = Path(d) / 'halloween-0.0.62-dev1-001.txt', Path(d) / 'rows.jsonl'
            path.write_text(text, encoding='ascii', newline='\n')
            self.assertEqual(br.main([str(path), '--append', str(target)]), 1)
            self.assertFalse(target.exists())

    def test_the_disk_total_follows_only_the_frames_that_waited(self):
        # the engine adds up only the frames that waited: with none the total and the worst are nought; with three,
        # the total may differ from the printed waits by a digit for each of them and one for itself
        cases = {'with no frame that waited': (self.no_wait, 'disk frames 0 ms 0.00', 'disk frames 0 ms 6.00'),
                 'disk ms: -1 is negative': (self.no_wait, 'disk frames 0 ms 0.00', 'disk frames 0 ms -1.00'),
                 'worst wait of 0.01 ms .frame 0. with no frame': (self.no_wait, 'worst_ms 0.00', 'worst_ms 0.01'),
                 'disk ms: 2810.00 from the times, 2815.00': (self.good, 'disk frames 3 ms 2810.00',
                                                              'disk frames 3 ms 2815.00'),
                 'disk ms: 2810.00 from the times, 2810.05': (self.good, 'disk frames 3 ms 2810.00',
                                                              'disk frames 3 ms 2810.05')}
        for said, (text, old, new) in cases.items():
            with self.subTest(said):
                self.refused(said, changed(text, (old, new)))
        self.assertEqual(br.parse(changed(self.good, ('ms 2810.00', 'ms 2810.03')))['drawing_split'], 'proven')
        self.assertEqual(br.parse(changed(self.no_wait, ('disk frames 0 ms 0.00', 'disk frames 0 ms -0.00')))
                         ['disk']['frames'], 0)

    def test_a_negative_summary_value_is_refused_before_any_arithmetic(self):
        cases = [('drawing seconds: -0.001 is negative', self.good, DRAWING, DRAWING.replace('121.700', '-0.001')),
                 ('all avg: -4.79 is negative', self.good, ALL, ALL.replace('avg 4.79', 'avg -4.79')),
                 ('slowest: frame 501 with a negative', self.good, 'slowest 501 1000.00 0.00',
                  'slowest 501 1000.00 -0.50'),
                 # a run with no drawing frame: its drawing line is all nought, and nought is not below zero
                 ('drawing seconds: -0.001 is negative', self.all_disk, 'drawing frames 0 seconds 0.000',
                  'drawing frames 0 seconds -0.001')]
        for said, text, old, new in cases:
            with self.subTest(said, change=new):
                self.refused(said, changed(text, (old, new)))
        # -0.00 is zero
        self.assertEqual(br.parse(changed(self.all_disk, ('seconds 0.000 avg 0.00', 'seconds 0.000 avg -0.00')))
                         ['drawing_split'], 'none')

    def test_an_empty_run_or_one_without_frame_lines_is_refused(self):
        empty = result_text([], [])
        self.refused('the run has no frames', empty)
        self.refused('no "times" line', changed(empty, ('times frame ms disk_ms\n', '')))

    def test_a_run_with_no_drawing_frame_offers_no_drawing_rate(self):
        row = br.parse(self.all_disk)
        self.assertEqual((row['drawing']['frames'], row['disk']['frames']), (0, 600))
        self.assertEqual(row['drawing_split'], 'none')
        self.assertFalse(br.comparable(row))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'halloween-0.0.62-dev1-001.txt'
            path.write_text(self.all_disk, encoding='ascii', newline='\n')
            self.assertEqual(br.main([str(path)]), 0)
            self.assertFalse(br.comparable(br.row_of(path)))

    def test_a_name_or_a_line_given_twice_is_refused(self):
        cases = {'drawing: avg given twice': (DRAWING, DRAWING.replace('avg 4.91', 'avg nan avg 4.91')),
                 'disk: reads given twice': (DISK, DISK.replace('reads 30', 'reads 30 reads 31')),
                 "a second 'drawing' line": (DRAWING, DRAWING.replace('avg 4.91', 'avg 99.99') + '\n' + DRAWING)}
        for said, swap in cases.items():
            with self.subTest(said):
                self.refused(said, changed(self.good, swap))


if __name__ == '__main__':
    unittest.main()
