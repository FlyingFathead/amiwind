#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every placed person's recipe, for the body drawn from parts (NPC-PARTS-RUNTIME-59, docs/MODULAR_NPCS.md "Every
person's recipe (v0.0.72)"), and the build switch of the body's method.

The resident stages write a recipe table per place for the residents the engine could draw from parts in v0.0.59
(tools/npc_recipes.py write_tables): not the women of the human races, not the residents of the towns' own exterior
maps and of the actor table's exterior cells, and with the outfit's slot 0 and 1 as the head and hair, which under a
helmet is the helmet's part and nothing, so a body whose helmet is taken would be drawn with the race's first face
(NPC-RECIPE-HELMET-AS-HEAD-72). The image step writes id1/npc-parts.awa again here (image_step, once the image holds
its CHIM frame maps and its actor table) from every person the image places, standing or dead (the maps' actor rows,
the frame maps' included, and the actor table's placements, tools/actor_placed_census.py), each
with the record's own head and hair (BNAM, KNAM: the worn items cover them, as the engine's assembly does) and the
items the fused bake puts on (mwad.npc.outfit, the same rule and seed), in the area of its place: a room's number, or
the exterior cell the masters place its reference in (prepare_area_tables.build_recipes, the same layout and keys).
The stages' own tables stay in the image unchanged (no stage is keyed by this module); ROUTE 'stages' writes the pack
from them alone, the previous method.

The body's method (the design note of 3 December 2026; methods as switches): tools/build.py --npc-body-method N sets
AMIWIND_NPC_BODY_METHOD for the image step, which writes "aw_npc_body_method N" into id1/default-game.cfg for any N
but the default, 2:
  1  the fused model of each character, baked whole by the resident stages, whatever is taken from it
  2  (the default since v0.0.72-dev2) the fused model while nothing of what it wears changes; a body whose worn items
     change (a take, a steal, a script) is assembled from the player's parts and composed into one model (the engine:
     aw_npc_parts.c, step S3); a body the composer refuses keeps its fused model
  3  every resident from parts (measured after 2; not built)
  4  the slot mask: the fused model with the layers under each worn piece (costed in the note, not built)
3 and 4 are refused by the builder with their reason. The recipes and the parts a body from parts needs are in every
image whatever the method (about 1 MB), so one image runs 1 and 2 side by side (aw_npc_body_method in the console).
"""
import json
import os
import struct
import time
from pathlib import Path

ROUTE = 'census'                  # 'stages': the stages' own tables alone (prepare_area_tables.stage_recipes)
ROUTES = ('census', 'stages')
METHOD_ENV = 'AMIWIND_NPC_BODY_METHOD'
METHODS = {1: 'fused', 2: 'fused until changed, then parts', 3: 'every resident from parts',
           4: 'the slot mask'}
METHODS_REFUSED = {3: 'not built: every resident from parts is measured after method 2 (NPC-PARTS-RUNTIME-59, step S6)',
                   4: 'costed in the design note of 3 December 2026 and not built: +465 MB of image, +78 % memory per '
                      'resident model and 1,508 of 2,782 residents over the 1,024-face model limit'}
CVAR = 'aw_npc_body_method'
# the default since v0.0.72-dev2 (the maintainer's decision of 4 December 2026: untouched bodies cost nothing, and a
# looted body loses what was taken); the engine's aw_npc_body_method has the same default (aw_npc_parts.c)
DEFAULT_METHOD = 2
REPORT = 'npc-body-recipes.json'


def method(value=None):
    """The body's method of this build: VALUE, else AMIWIND_NPC_BODY_METHOD, else DEFAULT_METHOD. ValueError for an
    unknown one or one not built (METHODS_REFUSED, with its reason)."""
    raw = value if value is not None else os.environ.get(METHOD_ENV, str(DEFAULT_METHOD))
    try:
        n = int(str(raw).strip())
    except ValueError:
        raise ValueError('--npc-body-method: %r is not a number (%s)' % (raw, ', '.join(
            '%d %s' % kv for kv in METHODS.items())))
    if n not in METHODS:
        raise ValueError('--npc-body-method %d: no such method (%s)' % (n, ', '.join('%d %s' % kv for kv in METHODS.items())))
    if n in METHODS_REFUSED:
        raise ValueError('--npc-body-method %d (%s): %s' % (n, METHODS[n], METHODS_REFUSED[n]))
    return n


def config_line(n):
    """The default-game.cfg line of method N, '' for the default (DEFAULT_METHOD, the engine's own: the file stays as
    it was)."""
    return '' if n == DEFAULT_METHOD else '%s %d' % (CVAR, n)


def word(identifier):
    """An id as a recipe word (npc_recipes.word, the engine's rule)."""
    import npc_recipes
    return npc_recipes.word(identifier)


def record_head_hair(fields):
    """(head, hair) body ids an NPC record names (BNAM, KNAM), casefolded; '' for none."""
    from mwad.npc import text
    return text(fields, 'BNAM').casefold(), text(fields, 'KNAM').casefold()


def recipe_line(appearance, head, hair):
    """The recipe line of APPEARANCE (mwad.npc.outfit's) with the record's own HEAD and HAIR ('' none): the words of
    npc_recipes.recipe_line, whose head and hair are the outfit's slot 0 and 1 instead."""
    import npc_recipes
    items = [e['item'] for e in appearance.get('equipment', ()) if e.get('item')]
    if len(items) > npc_recipes.ITEMS_MAX:
        raise ValueError('%s wears %d items, over %d' % (appearance['id'], len(items), npc_recipes.ITEMS_MAX))
    words = ['N', word(appearance['id']), word(appearance['race']), '1' if appearance.get('female') else '0',
             word(head) if head else '-', word(hair) if hair else '-']
    return ' '.join(words + [word(i) for i in items])


def recipe_lines(kinds, ids):
    """({id casefold: line}, {id: why left out}) for the NPC records IDS (outfit with seed 0, as every resident bake)."""
    from mwad.npc import outfit
    lines, left = {}, {}
    for identifier in sorted({i.casefold() for i in ids}):
        fields = kinds['NPC_'].get(identifier)
        if fields is None:
            left[identifier] = 'not an NPC record of the masters'
            continue
        try:
            appearance = outfit(kinds, identifier)
            head, hair = record_head_hair(fields)
            lines[identifier] = recipe_line(appearance, head, hair)
        except ValueError as error:
            left[identifier] = str(error)[:120]
    return lines, left


def tables_of(placements, lines):
    """{area key: AWNB bytes} of PLACEMENTS [(area key, id)] with the recipe LINES; each table its own residents."""
    import npc_recipes
    by_area = {}
    for key, identifier in placements:
        line = lines.get(identifier.casefold())
        if line is not None:
            by_area.setdefault(key, {})[identifier.casefold()] = line
    out = {}
    for key, found in sorted(by_area.items()):
        text = '\n'.join([npc_recipes.RECIPE_FORMAT] + [found[i] for i in sorted(found)]) + '\n'
        out[key] = npc_recipes.table_bytes(text)
    return out


def exterior_refs(cells):
    """{reference number (str): (x, y)} of the masters' exterior cells (mwad.npc.load_master's cells)."""
    out = {}
    for cell in cells:
        for ref in cell.get('refs', ()):
            if 'number' in ref:
                out.setdefault(str(ref['number']), (cell['x'], cell['y']))
    return out


def presented_refs(master):
    """{reference number (str): (x, y)} of the references placed in the interior cells that behave like an exterior
    (Tribunal's Mournhold districts): the exterior grid cell the presented world puts each in (tools/
    presented_exterior.py: the cell's block by config/presented-exteriors.json and moved_position, the one move the
    presented master and its readers take, so the frame maps that place these people and this area cannot differ);
    {} for a master without such cells (the base game alone). MASTER: the merged master's bytes."""
    import presented_exterior as pe
    cells = pe.flagged_cells(master)
    if not cells:
        return {}
    places = pe.plan(cells, pe.load_config())
    out = {}
    for key, cell in cells.items():
        for group in cell['groups']:
            number = next((d for t, d in group if t == 'FRMR'), None)
            data = next((d for t, d in group if t == 'DATA' and len(d) == 24), None)
            if number is None or len(number) != 4 or data is None:
                continue
            x, y, z = struct.unpack_from('<3f', data)
            grid, _ = pe.moved_position(places[key]['offset'], x, y, z)
            out.setdefault(str(struct.unpack('<I', number)[0]), grid)
    return out


def placements_of(id1, kinds, cells, room_key, presented=None):
    """([(area key, NPC id)], counts): every person the image places, by its place's area: a map's actor rows (a room
    map by its number, ROOM_KEY(map name) -> key or None; any other map by the exterior cell the masters put the row's
    reference in, the presented world's for a district that behaves like an exterior: PRESENTED, presented_refs) and
    the actor table's placements (their cells). Creatures are left out. NPC-STRIP-ALL-72: before, the people of
    Mournhold's districts (their references are in interior cells, which the exterior cells do not hold) had no area:
    no recipe, so a body stripped there kept its fused model."""
    import actor_placed_census as census
    from map_files import map_files
    from prepare_focus import exterior_key
    refs = exterior_refs(cells)
    presented = presented or {}
    out, counts = [], {'map_rows': 0, 'room_rows': 0, 'exterior_rows': 0, 'presented_rows': 0, 'table_rows': 0,
                       'creatures': 0, 'no_area': 0, 'no_area_ids': []}
    for path in map_files(Path(id1) / 'maps'):
        room = room_key(path.stem)
        for f in census.map_rows(path):
            if f.get('classname') not in census.ACTOR_CLASSES or not f.get('aw_source_id'):
                continue
            identifier = f['aw_source_id'].casefold()
            if identifier not in kinds['NPC_']:
                counts['creatures'] += 1
                continue
            counts['map_rows'] += 1
            if room is not None:
                out.append((room, identifier))
                counts['room_rows'] += 1
            elif f.get('aw_ref', '') in refs:
                out.append((exterior_key(*refs[f['aw_ref']]), identifier))
                counts['exterior_rows'] += 1
            elif f.get('aw_ref', '') in presented:
                out.append((exterior_key(*presented[f['aw_ref']]), identifier))
                counts['presented_rows'] += 1
            else:
                counts['no_area'] += 1
                if len(counts['no_area_ids']) < 40:
                    counts['no_area_ids'].append('%s (%s)' % (identifier, path.name))
    table = Path(id1) / 'maps' / census.TABLE
    if table.is_file():
        import re
        from chim.actors import read_table
        _, tcells, records, bases, _ = read_table(table.read_bytes())
        ids = []
        for base in bases:
            m = re.search(r'"aw_source_id"\s+"([^"]*)"', base.get('text') or '')
            ids.append(m.group(1).casefold() if m else '')
        for (x, y), first, n in tcells:
            for rec in records[first:first + n]:
                identifier = ids[rec['base']] if 0 <= rec['base'] < len(ids) else ''
                if identifier not in kinds['NPC_']:
                    counts['creatures'] += bool(identifier)
                    continue
                out.append((exterior_key(x, y), identifier))
                counts['table_rows'] += 1
    return out, counts


def record_names(kinds):
    """{id hash: record id} of every NPC record (the recipes' key, npc_recipes.id_hash; an id that is no plain ASCII word
    has no recipe and is left out): the names a report gives for the hashes of a recipe table."""
    import npc_recipes
    names = {}
    for identifier in kinds.get('NPC_', ()):
        try:
            names.setdefault(npc_recipes.id_hash(identifier), identifier)
        except ValueError:
            pass
    return names


def build(id1, data_files, numbers=None, planned=None):
    """(pack bytes, report, names): id1/npc-parts.awa of every person the image places (ROUTE 'census'); NAMES {id
    hash: record id} of the masters' NPC records (record_names). NUMBERS: {folded interior name: number} is not needed:
    a room map's number comes from its world entity or PLANNED {map: number}."""
    import prepare_focus  # noqa: F401  (puts src/ on the path for mwad)
    from mwad.masters import master_path
    from mwad.npc import load_master
    from prepare_area_tables import build_recipes, room_number
    t0 = time.time()
    print('=== PHASE 1/3: person recipes: the masters ===', flush=True)
    merged = master_path(Path(data_files))
    kinds, cells, _ = load_master(merged)
    presented = presented_refs(merged.read_bytes())
    print('=== PHASE 2/3: person recipes: every person the image places (%.1f s) ===' % (time.time() - t0), flush=True)
    rooms = {}

    def room_key(name):
        if name not in rooms:
            rooms[name] = room_number(id1, name, planned)
        return rooms[name]

    placements, counts = placements_of(id1, kinds, cells, room_key, presented)
    lines, left = recipe_lines(kinds, {i for _, i in placements})
    print('=== PHASE 3/3: person recipes: %d placements of %d records, the tables (%.1f s) ===' % (
        len(placements), len(lines), time.time() - t0), flush=True)
    tables = tables_of(placements, lines)
    payload, report = build_recipes(tables)
    females = sum(1 for line in lines.values() if line.split(' ')[3] == '1')
    report.update(route='census', placements=len(placements), records=len(lines), records_left=left,
                  female_records=females, counts=counts, seconds=round(time.time() - t0, 1))
    return payload, report, record_names(kinds)


def stage(id1, out, data_files, previous=None, planned=None):
    """The image step's write (image_step, from build_aga.finalize_image once the image holds its CHIM frame maps and
    its actor table): id1/npc-parts.awa of every person, ROUTE 'census', in place of the stages' pack (stage_recipes);
    PREVIOUS the stages' pack report. A resident of the stages' pack the person tables lack is reported by name
    (stages_residents_without_recipe) and the build goes on: the pack is read only by method 2 of the body and
    dbg camera npcs, and a body without a recipe keeps its fused model under both
    (PERSON-RECIPES-BEFORE-FRAME-MAPS-72: before, a ValueError stopped the image step). The report in
    OUT/npc-body-recipes.json."""
    id1 = Path(id1)
    if ROUTE not in ROUTES:
        raise ValueError('npc_body_recipes.ROUTE must be one of %s: %r' % (ROUTES, ROUTE))
    if ROUTE == 'stages' or not data_files:
        return None
    from prepare_area_tables import planned_numbers, table_hashes
    if planned is None:
        # the room numbers the image step stamps into the maps later (as stage_recipes plans them for its rooms)
        from map_files import map_files
        planned = planned_numbers([p.stem for p in map_files(id1 / 'maps')], data_files)
    old = set()
    pack = id1 / 'npc-parts.awa'
    if pack.is_file():
        raw = pack.read_bytes()
        areas = struct.unpack_from('<I', raw, 4)[0]
        for i in range(areas):
            _, at, size = struct.unpack_from('<III', raw, 16 + 12 * i)
            old.update(table_hashes(raw[at:at + size]))
    payload, report, names = build(id1, data_files, planned=planned)
    new = {struct.unpack_from('<I', payload, report['index_bytes'] + 8 * i)[0] for i in range(report['residents'])}
    lost = ['%s (%08x)' % (names.get(h, 'no NPC record'), h) for h in sorted(old - new)]
    report.update(stages_residents=len(old), stages_residents_kept=len(old & new),
                  stages_residents_without_recipe=lost, file='id1/npc-parts.awa')
    pack.write_bytes(payload)
    if lost:
        print('[areas] person recipes: %d residents of the stages\' tables have no recipe in the person tables; they '
              'keep their fused model under every method: %s' % (len(lost), ', '.join(lost)), flush=True)
    print('[areas] person recipes: %d areas, %d residents (%d records, %d women; the stages had %d), %d bytes (index %d, '
          'directory %d); left out: %d placements without an area, %d records without a recipe (%.1f s)' % (
              report['areas'], report['residents'], report['records'], report['female_records'], len(old),
              report['bytes'], report['index_bytes'], report['directory_bytes'], report['counts']['no_area'],
              len(report['records_left']), report['seconds']), flush=True)
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / REPORT).write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    return report


def write_config(id1, n):
    """Method N's line at the end of ID1/default-game.cfg (nothing for 1); the line written, '' for none."""
    line = config_line(n)
    if not line:
        return ''
    path = Path(id1) / 'default-game.cfg'
    raw = path.read_bytes() if path.is_file() else b''
    if raw and not raw.endswith(b'\n'):
        raw += b'\n'
    path.write_bytes(raw + line.encode('ascii') + b'\n')
    return line


OVERRIDES = Path(__file__).resolve().parents[1] / 'config' / 'npc-body-method-overrides.json'
OVERRIDES_FILE = 'npc-body-methods.txt'
OVERRIDE_METHODS = (1, 2)         # the built ones


def overrides_text(config=None):
    """The per-character methods (NPC-PARTS-RUNTIME-59 step S3): config/npc-body-method-overrides.json "overrides", a
    record id or a fused model path (progs/a_*.mdl) to a built method (1 or 2), as the engine reads them (AWBM1, one
    "<name> <method>" a line, a space written '|', sorted); '' when there are none. ValueError for a method not built
    or a malformed file."""
    data = json.loads(Path(config or OVERRIDES).read_text(encoding='utf-8'))
    if data.get('schema') != 1 or not isinstance(data.get('overrides'), dict):
        raise ValueError('%s: schema 1 with an "overrides" object expected' % (config or OVERRIDES))
    lines = []
    for name, n in sorted(data['overrides'].items(), key=lambda kv: kv[0].casefold()):
        if n not in OVERRIDE_METHODS or isinstance(n, bool):
            raise ValueError('%s: %s %r: only the built methods %s' % (config or OVERRIDES, name, n, OVERRIDE_METHODS))
        text = name.strip().casefold().replace(' ', '|')
        if not text or len(text) > 120 or not text.isascii():
            raise ValueError('%s: %r is no record id or model path' % (config or OVERRIDES, name))
        lines.append('%s %d' % (text, n))
    return 'AWBM1\n' + ''.join(line + '\n' for line in lines) if lines else ''


def write_overrides(id1, config=None):
    """ID1/npc-body-methods.txt from the overrides, only when there are any; the lines written (0: no file)."""
    text = overrides_text(config)
    if not text:
        return 0
    (Path(id1) / OVERRIDES_FILE).write_bytes(text.encode('ascii'))
    return text.count('\n') - 1


def image_step(id1, out, data_files):
    """The image step's part of the body (tools/build_aga.py finalize_image): every placed person's recipe (stage), the
    body's method line (write_config) and the per-character methods (write_overrides). Called once the image holds its
    CHIM frame maps and its actor table, the files that place the people of the towns, the regions and the stores
    (PERSON-RECIPES-BEFORE-FRAME-MAPS-72: run from the Wander tables' step before them, the person tables lacked every
    person placed only there: 2,739 placements in the first v0.0.72-dev1 build, 3,579 on the finished v0.0.71 image,
    and the Seyda Neen residents of the stages' tables among those missing). It writes only the pack, and a cfg line or
    the overrides file only for what was chosen beside the default method. The person recipes' report, or None (no
    data files, ROUTE 'stages')."""
    report = stage(id1, out, data_files)
    write_config(id1, method())
    write_overrides(id1)
    return report
