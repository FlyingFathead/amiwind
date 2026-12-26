#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The folder in which the Toolkit's Playtest page and a playtest starter meet (docs/PLAYTEST_PAGE.md).

The Toolkit server (tools/toolkit_serve.py --playtest DIR) starts no program. It writes what the page asks for into DIR,
and a starter, a program of your own on the machine that can run the emulator, reads it, plays and writes back what
happens. Every file is a UTF-8 JSON object with "format" and "schema" 1, written under a temporary name and renamed:

  choices.json   the starter's: the builds, the plays and the machines there are, each with an id and a label; an
                 end-to-end play (a quest line in one session, tools/playtest_chains.py) carries e2e {quest, reach,
                 last, parts, playable}, and one with nothing to play yet is listed and never started
  state.json     the starter's: its beat, the state, the run, its live session, the script and the step, why
  request.json   the server's: one run asked for; the starter moves it into the run's folder when it takes it
  stop.json      the server's: the run to stop
  runs/ID/       the starter's, one folder a run: request.json, state.json (its last write is the result), game.log,
                 recording.mp4 (or .webm, .mkv); after a failure failure-notice.json, failure-notice.txt and the clips
                 failure-first-stall.mp4 / failure-final.mp4 (and failure-map.png), docs/FAILURE_CLIPS.md

A retry (retry(): POST /playtest/retry) is a request like a start, of an ended run's own build, play and pace, with
saves_in {run, part}: a part its failure notice lists, which the starter resolves from its own files.

The server takes from a page only ids choices.json holds and numbers inside their ranges: never a path, a command or
free text. It serves from a run's folder only the files named here. A machine is an id, a label and the kind of picture it
gives, nothing else: how it is reached (an address, a user, a key) is the starter's own and never comes here. This module
removes nothing. Python standard library only.
"""
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_feed  # noqa: E402  (a session's status: its script, its step)

SCHEMA = 1
CHOICES, STATE, REQUEST, STOP = 'choices.json', 'state.json', 'request.json', 'stop.json'
FORMATS = {CHOICES: 'amiwind-playtest-choices', STATE: 'amiwind-playtest-state', REQUEST: 'amiwind-playtest-request',
           STOP: 'amiwind-playtest-stop'}
RUNS, LOG = 'runs', 'game.log'
RECORDINGS = {'recording.mp4': 'video/mp4', 'recording.webm': 'video/webm', 'recording.mkv': 'video/x-matroska'}
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$')
BUSY = ('waiting', 'starting', 'running')
ENDED = ('finished', 'stopped', 'failed')
STATES = ('idle',) + BUSY + ENDED
LANES = ('honest', 'assisted')     # honest: only what a player can do; assisted: with debug help
MODES = ('fast', 'human')
PICTURES = ('video', 'stills', 'none')      # what a machine shows of a run: the live video, its newest still, or the log only
LOCAL = {'id': 'local', 'label': 'This computer', 'picture': 'video'}      # the machine when choices.json lists none
# how a machine is reached is not shown: a user@ or a path, an IPv4 or an IPv6 address in an id or a label is refused
REACH_RE = re.compile(r'[@/\\]|\d+\.\d+\.\d+\.\d+|[0-9A-Fa-f]*:[0-9A-Fa-f]*:')
PAUSE_MS = (0, 10000)         # the range of dbg menudelay (docs/FS-UAE-DEVELOPMENT.md "A watchable pace")
HUMAN_MS = 3000               # the Human view's pause before each choice
BEAT_FRESH_S = 15.0           # a starter whose beat is older than this is not there
GOOD_FOR_S = 600              # a request the starter finds later than this is not started
POST_MAX = 4096               # the largest body of a start or a stop
DOC_MAX = {CHOICES: 2 << 20, STATE: 64 << 10, REQUEST: 64 << 10, STOP: 4096}
ROWS_MAX = 2000               # the most builds or plays taken from choices.json
SHOWN_RUNS = 20               # the earlier runs listed
LOG_PART = 64 * 1024          # the most log one answer carries
TRIES, WAIT_S = 5, 0.05       # a file caught while it is renamed is read, or written, again
# A FAILED RUN'S FILES (docs/FAILURE_CLIPS.md, tools/failure_clip.py): the starter puts them in runs/ID/ beside the log.
# The page names them by these words only; the notice's retry list is the only source of a retry's part.
NOTICE = 'failure-notice.json'
FORMATS[NOTICE] = 'aw-failure-notice'
DOC_MAX[NOTICE] = 256 << 10
FAILURE_FILES = {'failure-first-stall': ('failure-first-stall.mp4', 'video/mp4'),
                 'failure-final': ('failure-final.mp4', 'video/mp4'),
                 'failure-map': ('failure-map.png', 'image/png'),
                 'failure-notice': (NOTICE, 'application/json'),
                 'failure-text': ('failure-notice.txt', 'text/plain; charset=utf-8')}
CLIP_WORDS = {'failure-first-stall.mp4': 'failure-first-stall', 'failure-final.mp4': 'failure-final'}
COVERS = ('first_stall', 'final')
INSPECT = 'map.html?run=%s'   # the Map page's run layer, beside playtest.html (amiwind-toolkit/)
RETRY_MAX = 12


class Refused(ValueError):
    """What was asked is not done; STATUS is the HTTP answer that says so."""
    def __init__(self, text, status=400):
        super().__init__(text)
        self.status = status


def _text(value, limit=300):
    return live_feed.one_line(value, limit) if isinstance(value, str) else ''


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value == value else None


def is_id(value):
    return isinstance(value, str) and ID_RE.match(value) is not None


def read_doc(folder, name):
    """The JSON object FOLDER/NAME, None when there is none; Refused (503) saying why it cannot be used."""
    path, why = Path(folder) / name, ''
    for attempt in range(TRIES):
        if attempt:
            time.sleep(WAIT_S)
        try:
            if path.is_symlink():
                raise Refused('%s is a link' % name, 503)
            if path.stat().st_size > DOC_MAX[name]:
                raise Refused('%s is larger than %d bytes' % (name, DOC_MAX[name]), 503)
            doc = json.loads(path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            return None
        except OSError:
            why = 'cannot be read'
            continue
        except ValueError as e:
            if isinstance(e, Refused):
                raise
            why = 'is not whole JSON'
            continue
        if not isinstance(doc, dict) or doc.get('format') != FORMATS[name] or doc.get('schema') != SCHEMA:
            raise Refused('%s is not %s schema %d' % (name, FORMATS[name], SCHEMA), 503)
        return doc
    raise Refused('%s %s' % (name, why), 503)


def write_doc(folder, name, doc):
    """DOC into FOLDER/NAME, whole: written into a temporary file beside it (a dot first; the same name every time, so
    none pile up) and renamed over it. A rename refused because a reader holds the file is tried again."""
    path = Path(folder) / name
    part = path.with_name('.%s.part' % name)
    data = json.dumps(dict({'format': FORMATS[name], 'schema': SCHEMA}, **doc), indent=1, ensure_ascii=False) + '\n'
    part.write_text(data, encoding='utf-8', newline='\n')
    for attempt in range(TRIES):
        try:
            os.replace(part, path)
            return
        except PermissionError:
            if attempt == TRIES - 1:
                raise
            time.sleep(WAIT_S)


def _machines(rows, errors):
    """The machines of choices.json: {id, label, picture} each. No list, or an empty one, is this computer alone. A row
    with any other field, or with something that looks like an address, a user or a path, is left out: the error names the
    row and the field, never the value. A list whose rows are all wrong gives no machine, never this computer instead."""
    if rows is None or rows == []:
        return [dict(LOCAL)]
    if not isinstance(rows, list):
        errors.append('machines is not a list')
        return []
    out = []
    for n, row in enumerate(rows[:ROWS_MAX], 1):
        row = row if isinstance(row, dict) else {}
        clean = {'id': row.get('id'), 'label': _text(row.get('label'), 200), 'picture': row.get('picture')}
        more = sorted(_text(str(k), 40) for k in set(row) - set(clean))
        if more:
            errors.append('machines row %d has more than an id, a label and a picture (%s)' % (n, ', '.join(more[:5])))
        elif not is_id(clean['id']) or clean['id'] in [m['id'] for m in out] or not clean['label']:
            errors.append('machines row %d has no id of its own or no label' % n)
        elif REACH_RE.search(clean['id']) or REACH_RE.search(clean['label']):
            errors.append('machines row %d has an address, a user or a path in its id or label' % n)
        elif clean['picture'] not in PICTURES:
            errors.append('machines row %d does not say video, stills or none' % n)
        else:
            out.append(clean)
    return out


def _e2e(value):
    """An end-to-end play's own fields (tools/playtest_chains.py rows): {quest, reach, last, parts, playable}, each of
    its type; None for any other play. A row that does not say it is playable is not."""
    if not isinstance(value, dict):
        return None
    parts = _number(value.get('parts'))
    return {'quest': _text(value.get('quest'), 80), 'reach': _text(value.get('reach'), 400),
            'last': _text(value.get('last'), 600), 'parts': int(parts) if parts and parts > 0 else 0,
            'playable': value.get('playable') is True}


def read_choices(folder):
    """{'builds', 'plays', 'machines', 'errors'}: the rows of choices.json that follow the format, in its order; errors
    says what is wrong with the others. Refused (503) when there is no choices.json."""
    doc = read_doc(folder, CHOICES)
    if doc is None:
        raise Refused('the starter has written no %s yet' % CHOICES, 503)
    out = {'builds': [], 'plays': [], 'errors': []}
    for kind in ('builds', 'plays'):
        rows, seen = doc.get(kind), set()
        if not isinstance(rows, list):
            out['errors'].append('%s is not a list' % kind)
            continue
        if len(rows) > ROWS_MAX:
            out['errors'].append('%s: only the first %d of %d are listed' % (kind, ROWS_MAX, len(rows)))
        for n, row in enumerate(rows[:ROWS_MAX], 1):
            row = row if isinstance(row, dict) else {}
            clean = {'id': row.get('id'), 'label': _text(row.get('label'), 200)}
            if not is_id(clean['id']) or clean['id'] in seen or not clean['label']:
                out['errors'].append('%s row %d has no id of its own or no label' % (kind, n))
                continue
            if kind == 'plays':
                if row.get('lane') not in LANES:
                    out['errors'].append('plays row %d (%s) does not say honest or assisted' % (n, clean['id']))
                    continue
                minutes = _number(row.get('minutes'))
                clean.update(group=_text(row.get('group'), 80), lane=row['lane'], script=_text(row.get('script'), 200),
                             about=_text(row.get('about'), 900), minutes=minutes if minutes and minutes > 0 else None,
                             e2e=_e2e(row.get('e2e')))
                clean['playable'] = clean['e2e']['playable'] if clean['e2e'] else True
            seen.add(clean['id'])
            out[kind].append(clean)
    out['machines'] = _machines(doc.get('machines'), out['errors'])
    return out


def _step(value):
    if not isinstance(value, dict):
        return None
    out = {'n': _number(value.get('n')), 'of': _number(value.get('of')), 'text': _text(value.get('text'), 400)}
    return out if out['n'] is not None or out['text'] else None


def _clean_state(doc):
    """The fields of a state.json that are used, each of its type; an unknown state is idle without a run."""
    doc = doc or {}
    run = doc.get('run') if is_id(doc.get('run')) else None
    state = doc.get('state') if doc.get('state') in STATES and (run or doc.get('state') == 'idle') else 'idle'
    return {'beat': _number(doc.get('beat')), 'state': state, 'run': run if state != 'idle' else None,
            'machine': doc.get('machine') if is_id(doc.get('machine')) else None,
            'session': doc.get('session') if is_id(doc.get('session')) else None, 'script': _step(doc.get('script')),
            'macro': _text(doc.get('macro'), 200), 'step': _step(doc.get('step')), 'why': _text(doc.get('why'), 600),
            'started': _number(doc.get('started')), 'ended': _number(doc.get('ended'))}


def run_folder(folder, run):
    """The folder of the run RUN, Refused (404) when it is not a run of FOLDER."""
    path = Path(folder) / RUNS / run if is_id(run) else None
    if path is None or path.is_symlink() or not path.is_dir():
        raise Refused('no such run', 404)
    return path


def run_file(folder, run, name):
    """The plain file NAME (game.log, "recording": the first of RECORDINGS there is, or a word of FAILURE_FILES) of the
    run RUN; Refused (404)."""
    root = run_folder(folder, run)
    names = (RECORDINGS if name == 'recording' else (LOG,) if name == LOG else
             (FAILURE_FILES[name][0],) if name in FAILURE_FILES else ())
    for one in names:
        path = root / one
        if path.is_file() and not path.is_symlink():
            return path
    raise Refused('the run has no %s' % ('recording' if name == 'recording' else 'log' if name == LOG else
                                         name.replace('-', ' ') if name in FAILURE_FILES else 'such file'), 404)


def _xyz(value):
    vals = [v for v in (value if isinstance(value, list) else []) if _number(v) is not None]
    return vals[:3] if len(vals) >= 3 else None


def failure(folder, run):
    """What the page shows of a failed run's notice (runs/RUN/failure-notice.json): the work item, what failed, where (the
    console's own place line), the target, the clips there are, the map still, the Inspect route and the saved parts a
    retry can start from. Plain words and numbers only, never a path; None when the run has no notice."""
    try:
        root = run_folder(folder, run)
        doc = read_doc(root, NOTICE)
    except Refused:
        return None
    if doc is None:
        return None
    item = doc.get('item') if isinstance(doc.get('item'), dict) else {}
    macro = doc.get('macro') if isinstance(doc.get('macro'), dict) else {}
    last = doc.get('last') if isinstance(doc.get('last'), dict) else None
    place = None
    if last:
        place = {'map': _text(last.get('map'), 80), 'type': last.get('type') if last.get('type') in
                 ('Interior', 'Exterior') else None, 'cell': _text(last.get('cell'), 120),
                 'region': _text(last.get('region'), 80), 'local': _xyz(last.get('local')),
                 'global': _xyz(last.get('global')), 'facing': _number(last.get('facing')),
                 'tilt': _number(last.get('tilt')), 'from': _text(last.get('from'), 80)}
    clips = []
    for c in doc.get('clips') if isinstance(doc.get('clips'), list) else []:
        word = CLIP_WORDS.get(c.get('file')) if isinstance(c, dict) else None
        if word and (root / c['file']).is_file() and not (root / c['file']).is_symlink():
            clips.append({'name': word, 'covers': [k for k in (c.get('covers') or []) if k in COVERS],
                          'seconds': _number(c.get('seconds')), 'note': _text(c.get('note'), 200),
                          'short': _text(c.get('short'), 200)})
    retry = []
    for o in doc.get('retry') if isinstance(doc.get('retry'), list) else []:
        if isinstance(o, dict) and is_id(o.get('id')) and len(retry) < RETRY_MAX:
            retry.append({'id': o['id'], 'label': _text(o.get('label'), 200) or o['id']})
    still = doc.get('map_still') == FAILURE_FILES['failure-map'][0] and (root / doc['map_still']).is_file()

    def leg(key):
        v = doc.get(key) if isinstance(doc.get(key), dict) else {}
        n, of = _number(v.get('n')), _number(v.get('of'))
        return {'n': n, 'of': of} if n is not None and of is not None else None
    tries = leg('tries')
    target = doc.get('target') if isinstance(doc.get('target'), dict) else {}
    return {'item': _text(item.get('id'), 90), 'macro': _text(macro.get('title') or macro.get('name'), 200),
            'what': _text(doc.get('what'), 400), 'leg': leg('leg'), 'point': leg('point'), 'tries': tries,
            'target': _xyz(target.get('global')), 'rise': _number(doc.get('rise')), 'place': place,
            'clips': clips, 'clips_why': None if clips else _text(doc.get('clips_why'), 300) or 'no clip was made',
            'map_still': bool(still), 'map_still_why': None if still else _text(doc.get('map_still_why'), 300),
            'text': (root / FAILURE_FILES['failure-text'][0]).is_file(), 'inspect': INSPECT % run,
            'retry': retry, 'retry_why': None if retry else _text(doc.get('retry_why'), 300) or 'no saved part'}


def _asked(doc):
    """What was asked for, as the page shows it: the labels as they were then."""
    doc = doc or {}
    shown = doc.get('shown') if isinstance(doc.get('shown'), dict) else {}
    pace = doc.get('pace') if isinstance(doc.get('pace'), dict) else {}
    saves_in = doc.get('saves_in') if isinstance(doc.get('saves_in'), dict) else {}
    return {'at': _number(doc.get('at')), 'build': _text(shown.get('build')) or _text(doc.get('build')),
            'play': _text(shown.get('play')) or _text(doc.get('play')), 'script_name': _text(shown.get('script')),
            'retry_of': {'run': saves_in['run'], 'part': _text(shown.get('from'), 200) or _text(saves_in.get('part'), 90)}
            if is_id(saves_in.get('run')) else None,
            'machine': _text(shown.get('machine')) or _text(doc.get('machine')),
            'picture': shown.get('picture') if shown.get('picture') in PICTURES else LOCAL['picture'],
            'lane': shown.get('lane') if shown.get('lane') in LANES else None, 'record': doc.get('record') is True,
            'pace': {'mode': pace.get('mode'), 'choice_pause_ms': _number(pace.get('choice_pause_ms')) or 0}
            if pace.get('mode') in MODES else None}


def _row(folder, run, state, asked):
    """One run as the page shows it: what was asked, its state, and which files it has."""
    row = dict(asked, id=run, **{k: state[k] for k in ('state', 'session', 'script', 'macro', 'step', 'why', 'started', 'ended')})
    row['machine'] = row['machine'] or state['machine'] or ''
    for key, name in (('log', LOG), ('recording', 'recording')):
        try:
            row[key] = run_file(folder, run, name).stat().st_size
        except (Refused, OSError):
            row[key] = None
    row['failure'] = failure(folder, run) if row['state'] in ENDED else None
    return row


def _add_session(row, live_folder):
    """The script, step and last result out of the run's live session, where the starter did not say them."""
    if not (live_folder and row['session']):
        return row
    try:
        doc = live_feed.read_status(Path(live_folder) / row['session'])
    except (live_feed.Refused, OSError):
        return row
    row['script'] = row['script'] or _step({'text': doc.get('macro')})
    row['step'] = row['step'] or _step(doc.get('step'))
    row['result'] = _text(doc.get('result'), 400)
    return row


def _still(row, live_folder):
    """Which still the run's live session shows now (its time and size), for a machine that gives stills; else None."""
    if not (live_folder and row['session'] and row['picture'] == 'stills'):
        return None
    try:
        found = live_feed.newest_frame(Path(live_folder) / row['session'])
    except (live_feed.Refused, OSError):
        return None
    return '%x-%x' % (found[1].st_mtime_ns, found[1].st_size) if found else None


def _now(folder):
    """(the run waiting or running, or the one that ended last, or None; the starter's state; the request not taken yet).
    The request is read before the state: a starter writes its state first and moves the request after it, so a run is
    never missed between the two."""
    request = read_doc(folder, REQUEST)
    state = _clean_state(read_doc(folder, STATE))
    if request is not None and not is_id(request.get('id')):
        raise Refused('%s has no id' % REQUEST, 503)
    if state['state'] in BUSY or request is None:
        return state['run'], state, request
    return request['id'], state, request


def starter(state, now):
    seen = None if state['beat'] is None else max(0.0, now - state['beat'])
    return {'there': seen is not None and seen <= BEAT_FRESH_S, 'seen_s': None if seen is None else round(seen, 1)}


def status(folder, live_folder=None, now=None):
    """What the page asks for every second or two: is a starter there, is a run waiting or running, and that run (or the
    one that ended last) with its script, step, reason and files."""
    now = time.time() if now is None else now
    run, state, request = _now(folder)
    busy = state['state'] in BUSY or (request is not None and state['run'] != request['id'])
    out = {'ok': True, 'now': now, 'starter': starter(state, now), 'busy': busy, 'run': None, 'choices': None}
    try:
        st = (Path(folder) / CHOICES).stat()
        out['choices'] = '%x-%x' % (st.st_size, st.st_mtime_ns)
    except OSError:
        pass
    if run is None:
        return out
    if state['run'] != run:                                 # asked for, and no starter has taken it yet
        state = dict(_clean_state(None), state='asked')
    asked = request if request is not None and request['id'] == run else None
    if asked is None:
        try:
            asked = read_doc(run_folder(folder, run), REQUEST)
        except Refused:
            asked = None
    row = _row(folder, run, state, _asked(asked))
    if state['state'] in BUSY:
        _add_session(row, live_folder)
    row['still'] = _still(row, live_folder)
    row['stop_asked'] = busy and _stop_asked(folder, run)
    out['run'] = row
    return out


def _stop_asked(folder, run):
    for where in (Path(folder), Path(folder) / RUNS / run):
        try:
            if (read_doc(where, STOP) or {}).get('run') == run:
                return True
        except Refused:
            continue
    return False


def earlier(folder):
    """The runs that ended, newest first (a run's id starts with its time), at most SHOWN_RUNS."""
    try:
        names = sorted((p.name for p in (Path(folder) / RUNS).iterdir() if is_id(p.name)), reverse=True)
    except OSError:
        names = []
    out = []
    for name in names:
        try:
            root = run_folder(folder, name)
            state = _clean_state(read_doc(root, STATE))
            if state['state'] in ENDED and state['run'] == name:
                out.append(_row(folder, name, state, _asked(read_doc(root, REQUEST))))
        except (Refused, OSError):
            continue
        if len(out) == SHOWN_RUNS:
            break
    return out


def check_start(choices, body):
    """The request a page's BODY asks for, every part checked against CHOICES and the ranges; Refused (400) otherwise."""
    if not isinstance(body, dict) or set(body) != {'machine', 'build', 'play', 'record', 'pace'}:
        raise Refused('a start is {"machine", "build", "play", "record", "pace"} and nothing else')
    picked = {}
    for kind in ('machine', 'build', 'play'):
        rows = [r for r in choices[kind + 's'] if r['id'] == body[kind]]
        if not rows:
            raise Refused('no such %s in the starter\'s list' % kind)
        picked[kind] = rows[0]
    if not picked['play']['playable']:
        raise Refused('that play has nothing to play yet: %s' % (picked['play']['e2e'] or {}).get('reach', 'no part'))
    if not isinstance(body['record'], bool):
        raise Refused('record is true or false')
    if body['record'] and picked['machine']['picture'] != 'video':
        raise Refused('that machine gives no video to record')
    pace = body['pace']
    if not isinstance(pace, dict) or set(pace) != {'mode', 'choice_pause_ms'} or pace['mode'] not in MODES:
        raise Refused('the pace is {"mode": "fast" or "human", "choice_pause_ms"}')
    pause = pace['choice_pause_ms']
    if not isinstance(pause, int) or isinstance(pause, bool) or not PAUSE_MS[0] <= pause <= PAUSE_MS[1]:
        raise Refused('the pause before a choice is a whole number from %d to %d ms' % PAUSE_MS)
    if pace['mode'] == 'fast' and pause:
        raise Refused('the fast pace has no pause before a choice')
    machine, build, play = picked['machine'], picked['build'], picked['play']
    return {'machine': machine['id'], 'build': build['id'], 'play': play['id'], 'record': body['record'],
            'pace': {'mode': pace['mode'], 'choice_pause_ms': pause},
            'shown': {'machine': machine['label'], 'picture': machine['picture'], 'build': build['label'],
                      'play': play['label'], 'script': play['script'], 'lane': play['lane']}}


def start(folder, body, now=None):
    """request.json for what a page's BODY asks for, and its id. Refused: no starter (503), a run waiting or running
    (409), a choice that is not in the list or a number out of its range (400). The caller holds a lock: one start at a
    time."""
    now = time.time() if now is None else now
    _free(folder, now)
    return _ask(folder, check_start(read_choices(folder), body), now)


def _free(folder, now):
    """Refused unless a starter is there and no run waits or runs: one playtest at a time."""
    run, state, request = _now(folder)
    if state['state'] in BUSY or request is not None:
        name = status(folder, now=now)['run'] or {}
        raise Refused('one playtest at a time: %s is %s' % (name.get('play') or run, 'waiting for the starter'
                                                            if name.get('state') == 'asked' else state['state']), 409)
    seen = starter(state, now)
    if not seen['there']:
        raise Refused('no starter is running%s' % ('' if seen['seen_s'] is None else ' (last heard from %d s ago)'
                                                   % seen['seen_s']), 503)


def _ask(folder, asked, now):
    run = 'pt-%s-%s' % (time.strftime('%Y%m%d-%H%M%S', time.gmtime(now)), secrets.token_hex(2))
    write_doc(folder, REQUEST, dict({'id': run, 'at': now, 'good_for_s': GOOD_FOR_S}, **asked))
    return run


def retry(folder, body, now=None):
    """request.json for a retry of an ended run from one of its saved parts (BODY {"run", "part"}): the run's own
    machine, build, play, recording and pace, checked against the starter's list again, and saves_in {run, part}, which
    the starter resolves from its own runs/RUN/retry-options.json. Only a part the run's failure notice lists is taken.
    Refused as start() is, and 404 for a run or a part there is not."""
    now = time.time() if now is None else now
    if not isinstance(body, dict) or set(body) != {'run', 'part'} or not is_id(body['run']) or not is_id(body['part']):
        raise Refused('a retry is {"run": the run\'s id, "part": the saved part\'s id} and nothing else')
    root = run_folder(folder, body['run'])
    if _clean_state(read_doc(root, STATE))['state'] not in ENDED:
        raise Refused('that run has not ended', 409)
    part = next((p for p in (failure(folder, body['run']) or {}).get('retry') or [] if p['id'] == body['part']), None)
    if part is None:
        raise Refused('that run has no saved part %s to start again from' % body['part'], 404)
    old = read_doc(root, REQUEST) or {}
    _free(folder, now)
    asked = check_start(read_choices(folder), {k: old.get(k) for k in ('machine', 'build', 'play', 'record', 'pace')})
    asked['shown']['from'] = part['label']
    asked['saves_in'] = {'run': body['run'], 'part': part['id']}
    return _ask(folder, asked, now)


def stop(folder, body, now=None):
    """stop.json for the run a page's BODY names, only when that run is the one waiting or running."""
    now = time.time() if now is None else now
    if not isinstance(body, dict) or set(body) != {'run'} or not is_id(body['run']):
        raise Refused('a stop is {"run": the run\'s id} and nothing else')
    doc = status(folder, now=now)
    if not doc['busy'] or doc['run']['id'] != body['run']:
        raise Refused('that run is not running', 409)
    if not doc['run']['stop_asked']:
        write_doc(folder, STOP, {'run': body['run'], 'at': now})
    return body['run']


def read_log(folder, run, start_at=None):
    """Part of the run's game log, whole lines only: from the byte START_AT (None: its last LOG_PART bytes). The answer
    says where it starts and where to go on; a log shorter than START_AT is read from its beginning (reset)."""
    path = run_file(folder, run, LOG)
    try:
        ended = _clean_state(read_doc(path.parent, STATE))['state'] in ENDED
    except Refused:
        ended = False
    with open(path, 'rb') as f:
        size = os.fstat(f.fileno()).st_size
        reset = start_at is not None and start_at > size
        at = 0 if reset else start_at
        if at is None:
            at = max(0, size - LOG_PART)
            if at:
                f.seek(at)
                at += len(f.readline())                     # the part starts at the beginning of a line
        f.seek(at)
        data = f.read(LOG_PART)
    cut = data.rfind(b'\n') + 1
    if cut == 0 and (ended or len(data) == LOG_PART):       # one very long line, or a last line without its end
        cut = len(data)
    elif ended and at + len(data) >= size:
        cut = len(data)
    data = data[:cut]
    return {'ok': True, 'run': run, 'from': at, 'next': at + len(data), 'size': size, 'reset': reset, 'ended': ended,
            'text': data.decode('utf-8', 'replace').replace('\r\n', '\n').replace('\r', '\n')}
