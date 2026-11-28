# SPDX-License-Identifier: GPL-3.0-only
"""The outdoor plants of Seyda Neen's CHIM frame that nothing else draws (OUTDOOR-PLANTS-NOT-DRAWN-69).

Seyda Neen's frame takes its placements from the town scene's scenery selection (chim.seyda.placements): statics,
doors and named groups, with the dressing rule of the mesh converter (prepare_mesh_bsp.DRESSING_EXCLUDED) leaving out
every flora_ and scum_ mesh but the kelp and the giant mushrooms. The town flora (the world flora overlay's sprites and
meshes) draws the grass, ferns, bushes and trees among them. What neither drew stood in the game with nothing drawn: in
the v0.0.69-dev7 world 392 flora statics (lily pads, Bitter Coast roots, moss, vines), 24 green muck discs of the ponds
(Fargoth's hollow treestump stands in one) and 118 organic containers of the frame's own cells (the Draggle-Tails north
of the town, Heather, Marshmerrow, the kollops), while the aim offered the pickable ones.

The frame now keeps them as the rest of the island draws them (chim.seyda.prepare_area):

- restored_plants: the flora and muck disc placements its dressing rule left out that the town flora does not draw,
  in its owned cells, kept in its selection, each mesh converted as every CHIM area converts it (plant_profile);
- plant_container_refs: the organic containers of its owned cells that neither the town flora nor the harvest's own
  entities draw, exported as the containers that open are (plant_containers) and placed as its own.

A picked plant then leaves the view by its 'P' rows (tools/effect_links.py picked_plants), the rule of every CHIM-drawn
plant, and comes back when it refills. config/outdoor-plants.json switches each subject between a CHIM mesh (1, the
shipped default) and an aw_flora sprite of the frame map (2: the roots, moss and vines, not the flat lily pads and muck
discs; Fargoth's stash stump), for the side-by-side measurement; a pickable plant is a CHIM mesh under both, since a
sprite has no 'P' row. The town stage (tools/chim_town.py) binds the declared plants to these rules
(seyda_plant_check) and writes the sprites (seyda_plant_sprites).

Its own module, reached only from the functions that use it, so the many stages that read chim.seyda for the town's
geometry keep their keys."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
METHODS = ('seyda_plants', 'stash_stump')
# the omitted reasons (chim.seyda.placements) of the meshes the frame restores: the plants and the green muck discs;
# markers stay out (editor-only, never drawn), the lantern hooks and ropes are SEYDA-FRAME-DEFERRED-REFS-69's
RESTORED_DRESSING = ('dressing excluded by the mesh converter (flora_)', 'dressing excluded by the mesh converter (scum_)')
RESTORED_TERMS = ('flora_', 'scum_')      # read anywhere in the model's file name, as the dressing rule reads them
# the restored meshes that keep their mesh under method 2: a flat one is no view-parallel shape (as a room keeps a log)
FLAT_KINDS = ('lilypad', 'flora_log')
EXPORT = 'plant-containers-source'
# the frame's declared additions (the CHIM world's parity record), counted as the town's (chim_town.seyda_static_check)
ADDITIONS = ('plants_restored', 'plant_containers', 'plant_collision_only')
SPRITE_DIR = 'progs/aw_flora'


def settings_of(settings=None):
    if settings is not None:
        return settings
    from chim.seyda import _config
    return _config()


def methods(root=None):
    """{switch: 1 or 2} of config/outdoor-plants.json (the shipped default: 1 for both), and 'stashes': the folded
    record ids stash_stump means."""
    root = Path(root) if root else ROOT
    value = json.loads((root / 'config' / 'outdoor-plants.json').read_text(encoding='utf-8'))
    if value.get('format') != 1 or any(value.get(k) not in (1, 2) for k in METHODS) or \
            not isinstance(value.get('stashes'), list):
        raise ValueError('config/outdoor-plants.json: format 1, each of %s is 1 or 2, and the stashes are listed'
                         % ', '.join(METHODS))
    return dict({k: value[k] for k in METHODS}, stashes=frozenset(s.casefold() for s in value['stashes']))


def restored_kind(source):
    """True for a mesh the frame restores (a RESTORED_TERMS fragment in its file name: f/terrain_bc_scum_01.nif)."""
    name = source.replace('\\', '/').rsplit('/', 1)[-1].casefold()
    return any(t in name for t in RESTORED_TERMS)


def sprite_plant(source):
    """True when the restored mesh SOURCE is drawn as an aw_flora sprite under method 2: a flora mesh that is not flat
    (a muck pond's disc, a lily pad and a log keep their mesh)."""
    from world_flora import flora_kind
    stem = source.replace('\\', '/').rsplit('/', 1)[-1].casefold()
    return stem.startswith('flora_') and flora_kind(source) not in FLAT_KINDS


def solid_model(model):
    """True when the original gives the mesh a collision (its source_collision mode is not nonsolid)."""
    return (model.get('source_collision') or {}).get('mode') != 'nonsolid'


def owned_cell(ref, settings=None):
    """True when the reference's physical cell (its position) is one of the frame's owned cells (the rule of
    town_grid.reference_ownership, as chim.seyda.open_container_refs reads it)."""
    low, high = settings_of(settings)['owned_cells']
    cell = [math.floor(ref['position'][k] / 8192) for k in range(2)]
    return all(low[k] <= cell[k] < high[k] for k in range(2))


def restored_plants(index, omitted, drawn, settings=None):
    """The flora and muck disc placements the dressing rule leaves out (chim.seyda.placements' omitted rows with a
    RESTORED_DRESSING reason) that the town flora does not draw either (DRAWN: chim.build.town_flora_numbers),
    physically in the frame's owned cells. Returns the index references, in index order."""
    left = {o['reference'] for o in omitted if o.get('reason') in RESTORED_DRESSING}
    return [dict(r) for r in index['references']
            if r['number'] in left and r['number'] not in drawn and owned_cell(r, settings)]


def plant_profile(source, triangles):
    """The visual profile every CHIM area gives the mesh (town_regions.visual_profile: a flora_ mesh reduced to 120
    triangles with its trunks and stems kept, a kollop or a muck disc as it is); the caller adds the CHIM collision rules
    and the mesh method, as it does for its other meshes. The faces match the island's: 11 for a lily pad, 92 to 120 for
    a Bitter Coast root, 116 to 119 for a Draggle-Tail, 2 for a muck disc (the v0.0.69-dev7 world's stored models)."""
    from town_regions import visual_profile
    return visual_profile(source, triangles, underpass_names=False)


def data_organic_container_ids(data):
    """{folded id: folded model} of every live organic container record of the masters the build reads (the merged
    master: a later master's record wins)."""
    import struct
    from mwad.esm import first, records, string, subrecords
    from mwad.masters import master_bytes
    out = {}
    for tag, flags, payload in records(master_bytes(data)):
        if tag != 'CONT':
            continue
        fields = list(subrecords(payload))
        ident = string(first(fields, 'NAME'), 'NAME', errors='replace').casefold() if first(fields, 'NAME') else ''
        if not ident:
            continue
        flag = first(fields, 'FLAG') or b''
        organic = len(flag) >= 4 and bool(struct.unpack_from('<I', flag)[0] & 1)
        if flags & 0x20 or any(k == 'DELE' for k, _ in fields) or not organic:
            out.pop(ident, None)
            continue
        model = first(fields, 'MODL')
        out[ident] = string(model, 'MODL', errors='replace').replace('/', '\\').casefold() if model else ''
    return out


def plant_container_refs(data, audit, have, drawn, settings=None):
    """The organic containers (CONT FLAG bit 0: the plants, the kollops, the ore and gem rocks) of the town AUDIT
    (placements.json) the frame places as its own: every one whose physical cell is one of the frame's owned cells and
    whose number is neither in HAVE (the frame's placements) nor in DRAWN (what draws it already: the town flora's
    references, the ferns, bushes, trees and Fargoth's hollow treestump among them, and the harvest's own entities, the
    small mushrooms and the bracket fungi). One CHIM static each, as on the rest of the island."""
    organic = data_organic_container_ids(data)
    out = []
    for ref in audit:
        if ref.get('type') != 'CONT' or not ref.get('model') or ref['number'] in have or ref['number'] in drawn:
            continue
        if str(ref.get('id', '')).casefold() in organic and owned_cell(ref, settings):
            out.append(ref)
    return out


def plant_containers(data, work, refs):
    """The containers of plant_container_refs exported as the containers that open are (their own scenery archive,
    WORK/EXPORT): (scenery index, archive path)."""
    from prepare_quake import CENTRE
    from prepare_scenery import export_refs
    parts = Path(work) / EXPORT
    group = 'plant_containers'
    if not (parts / 'scenery-index.json').is_file():
        export_refs(data, parts, [dict(r, scene_groups=[group]) for r in refs],
                    {group: {'references': [r['number'] for r in refs]}},
                    [*CENTRE, 0], 4096, 32, {'scope': 'placed organic containers: plants, kollops, ore rocks'})
    index = json.loads((parts / 'scenery-index.json').read_text(encoding='utf-8'))
    if sorted(r['number'] for r in index['references']) != sorted(r['number'] for r in refs):
        raise ValueError('Seyda Neen plant export differs from the organic containers of its cells (%s)' % parts)
    return index, parts / 'scenery.mwpak'


# ---------------------------------------------------------------------------------------------------- the town stage

def seyda_plant_check(catalogue, parity, placed, settings=None):
    """The plants the frame declares as its own (the CHIM world's parity ADDITIONS, chim.seyda.prepare_area), bound
    before chim_town.seyda_static_check counts them as the town's: each is a reference of the frame's source catalogue
    (CATALOGUE: CHIM_WORLD/work/seyda/source-catalogue.json), physically in the frame's owned cells, declared once, a
    restored mesh (plants_restored, plant_collision_only) or a container (plant_containers), and a placement of the
    frame. Returns {key: sorted numbers}; raises ValueError naming the first numbers that do not hold."""
    if not any(parity.get(k) for k in ADDITIONS):
        return {k: [] for k in ADDITIONS}
    if not Path(catalogue).is_file():
        raise ValueError('Seyda Neen\'s declared plants need the frame\'s source catalogue %s' % catalogue)
    rows = {r['number']: r for r in json.loads(Path(catalogue).read_text(encoding='utf-8'))['references']}
    placed = {int(r) for r in placed if str(r).isdigit()}
    seen, problems, out = set(), [], {}
    for key in ADDITIONS:
        numbers = [int(n) for n in parity.get(key) or []]
        out[key] = sorted(numbers)
        for n in numbers:
            row = rows.get(n)
            kind_ok = row is not None and (row.get('type') == 'CONT' if key == 'plant_containers'
                                           else restored_kind(str(row.get('model', ''))))
            inside = row is not None and owned_cell(row, settings)
            if n in seen or not kind_ok or not inside or n not in placed:
                problems.append('%s %d (%s)' % (key, n, 'declared twice' if n in seen else
                                                'not in the source catalogue' if row is None else
                                                'not a plant of its kind' if not kind_ok else
                                                'outside the owned cells' if not inside else
                                                'not a placement of the frame'))
            seen.add(n)
    if problems:
        raise ValueError('Seyda Neen\'s declared plants (CHIM parity %s): %s'
                         % (', '.join(ADDITIONS), '; '.join(problems[:8])))
    return out


def sprite_name(source, raw):
    """Stable file name of an outdoor plant sprite the town stage bakes (the world flora's path form; its own hash
    domain, so it never names a world flora or room plant sprite)."""
    import hashlib
    digest = hashlib.sha256(b'outdoor plant\0' + source.encode() + b'\0' + raw).hexdigest()[:16]
    return '%s/f_%s.spr' % (SPRITE_DIR, digest)


def seyda_plant_sprites(parity, town_source_index, flora, palette, origin, id1):
    """Method 2 (config/outdoor-plants.json): the aw_flora rows of the town frame map for the plants the CHIM frame
    leaves to a sprite (its parity plant_sprites: restored flora of the town scene's scenery index TOWN_SOURCE_INDEX;
    stash_sprites: the stash of the flora overlay's source index), each baked from its own model packet as a room's
    plants are (interior_plants.bake_models: view-parallel, the original scale), unshaded like the world flora's
    sprites, written under ID1 (same bytes, same file). ORIGIN: the town origin the frame map's rows are placed from
    (the town flora's). Returns (rows as entity dicts, record)."""
    import hashlib
    from chim_town import parse_entity
    from interior_plants import bake_models
    from prepare_tree_sprites import validate_sprite
    from prepare_world_flora import sprite_entity
    plan = []
    if parity.get('plant_sprites'):
        plan.append((Path(town_source_index).parent, set(parity['plant_sprites'])))
    if parity.get('stash_sprites'):
        if flora is None:
            raise ValueError('Seyda Neen\'s stash sprite needs the flora overlay (--flora)')
        plan.append((Path(flora) / 'source', set(parity['stash_sprites'])))
    rows, files, record = [], {}, []
    for parts, numbers in plan:
        index = json.loads((parts / 'scenery-index.json').read_text(encoding='utf-8'))
        refs = [r for r in index['references'] if r['number'] in numbers]
        missing = numbers - {r['number'] for r in refs}
        if missing:
            raise ValueError('Seyda Neen sprite plants not in %s: %s' % (parts, ', '.join(map(str, sorted(missing)))))
        baked = bake_models(parts, {index['models'][r['model_index']]['source'] for r in refs}, palette)
        for r in refs:
            source = index['models'][r['model_index']]['source']
            raw, centre = baked[source]
            validate_sprite(raw)
            name = sprite_name(source, raw)
            if name not in files:
                target = Path(id1) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.is_file() and target.read_bytes() != raw:
                    raise ValueError('Outdoor plant sprite name taken by other bytes: ' + name)
                target.write_bytes(raw)
                files[name] = hashlib.sha256(raw).hexdigest()
            text = sprite_entity(r, {'sprite_asset_name': name, 'source_xy_bake_center': list(centre)}, origin)
            rows.append(parse_entity(text))
            record.append({'reference': r['number'], 'model': source, 'sprite': name})
    return rows, {'sprites': record, 'files': files}
