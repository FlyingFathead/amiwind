# SPDX-License-Identifier: GPL-3.0-only
"""Lock parity (LOCKS-TRAPS-VS-MASTERS-CHECK-75): every placed door and container of the selected masters
(Morrowind.esm, Tribunal.esm, Bloodmoon.esm, merged as the build merges them: src/mwad/masters.py) against the tables
the built world carries, one object at a time: its lock level, whether it is locked, its key, its trap, its owner (an
NPC or a faction), the faction rank its ownership asks and the global variable that frees it. A difference of any of
them, and an object the tables do not hold at all, is a difference; a build stops on any (no warning mode).

The original's rules (OpenMW 0.53, read):
  - components/esm3/cellref.cpp 124-163: the lock level is the reference's FLTV (absent: 0; the ZeroLock value
    2147483647: 0); a reference of a content file is LOCKED when it names a key (KNAM) or its level is above 0. A level
    of 0 with no key is therefore not a lock: it is what the data hold for most trapped doors and chests (a trap set
    without a lock). A level of 0 WITH a key is a lock that only the key (or a pick at level 0) opens.
  - apps/openmw/mwmechanics/mechanicsmanagerimp.cpp 78-106 (isOwned): owned when its owner (ANAM) is set and is not
    the player, or when a faction (CNAM) is set and the player is not in it or is below the reference's rank (INDX,
    0-based; -1 and an absent INDX: any member); a global variable (BNAM) set to non-zero frees both. A rank of 0 or
    less asks nothing of a member; a rank above 0 does.
  - apps/openmw/mwmechanics/mechanicsmanagerimp.cpp unlockAttempted: picking, probing or casting Open on an owned lock
    is the trespass, whatever the lock was in the data: the Lock effect (spells lock, fenrick's doorjam; the scroll of
    Galm's Seal) and scripts (Lock) lock a door the data leave open, so every door's owner counts, not only a locked
    or trapped door's.

The numbering (tools/ref_identity.py, src/mwad/masters.py): the merged master numbers a Tribunal or Bloodmoon placement
2^22 x its master's index + its own number (OpenMW adjustRefNum: the FRMR's top byte names the master); the image's
door table (id1/hinged-doors.txt) and its door banks keep that merged number for doors; the focus and area tables
(id1/focus.awf, id1/areas.awa) and the trap rows of containers keep the stable id, 2^20 x the master's index + its own
number. Both are compared here as the stable id (room_item_census.stable_of_merged).

What the image holds, and where (the engine's readers):
  - a hinged door (a DOOR placed without a destination): its D row (lock level, flags 1 locked, 2 key, 4 trap), its K
    row (its key), its T row (its trap's spell), its O row (owner, 1 = a faction) and R row (the rank its owner asks of
    a member, its freeing global): engine/aga/src/aw_hinged_door.c load(), read here as world_parity.hinged_table reads
    it (a row the loader drops is not held);
  - a load door (a DOOR with a destination): a row of a door bank (id1/doors-*.txt and scene-doors*.txt, its third
    column; a prison marker: its row of id1/prison-markers.txt), its K row when locked, its T, O and R rows;
  - a container (a CONT): its row of the focus table (kind C, lock level in byte 3; aw_inventory.c container_lock:
    a container is locked when that level is above 0 or its area record names a key: CONTAINER-KEY-ONLY-LOCK-OPENS-75),
    its area container row (id1/areas.awa: flags 8 trapped, its key as the key's item index + 1 in the area's items),
    its area owned row (owner, faction, the rank asked, the freeing global), its T row; before the image step,
    id1/focus.awf (its rows and owners list) and the focus stage's focus-extras.json (keys).

As a build check (tools/build_preflight.py EARLY_CHECKS, 'lock-parity'): right after the focus stage (the containers'
rows, owners and keys), right after the door-audio stage (the door table and every trap row) and right after the image
step (everything, as the image ships it); a stage taken from an earlier run is checked before the first stage (phase
stored). Usage:

    python3 tools/lock_parity.py --data-files DIR [--masters Morrowind.esm,Tribunal.esm,Bloodmoon.esm]
        (--run RUN [--phase focus|door-audio|image] | --id1 ID1) [--json OUT] [--show N]

prints the counts, every difference (the first N) and exits 1 when there is any.
"""
import argparse
import json
import re
import struct
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

from mwad.esm import records, subrecords, string            # noqa: E402
from ref_identity import CONTENT_FILES, stable_ref, split    # noqa: E402

SCHEMA = 'amiwind-lock-parity-1'
KINDS = ('hinged door', 'load door', 'container')
FACETS = ('present', 'level', 'locked', 'key', 'trap', 'owner', 'rank', 'global')
ZERO_LOCK = 2147483647               # OpenMW ESM::CellRef ZeroLock: read as level 0
PLAYER = 'player'                    # an owner the player is (OpenMW isOwned: not owned)
MERGED_SHIFT, STABLE_SHIFT = 22, 20  # src/mwad/masters.py ADDON_KEY_STRIDE, tools/ref_identity.py
# aw_inventory.c container_lock (CONTAINER-KEY-ONLY-LOCK-OPENS-75): a container is locked when its focus row's level is
# above 0 or its area record names a key, as the original (the masters' two keyed level-0 tomb chests)
CONTAINER_KEY_LOCKS = True
FOCUS_ROW = 96                       # prepare_focus ROW / prepare_area_tables ROW
CONT_TRAPPED = 8                     # prepare_area_tables CONT_TRAPPED
ITEM_ID_AT = 96                      # prepare_area_tables compact_item: the 96 numeric bytes, then the id (u8 length)
HINGED = 'id1/hinged-doors.txt'
# the files each phase reads, relative to the run folder (the image's own under image/boot)
STAGE_FILES = {
    'focus': ('focus/id1/focus.awf', 'focus/focus-extras.json'),
    'door-audio': ('intro-scene/' + HINGED,),
    'image': ('image/boot/' + HINGED, 'image/boot/id1/areas.awa', 'image/boot/id1'),
}
PHASE_STAGES = tuple(STAGE_FILES)


def stable_of_merged(number):
    """The stable reference id of a merged-master number (room_item_census.stable_of_merged)."""
    n = int(number) & 0xFFFFFF
    return (n >> MERGED_SHIFT) << STABLE_SHIFT | (n & ((1 << MERGED_SHIFT) - 1))


def _text(value):
    return string(value, errors='replace').strip().casefold() if value else ''


def _i32(value):
    return struct.unpack_from('<i', value)[0] if value and len(value) >= 4 else None


# ------------------------------------------------------------------------------------------------------- the original
def original(raw):
    """{stable id: record} of every live placed DOOR and CONT of RAW (a merged master's bytes): kind, id, cell, merged,
    master, level (FLTV; 0 without one, ZeroLock 0, never below 0), locked (key or level above 0), key, trap, owner
    ((0, npc) / (1, faction) / None), rank (the faction rank it asks, above 0, else None), global (BNAM)."""
    bases = {}
    for tag, flags, payload in records(raw):
        if tag in ('DOOR', 'CONT') and not flags & 0x20:
            fields = dict(subrecords(payload))
            if 'DELE' not in fields and 'NAME' in fields:
                bases[_text(fields['NAME'])] = tag
    out = {}
    for tag, flags, payload in records(raw):
        if tag != 'CELL' or flags & 0x20:
            continue
        cell, grid, interior, ref, refs = None, None, False, None, []
        for key, value in subrecords(payload):
            if ref is None:
                if key == 'NAME' and cell is None:
                    cell = string(value, errors='replace')
                elif key == 'DATA' and len(value) == 12:
                    interior = bool(struct.unpack_from('<I', value)[0] & 1)
                    grid = struct.unpack_from('<ii', value, 4)
            if key == 'FRMR':
                ref = {'FRMR': value}
                refs.append(ref)
            elif ref is not None:
                ref.setdefault(key, value)       # a reference's first value of each subrecord (OpenMW reads in order)
        place = cell if interior or not grid else ('%s (%d, %d)' % (cell or 'exterior', grid[0], grid[1]))
        for ref in refs:
            if 'DELE' in ref or 'NAME' not in ref or len(ref['FRMR']) < 4:
                continue
            ident = _text(ref['NAME'])
            tag = bases.get(ident)
            if tag is None:
                continue
            merged = struct.unpack_from('<I', ref['FRMR'])[0]
            stable = stable_ref('Morrowind.esm', merged)
            fltv = _i32(ref.get('FLTV'))
            level = 0 if fltv is None or fltv == ZERO_LOCK else max(0, fltv)
            key, trap = _text(ref.get('KNAM')), _text(ref.get('TNAM'))
            npc, faction = _text(ref.get('ANAM')), _text(ref.get('CNAM'))
            rank = _i32(ref.get('INDX'))
            owner = (0, npc) if npc and npc != PLAYER else (1, faction) if faction else None
            out[stable] = {
                'kind': 'container' if tag == 'CONT' else 'load door' if 'DODT' in ref else 'hinged door',
                'id': ident, 'cell': place or '', 'merged': merged, 'master': split(stable)[0],
                'level': level, 'locked': bool(key) or level > 0, 'key': key, 'trap': trap, 'owner': owner,
                'rank': rank if owner and owner[0] == 1 and rank is not None and rank > 0 else None,
                'global': _text(ref.get('BNAM')) if owner else '', 'fltv': fltv}
    return out


_ORIGINALS = {}


def original_of(data_files, masters):
    """original() of the merged MASTERS in DATA_FILES, read once per process for the same files (a build asks it after
    three stages)."""
    from mwad.masters import master_bytes, selected_masters, _paths
    masters = selected_masters(masters)
    key = tuple((name, str(path), path.stat().st_size, path.stat().st_mtime_ns) for name, path in
                _paths(data_files, masters))
    if key not in _ORIGINALS:
        _ORIGINALS.clear()
        _ORIGINALS[key] = original(master_bytes(data_files, masters))
    return _ORIGINALS[key]


# ------------------------------------------------------------------------------------------------------- the image
def door_table(text):
    """id1/hinged-doors.txt as the engine keeps it: world_parity.hinged_table (stable ids, the loader's drops) plus the
    D and K rows' flags of the rows it kept: {'D': {stable: (lock, flags)}, 'K': {stable: (lock, flags, key)}, 'T':
    {stable: spell}, 'O': {stable: (faction, owner)}, 'R': {stable: (rank, global)}, 'read': bool}."""
    import world_parity as wp
    kept = wp.hinged_table(text)
    out = {'D': {}, 'K': {}, 'T': dict(kept['T']), 'O': dict(kept['O']), 'R': dict(kept.get('R', {})),
           'read': bool(kept['read'])}
    for line in text.splitlines()[1:] if kept['read'] else ():
        parts = line.split(' ', 4)
        if parts[0] == 'D' and len(parts) >= 5:
            ref = stable_of_merged(int(parts[1]))
            if ref in kept['D'] and ref not in out['D']:
                out['D'][ref] = (kept['D'][ref], int(parts[4]))
        elif parts[0] == 'K' and len(parts) >= 4:
            ref = stable_of_merged(int(parts[1]))
            if ref in kept['K'] and ref not in out['K']:
                lock, key = kept['K'][ref]
                out['K'][ref] = (lock, int(parts[3]), key)
    return out


def area_containers(raw):
    """id1/areas.awa -> ({stable: focus row lock byte}, {stable: (flags, key id)}, {stable: (faction, owner)}, {stable:
    (rank, global)}) of every area's container rows (kind C), container records (the key slot resolved to the area
    item's id), owned rows and their rank asked and freeing global (bytes 6 and 7: the global's id index + 1). An
    object in several areas keeps its first area's values."""
    if raw[:4] != b'AWA1':
        raise ValueError('areas.awa is not AWA1')
    rows, conts, owned, rules = {}, {}, {}, {}
    for i in range(struct.unpack_from('<I', raw, 4)[0]):
        _key, offset, size = struct.unpack_from('<III', raw, 24 + 12 * i)
        rec = raw[offset:offset + size]
        if rec[:4] != b'AWB1':
            continue
        nrows, nowners, nowned, ncont, ncontents, nitems = struct.unpack_from('<6H', rec, 4)
        at = 16
        for j in range(nrows):
            row = rec[at + j * FOCUS_ROW:at + (j + 1) * FOCUS_ROW]
            if row[:1] == b'C':
                rows.setdefault(struct.unpack_from('<I', row, 4)[0], row[3] if row[3] <= 100 else 0)
        at += nrows * FOCUS_ROW
        ids = [rec[at + 32 * j:at + 32 * (j + 1)].split(b'\0', 1)[0].decode('ascii', 'replace').casefold()
               for j in range(nowners)]
        at += nowners * 32
        for j in range(nowned):
            ref, index, faction, rank, glob = struct.unpack_from('<IBBBB', rec, at + 8 * j)
            if index < len(ids) and ids[index]:
                owned.setdefault(ref, (faction & 1, ids[index]))
                rules.setdefault(ref, (rank, ids[glob - 1] if 0 < glob <= len(ids) else ''))
        at += nowned * 8
        cont_at = at
        items_at = at + 12 * ncont + 8 * ncontents
        for j in range(ncont):
            ref, _first, _kept, flags, _lock, slot = struct.unpack_from('<IHHBBH', rec, cont_at + 12 * j)
            key = ''
            if 0 < slot <= nitems:
                item = struct.unpack_from('<I', rec, items_at + 4 * (slot - 1))[0]
                n = rec[item + ITEM_ID_AT]
                key = rec[item + ITEM_ID_AT + 1:item + ITEM_ID_AT + 1 + n].decode('ascii', 'replace').casefold()
            conts.setdefault(ref, (flags, key))
    return rows, conts, owned, rules


def focus_containers(raw):
    """id1/focus.awf -> ({stable: lock byte of its C row}, {stable: (faction, owner)}, {stable: (rank, global)})
    (prepare_area_tables.read_focus and read_owner_rules)."""
    import prepare_area_tables as pat
    rooms, owners, _containers, _refs, _levelled = pat.read_focus(raw)
    rows = {}
    for room in rooms.values():
        for row in room:
            if row[:1] == b'C':
                rows.setdefault(struct.unpack_from('<I', row, 4)[0], row[3] if row[3] <= 100 else 0)
    return (rows, {ref: (faction & 1, ident.casefold()) for ref, (ident, faction) in owners.items()},
            {ref: (rank, glob.casefold()) for ref, (rank, glob) in pat.read_owner_rules(raw).items()})


def bank_doors(id1):
    """{stable id} of every door a door bank of ID1 holds: the banks the engine opens for a map (aw_scene.c
    read_links_for: doors-MAP.txt, else scene-doors-MAP.txt, else scene-doors.txt), AWD3, the reference in the third
    column."""
    out = set()
    id1 = Path(id1)
    for path in sorted(set(id1.glob('doors-*.txt')) | set(id1.glob('scene-doors*.txt'))):
        lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
        if not lines or lines[0].strip() != 'AWD3':
            continue
        for line in lines[1:]:
            parts = line.split()
            if len(parts) >= 3 and parts[2].isdigit():
                out.add(stable_of_merged(int(parts[2])))
    # a prison marker (a DOOR placed with a destination, no door to open): the jail table (aw_crime.c markers_read,
    # id1/prison-markers.txt "AWPM1", the reference first)
    markers = id1 / 'prison-markers.txt'
    lines = markers.read_text(encoding='utf-8', errors='replace').splitlines() if markers.is_file() else []
    if lines and lines[0].strip() == 'AWPM1':
        out.update(stable_of_merged(int(line.split()[0])) for line in lines[1:] if line.split()[:1] and
                   line.split()[0].isdigit())
    return out


def _trap_of(spell, flagged):
    """A trap as a table holds it: its spell; a trap flag without a spell row (or a spell row the flag denies) shows
    as such, never as a match."""
    if flagged is None or bool(flagged) == bool(spell):
        return spell
    return '%s (the flag says %s)' % (spell or 'no spell row', 'trapped' if flagged else 'not trapped')


def image_view(original_rows, doors=None, banks=None, areas=None, focus=None, extras=None):
    """({stable: {facet: value}}, {kind: (facets held)}) of what the given tables hold for ORIGINAL_ROWS' objects.
    DOORS: door_table(); BANKS: bank_doors(); AREAS: area_containers(); FOCUS: focus_containers(); EXTRAS: the focus
    stage's focus-extras.json ({stable: [trapped, key]}). A table that is not given holds nothing."""
    held = {kind: set() for kind in KINDS}
    owner_facets = {'owner', 'rank', 'global'}       # a rank of 0 is none (None), no global ''

    def rule_of(rule):
        rank, glob = rule or (0, '')
        return {'rank': rank if rank > 0 else None, 'global': glob or ''}
    if doors is not None:
        held['hinged door'] |= {'present', 'level', 'locked', 'key', 'trap'} | owner_facets
        held['load door'] |= {'level', 'locked', 'key', 'trap'} | owner_facets
        held['container'] |= {'trap'}
    if banks is not None:
        held['load door'] |= {'present'}
    if areas is not None or focus is not None:
        held['container'] |= {'present', 'level', 'locked', 'key'} | owner_facets
    view = {}
    for stable, o in original_rows.items():
        kind, v = o['kind'], {}
        if kind == 'hinged door' and doors is not None:
            d, k = doors['D'].get(stable), doors['K'].get(stable)
            v['present'] = d is not None
            if d is not None:
                v.update(level=d[0], locked=bool(d[1] & 1), key=k[2].casefold() if k else '',
                         trap=_trap_of(doors['T'].get(stable, '').casefold(), d[1] & 4))
                if bool(d[1] & 2) != bool(k and k[2]):
                    v['key'] = '%s (the flag says %s)' % (v['key'] or 'no key row', 'keyed' if d[1] & 2 else 'no key')
        elif kind == 'load door' and doors is not None:
            k = doors['K'].get(stable)
            v.update(level=k[0] if k else 0, locked=bool(k and k[1] & 1), key=k[2].casefold() if k else '',
                     trap=doors['T'].get(stable, '').casefold())
        if kind != 'container' and doors is not None:
            o_row = doors['O'].get(stable)
            v.update(owner=(o_row[0], o_row[1].casefold()) if o_row else None,
                     **rule_of(doors.get('R', {}).get(stable) if o_row else None))
        if kind == 'load door' and banks is not None:
            v['present'] = stable in banks
        if kind == 'container':
            if doors is not None:
                v['trap'] = doors['T'].get(stable, '').casefold()
            if areas is not None:
                rows, conts, owned, rules = areas
                v['present'] = stable in rows
                if stable in rows:
                    flags, key = conts.get(stable, (0, ''))
                    v.update(level=rows[stable], key=key, owner=owned.get(stable),
                             **rule_of(rules.get(stable) if stable in owned else None))
                    v['locked'] = rows[stable] > 0 or (CONTAINER_KEY_LOCKS and bool(key))
                    if doors is not None:
                        v['trap'] = _trap_of(v['trap'], flags & CONT_TRAPPED)
            elif focus is not None:
                rows, owners, rules = (tuple(focus) + ({},))[:3]
                v['present'] = stable in rows
                if stable in rows:
                    entry = (extras or {}).get(str(stable)) or (False, '')
                    key = str(entry[1] or '').casefold()
                    v.update(level=rows[stable], key=key, owner=owners.get(stable),
                             **rule_of(rules.get(stable) if stable in owners else None))
                    v['locked'] = rows[stable] > 0 or (CONTAINER_KEY_LOCKS and bool(key))
        view[stable] = v
    return view, {kind: tuple(f for f in FACETS if f in facets) for kind, facets in held.items()}


# ------------------------------------------------------------------------------------------------------- the verdict
def compare(original_rows, view, held):
    """[difference] one object at a time: {'kind', 'stable', 'merged', 'master', 'id', 'cell', 'facet', 'original',
    'image'}; an object a held table lacks is one 'present' difference (its other facets are not compared)."""
    out = []
    for stable in sorted(original_rows):
        o = original_rows[stable]
        facets, v = held[o['kind']], view.get(stable, {})
        if not facets:
            continue
        base = {'kind': o['kind'], 'stable': stable, 'merged': o['merged'], 'master': o['master'], 'id': o['id'],
                'cell': o['cell']}
        if 'present' in facets and not v.get('present'):
            out.append(dict(base, facet='present', original=True, image=False))
            continue
        for facet in facets:
            if facet == 'present' or facet not in v:
                continue
            want = o[facet]
            if v[facet] != want:
                out.append(dict(base, facet=facet, original=want, image=v[facet]))
    return out


def counts(original_rows, held, differences):
    by_kind = Counter(o['kind'] for o in original_rows.values())
    by_master = Counter((o['kind'], o['master']) for o in original_rows.values())
    objects = {kind: len({d['stable'] for d in differences if d['kind'] == kind}) for kind in KINDS}
    facets = Counter((d['kind'], d['facet']) for d in differences)
    return {kind: {'placed': by_kind[kind], 'by_master': {m: by_master[(kind, m)] for m in CONTENT_FILES
                                                          if by_master[(kind, m)]},
                   'facets_compared': list(held[kind]), 'objects_differing': objects[kind],
                   'differences': {f: facets[(kind, f)] for f in FACETS if facets[(kind, f)]}}
            for kind in KINDS}


def level_zero(original_rows):
    """{kind: {'key' / 'no key' + ', trap' / ', no trap': count}} of the placements whose data hold a lock level of 0
    (an FLTV of 0): by the original's rule only those with a key are locked."""
    out = {kind: Counter() for kind in KINDS}
    for o in original_rows.values():
        if o.get('fltv') == 0:
            out[o['kind']]['%s, %s' % ('key' if o['key'] else 'no key', 'trap' if o['trap'] else 'no trap')] += 1
    return {kind: dict(sorted(c.items())) for kind, c in out.items()}


def describe(d):
    return '%s %s (stable %d, merged %d, %s) in %s: %s, the original %s, the image %s' % (
        d['kind'], d['id'], d['stable'], d['merged'], d['master'], d['cell'] or '-', d['facet'],
        _show(d['original']), _show(d['image']))


def _show(value):
    if value is None or value == '':
        return 'none'
    if isinstance(value, tuple) and len(value) == 2:
        return '%s %s' % ('faction' if value[0] else 'NPC', value[1])
    return str(value)


def report(original_rows, view, held, phase, masters):
    differences = compare(original_rows, view, held)
    return {'schema': SCHEMA, 'phase': phase, 'masters': list(masters),
            'counts': counts(original_rows, held, differences), 'level_zero': level_zero(original_rows),
            'differences': differences}


# ------------------------------------------------------------------------------------------------------- reading a run
def tables_of(run, phase):
    """image_view's table arguments for PHASE (a stage name of STAGE_FILES) from the run folder RUN; FileNotFoundError
    names a file the phase needs and the run lacks."""
    run = Path(run)
    for rel in STAGE_FILES[phase]:
        if not (run / rel).exists():
            raise FileNotFoundError('%s holds no %s (the %s stage\'s output)' % (run, rel, phase))
    if phase == 'focus':
        extras = json.loads((run / STAGE_FILES['focus'][1]).read_text(encoding='utf-8'))
        return {'focus': focus_containers((run / STAGE_FILES['focus'][0]).read_bytes()), 'extras': extras}
    if phase == 'door-audio':
        return {'doors': door_table((run / STAGE_FILES['door-audio'][0]).read_text(encoding='ascii', errors='replace'))}
    image = run / 'image/boot'
    return {'doors': door_table((image / HINGED).read_text(encoding='ascii', errors='replace')),
            'areas': area_containers((image / 'id1/areas.awa').read_bytes()), 'banks': bank_doors(image / 'id1')}


def tables_of_id1(id1):
    """image_view's table arguments for a built image's id1 folder (everything the image ships)."""
    id1 = Path(id1)
    return {'doors': door_table((id1 / 'hinged-doors.txt').read_text(encoding='ascii', errors='replace')),
            'areas': area_containers((id1 / 'areas.awa').read_bytes()), 'banks': bank_doors(id1)}


def check(data_files, masters, tables, phase, log=print, show=20):
    """[problem] of TABLES (image_view arguments) against the original: one line per differing object (the first
    SHOW, then a count), empty when every object matches."""
    began = time.monotonic()
    rows = original_of(data_files, masters)
    view, held = image_view(rows, **tables)
    rep = report(rows, view, held, phase, masters)
    for kind, c in rep['counts'].items():
        if c['facets_compared']:
            log('  lock parity %s: %s %d placed (%s), %d differ%s' % (
                phase, kind, c['placed'], ', '.join('%s %d' % kv for kv in c['by_master'].items()),
                c['objects_differing'], (': ' + ', '.join('%s %d' % kv for kv in c['differences'].items()))
                if c['differences'] else ''))
    log('  lock parity %s: %.1f s' % (phase, time.monotonic() - began))
    diffs = rep['differences']
    problems = [describe(d) for d in diffs[:show]]
    if len(diffs) > show:
        problems.append('%d more differences (python3 tools/lock_parity.py --run RUN --phase %s lists them all)'
                        % (len(diffs) - show, phase))
    return problems


# ------------------------------------------------------------------------------------------------------- the build check
def _state(run):
    path = Path(run) / 'build-state.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}


def _inputs(context, run):
    """(data files, masters) of the build: the context's, else the run's build-state.json, else the environment."""
    from mwad.masters import selected_masters
    state = _state(run) if run else {}
    data = context.data_files or state.get('data_files')
    masters = list(context.masters or ()) or ((state.get('expansion_layers') or {}).get('masters')) or \
        list(selected_masters())
    if not data:
        raise FileNotFoundError('no game data folder: neither the build options nor %s/build-state.json name one' % run)
    return Path(data), masters


def stored(context):
    """Phase stored: the focus, door-audio and image stages a build takes from an earlier run."""
    problems = []
    for stage in PHASE_STAGES:
        if stage not in context.steps:
            continue
        source = context.reused.get(stage)
        if source is None:
            context.log('  lock parity: %s is made by this build; checked the moment it has passed' % stage)
            continue
        data, masters = _inputs(context, source)
        problems += check(data, masters, tables_of(source, stage), stage, log=context.log)
    return problems


def after(context):
    """Phases after:focus, after:door-audio and after:image: the tables this build has just made."""
    stage = context.phase.split(':', 1)[1]
    data, masters = _inputs(context, context.run)
    return check(data, masters, tables_of(context.run, stage), stage, log=context.log)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--data-files', type=Path, required=True)
    ap.add_argument('--masters', default=None, help='comma list in load order (default: AMIWIND_MASTERS, else the base)')
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument('--run', type=Path, help='a build run folder')
    where.add_argument('--id1', type=Path, help='a built image\'s id1 folder')
    ap.add_argument('--phase', choices=PHASE_STAGES, default='image')
    ap.add_argument('--json', type=Path)
    ap.add_argument('--show', type=int, default=40)
    args = ap.parse_args(argv)
    from mwad.masters import selected_masters
    masters = selected_masters(args.masters)
    rows = original_of(args.data_files, masters)
    tables = tables_of(args.run, args.phase) if args.run else tables_of_id1(args.id1)
    phase = args.phase if args.run else 'image'
    view, held = image_view(rows, **tables)
    rep = report(rows, view, held, phase, masters)
    for kind, c in rep['counts'].items():
        print('%s: %d placed (%s); compared %s; %d differ%s' % (
            kind, c['placed'], ', '.join('%s %d' % kv for kv in c['by_master'].items()),
            ', '.join(c['facets_compared']) or 'nothing', c['objects_differing'],
            (': ' + ', '.join('%s %d' % kv for kv in c['differences'].items())) if c['differences'] else ''))
    for kind, c in rep['level_zero'].items():
        print('%s with a lock level of 0 in the data: %d (%s)' % (
            kind, sum(c.values()), ', '.join('%s %d' % kv for kv in c.items()) or '-'))
    for d in rep['differences'][:args.show]:
        print('  ' + describe(d))
    if len(rep['differences']) > args.show:
        print('  ... %d more' % (len(rep['differences']) - args.show))
    if args.json:
        args.json.write_text(json.dumps(rep, indent=1, default=list) + '\n', encoding='utf-8', newline='\n')
    print('lock parity: %d differences' % len(rep['differences']))
    return 1 if rep['differences'] else 0


if __name__ == '__main__':
    sys.exit(main())
