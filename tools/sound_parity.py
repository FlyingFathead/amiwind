#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every sound the original game plays, one row each, and where AmiWind plays it (docs/SOUND_PARITY.md).

Three files hold the table's data; the page's blocks are rendered from them:

  config/sound-census.json  the original's side, written by `census` from the game data and the OpenMW sources (the
                            game's own data is never stored in the repository: only the sound records' ids, their file
                            names and the counts of their uses are kept). One entry per sound record (SOUN) of the
                            three masters, each with its uses: the record fields that name it (a light's or a door's
                            sound, a region's, a creature's sound generator, a magic effect's cast, bolt, hit and area
                            sound, the school's default when the effect names none), the scripts and dialogue results
                            that play, stop or ask for it, the Morrowind.ini values that name it (the weathers, the
                            water), the 'sound:' keys of the animation files, and every place of OpenMW's game code
                            (apps/openmw, its Lua scripts) that names it. The animation files' 'soundgen:' keys, which
                            name no record, are counted apart. And (format 2) every CALL SITE of OpenMW's game code that
                            plays, says or stops a sound (sites: its file and line, the function it is in, the call,
                            the records it names or the sound it computes: an item's up or down sound, a topic's
                            voice line, a light's or a door's own sound), with the OpenMW tree it was read from.
  config/sound-parity.json  written by hand: the routes, each one event of the game (a door opens, a barter is closed,
                            an NPC lands from a fall), the uses it covers (matchers on the census), its state in
                            AmiWind and the evidence: the code that asks for the sound (each anchor is a file and a piece
                            of its text, checked to be there), the open register entries of what is missing; and
                            (format 2) the events, one per kind of OpenMW call site (site matchers: file, in, what,
                            call, line), with the same state, anchors and entries. An event that does not play and
                            waits for its register entry names the row of the list it was handed on with (to_file).
  config/sound-parity-history.json  its schema and its runs, one run per line (census, or render after the figures
                            moved): when, the version and commit, the OpenMW tree, the figures per state of the event
                            rows, the records and the routes, and of the event rows per kind. Never written by hand.

THE EVENT ROWS: one per call site of OpenMW's code (its event's state), one per record and kind of use outside that code
(its route's state), one per record nothing uses. A row is plays, partly, missing, outside or unused; a call site whose
event is not-a-sound is a relay (it passes on the sound its caller names), listed and not counted. `tracker` writes the
SFX parity row's figures from them (docs/sound-parity-figures.json, read by tools/complete_game.py).

A route's (and an event's) state:
  plays            AmiWind plays the sound at the event: its anchors are in the code.
  partial          it plays, but a part is missing (an open register entry names it).
  missing          AmiWind has the event, and the sound is not played (an open register entry names it).
  not-implemented  AmiWind has no such event yet (an open register entry names it).
  outside          not the original game's: OpenMW's own additions (its controller support, its Lua settings), named
                   so the census is complete; no register entry.
  not-a-sound      the census found the id as text, and it is not played there (a note says what it is).

A record's row: 'plays' when every in-game use plays, 'partly' when some do, 'missing' when none does; 'outside' when
its only uses are outside the game; 'unused' when nothing uses it.

The check (tests/test_sound_parity.py runs it at every gate) fails when a use of the census matches no route, a call
site matches no event, a route or an event matches nothing, an anchor is not in its file, a route or event that does
not play names no open register entry (an event: nor a to_file row), a missing route's expected anchor is now in the
code (the table is stale), the history's last run has other figures than the table, or the page's blocks are stale.

Usage (census inside the project containers, where the game data and the OpenMW tree are):
  sound_parity.py census --data-files DIR --openmw DIR [--openmw-commit SHA]   the census, and its run appended
  sound_parity.py render                                  the page's blocks (the run appended when the figures moved)
  sound_parity.py check [--bugs FILE]                     the check above, then the figures
  sound_parity.py events [--state S] [--kind K]           every event row, tab separated
  sound_parity.py tracker [--out FILE]                    the SFX parity row's figures
  sound_parity.py show ID                                 one record's row and its routes
  sound_parity.py unmapped                                the census uses no route covers yet
"""
import argparse
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CENSUS = ROOT / 'config' / 'sound-census.json'
ROUTES = ROOT / 'config' / 'sound-parity.json'
PAGE = ROOT / 'docs' / 'SOUND_PARITY.md'
BUGS = ROOT / 'docs' / 'bugs' / 'bugs.json'
CENSUS_FORMAT = 'aw-sound-census-2'          # 2: the call sites of OpenMW's code (sites) and its tree (openmw)
ROUTES_FORMAT = 'aw-sound-parity-2'          # 2: the events, one entry per kind of call site
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
ARCHIVES = ('Morrowind.bsa', 'Tribunal.bsa', 'Bloodmoon.bsa')
STATES = ('plays', 'partial', 'missing', 'not-implemented', 'outside', 'not-a-sound')
IN_GAME = ('plays', 'partial', 'missing', 'not-implemented')
NEEDS_REGISTER = ('partial', 'missing', 'not-implemented')
NEEDS_ANCHOR = ('plays', 'partial')
ROW_STATES = ('plays', 'partly', 'missing', 'outside', 'unused')
SNDG_TYPES = ('LeftFoot', 'RightFoot', 'SwimLeft', 'SwimRight', 'Moan', 'Roar', 'Scream', 'Land')
MGEF_FIELDS = (('CSND', 'cast'), ('BSND', 'bolt'), ('HSND', 'hit'), ('ASND', 'area'))
SCHOOLS = ('Alteration', 'Conjuration', 'Destruction', 'Illusion', 'Mysticism', 'Restoration')
# the script functions that name a sound record (OpenMW 0.53 mwscript/soundextensions.cpp); longest first, so that
# PlaySound3DVP is never read as PlaySound
SCRIPT_FUNCS = ('PlayLoopSound3DVP', 'PlayLoopSound3D', 'PlaySound3DVP', 'PlaySound3D', 'PlaySoundVP', 'PlaySound',
                'StopSound', 'GetSoundPlaying')
SCRIPT_RE = re.compile(r'\b(' + '|'.join(SCRIPT_FUNCS) + r')\b[\s,]*(?:"([^"\r\n]*)"|([A-Za-z0-9_\-\.\']+))', re.I)
EXAMPLES = 3                       # the example ids kept per use
BLOCK = {'history': ('<!-- sound history start -->', '<!-- sound history end -->'),
         'events': ('<!-- sound events start -->', '<!-- sound events end -->'),
         'routes': ('<!-- sound routes start -->', '<!-- sound routes end -->'),
         'records': ('<!-- sound records start -->', '<!-- sound records end -->')}
LINE_RE = re.compile(r'(\.(?:c|h|py|inc|qc|txt|json)):\d+\b')   # an AmiWind file:line in the page (lines drift)


# ---------------------------------------------------------------- the census (the game data, OpenMW)

def z(raw):
    return raw.split(b'\0')[0].decode('cp1252', 'replace').strip()


def strip_script_comments(text):
    """TEXT without its ';' comments (a ';' inside a quoted string stays)."""
    out = []
    for line in text.splitlines():
        quoted, cut = False, len(line)
        for i, c in enumerate(line):
            if c == '"':
                quoted = not quoted
            elif c == ';' and not quoted:
                cut = i
                break
        out.append(line[:cut])
    return '\n'.join(out)


def script_uses(text):
    """[(function, sound id)] of a script's or a dialogue result's text."""
    found = []
    for m in SCRIPT_RE.finditer(strip_script_comments(text)):
        func = next(f for f in SCRIPT_FUNCS if f.casefold() == m.group(1).casefold())
        ident = (m.group(2) if m.group(2) is not None else m.group(3) or '').strip()
        if ident:
            found.append((func, ident))
    return found


def read_masters(data_files):
    """(sounds {id casefold: record}, uses [(id casefold, kind, example)]) of the three masters, later masters
    winning as the game loads them."""
    from mwad.esm import records, subrecords, is_deleted
    from mwad.paths import child_ci
    sounds, final = {}, {}
    for name in MASTERS:
        path = child_ci(Path(data_files), name, required=True)
        print(f'=== the masters: {name} ===', flush=True)
        for kind, flags, payload in records(path.read_bytes()):
            if kind not in ('SOUN', 'LIGH', 'DOOR', 'REGN', 'SNDG', 'MGEF', 'SCPT', 'INFO'):
                continue
            fields = list(subrecords(payload))
            deleted = is_deleted(flags, fields)
            if kind == 'MGEF':
                index = next((struct.unpack('<i', v)[0] for t, v in fields if t == 'INDX'), None)
                key = ('MGEF', index)
            elif kind == 'SCPT':
                head = next((v for t, v in fields if t == 'SCHD'), b'')
                key = ('SCPT', z(head[:32]).casefold())
            elif kind == 'INFO':
                key = ('INFO', next((z(v) for t, v in fields if t == 'INAM'), ''))
            else:
                key = (kind, next((z(v) for t, v in fields if t == 'NAME'), '').casefold())
            if key[1] in (None, ''):
                continue
            if deleted:
                final.pop(key, None)
                if kind == 'SOUN':
                    sounds.pop(key[1], None)
                continue
            if kind == 'SOUN':
                data = next((v for t, v in fields if t == 'DATA'), b'\0\0\0')
                old = sounds.get(key[1], {})
                sounds[key[1]] = {'id': next(z(v) for t, v in fields if t == 'NAME'),
                                  'file': next((z(v) for t, v in fields if t == 'FNAM'), ''),
                                  'volume': data[0], 'min': data[1], 'max': data[2],
                                  'masters': old.get('masters', []) + [name]}
            else:
                final[key] = (fields, next((z(v) for t, v in fields if t in ('NAME', 'SCHD', 'INAM')), ''))
    uses = []
    for (kind, ident), (fields, name) in final.items():
        label = name[:32] if kind != 'MGEF' else 'effect %d' % ident
        if kind in ('LIGH', 'DOOR'):
            for tag, value in fields:
                if tag in ('SNAM', 'ANAM') and z(value):
                    uses.append((z(value).casefold(), f'{kind}.{tag}', label))
        elif kind == 'REGN':
            for tag, value in fields:
                if tag == 'SNAM' and z(value[:32]):
                    uses.append((z(value[:32]).casefold(), 'REGN.SNAM', label))
        elif kind == 'SNDG':
            data = next((v for t, v in fields if t == 'DATA'), b'')
            sound = next((z(v) for t, v in fields if t == 'SNAM'), '')
            gtype = struct.unpack_from('<i', data)[0] if len(data) >= 4 else -1
            creature = next((z(v) for t, v in fields if t == 'CNAM'), '') or '(any creature)'
            if sound and 0 <= gtype < len(SNDG_TYPES):
                uses.append((sound.casefold(), 'SNDG.' + SNDG_TYPES[gtype], creature))
        elif kind == 'MGEF':
            medt = next((v for t, v in fields if t == 'MEDT'), b'')
            school = struct.unpack_from('<i', medt)[0] if len(medt) >= 4 else -1
            for tag, word in MGEF_FIELDS:
                sound = next((z(v) for t, v in fields if t == tag), '')
                if sound:
                    uses.append((sound.casefold(), f'MGEF.{tag}', label))
                elif 0 <= school < len(SCHOOLS):
                    # an effect without its own sound plays its school's (OpenMW 0.53 mwmechanics/spellcasting.cpp
                    # with the school's sounds of files/data-mw/scripts/omw/esmfallbacks.lua)
                    uses.append((f'{SCHOOLS[school]} {word}'.casefold(), f'MGEF.{tag} (the school\'s)', label))
        elif kind in ('SCPT', 'INFO'):
            text = next((v for t, v in fields if t == ('SCTX' if kind == 'SCPT' else 'BNAM')), b'')
            for func, sound in script_uses(text.decode('cp1252', 'replace')):
                uses.append((sound.casefold(), f'{kind}.{func}', label))
    return sounds, uses


def read_ini(data_files):
    """[(id casefold, kind, example)] of Morrowind.ini's values that name a sound record (kept when they do)."""
    from mwad.paths import child_ci
    path = child_ci(Path(data_files), 'Morrowind.ini', required=False)
    if path is None:
        path = child_ci(Path(data_files).parent, 'Morrowind.ini', required=True)
    out, section = [], ''
    for line in path.read_bytes().decode('cp1252', 'replace').splitlines():
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1].strip()
        elif '=' in line and not line.startswith(';'):
            key, value = (p.strip() for p in line.split('=', 1))
            group = 'Weather' if section.startswith('Weather ') else section
            out.append((value.casefold(), 'INI.%s.%s' % (group, re.sub(r'\s*\d+$', ' N', key)), section))
    return out


def archive_files(data_files):
    """{path (lower case, forward slashes): read()} of every .nif and .kf: the archives in load order, then the loose
    files (which win)."""
    from mwad.audit import BSA
    from mwad.paths import child_ci
    files = {}
    for name in ARCHIVES:
        path = child_ci(Path(data_files), name, required=False)
        if path is None:
            continue
        bsa = BSA(path)
        for entry, info in bsa.entries.items():
            if entry.endswith(('.nif', '.kf')):
                files[entry] = (path, info['offset'], info['bytes'])
    meshes = child_ci(Path(data_files), 'Meshes', required=False)
    if meshes is not None:
        for p in meshes.rglob('*'):
            if p.is_file() and p.suffix.lower() in ('.nif', '.kf'):
                files[p.relative_to(meshes.parent).as_posix().lower()] = (p, None, None)
    return files


def read_asset(where):
    path, offset, size = where
    if offset is None:
        return path.read_bytes()
    with path.open('rb') as f:
        f.seek(offset)
        return f.read(size)


KEY_RE = re.compile(rb'sound(?:gen)?\s*:', re.I)
PRINTABLE = frozenset(range(32, 127)) | {9, 10, 13}


def text_key_lines(raw):
    """The text keys' lines that hold 'sound:' or 'soundgen:' in a model or keyframe file: each key is a counted
    string (u32 length, then its bytes, NiTextKeyExtraData); a key may hold several lines."""
    out, seen = [], set()
    for m in KEY_RE.finditer(raw):
        p = m.start()
        for s in range(p, max(3, p - 512), -1):
            length = struct.unpack_from('<I', raw, s - 4)[0]
            if length > 512 or s + length < m.end() or s + length > len(raw):
                continue
            body = raw[s:s + length]
            if all(b in PRINTABLE for b in body):
                if s not in seen:
                    seen.add(s)
                    for line in body.decode('cp1252').replace('\r', '\n').split('\n'):
                        if KEY_RE.match(line.strip().encode('cp1252')):
                            out.append(line.strip())
                break
    return out


def read_animation_keys(data_files):
    """({sound id casefold: [files]}, {soundgen kind: [files]}) of every model and keyframe file's text keys."""
    files = archive_files(data_files)
    print(f'=== the animation keys: {len(files)} models and keyframe files ===', flush=True)
    sounds, gens = {}, {}
    for name in sorted(files):
        for line in text_key_lines(read_asset(files[name])):
            head, value = line.split(':', 1)
            value = value.strip()
            if not value:
                continue
            table = gens if head.strip().casefold() == 'soundgen' else sounds
            table.setdefault(value.casefold(), set()).add(name)
    return ({k: sorted(keyframes_only(v)) for k, v in sounds.items()},
            {k: sorted(keyframes_only(v)) for k, v in gens.items()})


def keyframes_only(names):
    """NAMES without a model whose keyframe file beside it carries the same key (the game plays an animated model's
    keys from its x<name>.kf; the model's own copy is the same key, counted once)."""
    out = set()
    for name in names:
        folder, _, base = name.rpartition('/')
        stem = base[:-4] if base.endswith('.nif') else None
        if stem is not None and {f'{folder}/x{stem}.kf', f'{folder}/{stem}.kf'} & set(names):
            continue
        out.add(name)
    return out


def cpp_literals(line):
    return re.findall(r'"((?:[^"\\\n]|\\.){0,64})"', line)


def lua_literals(line):
    return [m.group(2) for m in re.finditer(r'(["\'])((?:(?!\1)[^\\\n]){0,64})\1', line)]


def read_openmw(openmw, known):
    """[(id casefold, place)] of the places of OpenMW's game code that name a sound record by its id: a string
    constant of apps/openmw (C++) or of its Lua scripts (files/) equal to a record's id, and the school sounds the Lua
    fallbacks build ('<school> cast', ... 'Spell Failure <school>')."""
    openmw = Path(openmw)
    out = []
    # a name OpenMW completes: an item's kind with ' Up' or ' Down' (mwworld/store.cpp the weapon types' sound ids);
    # a prefix of the records it picks one of at random (Store<ESM::Sound>::searchRandom: 'WolfEquip' -> WolfEquip1 ...
    # WolfEquip5; the werewolf's refusal sounds, mwclass getWerewolfRefusalSoundId)
    stems = {}
    for ident in known:
        m = re.fullmatch(r'(.*?) (?:up|down)', ident)
        if m and m.group(1):
            stems.setdefault(m.group(1), []).append(ident)
    sources = sorted(p for p in (openmw / 'apps' / 'openmw').rglob('*') if p.suffix in ('.cpp', '.hpp'))
    luas = sorted((openmw / 'files').rglob('*.lua'))
    print(f'=== OpenMW: {len(sources)} sources, {len(luas)} Lua scripts ===', flush=True)
    for path in sources + luas:
        text = path.read_text(encoding='utf-8', errors='replace')
        rel = path.relative_to(openmw).as_posix()
        lua = path.suffix == '.lua'
        for number, line in enumerate(text.split('\n'), 1):
            stripped = line.split('--', 1)[0] if lua else line.split('//', 1)[0]
            for literal in (lua_literals(stripped) if lua else cpp_literals(stripped)):
                word = literal.casefold()
                if not word:
                    continue
                if re.search(r'searchRandom|RefusalSoundId', stripped):
                    out += [(ident, f'{rel}:{number}') for ident in sorted(known) if ident.startswith(word)]
                elif word in known:
                    out.append((word, f'{rel}:{number}'))
                elif word in stems:
                    out += [(ident, f'{rel}:{number}') for ident in sorted(stems[word])]
            if lua:
                for word in re.findall(r"school \.\. ' (area|bolt|cast|hit)'", stripped):
                    out += [(f'{s} {word}'.casefold(), f'{rel}:{number}') for s in SCHOOLS]
                if re.search(r"'Spell Failure ' \.\. school", stripped):
                    out += [(f'spell failure {s}'.casefold(), f'{rel}:{number}') for s in SCHOOLS]
    return out


# ---------------------------------------------------------------- the call sites (one row per event)
#
# Every place of OpenMW's game code that plays, says or stops a sound is an event of its own: the window's ingredient
# added, a door's opening, a page turned, a scream. The id a place plays is often computed (an item's own up or down
# sound, a creature's sound generator, an effect's cast sound), so the literal places of the records cannot stand for
# the events: the census lists the call sites themselves, each with what it plays.

SITE_SKIP = ('apps/openmw/mwsound/', 'apps/openmw/mwbase/')       # the sound system itself and its interfaces
# ... except the sound system's own events: the region's sounds, the loop near water and under water (its updates)
SITE_ALSO = {'apps/openmw/mwsound/soundmanagerimp.cpp': r'^SoundManager::update'}
SITE_CALLS = 'playSound3D|playSound|say|stopSound3D|stopSound|fadeOutSound3D|setSound'
SITE_RE = re.compile(r'(?:->|\.|(?<![\w:]))(' + SITE_CALLS + r')\s*\(')
SITE_DECL_RE = re.compile(r'^\s*(?:virtual\s+|static\s+|inline\s+)*(?:const\s+)?[\w:<>]+[\s\*&]+(?:[\w<>]+::)*'
                          r'(?:' + SITE_CALLS + r')\s*\(')
LUA_SITE_RE = re.compile(r'\b(ambient\.playSoundFile|ambient\.playSound|ambient\.say|ambient\.stopSoundFile|'
                         r'ambient\.stopSound|core\.sound\.playSoundFile3d|core\.sound\.playSound3d|core\.sound\.say|'
                         r'core\.sound\.stopSoundFile3d|core\.sound\.stopSound3d)\s*\(')
LUA_SITE_DIRS = ('files/data/scripts', 'files/data-mw/scripts')   # the game's own scripts (files/lua_api documents)
# the argument that names the sound, by the call (0-based): playSound3D(where, sound, ...), stopSound3D(where, sound)
SOUND_ARG = {'playSound3D': 1, 'stopSound3D': 1, 'fadeOutSound3D': 1, 'playSound': 0, 'stopSound': 0, 'setSound': 0,
             'core.sound.playSound3d': 0, 'core.sound.playSoundFile3d': 0, 'core.sound.stopSound3d': 0,
             'core.sound.stopSoundFile3d': 0, 'core.sound.say': 0, 'ambient.playSound': 0, 'ambient.playSoundFile': 0,
             'ambient.stopSound': 0, 'ambient.stopSoundFile': 0, 'ambient.say': 0}
# a computed id, read from the expression that gives it: what the place plays
VIA = ((r'getUpSoundId\s*\(', 'the item\'s up sound'), (r'getDownSoundId\s*\(', 'the item\'s down sound'),
       (r'getSoundIdFromSndGen\s*\(', 'the sound generator\'s sound'),
       (r'\bmCastSound\b', 'the effect\'s cast sound'), (r'\bmBoltSound\b', 'the effect\'s bolt sound'),
       (r'\bmHitSound\b', 'the effect\'s hit sound'), (r'\bmAreaSound\b', 'the effect\'s area sound'),
       (r'\bmFailureSound\b', 'the school\'s failure sound'), (r'evt\.substr', 'the animation\'s sound key'),
       (r'getClass\(\)\.getSound\s*\(', 'the carried light\'s sound'), (r'mThunderSoundID', 'the weather\'s thunder'),
       (r'mPlayingAmbientSoundID|mAmbientSound\b', 'the weather\'s loop'),
       (r'mPlayingRainSoundID|mRainSound', 'the weather\'s rain loop'),
       (r'correctSoundPath', 'a voice file'), (r'mBase->mSound\b', 'the light\'s own sound'),
       (r'mOpenSound|\bopenSound\b', 'the door\'s opening sound'), (r'mCloseSound|\bcloseSound\b', 'the door\'s closing sound'),
       (r'getWerewolfRefusalSoundId', 'the werewolf\'s refusal sound'),
       (r'\bresultSound\b', 'the pick\'s or the probe\'s result sound'),
       (r'runtime\.getStringLiteral|runtime\[\d\]', 'the script\'s sound'),
       (r'getRegionSound|regionSound|getNextRandom', 'the region\'s sound'), (r'mSoundIds', 'the effect\'s bolt sound'),
       (r'mWaterSoundUpdater|NearWater', 'the loop near water'))
FUNC_RE = re.compile(r'^\s{0,12}(?:[\w:<>\*&,~]+\s+)+((?:\w+::)*~?\w+)\s*\([^;{}]*$')
FUNC_SKIP = {'if', 'for', 'while', 'switch', 'return', 'catch', 'else', 'case', 'sizeof', 'static_cast', 'do', 'new',
             'delete', 'throw'}
CTOR_RE = re.compile(r'^\s{0,12}((?:\w+::)*(\w+)::~?\2)\s*\([^;{}]*$')     # a constructor: no return type
CLASS_RE = re.compile(r'^\s*(?:class|struct)\s+(\w+)\b[^;]*$')
LUA_FUNC_RE = re.compile(r'^\s*(?:local\s+)?function\s+([\w\.:]+)|^\s*(?:local\s+)?([\w\.\[\]\'"]+)\s*=\s*function\b|'
                         r'^\s*\[?([\w\.\'"]+)\]?\s*=\s*function\b')


def call_args(text, start):
    """(the arguments of the call whose '(' is at START, split at their top-level commas; the end index)."""
    depth, args, cur, i, quote = 0, [], [], start, None
    while i < len(text):
        c = text[i]
        if quote:
            cur.append(c)
            if c == '\\':
                cur.append(text[i + 1:i + 2])
                i += 1
            elif c == quote:
                quote = None
        elif c in '"\'':
            quote = c
            cur.append(c)
        elif c in '([{':
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c in ')]}':
            depth -= 1
            if depth == 0:
                args.append(''.join(cur).strip())
                return [a for a in args if a], i
            cur.append(c)
        elif c == ',' and depth == 1:
            args.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    return [a for a in args + [''.join(cur).strip()] if a], i


def function_start(lines, index, lua=False):
    """(the 0-based line that starts the function line INDEX is in, its name), or (-1, '')."""
    for i in range(index, max(-1, index - 1500), -1):
        line = lines[i]
        if lua:
            m = LUA_FUNC_RE.match(line)
            if m:
                return i, next(g for g in m.groups() if g).strip('\'"')
            continue
        m = FUNC_RE.match(line) or CTOR_RE.match(line)
        if m and m.group(1).rsplit('::', 1)[-1] not in FUNC_SKIP and not line.rstrip().endswith(';') and \
                not line.lstrip().startswith(('//', '*', '#', 'return', '=', '&&', '||', '?', ':', ',')):
            name = m.group(1)
            if '::' not in name:            # a member defined in its class (a script function's execute)
                for j in range(i - 1, max(-1, i - 60), -1):
                    c = CLASS_RE.match(lines[j])
                    if c:
                        name = f'{c.group(1)}::{name}'
                        break
            return i, name
    return -1, ''


def enclosing(lines, index, lua=False):
    """The name of the function the line INDEX (0-based) is in: the nearest line above that starts one."""
    return function_start(lines, index, lua)[1]


def resolve_sound(expr, lines, index, known, depth=0):
    """(ids, via, expr) of an argument EXPR: the record ids it names (a literal; a prefix OpenMW picks one record of at
    random), else what the computed id is (VIA), else a variable followed to every place its function (or the file's
    top) sets it; else only the expression."""
    m = re.search(r'searchRandom\(\s*"([^"]+)"', expr)
    if m:
        word = m.group(1).casefold()
        return [v for k, v in sorted(known.items()) if k.startswith(word)] or [m.group(1)], '', ''
    m = re.search(r'searchRandom\(\s*([A-Za-z_]\w*)\s*,', expr)
    if m:
        expr = m.group(1)
    lits = re.findall(r'stringRefId\(\s*"([^"]*)"', expr) or \
        [m.group(2) for m in re.finditer(r'(["\'])((?:(?!\1)[^\\\n]){1,64})\1', expr)]
    if lits:
        return [known.get(l.casefold(), l) for l in lits], '', ''
    for pattern, words in VIA:
        if re.search(pattern, expr):
            return [], words, ''
    inner = re.fullmatch(r'\s*(?:ESM::RefId::)?stringRefId\(\s*([A-Za-z_]\w*)\s*\)\s*', expr)
    if inner:
        expr = inner.group(1)
    m = re.fullmatch(r'[\*&\s]*([A-Za-z_]\w*)(?:\s*->\s*mId|\.\w+|\s*\[.*\])?\s*', expr)
    if m and depth < 3:
        name = m.group(1)
        set_re = re.compile(r'(?:^|[^\w.>])' + re.escape(name) + r'\s*(?:=(?!=)|\(|\{|:(?!:)|$)')
        start = function_start(lines, index)[0]
        scopes = [range(index - 1, max(start, index - 200) - 1, -1), range(0, min(len(lines), 200))]
        ids, vias = [], []
        for scope in scopes:
            for i in scope:
                line = lines[i]
                hit = set_re.search(line)
                if not hit or i == index or re.search(r'\b(if|while|return)\b\s*\(?[^=]*\b' + re.escape(name) + r'\b',
                                                     line[:hit.end()]):
                    continue
                rhs = line[hit.end():]
                for extra in lines[i + 1:i + 4]:
                    if ';' in rhs or line[hit.end() - 1] == ':':
                        break
                    rhs += ' ' + extra.strip()
                rhs = rhs.split(';', 1)[0]
                if line[hit.end() - 1] == ':':            # a range for: what it walks
                    rhs = rhs.rsplit(')', 1)[0]
                got, via, _ = resolve_sound(rhs, lines, i, known, depth + 1)
                ids += [g for g in got if g not in ids]
                if via and via not in vias:
                    vias.append(via)
            if ids or vias:
                return ids, '; '.join(vias), ''
    return [], '', re.sub(r'\s+', ' ', expr)[:80]


def read_sites(openmw, known):
    """[site] of every place of OpenMW's game code (apps/openmw, the game's own Lua scripts) that plays, says or stops
    a sound: {where file:line, call, in (the function), ids (the records it names), via (a computed id), topic (a voice
    topic), expr (what it plays, when neither)}."""
    openmw = Path(openmw)
    known = {k: v for k, v in known.items()}
    sites = []
    sources = sorted(p for p in (openmw / 'apps' / 'openmw').rglob('*') if p.suffix in ('.cpp', '.hpp'))
    luas = sorted(p for d in LUA_SITE_DIRS for p in (openmw / d).rglob('*.lua'))
    print(f'=== the call sites: {len(sources)} sources, {len(luas)} Lua scripts ===', flush=True)
    for path in sources + luas:
        rel = path.relative_to(openmw).as_posix()
        if rel.startswith(SITE_SKIP) and rel not in SITE_ALSO:
            continue
        only_in = SITE_ALSO.get(rel)
        lua = path.suffix == '.lua'
        text = path.read_text(encoding='utf-8', errors='replace')
        lines = text.split('\n')
        clean = [l.split('--', 1)[0] if lua else l.split('//', 1)[0] for l in lines]
        offsets, at = [], 0
        for l in clean:
            offsets.append(at)
            at += len(l) + 1
        joined = '\n'.join(clean)
        for index, line in enumerate(clean):
            for m in (LUA_SITE_RE if lua else SITE_RE).finditer(line):
                if not lua and SITE_DECL_RE.match(line):
                    continue
                call = m.group(1)
                args, end = call_args(joined, offsets[index] + m.end() - 1)
                site = {'where': f'{rel}:{index + 1}', 'call': call, 'in': enclosing(clean, index, lua)}
                if only_in and not re.search(only_in, site['in']):
                    continue
                last = joined.count('\n', 0, end) + 1
                if last > index + 1:
                    site['to'] = last                   # the statement's last line
                head = line[:m.start()]
                if call == 'say':
                    if 'getDialogueManager' in head or 'DialogueManager' in head:
                        topic = re.findall(r'stringRefId\(\s*"([^"]*)"', args[-1] if args else '')
                        site['via'] = 'a voice line of the topic'
                        if topic:
                            site['topic'] = topic[0]
                    else:
                        site['via'] = 'a voice file'
                    sites.append(site)
                    continue
                arg = SOUND_ARG.get(call, 0)
                expr = args[arg] if len(args) > arg else (args[-1] if args else '')
                if call == 'stopSound' and not re.search(r'stringRefId|["\']', expr):
                    site['via'] = 'a playing sound it holds'
                    site['expr'] = re.sub(r'\s+', ' ', expr)[:80]
                    sites.append(site)
                    continue
                ids, via, rest = resolve_sound(expr, clean, index, known)
                if ids:
                    site['ids'] = ids
                if via:
                    site['via'] = via
                if rest:
                    site['expr'] = rest
                sites.append(site)
    return sites


def tree_digest(openmw):
    """SHA-256 of the OpenMW files the census reads (their paths and bytes): which tree the call sites are of."""
    import hashlib
    openmw = Path(openmw)
    h = hashlib.sha256()
    files = sorted(p for p in (openmw / 'apps' / 'openmw').rglob('*') if p.suffix in ('.cpp', '.hpp')) + \
        sorted((openmw / 'files').rglob('*.lua'))
    for p in files:
        h.update(p.relative_to(openmw).as_posix().encode() + b'\0' + p.read_bytes() + b'\0')
    return h.hexdigest()


def sound_files(data_files):
    """{path below Sound/ (lower case, forward slashes)} of the game's sound files."""
    from mwad.paths import child_ci
    root = child_ci(Path(data_files), 'Sound', required=False)
    if root is None:
        return set()
    return {p.relative_to(root).as_posix().lower() for p in root.rglob('*') if p.is_file()}


def has_file(name, present):
    stem = name.replace('\\', '/').lower()
    return stem in present or stem.rsplit('.', 1)[0] + '.mp3' in present


def openmw_commit(openmw):
    """The OpenMW tree's commit (git), or '' when the tree is a copy without its history."""
    try:
        out = subprocess.run(['git', '-C', str(openmw), 'rev-parse', '--short=10', 'HEAD'], capture_output=True,
                             text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ''
    return out.stdout.strip() if out.returncode == 0 else ''


def census(data_files, openmw, commit=''):
    sys.path.insert(0, str(ROOT / 'src'))
    sounds, uses = read_masters(data_files)
    uses += read_ini(data_files)
    anim_sounds, anim_gens = read_animation_keys(data_files)
    engine = read_openmw(openmw, set(sounds))
    sites = read_sites(openmw, {k: v['id'] for k, v in sounds.items()})
    present = sound_files(data_files)
    by_id = {k: {} for k in sounds}
    for ident, kind, example in uses:
        if ident in by_id:
            entry = by_id[ident].setdefault((kind, ''), {'kind': kind, 'count': 0, 'examples': set()})
            entry['count'] += 1
            entry['examples'].add(example)
    for ident, files in anim_sounds.items():
        for f in files:
            if ident in by_id:
                by_id[ident][('ANIM.sound', f)] = {'kind': 'ANIM.sound', 'where': f, 'count': 1, 'examples': set()}
    for ident, place in engine:
        if ident in by_id:
            by_id[ident][('OPENMW', place)] = {'kind': 'OPENMW', 'where': place, 'count': 1, 'examples': set()}
    records = []
    for key in sorted(sounds, key=lambda k: (k, sounds[k]['id'])):
        rec = dict(sounds[key])
        rec['has_file'] = has_file(rec['file'], present)
        users = []
        for (kind, where), u in sorted(by_id[key].items()):
            item = {'kind': kind, 'count': u['count']}
            if where:
                item['where'] = where
            if u['examples']:
                item['examples'] = sorted(u['examples'], key=str.casefold)[:EXAMPLES]
            users.append(item)
        rec['users'] = users
        records.append(rec)
    unknown = sorted({i for i, kind, _e in uses if i not in by_id and not kind.startswith('INI.')} |
                     {i for i in anim_sounds if i not in by_id})
    return {'format': CENSUS_FORMAT, 'masters': list(MASTERS),
            'openmw': {'commit': commit or openmw_commit(openmw), 'tree': tree_digest(openmw)[:16]},
            'records': records, 'sites': sites,
            'soundgen_keys': {k: len(v) for k, v in sorted(anim_gens.items())},
            'unknown_ids': unknown}


# ---------------------------------------------------------------- the routes and the rows

def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def register_states(path=BUGS):
    return {b['id']: b.get('state', '') for b in load_json(path)}


def matches(matcher, rec, user):
    if matcher.get('kind') != user['kind']:
        return False
    if 'id' in matcher and matcher['id'].casefold() != rec['id'].casefold():
        return False
    if 'where' in matcher and not re.search(matcher['where'], user.get('where', ''), re.I):
        return False
    return True


def route_of(routes, rec, user):
    for route in routes:
        if any(matches(m, rec, user) for m in route['match']):
            return route
    return None


def anchor_line(anchor, root=ROOT):
    """(file, line) of an anchor [file, text], or None when the text is not in the file."""
    path = root / anchor[0]
    if not path.is_file():
        return None
    text = path.read_text(encoding='utf-8', errors='replace')
    at = text.find(anchor[1])
    if at < 0:
        return None
    return anchor[0], text.count('\n', 0, at) + 1


def row_state(states):
    game = [s for s in states if s in IN_GAME]
    if not states:
        return 'unused'
    if not game:
        return 'outside'
    playing = [s for s in game if s in ('plays', 'partial')]
    if len(playing) == len(game):
        return 'plays'
    return 'partly' if playing else 'missing'


def build(census_data, routes_data):
    """The rows: per record its uses with their route keys and its state; and per route the uses it covers."""
    routes = routes_data['routes']
    per_route = {r['key']: 0 for r in routes}
    rows, unmapped = [], []
    for rec in census_data['records']:
        uses, states = [], []
        for user in rec['users']:
            route = route_of(routes, rec, user)
            if route is None:
                unmapped.append((rec['id'], user))
                uses.append(dict(user, route=None))
                continue
            per_route[route['key']] += 1
            uses.append(dict(user, route=route['key']))
            if route['state'] != 'not-a-sound':
                states.append(route['state'])
        rows.append({'id': rec['id'], 'file': rec['file'], 'has_file': rec.get('has_file', True), 'uses': uses,
                     'state': row_state(states)})
    counts = {s: sum(r['state'] == s for r in rows) for s in ROW_STATES}
    return rows, per_route, unmapped, counts


# ---------------------------------------------------------------- the events: one row per call site and per use
#
# The rows of the sweep. Every call site of OpenMW's game code (the census's sites) is a row of its own, its state
# given by the table's first event entry that matches it (config/sound-parity.json "events"); every use of a record
# outside OpenMW's code (a record field, a script, a dialogue result, a Morrowind.ini value, an animation key) is a row
# per record and kind of use, its state its route's; a record that nothing uses is a row 'unused'. A call site that
# only passes on what its caller names (the window manager's own playSound, an action's sound, the Lua bindings) is a
# relay: listed, never counted, since its callers are the rows.

EVENT_STATE = {'plays': 'plays', 'partial': 'partly', 'missing': 'missing', 'not-implemented': 'missing',
               'outside': 'outside', 'not-a-sound': 'relay'}
EVENT_STATES = ROW_STATES                      # plays, partly, missing, outside, unused (relays are listed apart)
KIND_HEAD = {'SNDG': 'creature sound generators', 'MGEF': 'magic effects', 'SCPT': 'scripts',
             'INFO': 'dialogue results', 'INI': 'Morrowind.ini', 'LIGH': 'lights', 'DOOR': 'doors',
             'REGN': 'regions', 'ANIM': 'animation keys'}
SITE_KINDS = ('OpenMW code', 'OpenMW Lua')
EVENT_KINDS = SITE_KINDS + tuple(KIND_HEAD.values()) + ('records nothing uses',)


def site_file(site):
    return site['where'].rsplit(':', 1)[0]


def site_what(site):
    """What a call site plays, in words: the records it names, else the computed id, else its expression."""
    if site.get('ids'):
        return ', '.join(site['ids'])
    words = site.get('via', '')
    if site.get('topic'):
        words += f" '{site['topic']}'"
    return words or site.get('expr', '')


def site_matches(matcher, site):
    if 'file' in matcher and not re.search(matcher['file'], site_file(site)):
        return False
    if 'in' in matcher and not re.search(matcher['in'], site.get('in', '')):
        return False
    if 'what' in matcher and not re.search(matcher['what'], site_what(site), re.I):
        return False
    if 'call' in matcher and not re.fullmatch(matcher['call'], site['call']):
        return False
    if 'line' in matcher and site['where'].rsplit(':', 1)[1] != str(matcher['line']):
        return False
    return True


def event_of(events, site):
    for e in events:
        if any(site_matches(m, site) for m in e['sites']):
            return e
    return None


def anchors_text(anchors, root=ROOT):
    """file:line of each anchor that is in the code, or 'none'."""
    out = []
    for a in anchors:
        at = anchor_line(a, root) if isinstance(a, list) and len(a) == 2 else None
        if at:
            out.append(f'{at[0]}:{at[1]}')
    return ', '.join(out) or 'none'


def build_events(census_data, routes_data, root=ROOT):
    """(rows, per_event, unmatched, counts, kinds): one row per call site and per record use (see above); per event
    entry the sites it covers; the sites no entry covers; the rows per state; the rows per kind and state."""
    events = routes_data.get('events', [])
    routes = routes_data['routes']
    per_event = {e['key']: 0 for e in events}
    rows, unmatched = [], []
    for site in census_data.get('sites', []):
        kind = SITE_KINDS[1] if site_file(site).endswith('.lua') else SITE_KINDS[0]
        e = event_of(events, site)
        if e is None:
            unmatched.append(site)
            continue
        per_event[e['key']] += 1
        rows.append({'kind': kind, 'where': site['where'], 'in': site.get('in', ''), 'plays': site_what(site),
                     'event': e['key'], 'state': EVENT_STATE[e['state']],
                     'ours': anchors_text(e.get('plays_at', []), root),
                     'register': e.get('register', []) or ([f"to be filed ({e['to_file']})"] if e.get('to_file')
                                                           else [])})
    for rec in census_data['records']:
        if not rec['users']:
            rows.append({'kind': EVENT_KINDS[-1], 'where': '', 'in': '', 'plays': rec['id'], 'event': '',
                         'state': 'unused', 'ours': 'none', 'register': []})
            continue
        for user in rec['users']:
            if user['kind'] == 'OPENMW':
                continue                         # OpenMW's code: its call sites are the rows
            route = route_of(routes, rec, user)
            if route is None:
                continue                         # the record check names it
            rows.append({'kind': KIND_HEAD.get(user['kind'].split('.')[0], user['kind']),
                         'where': use_text(user), 'in': ', '.join(user.get('examples', [])), 'plays': rec['id'],
                         'event': route['key'], 'state': EVENT_STATE[route['state']],
                         'ours': anchors_text(route.get('plays_at', []), root), 'register': route.get('register', []),
                         'count': user.get('count', 1)})
    counts = {s: sum(r['state'] == s for r in rows) for s in EVENT_STATES + ('relay',)}
    kinds = {}
    for r in rows:
        kinds.setdefault(r['kind'], {s: 0 for s in EVENT_STATES + ('relay',)})[r['state']] += 1
    kinds = {k: {s: n for s, n in kinds[k].items() if n} for k in EVENT_KINDS if k in kinds}
    return rows, per_event, unmatched, counts, kinds


def figures(census_data, routes_data, root=ROOT):
    """The run's figures: the records per state, the routes per state, the event rows per state and per kind."""
    _, _, _, rec_counts = build(census_data, routes_data)
    _, _, _, ev_counts, kinds = build_events(census_data, routes_data, root)
    return {'records': rec_counts,
            'routes': {s: sum(r['state'] == s for r in routes_data['routes']) for s in STATES},
            'events': ev_counts, 'kinds': kinds}


def tracker_figures(fig):
    """The SFX parity row's measures: the event rows in the game (plays, partly, missing) and those that play."""
    ev = fig['events']
    in_game = ev['plays'] + ev['partly'] + ev['missing']
    return {'events': in_game + ev['outside'] + ev['unused'], 'in_game': in_game, 'plays': ev['plays'],
            'partly': ev['partly'], 'missing': ev['missing'], 'outside': ev['outside'], 'unused': ev['unused'],
            'relays': ev['relay']}


# ---------------------------------------------------------------- the history: one run per line

HISTORY = ROOT / 'config' / 'sound-parity-history.json'
HISTORY_SCHEMA = 'amiwind-sound-parity-history-1'
TRACKER_FIGURES = ROOT / 'docs' / 'sound-parity-figures.json'   # the SFX parity row's figures (see cmd_tracker)
TRACKER_SCHEMA = 'amiwind-sound-parity-1'


def read_history(path=HISTORY):
    """The runs, oldest first ([] while the file is missing or empty)."""
    path = Path(path)
    text = path.read_text(encoding='utf-8') if path.is_file() else ''
    if not text.strip():
        return []
    data = json.loads(text)
    if not isinstance(data, dict) or data.get('schema') != HISTORY_SCHEMA or not isinstance(data.get('runs'), list):
        raise ValueError(f'{path.name}: not a sound parity history ({HISTORY_SCHEMA})')
    return data['runs']


def working_version(root=ROOT):
    v = (root / 'VERSION').read_text(encoding='utf-8').strip() if (root / 'VERSION').is_file() else ''
    return ('v' + v) if v and not v.startswith('v') else v


def head_commit(root=ROOT):
    try:
        out = subprocess.run(['git', '-C', str(root), 'rev-parse', '--short=10', 'HEAD'], capture_output=True,
                             text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ''
    return out.stdout.strip() if out.returncode == 0 else ''


def history_line(fig, what, census_data, at=None, version=None, commit=None, root=ROOT):
    """One line of the history: when (UTC), the version and the commit it ran on, the OpenMW tree, what ran (a census
    or the table after a change), and the figures."""
    import datetime
    at = at or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    return {'at': at, 'version': working_version(root) if version is None else version,
            'commit': head_commit(root) if commit is None else commit,
            'openmw': (census_data.get('openmw') or {}).get('commit', ''), 'what': what,
            'records': fig['records'], 'routes': fig['routes'], 'events': fig['events'], 'kinds': fig['kinds']}


def same_figures(line, fig):
    return all(line.get(k) == fig[k] for k in ('records', 'routes', 'events', 'kinds'))


def write_history(runs, path=HISTORY):
    """The history file: its schema and its runs, one run per line, so a new run adds one line to its diff."""
    body = ',\n'.join('  ' + json.dumps(r, ensure_ascii=False, separators=(', ', ': ')) for r in runs)
    Path(path).write_text('{\n "schema": "%s",\n "runs": [%s]\n}\n'
                          % (HISTORY_SCHEMA, '\n' + body + '\n ' if runs else ''), encoding='utf-8', newline='\n')


def append_history(line, path=HISTORY):
    write_history(read_history(path) + [line], path)


def check_routes(routes_data, bugs=None, root=ROOT):
    """Problems of the routes file alone: its schema, its anchors, its register entries."""
    bugs = register_states() if bugs is None else bugs
    problems, keys = [], set()
    if routes_data.get('format') != ROUTES_FORMAT:
        return [f'{ROUTES.name}: not an {ROUTES_FORMAT} file']
    entries = [('route', r, 'match') for r in routes_data.get('routes', [])] + \
        [('event', e, 'sites') for e in routes_data.get('events', [])]
    for what, r, field in entries:
        key = r.get('key', '')
        if not key or (what, key) in keys:
            problems.append(f'{what} {key!r}: a key, once')
        keys.add((what, key))
        if r.get('state') not in STATES:
            problems.append(f'{key}: state {r.get("state")!r} is not one of {", ".join(STATES)}')
            continue
        if not r.get('event') or not r.get(field):
            problems.append(f'{key}: an event and its matchers')
        for m in r.get(field, []):
            if field == 'match' and not m.get('kind'):
                problems.append(f'{key}: a matcher without its kind: {m}')
            if field == 'sites' and not ({'file', 'in', 'what'} & set(m)):
                problems.append(f'{key}: a site matcher names its file, its function or what it plays: {m}')
        anchors = r.get('plays_at', [])
        if r['state'] in NEEDS_ANCHOR and not anchors:
            problems.append(f'{key}: {r["state"]} names the code that asks for the sound (plays_at)')
        for a in anchors:
            if not (isinstance(a, list) and len(a) == 2) or anchor_line(a, root) is None:
                problems.append(f'{key}: the anchor {a} is not in the code (the sound is no longer asked for there, '
                                f'or the code moved: name where it plays now)')
        for a in r.get('expect', []):
            if isinstance(a, list) and len(a) == 2 and anchor_line(a, root) is not None:
                problems.append(f'{key}: {r["state"]}, and its expected anchor {a} is in the code now: the table is '
                                f'stale (move it to plays_at and the state to plays)')
        regs = r.get('register', [])
        waiting = r.get('to_file')
        if waiting is not None and (what != 'event' or r['state'] not in NEEDS_REGISTER or regs or
                                    not isinstance(waiting, str) or not waiting):
            problems.append(f'{key}: to_file names the row of a fault handed on for its register entry: only on an '
                            f'event that does not play and names no entry yet')
        if r['state'] in NEEDS_REGISTER and not regs and not waiting:
            problems.append(f'{key}: {r["state"]} names the open register entry that holds it')
        for reg in regs:
            state = bugs.get(reg)
            if state is None:
                problems.append(f'{key}: {reg} is not in the register')
            elif r['state'] in NEEDS_REGISTER and state != 'open':
                problems.append(f'{key}: its register entry {reg} is {state}: the sound plays now (state plays, '
                                f'with its anchor) or an open entry holds what is missing')
        if r['state'] in ('outside', 'not-a-sound') and not r.get('note'):
            problems.append(f'{key}: {r["state"]} says why in its note')
    return problems


def check(census_data=None, routes_data=None, page=PAGE, bugs=None, root=ROOT, history=HISTORY):
    census_data = load_json(CENSUS) if census_data is None else census_data
    routes_data = load_json(ROUTES) if routes_data is None else routes_data
    if census_data.get('format') != CENSUS_FORMAT or not census_data.get('records'):
        return [f'{CENSUS.name}: not an {CENSUS_FORMAT} file with its records']
    problems = check_routes(routes_data, bugs, root)
    if problems and any('a key, once' in p or 'is not one of' in p for p in problems):
        return problems
    rows, per_route, unmapped, _ = build(census_data, routes_data)
    for ident, user in unmapped:
        problems.append(f'{ident}: its use {user["kind"]} {user.get("where", "")} matches no route of {ROUTES.name}')
    for key, n in per_route.items():
        if not n:
            problems.append(f'route {key}: matches no use of the census (a stale route)')
    if not census_data.get('sites'):
        problems.append(f'{CENSUS.name}: no call sites of OpenMW (run the census with this tool)')
    _, per_event, unmatched, _, _ = build_events(census_data, routes_data, root)
    for site in unmatched:
        problems.append(f"the call site {site['where']} ({site.get('in', '')}: {site_what(site)}) matches no event "
                        f'of {ROUTES.name}')
    for key, n in per_event.items():
        if not n:
            problems.append(f'event {key}: matches no call site of the census (a stale event)')
    fig = figures(census_data, routes_data, root)
    runs = read_history(history) if history is not None else None
    if runs is not None:
        if not runs:
            problems.append(f'{HISTORY.name}: no run yet (tools/sound_parity.py census, or render after a change)')
        elif not same_figures(runs[-1], fig):
            problems.append(f'{HISTORY.name}: its last run ({runs[-1]["at"]}) has other figures than the table: run '
                            f'tools/sound_parity.py render (it appends the run)')
    if page is not None:
        text = page.read_text(encoding='utf-8') if page.is_file() else ''
        for name, (start, end) in BLOCK.items():
            if normalized(render_block(name, census_data, routes_data, root, runs)) not in normalized(text):
                problems.append(f'{page.name}: the {name} block is stale: run tools/sound_parity.py render')
    return problems


# ---------------------------------------------------------------- the page

KIND_TEXT = {
    'LIGH.SNAM': "a light's sound", 'DOOR.SNAM': "a door's opening sound", 'DOOR.ANAM': "a door's closing sound",
    'REGN.SNAM': "a region's ambient sound", 'OPENMW': 'OpenMW', 'ANIM.sound': 'an animation key',
}


def kind_text(kind):
    if kind in KIND_TEXT:
        return KIND_TEXT[kind]
    head, _, rest = kind.partition('.')
    if head == 'SNDG':
        return f'creature sound generator {rest}'
    if head == 'MGEF':
        return f'magic effect {rest}'
    if head == 'SCPT':
        return f'script {rest}'
    if head == 'INFO':
        return f'dialogue result {rest}'
    if head == 'INI':
        return f'Morrowind.ini {rest}'
    return kind


def cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def anchor_text(a, root=ROOT):
    at = anchor_line(a, root)
    name = a[0].split('/')[-1]
    return f'{name}:{at[1]}' if at else f'{name} (not found)'


PLACES_SHOWN = 4


def short_place(where):
    """an OpenMW place without the tree's top folders: mwmechanics/character.cpp:2287, scripts/omw/ui.lua:146"""
    for head in ('apps/openmw/', 'files/data-mw/', 'files/data/'):
        if where.startswith(head):
            return where[len(head):]
    return where


def render_routes(census_data, routes_data, root=ROOT):
    rows, per_route, _, _ = build(census_data, routes_data)
    by_state = {s: sum(r['state'] == s for r in routes_data['routes']) for s in STATES}
    places = {r['key']: [] for r in routes_data['routes']}
    for row in rows:
        for u in row['uses']:
            if u['route'] and u.get('where') and short_place(u['where']) not in places[u['route']]:
                places[u['route']].append(short_place(u['where']))
    lines = [BLOCK['routes'][0], '',
             f"**{len(routes_data['routes'])} routes.** " + ', '.join(f'{s}: {n}' for s, n in by_state.items() if n) +
             '.', '',
             '| Route | The event | In the original | Where AmiWind plays it | State | Register |',
             '|---|---|---|---|---|---|']
    for r in routes_data['routes']:
        orig = []
        for m in r['match']:
            words = kind_text(m['kind'])
            if m.get('id'):
                words += f" '{m['id']}'"
            if words not in orig:
                orig.append(words)
        shown = places[r['key']]
        if shown:
            orig[-1] += ' (' + ', '.join(shown[:PLACES_SHOWN]) + \
                (f' and {len(shown) - PLACES_SHOWN} more' if len(shown) > PLACES_SHOWN else '') + ')'
        where = '; '.join(f'{anchor_text(a, root)} `{a[1]}`' for a in r.get('plays_at', [])) or 'MISSING'
        if r['state'] in ('outside', 'not-a-sound'):
            where = r.get('note', '')
        state = r['state'] + (f": {r['note']}" if r.get('note') and r['state'] not in ('outside', 'not-a-sound')
                              else '')
        lines.append(f"| `{r['key']}` | {cell(r['event'])} | {cell('; '.join(orig))} | {cell(where)} | "
                     f"{cell(state)} ({per_route[r['key']]} uses) | {', '.join(r.get('register', [])) or '-'} |")
    lines += ['', BLOCK['routes'][1]]
    return '\n'.join(lines)


def use_text(u):
    words = kind_text(u['kind'])
    if u.get('where'):
        words += ' ' + u['where']
    elif u.get('count', 1) > 1:
        words += f" x{u['count']}"
    return words


def render_records(census_data, routes_data, root=ROOT):
    rows, _, _, counts = build(census_data, routes_data)
    routes = {r['key']: r for r in routes_data['routes']}
    used = [r for r in rows if r['state'] != 'unused']
    lines = [BLOCK['records'][0], '',
             f"**{len(rows)} sound records, {len(used)} used.** Every use mapped to a route. Played: "
             f"{counts['plays']} (every use), partly: {counts['partly']}, missing: {counts['missing']}, only outside "
             f"the game: {counts['outside']}, unused: {counts['unused']}. The animation files' sound generator keys "
             f"(soundgen, which name no record): " +
             ', '.join(f'{k} {n}' for k, n in census_data.get('soundgen_keys', {}).items()) + '.', '',
             '| Sound | File | Used by (the original) | Route and state in AmiWind | Row |',
             '|---|---|---|---|---|']
    for r in rows:
        if r['state'] == 'unused':
            continue
        used_by = '; '.join(use_text(u) for u in r['uses'][:6]) + \
            (f'; {len(r["uses"]) - 6} more' if len(r['uses']) > 6 else '')
        route_keys = []
        for u in r['uses']:
            k = u['route']
            text = f"`{k}` {routes[k]['state']}" if k else 'NO ROUTE'
            if text not in route_keys:
                route_keys.append(text)
        lines.append(f"| {cell(r['id'])} | {cell(r['file'])}{'' if r['has_file'] else ' (no file)'} | "
                     f"{cell(used_by)} | {cell('; '.join(route_keys))} | {r['state']} |")
    unused = [r['id'] for r in rows if r['state'] == 'unused']
    lines += ['', f"Unused ({len(unused)}): " + (', '.join(cell(u) for u in unused) or 'none') + '.', '',
              BLOCK['records'][1]]
    return '\n'.join(lines)


def state_counts(counts, states=EVENT_STATES):
    return ', '.join(f'{s} {counts.get(s, 0)}' for s in states)


def render_events(census_data, routes_data, root=ROOT):
    rows, per_event, _, counts, kinds = build_events(census_data, routes_data, root)
    events = {e['key']: e for e in routes_data.get('events', [])}
    t = tracker_figures({'events': counts})
    share = f" ({100 * t['plays'] // t['in_game']} %)" if t['in_game'] else ''
    om = census_data.get('openmw') or {}
    lines = [BLOCK['events'][0], '',
             f"**{t['events']} event rows**: one per call site of OpenMW's game code that plays, says or stops a "
             f"sound ({sum(r['kind'] in SITE_KINDS and r['state'] != 'relay' for r in rows)}, OpenMW "
             f"{om.get('commit') or 'tree ' + om.get('tree', '?')}), one per record and kind of use outside that code "
             f"(a record field, a script, a dialogue result, a Morrowind.ini value, an animation key), and one per "
             f"record nothing uses. {state_counts(counts)}. In the game: {t['in_game']} rows, {t['plays']} play"
             f"{share}. Relays, listed and not counted (they pass on what their caller names, and the callers are "
             f"the rows): {counts['relay']}.", '',
             '| Kind | ' + ' | '.join(EVENT_STATES) + ' | relay |', '|---|' + '---|' * (len(EVENT_STATES) + 1)]
    for k, c in kinds.items():
        lines.append(f'| {k} | ' + ' | '.join(str(c.get(s, 0)) for s in EVENT_STATES + ('relay',)) + ' |')
    lines += ['', "**The events of OpenMW's call sites**, first match first (the call sites each one covers, its "
                  'state, where AmiWind plays it):', '',
              '| Event | What happens | Sites | State | Where AmiWind plays it | Register |', '|---|---|---|---|---|---|']
    for e in routes_data.get('events', []):
        state = EVENT_STATE[e['state']]
        where = short_anchors(anchors_text(e.get('plays_at', []), root)) if e['state'] in NEEDS_ANCHOR else 'none'
        if e.get('note'):
            where = e['note'] if e['state'] in ('outside', 'not-a-sound') else f"{where}: {e['note']}"
        regs = ', '.join(e.get('register', [])) or (f"to be filed ({e['to_file']})" if e.get('to_file') else '-')
        lines.append(f"| `{e['key']}` | {cell(e['event'])} | {per_event[e['key']]} | {state} | {cell(where)} | "
                     f"{regs} |")
    lines += ['', "**Every call site of OpenMW's game code** (its file and line in that tree, the function, what it "
                  'plays), its event, its state and where AmiWind plays it (none: not played; a relay and a site '
                  'outside the game name nothing):', '',
              '| OpenMW place | In | Plays | Event | State | Where AmiWind plays it |', '|---|---|---|---|---|---|']
    order = {k: i for i, k in enumerate(events)}
    sites = sorted((r for r in rows if r['kind'] in SITE_KINDS), key=lambda r: (order[r['event']], r['where']))
    for r in sites:
        ours = '-' if r['state'] in ('outside', 'relay') else short_anchors(r['ours'])
        lines.append(f"| {short_place(r['where'])} | {cell(r['in'])} | {cell(r['plays'])} | `{r['event']}` | "
                     f"{r['state']} | {cell(ours)} |")
    rest = [r for r in rows if r['kind'] not in SITE_KINDS and r['state'] in ('partly', 'missing')]
    lines += ['', f'**The record uses that do not play everywhere** ({len(rest)}; the rows that play are counted '
                  'above and listed with their records below, their routes naming the code):', '',
              '| Sound | Used as | By (examples) | Route | State | Where AmiWind plays it | Register |',
              '|---|---|---|---|---|---|---|']
    for r in rest:
        lines.append(f"| {cell(r['plays'])} | {cell(r['where'])} | {cell(r['in']) or '-'} | `{r['event']}` | "
                     f"{r['state']} | {cell(short_anchors(r['ours']))} | {', '.join(r['register']) or '-'} |")
    lines += ['', BLOCK['events'][1]]
    return '\n'.join(lines)


def short_anchors(text):
    """'engine/aga/src/aw_x.c:12, tools/y.py:3' as 'aw_x.c:12, y.py:3' (the page's form of a place in the code)."""
    return ', '.join(p.rsplit('/', 1)[-1] for p in text.split(', ')) if text else 'none'


def run_words(line):
    om = f", OpenMW {line['openmw']}" if line.get('openmw') else ''
    return f"{line['at']}, {line['version'] or 'no version'} at commit {line['commit'] or 'unknown'}{om}, " \
           f"{'a census' if line['what'] == 'census' else 'the table changed'}"


def change_words(new, old, part):
    a, b = new.get(part) or {}, old.get(part) or {}
    if not b:
        return f'{part}: not counted before'
    moved = [f"{s} {a.get(s, 0) - b.get(s, 0):+d}" for s in a if a.get(s, 0) != b.get(s, 0)]
    return f"{part}: {', '.join(moved) if moved else 'no change'}"


def render_history(runs):
    lines = [BLOCK['history'][0], '']
    if not runs:
        lines += ['No run is recorded yet.', '', BLOCK['history'][1]]
        return '\n'.join(lines)
    last = runs[-1]
    ev = last.get('events')
    lines.append(f"**The last run:** {run_words(last)}. Event rows: " +
                 (state_counts(ev) + f", relays {ev.get('relay', 0)}" if ev else 'not counted') +
                 f". Records: {state_counts(last['records'], ROW_STATES)}.")
    if len(runs) > 1:
        before = runs[-2]
        bev = before.get('events')
        lines += ['', f"**The run before:** {run_words(before)}. Event rows: " +
                  (state_counts(bev) + f", relays {bev.get('relay', 0)}" if bev else 'not counted then') +
                  f". Records: {state_counts(before['records'], ROW_STATES)}.", '',
                  '**What changed:** ' + '; '.join(change_words(last, before, p) for p in ('events', 'records',
                                                                                            'routes')) + '.']
    else:
        lines += ['', '**The run before:** none; this is the first run.']
    lines += ['', '| Run | Version | Commit | What | Events (plays / partly / missing / outside / unused) | '
                  'Records (plays / partly / missing / outside / unused) |', '|---|---|---|---|---|---|']
    for line in runs[-HISTORY_SHOWN:][::-1]:
        ev = line.get('events')
        lines.append(f"| {line['at']} | {line['version']} | {line['commit']} | {line['what']} | " +
                     (' / '.join(str(ev.get(s, 0)) for s in EVENT_STATES) if ev else 'not counted') + ' | ' +
                     ' / '.join(str(line['records'].get(s, 0)) for s in ROW_STATES) + ' |')
    if len(runs) > HISTORY_SHOWN:
        lines.append(f'\n{len(runs) - HISTORY_SHOWN} earlier runs are in config/{HISTORY.name}.')
    lines += ['', BLOCK['history'][1]]
    return '\n'.join(lines)


HISTORY_SHOWN = 12


def render_block(name, census_data, routes_data, root=ROOT, runs=None):
    if name == 'history':
        return render_history(runs or [])
    if name == 'events':
        return render_events(census_data, routes_data, root)
    return (render_routes if name == 'routes' else render_records)(census_data, routes_data, root)


def normalized(text):
    return LINE_RE.sub(r'\1', text)


def write_page(census_data, routes_data, page=PAGE, runs=None, root=ROOT):
    text = page.read_text(encoding='utf-8')
    new = text
    for name, (start, end) in BLOCK.items():
        if start not in new or end not in new:
            raise RuntimeError(f'{page.name} has no {name} block ({start} ... {end})')
        head, rest = new.split(start, 1)
        _, tail = rest.split(end, 1)
        new = head + render_block(name, census_data, routes_data, root, runs) + tail
    if new != text:
        page.write_text(new, encoding='utf-8', newline='\n')
        return True
    return False


# ---------------------------------------------------------------- the commands

def print_figures(fig):
    print('sound_parity: records: ' + state_counts(fig['records'], ROW_STATES))
    print('sound_parity: event rows: ' + state_counts(fig['events']) + f", relays {fig['events']['relay']}")
    for k, c in fig['kinds'].items():
        print(f'sound_parity:   {k}: ' + ', '.join(f'{s} {n}' for s, n in c.items()))


def cmd_census(args):
    data = census(args.data_files, args.openmw, args.openmw_commit)
    CENSUS.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    used = sum(bool(r['users']) for r in data['records'])
    print(f"sound_parity: {CENSUS.relative_to(ROOT).as_posix()} written: {len(data['records'])} records, {used} used, "
          f"{len(data['sites'])} call sites, {len(data['unknown_ids'])} ids named that are no record")
    routes_data = load_json(ROUTES)
    _, _, unmatched, _, _ = build_events(data, routes_data)
    if unmatched:
        print(f'sound_parity: {len(unmatched)} call sites match no event of the table yet (check names them); '
              f'no run recorded')
        return 0
    fig = figures(data, routes_data, ROOT)
    append_history(history_line(fig, 'census', data, root=ROOT), HISTORY)
    print(f'sound_parity: the run appended to config/{HISTORY.name}')
    print_figures(fig)
    return 0


def cmd_render(args):
    """The page's blocks; when the table's figures moved since the last run, the run is appended first."""
    census_data, routes_data = load_json(CENSUS), load_json(ROUTES)
    runs = read_history(HISTORY)
    fig = figures(census_data, routes_data, ROOT)
    if not runs or not same_figures(runs[-1], fig):
        append_history(history_line(fig, 'table', census_data, root=ROOT), HISTORY)
        runs = read_history(HISTORY)
        print(f'sound_parity: the figures moved: the run appended to config/{HISTORY.name}')
    changed = write_page(census_data, routes_data, page=PAGE, runs=runs, root=ROOT)
    print('sound_parity: page ' + ('changed' if changed else 'unchanged'))
    return 0


def cmd_check(args):
    problems = check(bugs=register_states(Path(args.bugs)) if args.bugs else None)
    for p in problems:
        print('sound_parity: ' + p)
    if problems:
        return 1
    print('sound_parity: ok')
    for e in load_json(ROUTES).get('events', []):
        if e.get('to_file'):
            print(f"sound_parity: event {e['key']} ({e['state']}) waits for its register entry (to_file "
                  f"{e['to_file']})")
    print_figures(figures(load_json(CENSUS), load_json(ROUTES)))
    return 0


def cmd_events(args):
    """Every event row, tab separated: kind, place, function or users, what it plays, event, state, ours, register."""
    rows, _, unmatched, _, _ = build_events(load_json(CENSUS), load_json(ROUTES))
    for r in rows:
        if (args.state and r['state'] != args.state) or (args.kind and not re.search(args.kind, r['kind'], re.I)):
            continue
        print('\t'.join([r['kind'], r['where'], r['in'], r['plays'], r['event'], r['state'], r['ours'],
                         ','.join(r['register'])]))
    for s in unmatched:
        print('\t'.join(['NO EVENT', s['where'], s.get('in', ''), site_what(s), '', '', '', '']))
    return 0


def tracker_text(t):
    """The figures file the SFX parity row of docs/complete-game.json is drawn from (tools/complete_game.py)."""
    return {'schema': TRACKER_SCHEMA, 'measured': t}


def cmd_tracker(args):
    """Write the SFX parity row's figures (docs/sound-parity-figures.json) from the table: the event rows in the game
    and those that play. tools/complete_game.py measure draws the row "sound-parity" from that file when it is in the
    tree (never written by hand)."""
    t = tracker_figures(figures(load_json(CENSUS), load_json(ROUTES), ROOT))
    out = Path(args.out) if args.out else TRACKER_FIGURES
    out.write_text(json.dumps(tracker_text(t), indent=1) + '\n', encoding='utf-8', newline='\n')
    print(f'sound_parity: {out} written: ' + ', '.join(f'{k} {v}' for k, v in t.items()))
    return 0


def cmd_show(args):
    census_data, routes_data = load_json(CENSUS), load_json(ROUTES)
    rows, _, _, _ = build(census_data, routes_data)
    for r in rows:
        if r['id'].casefold() == args.id.casefold():
            print(json.dumps(r, indent=1, ensure_ascii=False))
            return 0
    print(f'sound_parity: no sound record {args.id!r}')
    return 1


def cmd_unmapped(args):
    """The uses no route matches yet, grouped by kind (for writing the routes)."""
    rows, _, unmapped, _ = build(load_json(CENSUS), load_json(ROUTES))
    for ident, user in unmapped:
        print(f"{user['kind']}\t{ident}\t{user.get('where', '')}\t{user.get('count', 1)}\t"
              f"{', '.join(user.get('examples', []))}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    c = sub.add_parser('census')
    c.add_argument('--data-files', required=True)
    c.add_argument('--openmw', required=True)
    c.add_argument('--openmw-commit', default='', help="the OpenMW tree's commit when it is a copy without git")
    sub.add_parser('render')
    k = sub.add_parser('check')
    k.add_argument('--bugs', help='another register file (bugs.json) to read the entries from')
    sub.add_parser('unmapped')
    s = sub.add_parser('show')
    s.add_argument('id')
    e = sub.add_parser('events')
    e.add_argument('--state', choices=EVENT_STATES + ('relay',))
    e.add_argument('--kind', help='a pattern on the kind (OpenMW code, scripts, doors, ...)')
    t = sub.add_parser('tracker')
    t.add_argument('--out', help='another file than docs/sound-parity-figures.json')
    args = parser.parse_args(argv)
    return {'census': cmd_census, 'render': cmd_render, 'check': cmd_check, 'show': cmd_show,
            'unmapped': cmd_unmapped, 'events': cmd_events, 'tracker': cmd_tracker}[args.command](args)


if __name__ == '__main__':
    sys.exit(main())
