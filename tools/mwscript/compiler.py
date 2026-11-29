# SPDX-License-Identifier: GPL-3.0-only
"""Compile every script of the game data into one program (codegen.Program + per-script code)."""
from collections import Counter

from .codegen import (Program, ScriptCompiler, CompileError, SCRIPT_BROKEN, SCRIPT_START, SCRIPT_GLOBAL,
                      SCRIPT_HANDWRITTEN, SCRIPT_INERT, SCRIPT_DIALOGUE, SCRIPT_SHARED, EFFECT_OPS, effect_op)  # noqa: F401 (EFFECT_OPS: callers)
from .awms import CARRIED
from .functions import lookup
from .lexer import LexError
from .parser import Parser, ParseError

BIND_INTERIOR = 1        # the reference stands in an interior cell (cell = interior name string)
BIND_ACTOR = 2           # an NPC or creature: found in game by its aw_ref edict
BIND_EDICT = 4           # another kind the maps keep as an edict (doors, containers, activators with aw_ref)
# MWSCRIPT-INVENTORY-HITONME-62: an item held by a placed container, NPC or creature (OpenMW 0.51 mwworld/
# localscripts.cpp addCell: the scripts of the items in the active cells' containers and actors run, each on its item).
# Its row's reference is HELD_KEY(holder, n): bit 30 and the item's ordinal among the holder's scripted items in bits
# 24-29 above the holder's own reference, so the rows sort after every placed reference; the cell and position are
# the holder's. The engine attaches it while the holder's area is loaded and the holder still has the item.
BIND_HELD = 8
HELD_BIT = 0x40000000
HELD_PER_HOLDER = 64
# EXPANSION-SCRIPTS-NOT-ATTACHED-66 (v0.0.68): a placement in a district this build presents as exterior cells
# (MOURNHOLD-EXTERIOR-CELLS-66, program.presented: tools/presented_exterior.py build_places). The game data keeps a
# district as an interior cell, so its rows keep BIND_INTERIOR (the original runs every script of the cell while the
# player is in it: aw_mwvm.c active) and the cell's stable number; their position is the moved one, the place the
# presented world gives the placement (presented_exterior.moved_position). The engine attaches such a row without an
# entity on the district's outdoor frame at that place (aw_mwhost.c attach_map), where a room row is never attached
# outdoors: until v0.0.68 none of the 366 scripted objects of the five districts ran (sounds, the Temple courtyard's
# living and dead trees, the Plaza's attack rubble, Azura's statue).
BIND_PRESENTED = 16


def presented_spot(program, ref):
    """The moved position of reference REF (a binding's interior placement) when its cell is a district the build
    presents (program.presented), else None: a build without the presented districts binds every row as before."""
    places = getattr(program, 'presented', None)
    if not places or not ref['interior']:
        return None
    from presented_exterior import present_position
    found = present_position(places, ref['cell'], ref['position'])
    return None if found is None else found[1]


def held_key(holder, n):
    if not 0 < holder <= 0xFFFFFF or not 0 <= n < HELD_PER_HOLDER:
        raise ValueError('held item key out of range: %r %r' % (holder, n))
    return HELD_BIT | (n << 24) | holder


class Compiled:
    __slots__ = ('ident', 'name', 'master', 'code', 'flags', 'nlocals', 'calls', 'warnings', 'error', 'max_depth',
                 'source_bytes', 'original_bytes', 'ops', 'loops', 'notyet')


def handwritten_patterns(config=None):
    """The script name patterns the engine carries by hand today (config/mwscript.json 'handwritten')."""
    import json
    from pathlib import Path
    path = Path(config) if config else Path(__file__).resolve().parents[2] / 'config' / 'mwscript.json'
    if not path.is_file():
        return ()
    return tuple(p.casefold() for p in json.loads(path.read_text(encoding='utf-8'))['handwritten']['patterns'])


def compile_program(data, media=None, scripts=None, handwritten=None, rooms=None, presented=None):
    """(Program, [Compiled]) for every script of DATA (the winning record of each id), in table order.
    SCRIPTS: compile these records instead (one master's own records, for the per-master measurement).
    HANDWRITTEN: name patterns marked SCRIPT_HANDWRITTEN (None: config/mwscript.json).
    ROOMS: the room maps the player's PositionCell can load (rooms.room_table; None: the repo's own lists).
    PRESENTED: the districts the build presents as exterior cells and converts (tools/presented_exterior.py
    build_places; None or {}: none, every PositionCell as before)."""
    from fnmatch import fnmatchcase
    from .rooms import room_table
    patterns = handwritten_patterns() if handwritten is None else tuple(p.casefold() for p in handwritten)
    program = Program(data, media, scripts)
    program.rooms = room_table() if rooms is None else rooms
    program.presented = dict(presented or {})
    parsed = {}
    globals_ = {k: v[0] for k, v in data.globals.items()}
    if scripts is not None:
        # every script's locals, for member access into scripts outside this list
        for ident, s in data.scripts.items():
            program.script_locals[ident] = {n: v for n, v in Parser(s.text, globals_).locals.items()}
    # pass 1: parse everything, so member access can see every script's locals
    for ident, row in zip(program.scripts.index, program.scripts.rows):
        s = row['script']
        p = Parser(s.text, globals_)
        try:
            tree = p.script()
            parsed[ident] = (tree, p, None)
        except (ParseError, LexError) as error:
            parsed[ident] = (None, p, str(error))
        program.script_locals[ident] = {name: (letter, slot) for name, (letter, slot) in p.locals.items()}
    out = []
    starts = set(data.start_scripts)
    for index, (ident, row) in enumerate(zip(program.scripts.index, program.scripts.rows)):
        s = row['script']
        tree, p, error = parsed[ident]
        c = Compiled()
        c.ident, c.name, c.master = ident, s.id, s.master
        c.source_bytes, c.original_bytes = s.source_bytes, s.original_bytes
        c.warnings = list(p.warnings)
        c.nlocals = len(p.locals)
        c.error = error
        c.loops = 0
        if c.nlocals > 255:
            c.error = c.error or 'more than 255 locals'
        if c.error is None:
            sc = ScriptCompiler(program, ident, tree, program.script_locals[ident], c.warnings)
            try:
                c.code = sc.compile()
                c.flags, c.calls, c.max_depth, c.ops, c.loops = sc.flags, sc.calls, sc.e.max_depth, sc.e.ops, sc.loops
                c.notyet = sc.notyet_names
            except CompileError as e:
                c.error = str(e)
        if c.error is not None:
            c.code, c.flags, c.calls, c.max_depth, c.ops = b'\x00', SCRIPT_BROKEN, list(p.used), 0, [(0, 'END')]
            c.notyet = [n for n in p.used if not lookup(n).run]
        if row.get('dialogue'):
            c.flags |= SCRIPT_DIALOGUE
        if ident in starts:
            c.flags |= SCRIPT_START
        if any(fnmatchcase(ident, p) for p in patterns):
            c.flags |= SCRIPT_HANDWRITTEN
        out.append(c)
        row['compiled'] = c
    for row, c in zip(program.scripts.rows, out):
        if row.get('started'):
            c.flags |= SCRIPT_GLOBAL
    # inert scripts: no effect op, and no other script reads their values (GETM on an object or script running it)
    from .awms import decode
    read_by_others = set()
    for c in out:
        if c.error is not None:
            continue
        for _, name, args in decode(c.code):
            if name == 'GETM':
                obj = program.objects.rows[args[0]]
                if obj['script'] is not None:
                    read_by_others.add(obj['script'])
    dialogue_read = dialogue_read_slots(data, program)
    # MWSCRIPT-MEMBER-QUIET-READER-66: a script whose variables another script reads is SHARED: its own change of a
    # variable moves the engine's state generation, so a quiet reader wakes and sees it (the alternative, marking the
    # readers VOLATILE, would run them every frame; 9 object scripts of the masters read such a variable)
    for index in read_by_others:
        if out[index].error is None:
            out[index].flags |= SCRIPT_SHARED
    for index, c in enumerate(out):
        if c.error is None and index not in read_by_others and \
                not any(effect_op(name, args) or (name in ('SETL', 'SETLS') and args[0] in dialogue_read.get(c.ident, ()))
                        for _, name, args in decode(c.code)):
            c.flags |= SCRIPT_INERT
    return program, out


def dialogue_read_slots(data, program):
    """MWSCRIPT-INERT-SEEN-62: {script ident: {slot}} of the locals a dialogue filter reads (an INFO's Local or NotLocal
    condition, read from the speaker's attached script: engine aw_mwhost.c live_local), for the scripts an NPC or a
    creature record carries. A script that sets one is seen through what the speaker says (the Temple stewards'
    completedGraces, Baren Alen's land deed), so it is not inert."""
    names = getattr(data, 'dialogue_locals', None) or set()
    if not names:
        return {}
    speakers = {script for tag, script in data.bases.values() if tag in ('NPC_', 'CREA') and script}
    out = {}
    for ident in speakers:
        slots = {slot for name, (letter, slot) in program.script_locals.get(ident, {}).items()
                 if name.casefold() in names}
        if slots:
            out[ident] = slots
    return out


def bindings(program, compiled=None, addons=()):
    """The placed references that carry a script, sorted by reference number:
    [{'reference', 'script' (index), 'flags', 'cell' (x, y) or interior string index, 'position' (source units)}].
    COMPILED: leave out the references whose script is inert today (dead weight; back when it is compiled again).
    ADDONS: the add-on masters whose world the image carries (MWSCRIPT-ADDON-ATTACH-62, e.g. ('Tribunal.esm',)):
    their own placements are bound too, by their load-order key (gamedata.addon_key). The script stage gives the
    build's selected expansions (tools/prepare_mwscript.py bound_addons, EXPANSION-SCRIPTS-NOT-ATTACHED-66); none
    with the base game alone. A placement in a district the build presents as exterior cells (program.presented) is
    written at its moved place with BIND_PRESENTED (v0.0.68), so the engine attaches it on the district's frame."""
    rows = []
    wanted = {m.casefold() for m in addons}
    extra = [r for r in getattr(program.data, 'addon_references', []) if r['master'].casefold() in wanted]
    for ref in list(program.data.references) + extra:
        key = ref['script']
        if key not in program.scripts.index:
            continue
        if compiled is not None and compiled[program.scripts.index[key]].flags & SCRIPT_INERT:
            continue
        flags = 0
        if ref['interior']:
            flags |= BIND_INTERIOR
        if ref['type'] in ('NPC_', 'CREA'):
            flags |= BIND_ACTOR
        elif ref['type'] in ('DOOR', 'CONT', 'ACTI'):
            flags |= BIND_EDICT
        position = ref['position']
        moved = presented_spot(program, ref)
        if moved is not None:          # a presented district's placement: at its moved place (BIND_PRESENTED)
            flags |= BIND_PRESENTED
            position = moved
        rows.append({'reference': ref['reference'], 'script': program.scripts.index[key], 'flags': flags,
                     # an interior: its stable number, as the room map's worldspawn _aw_cell_int carries it
                     'cell': program.data.interior_numbers.get(ref['cell'].casefold(), 0) if ref['interior']
                     else tuple(ref['cell']),
                     'position': [int(round(v)) for v in position], 'id': ref['id'], 'type': ref['type']})
    rows.extend(held_bindings(program, compiled, addons))
    rows.sort(key=lambda r: r['reference'])
    seen = set()
    unique = []
    for r in rows:
        if r['reference'] in seen:
            continue
        seen.add(r['reference'])
        unique.append(r)
    return unique


def held_bindings(program, compiled=None, addons=()):
    """BIND_HELD rows (MWSCRIPT-INVENTORY-HITONME-62): one per placed Morrowind.esm container, NPC or creature and each
    distinct carryable item of its record (NPCO) whose record names a compiled script that is not inert, in the
    record's order; the holder's cell and position. A levelled item list in a holder names no item record: none.
    ADDONS (EXPANSION-HELD-ITEMS-66, v0.0.67): the add-on masters whose own holders are read too (gamedata
    addon_holder_refs, keyed by load order), as bindings binds their placements; what a holder holds is its record's
    final NPCO list (the last master's record wins), for Morrowind.esm's holders as for the add-ons'."""
    data = program.data
    holdings = getattr(data, 'holdings', None) or {}
    wanted = {m.casefold() for m in addons}
    holders = list(getattr(data, 'holder_refs', None) or ()) + [
        r for r in getattr(data, 'addon_holder_refs', None) or () if r['master'].casefold() in wanted]
    rows = []
    for ref in holders:
        items, seen = [], set()
        for item in holdings.get(ref['id'], ()):
            tag, script = data.bases.get(item, (None, ''))
            if tag not in CARRIED or not script or script not in program.scripts.index or (item, script) in seen:
                continue
            index = program.scripts.index[script]
            if compiled is not None and compiled[index].flags & SCRIPT_INERT:
                continue
            seen.add((item, script))
            items.append((item, index))
        if not 0 < ref['reference'] <= 0xFFFFFF:
            continue
        moved = presented_spot(program, ref)   # a holder in a presented district: its moved place (BIND_PRESENTED)
        for n, (item, index) in enumerate(items[:HELD_PER_HOLDER]):
            flags = BIND_HELD | (BIND_INTERIOR if ref['interior'] else 0) | \
                (BIND_ACTOR if ref['type'] in ('NPC_', 'CREA') else BIND_EDICT) | \
                (BIND_PRESENTED if moved is not None else 0)
            rows.append({'reference': held_key(ref['reference'], n), 'script': index, 'flags': flags,
                         'cell': data.interior_numbers.get(ref['cell'].casefold(), 0) if ref['interior']
                         else tuple(ref['cell']),
                         'position': [int(round(v)) for v in (ref['position'] if moved is None else moved)],
                         'id': item, 'type': 'HELD', 'holder': ref['reference']})
    return rows


LIGHT_OFF_DEFAULT = 0x20   # LHDT flags: off by default (OpenMW ESM::Light::OffDefault)


def light_sound_order(row):
    """The LSND rows' order (awms.py): every outdoor row (an exterior cell's, a presented district's) first, then the
    rooms' by their stable number; within a group by reference."""
    room = bool(row['flags'] & BIND_INTERIOR) and not row['flags'] & BIND_PRESENTED
    return (1 if room else 0, row['cell'] if room else 0, row['reference'])


def light_sounds(program, addons=()):
    """SOUND-MARKERS-58 (v0.0.70; rule from OpenMW 0.53 apps/openmw/mwclass/light.cpp Light::insertObject: a placed
    light whose record names a sound and is not off by default plays that sound looped at its place, at volume 1):
    one row per such placement of Morrowind.esm and of the ADDONS whose world the image carries (as bindings binds
    them), [{'reference', 'sound' (the SNDS row, interned here), 'flags' (BIND_INTERIOR, BIND_PRESENTED), 'cell' (the
    room's stable number, or (x, y)), 'position' (source units), 'id'}] in light_sound_order. A light whose sound has
    no converted file is left out (the media catalogue's reason is in the stage report's unmapped uses).
    Returns (rows, counts)."""
    data = program.data
    sounds = getattr(data, 'light_sounds', None) or {}
    wanted = {m.casefold() for m in addons}
    placed = list(getattr(data, '_placed_mw', ()) or ()) + [
        r for r in getattr(data, '_placed_addon', ()) or () if r['master'].casefold() in wanted]
    rows, counts = [], Counter()
    for ref in placed:
        light = sounds.get(ref['id'].casefold())
        if light is None:
            continue
        sound_id, flags_light = light
        if flags_light & LIGHT_OFF_DEFAULT:
            counts['off_by_default'] += 1
            continue
        index = program.sound(sound_id, '(the light %s)' % ref['id'])
        if not program.sounds.rows[index].get('resolved'):
            counts['sound_not_mapped'] += 1
            continue
        flags = BIND_INTERIOR if ref['interior'] else 0
        position = ref['position']
        moved = presented_spot(program, ref)
        if moved is not None:
            flags |= BIND_PRESENTED
            position = moved
        rows.append({'reference': ref['reference'], 'sound': index, 'flags': flags,
                     'cell': data.interior_numbers.get(ref['cell'].casefold(), 0) if ref['interior']
                     else tuple(ref['cell']),
                     'position': [int(round(v)) for v in position], 'id': ref['id']})
        counts['rooms' if ref['interior'] and moved is None else 'outdoors'] += 1
    rows.sort(key=light_sound_order)
    return rows, dict(counts)


def usage(compiled):
    """Counter of function names over every compiled script (each use counted)."""
    total = Counter()
    for c in compiled:
        total.update(c.calls)
    return total


def groups_of(c):
    return {lookup(name).group for name in set(c.calls)}
