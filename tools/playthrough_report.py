#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The playthrough report (PLAYTHROUGH-REPORT-FILES-73; tests/macros/README.md, "Reading a batch of runs"): a batch
of session folders read into one summary and a CSV of the same.

  python3 tools/playthrough_report.py RUN [RUN ...] [--out SUMMARY.txt] [--csv REPORT.csv] [--json]

Each RUN is a session folder of tools/engine_smoke.py (its --out: logs/console.log, logs/steps.log, logs/script-*.result,
shots/*.png) or a folder holding such folders (three levels down at most). Each script the runs ran is one row:

  PASSED   it ended "done: completed" and no station rule below is broken
  FAILED   it was refused, a step failed or timed out, or a station's end line breaks its rule
  STALLED  it never ended (no done line: the game stopped, the harness gave up), or a step hung

A run of the harness with no script in it (a session of harness words, a sweep entry) is one row of its own, judged by
the harness's "smoke RESULT" line and the first batch step that did not complete. For each row that did not pass: the
step (its number in its part, its batch, the script and line it came from), the line it waited for (the condition of
a waitfor, assert, if or until; nothing for a command that failed), what the game saw instead (the step's own
detail), the place (the last place line the game printed before it, as the debug HUD writes it, and the place rows of
the macro the step belongs to) and the still nearest in time (the harness's own still of that failure when there is
one, else the still taken closest to the failure's time). A script's steps and end are read from its result file
(logs/script-NAME.result: every step line, whatever the console's level) when there is one, else from the console log;
its place lines, station lines and events always from the console log. The summary also names each run's harness
result, the gym logs the runs wrote (for tools/gym_reference.py check) and, for a quest macro, the quest ladder's
verdict (tools/quest_ladder.py). Every row, passed or not, also lists what happened during it, one a line in order
(the column happened): what ended each rest (its "rest: ended:" line: the script that called WakeUpPC, the wilderness
roll and its creature, the window closed by other code, the level-up box, a full rest; what was placed during it; the
place) and, with `dbg events on box dialogue attack`, every message box or notice (who raised it, its text, buttons
and the button pressed), every dialogue window (its opener, speaker, greeting, topics and choices) and every fight
started on the player (its cause and placer).

The segment tables (dbg logtofile NAME: logs/NAME/frames.csv and logs/NAME/combat.csv of the game folder, which the
session brings out as RUN/game-logs/NAME/; engine/aga/src/aw_shotlog.c) of every segment a run wrote give each of its
rows the run's frame and combat figures: fps_mean (all the frames over all their time), fps_min (the slowest second),
worst_frame_ms and slowest_second (the longest frame, its second, its segment and the place it was drawn at), blows,
hits (the blows that landed, on health or fatigue), damage_dealt (the player's blows on health) and damage_taken (the
blows on the player's health). A run without the tables leaves them empty, and the summary says so.

The station rules (docs/STATS_GYM.md; engine/aga/src/aw_gym.c counts each on the game's own skill uses), read from
the end lines a script's run printed:
  shoot  Marksman's uses equal the hits ("H hits, ... U Marksman uses, O other skill uses": U = H; a line of
         v0.0.74-dev4 or before, "U skill uses", counted every use)
  jump   one Acrobatics use for each jump counted (U = D)
  cast   one use of the spell's school for each success (U = K)
  fall   one Acrobatics use for each landing that cost health without a knockdown (U = H - K)

Exit 0: every row passed and every harness result is PASS; 1: anything else; 2: no session folder found.
"""
import argparse
import csv
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))
import quest_ladder as ql  # noqa: E402  the executor's line forms in one place (STEP, TAIL, START, DONE, REFUSED)

FAIL_STATES = ('failed', 'timed-out', 'hang', 'cancelled', 'not-run')
VERDICTS = ('PASSED', 'FAILED', 'STALLED')
COLUMNS = ('run', 'macro', 'verdict', 'steps_ended', 'steps', 'seconds', 'step', 'batch', 'origin', 'step_text',
           'waited_for', 'seen', 'place', 'macro_place', 'still', 'lines_near', 'problems', 'run_result', 'notes',
           'happened', 'fps_mean', 'fps_min', 'worst_frame_ms', 'slowest_second', 'blows', 'hits', 'damage_dealt',
           'damage_taken')
TABLE_COLUMNS = COLUMNS[COLUMNS.index('fps_mean'):]
TABLES = ('frames.csv', 'combat.csv')   # a segment's tables in logs/NAME/ (engine/aga/src/aw_shotlog.c)
NEAR = 6   # the game's own lines shown beside a failure: printed during the step and the one before it (a command's
           # lines come before its step line), or the last ones of a run that never ended
NOISE = re.compile(r'^(?:\s|Long frame |batch \S+ (?:step |done: |event )|dbgscript )')
STILLS = ('.png', '.jpg', '.jpeg', '.webp')
DEPTH = 3
# a place as the game prints it (aw_interact.c place_words, aw_tpplaces.c, the debug HUD's words): map, Interior or
# Exterior, the cell, the local (and global) point and the facing with its tilt
PLACE = re.compile(r'\bmap \S+, (?:Interior|Exterior), .*?local -?\d+ -?\d+ -?\d+(?:, global -?\d+ -?\d+ -?\d+)?'
                   r'(?:, facing [A-Z]{1,2} \d{3} P:-?\d+)?')
GYM_IN = re.compile(r'^Gym: in the stats gym\b')
GYM_BACK = re.compile(r'^Gym: back in (?P<map>[^;\s]+);')
GYM_LOG = re.compile(r'^Gym: logging to (?P<path>\S+)')
LOG_LINE = re.compile(r'^(?P<time>\d\d:\d\d:\d\d) (?P<text>.*)$')
RESULT = re.compile(r'\bsmoke RESULT (?P<verdict>PASS|FAIL)\b ?(?P<rest>.*)$')
SCRIPT_END = re.compile(r'^script (?P<name>\S+): (?P<text>.*)$')
STALL_WORDS = ('no end in', 'stopped taking commands', 'emulator exited', 'STALL')
SESSION_HEAD = re.compile(r'^# tests/macros/(?P<name>\S+?)\.(?:session|awdbg|stack) run by name')
DONE_COUNTS = re.compile(r'^\((?P<ended>\d+) of (?P<steps>\d+) steps ended, (?P<open>\d+) not completed\)')
SECONDS = re.compile(r' in (?P<secs>[0-9.]+) s$')
STARTED = re.compile(r'^dbgscript \S+ started: (?P<steps>\d+) steps from ')
STATION_RULES = (
    # GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: the line names its Marksman uses apart from the other skill uses (a
    # blow of the partner's on the player's armour); up to v0.0.74-dev4 one count of every use (every)
    ('shoot', re.compile(r'^Gym: shoot, (?P<done>\d+) of (?P<want>\d+) shots, (?P<hits>\d+) hits, (?P<missed>\d+) '
                         r'missed, (?P<short>\d+) stopped short, (?P<lost>\d+) lost, (?:(?P<uses>\d+) Marksman uses, '
                         r'(?P<other>\d+) other skill uses|(?P<every>\d+) skill uses), '),
     lambda m: int(m['hits']), "Marksman's uses are not the hits"),
    ('jump', re.compile(r'^Gym: jump, (?P<done>\d+) of (?P<want>\d+) jumps, (?P<uses>\d+) skill uses, '),
     lambda m: int(m['done']), 'the Acrobatics uses are not the jumps'),
    ('cast', re.compile(r'^Gym: cast, (?P<done>\d+) of (?P<want>\d+) tries, (?P<ok>\d+) succeeded, (?P<uses>\d+) '
                        r'skill uses, '),
     lambda m: int(m['ok']), "the school's uses are not the successes"),
    ('fall', re.compile(r'^Gym: fall, (?P<done>\d+) of (?P<want>\d+) falls, (?P<hurt>\d+) hurt, (?P<knocked>\d+) '
                        r'knocked down, (?P<uses>\d+) skill uses, '),
     lambda m: int(m['hurt']) - int(m['knocked']),
     'the Acrobatics uses are not the landings that cost health without a knockdown'),
)


def read_lines(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return []


def find_runs(paths):
    """(the session folders under PATHS in order: a folder with a logs/ folder is one, the paths that hold none)."""
    runs, missing = [], []

    def walk(p, depth):
        if (p / 'logs').is_dir():
            return [p]
        if depth >= DEPTH:
            return []
        out = []
        for c in sorted(x for x in p.iterdir() if x.is_dir()):
            out += walk(c, depth + 1)
        return out

    for raw in paths:
        p = Path(raw)
        found = walk(p, 0) if p.is_dir() else []
        if not found:
            missing.append(str(p))
        for r in found:
            if r not in runs:
                runs.append(r)
    return runs, missing


def strip_suffix(name):
    return name[:-6] if name.endswith('.awdbg') else name


class Record:
    """One run of one script in a list of lines: its lines from its start on, its own steps, its end."""

    def __init__(self, name, no):
        self.name, self.first = name, no
        self.lines = {}        # index in the source -> the line
        self.steps = []        # ql.Step of the script's own batches (the handlers' apart)
        self.events = []       # (event, handler)
        self.done = None       # (state, the rest of the done line)
        self.refused = None
        self.total = None      # the steps its start line names


def read_scripts(lines):
    """The script runs in LINES (a console log or a result file), in order."""
    out, cur = [], None
    for no, line in enumerate(lines):
        m = ql.START.match(line)
        if m:
            cur = Record(strip_suffix(m.group('name')), no)
            st = STARTED.match(line)
            cur.total = int(st.group('steps')) if st else None
            cur.lines[no] = line
            out.append(cur)
            continue
        m = ql.REFUSED.match(line)
        if m:
            rec = Record(strip_suffix(m.group('name')), no)
            rec.refused = m.group('why')
            rec.lines[no] = line
            out.append(rec)
            cur = None
            continue
        if cur is None:
            continue
        cur.lines[no] = line
        m = ql.DONE.match(line)
        if m and strip_suffix(m.group('name')) == cur.name:
            cur.done = (m.group('state'), m.group('rest'))
            cur = None
            continue
        m = ql.HANDLER.match(line)
        if m:
            cur.events.append((m.group('event'), m.group('handler')))
            continue
        m = ql.STEP.match(line)
        if m:
            s = ql.Step(no, m)
            if not s.handler:
                cur.steps.append(s)
    return out


def harness(run):
    """(the run's harness result (verdict, text, HH:MM:SS) or None, {script name: HH:MM:SS of its end line})."""
    result, ends = None, {}
    for line in read_lines(run / 'logs' / 'steps.log'):
        lm = LOG_LINE.match(line)
        when, text = (lm.group('time'), lm.group('text')) if lm else (None, line)
        m = RESULT.search(text)
        if m:
            result = (m.group('verdict'), m.group('rest').strip(), when)
            sm = re.search(r'\bscript (\S+?):? ', m.group('rest'))
            if sm and when:
                ends.setdefault(sm.group(1), when)
            continue
        m = SCRIPT_END.match(text)
        if m and when and (' done: ' in m.group('text') or m.group('text').startswith(('PASS', 'FAIL'))):
            ends[m.group('name')] = when
    return result, ends


def session_name(run):
    """The library entry a harness run ran (the head line tools/macro_library.py session writes), else the folder."""
    for line in read_lines(run / 'script.txt')[:3]:
        m = SESSION_HEAD.match(line)
        if m:
            return m.group('name')
    return run.name


def waited_for(step):
    """The condition a waitfor, assert, if or until step looked for (a line's text without its quotes); for the end
    of an until, the until's own condition; '' for a command."""
    text = step.text
    if text in ('end', 'endif') and ': not true after ' in step.detail:
        text = step.detail.split(': not true after ', 1)[0]
    m = re.match(r'^(waitfor|assert|if|until)\s+(.*)$', text)
    if not m:
        return ''
    cond = re.sub(r'\s+(timeout|tries)\s+[0-9.]+\s*$', '', m.group(2))
    lm = re.match(r'^line\s+(.*)$', cond)
    if lm:
        body = lm.group(1).strip()
        if len(body) >= 2 and body[0] == body[-1] == '"':
            body = body[1:-1]
        return body
    return cond


def seen_text(step):
    """What the step saw: its detail without the executor's own words before it."""
    d = step.detail
    if d.startswith('assert failed: '):
        return d[len('assert failed: '):]
    m = re.match(r'^(?:.*?: )?not true after [0-9.]+ (?:s \(timeout [0-9.]+ s\)|tries): (.*)$', d)
    return m.group(1) if m else d


def last_place(lines, upto=None):
    """The last place line in LINES ({index: line}) at or before index UPTO (None: all of them)."""
    found = ''
    for no in sorted(lines):
        if upto is not None and no > upto:
            break
        line = lines[no]
        m = PLACE.search(line)
        if m:
            found = m.group(0)
        elif GYM_IN.match(line):
            found = 'map gym (the stats gym)'
        else:
            b = GYM_BACK.match(line)
            if b:
                found = 'map %s (back from the stats gym)' % b.group('map')
    return found


def lines_near(lines, upto=None):
    """The game's own lines (no step, batch or frame-time lines) printed during the step at index UPTO of LINES
    ({index: line}) and the step before it; with UPTO None, the last ones of all. At most NEAR, joined by ' / '."""
    keys = sorted(lines)
    if upto is not None:
        steps = [no for no in keys if no < upto and ql.STEP.match(lines[no])]
        since = steps[-2] if len(steps) >= 2 else (keys[0] - 1 if keys else -1)
        keys = [no for no in keys if since < no < upto]
    near = [lines[no].strip() for no in keys if lines[no].strip() and not NOISE.match(lines[no])]
    return ' / '.join(near[-NEAR:])


def place_row_text(pl):
    """A place row of a macro's header as written there."""
    if pl.get('anywhere'):
        return 'anywhere'
    out = []
    for k in ('map', 'type', 'game', 'cell', 'region', 'local', 'global', 'facing', 'tilt', 'ref', 'object'):
        if k not in pl:
            continue
        v = pl[k]
        if k in ('type', 'game'):
            out.append(str(v))
        elif isinstance(v, list):
            out.append('%s %s' % (k, ' '.join(str(x) for x in v)))
        elif k in ('cell', 'region', 'object') and ' ' in str(v):
            out.append('%s "%s"' % (k, v))
        else:
            out.append('%s %s' % (k, v))
    return ' '.join(out)


class Library:
    """The macro library's place rows (tools/macro_library.py), read once when a row needs them; none when unread."""

    def __init__(self, root):
        self.root, self.lib, self.tried = root, None, False

    def get(self):
        if not self.tried:
            self.tried = True
            try:
                import macro_library
                self.lib = macro_library.Library(self.root)
            except Exception:   # a report never fails for the library: the place rows are an addition
                self.lib = None
        return self.lib

    def places(self, name, origin_line=0):
        """The place rows of the macro a step at ORIGIN_LINE of entry NAME belongs to: the called macro's when that
        line is a call, else the entry's own."""
        lib = self.get()
        e = lib.get(name) if lib else None
        if not e:
            return ''
        rows = e['header'].get('place') or []
        line = ''
        if origin_line:
            try:
                text = Path(e['abs']).read_text(encoding='utf-8').splitlines()
                line = text[origin_line - 1].strip() if origin_line <= len(text) else ''
            except (OSError, KeyError):
                line = ''
        m = re.match(r'^call\s+(\S+)', line)
        if m:
            c = lib.get(m.group(1))
            if c and c['header'].get('place'):
                rows = c['header']['place']
        return '; '.join(place_row_text(p) for p in rows)


def seconds_of_day(stamp):
    h, m, s = (int(x) for x in stamp.split(':'))
    return h * 3600 + m * 60 + s


def nearest_still(run, name, when=None, mtime=None):
    """The still of a row's failure: the harness's own still of script NAME's failure, else the still whose time is
    nearest WHEN (HH:MM:SS UTC, the harness's time of it) or MTIME (an epoch), else the last still; '' when none."""
    shots = run / 'shots'
    stills = sorted(p for p in shots.iterdir() if p.is_file() and p.suffix.lower() in STILLS) if shots.is_dir() else []
    if not stills:
        return ''
    if name:
        mf = name.replace('/', '-')
        for kind in ('fail', 'no-end', 'refused'):
            p = shots / ('script-%s-%s.png' % (mf, kind))
            if p in stills:
                return str(p)
    if when:
        target = seconds_of_day(when)

        def gap(p):
            t = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
            d = abs(t.hour * 3600 + t.minute * 60 + t.second - target)
            return min(d, 86400 - d)
        return str(min(stills, key=lambda p: (gap(p), p.name)))
    if mtime is not None:
        return str(min(stills, key=lambda p: (abs(p.stat().st_mtime - mtime), p.name)))
    return str(stills[-1])


def told_uses(m):
    """The uses an end line names for its rule: its own count; an older shooting line's one count of every use."""
    return m['uses'] if m['uses'] is not None else m.groupdict().get('every')


def station_breaks(lines):
    """The station end lines in LINES ({index: line}) that break their rule: [(index, why)]."""
    out = []
    for no in sorted(lines):
        for word, rx, expected, why in STATION_RULES:
            m = rx.match(lines[no])
            if m and int(told_uses(m)) != expected(m):
                out.append((no, '%s: %s (%s uses, %d expected): %s' % (word, why, told_uses(m), expected(m),
                                                                       lines[no].rstrip('.'))))
    return out


def station_problems(lines):
    """The station rules an end line in LINES ({index: line}) breaks."""
    return [why for _, why in station_breaks(lines)]


def judge(rec):
    """(verdict, the step that decides it or None, why) of a script's run."""
    if rec.refused is not None:
        return 'FAILED', None, 'refused: %s' % rec.refused
    bad = next((s for s in rec.steps if s.state in FAIL_STATES and not s.again), None)
    if rec.done is None:
        return 'STALLED', bad, 'no done line: the script never ended'
    if (bad is not None and bad.state == 'hang') or rec.done[0] == 'hang':
        return 'STALLED', bad, 'a step hung: %s %s' % rec.done
    if rec.done[0] != 'completed':
        return 'FAILED', bad, 'done: %s %s' % rec.done
    return 'PASSED', None, ''


def happened_text(lines):
    """PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest and the lines of dbg events box, dialogue and attack in
    LINES ({index: line}), one a line in order (tools/quest_ladder.py happenings)."""
    return '\n'.join(t for _, _, t, _ in ql.happenings(sorted(lines.items())))


def blank_row(run, macro, result, notes):
    row = dict.fromkeys(COLUMNS, '')
    row.update(run=str(run), macro=macro, notes=' | '.join(notes),
               run_result=('%s %s' % (result[0], result[1])).strip() if result else 'no smoke RESULT line')
    return row


def script_row(run, srec, ctx, lib, result, ends, notes, result_file=None):
    """The row of one script: its steps and end from SREC, its place, station and event lines from CTX."""
    verdict, step, why = judge(srec)
    breaks = station_breaks(ctx.lines)
    problems = [w for _, w in breaks]
    by_station = verdict == 'PASSED' and bool(problems)
    if by_station:
        verdict = 'FAILED'
    row = blank_row(run, srec.name, result, notes + ['event %s: handler %s' % e for e in ctx.events])
    ended, total, secs = '', srec.total if srec.total is not None else '', ''
    if srec.done:
        c = DONE_COUNTS.match(srec.done[1])
        if c:
            ended, total = int(c.group('ended')), int(c.group('steps'))
        s = SECONDS.search(srec.done[1])
        if s:
            secs = float(s.group('secs'))
    if ended == '':
        ended = sum(1 for s in srec.steps if not s.again)
    row.update(verdict=verdict, steps_ended=ended, steps=total, seconds=secs,
               problems=' | '.join(([why] if why else []) + problems), happened=happened_text(ctx.lines))
    if verdict == 'PASSED':
        return row
    if by_station:   # every step completed: the row names the station line and the step that waited for it
        no = breaks[0][0]
        after = next((ql.STEP.match(ctx.lines[k]) for k in sorted(ctx.lines) if k > no and ql.STEP.match(ctx.lines[k])),
                     None)
        tail = ql.TAIL.match(after.group('rest')) if after else None
        origin = tail.group('origin') if tail else None
        row.update(step_text=ctx.lines[no], batch=after.group('batch') if after else '',
                   origin='%s:%s' % (origin, tail.group('line')) if origin else '',
                   place=last_place(ctx.lines, no),
                   macro_place=lib.places(strip_suffix(origin), int(tail.group('line'))) if origin else
                   lib.places(srec.name),
                   still=nearest_still(run, srec.name, ends.get(srec.name)))
        return row
    shown = step if step is not None else (srec.steps[-1] if srec.steps and verdict == 'STALLED' else None)
    upto = None
    if shown is not None:
        line = srec.lines.get(shown.no, '')
        m = ql.STEP.match(line)
        tail = ql.TAIL.match(m.group('rest')) if m else None
        origin = tail.group('origin') if tail else None
        row.update(step='%s/%s %s%s' % (m.group('k'), m.group('n'), shown.state,
                                       '' if shown is step else ', the last step that ended') if m else '',
                   batch=shown.batch, step_text=shown.text,
                   origin='%s:%s' % (origin, tail.group('line')) if origin else '',
                   waited_for=waited_for(shown) if shown is step else '',
                   seen=seen_text(shown) if shown is step else '')
        # a failed step: the last place before it; a stall: the last place the game printed at all
        if shown is not step:
            upto = None
        elif ctx is srec:
            upto = shown.no
        else:
            upto = next((no for no in sorted(ctx.lines) if ctx.lines[no] == line), None)
        row['macro_place'] = lib.places(strip_suffix(origin), int(tail.group('line'))) if origin else \
            lib.places(srec.name)
    else:
        row['macro_place'] = lib.places(srec.name)
    row['place'] = last_place(ctx.lines, upto)
    placed = upto is not None or shown is None or shown is not step
    if row['place'] and not placed:
        row['place'] += ' (the last in the console log: its step lines are not in it to place the step)'
    row['lines_near'] = lines_near(ctx.lines, upto) if placed else ''
    mtime = None
    if result_file is not None:
        try:
            mtime = result_file.stat().st_mtime
        except OSError:
            mtime = None
    row['still'] = nearest_still(run, srec.name, ends.get(srec.name), mtime)
    return row


def harness_row(run, console, result, lib, notes):
    """The row of a harness run without a script: the session, judged by the smoke RESULT line."""
    name = session_name(run)
    row = blank_row(run, name, result, notes)
    lines = dict(enumerate(console))
    steps = []
    for no, line in lines.items():
        m = ql.STEP.match(line)
        if m:
            steps.append((ql.Step(no, m), m))
    if result is None:
        verdict, why = 'STALLED', 'no smoke RESULT line: the harness never ended'
    elif result[0] == 'PASS':
        verdict, why = 'PASSED', ''
    else:
        verdict, why = ('STALLED' if any(w in result[1] for w in STALL_WORDS) else 'FAILED'), result[1]
    row.update(verdict=verdict, steps_ended=sum(1 for s, _ in steps if not s.again), problems=why,
               happened=happened_text(lines))
    if verdict == 'PASSED':
        return row
    bad = next(((s, m) for s, m in steps if s.state in FAIL_STATES and not s.again), None)
    upto = None
    if bad:
        s, m = bad
        row.update(step='%s/%s %s' % (m.group('k'), m.group('n'), s.state), batch=s.batch, step_text=s.text,
                   waited_for=waited_for(s), seen=seen_text(s))
        upto = s.no
    row['place'] = last_place(lines, upto)
    row['lines_near'] = lines_near(lines, upto)
    row['macro_place'] = lib.places(name)
    row['still'] = nearest_still(run, None, result[2] if result else None)
    return row


def quest_notes(console, name):
    if name not in ql.QUESTS:
        return []
    v = ql.verdict(console, name)
    return [v.result_line()] if v is not None else []


def read_run(run, lib):
    """(the rows of one session folder, its harness result)."""
    console = read_lines(run / 'logs' / 'console.log')
    result, ends = harness(run)
    notes = []
    for line in console:
        m = GYM_LOG.match(line)
        if m and 'gym log %s (tools/gym_reference.py check)' % m.group('path') not in notes:
            notes.append('gym log %s (tools/gym_reference.py check)' % m.group('path'))
    order, last = [], {}
    for rec in read_scripts(console):
        if rec.name not in last:
            order.append(rec.name)
        last[rec.name] = rec
    files = {}
    for f in sorted((run / 'logs').glob('script-*.result')):
        recs = read_scripts(read_lines(f))
        if recs:
            files[recs[-1].name] = (recs[-1], f)
            if recs[-1].name not in last and recs[-1].name not in order:
                order.append(recs[-1].name)
    rows = []
    for name in order:
        crec = last.get(name)
        frec, f = files.get(name, (None, None))
        srec = frec if frec is not None and (crec is None or crec.refused is None) else crec
        rows.append(script_row(run, srec, crec if crec is not None else srec, lib, result, ends,
                               notes + quest_notes(console, name), f))
    if not rows:   # a session of harness words: the run is the row
        rows.append(harness_row(run, console, result, lib, notes))
    figures = table_figures(run)
    for r in rows:
        r.update(figures)
    return rows, result


def segment_tables(run):
    """(frame rows, combat rows) of every segment table of RUN: game-logs/NAME/ (the game folder's logs/ as the session
    brings it out) and logs/NAME/, each row with its segment's name under 'segment'."""
    out = {name: [] for name in TABLES}
    for base in (run / 'game-logs', run / 'logs'):
        if not base.is_dir():
            continue
        for seg in sorted(p for p in base.iterdir() if p.is_dir()):
            for name in TABLES:
                f = seg / name
                if not f.is_file():
                    continue
                try:
                    rows = list(csv.DictReader(io.StringIO(f.read_text(encoding='utf-8', errors='replace'))))
                except csv.Error:
                    rows = []
                for r in rows:
                    r['segment'] = seg.name
                out[name] += rows
    return out[TABLES[0]], out[TABLES[1]]


def table_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def table_figures(run):
    """The run's frame and combat figures from its segment tables (TABLE_COLUMNS; '' where a table is missing)."""
    frames, combat = segment_tables(run)
    out = dict.fromkeys(TABLE_COLUMNS, '')
    seconds = [r for r in frames if table_number(r.get('fps')) is not None and table_number(r.get('frames'))]
    if seconds:
        drawn = sum(table_number(r['frames']) for r in seconds)
        spent = sum(table_number(r['frames']) * (table_number(r.get('mean_frame_ms')) or 0) / 1000 for r in seconds)
        slow = min(seconds, key=lambda r: table_number(r['fps']))
        worst = max(seconds, key=lambda r: table_number(r.get('worst_frame_ms')) or 0)
        out.update(fps_mean='%.1f' % (drawn / spent) if spent > 0 else '', fps_min='%.1f' % table_number(slow['fps']),
                   worst_frame_ms=worst.get('worst_frame_ms', ''),
                   slowest_second='second %s of %s: map %s, cell %s, local %s %s %s, facing %s, tilt %s, game time %s' % (
                       worst.get('second', ''), worst['segment'], worst.get('map', ''), worst.get('cell') or 'unknown',
                       worst.get('local_x', ''), worst.get('local_y', ''), worst.get('local_z', ''),
                       worst.get('facing', ''), worst.get('tilt', ''), worst.get('game_time') or 'unknown'))
    if combat or seconds:
        blows = [r for r in combat if r.get('outcome') not in ('', None, 'down')]
        landed = [r for r in blows if r.get('outcome') in ('hit', 'fatigue')]

        def health(rows):
            return sum(table_number(r.get('damage')) or 0 for r in rows if r.get('damage_to') == 'health')
        out.update(blows=len(blows), hits=len(landed),
                   damage_dealt='%.1f' % health(r for r in landed if r.get('attacker') == 'You'),
                   damage_taken='%.1f' % health(r for r in landed if r.get('target') == 'you'))
    return out


def report(paths):
    """(rows, runs, harness results by run, the paths without a run)."""
    runs, missing = find_runs(paths)
    lib = Library(ROOT)
    rows, results = [], {}
    for run in runs:
        r, res = read_run(run, lib)
        rows += r
        results[str(run)] = res
    return rows, runs, results, missing


def summary(rows, runs, results, missing):
    counts = {v: sum(1 for r in rows if r['verdict'] == v) for v in VERDICTS}
    out = ['Playthrough report: %d macro%s in %d session folder%s: %d passed, %d failed, %d stalled' % (
        len(rows), '' if len(rows) == 1 else 's', len(runs), '' if len(runs) == 1 else 's', counts['PASSED'],
        counts['FAILED'], counts['STALLED'])]
    for p in missing:
        out.append('NO RUN   %s (no session folder: no logs/ folder in it or under it)' % p)
    for run in runs:
        res = results.get(str(run))
        out += ['', 'run %s: %s' % (run, ('smoke RESULT %s %s' % (res[0], res[1])).strip() if res else
                                    'no smoke RESULT line')]
        first = next((x for x in rows if x['run'] == str(run)), None)
        if first is not None and first['fps_mean'] != '':
            out.append('  frames: %s fps over the run, the slowest second %s fps; the longest frame %s ms at %s' % (
                first['fps_mean'], first['fps_min'], first['worst_frame_ms'], first['slowest_second']))
            out.append('  combat: %s blows, %s landed; %s health dealt by the player, %s taken' % (
                first['blows'], first['hits'], first['damage_dealt'], first['damage_taken']))
        elif first is not None:
            out.append('  frames: no segment tables (dbg logtofile NAME writes logs/NAME/frames.csv and combat.csv)')
        for r in (x for x in rows if x['run'] == str(run)):
            if r['steps'] != '':
                steps = '%s of %s steps' % (r['steps_ended'], r['steps'])
            else:
                steps = '%s steps ended' % (r['steps_ended'] or 0)
            secs = ' in %.1f s' % r['seconds'] if r['seconds'] != '' else ''
            out.append('%-8s %s (%s%s)' % (r['verdict'], r['macro'], steps, secs))
            if r['verdict'] != 'PASSED':
                if r['step']:
                    out.append('  step %s, batch %s%s: %s' % (r['step'], r['batch'],
                                                              ' at %s' % r['origin'] if r['origin'] else '',
                                                              r['step_text']))
                elif r['step_text']:   # a station line that breaks its rule, and the step that waited for it
                    out.append('  the line%s: %s' % (', waited for at %s' % r['origin'] if r['origin'] else '',
                                                     r['step_text']))
                if r['waited_for']:
                    out.append('  waited for: %s' % r['waited_for'])
                if r['seen']:
                    out.append('  seen: %s' % r['seen'])
                out.append('  place: %s' % (r['place'] or 'no place line in the log'))
                if r['macro_place']:
                    out.append('  the macro\'s place: %s' % r['macro_place'])
                out.append('  still: %s' % (r['still'] or 'none'))
                if r['lines_near']:
                    out.append('  the game printed: %s' % r['lines_near'])
                for p in r['problems'].split(' | ') if r['problems'] else ():
                    out.append('  why: %s' % p)
            for n in r['notes'].split(' | ') if r['notes'] else ():
                out.append('  note: %s' % n)
            for h in r['happened'].split('\n') if r['happened'] else ():
                out.append('  happened: %s' % h)
    return '\n'.join(out) + '\n'


def csv_text(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('runs', nargs='+', help='session folders, or folders holding them')
    p.add_argument('--out', type=Path, help='write the summary here (default: print it)')
    p.add_argument('--csv', type=Path, help='write the CSV here (default with --out: beside it, .csv)')
    p.add_argument('--json', action='store_true', help='print the rows as JSON instead of the summary')
    a = p.parse_args(argv)
    rows, runs, results, missing = report(a.runs)
    text = summary(rows, runs, results, missing)
    if a.out:
        a.out.write_text(text, encoding='utf-8', newline='\n')
    if a.json:
        print(json.dumps(rows, indent=1))
    elif a.out:
        print(text.splitlines()[0])
    else:
        sys.stdout.write(text)
    target = a.csv or (a.out.with_suffix('.csv') if a.out else None)
    if target:
        target.write_text(csv_text(rows), encoding='utf-8', newline='\n')
    if not runs:
        return 2
    ok = all(r['verdict'] == 'PASSED' for r in rows) and all(res and res[0] == 'PASS' for res in results.values())
    return 0 if ok and not missing else 1


if __name__ == '__main__':
    sys.exit(main())
