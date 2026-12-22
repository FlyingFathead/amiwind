# SPDX-License-Identifier: GPL-3.0-only
"""The rooms' fine dressing (WORLD-OBJECT-PARITY-SWEEP-72, PRISON-SHIP-DRESSING-LEFT-OUT-69; docs/chim/INTERIOR_STORE.md
"The rooms' fine dressing").

The interior converter leaves a room's small decorations out of its scenery (mwad.interior.omission_reason, 'fine
dressing deferred': a model naming furn_bone, furn_de_rope, shack_hook or shack_basket: bones, skulls, ribs, stakes,
ropes, hooks, hanging baskets). The room stages keep that rule as it is (tools/chim_room_batches.py build_shell,
prepare_area.build_room) and list every such reference in the room's conversion record ('omitted', its reason). The CHIM
rooms stage (tools/chim/interior.py build) alone carries them back, by the method room_dressing_env.room_fine_dressing
(the builder option --room-fine-dressing, else the method's own settings file), so no other stage keys it:

  deferred  none: the store and every room record as before, byte for byte (the method up to v0.0.72-dev1)
  carried   every one, whatever it costs: a room may then need the 32 MB minimum where it fitted the 16 MB baseline
  budget    (the default) per room record, the cheapest placements first (a model placed several times before one
            placed once), within the room's own headroom at its Fast RAM class without them: a room that fits the
            16 MB baseline keeps fitting it, a 32 MB room keeps fitting the 32 MB minimum with the same growth. The
            headroom is the room heap gate's own figure (chim.heap.room_blocks and room_heap on the store written
            without any dressing, as the stage's early room heap check measures it), less ROOM_MAP_RESERVE (below)

How (build):
  1. export      one scenery export of every room's fine dressing (prepare_scenery.export_refs with the room stages' own
                 settings: original units, 128-texel textures), OUT/work/fine-dressing/source: each reference read from
                 the game data as the room stages read it (mwad.interior.read_interiors) and moved by its room's own
                 recentring (the offset between a reference the room's scenery export holds and the same reference in
                 the game data: town_interiors.recentre_cell moves every position of a room alike)
  2. room input  chim.interior.room_input takes the room's dressing with the export's models after its own (merge, the
                 town flora's way, chim.build.add_town_flora), so the meshes, variants and textures are CHIM units as
                 every room model's (content keyed, reused across builds)
  3. fit         the store's last step: every record is measured in the store as written without any dressing (its own
                 models and its end poses: the class the room has without the dressing); the dressing each record
                 carries is chosen (select); the chosen models are stored after everything else (packs of their own)
                 and each record gets its dressing placements after its own
  4. verify      after the stage's early room heap check (the whole store with the dressing): under budget a room whose
                 Fast RAM class or 32 MB growth moved stops the stage, named; the image's room heap gate, the check of
                 record, compares the class of every room that carries dressing again (image_check)

OUT/fine-dressing.json (REPORT) holds the method, every record's class before and after and, per room, its candidates,
what it carries and what it leaves out; tools/world_parity.py reads it for the census's reason classes.

The rooms' effect sheets (chim.room_effects, EFFECT-ACTIVATORS-DRAWN-72): the effect activators whose model has a drawn
shape (the waterfall sheets, the lava vents, the Mournhold waterfalls, the Dwemer steam pipes) ride with the dressing
(room_references SHEETS: read in the same pass, exported, merged, measured and chosen by the same method, as one more
candidate of their room); the report names them ('effect_sheets': their numbers, how many carried).
"""
import hashlib
import json
from pathlib import Path

RULE = 'fine dressing deferred'
EXPORT = 'fine-dressing'
REPORT = 'fine-dressing.json'
FORMAT = 'aw-fine-dressing-1'
# The room map's own bytes, which the early room heap check counts as none (the room map at its smallest), take the
# image's zone down in steps of 16 KiB (engine_limits.whole_map_zone rounds the zone down to 16 KiB): over the 1,321
# rooms of the whole-world build 719e0c2 the image's figure was the early one or 16 KiB under it. Twice that is kept
# free in every room the budget dresses; the image's room heap gate checks the class again (image_check).
ROOM_MAP_RESERVE = 32 * 1024
# The rooms without dressing: the store index every room loads grows by a row per model, texture and pack the dressing
# adds (chim.heap ROOM_INDEX_ASSET, ROOM_INDEX_ROW); each such room keeps that growth and one zone step free at its
# class, the measured difference above, and the image's gate checks them exactly (image_check).
ZONE_STEP = 16 * 1024
SIXTEEN, THIRTY_TWO = '16 MB', '32 MB'


def _log(msg):
    print('[chim rooms] fine dressing: ' + msg, flush=True)


def candidates(work):
    """Reference numbers of a room's fine dressing: the rows of its conversion record's 'omitted' list with RULE (the
    room stage's own selection), sorted; none for a room without a record (an empty room's record lists none)."""
    try:
        conversion = json.loads((Path(work) / 'conversion.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    return sorted({int(row['reference']) for row in conversion.get('omitted') or () if row.get('reason') == RULE})


def room_references(data_files, works, dressing=True, sheets=False, effects=None):
    """({room: [reference]}, {room: why not}): the fine dressing references of the room work folders WORKS, read from
    the game data as the room stages read them (mwad.interior.read_interiors: each reference with its base record),
    each moved by its room's own recentring, its room's name as its scene group. A room whose scenery export holds no
    reference of its cell, or a candidate the cell does not hold live, is named in the second result.

    The rooms' effect activators (chim.room_effects, EFFECT-ACTIVATORS-DRAWN-72) are read in the same pass over the
    master: SHEETS adds those whose model has a drawn shape (room_effects.is_sheet) to the room's references, carried
    by the method as the dressing is; EFFECTS (a dict, filled when given) gets {room: {'offset': its recentring, 'refs':
    every effect activator of the room as the game data holds it}} for the room's effect rows. DRESSING: the fine
    dressing's own candidates (False: only the effect activators)."""
    from chim import room_effects
    from mwad.interior import read_interiors
    from mwad.masters import master_path
    from mwad.paths import resolve_data_files
    data_files = resolve_data_files(data_files)
    want_effects = sheets or effects is not None
    wanted, extra, cells = {}, {}, {}
    for work in map(Path, works):
        numbers = candidates(work) if dressing else []
        more = room_effects.effect_numbers(work) if want_effects else []
        if numbers or more:
            wanted[work], extra[work] = numbers, more
            cells[work] = json.loads((work / 'conversion.json').read_text(encoding='utf-8'))['cell']
    if not wanted:
        return {}, {}
    names = list(dict.fromkeys(cells.values()))
    found = dict(zip(names, read_interiors(master_path(data_files), names)))
    out, skipped = {}, {}
    for work, numbers in wanted.items():
        by_number = {r['number']: r for r in found[cells[work]]['refs']}
        index = json.loads((work / 'source/scenery-index.json').read_text(encoding='utf-8'))
        offset = recentring(index['references'], by_number)
        if offset is None:
            skipped[work.name] = 'its scenery export holds no reference of its cell'
            continue
        live = [by_number[n] for n in extra[work] if n in by_number and not by_number[n].get('deleted')
                and by_number[n].get('position') and room_effects.is_effect(by_number[n])]
        if effects is not None and live:
            effects[work.name] = {'offset': offset, 'refs': live}
        if sheets:
            numbers = sorted(set(numbers) | {r['number'] for r in live if room_effects.is_sheet(r)})
        rows, missing = [], []
        for number in numbers:
            ref = by_number.get(number)
            if ref is None or ref.get('deleted') or not ref.get('position'):
                missing.append(number)
                continue
            rows.append(dict(ref, position=[float(ref['position'][k]) - offset[k] for k in range(3)],
                             scene_groups=[work.name]))
        if missing:
            skipped[work.name] = 'references not live in its cell: %s' % ', '.join(map(str, missing[:8]))
        if rows:
            out[work.name] = rows
    return out, skipped


def recentring(exported, by_number):
    """The offset (original units) a room's scenery export moved its references by: the game data's position less the
    exported one, of the first exported reference the cell holds (BY_NUMBER: the cell's references); None if none."""
    for ref in exported:
        source = by_number.get(ref['number'])
        if source is not None and source.get('position') and ref.get('position'):
            return [float(source['position'][k]) - float(ref['position'][k]) for k in range(3)]
    return None


def export(data_files, folder, by_room, jobs=1):
    """One scenery export of every room's fine dressing into FOLDER/source (prepare_scenery.export_refs with the room
    stages' settings: no centre, an 8192-unit study radius, 128-texel textures; each room's references a scene group of
    their own, each mesh with the room converter's visual profile, prepare_area.interior_visual_profile). Returns the
    export's scenery index (its errors refuse the stage, named)."""
    from mwad.paths import resolve_data_files
    from prepare_area import interior_visual_profile
    from prepare_scenery import export_refs
    data_files = resolve_data_files(data_files)
    refs, groups = [], {}
    for room in sorted(by_room):
        rows = sorted(by_room[room], key=lambda r: r['number'])
        profiles = {}
        for ref in rows:
            model = 'meshes/' + ref['model'].replace('\\', '/').lower()
            profile = interior_visual_profile(model, 'balmora')       # the batch rooms' policy (chim_room_batches)
            if profile is not None:
                profiles[model] = profile
        groups[room] = {'references': [r['number'] for r in rows], 'visual_profiles': profiles}
        refs += rows
    source = Path(folder) / 'source'
    export_refs(data_files, source, refs, groups, [0, 0, 0], 8192, 128, {'cell': 'the rooms\' fine dressing'},
                jobs=max(1, int(jobs or 1)))
    index = json.loads((source / 'scenery-index.json').read_text(encoding='utf-8'))
    if index['errors']:
        raise ValueError('CHIM rooms: the fine dressing export refused %d models: %s' % (
            len(index['errors']), '; '.join('%s: %s' % (e['source'], e['error']) for e in index['errors'][:6])))
    return index


def room_parts(index, archive):
    """{room: its part of the dressing export}: the export's models, textures and archive, and the room's own
    references (its scene group), for chim.interior.room_input (merge)."""
    by_room = {}
    for ref in index['references']:
        for room in ref.get('scene_groups') or ():
            by_room.setdefault(room, []).append(ref)
    profiles = {name: profile for group in index.get('groups', {}).values()
                for name, profile in group.get('visual_profiles', {}).items()}
    return {room: {'archive': str(archive), 'models': index['models'], 'textures': index['textures'],
                   'profiles': profiles, 'references': refs} for room, refs in by_room.items()}


def merge(index, part):
    """(index, numbers): a room's scenery index with its fine dressing PART (room_parts) after its own, as the town
    flora joins a town (chim.build.add_town_flora): the export's textures after the room's, its models after the room's
    with their own archive ('_archive') and their texture indices moved past the room's textures, the room's dressing
    references after its own, each pointing at its model's new index, and a scene group naming them with the meshes'
    profiles. NUMBERS: the dressing reference numbers. The room's own models, textures and references keep their
    indices, so their units and keys are as without the dressing."""
    first_model, first_texture = len(index['models']), len(index['textures'])

    def moved(i):
        return None if i is None else int(i) + first_texture
    models = list(index['models']) + [
        dict(m, _archive=part['archive'], textures=[moved(t) for t in m.get('textures') or ()],
             materials=[dict(x, texture_index=moved(x.get('texture_index'))) for x in m['materials']])
        for m in part['models']]
    refs = [dict(r, model_index=int(r['model_index']) + first_model) for r in part['references']]
    groups = dict(index.get('groups') or {})
    groups[RULE] = {'references': [r['number'] for r in refs], 'visual_profiles': dict(part.get('profiles') or {})}
    merged = dict(index, models=models, textures=list(index['textures']) + list(part['textures']),
                  references=list(index['references']) + refs, groups=groups)
    return merged, [r['number'] for r in refs]


def split(room):
    """(the room input with its spec's placements less the dressing, the dressing part kept for fit or None): ROOM is
    chim.interior.room_input's result; its 'fine_dressing' lists the dressing reference numbers it placed. The part
    keeps only what storing the dressing needs: its placements, their variants and textures, light levels and tints."""
    numbers = set(room.get('fine_dressing') or ())
    if not numbers:
        return room, None
    from chim.cut import source_ref
    spec = room['spec']
    own = [p for p in spec['placements'] if source_ref(p['ref']) not in numbers]
    dress = [p for p in spec['placements'] if source_ref(p['ref']) in numbers]
    keys = list(dict.fromkeys(p['variant'] for p in dress))
    variants = {k: spec['variants'][k] for k in keys}
    textures = {t: spec['textures'][t] for k in keys for t in spec['variants'][k].get('texture_keys') or ()}
    part = {'placements': dress, 'variants': variants, 'textures': textures, 'cell': room.get('cell'),
            'levels': {p['ref']: room['levels'].get(p['ref'], 0) for p in dress},
            'tints': {p['ref']: (room.get('tints') or {}).get(p['ref'], 0) for p in dress},
            'numbers': sorted(numbers)}
    return dict(room, spec=dict(spec, placements=own)), part


# ------------------------------------------------------------------------------------------------ the room heap

def heap_limits(sizes):
    """The limits the early room heap check measures every room with (chim.heap.room_store_heap: the room map at its
    smallest and the measured client allocations after it)."""
    from chim.heap import _a16, room_zone_limits
    from engine_limits import MEASURED_HUNK
    before = MEASURED_HUNK['before_map_bytes'] + _a16(sizes['hunk'])
    after = MEASURED_HUNK['client_per_map_bytes']
    return dict(room_zone_limits(before, after), before_zone_bytes=before, after_zone_bytes=after)


_INDEX = {}


def _measure_task(task):
    """One record of the store in OUT, measured as chim.heap.room_store_heap measures it (a pool worker): (name, the
    gate's report, its blocks, its placement count)."""
    from chim import format as F
    from chim.heap import room_blocks, room_heap
    from chim.interior import STORE
    from chim.room_records import read_room_record
    out, name, sizes, limits = task
    root = Path(out) / STORE
    if _INDEX.get('root') != str(root):
        _INDEX.update(root=str(root), index=F.read_index((root / 'world.cwi').read_bytes()))
    room = dict(read_room_record((root / 'rooms' / (name + '.crm')).read_bytes()), store=STORE, room=name)
    blocks = room_blocks(out, room, sizes, _INDEX['index'])
    return name, room_heap(blocks, limits, True), blocks, len(room['placements'])


def measure(out, sizes, names, jobs=1):
    """{record: (report, blocks, placements)} of the records NAMES of the store written in OUT (largest first on JOBS
    workers), each as the early room heap check measures it."""
    from build_parallel import ordered_map
    from chim.interior import STORE
    limits = heap_limits(sizes)
    tasks = [(str(out), n, sizes, limits) for n in names]
    return {n: (r, b, k) for n, r, b, k in ordered_map(
        _measure_task, tasks, max(1, int(jobs or 1)),
        cost=lambda t: (Path(t[0]) / STORE / 'rooms' / (t[1] + '.crm')).stat().st_size)}


def class_of(report):
    """A room's Fast RAM class by the gate's report: '16 MB' (fits the baseline), '32 MB' (fits only the minimum) or
    None (fits neither: the gate stops the build)."""
    if report.get('fits_zone'):
        return SIXTEEN
    return THIRTY_TWO if report.get('ok') else None


def growth(report):
    """The steps the room grows by on the 32 MB minimum (its allocator walk), () when one bank holds it."""
    walk = report.get('walk_32mb')
    return tuple(walk.get('grown') or ()) if isinstance(walk, dict) else ()


def headroom(report, cls):
    """The room's headroom at its class: the 16 MB zone (and Hunk rest) less its need without the prefetch table, or
    what the 32 MB minimum gives a room less its need."""
    if cls == SIXTEEN:
        return int(report['zone_room_bytes']) - int(report['need_16mb_bytes'])
    return int(report['headroom_32mb_bytes'])


def record_request(record_file, placements, models, sizes):
    """The record block's request of a room, as chim.heap.room_blocks counts it: the file 4-aligned, then per placement
    its entity and chim_place_t past it and nine floats, a pointer per model."""
    from chim.heap import ROOM_PLACE_EXTRA
    return ((int(record_file) + 3) & ~3) + placements * (sizes['entity'] + ROOM_PLACE_EXTRA) + 36 * placements + \
        4 * models


def extend(base, placements, items, index_growth, sizes):
    """The blocks of a room (BASE: chim.heap.room_blocks of its record, PLACEMENTS of them) with ITEMS added (each an
    item of costs: its store model, the model's request and textures, its placements), and the store index grown by
    INDEX_GROWTH bytes: the record grows by a placed record per placement and a model id per new model (P.PLACEMENT,
    chim.interior.room_record), a model or texture the room lists already is not added again."""
    from chim import placed as P
    models = list(base['models'])
    listed = {m for m, _, _ in models}
    textures = dict(base['textures'])
    added_places = added_models = 0
    for item in items:
        added_places += item['placements']
        if item['model'] not in listed:
            listed.add(item['model'])
            models.append((item['model'], item['bytes'], tuple(item['textures'])))
            added_models += 1
        for tid, request in item['textures'].items():
            textures.setdefault(tid, request)
    record_file = int(base['record_file_bytes']) + added_places * P.PLACEMENT.size + added_models * 4
    return dict(base, models=models, textures=textures, record_file_bytes=record_file,
                record=record_request(record_file, placements + added_places, len(models), sizes),
                index=int(base['index']) + int(index_growth))


def keeps_class(report, cls, before, reserve, walked=True):
    """True when REPORT (chim.heap.room_heap of a room with dressing) keeps the class CLS the room had before (BEFORE:
    its report then) with RESERVE bytes still free: a 16 MB room within the zone, a 32 MB room within the minimum with
    its largest model in one block and, WALKED (the report has the allocator walk), the same growth steps."""
    if cls == SIXTEEN:
        return report['need_16mb_bytes'] + reserve <= report['zone_room_bytes'] and bool(report['fits_zone'])
    return (report['need_bytes'] + reserve <= report['min_fast_room_bytes'] and bool(report['ok'])
            and report['largest_model_bytes'] <= report['block_bytes_min_fast']
            and (not walked or growth(report) == growth(before)))


def order(items, base_textures, sizes):
    """ITEMS cheapest a placement first: the model's block, the blocks of its textures the room does not list yet, and
    its placed records, over its placements (a model placed several times before one placed once); ties by the first
    reference number."""
    from chim import placed as P
    from chim.heap import ROOM_PLACE_EXTRA, room_block

    def cost(item):
        bytes_ = room_block(item['bytes']) + sum(room_block(r) for t, r in item['textures'].items()
                                                 if t not in base_textures)
        bytes_ += item['placements'] * (P.PLACEMENT.size + sizes['entity'] + ROOM_PLACE_EXTRA + 36)
        return (bytes_ / max(1, item['placements']), min(item['refs']))
    return sorted(items, key=cost)


def select(base, placements, items, limits, cls, before, index_growth, sizes, reserve=ROOM_MAP_RESERVE, walk=True):
    """The items one room record carries under the budget: ITEMS (cheapest first, order) taken one by one while the
    room heap gate's own figure (chim.heap.room_heap on the blocks with them, extend) keeps the room in its class CLS
    with RESERVE free (keeps_class); an item that does not fit is passed over and the next one tried. The sums decide
    the way; the chosen set is then walked through the engine's allocator (WALK) and, should the walk refuse it, items
    are taken off the end until it keeps the class. Returns (chosen items, the report with them)."""
    from chim.heap import room_heap
    chosen = []
    report = room_heap(extend(base, placements, [], index_growth, sizes), limits, False)
    for item in items:
        trial = room_heap(extend(base, placements, chosen + [item], index_growth, sizes), limits, False)
        if keeps_class(trial, cls, before, reserve, walked=False):
            chosen.append(item)
            report = trial
    while chosen and walk:
        report = room_heap(extend(base, placements, chosen, index_growth, sizes), limits, True)
        if keeps_class(report, cls, before, reserve):
            break
        chosen.pop()
    return chosen, report


# ------------------------------------------------------------------------------------------------ the store

def clone(store):
    """A store to try models in: the same records, its containers copied (the bytes shared), so adding to it leaves
    STORE as it is."""
    import copy
    twin = copy.copy(store)
    for name, value in vars(store).items():
        if isinstance(value, (dict, list)):
            setattr(twin, name, copy.copy(value))
    return twin


def costs(trial, part, sizes):
    """The dressing PART of one record as items (select): per variant its store model in the store TRIAL (added there),
    the model's request as chim.heap.room_blocks counts it, its textures' requests, its placements and references."""
    from chim import format as F
    from chim.cut import source_ref
    from chim.heap import ROOM_MODEL_EXTRA, image_bytes, texture_bytes
    items = []
    for key, variant in part['variants'].items():
        mid = trial.model_id(variant, part['textures'])
        lumps = F.read_brush_image(trial.model_records[mid][1])
        tids = F.read_texture_refs(lumps[2])
        textures = {t: texture_bytes(trial.texture_records[t][2], trial.texture_records[t][3], sizes) - sizes['hunk']
                    for t in tids}
        refs = [source_ref(p['ref']) for p in part['placements'] if p['variant'] == key]
        items.append({'key': key, 'model': mid, 'bytes': image_bytes(lumps, sizes, point_hull_only=True) -
                      sizes['hunk'] + ROOM_MODEL_EXTRA, 'textures': textures, 'placements': len(refs), 'refs': refs})
    return items


def index_growth_bound(store, trial, packs):
    """The bytes the store index grows by at most when the tail of TRIAL (every candidate model and texture past
    STORE's) is stored in PACKS new pack files (chim.heap ROOM_INDEX_ROW a file, ROOM_INDEX_ASSET an asset)."""
    from chim.heap import ROOM_INDEX_ASSET, ROOM_INDEX_ROW
    assets = (len(trial.model_records) - len(store.model_records)) + \
        (len(trial.texture_records) - len(store.texture_records))
    return assets * ROOM_INDEX_ASSET + packs * ROOM_INDEX_ROW


def store_dressing(store, out, name, part, keys, rows):
    """The chosen variants KEYS of record NAME's dressing PART into STORE (after every room's own models; a model
    stored before is shared) and its record OUT/<store>/rooms/<name>.crm rewritten: its own models and placements
    first, as written, then the dressing's new models and placed records (Store.add_room's records: the record box,
    the light level and tint). ROWS: the stage's receipt rows by record name (placements, models, record bytes and
    SHA-256 follow); a record with end poses gets the same parts for chim.anim_poses.store_poses."""
    import struct
    from chim import format as F
    from chim import placed as P
    from chim.interior import PACK_BYTES, STORE, record_reach, room_record, with_light
    from chim.room_records import ROOM_BLOCK, ROOM_KIND
    from chim.world import stored_box
    path = Path(out) / STORE / 'rooms' / (name + '.crm')
    data = path.read_bytes()
    head = F.read_header(data, ROOM_KIND)
    v = ROOM_BLOCK.unpack_from(data, F.HEADER.size)
    bounds = (tuple(v[0:3]), tuple(v[3:6]))
    ids = list(struct.unpack_from('>%dI' % v[6], data, head['directory']))
    at = head['data']
    records = [data[at + i * P.PLACEMENT.size:at + (i + 1) * P.PLACEMENT.size] for i in range(head['count'])]
    chosen, added = set(keys), []
    placed = {}
    for p in part['placements']:
        if p['variant'] not in chosen:
            continue
        variant = part['variants'][p['variant']]
        if p['variant'] not in placed:
            placed[p['variant']] = store.model_id(variant, part['textures'])
            if store.current_bytes >= PACK_BYTES:
                store.close_pack()
        mid = placed[p['variant']]
        if mid not in ids:
            ids.append(mid)
            added.append(mid)
        angles = p.get('angles') or (0.0, p['yaw'], 0.0)
        # the record box as Store.add_room stores it: the drawn box holding the model's collision where it reaches
        # past (chim.interior.record_reach, ROOM-COLLISION-OUTSIDE-RECORD-BOX-76)
        box = stored_box(*P.placed_box(p['origin'], angles,
                                       *record_reach(variant['lo'], variant['hi'], variant.get('lumps'))))
        rec = P.placement(len(records), p['ref'], mid, p['origin'], angles, 0, 0, 0, box, 1, p.get('story_hidden', False))
        records.append(with_light(rec, part['levels'].get(p['ref'], 0), part['tints'].get(p['ref'], 0)))
    new = room_record(bounds, ids, records)
    path.write_bytes(new)
    row = rows.get(name)
    if row is not None:
        row.update(placements=len(records), models=len(ids), record_bytes=len(new),
                   record_sha256=hashlib.sha256(new).hexdigest())
    parts = getattr(store, 'pose_parts', {})
    if name in parts:
        parts[name] = (parts[name][0], ids, records, parts[name][3])
    return added


def choose(method, items_of, measured, sizes, growth_bound, reserve=ROOM_MAP_RESERVE, step=ZONE_STEP, walk=True,
           limits=None):
    """(chosen {record: [variant keys]}, rows {record: its class and headroom}, status) by METHOD: ITEMS_OF {record:
    costs' items}; MEASURED {record: (the gate's report, blocks, placements)} of EVERY record of the store without
    dressing (none: not measured); GROWTH_BOUND: the store index growth when every candidate is stored. carried: every
    item; budget: per record the cheapest first within its class (select) with RESERVE free, and only while every
    record without dressing keeps STEP (one zone step of 16 KiB) and the index growth free at its class (the store
    index grows for every room), else nothing; budget not measured: nothing. LIMITS: the early check's (heap_limits)
    unless given."""
    if method == 'carried':
        return {name: [i['key'] for i in items] for name, items in items_of.items()}, {}, 'carried: every one'
    if method != 'budget':
        return {}, {}, '%s: none carried' % method
    if sizes is None or not measured:
        return {}, {}, 'not measured: no Amiga SDK given (--sdk): the budget carries nothing'
    undressed = [(headroom(r, class_of(r)) - step, n) for n, (r, _, _) in measured.items()
                 if n not in items_of and class_of(r)]
    tight = min(undressed, default=(None, None))
    if tight[0] is not None and tight[0] < growth_bound:
        return {}, {}, ('not carried: the store index would grow by up to %d bytes, and room %s keeps %d bytes free at '
                        'its class past one zone step' % (growth_bound, tight[1], tight[0]))
    limits = limits or heap_limits(sizes)
    chosen, rows = {}, {}
    for name in sorted(items_of):
        if name not in measured or not class_of(measured[name][0]):
            continue
        before, base, placements = measured[name]
        cls = class_of(before)
        picked, after = select(base, placements, order(items_of[name], base['textures'], sizes), limits, cls, before,
                               growth_bound, sizes, reserve, walk)
        chosen[name] = [i['key'] for i in picked]
        rows[name] = {'class': cls, 'headroom_before': headroom(before, cls),
                      'headroom_after_estimate': headroom(after, cls)}
    return chosen, rows, 'budget: each room within its headroom at its class (%d bytes kept free; the least free room ' \
        'without dressing %s, %d bytes past one zone step)' % (reserve, tight[1], tight[0] if tight[0] else 0)


def fit(store, out, method, parts, rows, sdk=None, sizes=None, jobs=1, written=False):
    """The stage's fine dressing step, the last of the store (chim.interior.build: after every room's own models and the
    end poses, so a room's class before is the class it has without the dressing): PARTS {record: split's part}, ROWS
    {record: receipt row}. Measures every record of the store as written (WRITTEN: the caller wrote it; else written
    here) with an SDK or SIZES (the target sizes), chooses each record's dressing by METHOD, stores the chosen models in
    packs after everything else and rewrites each dressed record (the caller writes the store again). Returns the
    report (written to OUT/REPORT by write_report): the method, every record's class before, per record what it
    carries and leaves."""
    import math
    from chim.interior import PACK_BYTES
    report = {'format': FORMAT, 'method': method, 'rule': RULE, 'reserve_bytes': ROOM_MAP_RESERVE, 'records': {},
              'classes_before': {}, 'status': 'carried'}
    if sizes is None and sdk is not None:
        from check_world_map_heap import compile_target_sizes
        sizes = compile_target_sizes(sdk)[0]
    measured = {}
    if sizes is not None and parts:
        if not written:
            store.write(out)                                   # the store without dressing
        measured = measure(out, sizes, sorted(rows), jobs)
        report['classes_before'] = {n: class_of(r) for n, (r, _, _) in sorted(measured.items())}
        report['growth_before'] = {n: list(growth(r)) for n, (r, _, _) in sorted(measured.items()) if growth(r)}
    store.close_pack()
    trial = clone(store)
    from chim.cut import source_ref
    items_of = {name: costs(trial, parts[name], sizes) if sizes is not None else
                [{'key': k, 'refs': [source_ref(p['ref']) for p in parts[name]['placements'] if p['variant'] == k]}
                 for k in parts[name]['variants']] for name in sorted(parts)}
    tail_bytes = sum(len(r[1]) for r in trial.model_records[len(store.model_records):]) + \
        sum(len(r[1]) for r in trial.texture_records[len(store.texture_records):])
    growth_bound = index_growth_bound(store, trial, max(1, math.ceil(tail_bytes / PACK_BYTES))) if parts else 0
    report['index_growth_bound_bytes'] = growth_bound
    chosen, records, status = choose(method, items_of, measured, sizes, growth_bound)
    report['records'].update(records)
    report['status'] = status
    models_before, textures_before, packs_before = len(store.model_records), len(store.texture_records), \
        len(store.packs)
    added = []
    for name in sorted(parts):
        keys = chosen.get(name) or []
        if keys:
            added += store_dressing(store, out, name, parts[name], keys, rows)
        carried = sorted({r for i in items_of[name] if i['key'] in set(keys) for r in i['refs']})
        row = report['records'].setdefault(name, {})
        row.update(cell=parts[name].get('cell'), candidates=parts[name]['numbers'], carried=carried,
                   left_out=sorted(set(parts[name]['numbers']) - set(carried)))
        if name in report['classes_before']:
            row.setdefault('class', report['classes_before'][name])
    store.close_pack()
    from chim.heap import ROOM_INDEX_ASSET, ROOM_INDEX_ROW
    # the rows the dressing adds to the store index every room loads (image_check: the rooms without dressing)
    report['index_growth_bytes'] = ROOM_INDEX_ASSET * (len(store.model_records) - models_before +
                                                       len(store.texture_records) - textures_before) + \
        ROOM_INDEX_ROW * (len(store.packs) - packs_before)
    report['models_added'] = len(set(added))
    report['candidates'] = sum(len(r['candidates']) for r in report['records'].values())
    report['carried'] = sum(len(r['carried']) for r in report['records'].values())
    report['left_out'] = report['candidates'] - report['carried']
    _log('%s: %d of %d placements in %d room records carried (%d store models added; the store index grows by at most '
         '%d bytes); %s' % (method, report['carried'], report['candidates'], len(parts), report['models_added'],
                            growth_bound, report['status']))
    return report


def deferred_report(works):
    """The report of the method deferred: every room's candidates, all left out (nothing is exported or stored)."""
    records = {}
    for work in map(Path, works):
        numbers = candidates(work)
        if numbers:
            records[work.name] = {'candidates': numbers, 'carried': [], 'left_out': numbers}
    n = sum(len(r['candidates']) for r in records.values())
    return {'format': FORMAT, 'method': 'deferred', 'rule': RULE, 'records': records, 'classes_before': {},
            'candidates': n, 'carried': 0, 'left_out': n, 'models_added': 0, 'status': 'deferred: none carried'}


def sheet_summary(report, numbers):
    """REPORT with its 'effect_sheets' (chim.room_effects): the effect sheet NUMBERS among its candidates, how many
    of them its records carry."""
    numbers = set(numbers or ())
    carried = {n for row in (report.get('records') or {}).values() for n in row.get('carried') or () if n in numbers}
    candidates = {n for row in (report.get('records') or {}).values() for n in row.get('candidates') or ()
                  if n in numbers}
    report['effect_sheets'] = {'numbers': sorted(candidates), 'candidates': len(candidates), 'carried': len(carried),
                               'left_out': len(candidates - carried)}
    return report


def write_report(out, report):
    (Path(out) / REPORT).write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                    newline='\n')


def verify(out, heap_report):
    """After the stage's early room heap check (HEAP_REPORT: its report, every record of the store with the dressing):
    each record's class after into OUT/REPORT; under budget a record whose class (or 32 MB growth) moved stops the
    stage, named. Returns the records whose class moved (allowed under carried, listed)."""
    path = Path(out) / REPORT
    if not path.is_file():
        return []
    report = json.loads(path.read_text(encoding='utf-8'))
    rooms = (heap_report or {}).get('rooms') or {}
    if not rooms or not report.get('classes_before'):
        return []
    after = {n: class_of(r) for n, r in rooms.items()}
    report['classes_after'] = dict(sorted(after.items()))
    moved = sorted(n for n, cls in report['classes_before'].items() if n in after and after[n] != cls)
    # a 32 MB room the budget dresses keeps its growth on the 32 MB minimum too (its banks of free Fast RAM: what its
    # actors' tables load from, chim.heap actor_fast_ram)
    grown_before = report.get('growth_before') or {}
    moved += sorted(n for n, row in report['records'].items()
                    if row.get('carried') and n in rooms and after.get(n) == THIRTY_TWO and n not in moved
                    and list(growth(rooms[n])) != list(grown_before.get(n) or []))
    for name, row in report['records'].items():
        if name in after:
            row['class_after'] = after[name]
    report['moved'] = moved
    # the store index's request as the stage wrote it (every file a row, every model and texture an asset), so the
    # image's gate can take the dressing's growth off it exactly (image_check)
    from chim import format as F
    from chim.heap import ROOM_INDEX_ASSET, ROOM_INDEX_ROW
    from chim.interior import STORE
    _, files, models, textures = F.read_index((Path(out) / STORE / 'world.cwi').read_bytes())
    report['index_request_bytes'] = len(files) * ROOM_INDEX_ROW + (len(models) + len(textures)) * ROOM_INDEX_ASSET
    write_report(out, report)
    if moved:
        _log('%d room records changed their Fast RAM class: %s' % (len(moved), ', '.join(
            '%s %s -> %s' % (n, report['classes_before'][n], after[n]) for n in moved[:12])))
    if report['method'] == 'budget' and moved:
        raise ValueError('CHIM rooms: the fine dressing budget moved %d rooms out of their Fast RAM class (%s); '
                         'WORLD-OBJECT-PARITY-SWEEP-72' % (len(moved), ', '.join(moved[:8])))
    return moved


def index_block_growth(report):
    """The bytes the dressing adds to the store index block every room loads (its request with and without the
    dressing's rows, each as chim.heap.room_block counts a block); 0 without a measured report."""
    from chim.heap import room_block
    request, grown = report.get('index_request_bytes'), report.get('index_growth_bytes') or 0
    if request is None or not grown:
        return 0
    return room_block(request) - room_block(request - grown)


def image_check(chim_interiors, room_heap):
    """The image's room heap gate (chim.heap.require_room_map_heap, ROOM_HEAP: its report), the check of record, against
    the CHIM rooms stage's REPORT under budget: every room that carries dressing has the Fast RAM class it had without it,
    and no other room needs 32 MB only for the rows the dressing added to the store index (its need less that growth
    would fit the 16 MB zone). A room that moved stops the image, named. Returns the rooms checked."""
    path = Path(chim_interiors) / REPORT
    if not path.is_file():
        return []
    report = json.loads(path.read_text(encoding='utf-8'))
    if report.get('method') != 'budget':
        return []
    growth_ = index_block_growth(report)
    dressed = {n for n, row in (report.get('records') or {}).items() if row.get('carried')}
    before = report.get('classes_before') or {}
    checked, moved = [], []
    for stem, row in sorted((room_heap.get('rooms') or {}).items()):
        name = row.get('room') or stem
        checked.append(name)
        if name in dressed:
            if name in before and class_of(row) != before[name]:
                moved.append('%s (%s -> %s)' % (name, before[name], class_of(row)))
        elif growth_ and not row.get('fits_zone') and \
                row['need_16mb_bytes'] - growth_ <= row['zone_room_bytes']:
            moved.append('%s (16 MB -> 32 MB by the store index rows of the dressing, %d bytes)' % (name, growth_))
    if moved:
        raise ValueError('CHIM room heap gate: %d rooms left their Fast RAM class for the rooms\' fine dressing: %s '
                         '(the budget keeps %d bytes free in a dressed room for its room map; '
                         'WORLD-OBJECT-PARITY-SWEEP-72)' % (len(moved), ', '.join(moved[:8]), ROOM_MAP_RESERVE))
    return checked
