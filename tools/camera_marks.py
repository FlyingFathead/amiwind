#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Named camera marks (dbg cam mark / recall / list): the marks file format, checked the way the engine reads it.

docs/CAMERA_MARKS.md describes the file. The public marks are config/camera-marks.txt (copied onto the boot disk
as id1/camera-marks.txt by tools/build_aga.py); private marks are saves/camera-marks.txt in the game folder,
written by dbg cam mark. The engine's reader is engine/aga/src/aw_cam_rules.c; both refuse the same lines.

  python3 tools/camera_marks.py check [FILE ...]     validate (default: config/camera-marks.txt)
  python3 tools/camera_marks.py show NAME [FILE]     one mark as JSON
  python3 tools/camera_marks.py from-register NAME=ID[@N] ... [--out FILE]
                                                     a marks file from the bug register's place rows (below)

FROM THE REGISTER (RENDER-OVERFLOW-GUARD-73): a register entry (docs/bugs/bugs.json and its archives) carries the
place a fault was seen at as typed rows, copied from the debug HUD: "map" (the map id the engine loaded) and
"coordinates" (local_xyz, the compass heading and the tilt P:). from-register writes the marks file a session recalls
from exactly those rows, so a spot is never typed again or taken from memory: NAME=ID is the entry's own place,
NAME=ID@N the place of its Nth sighting ("reports", counted from 1). The HUD shows the compass heading
anglemod(90 - yaw) (engine aw_hud.c compass_heading), so the mark's yaw is (90 - heading) mod 360; its pitch is the
HUD's P: (the view's pitch, cl.viewangles); its point is the local position, the player's origin the HUD prints. A row
that is missing (no map, no local position, no heading or no tilt) or that a mark cannot hold (a tilt past 89 degrees,
a map id a mark cannot name) is refused with the reason: an unrecorded spot is never guessed or clamped.
A mark's pitch is the player's look range, 89 up to 89 down (engine/aga/src/aw_look.h, PLAYER-LOOK-RANGE-ORIGINAL-76;
-80..80 until v0.0.76-dev4, so older files read the same); tests/test_look_range.py holds LOOK_UP and LOOK_DOWN equal to
the header's.
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'config' / 'camera-marks.txt'
COMPASS = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')      # the HUD's compass letters (engine aw_hud.c)
SPEC = re.compile(r'([A-Za-z0-9_.-]{1,31})=([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+)(?:@(\d+))?\Z')
MAGIC = 'AWCM1'
LINE_LIMIT = 383            # characters per line without the line end (AW_CAM_LINE 384)
FILE_LIMIT = 16384          # bytes per file (AW_CAM_FILE_BYTES)
NOTE_LIMIT = 159
NAME = re.compile(r'[A-Za-z0-9_.-]{1,31}\Z')
MAP = re.compile(r'[a-z0-9_]{1,15}\Z')
NUMBER = re.compile(r'[0-9+.-]{1,23}\Z')
GLOBAL_BOUND = 2000000.0
LOCAL_BOUND = 32768.0
LOOK_UP = 89                # degrees up at most, a pitch of -89 (aw_look.h AW_LOOK_UP)
LOOK_DOWN = 89              # degrees down at most (aw_look.h AW_LOOK_DOWN)
FIELDS = ('name', 'place', 'position', 'view', 'time', 'headlamp', 'fog', 'note')


class MarkError(ValueError):
    pass


def _numbers(text, most, bound, what):
    if not text or '  ' in text or text.startswith(' ') or text.endswith(' '):
        raise MarkError(f'{what}: numbers separated by single spaces: {text!r}')
    values = []
    for token in text.split(' '):
        if not NUMBER.match(token):
            raise MarkError(f'{what}: not a number: {token!r}')
        try:
            value = float(token)
        except ValueError:
            raise MarkError(f'{what}: not a number: {token!r}') from None
        if not -bound <= value <= bound:
            raise MarkError(f'{what}: {token} outside +-{bound:g}')
        values.append(value)
    if len(values) > most:
        raise MarkError(f'{what}: at most {most} numbers: {text!r}')
    return values


def parse_line(line):
    """A mark as a dict, None for a comment or an empty line; MarkError names the field and value."""
    if not line or line.startswith('#'):
        return None
    if len(line) > LINE_LIMIT:
        raise MarkError(f'line longer than {LINE_LIMIT} characters')
    if any(not 32 <= ord(c) <= 126 for c in line):
        raise MarkError('only printable ASCII')
    fields = line.split('|')
    if len(fields) != len(FIELDS):
        raise MarkError(f'{len(fields)} fields, expected {len(FIELDS)} ({"|".join(FIELDS)})')
    name, place, position, view, time, headlamp, fog, note = fields
    if not NAME.match(name):
        raise MarkError(f'name: {name!r} (1..31 of A-Z a-z 0-9 _ - .)')
    mark = {'name': name}
    if place == 'global':
        point = _numbers(position, 3, GLOBAL_BOUND, 'position')
        if len(point) < 2:
            raise MarkError(f'position: X Y [Z] for a global mark: {position!r}')
        mark.update(place='global', point=point)
    else:
        if not MAP.match(place):
            raise MarkError(f'place: "global" or a map name (a-z 0-9 _, 1..15): {place!r}')
        point = _numbers(position, 3, LOCAL_BOUND, 'position')
        if len(point) != 3:
            raise MarkError(f'position: X Y Z for a map mark: {position!r}')
        mark.update(place=place, point=point)
    angles = _numbers(view, 2, 360, 'view')
    if len(angles) != 2 or not 0 <= angles[0] < 360 or not -LOOK_UP <= angles[1] <= LOOK_DOWN:
        raise MarkError(f'view: YAW 0..<360 PITCH -{LOOK_UP}..{LOOK_DOWN}: {view!r}')
    mark.update(yaw=angles[0], pitch=angles[1])
    if time == '-':
        mark['time'] = None
    elif re.fullmatch(r'[0-9]{4}', time) and int(time[:2]) <= 23 and int(time[2:]) <= 59:
        mark['time'] = time
    else:
        raise MarkError(f'time: HHMM 0000..2359 or -: {time!r}')
    if headlamp not in ('on', 'off', '-'):
        raise MarkError(f'headlamp: on/off/-: {headlamp!r}')
    mark['headlamp'] = None if headlamp == '-' else headlamp == 'on'
    if fog == '-':
        mark['fog'] = None
    elif re.fullmatch(r'[0-9]{3,4}', fog) and 100 <= int(fog) <= 4096:
        mark['fog'] = int(fog)
    else:
        raise MarkError(f'fog: 100..4096 or -: {fog!r}')
    if len(note) > NOTE_LIMIT:
        raise MarkError(f'note longer than {NOTE_LIMIT} characters')
    mark['note'] = note
    return mark


def parse(raw, label='camera marks'):
    """The marks of a file's bytes, in order; MarkError names the line."""
    if len(raw) > FILE_LIMIT:
        raise MarkError(f'{label}: {len(raw)} bytes > {FILE_LIMIT}')
    if b'\r' in raw:
        raise MarkError(f'{label}: CR bytes (LF line ends only)')
    try:
        text = raw.decode('ascii')
    except UnicodeDecodeError:
        raise MarkError(f'{label}: not ASCII') from None
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    if not lines or lines[0] != MAGIC:
        raise MarkError(f'{label}: first line must be {MAGIC}')
    marks, seen = [], {}
    for number, line in enumerate(lines[1:], start=2):
        try:
            mark = parse_line(line)
        except MarkError as error:
            raise MarkError(f'{label} line {number}: {error}') from None
        if mark is None:
            continue
        key = mark['name'].lower()
        if key in seen:
            raise MarkError(f'{label} line {number}: name {mark["name"]!r} again (first on line {seen[key]})')
        seen[key] = number
        marks.append(mark)
    return marks


def load(path=PUBLIC):
    path = Path(path)
    return parse(path.read_bytes(), str(path.name))


# ------------------------------------------------------------------------------------------- from the bug register
def register_entries(root=ROOT):
    """{id: entry} of the register (docs/bugs/bugs.json, then its archives; the first entry of an id is kept).
    The register's paths live here, not at the top of the module: the image builder imports this module for parse()
    only, and a path at module level would count the register in the engine stage's key, so every register edit would
    rebuild the engine (tests/test_build_cache_repository.py test_docs_and_tracker_edits_reuse_every_stage)."""
    out = {}
    files = [Path(root) / 'docs/bugs/bugs.json'] + sorted((Path(root) / 'docs/bugs/archive').glob('*.json'))
    for f in files:
        try:
            data = json.loads(f.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        rows = data if isinstance(data, list) else data.get('bugs') or []
        for b in rows:
            if isinstance(b, dict) and b.get('id') and b['id'] not in out:
                out[b['id']] = b
    return out


def yaw_from_heading(heading):
    """The mark's yaw for the compass heading the debug HUD shows (the register's "heading"): the HUD prints
    anglemod(90 - yaw), so the yaw is 90 - heading, in 0 up to 360."""
    return (90 - heading) % 360


def number_text(value):
    """A number as a marks file holds it: a whole number plain, else at most two decimals."""
    v = round(float(value), 2)
    if v == int(v):
        return '%d' % int(v)
    return ('%.2f' % v).rstrip('0').rstrip('.')


def _whole(v, low, high):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == int(v) and low <= v <= high


def register_place(entry, report=None):
    """(map row, coordinates row, where it was seen) of a register entry: its own place, or with REPORT (1, 2, ...)
    the place of that sighting. MarkError names what is missing."""
    eid = entry.get('id', '?')
    if report is None:
        row, label = entry, eid
    else:
        reports = entry.get('reports') or []
        if not 1 <= report <= len(reports) or not isinstance(reports[report - 1], dict):
            raise MarkError('%s has no sighting %d (it has %d)' % (eid, report, len(reports)))
        row = reports[report - 1]
        label = '%s sighting %d (%s)' % (eid, report, row.get('version', 'version not recorded'))
    place_map, coords = row.get('map'), row.get('coordinates')
    if not isinstance(place_map, dict) or not place_map.get('id'):
        raise MarkError('%s: no map row (the map id the engine loaded): the spot was not recorded' % label)
    if not isinstance(coords, dict):
        raise MarkError('%s: no coordinates row: the spot was not recorded' % label)
    return place_map, coords, label


def mark_line(name, place_map, coords, label):
    """The marks file line for a register place: map mark at the local position, the view from the heading and the
    tilt, the clock, headlamp and fog left alone. MarkError names the field that is missing or out of range."""
    if not NAME.match(name):
        raise MarkError(f'name: {name!r} (1..31 of A-Z a-z 0-9 _ - .)')
    where = '%s, mark %s' % (label, name)
    mid = place_map.get('id')
    if not isinstance(mid, str) or not MAP.match(mid):
        raise MarkError('%s: map id %r is not a map name a mark can hold (a-z 0-9 _, 1..15)' % (where, mid))
    point = coords.get('local_xyz')
    if not (isinstance(point, list) and len(point) == 3 and
            all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in point)):
        raise MarkError('%s: no local_xyz (the local position of the debug HUD): the spot was not recorded' % where)
    if any(abs(v) > LOCAL_BOUND for v in point):
        raise MarkError('%s: local_xyz %r outside +-%g' % (where, point, LOCAL_BOUND))
    heading, pitch = coords.get('heading'), coords.get('pitch')
    if not _whole(heading, 0, 359):
        raise MarkError('%s: no heading (the compass heading of the debug HUD, 0..359): the view was not recorded'
                        % where)
    if not _whole(pitch, -90, 90):
        raise MarkError('%s: no pitch (the tilt P: of the debug HUD, -90..90): the view was not recorded' % where)
    if not -LOOK_UP <= pitch <= LOOK_DOWN:
        raise MarkError('%s: tilt P:%d is past the -%d..%d a mark holds; never clamped' % (where, pitch, LOOK_UP,
                                                                                            LOOK_DOWN))
    heading, pitch = int(heading), int(pitch)
    yaw = yaw_from_heading(heading)
    note = '%s: local %s, facing %s %03d, tilt P:%d (%s)' % (
        label, ' '.join(number_text(v) for v in point), COMPASS[((heading + 22) // 45) & 7], heading, pitch,
        'debug HUD' if coords.get('source') == 'hud' else 'from the %s' % coords.get('source', 'register'))
    note = note.replace('|', '/')
    if len(note) > NOTE_LIMIT:
        note = note[:NOTE_LIMIT - 3] + '...'
    line = '|'.join((name, mid, ' '.join(number_text(v) for v in point), '%s %s' % (number_text(yaw), pitch),
                     '-', '-', '-', note))
    parse_line(line)            # the same check as the engine's reader
    return line


def register_mark(entries, name, entry_id, report=None):
    """The marks file line NAME for the register entry ENTRY_ID (its own place, or its sighting REPORT)."""
    entry = entries.get(entry_id)
    if entry is None:
        raise MarkError('no register entry %s' % entry_id)
    place_map, coords, label = register_place(entry, report)
    return mark_line(name, place_map, coords, label)


def parse_spec(spec):
    """NAME=ID or NAME=ID@N as (name, id, report or None)."""
    m = SPEC.match(spec)
    if not m:
        raise MarkError('%r: NAME=REGISTER-ID or NAME=REGISTER-ID@N (N: the sighting, from 1)' % spec)
    return m.group(1), m.group(2), int(m.group(3)) if m.group(3) else None


def register_marks_file(specs, entries):
    """The bytes of a marks file holding SPECS [(name, entry id, report or None)], checked as the engine reads it."""
    lines = [MAGIC, '# written by tools/camera_marks.py from-register from the bug register\'s place rows; do not edit']
    for name, entry_id, report in specs:
        lines.append(register_mark(entries, name, entry_id, report))
    raw = ('\n'.join(lines) + '\n').encode('ascii')
    parse(raw, 'the marks from the register')
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check')
    check.add_argument('files', nargs='*', type=Path)
    show = sub.add_parser('show')
    show.add_argument('name')
    show.add_argument('file', nargs='?', type=Path, default=PUBLIC)
    reg = sub.add_parser('from-register')
    reg.add_argument('specs', nargs='+', help='NAME=REGISTER-ID or NAME=REGISTER-ID@N (the Nth sighting)')
    reg.add_argument('--out', type=Path, help='the marks file to write (default: printed)')
    reg.add_argument('--root', type=Path, default=ROOT, help='the repository whose register is read')
    args = parser.parse_args(argv)
    try:
        if args.command == 'from-register':
            raw = register_marks_file([parse_spec(s) for s in args.specs], register_entries(args.root))
            if args.out:
                args.out.write_bytes(raw)
                print(f'{args.out}: {len(args.specs)} marks from the register')
            else:
                sys.stdout.write(raw.decode('ascii'))
            return 0
        if args.command == 'check':
            for path in args.files or [PUBLIC]:
                marks = load(path)
                print(f'{path}: {len(marks)} marks OK')
            return 0
        for mark in load(args.file):
            if mark['name'].lower() == args.name.lower():
                print(json.dumps(mark, indent=1))
                return 0
        print(f'no mark {args.name!r} in {args.file}', file=sys.stderr)
        return 1
    except (MarkError, OSError) as error:
        print(f'camera marks: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
