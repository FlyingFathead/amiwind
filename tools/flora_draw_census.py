#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every outdoor plant of the game's masters and the route that draws it in a build (OUTDOOR-PLANTS-NOT-DRAWN-69).

The source side reads the merged master of the game files present (Morrowind.esm, Tribunal.esm, Bloodmoon.esm) and
lists every outdoor placement of a plant: a reference whose record's model is a flora_ mesh (trees, grass, ferns,
bushes, the pickable plants, any record type), and every organic container (CONT FLAG bit 0: the plants, fungi, egg
sacks, shells and ore the original lets the player harvest) whatever its model. Outdoors is an exterior cell, or an
interior cell with the "behave like exterior" flag (Mournhold's districts, which the build presents as exterior
cells: tools/presented_exterior.py).

The run side answers, for each placement, which of the build's routes draws it, read from the run's own files:

  chim_static   a CHIM world (the island, Mournhold, Solstheim and its sea: RUN/*/chim/world.cwi) owns a placement
                record of it with a model that draws (a collision-only model does not);
  flora_sprite  a frame map of the image (id1/maps) carries an aw_flora entity of it (its aw_ref);
  harvest       the harvest source places it as a pickable entity of its own (RUN/harvest/source: the small
                mushrooms and the bracket fungi, tools/harvest_build.py);
  none          no route: it stands in the game but nothing draws it.

Writes the full table (every placement with its routes) as JSON; --summary writes the counts by model and by route
that a check reads. check() names every placement no route draws, beyond the KNOWN gaps of this tree (a ratchet,
lowered as fixes land), so a plant that stops being drawn fails.

    python3 tools/flora_draw_census.py --data-files DIR --run RUN [--out FILE] [--summary FILE]
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import struct
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

SCHEMA = 'amiwind-flora-draw-census-1'
FILE_NAME = 'flora-draw-census.json'
FULL_NAME = 'flora-draw-census-full.json'
ROUTES = ('chim_static', 'flora_sprite', 'harvest')
NONE = 'none'
MAPS = 'image/boot/id1/maps'
HARVEST_INDEX = 'harvest/source/scenery-index.json'
INTERIOR = 0x01
BEHAVES_EXTERIOR = 0x80
CONT_ORGANIC = 1
MERGED_STRIDE = 1 << 22         # src/mwad/masters.py ADDON_KEY_STRIDE
COLLISION_ONLY = '#collision_only'


# ---------------------------------------------------------------------------------------------------- the masters

def stable(number):
    """The stable reference id (tools/ref_identity.py) of a number as a build writes it: the merged master's key
    (master index * 2**22 + number), an id already stable (an expansion's: index * 2**20 + number), or the base game's
    own number."""
    from ref_identity import NUMBER_LIMIT, stable_ref
    n = int(number) & 0xFFFFFF
    if n >= MERGED_STRIDE:
        return stable_ref('Morrowind.esm', n)
    if n >= NUMBER_LIMIT:
        return n
    return stable_ref('Morrowind.esm', n)


# the plants and the green muck ponds they stand in (terrain_bc_scum_NN), by the name fragments of the dressing rule
# (prepare_mesh_bsp.DRESSING_EXCLUDED reads them anywhere in the model path)
SUBJECT_TERMS = ('flora_', 'scum_')
MARKER_STEMS = ('marker_', 'editormarker')   # the editor markers: counted with their routes, never judged


def stem(model):
    return model.replace('\\', '/').rsplit('/', 1)[-1].casefold()


def flora_model(model):
    """True for a flora_ or scum_ mesh (a SUBJECT_TERMS fragment in its file name)."""
    return any(t in stem(model) for t in SUBJECT_TERMS)


def object_records(raw):
    """{folded id: (tag, model, name, organic)} of every live record with a model."""
    from mwad.esm import first, records, string, subrecords
    out = {}
    for tag, flags, payload in records(raw):
        if tag in ('CELL', 'LAND', 'PGRD', 'DIAL', 'INFO', 'SCPT', 'GMST', 'GLOB', 'TES3') or flags & 0x20:
            continue
        fields = list(subrecords(payload))
        if any(k == 'DELE' for k, _ in fields):
            continue
        name, model = first(fields, 'NAME'), first(fields, 'MODL')
        if not name or not model:
            continue
        organic = False
        if tag == 'CONT':
            flag = first(fields, 'FLAG') or b''
            organic = len(flag) >= 4 and bool(struct.unpack_from('<I', flag)[0] & CONT_ORGANIC)
        fnam = first(fields, 'FNAM')
        out[string(name, 'NAME', errors='replace').casefold()] = (
            tag, string(model, 'MODL', errors='replace').replace('/', '\\').casefold(),
            string(fnam, 'FNAM', errors='replace').strip() if fnam else '', organic)
    return out


def cells(raw):
    """(name, flags, grid, region, [refs]) of every live CELL; each ref the dict of its subrecords (first of each kind)
    with 'number'."""
    from mwad.esm import records, string, subrecords
    for tag, flags, payload in records(raw):
        if tag != 'CELL' or flags & 0x20:
            continue
        name, bits, grid, region, current, refs = '', 0, (0, 0), '', None, []
        for key, value in subrecords(payload):
            if current is None and key == 'NAME' and not name:
                name = string(value, 'NAME', errors='replace')
            elif current is None and key == 'DATA' and len(value) == 12:
                bits = struct.unpack_from('<I', value)[0]
                grid = struct.unpack_from('<ii', value, 4)
            elif current is None and key == 'RGNN':
                region = string(value, 'RGNN', errors='replace').casefold()
            elif key == 'FRMR':
                current = {'number': struct.unpack('<I', value)[0]}
                refs.append(current)
            elif current is not None:
                current.setdefault(key, value)
        yield name, bits, grid, region, refs


def placements(raw):
    """Every outdoor plant placement of the merged master RAW (see the module text), as rows."""
    from mwad.esm import string
    from ref_identity import split
    from world_flora import flora_kind, harvest_only_kind
    objects = object_records(raw)
    rows = []
    for name, bits, grid, region, refs in cells(raw):
        interior = bool(bits & INTERIOR)
        if interior and not bits & BEHAVES_EXTERIOR:
            continue
        for ref in refs:
            if 'DELE' in ref or 'NAME' not in ref:
                continue
            ident = string(ref['NAME'], 'NAME', errors='replace').casefold()
            rec = objects.get(ident)
            if rec is None:
                continue
            tag, model, display, organic = rec
            marker = stem(model).startswith(MARKER_STEMS)
            if not (flora_model(model) or (tag == 'CONT' and organic) or marker):
                continue
            reference = stable(ref['number'])
            data = ref.get('DATA', b'')
            position = list(struct.unpack_from('<3f', data)) if len(data) >= 12 else None
            scale = struct.unpack('<f', ref['XSCL'])[0] if len(ref.get('XSCL', b'')) == 4 else 1.0
            rows.append({'reference': reference, 'master': split(reference)[0], 'id': ident, 'type': tag,
                         'name': display, 'model': model, 'organic': tag == 'CONT' and organic,
                         'kind': 'marker' if marker else 'scum' if 'scum_' in stem(model) else
                                 flora_kind(model) or harvest_only_kind(model) or ('organic' if organic else None),
                         'marker': marker,
                         'cell': name if interior else '', 'grid': None if interior else list(grid),
                         'presented': interior, 'region': region, 'position': position, 'scale': scale})
    return rows


# ---------------------------------------------------------------------------------------------------- the run

def chim_roots(run):
    """The CHIM worlds of RUN: every RUN/<stage>/chim holding a world.cwi (the island, Mournhold, Solstheim, its sea)."""
    return sorted(p.parent for p in Path(run).glob('*/chim/world.cwi'))


def _frame_refs(task):
    """(frame path, its centre cell, {stable id}) of the placements one frame owns with a model that draws
    (cuts.frame_placements)."""
    frame, names = task
    from chim.cuts import frame_placements
    head, rows = frame_placements(frame)
    out = set()
    for r in rows:
        name = names[r['model']] if r['model'] < len(names) else ''
        if COLLISION_ONLY in name or not r['ref']:
            continue
        try:
            out.add(stable(r['ref']))
        except ValueError:
            continue
    return str(frame), list(head['cell']), out


def chim_static(run, jobs=1, log=print):
    """({stable id: [(world store name, owner frame's centre cell)]}, frames read) of every placement a CHIM world of
    RUN owns and draws."""
    from chim.cuts import model_names
    out, count = {}, 0
    for root in chim_roots(run):
        names = model_names(root)
        frames = sorted((root / 'frames').rglob('frame.ccf'))
        store = root.parent.name
        started = time.monotonic()
        with ProcessPoolExecutor(max_workers=max(1, jobs)) as pool:
            for i, (_, cell, refs) in enumerate(pool.map(_frame_refs, [(f, names) for f in frames], chunksize=8), 1):
                for ref in refs:
                    out.setdefault(ref, []).append((store, cell))
                if i % 200 == 0 or i == len(frames):
                    log('  %s: %d/%d frames read (%.0f s)' % (store, i, len(frames), time.monotonic() - started))
        count += len(frames)
    return out, count


def _map_sprites(path):
    from chim.frame_map import entities
    try:
        ents = entities(Path(path).read_bytes())
    except (ValueError, OSError, struct.error):
        return str(path), []
    out = []
    for e in ents[1:]:
        if e.get('classname') == 'aw_flora' and e.get('aw_ref'):
            try:
                out.append(stable(int(float(e['aw_ref']))))
            except ValueError:
                continue
    return str(path), out


def flora_sprites(run, jobs=1):
    """{stable id: [map names]} of every aw_flora entity the image's frame maps carry."""
    from map_files import MAP_EXTS
    maps = sorted(p for p in (Path(run) / MAPS).iterdir() if p.suffix in MAP_EXTS)
    out = {}
    with ProcessPoolExecutor(max_workers=max(1, jobs)) as pool:
        for path, refs in pool.map(_map_sprites, maps, chunksize=16):
            for ref in refs:
                out.setdefault(ref, []).append(Path(path).name)
    return out, len(maps)


def harvest_entities(run):
    """{stable id} the harvest source places as entities of their own."""
    path = Path(run) / HARVEST_INDEX
    if not path.is_file():
        return set()
    return {stable(r['number']) for r in json.loads(path.read_text(encoding='utf-8'))['references']}


def judge(rows, run, jobs=1, log=print):
    """Every row gets 'routes' [the routes that draw it] against RUN. Returns the run facts."""
    log('Flora draw census: reading the CHIM worlds')
    statics, frames = chim_static(run, jobs, log)
    log('Flora draw census: reading the frame maps')
    sprites, maps = flora_sprites(run, jobs)
    harvest = harvest_entities(run)
    for r in rows:
        ref = r['reference']
        r['routes'] = [name for name, held in (('chim_static', ref in statics), ('flora_sprite', ref in sprites),
                                               ('harvest', ref in harvest)) if held]
        if ref in statics:
            r['owners'] = sorted({(store, tuple(cell)) for store, cell in statics[ref]})
    return {'frames': frames, 'maps': maps, 'chim_worlds': [p.parent.name for p in chim_roots(run)],
            'chim_static_refs': len(statics), 'flora_sprite_refs': len(sprites), 'harvest_refs': len(harvest)}


# ---------------------------------------------------------------------------------------------------- the counts

def place_of(r):
    if r['presented']:
        return r['master'] + ' presented'
    return r['master'] + ' exterior'


def tally(rows, run=None, facts=None):
    """The counts: by master and side, by route, and by model (with the models no route draws first)."""
    totals, models, markers = {}, {}, {}
    for r in rows:
        route = '+'.join(r['routes']) if r.get('routes') else NONE
        if r.get('marker'):
            m = markers.setdefault(r['model'], Counter())
            m[route] += 1
            continue
        bucket = totals.setdefault(place_of(r), Counter())
        bucket['placed'] += 1
        bucket[route] += 1
        if r['organic']:
            bucket['organic'] += 1
            bucket['organic_' + (NONE if route == NONE else 'drawn')] += 1
        m = models.setdefault(r['model'], {'model': r['model'], 'kind': r['kind'], 'types': Counter(), 'ids': Counter(),
                                           'placed': 0, 'organic': 0, 'routes': Counter(), 'places': Counter()})
        m['placed'] += 1
        m['organic'] += bool(r['organic'])
        m['types'][r['type']] += 1
        m['ids'][r['id']] += 1
        m['routes'][route] += 1
        m['places'][place_of(r)] += 1
    rows_out = []
    for m in models.values():
        rows_out.append(dict(m, types=dict(m['types']), ids=dict(m['ids'].most_common()), routes=dict(m['routes']),
                             places=dict(m['places']), not_drawn=m['routes'].get(NONE, 0)))
    rows_out.sort(key=lambda m: (-m['not_drawn'], -m['placed'], m['model']))
    out = {'schema': SCHEMA, 'totals': {k: dict(v) for k, v in sorted(totals.items())},
           'not_drawn': sum(1 for r in rows if not r.get('routes') and not r.get('marker')),
           'not_drawn_organic': sum(1 for r in rows if not r.get('routes') and r['organic']),
           'models': rows_out,
           # editor markers: never drawn in the original (counted so a marker drawn by mistake shows)
           'markers': {k: dict(v) for k, v in sorted(markers.items())}}
    if run:
        out['run'] = dict(facts or {}, name=Path(run).name)
    return out


def summary(t):
    """The public measurement: the totals, and the models with their routes (no reference numbers or positions)."""
    return {k: t[k] for k in ('schema', 'totals', 'not_drawn', 'not_drawn_organic', 'markers', 'run') if k in t} | {
        'models': [{k: m[k] for k in ('model', 'kind', 'placed', 'organic', 'not_drawn', 'routes', 'places')}
                   for m in t['models']]}


def lines(t):
    out = []
    for place, v in t['totals'].items():
        routes = ', '.join('%s %d' % (k, n) for k, n in sorted(v.items()) if k not in ('placed', 'organic')
                           and not k.startswith('organic_'))
        out.append('%-24s placed %6d (organic %5d, %5d of them drawn by none): %s'
                   % (place, v['placed'], v.get('organic', 0), v.get('organic_none', 0), routes))
    out.append('drawn by no route: %d placements (%d organic containers)' % (t['not_drawn'], t['not_drawn_organic']))
    for model, routes in t.get('markers', {}).items():
        out.append('  editor marker %s: %s (never drawn in the original)'
                   % (model, ', '.join('%s %d' % kv for kv in sorted(routes.items()))))
    for m in t['models']:
        if not m['not_drawn']:
            break
        out.append('  %6d of %6d not drawn: %s (%s)' % (m['not_drawn'], m['placed'], m['model'], m['kind'] or '-'))
    return out


# The placements this tree may leave drawn by no route, by model: (the register entry that holds the cause, the most
# placements). A ratchet: verdict() names a model past its count or not listed; lowered as fixes land, never raised
# without its entry. The v0.0.69-dev7 world left 522 out: 510 in Seyda Neen's frame (its dressing rule and its
# selection of statics only), drawn since OUTDOOR-PLANTS-NOT-DRAWN-69 (tools/chim/seyda.py restored_plants,
# plant_container_refs), and 12 at Tel Uvirith (cell 10,1). Eleven of those were the tower's construction stages (the
# pod buds and mushrooms of flora_t_pc_hold_*), which the cell's fixed stronghold state left out; v0.0.72 carries every
# stage part (UVIRITH-STRONGHOLD-PARTS-NOT-CARRIED-72: config/visual-recipes.json no longer fixes the state), so they
# are no gap any more and a build that leaves one out is named again. One remains: an ash tree at the cell's north-east
# corner (reference 400673, a static with no script, so the fixed state never chose it): its cause is not found yet.
STRONGHOLD_STAGES = 'SCRIPTED-TARGETS-NOT-IN-IMAGE-68'
KNOWN_GAPS = {
    'x\\flora_ashtree_07.nif': (STRONGHOLD_STAGES, 1),
}


def verdict(t, known=None):
    """The problems of the count T (tally or summary): a model whose placements no route draws beyond KNOWN."""
    known = KNOWN_GAPS if known is None else known
    out = []
    for m in t['models']:
        allowed = known.get(m['model'], (None, 0))[1]
        if m['not_drawn'] > allowed:
            out.append('%d of %d placements of %s are drawn by no route%s' % (
                m['not_drawn'], m['placed'], m['model'],
                ' (%s allows %d)' % (known[m['model']][0], allowed) if m['model'] in known else ''))
    return out


def build_step(run, data_files, jobs=None, log=print):
    """The builder's plant count after a passed image (tools/build.py flora_count_step): RUN/flora-draw-census.json
    (the summary) and RUN/flora-draw-census-full.json (every placement and its routes), a line per master and side, the
    models drawn by no route and the verdict against KNOWN_GAPS. A measurement: never raises; a count that cannot be
    made is said and the build goes on. Returns the problems ([] holds), None when skipped."""
    from build_jobs import resolve_jobs
    started = time.monotonic()
    try:
        if not chim_roots(run):
            log('Plant count: skipped (no CHIM world in this run)')
            return None
        jobs = resolve_jobs(jobs)
        log('Plant count: started (%d workers: the masters, the CHIM worlds, the frame maps, the harvest source)' % jobs)
        masters, rows = census(data_files)
        facts = judge(rows, run, jobs, log=lambda s: None)
        t = tally(rows, run, dict(facts, masters=list(masters)))
        (Path(run) / FULL_NAME).write_text(json.dumps(dict(t, placements=rows), indent=1) + '\n', encoding='utf-8',
                                           newline='\n')
        (Path(run) / FILE_NAME).write_text(json.dumps(summary(t), indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                           newline='\n')
        for line in lines(t):
            log('Plant count: ' + line)
        problems = verdict(t)
        for problem in problems:
            log('Plant count: GAP %s' % problem)
        log('Plant count: %s (%.0f s, %s)' % ('holds' if not problems else '%d model(s) past the known gaps'
                                               % len(problems), time.monotonic() - started, FILE_NAME))
        return problems
    except Exception as exc:     # noqa: BLE001 - a measurement never fails a build
        log('Plant count: not made (%s: %s); the build is unaffected' % (type(exc).__name__, exc))
        return None


def census(data_files, masters=None):
    from container_census import present_masters
    from mwad.masters import master_bytes
    from mwad.paths import resolve_data_files
    data = resolve_data_files(Path(data_files))
    masters = tuple(masters) if masters else present_masters(data)
    return masters, placements(master_bytes(data, masters))


def main(argv=None):
    from build_jobs import add_jobs, resolve_jobs
    p = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    p.add_argument('--data-files', required=True)
    p.add_argument('--run', required=True)
    p.add_argument('--out', type=Path, help='the full table (private: reference numbers and positions)')
    p.add_argument('--summary', type=Path)
    p.add_argument('--masters', help='comma list (default: every game master present)')
    add_jobs(p)
    a = p.parse_args(argv)
    jobs = resolve_jobs(a.jobs)
    print('=== PHASE 1/3: the masters', flush=True)
    masters, rows = census(a.data_files, a.masters.split(',') if a.masters else None)
    print('%d outdoor plant placements in %s' % (len(rows), ', '.join(masters)), flush=True)
    print('=== PHASE 2/3: the run (%d workers)' % jobs, flush=True)
    facts = judge(rows, a.run, jobs, log=lambda s: print(s, flush=True))
    print('=== PHASE 3/3: the counts', flush=True)
    t = tally(rows, a.run, dict(facts, masters=list(masters)))
    for line in lines(t):
        print(line, flush=True)
    if a.out:
        a.out.write_text(json.dumps(dict(t, placements=rows), indent=1) + '\n', encoding='utf-8', newline='\n')
    if a.summary:
        a.summary.write_text(json.dumps(summary(t), indent=1, sort_keys=True) + '\n', encoding='utf-8',
                             newline='\n')
    problems = verdict(t)
    for problem in problems[:40]:
        print('[flora] ' + problem, flush=True)
    return 1 if problems else 0


if __name__ == '__main__':
    raise SystemExit(main())
