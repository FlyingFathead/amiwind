#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every escort and follow package the three masters give an actor, read from the records (config/escort-table.json).

ESCORT-FOLLOW-QUESTS-IN-PLAY-74. A row is one AiEscort, AiEscortCell, AiFollow or AiFollowCell package: a call in a
script (SCPT) or in a dialogue answer's result (INFO BNAM), or a package in an actor's own record (NPC_ / CREA AI_E,
AI_F with its CNDT). The masters are read as the game loads them, merged by src/mwad/masters.py (Morrowind.esm, then
Tribunal.esm, then Bloodmoon.esm: a later record of the same id replaces the earlier one, a deleted one removes it, a
moved reference joins its new cell). For each row the table holds, all read from the records, never guessed, and only
ids, names and numbers (no script or dialogue text):

  - the package: its kind, the target it follows or escorts (the player, or an actor by its id), the cell an
    AiFollowCell or AiEscortCell names, its duration in game hours and its point (the original's units);
  - the actors it is given to: the reference before the call (`"x"->AiFollow`), else the speaker of the answer (its
    actor filter), else the records that carry the script; each with its game name, its own script and where the
    masters place it (cell, position, reference key as the engine keys it: tools/mwscript/gamedata.py addon_key);
  - the quest: the journals the answer's conditions read and its result sets (or the script's own), then those the
    actor's script reads and sets, each with its quest name and the stages named; the quest line (main, tribunal,
    bloodmoon, guilds, side) of the first of them;
  - the end: the package's own end (its point reached, in its cell for the cell kinds; its hours run out; none), what
    the actor's script reads for it (GetAIPackageDone, GetCurrentAIPackage, GetDistance, GetPCCell, OnDeath) and the
    journal stages it sets, and the speaker's other answers that give it another package (AiWander, AiTravel);
  - whether the actor must come through a door: its destination lies in another cell than the one the masters place
    it in (`yes`), the same one (`no`), or the follow names no destination, so the quest's route decides (`route`).

The engine path of each kind (engine/aga/src/aw_mwhost.c, aw_ambient.c) is named once per kind in the table's `kinds`
block and on the public page (docs/FOLLOWERS.md, its section between the escort table markers).

    python3 tools/escort_table.py --data-files DIR [--write] [--check] [--summary]

--write keeps the table in config/escort-table.json (read by tests/test_escort_table.py without the masters) and
writes its section of docs/FOLLOWERS.md (then tools/doc_toc.py write refreshes the page's contents list); --check
rebuilds both and exits 1 when either differs; --summary prints the counts.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from mwad.esm import records, subrecords  # noqa: E402
from mwad.dialogue import conditions as info_conditions  # noqa: E402
from mwad.masters import master_bytes  # noqa: E402
from mwad.paths import child_ci  # noqa: E402

OUT = ROOT / 'config' / 'escort-table.json'
MASTERS = ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm')
ADDON_KEY_STRIDE = 1 << 22          # tools/mwscript/gamedata.py ADDON_KEY_STRIDE
CELL_UNITS = 8192.0                 # an exterior cell's side in the original's units
ROOM_MARGIN = 256.0                 # a point this near an interior's placed references lies in that interior
NOWHERE = 1e30                      # a package coordinate this large is the editor's "no point" (FLT_MAX)
ACTORS_KEPT = 8                     # a row keeps this many actors in full; the rest by id
CALL = re.compile(r'^(?:(?P<ref>"[^"]+"|[A-Za-z0-9_\'\-]+)\s*->\s*)?(?P<fn>ai(?:escortcell|escort|followcell|follow))'
                  r'\b(?P<rest>.*)$', re.I)
KINDS = {'aiescort': 'AiEscort', 'aiescortcell': 'AiEscortCell', 'aifollow': 'AiFollow',
         'aifollowcell': 'AiFollowCell'}
TOKEN = re.compile(r'"[^"]*"|[^\s,]+')
STOP = re.compile(r'^(?:(?:"[^"]+"|[A-Za-z0-9_\'\-]+)\s*->\s*)?(aiwander|aitravel)\b', re.I)
JOURNAL_SET = re.compile(r'^(?:(?:"[^"]+"|[A-Za-z0-9_\'\-]+)\s*->\s*)?(?:journal|setjournalindex)[\s,]+'
                         r'"?([A-Za-z0-9_\-]+)"?[\s,]+(-?\d+)', re.I)
JOURNAL_READ = re.compile(r'getjournalindex[\s,(]+"?([A-Za-z0-9_\-]+)"?\s*\)?\s*(==|!=|>=|<=|>|<)\s*(-?\d+)', re.I)
PC_CELL = re.compile(r'getpccell[\s,(]+"([^"]+)"', re.I)
DISTANCE = re.compile(r'(?:(?:"([^"]+)"|([A-Za-z0-9_\'\-]+))\s*->\s*)?getdistance[\s,(]+"?([A-Za-z0-9_ \'\-]+?)"?\s*\)?'
                      r'\s*(==|!=|>=|<=|>|<)\s*(-?[\d.]+)', re.I)
READS = ('getaipackagedone', 'getcurrentaipackage', 'getdistance', 'getpccell', 'cellchanged', 'ondeath', 'getdeadcount',
         'getdisabled', 'getdetected', 'getlos', 'menumode', 'onactivate', 'gethealth', 'getpos', 'positioncell',
         'getdisposition', 'startcombat', 'aiwander', 'aitravel', 'stopcombat')
INFO_OPS = {'0': '==', '1': '!=', '2': '>', '3': '>=', '4': '<', '5': '<='}
# The quest line of a journal. The masters do not mark it: the lines are those of the reference's quest pages (the
# UESP wiki's quest headers, type Main Quest): the base game's main quest is its A1 to C3 and CX journals; every
# journal of Tribunal.esm's TR_ and TR05 to TR09 quests is Tribunal's main line (the Dark Brotherhood, Mournhold, the
# Royal Palace, Almalexia, Sotha Sil); Bloodmoon's main line is the journals named below (the island and the fort, the
# Skaal's three tests with the six rituals of the standing stones, the siege, the totem, the Ristaag, Castle Karstaag,
# Hircine's Hunt, the Wolf Giver); the guilds, the great houses, the cults and the East Empire Company are `guilds`; the
# rest are side quests.
BLOODMOON_MAIN = ('BM_Rumors', 'BM_Morale', 'BM_Smugglers', 'BM_CariusGone', 'BM_Stones', 'BM_Water', 'BM_Earth',
                  'BM_Beasts', 'BM_Sun', 'BM_Trees', 'BM_Wind', 'BM_Trial', 'BM_Draugr', 'BM_SkaalAttack',
                  'BM_Ceremony1', 'BM_Ceremony2', 'BM_BearHunt1', 'BM_BearHunt2', 'BM_FrostGiant1', 'BM_FrostGiant2',
                  'BM_WildHunt', 'BM_WolfGiver', 'BM_WolfGiver_a')
LINES = (
    ('main', re.compile(r'^(?:a1|a2|b[1-8]|c[0-3]|cx)_', re.I)),
    ('tribunal', re.compile(r'^tr(?:_|0\d_)', re.I)),
    ('bloodmoon', re.compile(r'^(?:%s)$' % '|'.join(BLOODMOON_MAIN), re.I)),
    ('guilds', re.compile(r'^(?:mg|fg|tg|it|ic|il|tt|mt|hr|hh|ht|ec|eb|co|va|da)_', re.I)),
)
LINE_ORDER = ('main', 'tribunal', 'bloodmoon', 'guilds', 'side')
# The engine's path of each kind, the same for every row of that kind (the public page names it once per kind).
ENGINE = {
    'AiFollow': {
        'script': 'aw_mwhost.c AWF_AIFOLLOW: aw_mwscript_follow, AW_AmbientFollow (aw_ambient.c)',
        'record': "aw_ambient.c: the placement's package list (AW_AmbientFollow with its point outdoors only)",
        'start': 'the target in reach and in sight (aw_ambient.c follow_think)',
        'end': 'its hours run out, or its point reached with the actor outdoors (AW_AmbientFollowDone); in a room and '
               'through a door, an area map or a save the point is kept in the original\'s units',
        'door': "aw_mwhost.c followers: AW_AmbientFollowersOf takes the player's followers, and theirs, through a door",
    },
    'AiFollowCell': {
        'script': 'aw_mwhost.c ai_package: aw_mwscript_package, AW_AmbientPackage kind 3 (aw_ambient.c)',
        'record': "aw_ambient.c: the placement's package list (AW_AmbientPackage kind 3)",
        'start': 'the target in reach and in sight (aw_ambient.c follow_think)',
        'end': 'its point reached in its cell, or its hours run out (AW_AmbientFollowDone)',
        'door': "aw_mwhost.c followers: AW_AmbientFollowersOf takes the player's followers, and theirs, through a door",
    },
    'AiEscort': {
        'script': 'aw_mwhost.c ai_package: aw_mwscript_package, AW_AmbientPackage kind 2 (aw_ambient.c)',
        'record': "aw_ambient.c: the placement's package list (AW_AmbientPackage kind 2)",
        'start': 'at once; it waits while its target is too far behind (AW_AmbientEscortStep)',
        'end': 'its point reached, or its hours run out (aw_ambient.c escort_think)',
        'door': 'none: an escort goes through no door (OpenMW: only a follow takes its target\'s doors); across an '
                'area map\'s border of the open world it walks on with the player, its point in the original\'s units '
                '(AW_AmbientFollowersOf at a region crossing)',
    },
    'AiEscortCell': {
        'script': 'aw_mwhost.c ai_package: aw_mwscript_package, AW_AmbientPackage kind 2 with its cell',
        'record': "aw_ambient.c: the placement's package list (AW_AmbientPackage kind 2 with its cell)",
        'start': 'at once; it waits outside its cell and while its target is too far behind',
        'end': 'its point reached in its cell, or its hours run out (aw_ambient.c escort_think)',
        'door': 'none: an escort goes through no door (OpenMW: only a follow takes its target\'s doors)',
    },
}


def s(data):
    return data.split(b'\0', 1)[0].decode('cp1252', 'replace')


def fold(text):
    return (text or '').strip().strip('"').casefold()


def statements(text):
    out = []
    for line in (text or '').splitlines():
        line = re.sub(r'\s+', ' ', line.split(';', 1)[0]).strip()
        if line:
            out.append(line)
    return out


def number(word):
    try:
        return float(word)
    except ValueError:
        return 0.0


def parse_call(line):
    """(kind, explicit actor or None, target, cell or None, duration, [x, y, z]) of a script's package call statement, or None."""
    m = CALL.match(line)
    if not m:
        return None
    kind = KINDS[m.group('fn').casefold()]
    words = TOKEN.findall(m.group('rest'))
    if not words:
        return None
    target = fold(words[0])
    rest = words[1:]
    cell = None
    if kind.endswith('Cell'):
        cell = rest[0].strip('"') if rest else ''
        rest = rest[1:]
    nums = [number(w.strip('"')) for w in rest[:4]] + [0.0] * (4 - len(rest[:4]))
    return kind, (fold(m.group('ref')) if m.group('ref') else None), target, cell, nums[0], nums[1:4]


def blocks(lines):
    """[(statement, [enclosing if/elseif conditions, outermost first])] of a script's statements."""
    out, stack = [], []
    for line in lines:
        low = line.casefold()
        if re.match(r'^if\b', low):
            stack.append(line)
            continue
        if re.match(r'^elseif\b', low):
            if stack:
                stack[-1] = line
            continue
        if re.match(r'^else\b', low):
            if stack:
                stack[-1] = 'else ' + stack[-1]
            continue
        if re.match(r'^endif\b', low):
            if stack:
                stack.pop()
            continue
        out.append((line, list(stack)))
    return out


def reads(text):
    """The facts a script or condition reads: functions, journal tests, the player's cells, distances."""
    low = text.casefold()
    found = sorted({f for f in READS if re.search(r'\b%s\b' % f, low)})
    journals = sorted({(j, op, int(v)) for j, op, v in JOURNAL_READ.findall(text)}, key=lambda t: (t[0].casefold(),
                                                                                                    t[1], t[2]))
    cells = sorted({c for c in PC_CELL.findall(text)})
    dist = sorted({((a or b or '').casefold(), t.strip().casefold(), op, float(v))
                   for a, b, t, op, v in DISTANCE.findall(text)})
    return found, journals, cells, dist


def facts_of(conditions):
    """The ids and numbers of a statement's enclosing conditions (never their text)."""
    found, journals, cells, dist = reads('\n'.join(conditions))
    out = {}
    if found:
        out['functions'] = found
    if journals:
        out['journals'] = ['%s %s %d' % j for j in journals]
    if cells:
        out['pc_cells'] = cells
    if dist:
        out['distances'] = [{'from': a, 'to': t, 'op': op, 'units': v} for a, t, op, v in dist]
    return out


def line_of(journal):
    for name, rx in LINES:
        if rx.match(journal):
            return name
    return 'side'


class Masters:
    """The merged masters' scripts, answers, actors (with their own packages), journals and placements."""

    def __init__(self, folder):
        self.sha = {}
        self.origin = {}       # (tag, folded id) -> the last master that defines it
        self.scripts = {}      # folded id -> (spelling, text)
        self.infos = {}        # folded INAM -> dict
        self.actors = {}       # folded id -> {'id', 'name', 'type', 'script', 'packages'}
        self.carriers = {}     # folded script -> [folded record ids carrying it]
        self.journals = {}     # folded id -> {'id', 'title', 'stages'}
        self.regions = {}      # folded REGN id -> name
        self.exteriors = {}    # (x, y) -> (name, region)
        self.interiors = {}    # folded name -> spelling
        self.bounds = {}       # folded interior name -> [min xyz, max xyz] of its placed references
        self.placed = {}       # folded base id -> [{'cell', 'interior', 'grid', 'ref', 'pos', 'master'}]
        present = []
        for name in MASTERS:
            path = child_ci(Path(folder), name, required=False)
            if path is None:
                continue
            raw = path.read_bytes()
            self.sha[name] = hashlib.sha256(raw).hexdigest()
            present.append(name)
            for tag, flags, payload in records(raw):
                if tag in ('SCPT', 'INFO', 'NPC_', 'CREA'):
                    f = dict(subrecords(payload))
                    ident = s(f.get('SCHD', b'')[:32]) if tag == 'SCPT' else s(f.get('INAM' if tag == 'INFO'
                                                                                       else 'NAME', b''))
                    self.origin[('ACTOR' if tag in ('NPC_', 'CREA') else tag, ident.casefold())] = name
        if not present or present[0] != MASTERS[0]:
            raise SystemExit('escort_table: %s not found in %s' % (MASTERS[0], folder))
        self.masters = tuple(present)
        self._read(master_bytes(folder, self.masters))

    def _read(self, raw):
        dial = None
        for tag, flags, payload in records(raw):
            if tag not in ('SCPT', 'DIAL', 'INFO', 'NPC_', 'CREA', 'CELL', 'REGN'):
                continue
            parts = list(subrecords(payload))
            f = {}
            for t, d in parts:
                f.setdefault(t, d)
            if tag == 'SCPT':
                ident = s(f.get('SCHD', b'')[:32])
                self.scripts[ident.casefold()] = (ident, (f.get('SCTX') or b'').decode('cp1252', 'replace'))
            elif tag == 'DIAL':
                dial = (s(f.get('NAME', b'')), f.get('DATA', b'\0')[0])
                if dial[1] == 4:
                    self.journals.setdefault(dial[0].casefold(), {'id': dial[0], 'title': '', 'stages': {}})
            elif tag == 'INFO':
                ident = s(f.get('INAM', b''))
                if dial and dial[1] == 4:
                    j = self.journals[dial[0].casefold()]
                    data = f.get('DATA', b'')
                    if 'QSTN' in f:
                        j['title'] = s(f.get('NAME', b''))
                    elif len(data) >= 8:
                        index = struct.unpack_from('<i', data, 4)[0]
                        j['stages'][index] = 'finished' if 'QSTF' in f else 'restart' if 'QSTR' in f else 'stage'
                    continue
                if 'DELE' in f or flags & 0x20:
                    continue
                self.infos[ident] = {
                    'info': ident, 'topic': dial[0] if dial else '',
                    'topic_type': {0: 'topic', 1: 'voice', 2: 'greeting', 3: 'persuasion'}.get(dial[1] if dial else -1,
                                                                                            'other'),
                    'speaker': fold(s(f.get('ONAM', b''))), 'result': (f.get('BNAM') or b'').decode('cp1252', 'replace'),
                    'conditions': info_conditions(parts), 'cell': s(f.get('ANAM', b''))}
            elif tag in ('NPC_', 'CREA'):
                ident = s(f.get('NAME', b''))
                self.actors[ident.casefold()] = {'id': ident, 'name': s(f.get('FNAM', b'')), 'type': tag,
                                                 'script': s(f.get('SCRI', b'')), 'packages': self._packages(parts)}
            elif tag == 'REGN':
                self.regions[s(f.get('NAME', b'')).casefold()] = s(f.get('FNAM', b''))
            elif tag == 'CELL':
                self._cell(parts)

    @staticmethod
    def _packages(parts):
        """The record's own escort and follow packages (AI_E, AI_F: x, y, z, hours, target, repeat; CNDT its cell)."""
        out = []
        for t, d in parts:
            if t in ('AI_E', 'AI_F') and len(d) >= 46:
                x, y, z, hours = struct.unpack_from('<3fh', d)
                kind = 'AiEscort' if t == 'AI_E' else 'AiFollow'
                # the editor writes the largest float for a package without a point (OpenMW aiescort.cpp: 'nowhere')
                point = None if any(abs(v) >= NOWHERE for v in (x, y, z)) else [round(x, 3), round(y, 3), round(z, 3)]
                out.append({'kind': kind, 'target': fold(s(d[14:46])), 'duration': float(hours),
                            'xyz': point, 'cell': None})
            elif t == 'CNDT' and out and out[-1]['cell'] is None:
                out[-1]['cell'] = s(d)
                out[-1]['kind'] += 'Cell'
            elif t in ('AI_W', 'AI_T', 'AI_A'):
                out.append({'kind': None})
        return [p for p in out if p['kind']]

    def _cell(self, parts):
        name, region, cur, base, interior, grid = '', '', None, None, False, None
        for t, d in parts:
            if t == 'NAME' and cur is None:
                name = s(d)
            elif t == 'DATA' and cur is None and len(d) == 12:
                flags, gx, gy = struct.unpack('<Iii', d)
                interior = bool(flags & 1)
                grid = None if interior else (gx, gy)
            elif t == 'RGNN' and cur is None:
                region = s(d)
            elif t == 'FRMR' and len(d) == 4:
                cur, base = struct.unpack('<I', d)[0], None
            elif t == 'NAME' and cur is not None:
                base = s(d)
            elif t == 'DATA' and cur is not None and len(d) == 24 and base:
                pos = [round(v, 1) for v in struct.unpack('<6f', d)[:3]]
                if interior:
                    b = self.bounds.setdefault(name.casefold(), [list(pos), list(pos)])
                    b[0] = [min(a, c) for a, c in zip(b[0], pos)]
                    b[1] = [max(a, c) for a, c in zip(b[1], pos)]
                cell = name if interior else (name or self.regions.get(region.casefold(), '') or 'Wilderness')
                self.placed.setdefault(base.casefold(), []).append({
                    'cell': cell, 'interior': interior,
                    'grid': None if interior else [int(pos[0] // CELL_UNITS), int(pos[1] // CELL_UNITS)],
                    'ref': cur, 'master': MASTERS[min(cur // ADDON_KEY_STRIDE, len(MASTERS) - 1)], 'pos': pos})
                base = None
        if interior:
            self.interiors[name.casefold()] = name
        elif grid is not None:
            self.exteriors[tuple(grid)] = (name, self.regions.get(region.casefold(), region))

    def exterior_at(self, xyz):
        grid = (int(xyz[0] // CELL_UNITS), int(xyz[1] // CELL_UNITS))
        name, region = self.exteriors.get(grid, ('', ''))
        return grid, (name or region or 'Wilderness')

    def in_room(self, room, xyz):
        b = self.bounds.get((room or '').casefold())
        return bool(b) and all(b[0][i] - ROOM_MARGIN <= xyz[i] <= b[1][i] + ROOM_MARGIN for i in range(3))


def journal_facts(m, sources):
    """[{'id', 'title', 'line', 'from', 'reads', 'sets'}] of the journals each (from, texts, conditions) names, in
    that order (the answer or the source script first, the actor's script after it)."""
    out = {}

    def entry(j, where):
        rec = m.journals.get(j.casefold())
        e = out.get(j.casefold())
        if e is None:
            e = out[j.casefold()] = {'id': rec['id'] if rec else j, 'title': rec['title'] if rec else '',
                                     'line': line_of(j), 'from': where, 'reads': [], 'sets': []}
        return e
    for where, texts, conds in sources:
        for function, variable, op, value in conds:
            if function == 'Journal':
                e = entry(variable, where)
                item = '%s %d' % (INFO_OPS.get(op, op), int(value))
                if item not in e['reads']:
                    e['reads'].append(item)
        for text in texts:
            for j, op, v in JOURNAL_READ.findall(text):
                e = entry(j, where)
                item = '%s %s' % (op, v)
                if item not in e['reads']:
                    e['reads'].append(item)
            for line in statements(text):
                jm = JOURNAL_SET.match(line)
                if jm:
                    e = entry(jm.group(1), where)
                    if int(jm.group(2)) not in e['sets']:
                        e['sets'].append(int(jm.group(2)))
    for e in out.values():
        e['sets'].sort()
    return list(out.values())


def script_ends(m, script):
    """What the actor's own script reads and sets for the package's end (ids and numbers only)."""
    rec = m.scripts.get((script or '').casefold())
    if not rec:
        return None
    found, journals, cells, dist = reads(rec[1])
    sets = []
    for line, enclosing in blocks(statements(rec[1])):
        jm = JOURNAL_SET.match(line)
        if jm:
            when = facts_of(enclosing)
            sets.append({'journal': jm.group(1), 'stage': int(jm.group(2)), 'when': when.get('functions', []),
                         'pc_cells': when.get('pc_cells', [])})
    return {'script': rec[0], 'reads': found, 'pc_cells': cells,
            'distances': [{'from': a, 'to': t, 'op': op, 'units': v} for a, t, op, v in dist],
            'journal_sets': sets}


def destination(m, kind, cell, xyz, start):
    """(destination dict or None, door: yes / no / route, why) for an actor placed at START."""
    if kind.endswith('Cell'):
        interior = cell.casefold() in m.interiors
        dest = {'cell': m.interiors.get(cell.casefold(), cell), 'interior': interior, 'xyz': xyz}
        if not interior:
            dest['note'] = 'not an interior: an exterior cell name'
    elif not xyz or not any(xyz):
        return None, 'route', 'no point: the quest route decides'
    elif start and start['interior'] and m.in_room(start['cell'], xyz):
        dest = {'cell': start['cell'], 'interior': True, 'xyz': xyz, 'note': 'the point lies in its own room'}
    else:
        grid, name = m.exterior_at(xyz)
        dest = {'cell': name, 'interior': False, 'grid': list(grid), 'xyz': xyz}
    if not start:
        return dest, 'route', 'placed by no master (a script places it)'
    if dest['interior'] != start['interior']:
        return dest, 'yes', 'from %s to %s' % ('an interior' if start['interior'] else 'the open world',
                                                'an interior' if dest['interior'] else 'the open world')
    if dest['interior'] and dest['cell'].casefold() != start['cell'].casefold():
        return dest, 'yes', 'from one interior to another'
    if not dest['interior']:
        return dest, 'no', 'the open world, across map borders only'
    return dest, 'no', 'within one interior'


def package_end(kind, cell, duration, xyz):
    ends = []
    if kind.startswith('AiEscort') and not xyz:
        ends.append('at once with its target in reach (no point)')
    elif kind.startswith('AiEscort'):
        ends.append('its point reached' + (' in its cell' if cell else ''))
    elif xyz and any(xyz):
        ends.append('its point reached' + (' in its cell' if cell else ' outdoors (no cell named)'))
    if duration > 0:
        ends.append('%g game hours' % duration)
    if not ends:
        ends.append('none: it runs until another package or a script ends it')
    return ends


def stoppers(m, speaker, skip):
    """The speaker's other answers whose results give it another package (the follow's end by dialogue)."""
    out = []
    for ident, info in sorted(m.infos.items()):
        if ident == skip or info['speaker'] != speaker or not info['result']:
            continue
        for line in statements(info['result']):
            sm = STOP.match(line)
            if sm:
                out.append({'topic': info['topic'], 'info': ident, 'package': sm.group(1).casefold()})
                break
    return out


DOOR_ORDER = {'no': 0, 'route': 1, 'yes': 2}


def actor_entry(m, ident, kind, cell, xyz):
    a = m.actors.get(ident)
    places = m.placed.get(ident, [])
    start = places[0] if places else None
    dest, door, why = destination(m, kind, cell, xyz, start)
    return {'id': a['id'] if a else ident, 'name': a['name'] if a else '', 'type': a['type'] if a else '',
            'script': a['script'] if a else '', 'record_master': m.origin.get(('ACTOR', ident), ''),
            'placed': places[:2], 'placed_count': len(places), 'destination': dest, 'door': door, 'door_why': why}


def build(folder):
    m = Masters(folder)
    for ident, a in m.actors.items():
        if a['script']:
            m.carriers.setdefault(a['script'].casefold(), []).append(ident)
    rows = []

    def add(rid, source, master, call, actors, sources, how):
        kind, target, cell, duration, xyz = call
        full = [actor_entry(m, a, kind, cell, xyz) for a in actors]
        first = full[0] if full else None
        script = first['script'] if first else ''
        if script and script.casefold() in m.scripts and not (source['kind'] == 'script'
                                                              and source['script'].casefold() == script.casefold()):
            sources = sources + [('actor script', [m.scripts[script.casefold()][1]], ())]
        journals = journal_facts(m, sources)
        primary = next((j for j in journals if j['from'] != 'actor script'), journals[0] if journals else None)
        row = {'id': rid, 'source': source, 'master': master, 'call': kind, 'target': target, 'cell': cell,
               'duration': duration, 'xyz': xyz, 'actor_from': how, 'actor_count': len(full),
               'actors': full[:ACTORS_KEPT], 'more_actors': [a['id'] for a in full[ACTORS_KEPT:]],
               'door': max((a['door'] for a in full), key=DOOR_ORDER.get, default='route'),
               'journals': journals, 'quest': primary['id'] if primary else '',
               'quest_title': primary['title'] if primary else '',
               'line': primary['line'] if primary else 'side',
               'ends': package_end(kind, cell, duration, xyz), 'actor_script': script_ends(m, script)}
        if source['kind'] == 'info' and actors:
            row['stopped_by'] = stoppers(m, actors[0], source['info'])
        rows.append(row)

    for ident, (spelling, text) in sorted(m.scripts.items()):
        n = 0
        for line, enclosing in blocks(statements(text)):
            call = parse_call(line)
            if not call:
                continue
            n += 1
            kind, explicit, target, cell, duration, xyz = call
            carriers = sorted(m.carriers.get(ident, []))
            actors = [explicit] if explicit else carriers
            how = ('the call names it' if explicit else 'the records that carry the script' if carriers
                   else 'no record carries the script')
            add('script:%s:%d' % (spelling, n), {'kind': 'script', 'script': spelling, 'when': facts_of(enclosing)},
                m.origin.get(('SCPT', ident), ''), (kind, target, cell, duration, xyz), actors,
                [('source script', [text], ())], how)
    for ident, info in sorted(m.infos.items(), key=lambda kv: (kv[1]['topic'].casefold(), kv[0])):
        n = 0
        for line in statements(info['result']):
            call = parse_call(line)
            if not call:
                continue
            n += 1
            kind, explicit, target, cell, duration, xyz = call
            actors = [explicit] if explicit else [info['speaker']] if info['speaker'] else []
            how = ('the call names it' if explicit else "the answer's speaker" if info['speaker']
                   else 'no speaker filter (any actor its filters allow)')
            add('info:%s:%d' % (ident, n), {'kind': 'info', 'info': ident, 'topic': info['topic'],
                                            'topic_type': info['topic_type'], 'speaker_filter': info['speaker'],
                                            'cell_filter': info['cell']},
                m.origin.get(('INFO', ident.casefold()), ''), (kind, target, cell, duration, xyz), actors,
                [('answer', [info['result']], info['conditions'])], how)
    for ident, a in sorted(m.actors.items()):
        for n, p in enumerate(a['packages'], 1):
            add('record:%s:%d' % (a['id'], n), {'kind': 'record', 'record': a['id'], 'type': a['type']},
                m.origin.get(('ACTOR', ident), ''), (p['kind'], p['target'], p['cell'], p['duration'], p['xyz']),
                [ident], [], "the actor's own record")
    # a follower of a follower: its target is itself given a follow or escort of the player (OpenMW carries those
    # through a door with the player too: mechanicsmanager getActorsFollowing, recursive)
    leads = {a['id'].casefold() for r in rows if r['target'] == 'player' for a in r['actors']}
    for r in rows:
        if r['target'] != 'player' and r['target'] in leads:
            r['follows_a_follower'] = True
    return m, rows


def table(m, rows):
    quests = {}
    for r in rows:
        for a in r['actors'] or [{'id': '', 'name': ''}]:
            key = (r['line'], r['quest'].casefold(), a['id'].casefold())
            q = quests.setdefault(key, {'line': r['line'], 'journal': r['quest'], 'title': r['quest_title'],
                                        'actor': a['id'], 'name': a['name'], 'calls': [], 'rows': [], 'door': 'no'})
            q['rows'].append(r['id'])
            if r['call'] not in q['calls']:
                q['calls'].append(r['call'])
            door = a.get('door', r['door'])
            if DOOR_ORDER[door] > DOOR_ORDER[q['door']]:
                q['door'] = door
    qs = sorted(quests.values(), key=lambda q: (LINE_ORDER.index(q['line']), q['journal'].casefold(),
                                                 q['actor'].casefold()))
    return {'note': 'ESCORT-FOLLOW-QUESTS-IN-PLAY-74: every AiEscort, AiEscortCell, AiFollow and AiFollowCell package '
                    'of the three masters (scripts, dialogue results and the actors\' own records), read from the '
                    'records by tools/escort_table.py --write (never typed): its actors, quest, destination, end and '
                    'door; the quests block groups the rows by quest line, journal and actor; the kinds block names '
                    "each kind's engine path. The public page is docs/FOLLOWERS.md.",
            'masters': m.sha, 'kinds': ENGINE, 'rows': rows, 'quests': qs}


def counts(doc):
    """{master: {'rows', 'kinds': {kind: n}, 'sources': {kind: n}, 'door': {yes/no/route: n}}} and the quests by line."""
    out = {}
    for r in doc['rows']:
        c = out.setdefault(r['master'], {'rows': 0, 'kinds': {}, 'sources': {}, 'door': {}})
        c['rows'] += 1
        for key, value in (('kinds', r['call']), ('sources', r['source']['kind']), ('door', r['door'])):
            c[key][value] = c[key].get(value, 0) + 1
    lines = {}
    for q in doc['quests']:
        lines[q['line']] = lines.get(q['line'], 0) + 1
    return out, lines


def summary(doc):
    per, lines = counts(doc)
    out = ['rows %d, quest rows %d' % (len(doc['rows']), len(doc['quests']))]
    for master in MASTERS:
        if master in per:
            c = per[master]
            out.append('%s: %d rows, kinds %s, from %s, door %s' % (
                master, c['rows'], json.dumps(c['kinds'], sort_keys=True), json.dumps(c['sources'], sort_keys=True),
                json.dumps(c['door'], sort_keys=True)))
    out.append('quest rows by line %s' % json.dumps(lines, sort_keys=True))
    return out


def text_of(doc):
    return json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + '\n'


# ---------------------------------------------------------------------------------------------- the page's section
PAGE = ROOT / 'docs' / 'FOLLOWERS.md'
START = '<!-- escort table start -->'
END = '<!-- escort table end -->'
LINE_TITLES = {'main': 'Main quest', 'tribunal': 'Tribunal main quest', 'bloodmoon': 'Bloodmoon main quest',
               'guilds': 'Guilds, houses and factions', 'side': 'Side quests and the rest'}
DOOR_WORDS = {'yes': 'through a door', 'no': 'within one place', 'route': 'the route decides'}


def _cell(text):
    return str(text).replace('|', '\\|').replace('\n', ' ')


def section_text(doc):
    """The page's section between START and END (without them), from the table DOC."""
    per, lines = counts(doc)
    kinds = ('AiFollow', 'AiFollowCell', 'AiEscort', 'AiEscortCell')
    out = ['## The packages of the three masters', '',
           '_Written by `tools/escort_table.py --write` from `config/escort-table.json`, read from the masters\' '
           'records (ids, names and numbers only)._', '',
           '| Master | Packages | ' + ' | '.join(kinds) + ' | From scripts | From answers | From records | '
           'Through a door | Within one place | Route decides |',
           '|---' * (5 + len(kinds) + 3) + '|']
    for master in MASTERS:
        c = per.get(master)
        if not c:
            continue
        out.append('| %s | %d | %s | %d | %d | %d | %d | %d | %d |' % (
            master, c['rows'], ' | '.join(str(c['kinds'].get(k, 0)) for k in kinds), c['sources'].get('script', 0),
            c['sources'].get('info', 0), c['sources'].get('record', 0), c['door'].get('yes', 0),
            c['door'].get('no', 0), c['door'].get('route', 0)))
    out += ['', '%d packages in all, %d quest rows (a journal and an actor): %s.' % (
        len(doc['rows']), len(doc['quests']),
        ', '.join('%s %d' % (LINE_TITLES[k].lower(), lines.get(k, 0)) for k in LINE_ORDER)), '',
        '### How each kind runs', '',
        '| Kind | Given by a script or an answer | Given by the actor\'s record | Starts | Ends | Through a door |',
        '|---|---|---|---|---|---|']
    for k in kinds:
        e = doc['kinds'][k]
        out.append('| %s | %s |' % (k, ' | '.join(_cell(e[f]) for f in ('script', 'record', 'start', 'end', 'door'))))
    out += ['', '### The quests', '',
            'Each row is a journal and the actor its packages are given to; "door" is the most any of its packages '
            'asks: the destination in another place than where the masters put the actor (through a door), in the '
            'same one, or no destination (the quest\'s route decides).']
    for line in LINE_ORDER:
        qs = [q for q in doc['quests'] if q['line'] == line]
        if not qs:
            continue
        out += ['', '#### %s (%d)' % (LINE_TITLES[line], len(qs)), '', '| Journal | Quest | Actor | Packages | Door |',
                '|---|---|---|---|---|']
        for q in qs:
            actor = '%s (`%s`)' % (_cell(q['name']), _cell(q['actor'])) if q['name'] else \
                ('`%s`' % _cell(q['actor']) if q['actor'] else 'none named')
            out.append('| %s | %s | %s | %s | %s |' % ('`%s`' % _cell(q['journal']) if q['journal'] else 'none',
                                                       _cell(q['title']) or '-', actor, ', '.join(q['calls']),
                                                       DOOR_WORDS[q['door']]))
    return '\n'.join(out) + '\n'


def page_section(page):
    """The text between the page's START and END lines (None without them)."""
    if START not in page or END not in page:
        return None
    return page.split(START + '\n', 1)[1].split(END, 1)[0]


def with_section(page, doc):
    return page.split(START + '\n', 1)[0] + START + '\n' + section_text(doc) + END + page.split(END, 1)[1]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--data-files', required=True)
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--summary', action='store_true')
    a = ap.parse_args(argv)
    m, rows = build(a.data_files)
    doc = table(m, rows)
    text = text_of(doc)
    page = PAGE.read_text(encoding='utf-8') if PAGE.exists() else ''
    if a.write:
        OUT.write_text(text, encoding='utf-8', newline='\n')
        print('escort_table: %s written' % OUT.relative_to(ROOT))
        if page_section(page) is not None:
            PAGE.write_text(with_section(page, doc), encoding='utf-8', newline='\n')
            print('escort_table: its section of %s written (then: python3 tools/doc_toc.py write %s)' % (
                PAGE.relative_to(ROOT), PAGE.relative_to(ROOT)))
    if a.check:
        old = OUT.read_text(encoding='utf-8') if OUT.exists() else ''
        if old != text:
            print("escort_table: %s differs from the masters' table (run --write)" % OUT.relative_to(ROOT))
            return 1
        if page_section(page) != section_text(doc):
            print("escort_table: the section of %s differs from the table (run --write)" % PAGE.relative_to(ROOT))
            return 1
    if a.summary or not (a.write or a.check):
        for line in summary(doc):
            print(line)
    return 0


if __name__ == '__main__':
    sys.exit(main())
