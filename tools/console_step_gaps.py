#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The time from one console step of a test session to the next (CONSOLE-HOST-CHANNEL-FAST-73), written as a perf
database measurement (schema aw-measure-1, read by `tools/perf_db.py ingest`; docs/PERF_DATABASE.md).

before  the sessions' logs/steps.log as the probe of tools/engine_smoke.py writes it: one "HH:MM:SS cmd TEXT" line
        for every console command it sends through the command file, each after the game took the one before. A GAP
        is the time between two "cmd" lines with no other line between them (two commands sent back to back), kept
        when it is 0 to 119 s. The log counts whole seconds, so a gap is read to the second.
after   the game's own trace of its batches (logs/batch-ID.trace, the "awx1" lines; docs/FS-UAE-DEVELOPMENT.md
        "Batches"): a GAP is the time from one command step's start to the next one's start in the same batch, both
        of them commands (not sleep or waitfor), on the game's clock (to the millisecond; without warp, the emulated
        machine's own time). With the sessions' steps.log beside it, each batch's host time from its "batch ID sent"
        line to its "batch ID done: ... after S s" line is added, in seconds per step.

channel the channel benchmark of a session (the probe's "rtt" and "bulk" steps): logs/rtt-TAG.txt ("K MS": one command
        sent once the game took the one before, timed from its file in place to its acknowledgement on the host's
        clock) and logs/bulk-TAG.txt ("N MS": N commands in one submission, timed to the last acknowledgement); per
        TAG the median, 90th percentile and worst round trip and the commands a second.

Both are start-to-start times of console commands that follow each other; the clock differs (the host's whole
seconds before, the game's milliseconds after) and so does who waits between them (the probe before, the game after).
Standard library only; it reads only the files it is given.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import statistics
import sys

SCHEMA = 'aw-measure-1'
SUBJECT = 'console-step-gaps'
GAP_MAX = 120                      # a longer pause between two commands is not a gap of the channel
LOG_LINE = re.compile(r'^(\d\d):(\d\d):(\d\d) (\S+)')
TRACE_LINE = re.compile(r'^awx1 (\S+) (\d+)/(\d+) (\S+) t=(\d+)\.(\d{3}) f=(-?\d+) took=(\d+)\.(\d{3}) \| (.*?) \| ')
SENT_LINE = re.compile(r'^\d\d:\d\d:\d\d batch (\S+) sent: (\d+) steps')
DONE_LINE = re.compile(r'^\d\d:\d\d:\d\d batch (\S+) done: .* after (\d+) s$')
WAITS = ('sleep ', 'waitfor ')


def log_gaps(text):
    """(command lines, gaps in seconds) of one steps.log."""
    gaps, commands, previous = [], 0, None
    for line in text.splitlines():
        m = LOG_LINE.match(line)
        if not m or m.group(4) != 'cmd':
            previous = None
            continue
        t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        commands += 1
        if previous is not None and 0 <= t - previous < GAP_MAX:
            gaps.append(t - previous)
        previous = t
    return commands, gaps


def trace_gaps(text):
    """(command steps, gaps in seconds, batches) of one trace: the start of every step by batch, and the gap from a
    command step's start to the next step's start when that step is a command too."""
    starts = {}
    for line in text.splitlines():
        m = TRACE_LINE.match(line)
        if not m or m.group(4) != 'running' or int(m.group(2)) == 0:
            continue
        ms = int(m.group(5)) * 1000 + int(m.group(6))
        starts.setdefault(m.group(1), {})[int(m.group(2))] = (ms, not m.group(10).startswith(WAITS))
    gaps, commands = [], 0
    for steps in starts.values():
        for k in sorted(steps):
            ms, command = steps[k]
            commands += command
            if command and k + 1 in steps and steps[k + 1][1]:
                gap = (steps[k + 1][0] - ms) / 1000.0
                if 0 <= gap < GAP_MAX:
                    gaps.append(gap)
    return commands, gaps, len(starts)


def batch_host_seconds(text):
    """{batch id: (steps, host seconds from sent to done)} of one steps.log."""
    sent, out = {}, {}
    for line in text.splitlines():
        m = SENT_LINE.match(line)
        if m:
            sent[m.group(1)] = int(m.group(2))
            continue
        m = DONE_LINE.match(line)
        if m and m.group(1) in sent:
            out[m.group(1)] = (sent[m.group(1)], int(m.group(2)))
    return out


def summary(gaps):
    if not gaps:
        return {'gaps': 0}
    ordered = sorted(gaps)
    return {'gaps': len(ordered), 'mean_s': round(statistics.mean(ordered), 3),
            'median_s': statistics.median(ordered), 'p90_s': ordered[int(len(ordered) * 0.9)], 'max_s': ordered[-1],
            'min_s': ordered[0]}


def histogram(gaps):
    out = {}
    for g in gaps:
        key = str(int(g)) if float(g).is_integer() else '%.1f' % g
        out[key] = out.get(key, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: float(kv[0])))


def described(path, root, kind):
    data = Path(path).read_bytes()
    try:
        name = Path(path).resolve().relative_to(Path(root).resolve()).as_posix() if root else Path(path).name
    except ValueError:
        name = Path(path).name
    return data, {'path': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'class': kind}


def pick_logs(root, newest, before):
    """The NEWEST steps.log files under ROOT written before the epoch BEFORE, newest first."""
    logs = [p for p in Path(root).rglob('steps.log') if before is None or p.stat().st_mtime < before]
    return sorted(logs, key=lambda p: p.stat().st_mtime, reverse=True)[:newest]


def measure_before(logs, root):
    gaps, commands, inputs = [], 0, []
    for log in logs:
        data, item = described(log, root, 'steps.log')
        n, g = log_gaps(data.decode('utf-8', errors='replace'))
        commands += n
        gaps += g
        inputs.append(item)
    metrics = dict(summary(gaps), sessions=len(logs), command_lines=commands, histogram_s=histogram(gaps),
                   clock='the host, whole seconds (steps.log)')
    return metrics, inputs


def measure_after(traces, steps_logs, root):
    gaps, commands, batches, inputs = [], 0, 0, []
    for trace in traces:
        data, item = described(trace, root, 'batch trace')
        n, g, b = trace_gaps(data.decode('utf-8', errors='replace'))
        commands, gaps, batches = commands + n, gaps + g, batches + b
        inputs.append(item)
    host = {}
    for log in steps_logs:
        data, item = described(log, root, 'steps.log')
        host.update(batch_host_seconds(data.decode('utf-8', errors='replace')))
        inputs.append(item)
    metrics = dict(summary(gaps), batches=batches, command_steps=commands, histogram_s=histogram(gaps),
                   clock="the game's clock, milliseconds (exec-trace)")
    if host:
        steps, seconds = sum(v[0] for v in host.values()), sum(v[1] for v in host.values())
        metrics.update(host_batches=len(host), host_steps=steps, host_seconds=seconds,
                       host_s_per_step=round(seconds / steps, 3) if steps else None)
    return metrics, inputs


def bench_rows(text):
    """[(first, ms, taken_ms or None), ...] of a probe benchmark file: "K MS TAKEN_MS" (rtt) or "N MS TAKEN_MS" (bulk)
    lines; TAKEN_MS (when the game took the file) may be missing."""
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) in (2, 3) and all(p.isdigit() for p in parts):
            rows.append((int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) == 3 else None))
    return rows


def measure_channel(files, root):
    """Flat metrics per file: rtt/TAG/{commands, median_ms, p90_ms, worst_ms, per_second} and
    bulk/TAG/{commands, ms, per_second}."""
    metrics, inputs = {}, []
    for path in files:
        name = Path(path).name
        kind = 'rtt' if name.startswith('rtt-') else 'bulk' if name.startswith('bulk-') else None
        if kind is None or not name.endswith('.txt'):
            raise ValueError(f'{path}: not a probe benchmark file (rtt-TAG.txt or bulk-TAG.txt)')
        data, item = described(path, root, f'{kind} times')
        rows, tag = bench_rows(data.decode('utf-8', errors='replace')), name[len(kind) + 1:-4]
        if kind == 'rtt' and rows:
            ms = sorted(r[1] for r in rows)
            metrics.update({f'rtt/{tag}/commands': len(ms), f'rtt/{tag}/median_ms': statistics.median(ms),
                            f'rtt/{tag}/p90_ms': ms[int(len(ms) * 0.9)] if len(ms) > 1 else ms[0],
                            f'rtt/{tag}/worst_ms': ms[-1],
                            f'rtt/{tag}/per_second': round(len(ms) * 1000 / sum(ms), 3) if sum(ms) else None})
            taken = sorted(r[2] for r in rows if r[2] is not None)
            if taken:
                metrics.update({f'rtt/{tag}/taken_median_ms': statistics.median(taken),
                                f'rtt/{tag}/taken_worst_ms': taken[-1]})
        elif kind == 'bulk' and rows:
            n, ms, taken = rows[0]
            metrics.update({f'bulk/{tag}/commands': n, f'bulk/{tag}/ms': ms,
                            f'bulk/{tag}/per_second': round(n * 1000 / ms, 3) if ms else None})
            if taken is not None:
                metrics[f'bulk/{tag}/taken_ms'] = taken
        inputs.append(item)
    metrics['clock'] = "the host, milliseconds (the probe's date +%s%N), looked at every 20 ms"
    return metrics, inputs


def document(phase, metrics, inputs, run, version, commit, method):
    taken = datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    return {'schema': SCHEMA, 'run': run, 'subject': SUBJECT, 'phase': phase, 'version': version, 'commit': commit,
            'taken': taken, 'method': method, 'metrics': metrics, 'inputs': inputs}


METHODS = {
    'before': 'steps.log: the time between two "cmd" lines with no other line between them (0 to 119 s), whole '
              'seconds of the host; the probe sent each command after the game had taken the one before',
    'after': 'batch trace: the time from one command step\'s start to the next command step\'s start in the same '
             'batch (0 to 119 s), the game\'s clock in milliseconds; the host\'s seconds from "batch sent" to "batch '
             'done" per step beside it',
    'channel': 'probe rtt/bulk files: one command at a time, from its file in place to its acknowledgement (folder: its '
               'echo in console.log; batch: the step\'s end line in the trace), and N commands in one submission to the '
               'last acknowledgement; the host\'s clock in milliseconds, looked at every 20 ms',
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('phase', choices=('before', 'after', 'channel'))
    parser.add_argument('files', nargs='*', help='steps.log files (before), batch trace files (after), the probe\'s '
                                                 'rtt-TAG.txt and bulk-TAG.txt (channel)')
    parser.add_argument('--root', help='the folder the inputs are named from; with --newest, searched for steps.log')
    parser.add_argument('--newest', type=int, help='before: the newest N steps.log under --root')
    parser.add_argument('--before-epoch', type=float, help='with --newest: only files written before this moment')
    parser.add_argument('--steps-log', action='append', default=[], help="after: a session's steps.log (repeatable)")
    parser.add_argument('--run', required=True, help='the measurement\'s name in the perf database')
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--out', required=True, help='the aw-measure-1 JSON to write (never overwritten)')
    args = parser.parse_args(argv)
    out = Path(args.out)
    if out.exists():
        print(f'{out}: exists; a measurement is written once', file=sys.stderr)
        return 2
    if args.phase == 'before':
        logs = [Path(f) for f in args.files]
        if args.newest:
            if not args.root:
                parser.error('--newest needs --root')
            logs += pick_logs(args.root, args.newest, args.before_epoch)
        if not logs:
            parser.error('no steps.log given')
        metrics, inputs = measure_before(logs, args.root)
    elif args.phase == 'channel':
        if not args.files:
            parser.error('no rtt or bulk file given')
        metrics, inputs = measure_channel([Path(f) for f in args.files], args.root)
    else:
        if not args.files:
            parser.error('no batch trace given')
        metrics, inputs = measure_after([Path(f) for f in args.files], [Path(f) for f in args.steps_log], args.root)
    doc = document(args.phase, metrics, inputs, args.run, args.version, args.commit, METHODS[args.phase])
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'x', encoding='utf-8', newline='\n') as handle:
        handle.write(json.dumps(doc, indent=1, sort_keys=False) + '\n')
    shown = {k: v for k, v in metrics.items() if k != 'histogram_s'}
    print(f'{args.phase}: ' + ', '.join(f'{k} {v}' for k, v in shown.items()))
    if 'histogram_s' in metrics:
        print('histogram (s: count): ' + ', '.join(f'{k}: {v}' for k, v in metrics['histogram_s'].items()))
    print(f'written {out} ({len(inputs)} input files)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
