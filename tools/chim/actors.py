# SPDX-License-Identifier: GPL-3.0-only
"""The CHIM actor table (EXPERIMENTAL, build option --chim-actor-table on, default off): every exterior NPC and
creature reference of the game data in one island-wide table outside the frames, for the type 1 window's actors
(engine aw_actors.c with "chim actors table 1"; docs/chim/WORLD_FORMAT.md "Actor table (experimental)").

Until now an exterior actor existed only as an entity of a town frame map (the resident stage places a town's
residents); the region frames place none (CHIM-EXTERIOR-ACTORS-MISSING-46: 93 of 566 exterior NPC references,
0 of 5,415 creature references). The table lists them all, keyed by the game's reference number:

- a record per reference (24 bytes, big-endian): u32 key (the reference number & 0xFFFFFF: the save key rule of the
  template, a large-model cut index never reaches an actor), u16 base, u16 flags, f32 origin x, y, z in the local
  units of the reference's own cell (Quake units, the cell centre at 0, 0: the frame-local units of that cell's
  region frame, so a region frame joining the window places it as its own frame map would), f32 yaw in degrees
  (Quake angles[1]). Flags: bit 0 the origin is the builder's baked ground point (the engine sets aw_ground_baked
  to it and aw_ground_valid 1, as a frame map row says), bit 1 the record comes from a built actor row (its
  position and base as the frame map places it), else from the game data (position of the reference);
- a base per base record (12 bytes): u32 offset of its entity text in the text block, u16 text bytes (0: no actor
  model in this build, so the engine cannot spawn it), u16 kind (0 NPC, 1 creature, 2 levelled creature list,
  3 a dead resident: aw_corpse), u32 FNV-1a of the base record's id (lower case);
- a cell directory (16 bytes per exterior cell with actors, cells in order of their 4 x 4-cell page, then x, y):
  i16 cell x, i16 cell y, u32 first record, u32 records, u32 0; a cell's records are contiguous;
- the base entity text: the key/value pairs of the built actor row without the per-placement fields (origin,
  angles, aw_ref, aw_ground_baked, aw_ground_valid, aw_authored_origin, aw_authored_z), ASCII, each base's text
  ending in a newline; the engine parses it with ED_ParseEdict and sets the per-placement fields from the record.

Header (48 bytes): 'ACT1', u16 0, u16 1 (table version), u32 48, u32 cells, u32 cells offset, u32 records,
u32 records offset, u32 bases, u32 bases offset, u32 text offset, u32 file bytes, u32 0.

Version 3 (what write_table writes when an exterior reference has an instance scale, as the game data has: 5) is
version 2 plus a scale section after the lists (build_table SCALES).

Version 2 (what write_table writes since v0.0.47; build_table without LISTS still writes version 1 byte for byte)
adds the levelled creature lists, so the engine resolves a levelled reference when its cell joins, with the game's
rules (levelled_pick below; behaviour read from OpenMW 0.51 apps/openmw/mwmechanics/levelledlist.cpp and
mwclass/creaturelevlist.cpp, own implementation): the header's last u32 is the offset of the list section; a
levelled reference's base (kind 2) has no text and its u32 offset is the index of its list; every creature a used
list can give (at any level) has a creature base (kind 1) of its own. List section: u32 lists, then per list 8 bytes
(u32 first entry, u16 entries, u8 chance none 0-100, u8 flags: bit 0 "calculate from all levels <= the player's"),
then the entries, 4 bytes each in the record's order (u16 level, u16 target: a base index, or 0x8000 | list index
for a list inside a list). A creature base has text when a creature model library names its model
(tools/creature_library.py, LIBRARY {creature id: base text}); without one, a levelled reference resolves to a
creature the engine counts as "without a model".

The creatures placed directly in rooms (v0.0.62, TOMB-NO-CREATURES-61) use the same section: after the real lists,
each creature a room places (room_placed_creatures) has a list of one entry (placed_lists: that creature at level 1,
no chance of nothing), so the room map's 'aw_levelled' entity of the reference (tools/room_levelled.py) spawns it
with the engine's levelled path, without a change to the engine or the format.

What it does not do: only actors whose model a build made (the resident stage: today the town residents; with a
creature library, the creatures it baked) have base text; every other NPC is in the table without a model, and the
engine counts it as not spawnable. Nothing here is reached by a default build.
"""
# v0.0.76 (SOL-ACTORS-860-DEFERRED-76), to the list section above: every person a used list can give has an NPC base
# (kind 0) of its own, as every creature has a creature base (build_table PEOPLE): Bloodmoon's reaver, smuggler,
# berserker, fryse hag and wilderness werewolf lists, Tribunal's Dark Brotherhood assassins and the vampires' cattle
# name people, and the original places whatever record the roll gives (OpenMW 0.51 mwmechanics/levelledlist.cpp
# getLevelledItem returns any record that is not a list, mwclass/creaturelevlist.cpp places it); before, such an entry
# gave nothing. A target 0xFFFF is an entry that names no record of the game data, which gives nothing in the original
# too. A creature or NPC base has text when the actor library names its model (tools/actor_library.py); without one the
# engine counts the pick "without a model". The note is a comment, not the docstring: the docstring is part of this
# module's import unit, and every stage that imports the module would be keyed again by it (tools/build_cache.py).
import re
import struct
from pathlib import Path

MAGIC = b'ACT1'
VERSION = 1                      # build_table without levelled lists
VERSION_LISTS = 2                # with them
VERSION_SCALES = 3               # with them and the instance scales (write_table when a reference is scaled)
SCALE = struct.Struct('>If')                    # 8 bytes: record index, scale
HEADER = struct.Struct('>4sHHIIIIIIIIII')       # 48 bytes
CELL = struct.Struct('>hhIII')                  # 16 bytes
RECORD = struct.Struct('>IHHffff')              # 24 bytes
BASE = struct.Struct('>IHHI')                   # 12 bytes
LIST = struct.Struct('>IHBB')                   # 8 bytes
ENTRY = struct.Struct('>HH')                    # 4 bytes
NESTED = 0x8000                                 # entry target: a list, not a base
ALL_LEVELS = 1                                  # creature list flag: calculate from all levels <= the player's
FLAG_BAKED, FLAG_BUILT = 1, 2
FLAG_SCALED_MODEL = 4            # the base's model is baked at the record's scale: the engine draws it at 1
KINDS = {'NPC_': 0, 'CREA': 1, 'LEVC': 2, 'corpse': 3}
KEY_MASK = 0xFFFFFF
CELL_UNITS = 8192.0              # Morrowind units per exterior cell
LOCAL = 0.25                     # Quake units per Morrowind unit
PAGE = 4                         # cells per page side (the file's order)
SETTING = 'chim_actor_table'
MODES = ('off', 'on')
INSTANCE_FIELDS = ('origin', 'angles', 'aw_ref', 'aw_ground_baked', 'aw_ground_valid', 'aw_authored_origin',
                   'aw_authored_z')
ACTOR_CLASSES = ('aw_npc', 'aw_corpse')
ENTITY = re.compile(rb'\{([^{}]*)\}')
FIELD = re.compile(rb'"([^"]*)"\s+"([^"]*)"')
FILE_NAME = 'chim-actors.cca'    # in maps/, beside the frame maps


def fnv(text):
    h = 2166136261
    for b in text.lower().encode('cp1252', 'replace'):
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def F32(x):
    return struct.unpack('>f', struct.pack('>f', float(x)))[0]


def cell_centre(cell):
    return ((cell[0] + 0.5) * CELL_UNITS, (cell[1] + 0.5) * CELL_UNITS)


# ---------------------------------------------------------------- game data

def exterior_actors(master):
    """[(number, base id, record type, cell (x, y), position, rotation)] of every non-deleted NPC_, CREA and LEVC
    reference placed in an exterior cell of the master's bytes (the entity tracker's census rule)."""
    from mwad.audit import cell_data, records, string, subrecords
    types, cells = {}, []
    for tag, flags, payload in records(master):
        if flags & 0x20:
            continue
        if tag == 'CELL':
            cells.append(cell_data(list(subrecords(payload))))
        elif tag in ('NPC_', 'CREA', 'LEVC'):
            fields = dict(subrecords(payload))
            if 'NAME' in fields and 'DELE' not in fields:
                types[string(fields['NAME']).casefold()] = tag
    out = []
    for cell in cells:
        if cell['flags'] & 1:
            continue
        for ref in cell['refs']:
            tag = types.get(ref.get('id', '').casefold())
            if ref.get('deleted') or tag is None or 'position' not in ref:
                continue
            out.append((ref['number'], ref['id'], tag, (cell['x'], cell['y']), tuple(ref['position']),
                        tuple(ref.get('rotation_radians', (0.0, 0.0, 0.0)))))
    return out


# ---------------------------------------------------------------- levelled creature lists

def levelled_lists(master):
    """{list id (lower case): (flags, chance none, [(entry id lower case, level)])} of every non-deleted LEVC record of
    the master's bytes, entries in the record's order (CNAM, INTV pairs)."""
    from mwad.audit import records, string, subrecords
    out = {}
    for tag, flags, payload in records(master):
        if tag != 'LEVC' or flags & 0x20:
            continue
        fields = list(subrecords(payload))
        names = [d for t, d in fields if t == 'NAME']
        if not names or any(t == 'DELE' for t, _ in fields):
            continue
        data = next((d for t, d in fields if t == 'DATA'), b'\0\0\0\0')
        chance = next((d for t, d in fields if t == 'NNAM'), b'\0')
        entries, pending = [], None
        for t, d in fields:
            if t == 'CNAM':
                pending = string(d, errors='replace').casefold()
            elif t == 'INTV' and pending is not None:
                entries.append((pending, struct.unpack('<H', d[:2])[0]))
                pending = None
        out[string(names[0], errors='replace').casefold()] = (struct.unpack('<I', data[:4])[0], min(chance[0], 100),
                                                              entries)
    return out


def record_ids(master, kind):
    """The ids (lower case) of every non-deleted record of type KIND ('CREA', 'NPC_') of the master's bytes."""
    from mwad.audit import records, string, subrecords
    out = set()
    for tag, flags, payload in records(master):
        if tag == kind and not flags & 0x20:
            fields = list(subrecords(payload))
            name = next((d for t, d in fields if t == 'NAME'), None)
            if name is not None and not any(t == 'DELE' for t, _ in fields):
                out.add(string(name, errors='replace').casefold())
    return out


def creature_ids(master):
    """The ids (lower case) of every non-deleted CREA record of the master's bytes."""
    return record_ids(master, 'CREA')


def npc_ids(master):
    """The ids (lower case) of every non-deleted NPC_ record of the master's bytes: the people a levelled creature list
    may name (v0.0.76, SOL-ACTORS-860-DEFERRED-76; build_table PEOPLE)."""
    return record_ids(master, 'NPC_')


SCRIPT_PLACE = re.compile(r'(?i)\bplace(?:atpc|atme|itemcell|item)\b[\s,]+("[^"]+"|[^\s,"]+)')


def script_placed_actors(master):
    """{'NPC_': [ids], 'CREA': [ids]} (lower case, sorted): the NPC and creature records of the master that a
    PlaceAtPC, PlaceAtMe, PlaceItem or PlaceItemCell of its scripts or dialogue results names (v0.0.62,
    MWSCRIPT-GAP-FUNCTIONS-62). The actor library makes their models and the actor table gives each a base of its own,
    so the engine can make one even when no reference of the record is placed (aw_mwhost.c placed_text, the base text:
    BILL_MT_WritNavil's PlaceAtPC of Ranes Ienith). The same text scan as the compiler's place rows."""
    from mwad.audit import records, string, subrecords
    named, kinds = set(), {}
    for tag, flags, payload in records(master):
        if flags & 0x20:
            continue
        fields = list(subrecords(payload))
        if tag in ('NPC_', 'CREA'):
            name = next((d for t, d in fields if t == 'NAME'), None)
            if name is not None and not any(t == 'DELE' for t, _ in fields):
                kinds[string(name, errors='replace').casefold()] = tag
        elif tag in ('SCPT', 'INFO'):
            for t, d in fields:
                if t in ('SCTX', 'BNAM'):
                    for line in string(d, errors='replace').splitlines():
                        for m in SCRIPT_PLACE.finditer(line.split(';', 1)[0]):
                            named.add(m.group(1).strip('"').casefold())
    out = {'NPC_': [], 'CREA': []}
    for ident in sorted(named):
        if ident in kinds:
            out[kinds[ident]].append(ident)
    return out


def named_lists(master):
    """The levelled creature lists (lower case, sorted) the engine rolls by their id (v0.0.67): every region's sleep list
    (REGN BNAM: the creature a wilderness rest that is cut short brings, REST-CUT-NO-CREATURE-67; OpenMW 0.51
    waitdialog.cpp onWaitingInterrupted, worldimp.cpp spawnRandomCreature) and every list a PlaceAtPC, PlaceAtMe,
    PlaceItem or PlaceItemCell of the scripts or dialogue results names (Tribunal's fab_cent_fight_watch places
    in_dwe_all_tribunal, MWSCRIPT-PLACE-OTHER-KINDS-62; OpenMW mwclass/creaturelevlist.cpp: a placed list gives one
    creature of the list at the player's level). The same text scan as script_placed_actors, kept apart from it so the
    actor library's stage (which reads that one) keeps its key."""
    from mwad.audit import records, string, subrecords
    named, levc = set(), set()
    for tag, flags, payload in records(master):
        if flags & 0x20:
            continue
        fields = list(subrecords(payload))
        if tag == 'LEVC':
            name = next((d for t, d in fields if t == 'NAME'), None)
            if name is not None and not any(t == 'DELE' for t, _ in fields):
                levc.add(string(name, errors='replace').casefold())
        elif tag == 'REGN':
            named.update(string(d, errors='replace').casefold() for t, d in fields if t == 'BNAM' and d.strip(b'\0'))
        elif tag in ('SCPT', 'INFO'):
            for t, d in fields:
                if t in ('SCTX', 'BNAM'):
                    for line in string(d, errors='replace').splitlines():
                        for m in SCRIPT_PLACE.finditer(line.split(';', 1)[0]):
                            named.add(m.group(1).strip('"').casefold())
    return sorted(named & levc)


def used_lists(lists, roots):
    """The lists ROOTS reach, themselves and every list inside them, sorted (the table's list order)."""
    seen, todo = set(), [r for r in roots if r in lists]
    while todo:
        lid = todo.pop()
        if lid in seen:
            continue
        seen.add(lid)
        todo.extend(e for e, _ in lists[lid][2] if e in lists and e not in seen)
    return sorted(seen)


def rng_seed(key, seed=0):
    """The roll state of a reference (the engine's ChimActors_RollSeed): its key and the session seed."""
    x = ((key ^ seed) * 2654435761) & 0xFFFFFFFF
    return x or 0x9E3779B9


def rng_next(state):
    """xorshift32 (the engine's ChimActors_Rand): (new state, value)."""
    x = state
    x ^= (x << 13) & 0xFFFFFFFF
    x ^= x >> 17
    x ^= (x << 5) & 0xFFFFFFFF
    return x, x


PICK_NONE = -1
MAX_DEPTH = 8


def levelled_pick(table_lists, index, level, state, depth=0):
    """(base index or PICK_NONE, new state): one roll of list INDEX of a table's list section (read_lists) at player
    LEVEL, as the engine's ChimActors_LevelledPick does. The rule (read from OpenMW 0.51 getLevelledItem, our own
    implementation): chance none first (a roll 0-99 below it gives nothing); the candidates are every entry at or
    below the level when the list calculates from all levels, else only the entries at the highest level at or
    below it; none = nothing; one candidate picked uniformly; a list picked is rolled again at the same level
    (at most MAX_DEPTH deep); an entry naming no record gives nothing."""
    chance, flags, entries = table_lists[index]
    state, v = rng_next(state)
    if v % 100 < chance:
        return PICK_NONE, state
    if flags & ALL_LEVELS:
        cands = [t for lv, t in entries if lv <= level]
    else:
        top = max((lv for lv, _ in entries if lv <= level), default=None)
        cands = [t for lv, t in entries if lv == top]
    if not cands:
        return PICK_NONE, state
    state, v = rng_next(state)
    target = cands[v % len(cands)]
    if target == 0xFFFF:
        return PICK_NONE, state
    if target & NESTED:
        if depth + 1 >= MAX_DEPTH:
            return PICK_NONE, state
        return levelled_pick(table_lists, target & 0x7FFF, level, state, depth + 1)
    return target, state


def levelled_distribution(table_lists, index, level, p=1.0, out=None, depth=0):
    """{base index or PICK_NONE: probability} of one roll (the exact form of levelled_pick)."""
    out = {} if out is None else out
    chance, flags, entries = table_lists[index]
    if flags & ALL_LEVELS:
        cands = [t for lv, t in entries if lv <= level]
    else:
        top = max((lv for lv, _ in entries if lv <= level), default=None)
        cands = [t for lv, t in entries if lv == top]
    some = p * (100 - chance) / 100.0 if cands else 0.0
    out[PICK_NONE] = out.get(PICK_NONE, 0.0) + p - some
    for t in cands:
        q = some / len(cands)
        if t == 0xFFFF or (t & NESTED and depth + 1 >= MAX_DEPTH):
            out[PICK_NONE] += q
        elif t & NESTED:
            levelled_distribution(table_lists, t & 0x7FFF, level, q, out, depth + 1)
        else:
            out[t] = out.get(t, 0.0) + q
    return out


# ---------------------------------------------------------------- built rows

def entity_rows(text):
    """[{key: value}] of a map's entity text (bytes)."""
    return [{k.decode('latin1'): v.decode('latin1') for k, v in FIELD.findall(m)} for m in ENTITY.findall(text)]


def map_entities(path):
    """Entity rows of a BSP29 or .chim frame map file (lump 0)."""
    data = Path(path).read_bytes()
    offset, length = struct.unpack_from('<ii', data, 4)
    return entity_rows(data[offset:offset + length])


def built_actors(maps, frame_centres):
    """{reference number: (base id, base text, cell, cell-local origin, yaw, baked, kind)} of every actor row
    (aw_npc, aw_corpse) of the frame maps under MAPS whose worldspawn names a CHIM frame (_chim_frame). The row's
    frame-local origin is moved to its cell's local units: + (frame centre - cell centre) x 0.25.
    frame_centres: {frame cell: frame centre in Morrowind units} (the CHIM world's frame files). Intro roles are
    left out (the opening's own actors, not world state)."""
    out = {}
    from map_files import frame_maps
    # the frame maps by their key, whatever their extension; a CHIM room map (an interior: its residents are not
    # exterior actors) is not one (IMAGE-ROOM-MAPS-LATE-PASSES-48 sweep)
    for path in frame_maps(maps):
        rows = map_entities(path)
        world = next((r for r in rows if r.get('classname') == 'worldspawn'), {})
        if '_chim_frame' not in world:
            continue
        fcell = tuple(int(v) for v in world['_chim_frame'].split())
        centre = frame_centres.get(fcell, cell_centre(fcell))
        for r in rows:
            if r.get('classname') not in ACTOR_CLASSES or not r.get('aw_ref') or \
                    float(r.get('aw_intro_role', 0) or 0):
                continue
            number = int(float(r['aw_ref']))
            o = [float(v) for v in r['origin'].split()]
            world_xy = (centre[0] + o[0] / LOCAL, centre[1] + o[1] / LOCAL)
            cell = (int(world_xy[0] // CELL_UNITS), int(world_xy[1] // CELL_UNITS))
            cc = cell_centre(cell)
            shift = ((centre[0] - cc[0]) * LOCAL, (centre[1] - cc[1]) * LOCAL)
            local = (F32(o[0] + shift[0]), F32(o[1] + shift[1]), F32(o[2]))
            baked = r.get('aw_ground_valid') == '1' and 'aw_ground_baked' in r and \
                [float(v) for v in r['aw_ground_baked'].split()] == o
            yaw = float(r.get('angles', '0 0 0').split()[1]) if 'angles' in r else float(r.get('angle', 0) or 0)
            text = ''.join('"%s" "%s"\n' % (k, v) for k, v in r.items() if k not in INSTANCE_FIELDS)
            out[number] = (r.get('aw_source_id', ''), text, cell, local, F32(yaw), baked,
                           'corpse' if r['classname'] == 'aw_corpse' else None)
    return out


# ---------------------------------------------------------------- the table

def scale_key(ident, scale):
    """The library key of a creature at an instance scale ('id' at 1, else 'id@S' with S to 4 decimals)."""
    return ident if abs(scale - 1.0) < 1e-4 else '%s@%.4f' % (ident, scale)


def room_levelled_roots(master):
    """The levelled creature list ids (lower case) placed in the master's interior cells: the rooms' wild creatures
    (1,270 references of 58 lists in Morrowind.esm). The actor table carries their lists too, so a room's
    'aw_levelled' entity is rolled by the engine as an exterior one is (aw_actors.c)."""
    return room_references(master)['LEVC']


def room_references(master):
    """{'LEVC': [list ids], 'CREA': [creature ids]} (lower case, sorted) of the non-deleted levelled creature and
    creature references of the master's interior cells: one pass over the master for room_levelled_roots and
    room_placed_creatures (master_tables needs both)."""
    from mwad.audit import cell_data, records, string, subrecords
    tags, rooms = {}, []
    for tag, flags, payload in records(master):
        if flags & 0x20:
            continue
        if tag == 'CELL':
            cell = cell_data(list(subrecords(payload)))
            if cell['flags'] & 1:
                rooms.append(cell)
        elif tag in ('LEVC', 'CREA'):
            fields = dict(subrecords(payload))
            if 'NAME' in fields and 'DELE' not in fields:
                tags[string(fields['NAME']).casefold()] = tag
    out = {'LEVC': set(), 'CREA': set()}
    for c in rooms:
        for r in c['refs']:
            ident = r.get('id', '').casefold()
            if not r.get('deleted') and ident in tags:
                out[tags[ident]].add(ident)
    return {k: sorted(v) for k, v in out.items()}


PLACED = 'placed'               # the key of a placed room creature's one-entry list: (PLACED, creature id)
PLACED_ENV = 'AMIWIND_ROOM_PLACED'      # tools/room_levelled.py --room-placed-creatures (off: no placed lists)


def room_placed_creatures(master, exclude=None, references=None):
    """The creature ids (lower case, sorted) placed directly in the master's interior cells (the rooms' tombs, caves
    and strongholds: 530 references of 178 records in Morrowind.esm), without EXCLUDE (default: the creatures the
    resident stage bakes itself, config/interior_creatures.json: Vivec, Dagoth Ur and the Heart). The actor table
    gives each one a list of its own (placed_lists), so a room's 'aw_levelled' entity spawns it as the table spawns a
    levelled pick (TOMB-NO-CREATURES-61). Empty with --room-placed-creatures off (AMIWIND_ROOM_PLACED=off: the rooms
    before v0.0.62). REFERENCES: room_references(master), when worked out already."""
    import os
    if os.environ.get(PLACED_ENV, '').strip() == 'off':
        return []
    if exclude is None:
        from creature_residents import listed
        exclude = set(listed())
    exclude = {e.casefold() for e in exclude}
    return [i for i in (references or room_references(master))['CREA'] if i not in exclude]


def placed_lists(placed):
    """{(PLACED, id): list} of PLACED creature ids: a list of one entry (the creature at level 1, every level counted,
    no chance of nothing), so the engine's levelled roll always gives that creature, keeps it under the reference
    (the change list's pick) and respawns it only as the game respawns a placed creature (its record's Respawn flag;
    a levelled reference's rule does not apply: the reference identity table names it a creature's)."""
    return {(PLACED, i): (ALL_LEVELS, 0, [(i, 1)]) for i in placed}


def with_placed(lists, placed=()):
    """LISTS with the placed lists of PLACED added (the lists build_table and the actor library read)."""
    out = dict(lists)
    out.update(placed_lists(placed))
    return out


# ---------------------------------------------------------------- summoned creatures (v0.0.62, SUMMONED-CREATURES-62)
# The summoning effects (magic effect number: the game setting naming the creature it calls up), the rule of OpenMW
# 0.51 apps/openmw/mwmechanics/summoning.cpp (the summoned creature's id is read from the effect's setting); the
# expansions' effects are listed too and are used only when a master read names their setting.
SUMMON_EFFECTS = {102: 'sMagicScampID', 103: 'sMagicClannfearID', 104: 'sMagicDaedrothID', 105: 'sMagicDremoraID',
                  106: 'sMagicAncestralGhostID', 107: 'sMagicSkeletalMinionID', 108: 'sMagicLeastBonewalkerID',
                  109: 'sMagicGreaterBonewalkerID', 110: 'sMagicBonelordID', 111: 'sMagicWingedTwilightID',
                  112: 'sMagicHungerID', 113: 'sMagicGoldenSaintID', 114: 'sMagicFlameAtronachID',
                  115: 'sMagicFrostAtronachID', 116: 'sMagicStormAtronachID', 134: 'sMagicCenturionSphereID',
                  137: 'sMagicFabricantID', 138: 'sMagicWolfID', 139: 'sMagicBearID', 140: 'sMagicBonewolfID',
                  141: 'sMagicCreature04ID', 142: 'sMagicCreature05ID'}
SUMMONS_FILE = 'chim-summons.txt'   # in maps/, beside the table: "<effect number> <creature id>" a line


def summoned_creatures(master):
    """{effect number: creature id (lower case)} of the summoning settings the master's GMSTs name (SUMMON_EFFECTS)."""
    from mwad.audit import records, string, subrecords
    names = {v.casefold(): k for k, v in SUMMON_EFFECTS.items()}
    out = {}
    for tag, flags, payload in records(master):
        if tag != 'GMST' or flags & 0x20:
            continue
        fields = dict(subrecords(payload))
        if 'NAME' in fields and 'STRV' in fields:
            effect = names.get(string(fields['NAME']).casefold())
            ident = string(fields['STRV']).strip().casefold()
            if effect is not None and ident:
                out[effect] = ident
    return dict(sorted(out.items()))


def summons_text(summoned, creatures):
    """The summons file: one line per summoning effect whose creature is a creature record of the masters (an id may
    hold spaces: 'golden saint_summon'; the engine reads the rest of the line)."""
    return ''.join('%d %s\n' % (e, i) for e, i in sorted(summoned.items())
                   if i in creatures and i == i.strip() and all(32 <= ord(c) < 127 for c in i))


def table_list_order(lists, refs, room_roots=(), placed=()):
    """The table's levelled lists in order: every list the exterior references and the rooms' ROOM_ROOTS reach
    (used_lists, sorted), then a list of one per creature placed in a room (PLACED: room_placed_creatures; keys
    (PLACED, id), sorted), after the real lists, so their indices and the bases they give stay as before. One
    function for the table and the room stage, so an 'aw_levelled' entity's list index is the table's."""
    roots = {b.casefold() for _, b, t, *_ in refs if t == 'LEVC'} | {r.casefold() for r in room_roots}
    return used_lists(lists, roots) + [(PLACED, i) for i in sorted({p.casefold() for p in placed})]


def build_table(refs, built=None, lists=None, creatures=None, library=None, scales=None, room_roots=(), placed=(),
                script_placed=(), summoned=(), named=(), people=()):
    """(table bytes, report) from exterior_actors' rows and built_actors' rows (keyed by reference number).

    Without LISTS: version 1, as before. With LISTS (levelled_lists of the master) and CREATURES (creature_ids):
    version 2 with the levelled creature lists the exterior uses; LIBRARY {record id: base text} gives the creature
    and NPC bases (direct references without a built row and the creatures the lists can give) their entity text
    (the actor library stage: tools/actor_library.py install).
    SCALES {reference number: instance scale} (exterior_scales; version 2 only): when a reference has a scale other
    than 1 the table is version 3: a scale section after the lists (u32 count, then per scaled record u32 record
    index and f32 scale, by record index); a scaled creature reference takes its library text at that scale (key
    'id@S', scale_key) when the library has it, and a scaled levelled reference a copy of its list whose creatures
    take their texts at that scale (the original scales the creature a list gives by the list reference's scale:
    OpenMW mwclass/creaturelevlist.cpp).
    PLACED (room_placed_creatures; version 2 only): the creatures placed in rooms, each a list of one after the real
    lists (placed_lists), so a room's 'aw_levelled' entity spawns it; its creature base takes its library text.
    NAMED (named_lists; version 2 only, v0.0.67): the lists the engine rolls by their id (a region's sleep list, a list
    a script places): the ones not in the table yet come after every other list (so the indices before them stay), and
    each named list gets a levelled base of its own at the end of the bases, with the list's id hash and its index (the
    engine takes the last levelled base of an id: aw_actors.c AW_ActorsLevelledText).
    PEOPLE (npc_ids; version 2 only, v0.0.76, SOL-ACTORS-860-DEFERRED-76): the NPC records of the master; a list entry
    naming one gets an NPC base (kind 0) with its library text, as a creature entry gets a creature base: the original
    places whatever record a levelled creature list gives, a person included (OpenMW 0.51
    mwmechanics/levelledlist.cpp getLevelledItem, mwclass/creaturelevlist.cpp). Before, such an entry gave nothing, so
    Bloodmoon's reaver, smuggler and wilderness werewolf points and the berserkers and fryse hags of its _60 lists
    never gave anyone. Only an entry naming no record gives nothing (getLevelledItem: "ignoring nonexistent item")."""
    built = built or {}
    library = {k.casefold(): v for k, v in (library or {}).items()}
    v2 = lists is not None
    creatures = set(creatures or ())
    people = set(people or ()) - creatures if v2 else set()
    scaled = {n: round(float(sc), 4) for n, sc in (scales or {}).items() if v2 and abs(sc - 1.0) > 1e-5}
    placed = sorted({p.casefold() for p in placed} & creatures) if v2 else []
    order = table_list_order(lists, refs, room_roots, placed) if v2 else []
    if v2:
        lists = with_placed(lists, placed)
    list_index = {lid: i for i, lid in enumerate(order)}
    # a scale the library has baked models for (keys 'id@S'): those references name the baked models (and say so
    # in their flags); without them the engine draws the model at the record's scale (AWU_SCALE)
    baked_scales = {k.rpartition('@')[2] for k in library if '@' in k}
    copies = sorted({(lid, scaled[n]) for n, b, t, *_ in refs if t == 'LEVC' and n in scaled
                     and '%.4f' % scaled[n] in baked_scales for lid in used_lists(lists, {b.casefold()})})
    for lid, sc in copies:
        list_index[(lid, sc)] = len(list_index)
    named_roots = sorted({n.casefold() for n in named} & set(lists)) if v2 else []
    named_extra = [lid for lid in used_lists(lists, set(named_roots)) if lid not in list_index]
    for lid in named_extra:
        list_index[lid] = len(list_index)
    bases, base_index, texts = [], {}, bytearray()
    records = []
    kinds_seen = {}

    def text_at(ident, sc):
        return library.get(scale_key(ident, sc), library.get(ident, '')) if sc != 1.0 else library.get(ident, '')

    def base_of(base_id, kind, text, at=None):
        key = ((base_id.casefold(), kind, text) if at is None else (base_id.casefold(), kind, text, at)) if v2 \
            else (base_id.casefold(), text)
        if key not in base_index:
            raw = text.encode('latin1')
            if len(raw) > 0xFFFF:
                raise ValueError('Actor base text of %s is too long' % base_id)
            base_index[key] = len(bases)
            bases.append((len(texts) if at is None else at, len(raw), kind, fnv(base_id)))
            texts.extend(raw)
        return base_index[key]

    for number, base_id, tag, cell, position, rotation in refs:
        row = built.get(number)
        kind = KINDS[row[6]] if row and row[6] else KINDS[tag]
        sc = scaled.get(number, 1.0)
        own_scale = sc != 1.0 and '%.4f' % sc in baked_scales
        if v2 and tag == 'LEVC' and not row:
            lid = base_id.casefold()
            index = base_of(base_id, kind, '', at=list_index[(lid, sc) if own_scale else lid])
        else:
            text = row[1] if row else ((text_at(base_id.casefold(), sc) if own_scale else
                                        library.get(base_id.casefold(), '')) if v2 and tag in ('CREA', 'NPC_') else '')
            own_scale = own_scale and not row and scale_key(base_id.casefold(), sc) in library
            index = base_of(base_id, kind, text)
        flags = FLAG_SCALED_MODEL if own_scale else 0
        if row:
            _, _, cell, origin, yaw, baked, _ = row
            flags |= FLAG_BUILT | (FLAG_BAKED if baked else 0)
        else:
            cc = cell_centre(cell)
            origin = (F32((position[0] - cc[0]) * LOCAL), F32((position[1] - cc[1]) * LOCAL), F32(position[2] * LOCAL))
            # TES3 z rotation (radians, clockwise seen from above) as the Quake yaw (chim.models.yaw_degrees' rule)
            yaw = F32(-rotation[2] * 180.0 / 3.141592653589793)
        records.append((cell, number & KEY_MASK, index, flags, origin, yaw, sc))
        kinds_seen[kind] = kinds_seen.get(kind, 0) + 1
    # the lists' entries: a creature the list can give gets a creature base, a person an NPC base (its library text,
    # or none: the engine counts it "without a model")
    table_lists, missing = [], []
    for lid, sc in [(lid, 1.0) for lid in order] + copies + [(lid, 1.0) for lid in named_extra]:
        flags, chance, entries = lists[lid]
        out_entries = []
        for entry, level in entries:
            if entry in list_index:
                target = NESTED | list_index[(entry, sc) if sc != 1.0 else entry]
            elif entry in creatures:
                target = base_of(entry, KINDS['CREA'], text_at(entry, sc))
            elif entry in people:
                target = base_of(entry, KINDS['NPC_'], text_at(entry, sc))
            else:
                # names no record of the game data: gives nothing, as the original ("ignoring nonexistent item",
                # OpenMW 0.51 mwmechanics/levelledlist.cpp getLevelledItem)
                target = 0xFFFF
                missing.append((lid, entry))
            out_entries.append((min(level, 0xFFFF), target))
        table_lists.append((chance, flags & 0xFF, out_entries))
    # v0.0.62 (MWSCRIPT-GAP-FUNCTIONS-62): a base for every actor a script places (script_placed_actors: (id, tag)),
    # with its library text, so the engine can make one with no placed reference (AW_ActorsBaseText); one already
    # made above is the same base
    script_bases = 0
    for ident, tag in (script_placed if v2 else ()):
        text = library.get(ident.casefold(), '')
        if text:
            before = len(bases)
            base_of(ident, KINDS[tag], text)
            script_bases += len(bases) > before
    # SUMMONED (summoned_creatures' ids; version 2 only): a creature base each, after every other base, so the bases
    # before them keep their indices; the engine finds one by its id (aw_actors.c AW_ActorsBaseText) when a summoning
    # effect lands
    summon_bases = [base_of(i, KINDS['CREA'], text_at(i, 1.0)) for i in sorted({s.casefold() for s in summoned})
                    if v2 and i in creatures]
    # NAMED (v0.0.67): a levelled base per named list, always its own (not shared with an exterior reference's base, so
    # the last levelled base of the id is the unscaled list)
    for lid in named_roots:
        bases.append((list_index[lid], 0, KINDS['LEVC'], fnv(lid)))
    if len(bases) > (0x7FFF if v2 else 0xFFFF):
        raise ValueError('Too many actor bases')
    records.sort(key=lambda r: ((r[0][0] // PAGE, r[0][1] // PAGE), r[0], r[1]))
    cells = []
    for i, r in enumerate(records):
        if not cells or cells[-1][0] != r[0]:
            cells.append([r[0], i, 0])
        cells[-1][2] += 1
    at = HEADER.size
    cells_at = at
    records_at = cells_at + len(cells) * CELL.size
    bases_at = records_at + len(records) * RECORD.size
    text_at = bases_at + len(bases) * BASE.size
    total = text_at + len(texts)
    total += (-total) % 4
    lists_at = 0
    lists_raw = bytearray()
    if v2:
        lists_at = total
        lists_raw += struct.pack('>I', len(table_lists))
        first = 0
        for chance, flags, entries in table_lists:
            lists_raw += LIST.pack(first, len(entries), chance, flags)
            first += len(entries)
        for chance, flags, entries in table_lists:
            for level, target in entries:
                lists_raw += ENTRY.pack(level, target)
        if scaled:
            rows = [(i, r[6]) for i, r in enumerate(records) if r[6] != 1.0]
            lists_raw += struct.pack('>I', len(rows))
            for i, sc in rows:
                lists_raw += SCALE.pack(i, sc)
        total = lists_at + len(lists_raw)
    version = (VERSION_SCALES if scaled else VERSION_LISTS) if v2 else VERSION
    out = bytearray(HEADER.pack(MAGIC, 0, version, HEADER.size, len(cells), cells_at,
                                len(records), records_at, len(bases), bases_at, text_at, total, lists_at))
    for cell, first, n in cells:
        out += CELL.pack(cell[0], cell[1], first, n, 0)
    for cell, key, base, flags, origin, yaw, _sc in records:
        out += RECORD.pack(key, base, flags, *origin, yaw)
    for offset, n, kind, h in bases:
        out += BASE.pack(offset, n, kind, h)
    out += texts
    out += bytes((lists_at or total) - len(out))
    out += lists_raw
    spawnable = sum(1 for r in records if bases[r[2]][1])
    report = {'records': len(records), 'cells': len(cells), 'bases': len(bases), 'bytes': len(out),
              'script_placed_bases': script_bases,
              'text_bytes': len(texts), 'spawnable_records': spawnable,
              'by_kind': {k: kinds_seen.get(v, 0) for k, v in KINDS.items()},
              'built_rows_used': sum(1 for r in records if r[3] & FLAG_BUILT),
              'built_rows_not_in_game_data': sorted(set(built) - {n for n, *_ in refs})}
    if v2:
        targets = {t for _, _, e in table_lists for _, t in e if not t & NESTED and t != 0xFFFF}
        persons = {t for t in targets if bases[t][2] == KINDS['NPC_']}
        targets -= persons
        report['levelled'] = {'lists': len(table_lists), 'entries': sum(len(e) for _, _, e in table_lists),
                              'list_bytes': len(lists_raw), 'creature_bases': len(targets),
                              'creature_bases_with_model': sum(1 for t in targets if bases[t][1]),
                              'person_bases': len(persons),
                              'person_bases_with_model': sum(1 for t in persons if bases[t][1]),
                              'entries_naming_nothing': len(missing), 'scaled_list_copies': len(copies),
                              'placed_lists': len(placed), 'named_lists': len(named_roots),
                              'named_lists_added': len(named_extra)}
        report['scaled_records'] = sum(1 for r in records if r[6] != 1.0)
        report['summoned'] = {'creatures': len(summon_bases),
                              'with_model': sum(1 for b in summon_bases if bases[b][1])}
    return bytes(out), report


def read_table(data):
    """(header dict, cells [(cell, first, n)], records [dict], bases [dict], text bytes) of a table (version 1 or 2;
    a version 2 table's lists: read_lists)."""
    v = HEADER.unpack_from(data)
    if v[0] != MAGIC or v[2] not in (VERSION, VERSION_LISTS, VERSION_SCALES) or v[3] != HEADER.size or \
            v[11] != len(data):
        raise ValueError('Not a CHIM actor table')
    n_cells, cells_at, n_rec, rec_at, n_base, base_at, text_at = v[4:11]
    end = v[12] if v[2] != VERSION else len(data)
    cells = [CELL.unpack_from(data, cells_at + k * CELL.size) for k in range(n_cells)]
    records = []
    for k in range(n_rec):
        key, base, flags, x, y, z, yaw = RECORD.unpack_from(data, rec_at + k * RECORD.size)
        records.append({'key': key, 'base': base, 'flags': flags, 'origin': (x, y, z), 'yaw': yaw})
    bases = []
    for k in range(n_base):
        o, n, kind, h = BASE.unpack_from(data, base_at + k * BASE.size)
        bases.append({'text': data[text_at + o:text_at + o + n].decode('latin1') if n else '', 'kind': kind, 'hash': h,
                      **({'list': o} if kind == KINDS['LEVC'] and v[2] != VERSION else {})})
    return ({'cells': n_cells, 'records': n_rec, 'bases': n_base, 'version': v[2]},
            [((c[0], c[1]), c[2], c[3]) for c in cells], records, bases, data[text_at:end])


def read_lists(data):
    """[(chance none, flags, [(level, target)])] of a version 2 or 3 table's list section (None for version 1)."""
    v = HEADER.unpack_from(data)
    if v[2] == VERSION:
        return None
    at = v[12]
    n = struct.unpack_from('>I', data, at)[0]
    heads = [LIST.unpack_from(data, at + 4 + k * LIST.size) for k in range(n)]
    entries_at = at + 4 + n * LIST.size
    out = []
    for first, count, chance, flags in heads:
        out.append((chance, flags, [ENTRY.unpack_from(data, entries_at + (first + k) * ENTRY.size)
                                    for k in range(count)]))
    return out


def read_scales(data):
    """{record index: scale} of a version 3 table (empty for versions 1 and 2)."""
    v = HEADER.unpack_from(data)
    if v[2] != VERSION_SCALES:
        return {}
    at = v[12]
    n = struct.unpack_from('>I', data, at)[0]
    heads = [LIST.unpack_from(data, at + 4 + k * LIST.size) for k in range(n)]
    at += 4 + n * LIST.size + sum(c for _, c, _, _ in heads) * ENTRY.size
    count = struct.unpack_from('>I', data, at)[0]
    return dict(SCALE.unpack_from(data, at + 4 + k * SCALE.size) for k in range(count))


def exterior_scales(master):
    """{reference number: instance scale} of the exterior NPC, creature and levelled creature references whose
    scale is not 1 (exterior_actors' census rule)."""
    numbers = {n for n, *_ in exterior_actors(master)}
    from mwad.audit import cell_data, records, subrecords
    out = {}
    for tag, flags, payload in records(master):
        if tag != 'CELL' or flags & 0x20:
            continue
        cell = cell_data(list(subrecords(payload)))
        if cell['flags'] & 1:
            continue
        for ref in cell['refs']:
            if ref['number'] in numbers and abs(ref.get('scale', 1.0) - 1.0) > 1e-5:
                out[ref['number']] = float(ref['scale'])
    return out


def frame_centres(chim_root):
    """{frame cell: frame centre (Morrowind units)} of a CHIM world's frame files."""
    from chim import format as F
    from chim import reach  # noqa: F401 (world formats 0.8 and 0.9)
    root = Path(chim_root)
    _, files, _, _ = F.read_index((root / 'world.cwi').read_bytes())
    out = {}
    for f in files:
        if f['kind'] == b'FRAM':
            frame, _, _ = F.read_frame((root / f['path']).read_bytes())
            out[tuple(frame['cell'])] = tuple(frame['centre'])
    return out


def master_tables(master_path):
    """What the table takes from the master alone: (exterior actors, levelled lists, creature ids, exterior scales,
    the rooms' levelled list roots, the creatures placed in rooms, the actors scripts place, the summoned creatures, the
    named lists, the NPC ids). About 5 s on one core; the image step works it out beside its finalize checks and hands it
    to write_table (BUILD-IMAGE-FINALIZE-UNDERUSED-48)."""
    master = Path(master_path).read_bytes()
    rooms = room_references(master)
    by_script = script_placed_actors(master)
    return (exterior_actors(master), levelled_lists(master), creature_ids(master), exterior_scales(master),
            rooms['LEVC'], room_placed_creatures(master, references=rooms),
            [(i, 'NPC_') for i in by_script['NPC_']] + [(i, 'CREA') for i in by_script['CREA']],
            summoned_creatures(master), named_lists(master), npc_ids(master))


def write_table(path, master_path, maps, chim_root=None, library=None, tables=None):
    """Write the table for an image (version 2, or 3 with instance scales): the game data's exterior actors, the built rows of the frame maps in
    MAPS (positions and bases as placed there) and the levelled creature lists the exterior uses; LIBRARY (a creature
    library manifest, tools/creature_library.py, or {record id: base text}: tools/actor_library.py install) gives
    creature and NPC bases their model. TABLES: master_tables(MASTER_PATH), when worked out already. Returns the
    report."""
    refs, levelled, creatures, scales, *rest = master_tables(master_path) if tables is None else tables
    room_roots = rest[0] if rest else ()
    placed = rest[1] if len(rest) > 1 else ()
    script_placed = rest[2] if len(rest) > 2 else ()
    summoned = rest[3] if len(rest) > 3 else {}
    named = rest[4] if len(rest) > 4 else ()
    people = rest[5] if len(rest) > 5 else ()
    built = built_actors(maps, frame_centres(chim_root) if chim_root else {})
    if library is not None and not isinstance(library, dict):
        from creature_library import base_texts
        library = base_texts(library)
    data, report = build_table(refs, built, levelled, creatures, library, scales, room_roots, placed, script_placed,
                               summoned=summoned.values(), named=named, people=people)
    report['room_list_roots'] = len(room_roots)
    report['room_placed_creatures'] = len(placed)
    Path(path).write_bytes(data)
    # the summoning effects' creatures for the engine (aw_mwhost.c summons): written with every table, empty when
    # the masters name none
    Path(path).with_name(SUMMONS_FILE).write_text(summons_text(summoned, set(creatures)), encoding='ascii',
                                                  newline='\n')
    return report


def main(argv=None):
    import argparse
    import json
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--master', required=True)
    p.add_argument('--maps', required=True, help='folder of the frame maps (.chim) whose actor rows are used')
    p.add_argument('--chim', help='the CHIM world folder (chim/) for the frame centres')
    p.add_argument('--library', help='a creature library manifest (tools/creature_library.py) for the creature bases')
    p.add_argument('--out', required=True)
    a = p.parse_args(argv)
    print(json.dumps(write_table(a.out, a.master, a.maps, a.chim, a.library), indent=1, sort_keys=True))


if __name__ == '__main__':
    main()
