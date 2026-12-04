#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The bodies' methods measured on a finished image (NPC-PARTS-RUNTIME-59; docs/MODULAR_NPCS.md "The body's
methods, measured"), and the check that every body a player can strip of what it wears is drawn without it.

THE STRIP CHECK (v0.0.72, the report's pass line "every strippable body composes"): every person the image places
(the maps' actor rows and the actor table's placements, standing or dead, every kind of model) is taken down the
engine's own path of method 2 (engine/aga/src/aw_npc_parts.c body_assemble, the one path for everyone, after OpenMW
0.51 mwrender/npcanimation.cpp NpcAnimation::updateParts 574-695, called from equipmentChanged 1120 on every change
of what the actor wears, mwworld/inventorystore.cpp 704): the class the engine takes a body of (BODY_CLASSES), its
recipe in the image's person pack (id1/npc-parts.awa, by its directory, as the engine reads it), its assembly from the
player's part library (aw_player_parts.c AW_PartsAssemble, compiled here and called), the frames its composed body is
drawn at (its model's skeletal table or a view of it, a body placed dead: its death's last pose, or a character-creation
person alive: the parts' table frames its own 21 baked frames stand for, its face from its own model), and the engine's
composer (aw_npc_body.c AW_BodyCompose) on EVERY part set a strip can leave (each subset of its worn items). A person
that fails a step is listed with the step. The creatures: OpenMW draws no worn piece on a creature (mwrender/
creatureanimation.cpp CreatureWeaponAnimation::updateParts 82-96 draws only the carried right and left hand; a
creature without the weapon-and-shield flag draws nothing it carries, objects.cpp 103-109): the report lists every
creature record whose inventory holds a worn piece (drawn by no rule) and every one with the flag that carries a weapon
or shield, with whether its model draws them as held items (the item tag: they follow the record, step S1).

THE METHODS: per person, the fused model's faces, vertices and the bytes the alias loader holds; its recipe
(mwad.npc.outfit, the fused bake's rule and seed, with the record's own head and hair) assembled by the engine's
assembly, the parts' faces, vertices and bytes; and every part any strip of what it wears can show, less the ones it
shows now: the slot mask's hidden layers. Per place: the residents, the distinct fused models and parts, their bytes.
Island-wide: the census of heads, hairs, worn items and parts per race and sex. Method 2: each person's body composed
as it is dressed and stripped of every worn item: the composed model's bytes, faces and skin, what it refuses, the
bytes held while it is made and the time it takes on the machine that runs the report. Names and numbers only; no game
data in the report.

  python3 tools/npc_body_methods.py RUN --data-files DIR [--pack FILE] [--out FILE]

build.py runs it after a passed image build (npc_body_count_step): RUN/npc-body-methods.json. A measurement: it never
fails the build (no compiler, no image, no masters: skipped, said once); its first line is the strip check's verdict."""
import argparse
import ctypes
import itertools
import json
import re
import shutil
import struct
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = 'npc-body-methods.json'
PARTS_MAX, PARTS_PATH = 24, 32        # aw_player_parts.h AW_PARTS_MAX, AW_PARTS_PATH
STRIP_ITEMS = 16                       # npc_recipes.ITEMS_MAX: every subset of a recipe's worn items is a strip
HEAD = struct.Struct('<4si3f3ff3f8if')
PASS_LINE = 'every strippable body composes'
BODY_FACES = 1024                      # aw_npc_body.h AW_BODY_FACES: a model's faces; a body over it is two models
# the classes of the actors whose bodies method 2 composes (aw_npc_parts.c resident_of; tests/test_npc_body_compose.py
# holds the two to the same list): a person or creature, and a body placed dead at the start (NPC-STRIP-ALL-72)
BODY_CLASSES = ('aw_npc', 'aw_corpse')
# the classes of a body placed dead (its record's health 0: tools/prepare_area.py, npc_library.py), its model baked in
# one death pose: dead from its load (aw_combat.c placed_dead), composed at the parts' table's final death pose
# (aw_npc_body.c AW_BodyDrawFrame, the "death1" "stop" key the builder bakes it at)
DEAD_CLASSES = ('aw_corpse',)
# a character-creation person (the opening's own people): a model of 21 baked frames of its own, no skeletal table,
# drawn composed alive at the parts' table frames its own stand for, its face from its own model (aw_npc_parts.c
# np_assemble, aw_npc_face.h AW_FACE_NP_FRAMES; aw_speech.c talk_model: the same name and count)
NP_FRAMES, NP_PREFIX = 21, 'progs/np_'
CREATURE_WEAPON = 0x004              # the creature record's weapon-and-shield flag (OpenMW ESM::Creature::Weapon)
SHIELD = 8                             # ARMO type: shield
EXAMPLES = 12
_FIELD = re.compile(r'"([^"]+)"\s+"([^"]*)"')


class _Body(ctypes.Structure):
    _fields_ = [('count', ctypes.c_int), ('slot', ctypes.c_int * PARTS_MAX),
                ('model', (ctypes.c_char * PARTS_PATH) * PARTS_MAX), ('table', ctypes.c_char * PARTS_PATH),
                ('anm', ctypes.c_char * 48), ('weapon_bone', ctypes.c_int), ('shield_bone', ctypes.c_int),
                ('weight', ctypes.c_float), ('height', ctypes.c_float), ('beast', ctypes.c_int)]


class _Compose(ctypes.Structure):
    """aw_npc_body.h aw_body_compose_t"""
    _fields_ = [('refused', ctypes.c_int), ('part', ctypes.c_int), ('verts', ctypes.c_int), ('faces', ctypes.c_int),
                ('tiles', ctypes.c_int), ('tiles_shared', ctypes.c_int), ('skin_rows', ctypes.c_int),
                ('bytes', ctypes.c_long), ('skin_width', ctypes.c_int)]


REFUSALS = ('composed', 'not a part model of this layout', 'a vertex shared or a face outside its own tile',
            'a seam in its skin', 'no skeletal block', 'parts on other animation tables', 'parts of other scales',
            'too many faces', 'its skin tiles do not fit', 'no memory')     # aw_npc_body.c AW_BodyRefusal


def engine_assembly(scratch):
    """The engine's AW_PartsAssemble (aw_player_parts.c) and its composer AW_BodyCompose (aw_npc_body.c, method 2 of the
    body) compiled into SCRATCH and loaded; None without a compiler."""
    cc = shutil.which('cc') or shutil.which('gcc')
    if not cc:
        return None
    src = ROOT / 'engine' / 'aga' / 'src'
    lib = Path(scratch) / 'libawparts.so'
    subprocess.check_call([cc, '-shared', '-fPIC', '-O1', '-I', str(src), '-o', str(lib), str(src / 'aw_player_parts.c'),
                           str(src / 'aw_npc_body.c')])
    handle = ctypes.CDLL(str(lib))
    handle.AW_PartsAssemble.argtypes = [ctypes.c_char_p, ctypes.c_long, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p,
                                        ctypes.c_char_p, ctypes.POINTER(ctypes.c_char_p), ctypes.c_int,
                                        ctypes.POINTER(_Body)]
    handle.AW_BodyCompose.argtypes = [ctypes.POINTER(ctypes.c_char_p), ctypes.POINTER(ctypes.c_long), ctypes.c_int,
                                      ctypes.POINTER(ctypes.POINTER(ctypes.c_ubyte)), ctypes.POINTER(ctypes.c_long),
                                      ctypes.POINTER(_Compose)]
    handle.AW_BodySplit.argtypes = [ctypes.POINTER(ctypes.c_char_p), ctypes.POINTER(ctypes.c_long), ctypes.c_int,
                                    ctypes.c_int]
    return handle


def compose_body(handle, raws):
    """Method 2's body of part files RAWS as the engine makes it (aw_npc_parts.c job_step and body_file): a body over the
    face cap in two models split at the engine's own boundary (aw_npc_body.c AW_BodySplit, NPC-STRIP-ALL-72), each
    composed by the engine's composer. compose_facts' facts of the body (its faces, tiles and bytes summed over its
    models, the wider skin), with 'models' (1 or 2), 'split_at' (the parts of the first model, 0 none) and 'halves'
    (each model's facts) for a split body; refused when either model is."""
    images = (ctypes.c_char_p * len(raws))(*raws)
    sizes = (ctypes.c_long * len(raws))(*[len(r) for r in raws])
    k = handle.AW_BodySplit(images, sizes, len(raws), BODY_FACES)
    if k == 0:
        return {**compose_facts(handle, raws), 'models': 1, 'split_at': 0}
    if k < 0:
        return {'composed': False, 'refused': 'a part alone over the face cap', 'faces': 0, 'verts': 0, 'tiles': 0,
                'tiles_shared': 0, 'skin_width': 0, 'skin_rows': 0, 'bytes': 0, 'parts_bytes': sum(len(r) for r in raws),
                'ms': 0.0, 'models': 0, 'split_at': -1}
    halves = [compose_facts(handle, raws[:k]), compose_facts(handle, raws[k:])]
    refused = next((h['refused'] for h in halves if not h['composed']), 'composed')
    out = {'composed': all(h['composed'] for h in halves), 'refused': refused,
           'skin_width': max(h['skin_width'] for h in halves), 'skin_rows': max(h['skin_rows'] for h in halves),
           'models': 2, 'split_at': k, 'halves': halves}
    for key in ('faces', 'verts', 'tiles', 'tiles_shared', 'bytes', 'parts_bytes', 'ms'):
        out[key] = sum(h[key] for h in halves)
    return out


def compose_facts(handle, raws):
    """One body composed by the engine's composer from part files RAWS (as the loader reads them): {composed, refused,
    faces, verts, tiles, tiles_shared, skin_width, skin_rows, bytes (the composed model), parts_bytes, ms (this
    machine)}."""
    images = (ctypes.c_char_p * len(raws))(*raws)
    sizes = (ctypes.c_long * len(raws))(*[len(r) for r in raws])
    out = ctypes.POINTER(ctypes.c_ubyte)()
    n_out = ctypes.c_long(0)
    info = _Compose()
    t0 = time.perf_counter()
    ok = handle.AW_BodyCompose(images, sizes, len(raws), ctypes.byref(out), ctypes.byref(n_out), ctypes.byref(info))
    ms = (time.perf_counter() - t0) * 1000
    if ok:
        ctypes.CDLL(None).free(out)
    return {'composed': bool(ok), 'refused': REFUSALS[info.refused] if 0 <= info.refused < len(REFUSALS) else '?',
            'faces': info.faces, 'verts': info.verts, 'tiles': info.tiles, 'tiles_shared': info.tiles_shared,
            'skin_width': info.skin_width, 'skin_rows': info.skin_rows, 'bytes': info.bytes,
            'parts_bytes': sum(len(r) for r in raws), 'ms': round(ms, 3)}


def part_file(id1, rel, alias):
    """A model file as the engine's loader reads it (model.c AW_AliasFile: a shared shape or a shared skin put back);
    None when it is not there or its skin is stored as tiles (not read here)."""
    try:
        raw = (Path(id1) / alias.get(rel, rel)).read_bytes()
    except OSError:
        return None
    if raw[:4] != b'IDPO' or len(raw) < 92:
        return None
    v = HEAD.unpack_from(raw, 0)
    sw, sh, nv, nt = v[13], v[14], v[15], v[16]
    if raw[84:88] == b'AWTL':
        return None
    if raw[84:88] == b'AWSK':
        hexname = raw[88:104].decode('ascii')
        skin = (Path(id1) / 'progs' / 'skins' / (hexname + '.awk')).read_bytes()
        raw = raw[:84] + struct.pack('<i', 0) + skin + raw[84 + 4 + 20:]
    at = 88 + sw * sh
    if raw[at:at + 4] == b'AWSH':
        hexname = raw[at + 4:at + 20].decode('ascii')
        shape = (Path(id1) / 'progs' / 'shapes' / (hexname + '.aws1')).read_bytes()
        if len(shape) != 12 * nv + 16 * nt:
            return None
        raw = raw[:at] + shape + raw[at + 28:]
    return raw


def assembler(handle, recipe, with_table=False):
    """assemble(race, female, head, hair, items) -> [(slot, model path)] or None, over the recipe text RECIPE; WITH_TABLE:
    ([(slot, model path)], the parts' skeletal table) or None."""
    def assemble(race, female, head, hair, items):
        arr = (ctypes.c_char_p * max(1, len(items)))(*[i.encode('ascii') for i in items])
        b = _Body()
        if not handle.AW_PartsAssemble(recipe, len(recipe), race.encode('ascii'), int(female),
                                       head.encode('ascii') if head else None, hair.encode('ascii') if hair else None,
                                       arr, len(items), ctypes.byref(b)):
            return None
        parts = [(b.slot[i], b.model[i].value.decode('ascii')) for i in range(b.count)]
        return (parts, b.table.decode('ascii')) if with_table else parts
    return assemble


def aliases(id1):
    """{alias path: stored path} of the image's byte-identical files (id1/file-aliases.txt, AWALIAS1)."""
    path = Path(id1) / 'file-aliases.txt'
    if not path.is_file():
        return {}
    lines = path.read_text(encoding='ascii').splitlines()
    _, targets, count = lines[0].split()
    names = lines[1:1 + int(targets)]
    out = {}
    for line in lines[1 + int(targets):1 + int(targets) + int(count)]:
        alias, index = line.split('\t')
        out[alias] = names[int(index)]
    return out


def model_facts(id1, rel, alias):
    """{faces, verts, skin, file, loaded} of an alias model of the image; None when not there."""
    try:
        raw = (Path(id1) / alias.get(rel, rel)).read_bytes()
    except OSError:
        return None
    if raw[:4] != b'IDPO' or len(raw) < 84:
        return None
    v = HEAD.unpack_from(raw, 0)
    _, sw, sh, nv, nt, nf = v[12:18]
    at = 84 + 4 + sw * sh
    shared = raw[at:at + 4] == b'AWSH'
    shape = 12 * nv + 16 * nt
    frames = nf * (4 + 8 + 16 + 4 * nv)
    tail = max(0, len(raw) - (at + (28 if shared else shape) + frames))
    return {'faces': nt, 'verts': nv, 'skin': sw * sh, 'file': len(raw),
            'loaded': 84 + 4 + sw * sh + shape + frames + tail}


def model_table(id1, rel, alias):
    """(the skeletal table a model is posed on: its skeletal block's table name, a view's "|f" kept; '' for a model of
    baked frames, its frame count) of a model of the image; None when it is not there."""
    try:
        raw = (Path(id1) / alias.get(rel, rel)).read_bytes()
    except OSError:
        return None
    if raw[:4] != b'IDPO' or len(raw) < 84:
        return None
    frames = HEAD.unpack_from(raw, 0)[17]
    at = len(raw)
    while True:
        # the block follows the frames (aw_skel.h "AWSB", u16 version, u16, the table's game path NUL padded): the
        # last one whose name is a table's path, so a vertex's bytes that read "AWSB" are never taken for it
        at = raw.rfind(b'AWSB', 0, at)
        if at < 0:
            return '', frames
        name = raw[at + 8:at + 40].split(b'\0', 1)[0]
        if name.startswith(b'progs/') and b'.awsk' in name:
            return name.decode('ascii', 'replace'), frames


def table_file(name):
    """The table file of a table name: a view ("progs/humanoid.awsk|f", aw_skel_load.c AW_SkelTableFor) is its file's
    table, its own groups' names looked up first, its frames the very same (aw_npc_body.c AW_BodyTablesShareFrames)."""
    return name.split('|', 1)[0]


def table_recipes(table):
    """{id hash: (race, female, head, hair, [worn items])} of an AWNB table (npc_recipes.table_bytes), the words as the
    engine reads them ('' for no head or hair)."""
    if table[:4] != b'AWNB':
        raise ValueError('not an AWNB table')
    _version, size, count, names_n, _ = struct.unpack_from('>BBHHH', table, 4)
    base = 12 + size * count
    offsets = struct.unpack_from('>%dH' % names_n, table, base)
    at = base + 2 * names_n
    names = [table[at + o:table.index(b'\0', at + o)].decode('ascii') for o in offsets]
    out = {}
    for j in range(count):
        h, race_sex, n, head, hair = struct.unpack_from('>IBBHH', table, 12 + size * j)
        items = struct.unpack_from('>%dH' % n, table, 12 + size * j + 10)
        out[h] = (names[race_sex >> 1], bool(race_sex & 1), '' if head == 0xFFFF else names[head],
                  '' if hair == 0xFFFF else names[hair], [names[k] for k in items])
    return out


def pack_recipes(raw):
    """{id hash: recipe} of a person pack (id1/npc-parts.awa, AWR1: tools/prepare_area_tables.build_recipes), each
    resident's from the one area its directory names, as the engine finds it (aw_npc_parts.c body_recipe)."""
    if raw[:4] != b'AWR1':
        raise ValueError('not an AWR1 person pack')
    areas, dir_at, residents = struct.unpack_from('<III', raw, 4)
    index = [struct.unpack_from('<III', raw, 16 + 12 * i) for i in range(areas)]
    tables, out = {}, {}
    for i in range(residents):
        h, area, _ = struct.unpack_from('<IHH', raw, dir_at + 8 * i)
        if area not in tables:
            _, at, size = index[area]
            tables[area] = table_recipes(raw[at:at + size])
        if h in tables[area]:
            out[h] = tables[area][h]
    return out


def placements(id1):
    """(where, place, {field: value}) of every actor row of ID1's maps and every placement of its actor table (each
    placement once: a base the table places in many cells counts in each)."""
    import actor_placed_census as census
    from map_files import map_files
    for path in map_files(Path(id1) / 'maps'):
        for f in census.map_rows(path):
            if f.get('classname') in census.ACTOR_CLASSES:
                yield 'map', path.name, f
    table = Path(id1) / 'maps' / census.TABLE
    if table.is_file():
        from chim.actors import read_table
        _, cells, records, bases, _ = read_table(table.read_bytes())
        fields = [dict(_FIELD.findall(b.get('text') or '')) for b in bases]
        for (x, y), first, n in cells:
            for rec in records[first:first + n]:
                f = fields[rec['base']] if 0 <= rec['base'] < len(fields) else {}
                if f.get('classname') in census.ACTOR_CLASSES:
                    yield 'table', '%d,%d' % (x, y), f


def _stem(model):
    name = model.rsplit('/', 1)[-1]
    for prefix in ('np_', 'a_', 'n_', 'c_'):
        if name.startswith(prefix):
            return prefix
    return 'other'


def strip_check(id1, kinds, pack_raw, assemble, compose, log=print):
    """THE STRIP CHECK (see the module): {'pass', 'line', 'persons': {...}, 'creatures': {...}}. ASSEMBLE: assembler(...,
    with_table=True); COMPOSE(parts) -> compose_facts."""
    import npc_recipes
    t0 = time.time()
    alias = aliases(id1)
    recipes = pack_recipes(pack_raw) if pack_raw else {}
    tables, bodies, sets = {}, {}, {}

    def table_of(model):
        if model not in tables:
            tables[model] = model_table(id1, model, alias)
        return tables[model]

    def body_of(rc):
        """every part set a strip of recipe RC can leave, composed: its facts"""
        key = (rc[0], rc[1], rc[2], rc[3], tuple(rc[4]))
        if key in bodies:
            return bodies[key]
        race, female, head, hair, items = rc
        dressed = assemble(race, female, head, hair, list(items))
        facts = {'table': dressed[1] if dressed else None, 'sets': 0, 'refused': {}, 'max_faces': 0, 'max_tiles': 0,
                 'widths': {}, 'first_refused': None, 'split': 0}
        if dressed:
            seen = set()
            for k in range(min(len(items), STRIP_ITEMS) + 1):
                for sub in itertools.combinations(items[:STRIP_ITEMS], k):
                    got = assemble(race, female, head, hair, list(sub))
                    if not got:
                        facts['refused']['no assembly'] = facts['refused'].get('no assembly', 0) + 1
                        continue
                    parts = tuple(p for _, p in got[0])
                    if parts in seen:
                        continue
                    seen.add(parts)
                    if parts not in sets:
                        sets[parts] = compose(got[0])
                    c = sets[parts]
                    if c['composed']:
                        facts['max_faces'] = max(facts['max_faces'], c['faces'])
                        facts['max_tiles'] = max(facts['max_tiles'], c['tiles'])
                        facts['split'] += c.get('models', 1) == 2      # over the face cap: two models
                        w = str(c['skin_width'])
                        facts['widths'][w] = facts['widths'].get(w, 0) + 1
                    else:
                        facts['refused'][c['refused']] = facts['refused'].get(c['refused'], 0) + 1
                        if facts['first_refused'] is None:
                            facts['first_refused'] = {'worn_left': list(sub), 'parts': list(parts)}
            facts['sets'] = len(seen)
        bodies[key] = facts
        return facts

    persons, creatures, others = [], defaultdict(list), Counter()
    record_bodies, own_frames = {}, []
    last = time.time()
    for n, (where, place, f) in enumerate(placements(id1), 1):
        if time.time() - last > 5:
            log('  %d placements looked at' % n)
            last = time.time()
        ident = (f.get('aw_source_id') or '').casefold()
        model, cls = f.get('model', ''), f.get('classname', '')
        if ident in kinds['CREA']:
            creatures[ident].append((where, place, cls, model))
            continue
        if ident not in kinds['NPC_']:
            others['no person or creature record' if ident else 'no record id'] += 1
            continue
        outcome = None
        if cls not in BODY_CLASSES:
            outcome = 'its class takes no body (%s)' % cls
        try:
            rc = recipes.get(npc_recipes.id_hash(ident))
        except ValueError:
            rc = None
        if rc is None:
            outcome = outcome or 'no recipe in the person pack'
        else:
            body = record_bodies.setdefault(ident, body_of(rc))
            fused = table_of(model)
            dead = cls in DEAD_CLASSES
            own = (not dead and fused is not None and not fused[0] and fused[1] == NP_FRAMES and
                   model.startswith(NP_PREFIX))
            if outcome:
                pass
            elif body['table'] is None:
                outcome = 'no assembly from the part recipe'
            elif fused is None:
                outcome = 'its model is not in the image'
            elif not dead and not own and (not fused[0] or table_file(fused[0]) != body['table']):
                outcome = 'its model has no frames of the parts\' table (%s)' % (
                    fused[0] or ('one pose' if fused[1] == 1 else 'baked frames'))
            elif body['refused']:
                outcome = 'a strip the composer refuses (%s)' % sorted(body['refused'])[0]
            if own and not outcome:
                own_frames.append(ident)
        persons.append((where, place, ident, cls, model, outcome or 'composes'))
    by_outcome = Counter(p[5] for p in persons)
    examples = defaultdict(list)
    for where, place, ident, cls, model, outcome in persons:
        if outcome != 'composes' and len(examples[outcome]) < EXAMPLES:
            examples[outcome].append('%s %s %s (%s, %s)' % (where, place, ident, cls, model))
    kinds_count = Counter((p[0], p[3], _stem(p[4]), p[5] == 'composes') for p in persons)
    failing = sum(n for k, n in by_outcome.items() if k != 'composes')
    composed = [b for b in bodies.values() if b['sets']]
    line = PASS_LINE if not failing else 'NOT %s: %d of %d persons placed do not (%s)' % (
        PASS_LINE, failing, len(persons), '; '.join('%d %s' % (n, k) for k, n in by_outcome.most_common()
                                                    if k != 'composes'))
    widths = Counter()
    for b in composed:
        widths.update(b['widths'])
    report = {
        'pass': not failing, 'line': line, 'seconds': round(time.time() - t0, 1),
        'rule': 'aw_npc_parts.c body_assemble: classes %s (placed dead: %s), the recipe by the pack\'s directory, the '
                'fused model on the parts\' table or a view of it (a body placed dead: the parts\' death pose, '
                'AW_BodyDrawFrame; a character-creation person alive, its own %d baked frames (%s*): the parts\' '
                'table frames they stand for, its face from its own model, np_assemble), every subset of the worn '
                'items composed (a body over the face cap in two models, AW_BodySplit)' % (
                    ', '.join(BODY_CLASSES), ', '.join(DEAD_CLASSES), NP_FRAMES, NP_PREFIX),
        'persons': {
            'placements': len(persons), 'composes': by_outcome.get('composes', 0), 'not': failing,
            'by_outcome': dict(by_outcome), 'examples': dict(examples),
            'by_kind': {'%s %s %s %s' % (w, c, s, 'composes' if ok else 'not'): n
                        for (w, c, s, ok), n in sorted(kinds_count.items())},
            'records': len(record_bodies), 'recipes_in_pack': len(recipes),
            'part_sets_composed': len(sets), 'part_sets_refused': sum(1 for c in sets.values() if not c['composed']),
            'skin_widths': dict(widths),
            'max_faces': max((b['max_faces'] for b in composed), default=0),
            'max_tiles': max((b['max_tiles'] for b in composed), default=0),
            # NPC-STRIP-ALL-72: the part sets over the face cap, composed as two models (aw_npc_body.c AW_BodySplit)
            'part_sets_split': sum(1 for c in sets.values() if c['composed'] and c.get('models', 1) == 2),
            # the character-creation people alive placed, composed by their own frames (aw_npc_parts.c np_assemble)
            'own_frames': len(own_frames),
            'bodies': {ident: {k: b[k] for k in ('table', 'sets', 'max_faces', 'max_tiles', 'refused', 'first_refused',
                                                 'split')}
                       for ident, b in sorted(record_bodies.items())},
            'model_tables': {m: (t[0] if t else None) for m, t in sorted(tables.items())},
            'placed': [list(p) for p in persons]},
        'creatures': creature_gear(id1, kinds, creatures),
        'others': dict(others)}
    return report


def _npco(fields):
    """[(count, item id casefold)] of a record's inventory (NPCO, 36 bytes: i32 count, the id)."""
    out = []
    for tag, data in fields:
        if tag == 'NPCO' and len(data) == 36:
            out.append((struct.unpack_from('<i', data)[0], bytes(data[4:]).split(b'\0', 1)[0].decode('cp1252').casefold()))
    return out


def _levelled(kinds, ident, stack=()):
    """every item id a levelled item list IDENT can give (its lists followed), or [IDENT] for an item"""
    if ident not in kinds['LEVI'] or ident in stack or len(stack) > 8:
        return [ident]
    out = []
    for tag, data in kinds['LEVI'][ident]:
        if tag == 'INAM':
            out += _levelled(kinds, bytes(data).split(b'\0', 1)[0].decode('cp1252').casefold(), (*stack, ident))
    return out


def creature_gear(id1, kinds, creatures):
    """The creatures and what they carry that a body could draw: per record, its placements, its weapon-and-shield
    flag, the worn pieces (clothing, armour but shields) and the held ones (weapons, shields) its inventory can hold, and
    whether its models draw a held item (the item tag: it follows the record, step S1)."""
    import actor_placed_census as census
    worn, held, rows = [], [], {}
    for ident, places in sorted(creatures.items()):
        fields = kinds['CREA'][ident]
        flag = next((struct.unpack_from('<I', d)[0] for t, d in fields if t == 'FLAG' and len(d) == 4), 0)
        items = set()
        for count, item in _npco(fields):
            if count:
                items.update(_levelled(kinds, item))
        w = sorted(i for i in items if i in kinds['CLOT'] or (i in kinds['ARMO'] and _armour_type(kinds, i) != SHIELD))
        h = sorted(i for i in items if i in kinds['WEAP'] or (i in kinds['ARMO'] and _armour_type(kinds, i) == SHIELD))
        models = sorted({m for _, _, _, m in places})
        tagged = any(census.tag(id1, m) for m in models if m.endswith('.mdl'))
        row = {'placements': len(places), 'weapon_flag': bool(flag & CREATURE_WEAPON), 'worn': w, 'held': h,
               'models': models, 'held_tag': tagged}
        if w:
            worn.append(ident)
        if h and flag & CREATURE_WEAPON:
            held.append(ident)
        if w or h:
            rows[ident] = row
    return {
        'records': len(creatures), 'placements': sum(len(p) for p in creatures.values()),
        'rule': 'OpenMW 0.51 mwrender/creatureanimation.cpp CreatureWeaponAnimation::updateParts 82-96 and objects.cpp '
                '103-109: a creature draws no worn piece; one with the weapon-and-shield flag draws its carried right '
                'and left hand only',
        'worn_gear_drawn': [], 'carry_worn_gear': worn,
        'held_drawn_by_rule': held, 'held_with_tag': sorted(i for i in held if rows[i]['held_tag']),
        'held_without_tag': sorted(i for i in held if not rows[i]['held_tag']),
        'plan': 'no creature body is composed: no worn piece of a creature is drawn (the rule above), so a take '
                'from a creature changes no body; its held weapon and shield follow its record as a person\'s do '
                '(step S1, the item tag), and a creature with the flag whose model has no tag draws no held item '
                '(held_without_tag)',
        'records_with_gear': rows}


def _armour_type(kinds, ident):
    data = next((d for t, d in kinds['ARMO'][ident] if t == 'AODT'), b'')
    return struct.unpack_from('<i', data)[0] if len(data) >= 4 else -1


def _median(values):
    values = sorted(values)
    return values[len(values) // 2] if values else None


def _p90(values):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * .9))] if values else None


def measure(run, data_files, log=print, pack=None):
    """The report of RUN's image (RUN/image/boot/id1) against DATA_FILES' masters; PACK: another person pack than the
    image's id1/npc-parts.awa (a pack written again, measured before it is built in)."""
    t0 = time.time()
    id1 = Path(run) / 'image' / 'boot' / 'id1'
    recipe_path = id1 / 'view' / 'parts.txt'
    if not recipe_path.is_file():
        return {'skipped': 'no view/parts.txt in the image'}
    sys.path[:0] = [p for p in (str(ROOT / 'src'), str(ROOT / 'tools')) if p not in sys.path]
    import actor_placed_census as census
    import npc_body_recipes
    from map_files import map_files
    from mwad.masters import master_path
    from mwad.npc import load_master, outfit
    from build_scratch import scratch_dir
    log('=== PHASE 1/5: body methods: the engine assembly and the masters ===')
    # the compiled assembly in the run's scratch, never the system temp (tools/build_scratch.py); gone after it
    with scratch_dir(prefix='aw-body-methods-', near=run) as scratch:
        handle = engine_assembly(scratch)
        if handle is None:
            return {'skipped': 'no C compiler for the engine assembly'}
        recipe = recipe_path.read_bytes()
        assemble = assembler(handle, recipe)
        kinds, _, _ = load_master(master_path(Path(data_files)))
        alias = aliases(id1)
        facts, files, composes = {}, {}, {}

        def mdl(rel):
            if rel not in facts:
                facts[rel] = model_facts(id1, rel, alias)
            return facts[rel]

        def compose(parts):
            """method 2's composed body of PARTS ([(slot, path)]), by the engine's composer"""
            raws = []
            for _, path in parts:
                if path not in files:
                    files[path] = part_file(id1, path, alias)
                raws.append(files[path])
            if not raws or any(r is None for r in raws):
                return {'composed': False, 'refused': 'a part not read here'}
            return compose_body(handle, raws)

        log('=== PHASE 2/5: body methods: the strip check, every person and creature placed (%.1f s) ===' % (
            time.time() - t0))
        pack_path = Path(pack) if pack else id1 / 'npc-parts.awa'
        strip = strip_check(id1, kinds, pack_path.read_bytes() if pack_path.is_file() else b'',
                            assembler(handle, recipe, with_table=True), compose, log=log)
        strip['pack'] = 'the image\'s' if not pack else 'another pack'
        log('Body strip: %s (%.1f s)' % (strip['line'], strip['seconds']))
        log('=== PHASE 3/5: body methods: every person the maps place (%.1f s) ===' % (time.time() - t0))
        rows = []
        for path in map_files(id1 / 'maps'):
            for f in census.map_rows(path):
                identifier = (f.get('aw_source_id') or '').casefold()
                if f.get('classname') in census.ACTOR_CLASSES and identifier in kinds['NPC_'] and \
                        str(f.get('model', '')).endswith('.mdl'):
                    rows.append((path.name, identifier, f['model']))
        log('=== PHASE 4/5: body methods: %d people placed, assembled from parts (%.1f s) ===' % (len(rows), time.time() - t0))
        recipes, stacks, left = {}, {}, Counter()
        people = []
        last = time.time()
        for n, (place, identifier, model) in enumerate(rows, 1):
            if time.time() - last > 5:
                log('  %d / %d people' % (n, len(rows)))
                last = time.time()
            fused = mdl(model)
            if identifier not in recipes:
                recipes[identifier] = None
                try:
                    app = outfit(kinds, identifier)
                    head, hair = npc_body_recipes.record_head_hair(kinds['NPC_'][identifier])
                    words = npc_body_recipes.recipe_line(app, head, hair).split(' ')
                    recipes[identifier] = (words[2], words[3] == '1', head.replace(' ', '|'), hair.replace(' ', '|'),
                                           words[6:])
                except ValueError as error:
                    left['record without a recipe: %s' % str(error)[:40]] += 1
            rc = recipes[identifier]
            if rc is None or fused is None:
                left['person without a recipe' if rc is None else 'person without a fused model in the image'] += 1
                continue
            race, female, head, hair, items = rc
            parts = assemble(race, female, head, hair, items)
            stats = [mdl(p) for _, p in parts] if parts else None
            if not parts or any(s is None for s in stats):
                left['not assembled' if not parts else 'a part not in the image'] += 1
                continue
            if identifier not in stacks:
                union = set()
                for k in range(min(len(items), STRIP_ITEMS) + 1):
                    for sub in itertools.combinations(items[:STRIP_ITEMS], k):
                        union.update(p for _, p in (assemble(race, female, head, hair, list(sub)) or ()))
                stacks[identifier] = union
            if identifier not in composes:
                # method 2 (step S3): the body composed as it is dressed, and stripped of every worn item (its skin,
                # its own head and hair): the two ends of what a take can leave
                bare = assemble(race, female, head, hair, [])
                composes[identifier] = {'dressed': compose(parts), 'stripped': compose(bare) if bare else None}
            top = {p for _, p in parts}
            hidden = [p for p in stacks[identifier] if p not in top and mdl(p)]
            people.append({'place': place, 'record': identifier, 'race': race.replace('|', ' '), 'female': female,
                           'head': head, 'hair': hair, 'items': items, 'model': model, 'fused': fused,
                           'parts': sorted(top),
                           'composed': {k: sum(s[k] for s in stats) for k in ('faces', 'verts', 'skin', 'loaded')},
                           'hidden': {'paths': sorted(hidden), 'faces': sum(mdl(p)['faces'] for p in hidden),
                                      'loaded': sum(mdl(p)['loaded'] for p in hidden)},
                           'method2': composes[identifier]})
        log('=== PHASE 5/5: body methods: the places and the census (%.1f s) ===' % (time.time() - t0))
        report = summarize(people, left, mdl, t0)
        report['strip'] = strip
        return report


def place_summary(group, mdl):
    """One place's numbers (or the island's): people, fused models, parts and their bytes, the hidden layers."""
    fused = {p['model']: p['fused'] for p in group}
    parts = {path for p in group for path in p['parts']}
    hidden = {path for p in group for path in p['hidden']['paths']}
    ff = sum(p['fused']['faces'] for p in group)
    cf = sum(p['composed']['faces'] for p in group)
    return {'people': len(group), 'fused_models': len(fused),
            'fused_faces': ff, 'composed_faces': cf, 'faces_delta_pct': round(100.0 * (cf - ff) / ff, 1) if ff else 0,
            'fused_verts': sum(p['fused']['verts'] for p in group),
            'composed_verts': sum(p['composed']['verts'] for p in group),
            'ram_fused_models': sum(m['loaded'] for m in fused.values()),
            'parts': len(parts), 'ram_parts': sum(mdl(path)['loaded'] for path in parts),
            'hidden_faces': sum(p['hidden']['faces'] for p in group),
            'ram_hidden_parts': sum(mdl(path)['loaded'] for path in hidden)}


def summarize(people, left, mdl, t0):
    by_place = defaultdict(list)
    for p in people:
        by_place[p['place']].append(p)
    places = {name: place_summary(group, mdl) for name, group in by_place.items()}
    worst = sorted(places, key=lambda name: (-places[name]['people'], name))[:15]
    seen = {}
    for p in people:
        seen.setdefault(p['record'], p)
    census = defaultdict(lambda: {'records': 0, 'heads': set(), 'hairs': set(), 'items': set(), 'parts': set()})
    for p in seen.values():
        c = census['%s %s' % (p['race'], 'f' if p['female'] else 'm')]
        c['records'] += 1
        c['heads'].add(p['head'])
        c['hairs'].add(p['hair'])
        c['items'].update(p['items'])
        c['parts'].update(p['parts'])
    per = {'fused_faces': [p['fused']['faces'] for p in people], 'composed_faces': [p['composed']['faces'] for p in people],
           'fused_loaded': [p['fused']['loaded'] for p in people],
           'composed_loaded': [p['composed']['loaded'] for p in people],
           'hidden_faces': [p['hidden']['faces'] for p in people]}
    return {
        'format': 'AmiWind body methods 2', 'seconds': round(time.time() - t0, 1), 'left_out': dict(left),
        'island': place_summary(people, mdl),
        'per_person': {k: {'median': _median(v), 'p90': _p90(v), 'max': max(v) if v else None} for k, v in per.items()},
        'composed_more_faces': sum(1 for p in people if p['composed']['faces'] > p['fused']['faces']),
        'composed_more_by_over_50': sum(1 for p in people if p['composed']['faces'] > p['fused']['faces'] + 50),
        'slot_mask_over_1024_faces': sum(1 for p in people if p['fused']['faces'] + p['hidden']['faces'] > 1024),
        'census': {'records': len(seen), 'heads': len({(p['race'], p['female'], p['head']) for p in seen.values()}),
                   'hairs': len({(p['race'], p['female'], p['hair']) for p in seen.values()}),
                   'worn_items': len({i for p in seen.values() for i in p['items']}),
                   'parts': len({x for p in seen.values() for x in p['parts']}),
                   'race_sex': {k: {'records': v['records'], 'heads': len(v['heads']), 'hairs': len(v['hairs']),
                                    'worn_items': len(v['items']), 'parts': len(v['parts'])}
                                for k, v in sorted(census.items())}},
        'worst_places': {name: places[name] for name in worst},
        'places': places,
        'method2': method2_summary(seen.values())}


def method2_summary(people):
    """Method 2's composed bodies (step S3), one per record: dressed and stripped. RAM: the composed model held in the
    cache (its bytes); the moment it is made: its parts' files, the composed file and the loader's copy of it at once.
    The times are this machine's (the game's own: dbg camera npcs, 'compose ... ms')."""
    out = {'records': 0, 'note': 'ms on the machine that ran the report; the game prints its own in dbg camera npcs'}
    rows = [p.get('method2') for p in people if p.get('method2')]
    out['records'] = len(rows)
    for kind in ('dressed', 'stripped'):
        done = [r[kind] for r in rows if r.get(kind) and r[kind].get('composed')]
        refused = Counter(r[kind]['refused'] for r in rows if r.get(kind) and not r[kind].get('composed'))
        section = {'composed': len(done), 'refused': dict(refused)}
        for key in ('bytes', 'faces', 'skin_rows', 'tiles_shared', 'parts_bytes', 'ms'):
            values = [d[key] for d in done]
            section[key] = {'median': _median(values), 'p90': _p90(values), 'max': max(values) if values else None}
        peak = [d['parts_bytes'] + 2 * d['bytes'] for d in done]
        section['peak_while_made'] = {'median': _median(peak), 'p90': _p90(peak), 'max': max(peak) if peak else None}
        out[kind] = section
    return out


def build_step(run, data_files, log=print):
    """build.py's step after a passed image build: RUN/npc-body-methods.json, the strip check's verdict and one summary
    line. Never fails."""
    try:
        report = measure(run, data_files, log=log)
        (Path(run) / REPORT).write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                        newline='\n')
    except Exception as error:          # noqa: BLE001 (a measurement never fails the build: said and kept)
        log('Body methods: not measured (%s: %s)' % (type(error).__name__, str(error)[:200]))
        return None
    if 'skipped' in report:
        log('Body methods: skipped (%s)' % report['skipped'])
        return report
    strip = report.get('strip')
    if strip:
        log('Body strip: %s; creatures: %d records carry a worn piece (drawn by no rule), %d with the weapon flag carry '
            'a held one (%d drawn by their item tag) (%s)' % (
                strip['line'], len(strip['creatures']['carry_worn_gear']), len(strip['creatures']['held_drawn_by_rule']),
                len(strip['creatures']['held_with_tag']), REPORT))
    island = report['island']
    log('Body methods: %d people; faces fused %d, from parts %d (%+.1f %%); fused models %d (%.1f MB), parts %d '
        '(%.1f MB); slot-mask layers %d faces (%.1f MB); %d over 1,024 faces with them (%s, %.1f s)' % (
            island['people'], island['fused_faces'], island['composed_faces'], island['faces_delta_pct'],
            island['fused_models'], island['ram_fused_models'] / 1e6, island['parts'], island['ram_parts'] / 1e6,
            island['hidden_faces'], island['ram_hidden_parts'] / 1e6, report['slot_mask_over_1024_faces'], REPORT,
            report['seconds']))
    m2 = report.get('method2', {}).get('dressed')
    if m2 and m2['bytes']['median'] is not None:
        log('Body methods: method 2 composed %d dressed bodies (%d refused): %.0f KB each (median, max %.0f KB), %.0f KB '
            'while made (max), %.2f ms to compose here (p90)' % (
                m2['composed'], sum(m2['refused'].values()), m2['bytes']['median'] / 1e3, m2['bytes']['max'] / 1e3,
                m2['peak_while_made']['max'] / 1e3, m2['ms']['p90']))
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('run', type=Path)
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--pack', type=Path, help='another person pack than the image\'s id1/npc-parts.awa')
    p.add_argument('--out', type=Path)
    a = p.parse_args(argv)
    report = measure(a.run, a.data_files, log=lambda line: print(line, flush=True), pack=a.pack)
    out = a.out or (a.run / REPORT)
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print('wrote %s' % out)
    if 'strip' in report:
        print('Body strip: %s' % report['strip']['line'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
