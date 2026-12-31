#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The reader of the game's own recordings (GAME-RECORDER-61; docs/GAME_RECORDER.md "Reading a recording").

    python3 tools/awr_read.py FILE.awr [--json] [--from S] [--to S] [--keys] [--commands]

FILE is a recording the game's recorder wrote: a plain one (recordings/NNN.awr, "AWR1") or a macro's (awdbg/NAME.awr,
"AWR2", as the text the game writes or as its bytes). The output is a head (the build, the seed, the start, the length)
and then a list, one line an event, each with its time from the start in seconds and its frame number:

    key          a key or mouse button pressed or released, by the name bind gives it; the repeats of a held key are
                 counted on its release, with how long it was held
    command      a console command (a macro's) or a command line of the test channel (a plain recording's)
    view         a turn of the view: from and to, facing and tilt as the debug HUD shows them (0 north, 90 east; a tilt
                 above 0 looks down), with the mouse's moves that came with it. One line until the view has rested for
                 a quarter of a second or has turned 45 degrees; a change under a tenth of a degree waits for the next
    mouse        the mouse moved with the view at rest (the pointer of a window), summed until it rests or a key comes
    move         the way the player walks changed (forward, back, left, right, up, down), or he stopped
    segment      a benchmark segment begins or ends (a plain recording's)
    checkpoint   what the checkpoint holds: the place, the position on its map, the health and the world change list's
                 number; a macro's also magicka, fatigue, the bounty, the carried items, the attributes and the skills
                 (all of them on the first line shown, then those that changed)

--from and --to keep the events between two times, --keys only the keys, --commands only the commands (both: both).
--json writes the same as one JSON document, every checkpoint with all its fields.

The format is engine/aga/src/aw_recorder.c's and aw_macro_rules.h's: little-endian, a head of 64 bytes, a macro's start
place (256), the starting save, the frames, the checkpoints (48 bytes, a macro's 136) and a plain recording's segments
(aw_segment_rules.h). Bytes that do not fit it end the reading, with their offset and why; what came before them is
listed (after a damaged frame also the checkpoints up to it: the head says where they lie). A file cut short is read up
to its cut. Exit code 0: read whole; 1: damaged or cut short; 2: no recording, or not readable.
Standard library only; it reads the file and writes nothing.
"""
import argparse
import base64
import json
import math
import re
import struct
import sys
import textwrap
from pathlib import Path

import macro_library as ml   # the text form's and a macro's sizes, and its start place, read there already

TICKS = 10000                    # a frame's length is in 1/10000 s (aw_macro_rules.h AW_MACRO_FRAME_UNIT)
F_MOVE, F_KEYS, F_LINE, F_STEP, F_MOUSE = 1, 2, 4, 8, 16   # AW_MACRO_F_*
EVENTS = 32                      # AW_MACRO_EVENTS: key events a frame keeps
MICE = 32                        # AW_MACRO_MICE: mouse moves a frame keeps
LINE = 1024                      # AW_MACRO_LINE: command text a frame keeps
CHECK1 = 48                      # AW_MACRO_CHECK1_BYTES: a plain recording's checkpoint (a macro's: ml.AWR_CHECK)
CHECK_SPACE = 172800             # aw_recorder.c CHECK_SPACE: a recording's checkpoints at most, in bytes
STREAM_MAX = 2097152             # aw_recorder.c STREAM_MAX: its frames
SAVE_MAX = 4194304               # aw_save.h AW_SAVE_MAX_BYTES: its save
SEGMENTS = 16                    # aw_segment_rules.h AW_SEG_MAX

TURN = 65536                     # an angle's units in a full turn
SMALL = TURN // 3600             # a tenth of a degree: a change of the view under it waits for the next
WIDE = TURN // 8                 # 45 degrees: a turn past it goes on in the next line
REST = TICKS // 4                # a turn or a pointer move is over after a quarter of a second at rest

# keys.c keynames (Key_KeynumToString): the printable characters are their own names
KEYS = {9: 'TAB', 13: 'ENTER', 27: 'ESCAPE', 32: 'SPACE', 127: 'BACKSPACE', 128: 'UPARROW', 129: 'DOWNARROW',
        130: 'LEFTARROW', 131: 'RIGHTARROW', 132: 'ALT', 133: 'CTRL', 134: 'SHIFT', 147: 'INS', 148: 'DEL',
        149: 'PGDN', 150: 'PGUP', 151: 'HOME', 152: 'END', 239: 'MWHEELUP', 240: 'MWHEELDOWN', 241: 'ALT+M',
        255: 'PAUSE'}
KEYS.update({134 + n: 'F%d' % n for n in range(1, 13)})
KEYS.update({199 + n: 'MOUSE%d' % n for n in range(1, 4)})
KEYS.update({202 + n: 'JOY%d' % n for n in range(1, 5)})
KEYS.update({206 + n: 'AUX%d' % n for n in range(1, 33)})
# aw_statswin.c: the names and the order of the stats window
ATTRIBUTES = ('Strength', 'Intelligence', 'Willpower', 'Agility', 'Speed', 'Endurance', 'Personality', 'Luck')
SKILLS = ('Block', 'Armorer', 'Medium Armor', 'Heavy Armor', 'Blunt Weapon', 'Long Blade', 'Axe', 'Spear', 'Athletics',
          'Enchant', 'Destruction', 'Alteration', 'Illusion', 'Conjuration', 'Mysticism', 'Restoration', 'Alchemy',
          'Unarmored', 'Security', 'Sneak', 'Acrobatics', 'Light Armor', 'Short Blade', 'Marksman', 'Mercantile',
          'Speechcraft', 'Hand-to-hand')


class NoRecording(Exception):
    """The file is no recording at all."""


class Problem(Exception):
    """Where and why the reading ends: KIND "damaged" or "cut", AT a byte of OF ("file" or "recording": the bytes a
    macro's text holds)."""

    def __init__(self, kind, at, why, of='recording'):
        super().__init__(why)
        self.kind, self.at, self.why, self.of = kind, at, why, of


# ---------------------------------------------------------------------------------------------------------------------
# THE FILE

def key_name(number):
    """A key's name as keys.c Key_KeynumToString gives it; a number without one by its number."""
    return chr(number) if 32 < number < 127 else KEYS.get(number, 'key %d' % number)


def unwrap(raw):
    """(bytes, Problem or None) of a macro's recording in its text form, the line "AWR2 BYTES" and base64 lines
    (aw_macro_rules.c AW_MacroTextRead): the bytes up to the first character that does not fit; none of a line of the
    wrong length, where a character is missing or too many and nobody can say which."""
    head = re.match(rb'AWR2 ([0-9]{1,9})\n', raw)
    if not head:
        digits = re.match(rb'AWR2 [0-9]*', raw).end()
        if digits == len(raw):
            return b'', Problem('cut', len(raw), 'the file ends in its first line', 'file')
        return b'', Problem('damaged', digits, 'its first line is not "AWR2 BYTES"', 'file')
    want, out, at, padded, good = int(head.group(1)), bytearray(), head.end(), False, 0
    while at < len(raw):
        end = raw.find(b'\n', at)
        whole = end >= 0
        line = raw[at:end if whole else len(raw)].rstrip(b'\r')
        good, why = re.match(rb'[A-Za-z0-9+/]*={0,2}', line).end(), None
        if padded and line:
            good, why = 0, 'more text after the padding'
        elif good < len(line):
            why = ('a character that is not base64' if not re.match(rb'[A-Za-z0-9+/=]', line[good:good + 1]) else
                   'padding inside the text')
        elif good > ml.AWR_LINE:
            good, why = 0, 'a line of %d characters (at most %d)' % (good, ml.AWR_LINE)
        elif good % 4 and whole:
            good, why = 0, 'a line of %d characters, not whole groups of 4' % good
        out += base64.b64decode(line[:good // 4 * 4])
        if len(out) > want:
            return bytes(out[:want]), Problem('damaged', at, 'more bytes than its first line says (%d)' % want, 'file')
        if why:
            return bytes(out), Problem('damaged', at + good, why, 'file')
        padded = line.endswith(b'=')
        at = end + 1 if whole else len(raw)
    if len(out) < want:
        return bytes(out), Problem('cut', len(raw), 'the text holds %d of its %d bytes' % (len(out), want), 'file')
    if good % 4:     # (a last line without its end)
        return bytes(out), Problem('damaged', len(raw) - good % 4, 'text after its last byte', 'file')
    return bytes(out), None


def frame_record(data, at, end, cut):
    """(record, the next one's offset) of the frame stream at AT (aw_macro_rules.c AW_MacroRecordRead): a console
    command {text}, or a frame {length, input, and what it holds of move, view, lines}. END ends the stream, or the file
    (CUT). Flags and key states the recorder never writes, which the engine passes over, are damage here."""
    def need(to, what):
        if to > end:
            raise Problem('cut', end, 'in %s' % what) if cut else \
                Problem('damaged', at, '%s run past the end of the frames' % what)

    need(at + 3, 'a frame\'s flags and length')
    flags, length = struct.unpack_from('<BH', data, at)
    p = at + 3
    if flags == F_STEP:
        if not 1 <= length <= ml.STEP_TEXT:
            raise Problem('damaged', at + 1, 'a console command of %d characters (1 to %d)' % (length, ml.STEP_TEXT))
        need(p + length, 'a console command\'s characters')
        text = data[p:p + length]
        if 0 in text:
            raise Problem('damaged', p + text.index(0), 'a zero byte in a console command')
        return {'text': text.decode('latin-1')}, p + length
    if flags & ~(F_MOVE | F_KEYS | F_LINE | F_MOUSE):
        raise Problem('damaged', at, 'the flags 0x%02x, which no frame has' % flags)
    out, keys, mice = {'length': length, 'input': []}, [], []
    if flags & F_MOVE:
        need(p + 12, 'a frame\'s move and view')
        v = struct.unpack_from('<6h', data, p)
        out['move'], out['view'] = v[:3], v[3:5]     # (the roll is the engine's own, never the player's)
        p += 12
    if flags & F_KEYS:
        need(p + 1, 'a frame\'s key events')
        count = data[p]
        if count > EVENTS:
            raise Problem('damaged', p, '%d key events in one frame (at most %d)' % (count, EVENTS))
        need(p + 1 + 2 * count, 'a frame\'s key events')
        keys = [(data[p + 1 + 2 * i], data[p + 2 + 2 * i]) for i in range(count)]
        for i, (_, down) in enumerate(keys):
            if down > 1:
                raise Problem('damaged', p + 2 + 2 * i, 'a key event that is neither a press nor a release (%d)' % down)
        p += 1 + 2 * count
    if flags & F_MOUSE:
        need(p + 1, 'a frame\'s mouse moves')
        count = data[p]
        if not 1 <= count <= MICE:
            raise Problem('damaged', p, '%d mouse moves in one frame (1 to %d)' % (count, MICE))
        need(p + 1 + 5 * count, 'a frame\'s mouse moves')
        mice = [struct.unpack_from('<Bhh', data, p + 1 + 5 * i) for i in range(count)]
        for i, (before, _, _) in enumerate(mice):
            if before > len(keys) or (i and before < mice[i - 1][0]):
                raise Problem('damaged', p + 1 + 5 * i, 'a mouse move out of the order of the frame\'s keys')
        p += 1 + 5 * count
    for i in range(len(keys) + 1):      # as AW_RecorderInput plays them: the moves before key event I, then the key
        out['input'] += [('mouse', dx, dy) for before, dx, dy in mice if before == i]
        out['input'] += [('key',) + k for k in keys[i:i + 1]]
    if flags & F_LINE:
        need(p + 2, 'a frame\'s command lines')
        count = struct.unpack_from('<H', data, p)[0]
        if count > LINE:
            raise Problem('damaged', p, 'command lines of %d characters (at most %d)' % (count, LINE))
        need(p + 2 + count, 'a frame\'s command lines')
        out['lines'] = [t for t in data[p + 2:p + 2 + count].decode('latin-1').split('\n') if t]
        p += 2 + count
    return out, p


def checkpoint(data, at, macro):
    """The checkpoint at AT (aw_macro_rules.c AW_MacroCheckGet), every field it holds."""
    frame, x, y, z, health, changes = struct.unpack_from('<I4fI', data, at)
    cell = data[at + 24:at + 48]
    if 0 not in cell:
        raise Problem('damaged', at + 24, 'a checkpoint\'s place without its end')
    out = {'at': frame, 'place': cell[:cell.index(0)].decode('latin-1'), 'position': [x, y, z], 'health': health,
           'world_changes': '%08x' % changes}
    numbers = [x, y, z, health]
    if macro:
        out['magicka'], out['fatigue'], out['bounty'], out['items'] = struct.unpack_from('<2f2i', data, at + 48)
        out['attributes'] = dict(zip(ATTRIBUTES, struct.unpack_from('<8h', data, at + 64)))
        out['skills'] = dict(zip(SKILLS, struct.unpack_from('<27h', data, at + 80)))
        out['after_commands'] = data[at + 134] != 0
        numbers += [out['magicka'], out['fatigue']]
    if not all(math.isfinite(v) for v in numbers):
        raise Problem('damaged', at, 'a checkpoint with a position or a bar that is no number')
    return out


def segments(data, at, frames):
    """[(first frame, end frame)] of a plain recording's segment block at AT, to the file's end (aw_segment_rules.c
    AW_SegBlockGet)."""
    left = len(data) - at
    if data[at:at + 4] != b'AWS1'[:left]:
        raise Problem('damaged', at, 'bytes after the checkpoints that are no segment block')
    if left < 8:
        raise Problem('cut', len(data), 'in its segment block')
    count = struct.unpack_from('<I', data, at + 4)[0]
    if not 1 <= count <= SEGMENTS:
        raise Problem('damaged', at + 4, 'a segment block of %d segments (1 to %d)' % (count, SEGMENTS))
    if left < 8 + 8 * count:
        raise Problem('cut', len(data), 'in its segment block')
    if left > 8 + 8 * count:
        raise Problem('damaged', at + 8 + 8 * count, 'bytes after its last segment')
    out, last = [], 0
    for i in range(count):
        first, end = struct.unpack_from('<2I', data, at + 8 + 8 * i)
        if first < last or end <= first or end > frames:
            raise Problem('damaged', at + 8 + 8 * i, 'a segment of frames %d to %d (after %d, within %d)' %
                          (first, end, last, frames))
        out.append((first, end))
        last = end
    return out


def read(raw):
    """The recording in RAW: {format, text, bytes, build, seed, save, start, frames, checkpoints (what its head says),
    records, checks, marks, problem}, read up to its end or its problem. NoRecording when RAW is none."""
    if raw[:4] not in (b'AWR1', b'AWR2'):
        raise NoRecording('it does not begin with AWR1 or AWR2')
    text = raw[:5] == b'AWR2 '       # a build's name follows the four letters in the bytes, never a blank
    data, wrong = unwrap(raw) if text else (raw, None)
    out = {'format': raw[:4].decode(), 'text': text, 'bytes': len(raw), 'records': [], 'checks': [], 'marks': [],
           'problem': None}
    try:
        contents(data, raw[:4] == b'AWR2', out)
    except Problem as e:
        out['problem'] = e
    # damage inside the bytes comes before the text's end; the text's own damage says more than the cut it leaves
    if wrong and (not out['problem'] or (out['problem'].kind == 'cut' and wrong.kind == 'damaged')):
        out['problem'] = wrong
    return out


def contents(data, macro, out):
    """The recording's BYTES into OUT, in the file's order, until a Problem."""
    size = len(data)
    if size < ml.AWR_HEAD:
        raise Problem('cut', size, 'in its head')
    if data[:4] != (b'AWR2' if macro else b'AWR1'):
        raise Problem('damaged', 0, 'its text holds no macro\'s recording')
    if 0 not in data[4:36]:
        raise Problem('damaged', 4, 'a build name without its end')
    seed, profile, sequence, frames, checks, save, stream = struct.unpack_from('<7I', data, 36)
    each = ml.AWR_CHECK if macro else CHECK1
    for at, what, value, most in ((52, 'checkpoints', checks, CHECK_SPACE // each),
                                  (56, 'bytes of save', save, SAVE_MAX), (60, 'bytes of frames', stream, STREAM_MAX)):
        if value > most:
            raise Problem('damaged', at, 'a head of %d %s (at most %d)' % (value, what, most))
    out.update(build=data[4:36].split(b'\0')[0].decode('latin-1'), seed=seed, frames=frames, checkpoints=checks,
               save={'bytes': save, 'profile': profile, 'sequence': sequence},
               full=ml.AWR_HEAD + (ml.AWR_PLACE if macro else 0) + save + stream + checks * each)
    at = ml.AWR_HEAD
    if macro:
        if size < at + ml.AWR_PLACE:
            raise Problem('cut', size, 'in its start place')
        try:
            out['start'] = ml.recording_place(data)
        except ml.MacroError as e:
            raise Problem('damaged', at, str(e))
        at += ml.AWR_PLACE
    if size < at + save:
        raise Problem('cut', size, 'in its save')
    at += save
    end, wrong, kept = at + stream, None, 0
    checks_end = end + checks * each
    try:
        while at < min(end, size):
            record, at = frame_record(data, at, min(end, size), size < end)
            out['records'].append(record)
            kept += 'length' in record
        if size < end:
            raise Problem('cut', size, 'in its frames')
        if kept != frames:
            raise Problem('damaged', 48, 'a head of %d frames where the file holds %d' % (frames, kept))
    except Problem as e:
        if e.kind == 'cut' or size < checks_end:
            raise
        wrong = e       # the head says where the checkpoints lie: those up to the damaged frame are still read
    last = 0
    for i in range(checks):
        at = end + i * each
        if size < at + each:
            raise Problem('cut', size, 'in checkpoint %d of %d' % (i + 1, checks))
        try:
            check = checkpoint(data, at, macro)
            if not last <= check['at'] <= frames:
                raise Problem('damaged', at, 'checkpoint %d at frame %d (from %d to %d)' %
                              (i + 1, check['at'], last, frames))
        except Problem as e:
            raise wrong or e
        last = check['at']
        if not wrong or last <= kept:
            out['checks'].append(check)
    if wrong:
        raise wrong
    if size > checks_end:
        if macro:
            raise Problem('damaged', checks_end, 'bytes after its last checkpoint')
        out['marks'] = segments(data, checks_end, frames)


# ---------------------------------------------------------------------------------------------------------------------
# WHAT WAS PLAYED

def facing(yaw):
    """The compass heading of a view (aw_hud.c compass_heading: yaw 0 is east) in degrees, one decimal."""
    return round((90 - yaw * 360 / TURN) % 360, 1) % 360


def degrees(units):
    return round(units * 360 / TURN, 1) + 0.0   # (no "-0.0")


class Timeline:
    """The recording's events in their order. A turn and a pointer move are listed where they begin, and grow there."""

    def __init__(self, checks, marks):
        self.events, self.held = [], {}
        self.now = self.frame = 0            # ticks and frames before the frame at hand
        self.checks, self.checked = checks, 0
        self.marks = sorted([(end, 0, i, 'ends') for i, (_, end) in enumerate(marks, 1)] +
                            [(first, 1, i, 'begins') for i, (first, _) in enumerate(marks, 1)])
        self.view = self.seen = None         # the view listed last, and the last frame's
        self.turn = self.sweep = None
        self.going = (0, 0, 0)

    def add(self, what, **more):
        self.events.append(dict(time=self.now / TICKS, frame=self.frame, what=what, **more))
        return self.events[-1]

    def arrive(self, commands_first=False):
        """The segments' marks and the checkpoints at this frame; COMMANDS_FIRST: not the one after its commands."""
        while self.marks and self.marks[0][0] <= self.frame:
            _, _, number, how = self.marks.pop(0)
            self.add('segment', number=number, mark=how)
        while self.checked < len(self.checks) and self.checks[self.checked]['at'] <= self.frame:
            check = self.checks[self.checked]
            if commands_first and check.get('after_commands'):
                break
            self.checked += 1
            self.add('checkpoint', number=self.checked, **{k: v for k, v in check.items() if k != 'at'})

    def play(self, record):
        if 'text' in record:
            self.arrive(commands_first=True)
            self.add('command', text=record['text'])
            return
        self.arrive()
        end = self.now + record['length']
        if self.turn and (self.turn['full'] or self.now - self.turn['last'] >= REST):
            self.turn = None
        if self.sweep and self.now - self.sweep['last'] >= REST:
            self.sweep = None
        if 'view' in record:
            self.look(record['view'], end)
        for event in record['input']:
            if event[0] == 'key':
                self.sweep = None
                self.key(*event[1:])
            else:
                self.mouse(*event[1:], end)
        for line in record.get('lines', ()):
            self.add('command', text=line)
        if 'move' in record:
            self.walk(record['move'])
        self.now = end
        self.frame += 1

    def key(self, number, down):
        if down and number in self.held:
            self.held[number][1] += 1       # the keyboard's repeat of a held key
            return
        event = self.add('key', key=key_name(number), number=number, down=bool(down))
        if down:
            self.held[number] = [self.now, 0]
        elif number in self.held:
            since, repeats = self.held.pop(number)
            event.update(held=(self.now - since) / TICKS, repeats=repeats)

    def look(self, view, end):
        """The view after this frame: a turn begins (a tenth of a degree from the last view listed) or goes on, however
        slowly, until the view rests."""
        pitch, yaw = view
        if self.view is None:
            self.add('view', to={'facing': facing(yaw), 'tilt': degrees(pitch)})
            self.view = self.seen = view
            return
        moved, self.seen = view != self.seen, view
        down, left = pitch - self.view[0], (yaw - self.view[1] + TURN // 2) % TURN - TURN // 2
        if not moved or (not self.turn and max(abs(down), abs(left)) < SMALL):
            return
        if not self.turn:
            self.sweep = None
            was = {'facing': facing(self.view[1]), 'tilt': degrees(self.view[0])}
            self.turn = {'event': self.add('view', **{'from': was}), 'began': self.now, 'right': 0, 'down': 0}
        turn = self.turn
        turn['right'] -= left
        turn['down'] += down
        turn['last'] = end
        turn['event'].update(to={'facing': facing(yaw), 'tilt': degrees(pitch)}, right=degrees(turn['right']),
                             seconds=(end - turn['began']) / TICKS)
        self.view = view
        turn['full'] = max(abs(turn['right']), abs(turn['down'])) >= WIDE

    def mouse(self, dx, dy, end):
        """A move of the mouse: the turn's it came with, else the pointer's."""
        motion = self.turn
        if not motion:
            if not self.sweep:
                self.sweep = {'event': self.add('mouse'), 'began': self.now}
            motion = self.sweep
            motion['last'] = end
            motion['event']['seconds'] = (end - motion['began']) / TICKS
        sums = motion['event'].setdefault('mouse', {'right': 0, 'down': 0, 'moves': 0})
        sums['right'] += dx
        sums['down'] += dy
        sums['moves'] += 1

    def walk(self, move):
        going = tuple((v > 0) - (v < 0) for v in move)
        if going != self.going:
            words = (('forward', 'back'), ('right', 'left'), ('up', 'down'))
            self.add('move', going=[pair[0 if v > 0 else 1] for pair, v in zip(words, going) if v])
            self.going = going


def story(recording):
    """(events, the keys still down at the end, the seconds read) of a recording (read)."""
    line = Timeline(recording['checks'], recording['marks'])
    for record in recording['records']:
        line.play(record)
    line.arrive()
    return line.events, [key_name(k) for k in line.held], line.now / TICKS


# ---------------------------------------------------------------------------------------------------------------------
# THE OUTPUT

def shown(text):
    """TEXT on one line: a character that does not print by its code."""
    return ''.join(c if c.isprintable() else '\\x%02x' % ord(c) for c in text)


def number(value):
    return '%g' % round(value, 2)


def side(value, more, less):
    return '%s %s' % (number(abs(value)), more if value >= 0 else less)


def mouse_text(mouse):
    return '%s, %s in %d move%s' % (side(mouse['right'], 'right', 'left'), side(mouse['down'], 'down', 'up'),
                                    mouse['moves'], '' if mouse['moves'] == 1 else 's')


def stats_text(check, before):
    """The attributes and skills of a macro's checkpoint: every one, or those that changed since BEFORE."""
    rows = []
    for kind in ('attributes', 'skills'):
        if before is None:
            rows.append('%s: %s' % (kind, ', '.join('%s %d' % kv for kv in check[kind].items())))
        else:
            rows += ['%s %d, was %d' % (k, v, before[kind][k]) for k, v in check[kind].items() if v != before[kind][k]]
    return rows


def event_text(e, count, before):
    """The lines of event E: COUNT the recording's checkpoints, BEFORE the checkpoint shown last."""
    what = e['what']
    if what == 'key':
        if e['down']:
            return ['%s down' % e['key']]
        repeats = ', %d repeats' % e['repeats'] if e.get('repeats') else ''
        return ['%s up%s%s' % (e['key'], ', held %.2f s' % e['held'] if 'held' in e else '', repeats)]
    if what == 'command':
        return ['command: %s' % shown(e['text'])]
    if what == 'mouse':
        return ['mouse: %s, %.2f s' % (mouse_text(e['mouse']), e['seconds'])]
    if what == 'move':
        return ['moves %s' % ' and '.join(e['going']) if e['going'] else 'stops']
    if what == 'segment':
        return ['segment %d %s' % (e['number'], e['mark'])]
    if what == 'view':
        to = e['to']
        if 'from' not in e:
            return ['view: facing %.1f, tilt %.1f' % (to['facing'], to['tilt'])]
        return ['view: facing %.1f to %.1f (%s), tilt %.1f to %.1f, in %.2f s%s' % (
            e['from']['facing'], to['facing'], side(e['right'], 'right', 'left'), e['from']['tilt'], to['tilt'],
            e['seconds'], ', mouse %s' % mouse_text(e['mouse']) if 'mouse' in e else '')]
    row = 'checkpoint %d of %d: %s, at %s, health %s' % (
        e['number'], count, shown(e['place']) or 'no place', ' '.join('%.1f' % v for v in e['position']),
        number(e['health']))
    if 'magicka' in e:
        row += ', magicka %s, fatigue %s, bounty %d, %d items carried' % (number(e['magicka']), number(e['fatigue']),
                                                                         e['bounty'], e['items'])
    row += ', world changes %s' % e['world_changes']
    return [row] + (stats_text(e, before) if 'magicka' in e else [])


def start_text(r):
    """Where the recording starts: a macro's start place, or a plain one's first checkpoint (it keeps no map)."""
    s = r.get('start')
    if s:
        parts = ['map %s' % s['map']] + [s[k] for k in ('type', 'game') if k in s]
        parts += ['%s %s' % (k, s[k]) for k in ('cell', 'region') if k in s]
        parts += ['%s %d %d %d' % ((k,) + tuple(s[k])) for k in ('local', 'global') if k in s]
        return shown(', '.join(parts + ['facing %d' % s['facing'], 'tilt %d' % s['tilt']]))
    if r['checks']:
        c = r['checks'][0]
        return shown('%s, at %s (its first checkpoint; a plain recording names no map)' % (
            c['place'], ' '.join('%.1f' % v for v in c['position'])))
    return 'not known (no checkpoint read)'


def problem_text(r):
    """How the reading ended, in one line."""
    e = r['problem']
    if not e:
        return 'read whole'
    where = 'byte %d of %s' % (e.at, 'the file' if e.of == 'file' or not r['text'] else 'the bytes its text holds')
    if e.kind == 'cut':
        full = ' (the whole is %d)' % r['full'] if 'full' in r and e.of != 'file' else ''
        return 'CUT SHORT at %s%s: %s' % (where, full, e.why)
    return 'DAMAGED at %s: %s' % (where, e.why)


def listing(name, r, events, held, seconds, kept):
    """The readable list: the head, the events KEPT, how the reading ended."""
    form = 'a macro\'s recording' if r['format'] == 'AWR2' else 'a plain recording'
    rows = ['recording   %s: %s (%s%s, %d bytes)' % (shown(name), form, r['format'], ', as text' if r['text'] else '',
                                                    r['bytes'])]
    if 'build' in r:
        frames = sum('length' in x for x in r['records'])
        part = '' if not r['problem'] else ' read, of %d frames and %d checkpoints' % (r['frames'], r['checkpoints'])
        rows += ['build       v%s' % shown(r['build']), 'seed        %d' % r['seed'],
                 'save        %(bytes)d bytes, profile %(profile)d, sequence %(sequence)d' % r['save'],
                 'start       %s' % start_text(r),
                 'length      %.3f s, %d frames, %d checkpoints%s' % (seconds, frames, len(r['checks']), part)]
    rows += ['', '%10s %7s  %s' % ('seconds', 'frame', 'what')]
    before = None
    for e in kept:
        texts = event_text(e, r['checkpoints'], before)
        rows.append('%10.3f %7d  %s' % (e['time'], e['frame'], texts[0]))
        rows += [' ' * 22 + t for text in texts[1:] for t in textwrap.wrap(text, 96, subsequent_indent='  ')]
        before = e if e['what'] == 'checkpoint' else before
    if len(kept) < len(events):
        rows.append('(%d of %d events shown)' % (len(kept), len(events)))
    if held:
        rows.append('still down at the end: %s' % ', '.join(held))
    return '\n'.join(rows + ['', problem_text(r)])


def document(name, r, events, held, seconds, kept):
    """The same as records."""
    e = r['problem']
    out = {'file': name, 'format': r['format'], 'text': r['text'], 'bytes': r['bytes']}
    out.update({k: r[k] for k in ('build', 'seed', 'save', 'start', 'frames', 'checkpoints') if k in r})
    out.update(seconds_read=seconds, frames_read=sum('length' in x for x in r['records']),
               checkpoints_read=len(r['checks']), segments=[list(m) for m in r['marks']], events=kept,
               events_read=len(events), still_down=held, whole=not e,
               problem=e and {'kind': e.kind, 'at': e.at, 'of': e.of, 'why': e.why})
    return json.dumps(out, indent=1)


def main(argv=None):
    parser = argparse.ArgumentParser(description='What was played in a recording of the game (.awr), as a list.')
    parser.add_argument('file', help='recordings/NNN.awr, or a macro\'s awdbg/NAME.awr')
    parser.add_argument('--json', action='store_true', help='the same as one JSON document')
    parser.add_argument('--from', dest='since', type=float, default=0, metavar='S', help='events from second S on')
    parser.add_argument('--to', dest='until', type=float, default=math.inf, metavar='S', help='events up to second S')
    parser.add_argument('--keys', action='store_true', help='only the keys and mouse buttons')
    parser.add_argument('--commands', action='store_true', help='only the commands')
    args = parser.parse_args(argv)
    if not args.since <= args.until:
        parser.error('--from %g is after --to %g' % (args.since, args.until))
    path = Path(args.file)
    try:
        recording = read(path.read_bytes())
    except (OSError, NoRecording) as e:
        print('awr_read: %s: %s' % (path, e.strerror if isinstance(e, OSError) else e), file=sys.stderr)
        return 2
    events, held, seconds = story(recording)
    only = [k for k, on in (('key', args.keys), ('command', args.commands)) if on]
    kept = [e for e in events if (not only or e['what'] in only) and
            e['time'] + e.get('seconds', 0) >= args.since and e['time'] <= args.until]
    print((document if args.json else listing)(path.name, recording, events, held, seconds, kept))
    return 1 if recording['problem'] else 0


if __name__ == '__main__':
    sys.exit(main())
