# SPDX-License-Identifier: GPL-3.0-only
"""The reader of the game's recordings (tools/awr_read.py, GAME-RECORDER-61; docs/GAME_RECORDER.md "Reading a
recording"): the macro library's sample against its script, small recordings built byte by byte with every flag a frame
can have, both versions, every kind of damage at its offset, a file cut at every byte, the reader's tables against the
engine's source, and its frames against the engine's own reader (aw_macro_rules.c) on random and damaged streams."""
import base64
import contextlib
import io
import json
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / 'tools'), str(ROOT / 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import awr_read as ar  # noqa: E402
import macro_library as ml  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
SAMPLE = ROOT / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'recorded_sample.awr'


def source(name):
    return (SRC / name).read_text(encoding='latin-1')


# ---- a recording built byte by byte ----

def frame(length=500, move=None, keys=None, mice=None, lines=None):
    """A frame: MOVE (forward, side, up, pitch, yaw, roll), KEYS [(key, down)], MICE [(keys before, dx, dy)]."""
    flags, body = 0, b''
    if move is not None:
        flags, body = flags | 1, body + struct.pack('<6h', *move)
    if keys is not None:
        flags, body = flags | 2, body + bytes([len(keys)]) + b''.join(bytes(k) for k in keys)
    if mice is not None:
        flags, body = flags | 16, body + bytes([len(mice)]) + b''.join(struct.pack('<Bhh', *m) for m in mice)
    if lines is not None:
        flags, body = flags | 4, body + struct.pack('<H', len(lines)) + lines
    return struct.pack('<BH', flags, length) + body


def step(text):
    return struct.pack('<BH', 8, len(text)) + text


def view(degrees, tilt=0.0, forward=0):
    """A frame's move with the view at a yaw and a tilt in degrees."""
    yaw = round(degrees * 65536 / 360)
    return forward, 0, 0, round(tilt * 65536 / 360), (yaw + 32768) % 65536 - 32768, 0


def check1(at, place=b'Balmora', health=50.0, position=(1.0, 2.0, 3.0)):
    return struct.pack('<I4fI24s', at, *position, health, 0xAB, place)


def check2(at, after=0, skill=30, **more):
    stats = list(range(40, 48)) + [skill] * 27
    return check1(at, **more) + struct.pack('<2f2i35hBB', 60.0, 70.5, 5, 9, *stats, after, 0)


PLACE = struct.pack('<16s3f2f3f3fBBBBhh96s64s28x', b'balmora', 10.0, -20.0, 30.0, 90.0, 0.0, 1.0, 2.0, 3.0,
                    4.0, 5.0, 6.0, 1, 1, 1, 1, 0, 0, b'-3,-2', b'West Gash Region')


def recording(stream, checks, macro=False, save=b'SAVE!', frames=None, tail=b''):
    if frames is None:                  # counted from the pieces, never by the reader under test
        frames = sum(piece[0] != 8 for piece in stream)
    stream = b''.join(stream)
    return (struct.pack('<4s32s7I', b'AWR2' if macro else b'AWR1', b'0.0.78', 777, 1, 2, frames, len(checks), len(save),
                        len(stream)) + (PLACE if macro else b'') + save + stream + b''.join(checks) + tail)


def as_text(data):
    body = base64.b64encode(data).decode()
    return ('AWR2 %d\n' % len(data) + ''.join(body[i:i + 76] + '\n' for i in range(0, len(body), 76))).encode()


def segment_block(*pairs):
    return b'AWS1' + struct.pack('<I', len(pairs)) + b''.join(struct.pack('<2I', *p) for p in pairs)


def played(raw):
    """(the recording, its events) of RAW."""
    r = ar.read(raw)
    return r, ar.story(r)[0]


def said(events, count=9):
    """Each event as (seconds, frame, its first line)."""
    return [(e['time'], e['frame'], ar.event_text(e, count, None)[0]) for e in events]


class Case(unittest.TestCase):
    def run_tool(self, raw, *args):
        """(exit code, stdout, stderr) of the tool on a file of RAW."""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'a.awr'
            path.write_bytes(raw)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = ar.main([str(path)] + list(args))
            self.assertEqual(path.read_bytes(), raw)     # read only
        return code, out.getvalue(), err.getvalue()


class SampleTests(Case):
    """The library's sample, written by the recorder's own code, against the script written beside it."""

    def setUp(self):
        self.raw = SAMPLE.read_bytes()
        self.script = SAMPLE.with_suffix('.awdbg').read_text(encoding='utf-8')

    def test_the_format_as_the_bytes_hold_it(self):
        data = ml.recording_bytes(self.raw)
        self.assertEqual(data[48:52], b'\x05\0\0\0')      # little-endian: 5 frames
        self.assertEqual(struct.unpack('<4I', data[48:64]), (5, 2, 0, 104))
        self.assertEqual(ar.unwrap(self.raw), (data, None))

    def test_it_reads_as_its_script_says(self):
        r, events = played(self.raw)
        self.assertIsNone(r['problem'])
        # the stretches and the commands between them, in the script's order
        want, at = [], 0
        for line in self.script.split('#% end\n')[1].splitlines():
            stretch = re.fullmatch(r'dbg recorder frames \S+ (\d+) (\d+)', line)
            if stretch:
                self.assertEqual(int(stretch.group(1)), at)
                at = int(stretch.group(2))
            elif not re.match(r'#|dbg recorder|waitfor', line):
                want.append((at, line))
        self.assertEqual(at, r['frames'])
        self.assertEqual([(e['frame'], e['text']) for e in events if e['what'] == 'command'], want)
        self.assertEqual(want, [(3, 'echo recorded sample')])
        said_by_script = re.search(r'# (\d+) frames, .*, (\d+) console command', self.script)
        self.assertEqual((r['frames'], len(want)), tuple(int(v) for v in said_by_script.groups()))
        row = re.search(r'^#% place: (.*)$', self.script, re.M).group(1)
        for key, value in r['start'].items():
            self.assertIn(' '.join(str(v) for v in value) if isinstance(value, list) else str(value), row, key)
        self.assertIn('AmiWind v%s ' % r['build'], self.script)

    def test_the_whole_list(self):
        self.assertEqual(said(played(self.raw)[1], 2), [
            (0.0, 0, 'checkpoint 1 of 2: Seyda Neen, at 1024.0 -2048.0 96.0, health 100, magicka 50, fatigue 200, '
                     'bounty 0, 3 items carried, world changes 00001234'),
            (0.0, 0, 'view: facing 180.0, tilt 0.0'),
            (0.05, 1, 'w down'), (0.05, 1, 'moves forward'),
            (0.15, 3, 'command: echo recorded sample'),
            (0.15, 3, 'w up, held 0.10 s'), (0.15, 3, 'stops'),
            (0.25, 5, 'checkpoint 2 of 2: Seyda Neen, at 1034.0 -2048.0 96.0, health 100, magicka 50, fatigue 200, '
                      'bounty 0, 3 items carried, world changes 00001234')])

    def test_the_guide_shows_the_real_output(self):
        page = (ROOT / 'docs' / 'GAME_RECORDER.md').read_text(encoding='utf-8')
        section = page.split('\n## Reading a recording\n')[1].split('\n## ')[0]
        code, out, _ = self.run_tool(self.raw)
        self.assertEqual(code, 0)
        self.assertIn('```\n%s```\n' % out.replace('a.awr', SAMPLE.name), section)


class FrameTests(Case):
    """Every flag of a frame, and what the list makes of the frames."""

    def test_each_flag_alone(self):
        cases = ((frame(), []),
                 (frame(move=(200, -5, 0, 0, 0, 0)), ['view: facing 90.0, tilt 0.0', 'moves forward and left']),
                 (frame(move=(-1, 1, -1, 0, 0, 0)), ['view: facing 90.0, tilt 0.0', 'moves back and right and down']),
                 (frame(keys=[(200, 1), (13, 1), (128, 0)]), ['MOUSE1 down', 'ENTER down', 'UPARROW up']),
                 (frame(keys=[]), []),
                 (frame(mice=[(0, 7, -3), (0, 1, 1)]), ['mouse: 8 right, 2 up in 2 moves, 0.05 s']),
                 (frame(lines=b'echo a\ngive "x\x01"\n'), ['command: echo a', 'command: give "x\\x01"']))
        for piece, want in cases:
            with self.subTest(piece=piece):
                r, events = played(recording([piece], []))
                self.assertIsNone(r['problem'])
                self.assertEqual([t for _, _, t in said(events)], want)

    def test_all_flags_in_one_frame_in_their_order(self):
        """The mouse's moves and the keys as they came, then the lines, then the move."""
        piece = frame(move=view(0, forward=9), keys=[(200, 1), (200, 0)], mice=[(0, 4, 0), (1, -2, 5), (2, 1, 1)],
                      lines=b'echo\n')
        _, events = played(recording([frame(1000), piece], []))
        self.assertEqual(said(events), [(0.1, 1, t) for t in (
            'view: facing 90.0, tilt 0.0', 'mouse: 4 right, 0 down in 1 move, 0.05 s', 'MOUSE1 down',
            'mouse: 2 left, 5 down in 1 move, 0.05 s', 'MOUSE1 up, held 0.00 s',
            'mouse: 1 right, 1 down in 1 move, 0.05 s', 'command: echo', 'moves forward')])

    def test_a_macros_commands_stand_between_the_frames(self):
        """A checkpoint of a command's frame comes before it, or after it when it was taken after it."""
        r, events = played(recording([frame(), step(b'dbg god'), step(b'echo'), frame()],
                                     [check2(1), check2(1, after=1), check2(2)], macro=True))
        self.assertIsNone(r['problem'])
        self.assertEqual([(e['frame'], e['what'], e.get('text', e.get('number'))) for e in events],
                         [(1, 'checkpoint', 1), (1, 'command', 'dbg god'), (1, 'command', 'echo'), (1, 'checkpoint', 2),
                          (2, 'checkpoint', 3)])

    def test_a_held_keys_repeats_are_counted_on_its_release(self):
        stream = [frame(keys=[(ord('w'), 1)])] * 4 + [frame(keys=[(ord('w'), 0), (133, 1)])]
        r = ar.read(recording(stream, []))
        events, held, seconds = ar.story(r)
        self.assertEqual(said(events), [(0.0, 0, 'w down'), (0.2, 4, 'w up, held 0.20 s, 3 repeats'),
                                        (0.2, 4, 'CTRL down')])
        self.assertEqual((held, seconds), (['CTRL'], 0.25))

    def test_a_turn_is_one_line(self):
        turn = [frame(move=view(90 - n)) for n in range(31)]                        # 30 degrees to the right
        _, events = played(recording(turn, []))
        self.assertEqual(said(events), [(0.0, 0, 'view: facing 0.0, tilt 0.0'),
                                        (0.05, 1, 'view: facing 0.0 to 30.0 (30 right), tilt 0.0 to 0.0, in 1.50 s')])

    def test_a_turn_ends_when_it_rests_and_at_45_degrees(self):
        stream = [frame(move=view(0))] + [frame(move=view(10, 5))] * 7      # turned in one frame, then six at rest
        stream += [frame(move=view(10 + n, 5)) for n in range(1, 61)]
        _, events = played(recording(stream, []))
        self.assertEqual([t for _, _, t in said(events)][1:], [
            'view: facing 90.0 to 80.0 (10 left), tilt 0.0 to 5.0, in 0.05 s',
            'view: facing 80.0 to 35.0 (45 left), tilt 5.0 to 5.0, in 2.25 s',
            'view: facing 35.0 to 20.0 (15 left), tilt 5.0 to 5.0, in 0.75 s'])

    def test_a_turn_over_north_and_one_too_small_to_list(self):
        _, events = played(recording([frame(move=view(y)) for y in (91, 90, 89)], []))
        self.assertEqual(said(events)[1][2], 'view: facing 359.0 to 1.0 (2 right), tilt 0.0 to 0.0, in 0.10 s')
        step_of = [frame(move=(0, 0, 0, 0, n, 0)) for n in range(40)]               # 40 units: about 0.22 degrees
        _, events = played(recording(step_of, []))
        self.assertEqual([e['frame'] for e in events], [0, 18])     # once a tenth has come together, then one slow turn
        self.assertEqual((events[1]['right'], events[1]['seconds']), (-0.2, 1.1))

    def test_the_mouse_that_turns_the_view_is_in_the_turns_line(self):
        stream = [frame(move=view(0))] + [frame(move=view(-n), mice=[(0, 10, 0)]) for n in range(1, 4)]
        stream += [frame(move=view(-3))] * 6 + [frame(move=view(-3), mice=[(0, 0, 6)])] * 2
        _, events = played(recording(stream, []))
        self.assertEqual([t for _, _, t in said(events)][1:], [
            'view: facing 90.0 to 93.0 (3 right), tilt 0.0 to 0.0, in 0.15 s, mouse 30 right, 0 down in 3 moves',
            'mouse: 0 right, 12 down in 2 moves, 0.10 s'])

    def test_key_names(self):
        table = dict(re.findall(r'^\s*\{"([^"]+)", (K_\w+)\}', source('keys.c'), re.M))
        numbers = {k: int(v) for k, v in re.findall(r'^#define\s+(K_\w+)\s+(\d+)', source('keys.h'), re.M)}
        self.assertGreater(len(table), 70)
        self.assertEqual(ar.KEYS, {numbers[k]: name for name, k in table.items()})
        self.assertEqual([ar.key_name(n) for n in (ord('e'), ord(';'), 250)], ['e', ';', 'key 250'])


@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EngineTests(unittest.TestCase):
    """The frames as the engine reads them (AW_MacroRecordRead), record by record, on the same streams."""
    DRIVER = r'''
#include <stdio.h>
#include "aw_macro_rules.h"
static unsigned char s[1<<20];static aw_macro_record_t r;
int main(void){
    unsigned char h[4];
    while(fread(h,1,4,stdin)==4){
        unsigned long n=h[0]|h[1]<<8|h[2]<<16,at=0,k;int i;
        if(fread(s,1,n,stdin)!=n)return 2;
        while(at<n && (k=AW_MacroRecordRead(s+at,n-at,&r))){
            printf("%lu %d %d %u|",at,r.flags,r.step,r.dt);
            if(!r.step && r.flags&AW_MACRO_F_MOVE)
                printf("%d %d %d %d %d",r.move[0],r.move[1],r.move[2],r.angle[0],r.angle[1]);
            printf("|");for(i=0;i<r.keys;i++)printf("%d %d,",r.key[i][0],r.key[i][1]);
            printf("|");for(i=0;i<r.mice;i++)printf("%d %d %d,",r.mouse[i][0],r.mouse[i][1],r.mouse[i][2]);
            printf("|");for(i=0;i<r.line;i++)printf("%02x",(unsigned char)r.text[i]);
            printf("\n");at+=k;
        }
        printf("end %lu\n",at);
    }
    return 0;
}
'''

    @staticmethod
    def stream(rnd):
        """Up to twelve random records; every third stream with a byte changed or its end cut off."""
        out = b''
        for _ in range(rnd.randint(1, 12)):
            if rnd.random() < 0.2:
                out += step(bytes(rnd.randint(1, 255) for _ in range(rnd.choice((1, 9, 255)))))
                continue
            keys = [(rnd.randint(0, 255), rnd.randint(0, 1)) for _ in range(rnd.choice((0, 1, 3, 32)))]
            befores = sorted(rnd.randint(0, len(keys)) for _ in range(rnd.choice((1, 2, 32))))
            short = -32768, 32767
            out += frame(rnd.randint(0, 65535), rnd.choice((None, [rnd.randint(*short) for _ in range(6)])),
                         keys or rnd.choice((None, keys)),
                         rnd.choice((None, [(b, rnd.randint(*short), rnd.randint(*short)) for b in befores])),
                         rnd.choice((None, bytes(rnd.randint(1, 255) for _ in range(rnd.choice((0, 5, 1024)))))))
        how = rnd.randint(0, 5)
        if how == 0:
            at = rnd.randrange(len(out))
            out = out[:at] + bytes([rnd.randint(0, 255)]) + out[at + 1:]
        return out[:rnd.randrange(len(out))] if how == 1 else out

    def test_its_frames_are_the_engines(self):
        rnd = random.Random(61)
        streams = [self.stream(rnd) for _ in range(3000)]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'driver.c').write_text(self.DRIVER, encoding='utf-8')
            subprocess.run(['cc', '-std=gnu99', '-O1', '-I', str(SRC), str(Path(d) / 'driver.c'),
                            str(SRC / 'aw_macro_rules.c'), '-lm', '-o', str(Path(d) / 'driver')], check=True)
            text = subprocess.run([str(Path(d) / 'driver')], stdout=subprocess.PIPE, check=True,
                                  input=b''.join(struct.pack('<I', len(s)) + s for s in streams)).stdout.decode('ascii')
        engine = iter(text.splitlines())
        refused = strict = 0
        for data in streams:
            at = 0
            while True:
                row = next(engine)
                try:
                    record, after = ar.frame_record(data, at, len(data), False) if at < len(data) else (None, at)
                except ar.Problem:
                    record, after = None, at
                if row.startswith('end '):
                    self.assertIsNone(record, data[at:at + 8])
                    self.assertEqual(int(row[4:]), at)
                    refused += at < len(data)
                    break
                head, move, keys, mice, line = row.split('|')
                began, flags, is_step, length = (int(v) for v in head.split())
                self.assertEqual(began, at)
                keys = [tuple(int(v) for v in k.split()) for k in keys.split(',') if k]
                if record is None:      # what the recorder never writes, and only the engine passes over
                    self.assertTrue(flags & ~31 or (is_step and flags != 8) or any(down > 1 for _, down in keys), row)
                    strict += 1
                    while not row.startswith('end '):
                        row = next(engine)
                    break
                if is_step:
                    self.assertEqual(record['text'].encode('latin-1').hex(), line)
                else:
                    self.assertEqual(record['length'], length)
                    self.assertEqual(' '.join(str(v) for v in record.get('move', ()) + record.get('view', ())), move)
                    self.assertEqual([e[1:] for e in record['input'] if e[0] == 'key'], keys)
                    before, got = 0, ''
                    for e in record['input']:
                        before += e[0] == 'key'
                        got += '%d %d %d,' % (before, *e[1:]) if e[0] == 'mouse' else ''
                    self.assertEqual(got, mice)
                    self.assertEqual(record.get('lines', []),
                                     [t for t in bytes.fromhex(line).decode('latin-1').split('\n') if t])
                at = after
        self.assertGreater(refused, 300)        # (the damaged streams were damaged)
        self.assertGreater(strict, 0)


class CheckpointTests(Case):
    def test_a_plain_recordings_fields(self):
        _, events = played(recording([frame()], [check1(0), check1(1, health=49.25)]))
        self.assertEqual(said(events, 2), [
            (0.0, 0, 'checkpoint 1 of 2: Balmora, at 1.0 2.0 3.0, health 50, world changes 000000ab'),
            (0.05, 1, 'checkpoint 2 of 2: Balmora, at 1.0 2.0 3.0, health 49.25, world changes 000000ab')])
        self.assertEqual(sorted(events[0]), ['frame', 'health', 'number', 'place', 'position', 'time', 'what',
                                             'world_changes'])

    def test_a_macros_fields_and_what_changed(self):
        raw = recording([frame()], [check2(0), check2(1, skill=31)], macro=True)
        code, out, _ = self.run_tool(raw)
        self.assertEqual(code, 0)
        self.assertIn('magicka 60, fatigue 70.5, bounty 5, 9 items carried', out)
        first, second = out.split('checkpoint 2 of 2')
        self.assertIn('attributes: Strength 40, Intelligence 41,', first)
        self.assertIn('Hand-to-hand 30', first)
        self.assertNotIn('Strength', second)
        self.assertIn('Sneak 31, was 30\n', second)

    def test_the_names_and_sizes_are_the_engines(self):
        stats = source('aw_statswin.c')
        for name, mine in (('attribute_names', ar.ATTRIBUTES), ('skill_names', ar.SKILLS)):
            body = re.search(r'%s\[\d+\]=\{(.*?)\};' % name, stats, re.S).group(1)
            self.assertEqual(tuple(re.findall(r'"([^"]+)"', body)), mine)
        for name, define, mine in (
                ('aw_macro_rules.h', 'AW_MACRO_F_MOVE', ar.F_MOVE), ('aw_macro_rules.h', 'AW_MACRO_F_KEYS', ar.F_KEYS),
                ('aw_macro_rules.h', 'AW_MACRO_F_LINE', ar.F_LINE), ('aw_macro_rules.h', 'AW_MACRO_F_STEP', ar.F_STEP),
                ('aw_macro_rules.h', 'AW_MACRO_F_MOUSE', ar.F_MOUSE), ('aw_macro_rules.h', 'AW_MACRO_MICE', ar.MICE),
                ('aw_macro_rules.h', 'AW_MACRO_EVENTS', ar.EVENTS), ('aw_macro_rules.h', 'AW_MACRO_LINE', ar.LINE),
                ('aw_macro_rules.h', 'AW_MACRO_FRAME_UNIT', ar.TICKS),
                ('aw_macro_rules.h', 'AW_MACRO_STEP_TEXT', ml.STEP_TEXT),
                ('aw_macro_rules.h', 'AW_MACRO_HEAD_BYTES', ml.AWR_HEAD),
                ('aw_macro_rules.h', 'AW_MACRO_PLACE_BYTES', ml.AWR_PLACE),
                ('aw_macro_rules.h', 'AW_MACRO_CHECK1_BYTES', ar.CHECK1),
                ('aw_macro_rules.h', 'AW_MACRO_CHECK2_BYTES', ml.AWR_CHECK),
                ('aw_recorder.c', 'STREAM_MAX', ar.STREAM_MAX), ('aw_save.h', 'AW_SAVE_MAX_BYTES', ar.SAVE_MAX),
                ('aw_segment_rules.h', 'AW_SEG_MAX', ar.SEGMENTS)):
            value = re.search(r'^#define %s (\d+)' % define, source(name), re.M)
            self.assertEqual(int(value.group(1)), mine, define)
        self.assertIn('#define CHECK_SPACE ((unsigned long)CHECKS_MAX*CHECK_BYTES)', source('aw_recorder.c'))
        most = [int(re.search(r'^#define %s (\d+)' % k, source('aw_recorder.c'), re.M).group(1))
                for k in ('CHECKS_MAX', 'CHECK_BYTES')]
        self.assertEqual(most[0] * most[1], ar.CHECK_SPACE)


class SegmentTests(Case):
    def test_the_segments_are_listed_at_their_frames(self):
        r, events = played(recording([frame()] * 4, [], tail=segment_block((0, 2), (2, 4))))
        self.assertEqual(r['marks'], [(0, 2), (2, 4)])
        self.assertEqual([(e['frame'], e['number'], e['mark']) for e in events],
                         [(0, 1, 'begins'), (2, 1, 'ends'), (2, 2, 'begins'), (4, 2, 'ends')])


class DamageTests(Case):
    """Bytes that do not fit end the reading, with their offset and the reason, and what came before is listed."""

    def assertDamaged(self, raw, at, why, listed=None, of='recording'):
        r, events = played(raw)
        self.assertIsNotNone(r['problem'], 'read whole')
        self.assertEqual((r['problem'].kind, r['problem'].at, r['problem'].of), ('damaged', at, of), r['problem'].why)
        self.assertIn(why, r['problem'].why)
        if listed is not None:
            self.assertEqual([t for _, _, t in said(events)], listed)
        code, out, _ = self.run_tool(raw)
        self.assertEqual(code, 1)
        self.assertRegex(out.splitlines()[-1], r'^DAMAGED at byte %d of .*: ' % at)

    def test_a_damaged_frame(self):
        good = frame(keys=[(ord('w'), 1)])
        stream_at, at = 64 + 5, 64 + 5 + len(good)
        cases = (
            (bytes([32, 1, 0]), at, 'the flags 0x20'),
            (bytes([9, 1, 0, 65]), at, 'the flags 0x09'),
            (frame(keys=[(1, 1)] * 33), at + 3, '33 key events'),
            (frame(keys=[(65, 1), (65, 2)]), at + 7, 'neither a press nor a release (2)'),
            (frame(mice=[]), at + 3, '0 mouse moves'),
            (frame(mice=[(0, 1, 1)] * 33), at + 3, '33 mouse moves'),
            (frame(mice=[(1, 1, 1)]), at + 4, 'out of the order'),
            (frame(keys=[(65, 1)], mice=[(1, 1, 1), (0, 1, 1)]), at + 12, 'out of the order'),
            (frame(lines=b'x' * 1025), at + 3, '1025 characters'),
            (step(b''), at + 1, 'a console command of 0 characters'),
            (step(b'y' * 256), at + 1, 'a console command of 256 characters'),
            (step(b'ec\0o'), at + 5, 'a zero byte'),
            (frame(keys=[(65, 1)])[:-1], at, 'run past the end of the frames'),
            (frame(move=view(0))[:-2], at, 'run past the end of the frames'),
            (frame(mice=[(0, 1, 1)])[:-3], at, 'run past the end of the frames'),
            (frame(lines=b'echo')[:-1], at, 'run past the end of the frames'),
            (step(b'echo')[:-1], at, 'run past the end of the frames'),
            (b'\0\0', at, 'run past the end of the frames'))
        self.assertEqual(stream_at, 69)
        for bad, where, why in cases:
            with self.subTest(why=why, bad=bad[:8]):
                raw = recording([good, bad], [check1(0), check1(1), check1(2)], frames=2)
                self.assertDamaged(raw, where, why, [
                    'checkpoint 1 of 9: Balmora, at 1.0 2.0 3.0, health 50, world changes 000000ab', 'w down',
                    'checkpoint 2 of 9: Balmora, at 1.0 2.0 3.0, health 50, world changes 000000ab'])

    def test_a_damaged_head(self):
        whole = recording([frame()], [check1(0)])

        def head(at, value):
            return whole[:at] + struct.pack('<I', value) + whole[at + 4:]
        self.assertDamaged(whole[:4] + b'0' * 32 + whole[36:], 4, 'a build name without its end', [])
        self.assertDamaged(head(48, 2), 48, 'a head of 2 frames where the file holds 1')
        self.assertDamaged(head(52, 3601), 52, '3601 checkpoints (at most 3600)', [])
        self.assertDamaged(head(56, 4194305), 56, 'bytes of save', [])
        self.assertDamaged(head(60, 2097153), 60, 'bytes of frames', [])

    def test_a_damaged_place(self):
        whole = recording([frame()], [], macro=True)
        self.assertDamaged(whole[:64] + b'm' * 16 + whole[80:], 64, 'a name without its end', [])
        self.assertDamaged(whole[:124] + b'\x07' + whole[125:], 64, 'its kind or game', [])

    def test_a_damaged_checkpoint(self):
        at = 64 + 5 + 3
        first = 'checkpoint 1 of 9: Balmora, at 1.0 2.0 3.0, health 50, world changes 000000ab'
        self.assertDamaged(recording([frame()], [check1(0), check1(2)]), at + 48, 'checkpoint 2 at frame 2', [first])
        self.assertDamaged(recording([frame()], [check1(1), check1(0)]), at + 48, 'checkpoint 2 at frame 0', [first])
        self.assertDamaged(recording([frame()], [check1(0, place=b'x' * 24)]), at + 24, 'place without its end', [])
        self.assertDamaged(recording([frame()], [check1(0, health=float('nan'))]), at, 'no number', [])

    def test_bytes_after_the_checkpoints(self):
        body = len(recording([frame()] * 4, []))
        for tail, at, why in ((b'JUNK', 0, 'no segment block'), (segment_block(), 4, '0 segments'),
                              (segment_block(*[(0, 1)] * 17), 4, '17 segments'),
                              (segment_block((0, 2)) + b'x', 16, 'after its'),
                              (segment_block((0, 5)), 8, 'frames 0 to 5'), (segment_block((2, 2)), 8, 'frames 2 to 2'),
                              (segment_block((0, 3), (2, 4)), 16, 'frames 2 to 4 (after 3')):
            with self.subTest(why=why):
                self.assertDamaged(recording([frame()] * 4, [], tail=tail), body + at, why, [])
        macro = recording([frame()], [], macro=True)
        self.assertDamaged(macro + segment_block((0, 1)), len(macro), 'after its last checkpoint', [])

    def test_a_damaged_text(self):
        text = as_text(recording([step(b'echo'), frame()], [check2(0, after=1), check2(1)], macro=True))
        lines = text.split(b'\n')
        second, last = len(lines[0]) + 1 + 77, len(text) - 1 - len(lines[-2])
        self.assertDamaged(b'AWR2 x' + text[6:], 5, 'its first line', [], of='file')
        self.assertDamaged(text[:second + 9] + b'*' + text[second + 10:], second + 9, 'not base64', [], of='file')
        self.assertDamaged(text[:second + 9] + b'=' + text[second + 10:], second + 10, 'padding inside', [], of='file')
        self.assertDamaged(text[:second] + b'A' * 4 + text[second:], second, 'a line of 80', [], of='file')
        self.assertDamaged(text[:second + 9] + text[second + 10:], second, 'a line of 75', [], of='file')
        whole = [t for _, _, t in said(played(text)[1])]
        self.assertEqual(len(whole), 3)
        self.assertDamaged(b'AWR2 %d\n' % (int(lines[0][5:]) - 3) + b'\n'.join(lines[1:]), last, 'more bytes than',
                           of='file')
        self.assertDamaged(text + b'AAAA\n', len(text), 'after the padding' if b'=' in text else 'more bytes', whole,
                           of='file')

    def test_a_text_that_holds_something_else(self):
        self.assertDamaged(as_text(recording([frame()], [])), 0, 'no macro\'s recording', [])

    def test_no_byte_changed_breaks_the_reader(self):
        """Any byte at any place: read, damaged or cut, never an error of the reader's own."""
        for raw in (WHOLE1, WHOLE2, as_text(WHOLE2)):
            for at in range(4, len(raw)):
                for value in (0, 255, raw[at] ^ 1):
                    r = ar.read(raw[:at] + bytes([value]) + raw[at + 1:])
                    events, held, seconds = ar.story(r)
                    ar.listing('a.awr', r, events, held, seconds, events)
                    json.loads(ar.document('a.awr', r, events, held, seconds, events))


STREAM = [frame(move=view(0), keys=[(119, 1)]), frame(move=view(3, forward=200), mice=[(0, 9, 1)]),
          frame(keys=[(119, 0), (200, 1)], mice=[(1, 2, 2)])]
WHOLE1 = recording(STREAM + [frame(lines=b'echo a\necho b\n')], [check1(0), check1(4)], tail=segment_block((1, 3)))
WHOLE2 = recording(STREAM + [step(b'dbg god'), frame()], [check2(0), check2(3, after=1), check2(4)], macro=True)


class CutTests(Case):
    """A file cut short at any byte is read up to its cut and says so."""

    def cuts(self, raw, whole_at=()):
        r, events = played(raw)
        self.assertIsNone(r['problem'])
        full = [t for t in said(events) if not t[2].startswith(('checkpoint', 'segment'))]
        most = 0
        for size in range(4, len(raw)):
            r, events = played(raw[:size])
            if size in whole_at:
                self.assertIsNone(r['problem'])
                continue
            self.assertIsNotNone(r['problem'], size)
            self.assertEqual(r['problem'].kind, 'cut', (size, r['problem'].why))
            now = [t for t in said(events) if not t[2].startswith(('checkpoint', 'segment'))]
            self.assertEqual([t[:2] for t in now], [t[:2] for t in full[:len(now)]], size)
            self.assertGreaterEqual(len(now), most)         # never less than a shorter cut gave
            most = len(now)
        self.assertEqual(most, len(full))

    def test_a_plain_recording(self):
        # (cut where its segment block begins it is a whole recording without segments)
        self.cuts(WHOLE1, whole_at=(len(WHOLE1) - 16,))

    def test_a_macros_bytes_and_text(self):
        self.cuts(WHOLE2)
        text = as_text(WHOLE2)
        self.cuts(text, whole_at=(len(text) - 1,))          # (only its last line end is missing)

    def test_the_tool_says_where(self):
        at = len(WHOLE2) - 10
        code, out, _ = self.run_tool(WHOLE2[:at])
        self.assertEqual(code, 1)
        self.assertIn('4 frames, 2 checkpoints read, of 4 frames and 3 checkpoints', out)
        self.assertEqual(out.splitlines()[-1], 'CUT SHORT at byte %d of the file (the whole is %d): in checkpoint 3 of '
                                               '3' % (at, len(WHOLE2)))
        code, out, _ = self.run_tool(as_text(WHOLE2)[:120])
        self.assertEqual(code, 1)
        self.assertRegex(out.splitlines()[-1],
                         r'^CUT SHORT at byte \d+ of the bytes its text holds .*: in its start place')


class OptionTests(Case):
    def test_both_versions_and_the_text_read_alike(self):
        for raw in (WHOLE1, WHOLE2, as_text(WHOLE2)):
            code, out, err = self.run_tool(raw)
            self.assertEqual((code, err), (0, ''))
            self.assertIn('build       v0.0.78\nseed        777\nsave        5 bytes, profile 1, sequence 2\n', out)
            self.assertTrue(out.endswith('\nread whole\n'))
        self.assertEqual(said(played(WHOLE2)[1]), said(played(as_text(WHOLE2))[1]))
        self.assertIn('start       Balmora, at 1.0 2.0 3.0 (its first checkpoint', self.run_tool(WHOLE1)[1])
        self.assertIn('start       map balmora, exterior, base, cell -3,-2, region West Gash Region, local 10 -20 30, '
                      'global 4 5 6, facing 0, tilt 0\n', self.run_tool(WHOLE2)[1])

    def rows(self, *args):
        return [line[20:] for line in self.run_tool(WHOLE1, *args)[1].splitlines() if re.match(r' +\d+\.\d{3} ', line)]

    def test_only_the_keys_only_the_commands(self):
        keys = ['w down', 'w up, held 0.10 s', 'MOUSE1 down']
        commands = ['command: echo a', 'command: echo b']
        self.assertEqual(self.rows('--keys'), keys)
        self.assertEqual(self.rows('--commands'), commands)
        self.assertEqual(self.rows('--keys', '--commands'), keys + commands)
        self.assertIn('still down at the end: MOUSE1\n', self.run_tool(WHOLE1, '--keys')[1])

    def test_a_part_of_the_time(self):
        self.assertEqual(self.rows('--from', '0.12'), ['segment 1 ends', 'command: echo a', 'command: echo b',
                                                       self.rows()[-1]])
        self.assertEqual(self.rows('--from', '0.09', '--to', '0.1')[0], 'view: facing 90.0 to 87.0 (3 left), tilt 0.0 '
                         'to 0.0, in 0.05 s, mouse 11 right, 3 down in 2 moves')
        self.assertEqual(self.rows('--to', '0', '--keys'), ['w down'])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            ar.main(['x.awr', '--from', '2', '--to', '1'])
        self.assertEqual(stop.exception.code, 2)

    def test_the_json_holds_the_same_records(self):
        code, out, _ = self.run_tool(WHOLE1, '--json')
        got = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual((got['whole'], got['problem'], got['build'], got['seed'], got['frames'], got['seconds_read']),
                         (True, None, '0.0.78', 777, 4, 0.2))
        self.assertEqual(got['segments'], [[1, 3]])
        self.assertEqual(got['events'], played(WHOLE1)[1])
        got = json.loads(self.run_tool(WHOLE1[:80], '--json')[1])
        self.assertEqual((got['whole'], got['problem']['kind'], got['problem']['at']), (False, 'cut', 80))

    def test_no_recording(self):
        for raw in (b'', b'AWR', b'#% macro 1\n'):
            code, out, err = self.run_tool(raw)
            self.assertEqual((code, out), (2, ''))
            self.assertIn('it does not begin with AWR1 or AWR2', err)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(ar.main([str(ROOT / 'no-such.awr')]), 2)
        self.assertIn('no-such.awr', err.getvalue())


if __name__ == '__main__':
    unittest.main()
