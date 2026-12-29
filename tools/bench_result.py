# SPDX-License-Identifier: GPL-3.0-only
"""Read a benchmark result file into a JSON row (docs/HALLOWEEN.md "The benchmark", docs/REAL_HARDWARE.md).

`aw bench halloween` writes, once after its 600 frames, bench/halloween-<build>-<nnn>.txt in the game folder of the
game disk (engine/aga/src/aw_halloween.c bench_write). The file is plain text, one "key values" line each:

    AWBENCH1 halloween
    scene dagoth
    build 0.0.62-dev1
    title AmiWind v0.0.62-dev1 ...
    cpu 68040
    fast_ram_mb 32
    settings screen 320x256 viewsize 100 fov 90 fog 1
    step_s 0.100
    summary HALLOWEEN BENCH dagoth: avg ... (the console line, word for word)
    all frames 600 seconds 121.210 avg 4.95 min 0.40 low1 0.62
    drawing frames 598 seconds 120.000 avg 4.98 min 0.45 low1 0.70
    disk frames 2 ms 812.30 worst_ms 500.40 worst_frame 12 lookups 14 reads 30
    slowest 12 2500.00 500.40          (frame, ms, disk ms; up to five, slowest first)
    times frame ms disk_ms
    1 201.30 0.00                       (every frame)
    ...
    end

"all" counts every frame; "drawing" only the frames that waited on nothing from the disk (the headline frame rate);
"disk" is the disk side on its own. This reader parses the file, checks the figures against the frame times (a
damaged or cut file is refused) and prints one JSON row per file; --append adds the rows to a JSON-lines file once
each (a file already there, by its SHA-256, is not added again, nor the same file named twice).

The checks, each to one unit of the last digit the file prints (frame times and waits in ms with two decimals, the
seconds with three, the figures with two): every line once and every name once on its line, the frame lines there and
at least one frame; every value a finite number, none below zero (-0.00 is zero); the drawing and the disk frames
within the run and adding up to all of its frames; no more frames showing a wait than the disk line counts; each
average its own frames over its own seconds; the seconds the sum of the frame times; the disk total the sum of the
waits (nought with no frame that waited, as the engine adds only the frames that waited), the worst wait and the
slowest frames the ones in the times. A wait under 0.005 ms prints as 0.00, so rounding can hide a wait but never
make one: when the disk line counts more waits than the times show, which frames waited cannot be told from the
samples, so the drawing figures must lie within what the times allow either way and the row says
"drawing_split": "unproven" ("hidden_waits": how many) instead of "proven"; "none" when no frame was a drawing frame.
A comparison of the drawing figures takes only rows whose split is proven (comparable()).

    python3 tools/bench_result.py halloween-0.0.62-dev1-001.txt --commit abc1234 --machine "Pi 4B, Amiberry"
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

MAGIC = 'AWBENCH1 halloween'
SLOWEST = 5                 # aw_halloween.h AW_HW_BENCH_SLOWEST
FIGURES = ('frames', 'seconds', 'avg', 'min', 'low1')
DISK = ('frames', 'ms', 'worst_ms', 'worst_frame', 'lookups', 'reads')
# one unit of the last printed digit (aw_halloween.c bench_write): a rounded or a cut value is within it
MS_DIGIT = 0.01             # a frame time or a wait, ms
SECONDS_DIGIT = 0.001       # the seconds
FIGURE_DIGIT = 0.01         # avg, min, low1
SLACK = 1e-6                # the engine's single-precision floats, relative


def figures(times, keep=None):
    """The engine's figures (aw_halloween_rules.c figures) over the frame times in seconds whose index KEEP allows:
    frames, seconds, average fps, the slowest frame's fps and the 1 % low (the slowest 1 %, at least one, at most 64)."""
    picked = [t for i, t in enumerate(times) if keep is None or keep(i)]
    if not picked:
        return {'frames': 0, 'seconds': 0.0, 'avg': 0.0, 'min': 0.0, 'low1': 0.0}
    total = sum(picked)
    count = min(max(len(picked) // 100, 1), 64)
    slow = sum(sorted(picked, reverse=True)[:count])
    worst = max(picked)
    return {'frames': len(picked), 'seconds': total, 'avg': len(picked) / total if total > 0 else 0.0,
            'min': 1 / worst if worst > 0 else 0.0, 'low1': count / slow if slow > 0 else 0.0}


def _pairs(words, what):
    if len(words) % 2:
        raise ValueError(f'{what}: the line is not "name value" pairs')
    names = words[0::2]
    for name in names:
        if names.count(name) > 1:
            raise ValueError(f'{what}: {name} given twice on the line')
    return dict(zip(names, words[1::2]))


def _number(text, what):
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f'{what}: {text!r} is not a number') from None
    if not math.isfinite(value):
        raise ValueError(f'{what}: {text!r} is not a finite number')
    return value


def _count(text, what):
    try:
        return int(text)
    except ValueError:
        raise ValueError(f'{what}: {text!r} is not a whole number') from None


def parse(text):
    """The result file's TEXT as a dict; ValueError names what is wrong."""
    lines = text.replace('\r\n', '\n').split('\n')
    if not lines or lines[0].strip() != MAGIC:
        raise ValueError(f'not a benchmark result file (the first line is not "{MAGIC}")')
    row = {'benchmark': 'halloween', 'slowest': [], 'times_ms': [], 'disk_ms': []}
    in_times = ended = False
    seen = set()
    for number, line in enumerate(lines[1:], 2):
        line = line.strip()
        if not line:
            continue
        if ended:
            raise ValueError(f'line {number}: text after "end"')
        if line == 'end':
            ended = True
            continue
        key, _, rest = line.partition(' ')
        if in_times:
            words = line.split()
            if len(words) != 3 or _count(words[0], f'line {number}') != len(row['times_ms']) + 1:
                raise ValueError(f'line {number}: expected frame {len(row["times_ms"]) + 1} with its ms and disk ms')
            row['times_ms'].append(_number(words[1], f'line {number}'))
            row['disk_ms'].append(_number(words[2], f'line {number}'))
            continue
        if key != 'slowest':                # every other line is written once
            if key in seen:
                raise ValueError(f'line {number}: a second {key!r} line')
            seen.add(key)
        if key in ('scene', 'build', 'title', 'summary', 'cpu'):
            row[key] = rest
        elif key == 'fast_ram_mb':
            row[key] = _count(rest, key)
        elif key == 'step_s':
            row[key] = _number(rest, key)
        elif key == 'settings':
            row['settings'] = rest
        elif key in ('all', 'drawing'):
            pairs = _pairs(rest.split(), key)
            row[key] = {name: (_count(value, f'{key} {name}') if name == 'frames' else _number(value, f'{key} {name}'))
                        for name, value in pairs.items()}
        elif key == 'disk':
            pairs = _pairs(rest.split(), key)
            row['disk'] = {name: (_number if name.endswith('ms') else _count)(value, f'disk {name}')
                           for name, value in pairs.items()}
        elif key == 'slowest':
            words = rest.split()
            if len(words) != 3:
                raise ValueError(f'line {number}: slowest takes a frame, its ms and its disk ms')
            row['slowest'].append({'frame': _count(words[0], 'slowest'), 'ms': _number(words[1], 'slowest'),
                                   'disk_ms': _number(words[2], 'slowest')})
        elif key == 'times':
            in_times = True
        else:
            raise ValueError(f'line {number}: unknown line {key!r}')
    if not ended:
        raise ValueError('the file is cut short (no "end" line)')
    for key in ('scene', 'build', 'summary', 'all', 'drawing', 'disk'):
        if key not in row:
            raise ValueError(f'the file has no {key!r} line')
    if not in_times:
        raise ValueError('the file has no "times" line (the frame lines)')
    for key, names in (('all', FIGURES), ('drawing', FIGURES), ('disk', DISK)):
        missing = [name for name in names if name not in row[key]]
        if missing:
            raise ValueError(f'{key}: the line has no {", ".join(missing)}')
    row.update(check(row))
    return row


def _within(value, low, high, digit):
    """VALUE, printed to DIGIT, can stand for a number from LOW to HIGH."""
    slack = digit + SLACK * max(1.0, abs(value))
    return low - slack <= value <= high + slack


def _tolerance(want):
    # a figure worked out from the printed times against the printed figure
    return 0.011 + 0.001 * want


def _rate(frames, seconds):
    return frames / seconds if seconds > 0 else math.inf


def _own_average(key, f):
    """The line's average is its own frames over its own seconds (a line of no frames is all nought, as the engine
    writes it)."""
    if f['frames'] == 0:
        if not all(_within(f[name], 0, 0, FIGURE_DIGIT) for name in ('avg', 'min', 'low1')) or \
                not _within(f['seconds'], 0, 0, SECONDS_DIGIT):
            raise ValueError(f'{key}: figures for no frames')
        return
    low = f['frames'] / (f['seconds'] + SECONDS_DIGIT)
    high = _rate(f['frames'], f['seconds'] - SECONDS_DIGIT)
    if not _within(f['avg'], low, high, FIGURE_DIGIT):
        raise ValueError(f'{key} avg: {f["avg"]:.2f} is not its {f["frames"]} frames over its {f["seconds"]:.3f} s')


def _against(key, want, got):
    """The figures WANT of the file against GOT, the same figures worked out from the frame times."""
    if got['frames'] != want['frames']:
        raise ValueError(f'{key}: {got["frames"]} frames in the times, {want["frames"]} in the summary')
    # each printed time is within one digit, so a sum of N of them is within N digits
    if not _within(want['seconds'], got['seconds'], got['seconds'], SECONDS_DIGIT + got['frames'] * MS_DIGIT / 1000):
        raise ValueError(f'{key} seconds: {got["seconds"]:.3f} from the times, {want["seconds"]:.3f} in the summary')
    for name in ('avg', 'min', 'low1'):
        if abs(got[name] - want[name]) > _tolerance(want[name]):
            raise ValueError(f'{key} {name}: {got[name]:.2f} from the times, {want[name]:.2f} in the summary')


def _bounded(want, quiet, hidden):
    """The drawing figures WANT when HIDDEN of the frames QUIET (their times in seconds, slowest first, each showing
    no wait) waited too little to print: which ones cannot be told, so each figure must lie between leaving out the
    slowest and the fastest HIDDEN of them."""
    frames = len(quiet) - hidden            # want['frames'] by the counts
    if frames == 0:                         # every frame waited: the figures are nought (_own_average)
        return
    total = sum(quiet)
    low, high = total - sum(quiet[:hidden]), total - sum(quiet[frames:])
    if not _within(want['seconds'], low, high, SECONDS_DIGIT + len(quiet) * MS_DIGIT / 1000):
        raise ValueError(f'drawing seconds: {want["seconds"]:.3f} is outside the {low:.3f} to {high:.3f} '
                         'the times allow')
    count = min(max(frames // 100, 1), 64)
    ranges = {'min': (_rate(1, quiet[0]), _rate(1, quiet[hidden])),
              'low1': (_rate(count, sum(quiet[:count])), _rate(count, sum(quiet[hidden:hidden + count])))}
    for name, (low, high) in ranges.items():
        tolerance = _tolerance(want[name])
        if not low - tolerance <= want[name] <= high + tolerance:
            raise ValueError(f'drawing {name}: {want[name]:.2f} is outside the {low:.2f} to {high:.2f} the times allow')


def _disk_side(row):
    """The disk line and the slowest frames against the frame lines."""
    disk, times_ms, disk_ms = row['disk'], row['times_ms'], row['disk_ms']
    frames = len(times_ms)
    worst = disk['worst_frame']
    # the engine adds up only the frames that waited (aw_halloween_rules.c AW_HalloweenBenchSplit): with none the
    # total and the worst are nought; else the total is within a digit of each of those frames' printed waits
    if disk['frames'] == 0:
        if disk['ms'] != 0 or disk['worst_ms'] != 0 or worst != 0:
            raise ValueError(f'disk: {disk["ms"]:.2f} ms in all and a worst wait of {disk["worst_ms"]:.2f} ms '
                             f'(frame {worst}) with no frame that waited')
    else:
        waited = sum(disk_ms)
        if not _within(disk['ms'], waited, waited, MS_DIGIT + disk['frames'] * MS_DIGIT):
            raise ValueError(f'disk ms: {waited:.2f} from the times, {disk["ms"]:.2f} in the summary')
        if not 1 <= worst <= frames or \
                not _within(disk['worst_ms'], disk_ms[worst - 1], disk_ms[worst - 1], MS_DIGIT) or \
                not _within(disk['worst_ms'], max(disk_ms), math.inf, MS_DIGIT):
            raise ValueError(f'disk worst_ms: {disk["worst_ms"]:.2f} ms at frame {worst} '
                             'is not the worst wait in the times')
    listed = row['slowest']
    if len(listed) != min(SLOWEST, frames):
        raise ValueError(f'slowest: {len(listed)} frames listed, {min(SLOWEST, frames)} in the times')
    for entry, top in zip(listed, sorted(times_ms, reverse=True)):
        at = entry['frame']
        if not 1 <= at <= frames or [e['frame'] for e in listed].count(at) > 1 or \
                not _within(entry['ms'], times_ms[at - 1], times_ms[at - 1], MS_DIGIT) or \
                not _within(entry['disk_ms'], disk_ms[at - 1], disk_ms[at - 1], MS_DIGIT) or \
                not _within(entry['ms'], top, top, MS_DIGIT):
            raise ValueError(f'slowest: frame {at} with {entry["ms"]:.2f} ms is not as the times have it')


def check(row):
    """The figures in the file against its own frame times (the module's description says which, and to what
    precision); a damaged file raises ValueError. Returns how far the samples prove the drawing figures:
    {'drawing_split': 'proven', 'unproven' or 'none' (no drawing frame), 'hidden_waits': the waits that printed as
    0.00}."""
    times = [ms / 1000 for ms in row['times_ms']]
    every, drawing, disk = row['all'], row['drawing'], row['disk']
    frames = every['frames']
    if len(times) != frames:
        raise ValueError(f'{len(times)} frame times for {frames} frames')
    if not frames:
        raise ValueError('the run has no frames')
    # nothing below zero, before any sum or division (-0.00 is zero)
    for number, (ms, wait) in enumerate(zip(row['times_ms'], row['disk_ms']), 1):
        if ms < 0 or wait < 0:
            raise ValueError(f'line for frame {number}: a negative time or wait')
    for key in ('all', 'drawing', 'disk'):
        for name, value in row[key].items():
            if name != 'frames' and value < 0:
                raise ValueError(f'{key} {name}: {value:g} is negative')
    for entry in row['slowest']:
        if entry['ms'] < 0 or entry['disk_ms'] < 0:
            raise ValueError(f'slowest: frame {entry["frame"]} with a negative time or wait')
    for key in ('drawing', 'disk'):
        if not 0 <= row[key]['frames'] <= frames:
            raise ValueError(f'{key} frames: {row[key]["frames"]} is outside 0 to {frames}')
    if drawing['frames'] + disk['frames'] != frames:
        raise ValueError(f'drawing frames {drawing["frames"]} and disk frames {disk["frames"]} are not the {frames} '
                         'frames of the run')
    # a frame waited on the disk when its wait was above 0; the file keeps two decimals of a millisecond, so a wait
    # under 0.005 ms reads as 0.00: rounding can hide a wait, never make one
    shown = [wait > 0 for wait in row['disk_ms']]
    if sum(shown) > disk['frames']:
        raise ValueError(f'disk frames: {sum(shown)} frames show a wait in the times, {disk["frames"]} in the summary')
    hidden = disk['frames'] - sum(shown)
    for key in ('all', 'drawing'):
        _own_average(key, row[key])
    _against('all', every, figures(times))
    if hidden:
        _bounded(drawing, sorted((t for t, s in zip(times, shown) if not s), reverse=True), hidden)
    else:
        _against('drawing', drawing, figures(times, lambda i: not shown[i]))
    _disk_side(row)
    split = 'none' if not drawing['frames'] else 'unproven' if hidden else 'proven'
    return {'drawing_split': split, 'hidden_waits': hidden}


def comparable(row):
    """Whether ROW's drawing figures may be compared with another row's: only when its samples prove the split (a
    run with no drawing frame has no drawing rate; a row written before the field existed has none and is not)."""
    return row.get('drawing_split') == 'proven'


def row_of(path, commit=None, machine=None, frames=False):
    raw = Path(path).read_bytes()
    row = parse(raw.decode('latin-1'))
    out = {'file': Path(path).name, 'sha256': hashlib.sha256(raw).hexdigest(), 'build': row['build'],
           'commit': commit, 'machine': machine, 'scene': row['scene'], 'cpu': row.get('cpu'),
           'fast_ram_mb': row.get('fast_ram_mb'), 'settings': row.get('settings'), 'summary': row['summary'],
           'all': row['all'], 'drawing': row['drawing'], 'disk': row['disk'], 'slowest': row['slowest'],
           'drawing_split': row['drawing_split'], 'hidden_waits': row['hidden_waits']}
    if frames:
        out['times_ms'] = row['times_ms']
        out['disk_ms'] = row['disk_ms']
    return out


def append(rows, target):
    """Add ROWS to the JSON-lines file TARGET, each once (by the result file's SHA-256, a row repeated within ROWS
    too); the rows added. Strict JSON: a row with a value JSON has no number for is refused before anything is
    written."""
    target = Path(target)
    known = set()
    if target.exists():
        for line in target.read_text(encoding='utf-8').splitlines():
            if line.strip():
                known.add(json.loads(line).get('sha256'))
    added, lines = [], []
    for r in rows:
        if r['sha256'] in known:
            continue
        known.add(r['sha256'])
        lines.append(json.dumps(r, sort_keys=True, allow_nan=False) + '\n')
        added.append(r)
    if lines:
        with target.open('a', encoding='utf-8', newline='\n') as f:
            f.writelines(lines)
    return added


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('files', nargs='+', help='bench/halloween-<build>-<nnn>.txt files copied off the game disk')
    p.add_argument('--commit', help='the commit the build was made from, when known')
    p.add_argument('--machine', help='the machine or emulator and its setup, e.g. "Pi 4B, Amiberry, 68040 JIT"')
    p.add_argument('--frames', action='store_true', help='include every frame time and disk wait in the row')
    p.add_argument('--append', metavar='JSONL', help='add the rows to this JSON-lines file, each file once')
    args = p.parse_args(argv)
    rows = []
    for name in args.files:
        try:
            rows.append(row_of(name, args.commit, args.machine, args.frames))
        except (OSError, ValueError) as e:
            print(f'{name}: {e}', file=sys.stderr)
            return 1
        if rows[-1]['drawing_split'] == 'none':
            print(f'{name}: every frame waited on the disk, so the run has no drawing frame rate; the row says '
                  'drawing_split none', file=sys.stderr)
        elif not comparable(rows[-1]):
            print(f'{name}: {rows[-1]["hidden_waits"]} disk waits printed as 0.00, so the samples do not prove which '
                  'frames are drawing frames; the row says drawing_split unproven', file=sys.stderr)
    for r in rows:
        print(json.dumps(r, sort_keys=True, allow_nan=False))
    if args.append:
        added = append(rows, args.append)
        print(f'{len(added)} of {len(rows)} rows added to {args.append}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
