#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Save ancestry: every save an automated run keeps carries its history back to a new game (SAVE-ANCESTRY-75).

A run of a macro that starts from the saves an earlier run kept judges only itself: its rung can pass in play from a
save an earlier rung made by a teleport or a given item. The ancestry record closes that gap. Beside the saves a run
kept (RUN/saves, tools/engine_smoke.py --saves-out) it writes RUN/saves/ANCESTRY.json, schema "aw-save-ancestry 1":

    saves        every file of the saves folder: its path under the folder, bytes and SHA-256
    run          the run folder, the build run and image (SESSION-REPORT.json), the macro, its file's SHA-256, the commit
    start        where the run began: a new game (the title's New Game, a completegamerestart or newgame step, or New
                 Game picked with the menu's own keys, dbg menu pick), a map start, the
                 saves of an earlier run (that folder's ANCESTRY.json, its SHA-256 and its own verdict), or unknown
    verdict      the quest ladder's line for a quest macro (tools/quest_ladder.py), else the script's done line
    kind         played or assisted (tools/macro_library.py run_kind on the verdict line), with its evidence
    interventions every completed step that stood in for the player (macro_library.py BYPASSES, by the macro checker's
                 own rules: a teleport, a given item, god mode, a gym visit...), with its step text
    lane         honest or assisted (dbg lane, read from the goto and interact lines)
    gym          the two cheap witnesses of the gym: a dbg gym step in the run, and an aw_gym_ item id in a kept save
    marks        the debug-use mark of every kept save (the second witness, below): clean, marked (its kinds by
                 name), unknown (a save of a build that keeps no mark, or a game loaded from one) or unreadable
    uninterrupted true only when this run is a played pass with no intervention, no gym witness and no kept save
                 carrying a debug-use mark AND its start is a new game or an earlier record that is itself
                 uninterrupted (checked by its SHA-256); else false with the rung where the chain was broken, or null
                 ("ancestry unknown") when the start has no record or a record that does not match

The record is the primary witness: what a save went through is read from the run logs of the chain. The save's own
witnesses are extras, never proof of a clean history. The aw_gym_ item check reads ids in the bytes (a gym item can be
sold). The debug-use mark (engine/aga/src/aw_debuguse.h, docs/SAVEGAME_PLAN.md "The debug-use mark") is kept by the
engine itself: one bit per kind of debug command that stood in for play, set where the command takes effect and carried
by every later save; New Game starts it clean and the game never clears it. It is the label's two last bytes (file
bytes 98 and 99, u16 little-endian): bit 15 kept (a build that keeps the mark wrote it), bit 14 unknown before (the game
was loaded from a save that kept none), bits 0 to 13 the kinds (DEBUG_USE_BITS). A set kind interrupts the chain at
that rung even when the run's lines show nothing (a command typed before the run, or in an earlier session of that
save); a save without the mark reads as unknown, never as clean.

    save_ancestry.py write RUN --entry NAME [--start-saves DIR | --new-game] [--ladder LINE] [--commit SHA]
                     [--repo ROOT] [--out FILE]
    save_ancestry.py check RECORD_OR_SAVES_DIR      the chain back to its origin; exit 0 uninterrupted, 1 interrupted,
                                                    2 unknown
    save_ancestry.py chart RECORD ...               rungs passed in play, and the longest uninterrupted played chain
                                                    from a new game
    save_ancestry.py inspect SAVE ...               the kept save's own witnesses: its debug-use mark by name and
                                                    family, and the aw_gym_ item ids in its bytes; exit 0 every save
                                                    clean, 1 a witness found, 2 none found but a mark unknown or a file
                                                    unreadable

Every command prints one result line ("ANCESTRY ..."). Standard library only; the run's lines are read with the
macro checker's and the ladder's own rules (tools/macro_library.py, tools/quest_ladder.py).
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys
import zlib
from pathlib import Path

SCHEMA = 'aw-save-ancestry 1'
RECORD = 'ANCESTRY.json'
GYM_ITEM = re.compile(rb'aw_gym_[a-z0-9_]{1,60}')                     # engine/aga/src/aw_gym.c: every gym copy's id
# a dbg gym step that goes to the gym or changes anything there; its listing words (status, kits, list, help, log) do not
GYM_STEP = re.compile(r'^(dbg gym|aw_gym)\b(?!\s+(status|kits|list|help|log\b.*)\s*$)', re.I)
NEW_GAME_STEP = re.compile(r'^(dbg completegamerestart|dbg newgame|aw_complete_game_restart)\b', re.I)
NEW_GAME_LINE = 'new game started ('                                    # aw_complete_game_restart's last line
# a New Game picked in the title or pause menu with the menu's own keys (DBG-NEWGAME-MAINMENU-ALIASES-77: dbg menu pick,
# engine/aga/src/aw_menu.c pick_key; its done line once the question's New game or Yes was pressed)
MENU_PICK_STEP = re.compile(r'^(dbg menu pick|aw_winkeys pick)\b', re.I)
MENU_NEW_GAME_LINE = re.compile(r'menu pick: done: .*\(the new game starts\)')
# the debug-use mark (engine/aga/src/aw_save_codec.c: AWS4 header 12 bytes, sequence 4, profile 4, content 32, place 16,
# then the 32-byte label; the mark is its bytes 30 and 31)
LABEL_AT, LABEL_BYTES = 68, 32
MARK_AT = LABEL_AT + 30
DEBUG_USE_KEPT, DEBUG_USE_UNKNOWN, DEBUG_USE_KINDS = 0x8000, 0x4000, 0x3fff
# bit: (name, the commands that set it), as engine/aga/src/aw_debuguse.c names[] and families[] hold them
DEBUG_USE_BITS = (
    ('gym visit', 'dbg gym and its stations'),
    ('teleport', 'dbg tp, tp id, tp map, tp menu, door roulette, door go, scene, tpscene, recall, unstuck, recover, '
                 'reset location, view, shroompicker, the galleries and test rooms, cam recall, facetrack, aw hors, '
                 'aw nerevarine; coc, coe; Position, PositionCell and SetPos on the player'),
    ('items given', 'dbg give, additem, inventory grant, gear, weapon, torch, soulgem, consume, condition, cycleitems '
                    'here, cast spell grant and make, aw nerevarine; AddItem, RemoveItem, Equip, Drop, AddSpell, '
                    'RemoveSpell, the soul gem functions'),
    ('god mode', 'dbg god, godmode, tp id ... god, tgm, god'),
    ('no-clip', 'dbg noclip, noclip, tcl, fly'),
    ('stats set', 'dbg setattr, levelup use, raise and book, setlevel, maxstats, restorestats, superspeed, noburden, '
                  'werewolf, quickchar, race, set race, characterchange, aw hors, aw nerevarine; Set, Mod and '
                  'ModCurrent of the player\'s stats; BecomeWerewolf on the player'),
    ('quest set', 'dbg quest, quests, mwscript result, mwscript call journal, setglobal, raiserank and the faction and '
                  'standing calls, aw hors, aw nerevarine; Journal, SetJournalIndex, AddTopic'),
    ('world changed', 'dbg kill, despawn, spawn, creatures off, combat calm, door lock and unlock, doorlocks off, '
                      'weather, worldbounds off, companion, pickcompanion, companiontest, dbattack, levitate, cast '
                      'now, cast strike, mwscript off and its calls that set (disposition, setlocal, startscript, '
                      'stopscript, placeatpc, controls, forcegreeting, aifollow, summon); Enable, Disable, '
                      'the AI packages, PlaceAtPC, PlaceAtMe, PlaceItem, Position, SetPos, SetAngle and the stats of '
                      'another, '
                      'ChangeWeather, ModRegion, StartScript, StopScript, Cast, ExplodeSpell, RemoveSpellEffects, Lock, '
                      'Unlock, Activate, StartCombat, StopCombat and the other functions that set'),
    ('time set', 'dbg time, set time, settime, timeofday, 24hrcycle, daynight off, cam recall'),
    ('vanish', 'dbg vanish, tp id ... vanish'),
)


def debug_mark(path):
    """The debug-use mark of the save file PATH: {state, word, kinds, unknown_before, why}. STATE is clean (kept, no
    kind, no unknown bit), marked (a kind set: KINDS their names), unknown (no kept mark: an older form or a build that
    keeps none; or kept with only the unknown bit: loaded from such a save, nothing set since) or unreadable (not a
    save whose size and checksum hold). Never clean without the kept bit."""
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        return {'state': 'unreadable', 'word': None, 'kinds': [], 'unknown_before': None, 'why': str(e)}

    def out(state, word, why, kinds=(), before=None):
        return {'state': state, 'word': None if word is None else '0x%04x' % word, 'kinds': list(kinds),
                'unknown_before': before, 'why': why}
    if len(data) < LABEL_AT + LABEL_BYTES or data[:3] != b'AWS' or data[3:4] not in (b'1', b'2', b'3', b'4'):
        return out('unreadable', None, 'not a save (%d bytes, no AWS1 to AWS4 header)' % len(data))
    size, crc = struct.unpack_from('<II', data, 4)
    if size != len(data):
        return out('unreadable', None, 'its size field %d is not its size %d' % (size, len(data)))
    if crc != zlib.crc32(data[12:]) & 0xffffffff:
        return out('unreadable', None, 'its checksum does not match its bytes (damaged)')
    if data[3:4] != b'4':
        return out('unknown', None, 'an AWS%s save: an older form that keeps no debug-use mark' % data[3:4].decode())
    word = data[MARK_AT] | data[MARK_AT + 1] << 8
    if not word & DEBUG_USE_KEPT or 0 not in data[LABEL_AT:MARK_AT]:
        return out('unknown', word, 'a save of a build that keeps no debug-use mark')
    kinds = [DEBUG_USE_BITS[b][0] if b < len(DEBUG_USE_BITS) else 'kind %d' % b
             for b in range(14) if word & (1 << b)]
    before = bool(word & DEBUG_USE_UNKNOWN)
    if kinds:
        return out('marked', word, ', '.join(kinds) + ('; before that unknown (loaded from a save that kept no mark)'
                                                       if before else ''), kinds, before)
    if before:
        return out('unknown', word, 'none since a load of a save that kept no mark; before that unknown', (), True)
    return out('clean', word, 'clean: no debug command that stands in for play since its new game', (), False)


def mark_line(mark):
    """One line of a save's debug-use mark for a person."""
    word = (' %s' % mark['word']) if mark['word'] else ''
    return 'debug-use mark %s%s: %s' % (mark['state'].upper(), word, mark['why'])


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 16), b''):
            h.update(block)
    return h.hexdigest()


def saves_listing(folder):
    """[{path, bytes, sha256}] of every file under FOLDER (the record itself left out), sorted by path."""
    out = []
    folder = Path(folder)
    if not folder.is_dir():
        return out
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.name != RECORD:
            out.append({'path': p.relative_to(folder).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha256_file(p)})
    return out


def gym_items(path):
    """The aw_gym_ item ids found in the bytes of the save file PATH, sorted (an extra witness only)."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return []
    return sorted({m.group(0).decode('ascii') for m in GYM_ITEM.finditer(data)})


def run_lines(run):
    """The run's console lines (logs/console.log, else awctl/console.log)."""
    for rel in ('logs/console.log', 'awctl/console.log'):
        p = Path(run) / rel
        if p.is_file():
            return p.read_text(encoding='utf-8', errors='replace').splitlines()
    return []


def completed_steps(lines):
    """(line number, step text) of every completed main step of the batches in LINES (tools/quest_ladder.py STEP and
    Step: the text without its observation and its origin)."""
    import quest_ladder
    out = []
    for no, line in enumerate(lines):
        m = quest_ladder.STEP.match(line)
        if m:
            s = quest_ladder.Step(no, m)
            if s.state == 'completed':
                out.append((no + 1, s.text))
    return out


def interventions(steps):
    """[{line, step, shortcut}] of every step that stood in for the player (macro_library BYPASSES)."""
    import macro_library
    found = macro_library.line_shortcuts([t for _, t in steps])
    out = []
    for (no, text), kinds in zip(steps, found):
        for k in sorted(kinds):
            if k in macro_library.BYPASSES:
                out.append({'line': no, 'step': text[:200], 'shortcut': k})
    return out


def lane_of(lines):
    """'assisted' when any goto or interact line was printed in the assisted lane, else 'honest'."""
    import quest_ladder
    return 'assisted' if any(quest_ladder.lane_of(l) != 'honest' for l in lines if 'assisted lane' in l) else 'honest'


def script_done(lines, entry):
    """The last dbgscript done line of ENTRY's file in LINES (tools/quest_ladder.py DONE), '' when there is none."""
    import quest_ladder
    done = ''
    for line in lines:
        m = quest_ladder.DONE.match(line)
        if m and re.sub(r'\.awdbg$', '', m.group('name')) == entry:
            done = line
    return done


def ladder_line(lines, entry):
    """The quest ladder's QUEST RESULT line for ENTRY when it is a quest macro the ladder knows, else None."""
    import quest_ladder
    if entry not in quest_ladder.QUESTS:
        return None
    v = quest_ladder.verdict(lines, entry)
    if v is None:
        return 'QUEST RESULT NONE: no run of %s in the log' % entry
    got = [l for l in v.lines() if l.startswith('QUEST RESULT ')]
    return got[-1] if got else 'QUEST RESULT NONE: the ladder printed no result'


def result_of(verdict, done):
    """PASS / FAIL / INTERVENED / NONE of a run, from its ladder line, else from its script's done line."""
    if verdict:
        m = re.match(r'^QUEST RESULT ([A-Z]+)', verdict)
        return m.group(1) if m else 'NONE'
    if not done:
        return 'NONE'
    return 'PASS' if ' done: completed (' in done and ' 0 not completed' in done else 'FAIL'


def read_record(path):
    """(record, its SHA-256) of the ancestry record at PATH (a file or a saves folder), or (None, why)."""
    p = Path(path)
    if p.is_dir():
        p = p / RECORD
    if not p.is_file():
        return None, 'no ancestry record at %s' % p
    try:
        rec = json.loads(p.read_text(encoding='utf-8'))
    except ValueError as e:
        return None, 'the ancestry record %s does not read (%s)' % (p, e)
    if not isinstance(rec, dict) or rec.get('schema') != SCHEMA:
        return None, 'the ancestry record %s is not "%s"' % (p, SCHEMA)
    return rec, sha256_file(p)


def start_of(entry_start, start_saves, new_game, steps, lines):
    """The record's start: a new game, a map start, an earlier run's saves (with that record checked), or unknown."""
    if new_game:
        return {'kind': 'new-game', 'how': 'declared by the runner (--new-game)', 'uninterrupted': True}
    played_new = [t for _, t in steps if NEW_GAME_STEP.match(t)]
    if played_new and any(NEW_GAME_LINE in l for l in lines):
        return {'kind': 'new-game', 'how': 'the run restarted the game from its start (%s)' % played_new[-1],
                'uninterrupted': True}
    picked = [t for _, t in steps if MENU_PICK_STEP.match(t)]
    if picked and any(MENU_NEW_GAME_LINE.search(l) for l in lines):
        return {'kind': 'new-game', 'how': 'the run started a new game with the menu\'s own keys (%s)' % picked[-1],
                'uninterrupted': True}
    if start_saves:
        rec, sha = read_record(start_saves)
        if rec is None:
            return {'kind': 'saves', 'saves': str(start_saves), 'ancestry': None, 'uninterrupted': None,
                    'why': 'ancestry unknown: %s' % sha}
        broken = [s['path'] for s in rec.get('saves') or ()
                  if (Path(start_saves) / s['path']).is_file() and sha256_file(Path(start_saves) / s['path']) != s['sha256']]
        if broken:
            return {'kind': 'saves', 'saves': str(start_saves), 'ancestry': str(Path(start_saves) / RECORD),
                    'ancestry_sha256': sha, 'uninterrupted': None,
                    'why': 'ancestry unknown: the start save%s %s changed after its record was written'
                           % ('' if len(broken) == 1 else 's', ', '.join(broken))}
        state, why = chain_state(chain(start_saves))     # the earlier chain judged again, never its written verdict
        return {'kind': 'saves', 'saves': str(start_saves), 'ancestry': str(Path(start_saves) / RECORD),
                'ancestry_sha256': sha, 'from': (rec.get('run') or {}).get('entry'), 'uninterrupted': state,
                'why': why}
    if entry_start and entry_start.get('kind') == 'title':
        return {'kind': 'new-game', 'how': 'the entry starts at the title (its New Game)', 'uninterrupted': True}
    if entry_start and entry_start.get('kind') == 'map':
        return {'kind': 'map', 'map': entry_start.get('map'), 'uninterrupted': False,
                'why': 'the run starts on map %s, not from a new game' % entry_start.get('map')}
    return {'kind': 'unknown', 'uninterrupted': None, 'why': 'ancestry unknown: the start is not named'}


def own_problems(record):
    """What in RECORD's own run keeps it from being a played pass: [] when it is one."""
    own = []
    if record['result'] != 'PASS':
        own.append('its verdict is %s' % record['result'])
    if record['kind']['class'] != 'played':
        own.append('its run is %s (%s)' % (record['kind']['kind'] or record['kind']['class'], record['kind']['evidence']))
    if record['interventions']:
        own.append('%d step%s stood in for the player (%s)' % (
            len(record['interventions']), '' if len(record['interventions']) == 1 else 's',
            ', '.join(dict.fromkeys(i['shortcut'] for i in record['interventions']))))
    if record['lane'] != 'honest':
        own.append('it ran in the %s lane' % record['lane'])
    if record['gym']['steps']:
        own.append('it went to the gym (%s)' % record['gym']['steps'][0]['step'])
    if record['gym']['items']:
        own.append('a kept save holds gym items (%s)' % ', '.join(record['gym']['items'][:4]))
    marked = [m for m in record.get('marks') or () if m.get('state') == 'marked']
    if marked:
        own.append('%d kept save%s carr%s the debug-use mark (%s: %s)' % (
            len(marked), '' if len(marked) == 1 else 's', 'ies' if len(marked) == 1 else 'y', marked[0]['path'],
            ', '.join(dict.fromkeys(k for m in marked for k in m['kinds']))))
    return own


def judge(record):
    """(uninterrupted True/False/None, why) of RECORD from its own run and its start (as written: check walks the
    chain again)."""
    run = record['run']
    own = own_problems(record)
    if own:
        return False, 'interrupted at %s: %s' % (run['entry'], '; '.join(own))
    st = record['start']
    if st['uninterrupted'] is True:
        return True, 'uninterrupted from a new game through %s' % run['entry']
    if st['uninterrupted'] is False:
        return False, st.get('why') or 'interrupted before %s (its start %s)' % (run['entry'], st.get('from') or st['kind'])
    return None, st.get('why') or 'ancestry unknown'


def write(run, entry, start_saves=None, new_game=False, ladder=None, commit=None, repo=None, out=None):
    """Write RUN's ancestry record (RUN/saves/ANCESTRY.json, or OUT) and return it."""
    import macro_library
    run = Path(run)
    lines = run_lines(run)
    steps = completed_steps(lines)
    report = macro_library.run_report(run)
    done = script_done(lines, entry)
    verdict = ladder if ladder is not None else ladder_line(lines, entry)
    result = result_of(verdict, done)
    cls, kind, evidence = macro_library.run_kind({'ladder': verdict or ''})
    entry_start, macro_file, macro_sha = None, None, None
    root = Path(repo) if repo else Path(__file__).resolve().parent.parent
    for suffix in ('.awdbg', '.session', '.stack'):
        p = root / 'tests' / 'macros' / (entry + suffix)
        if p.is_file():
            macro_file, macro_sha = p.relative_to(root).as_posix(), sha256_file(p)
            head = [l for l in p.read_text(encoding='utf-8', errors='replace').splitlines() if l.startswith('#% start:')]
            if head:
                try:
                    entry_start = macro_library.parse_start(head[0].split(':', 1)[1].strip())
                except macro_library.MacroError:
                    entry_start = None
            break
    saves_dir = Path(out).parent if out else run / 'saves'
    saves = saves_listing(saves_dir)
    items = sorted({i for s in saves if s['path'].endswith('.aws') for i in gym_items(saves_dir / s['path'])})
    marks = [dict(path=s['path'], **debug_mark(saves_dir / s['path'])) for s in saves if s['path'].endswith('.aws')]
    record = {
        'schema': SCHEMA,
        'run': {'folder': str(run), 'entry': entry, 'macro': macro_file, 'macro_sha256': macro_sha,
                'commit': commit or 'unknown', 'build': macro_library.run_build(report) or 'unknown',
                'image': report.get('image') or 'unknown'},
        'saves': saves,
        'start': start_of(entry_start, start_saves, new_game, steps, lines),
        'verdict': verdict or done or 'no verdict: no ladder line and no done line',
        'result': result,
        'kind': {'class': cls, 'kind': kind, 'evidence': evidence},
        'interventions': interventions(steps),
        'lane': lane_of(lines),
        'gym': {'steps': [{'line': n, 'step': t[:200]} for n, t in steps if GYM_STEP.match(t)], 'items': items},
        'marks': marks,
    }
    record['uninterrupted'], record['why'] = judge(record)
    target = Path(out) if out else run / 'saves' / RECORD
    st = record['start']
    if st.get('ancestry'):
        # the start record by its place beside this one, so the chain still reads when the run folders are mounted
        # elsewhere (a container's /out) or moved together
        try:
            st['ancestry'] = os.path.relpath(Path(st['ancestry']).resolve(), target.parent.resolve()).replace('\\', '/')
        except ValueError:
            pass
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    return record


def state_word(u):
    return 'uninterrupted' if u is True else 'interrupted' if u is False else 'unknown'


def chain(path, limit=512):
    """[(record, path, problem)] from the record at PATH back to its origin (the newest first); the last row's PROBLEM
    names a break (a missing or changed record) or is ''."""
    out, seen, p = [], set(), Path(path)
    while len(out) < limit:
        rec, sha = read_record(p)
        if rec is None:
            out.append((None, p, sha))
            break
        key = str(p.resolve())
        if key in seen:
            out.append((rec, p, 'the chain loops back to %s' % p))
            break
        seen.add(key)
        st = rec.get('start') or {}
        if st.get('kind') != 'saves' or not st.get('ancestry'):
            out.append((rec, p, ''))
            break
        nxt = Path(st['ancestry'])
        if not nxt.is_absolute():
            nxt = (p if p.is_dir() else p.parent) / nxt
        now = sha256_file(nxt) if nxt.is_file() else None
        out.append((rec, p, '' if now == st.get('ancestry_sha256') else
                    'its start record %s %s' % (nxt, 'is missing' if now is None else 'changed after this record')))
        if out[-1][2]:
            break
        p = nxt
    return out


def chain_state(rows):
    """(uninterrupted True/False/None, why) of the chain ROWS (chain()), every record re-judged by its own run: a
    record whose run did not play its rung makes the chain interrupted (the oldest such rung named first), whatever
    else is missing; a missing or changed record, or an origin that is no new game, leaves it unknown or interrupted
    by what the origin is. Never taken from the records' own written verdicts."""
    broken, unknown = [], ''
    for rec, p, problem in rows:
        if rec is None:
            unknown = problem
            break
        own = own_problems(rec)
        if own:
            broken.append('%s (%s)' % (rec['run']['entry'], '; '.join(own)))
        if problem:
            unknown = problem
            break
    if broken:
        return False, 'interrupted at %s' % ', then at '.join(reversed(broken))
    if unknown:
        return None, 'ancestry unknown: %s' % unknown
    st = rows[-1][0].get('start') or {}
    if st.get('kind') == 'new-game':
        return True, 'uninterrupted from a new game through %d run%s (%s)' % (
            len(rows), '' if len(rows) == 1 else 's', ' > '.join(r['run']['entry'] for r, _, _ in reversed(rows)))
    if st.get('kind') == 'map':
        return False, 'interrupted at its origin %s: %s' % (rows[-1][0]['run']['entry'], st.get('why') or 'a map start')
    return None, st.get('why') or 'ancestry unknown: the origin %s names no start' % rows[-1][0]['run']['entry']


def check(path):
    """(exit code, lines) of the chain at PATH: its result line, then every record from the newest back."""
    rows = chain(path)
    state, why = chain_state(rows)
    lines = ['ANCESTRY RESULT %s: %s' % (state_word(state).upper(), why)]
    for rec, p, problem in rows:
        if rec is None:
            lines.append('  ? %s: %s' % (p, problem))
            continue
        own = own_problems(rec)
        states = [m.get('state') for m in rec.get('marks') or ()]
        marks = ', '.join('%d %s' % (states.count(s), s) for s in ('clean', 'marked', 'unknown', 'unreadable')
                          if s in states)
        lines.append('  %s %s (%s, build %s, start %s%s)%s%s' % (
            'played' if not own else 'not played', rec['run']['entry'], rec['result'], rec['run']['build'],
            (rec.get('start') or {}).get('kind', 'unknown'), ('; debug-use marks: ' + marks) if marks else '',
            (': ' + '; '.join(own)) if own else '', (' [%s]' % problem) if problem else ''))
    return {True: 0, False: 1, None: 2}[state], lines


def chart(paths):
    """(rungs passed in play, the longest uninterrupted played chain from a new game: its length and its entries in
    order) over the records at PATHS. The two counts are kept apart: a rung played from a save that was not is
    counted as passed in play and not in the chain."""
    passed, best = 0, []
    for p in paths:
        rec, _ = read_record(p)
        if rec is None:
            continue
        passed += not own_problems(rec)
        rows = chain(p)
        if chain_state(rows)[0] is True and len(rows) > len(best):
            best = [r['run']['entry'] for r, _, _ in reversed(rows)]
    return passed, len(best), best


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    w = sub.add_parser('write', help='write a run\'s ancestry record beside its kept saves')
    w.add_argument('run', type=Path)
    w.add_argument('--entry', required=True, help='the macro library entry the run played (tests/macros/ name)')
    g = w.add_mutually_exclusive_group()
    g.add_argument('--start-saves', type=Path, help='the saves folder the run started from (an earlier RUN/saves)')
    g.add_argument('--new-game', action='store_true', help='the run began with a new game (the runner says so)')
    w.add_argument('--ladder', help='the quest ladder line the runner already has (else judged here)')
    w.add_argument('--commit', help='the commit of the macro library the run used')
    w.add_argument('--repo', type=Path, help='the tree holding tests/macros (default: this one)')
    w.add_argument('--out', type=Path, help='the record\'s file (default RUN/saves/ANCESTRY.json)')
    c = sub.add_parser('check', help='the chain back to its origin')
    c.add_argument('record', type=Path)
    h = sub.add_parser('chart', help='the two counts over a set of records')
    h.add_argument('records', type=Path, nargs='+')
    i = sub.add_parser('inspect', help='a save file\'s own witnesses')
    i.add_argument('saves', type=Path, nargs='+')
    a = ap.parse_args(argv)
    if a.cmd == 'write':
        if not a.run.is_dir():
            print('ANCESTRY REFUSED: no run folder %s' % a.run)
            return 2
        if not a.out and not (a.run / 'saves').is_dir():
            print('ANCESTRY REFUSED: the run %s kept no saves (no saves folder: run it with --saves-out, or name the '
                  'record\'s file with --out)' % a.run)
            return 2
        rec = write(a.run, a.entry, a.start_saves, a.new_game, a.ladder, a.commit, a.repo, a.out)
        print('ANCESTRY %s: %s (%d save file%s, %s)' % (state_word(rec['uninterrupted']).upper(), rec['why'],
                                                       len(rec['saves']), '' if len(rec['saves']) == 1 else 's',
                                                       a.out or a.run / 'saves' / RECORD))
        return 0
    if a.cmd == 'check':
        code, lines = check(a.record)
        print('\n'.join(lines))
        return code
    if a.cmd == 'chart':
        passed, longest, names = chart(a.records)
        print('ANCESTRY CHART: %d of %d run%s passed in play; the longest uninterrupted played chain from a new game: '
              '%d run%s%s' % (passed, len(a.records), '' if len(a.records) == 1 else 's', longest,
                              '' if longest == 1 else 's', (' (%s)' % ' > '.join(names)) if names else ''))
        return 0
    found, states = 0, []
    for p in a.saves:
        items, mark = gym_items(p), debug_mark(p)
        found += bool(items)
        states.append(mark['state'])
        print('%s: %s; %s' % (p, mark_line(mark), ('gym items %s' % ', '.join(items)) if items else
                              'no gym item id in its bytes'))
        for name in mark['kinds']:
            fam = [f for n, f in DEBUG_USE_BITS if n == name]
            print('  %s: %s' % (name, fam[0] if fam else 'a kind this tool has no name for'))
    n = len(a.saves)
    print('ANCESTRY INSPECT: %d of %d save%s carry the debug-use mark, %d clean, %d unknown, %d unreadable; %d hold gym '
          'item ids (extra witnesses only: the run\'s record is the primary one)' % (
              states.count('marked'), n, '' if n == 1 else 's', states.count('clean'), states.count('unknown'),
              states.count('unreadable'), found))
    if found or 'marked' in states:
        return 1
    return 2 if any(s != 'clean' for s in states) else 0


if __name__ == '__main__':
    sys.exit(main())
