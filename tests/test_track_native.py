# SPDX-License-Identifier: GPL-2.0-or-later
"""The engine's object track reader (engine/aga/src/aw_track.c, ENDGAME-CHAMBER-COLLAPSE-63) against the builder's
writer (tools/object_movers.py pack): the same movers, the same transforms at the frames and between them, the last
frame held, the sound keys in their windows, and a damaged record refused. Synthetic tracks only, no game data."""
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'engine/aga/src'
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import object_movers as M  # noqa: E402


def quarter(axis_turn):
    """(w, x, y, z) of a turn of AXIS_TURN radians about z."""
    return (math.cos(axis_turn / 2), 0.0, 0.0, math.sin(axis_turn / 2))


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class TrackNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        scratch = Path(cls.tmp.name)
        cls.exe = scratch / 'track-check'
        compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                   '-I' + str(SOURCE), str(ROOT / 'tests/aga_track_test.c'), str(SOURCE / 'aw_track.c'),
                                   '-lm', '-o', str(cls.exe)], capture_output=True, text=True)
        assert compiled.returncode == 0, compiled.stdout + compiled.stderr
        # mover 7 slides 80 units along x over 2 s; mover 9 turns a half turn about z
        frames = 17
        slide = [(80.0 * i / (frames - 1), 0.0, 4.0) + (1.0, 0.0, 0.0, 0.0) for i in range(frames)]
        turn = [(0.0, 0.0, 0.0) + quarter(math.pi * i / (frames - 1)) for i in range(frames)]
        cls.data = M.pack({7: 'lknee', 9: 'waist'}, {7: slide, 9: turn}, sounds=[(4, 'endboom1'), (12, 'endboom2')])
        cls.record = scratch / 'track.bin'
        cls.record.write_bytes(cls.data)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_check(self, *args, record=None):
        return subprocess.run([str(self.exe), str(record or self.record), *map(str, args)], capture_output=True, text=True)

    def test_info(self):
        r = self.run_check('info')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines(), ['movers 2 frames 17 rate 8 seconds 2', 'mover 7 lknee', 'mover 9 waist'])

    def sample(self, m, seconds):
        r = self.run_check('sample', m, seconds)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.split('\n')
        return [float(v) for v in lines[0].split()], [[float(v) for v in l.split()] for l in lines[1:4]]

    def test_slide_at_and_between_frames_and_held(self):
        for seconds, x in ((0, 0.0), (0.5, 20.0), (0.5625, 22.5), (2.0, 80.0), (5.0, 80.0), (-1, 0.0)):
            v, _ = self.sample(0, seconds)
            self.assertAlmostEqual(v[0], x, delta=0.01)
            self.assertAlmostEqual(v[2], 4.0, delta=0.01)

    def test_turn_matches_the_builder_quaternion(self):
        v, m = self.sample(1, 1.0)                       # a quarter turn about z
        self.assertAlmostEqual(v[3], math.cos(math.pi / 4), places=3)
        self.assertAlmostEqual(v[6], math.sin(math.pi / 4), places=3)
        # the row-vector matrix the builder's quaternion() reads back as the same turn
        back = M.quaternion(m)
        for a, b in zip(back, v[3:]):
            self.assertAlmostEqual(a, b, places=3)
        # +x turns to +y
        self.assertAlmostEqual(m[0][1], 1.0, places=3)

    def test_sounds_in_their_windows(self):
        self.assertEqual(self.run_check('sounds', -1, 0.5).stdout.split(), ['endboom1'])
        self.assertEqual(self.run_check('sounds', 0.5, 1.5).stdout.split(), ['endboom2'])
        self.assertEqual(self.run_check('sounds', 1.5, 2.0).stdout.split(), [])

    def test_damaged_records_refused(self):
        bad = Path(self.tmp.name) / 'bad.bin'
        for raw in (b'XXXX' + self.data[4:], self.data[:-1], self.data + b'\0',
                    self.data[:4] + bytes([0, 2]) + self.data[6:]):
            bad.write_bytes(raw)
            self.assertEqual(self.run_check('info', record=bad).returncode, 2)


OBJECT = 197818                       # Akulakhan's reference in the original (the test's object)
O = (100.0, 200.0, 300.0)             # the object's placement, turned 90 degrees (yaw)
TILE = M.MOVER_BASE + 2 + (1 << 24)   # a tile of the turning part (chim.cut piece_ref: the source in the low 24 bits)


def wrap(angle):
    return (angle + 180.0) % 360.0 - 180.0


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class TrackPlayNative(unittest.TestCase):
    """engine/aga/src/aw_trackplay.c on a stand-in host (tests/aga_trackplay_test.c): PlayGroup Death1 on an animated
    object of a room moves its parts along their tracks, turned with the object's placement; its still part stays; the
    sound keys play at their frames, once; the last frame is held; the play is kept as a fact, so a room loaded after
    it shows the object at its last frame, silent; another group or object is a miss. On v0.0.72-dev5 the engine had no
    such module: the PlayGroup found no pose row and nothing moved (ENDGAME-CHAMBER-COLLAPSE-63)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        scratch = Path(cls.tmp.name)
        cls.exe = scratch / 'trackplay-check'
        compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined',
                                   '-fno-sanitize-recover=all', '-DAW_TRACKPLAY_HOST_TEST', '-I' + str(SOURCE),
                                   str(ROOT / 'tests/aga_trackplay_test.c'), str(SOURCE / 'aw_trackplay.c'),
                                   str(SOURCE / 'aw_track.c'), '-lm', '-o', str(cls.exe)], capture_output=True, text=True)
        assert compiled.returncode == 0, compiled.stdout + compiled.stderr
        # mover 0 (node 7) slides 80 units along the object's x over 2 s; mover 1 (node 9) turns a half turn about z
        frames = 17
        slide = [(80.0 * i / (frames - 1), 0.0, 0.0) + (1.0, 0.0, 0.0, 0.0) for i in range(frames)]
        turn = [(0.0, 0.0, 0.0) + quarter(math.pi * i / (frames - 1)) for i in range(frames)]
        record = M.pack({7: 'lknee', 9: 'waist'}, {7: slide, 9: turn}, sounds=[(4, 'endboom1'), (12, 'endboom2')])
        rows = [(M.MOVER_BASE, OBJECT, M.STILL, 0), (M.MOVER_BASE + 1, OBJECT, 0, 0),
                (M.MOVER_BASE + 2, OBJECT, 1, M.SOLID)]
        cls.room = scratch / 'room.awt'
        cls.room.write_bytes(M.room_track_file({OBJECT: record}, rows))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def places(self):
        """The room's placements at rest: the three parts at the object's spot, a tile of the turning part 10 units
        along the object's x (its yaw 90: world +y), and a placement of something else."""
        return ['place 1 %d %g %g %g 0 90 0' % ((M.MOVER_BASE,) + O),
                'place 2 %d %g %g %g 0 90 0' % ((M.MOVER_BASE + 1,) + O),
                'place 3 %d %g %g %g 0 90 0' % ((M.MOVER_BASE + 2,) + O),
                'place 4 %d %g %g %g 0 90 0' % (TILE, O[0], O[1] + 10, O[2]),
                'place 9 777 0 0 0 0 0 0']

    def run_lines(self, lines):
        r = subprocess.run([str(self.exe)], input='\n'.join(lines) + '\n', capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout.splitlines()

    @staticmethod
    def at(out, pid):
        rows = [l.split() for l in out if l.startswith('at %d ' % pid)]
        return [[float(v) for v in r[2:]] for r in rows]

    def assertPose(self, got, origin, yaw):
        for a, b in zip(got[:3], origin):
            self.assertAlmostEqual(a, b, delta=0.05)
        self.assertAlmostEqual(got[3], 0.0, delta=0.05)
        self.assertAlmostEqual(wrap(got[4] - yaw), 0.0, delta=0.05)
        self.assertAlmostEqual(got[5], 0.0, delta=0.05)

    def test_without_a_track_file_playgroup_misses(self):
        """Today's behaviour, kept for a room without animated objects: nothing taken, the call counted as a miss."""
        out = self.run_lines(['room -'] + self.places() + ['play %d death1' % OBJECT, 'tick 1', 'show 2', 'counts'])
        self.assertIn('play 0', out)
        self.assertEqual([l for l in out if l.startswith('placed')], ['placed %d 0' % p for p in (1, 2, 3, 4, 9)])
        self.assertPose(self.at(out, 2)[0], O, 90)
        self.assertEqual(out[-1].split()[1:], ['0', '0', '0', '1', '0', '0', '0', '0'])

    def test_death1_moves_the_parts_and_holds_the_last_frame(self):
        show = ['show 1', 'show 2', 'show 3', 'show 4', 'show 9']
        out = self.run_lines(['room %s' % self.room] + self.places() + ['tick 10', 'play %d death1' % OBJECT, 'tick 10']
                             + show + ['tick 11'] + show + ['tick 12'] + show + ['tick 15'] + show
                             + ['fact %d' % OBJECT, 'counts'])
        self.assertEqual([l for l in out if l.startswith('placed')],
                         ['placed 1 1', 'placed 2 1', 'placed 3 1', 'placed 4 1', 'placed 9 0'])
        self.assertIn('play 1', out)
        still, slide, turn, tile = (self.at(out, p) for p in (1, 2, 3, 4))
        for pose in still:                                   # the still part never moves
            self.assertPose(pose, O, 90)
        # t = 0, 1, 2 s and held at 5 s: the slide along the object's x is world +y (the object's yaw 90)
        for k, (y, yaw, tile_at) in enumerate(((0, 90, (O[0], O[1] + 10)), (40, 180, (O[0] - 10, O[1])),
                                               (80, 270, (O[0], O[1] - 10)), (80, 270, (O[0], O[1] - 10)))):
            self.assertPose(slide[k], (O[0], O[1] + y, O[2]), 90)
            self.assertPose(turn[k], O, yaw)                 # turns about its own spot (the object's origin)
            self.assertPose(tile[k], tile_at + (O[2],), yaw)  # the tile goes round the object's origin with it
        self.assertEqual(self.at(out, 9), [[0, 0, 0, 0, 0, 0]] * 4)
        # the sound keys at the object, each once, in their frames (0.5 s and 1.5 s), on the object's own channel keys
        sounds = [l.split() for l in out if l.startswith('sound ')]
        self.assertEqual([(s[1], s[5]) for s in sounds], [('endboom1', '0'), ('endboom2', '1')])
        for s in sounds:
            self.assertEqual([float(v) for v in s[2:5]], list(O))
        self.assertLess(out.index(next(l for l in out if l.startswith('sound endboom1'))),
                        out.index(next(l for l in out if l.startswith('sound endboom2'))))
        fact = [l for l in out if l.startswith('fact')][0].split()
        self.assertNotEqual(fact[2], '0')                   # the play is kept
        counts = [int(v) for v in out[-1].split()[1:]]
        self.assertEqual(counts[:7], [1, 4, 1, 0, 2, 0, 0])  # objects, parts, plays, misses, sounds, restored, over
        self.assertGreater(counts[7], 0)                    # the solid part (and its tile) moved its collision

    def test_a_room_loaded_after_the_play_shows_the_last_frame_silent(self):
        out = self.run_lines(['room %s' % self.room] + self.places() + ['tick 10', 'play %d death1' % OBJECT,
                                                                       'tick 20', 'room %s' % self.room] + self.places()
                             + ['tick 30', 'show 2', 'show 3', 'show 4', 'counts'])
        slide, turn, tile = (self.at(out, p)[-1] for p in (2, 3, 4))
        self.assertPose(slide, (O[0], O[1] + 80, O[2]), 90)
        self.assertPose(turn, O, 270)
        self.assertPose(tile, (O[0], O[1] - 10, O[2]), 270)
        self.assertEqual(sum(1 for l in out if l.startswith('sound ')), 2)   # only the play's own two keys
        self.assertEqual(int(out[-1].split()[6]), 1)        # one object put at its last frame on the load

    def test_other_groups_and_objects_miss(self):
        out = self.run_lines(['room %s' % self.room] + self.places()
                             + ['play %d idle' % OBJECT, 'play 4242 death1', 'tick 3', 'show 2', 'fact %d' % OBJECT,
                                'counts'])
        self.assertEqual([l for l in out if l.startswith('play')], ['play 0', 'play 0'])
        self.assertPose(self.at(out, 2)[0], O, 90)
        self.assertIn('fact %d 0' % OBJECT, out)
        counts = [int(v) for v in out[-1].split()[1:]]
        self.assertEqual((counts[2], counts[3]), (0, 2))

    def test_the_rows_flags_reach_the_engine(self):
        """A moving part without the SOLID flag moves no collision (the chamber's Akulakhan parts are nonsolid; the
        rope bridge's part is solid)."""
        out = self.run_lines(['room %s' % self.room] + self.places()[:2] + ['play %d death1' % OBJECT, 'tick 0',
                                                                           'tick 2', 'counts'])
        counts = [int(v) for v in out[-1].split()[1:]]
        self.assertEqual(counts[7], 0)


if __name__ == '__main__':
    unittest.main()
