#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The bodies' methods measured on a finished image (NPC-PARTS-RUNTIME-59; docs/MODULAR_NPCS.md "The body's
methods, measured"): every placed person's fused model against the same person assembled from the player's part
library by the engine's own rule, and the layers a slot-mask model would carry under what it wears.

Per person (the maps' actor rows of id1, standing or dead, people only): the fused model's faces, vertices and the
bytes the alias loader holds (header, skin, shape, frames, the skeletal block; a shape the image stores once counts
whole); its recipe (mwad.npc.outfit, the fused bake's rule and seed, with the record's own head and hair) assembled
by engine/aga/src/aw_player_parts.c AW_PartsAssemble (compiled here into a scratch library and called, so the parts
are the engine's), the parts' faces, vertices and bytes; and every part any strip of what it wears can show (each
subset of its worn items assembled), less the ones it shows now: the slot mask's hidden layers. Per place: the
residents, the distinct fused models and parts, their bytes. Island-wide: the census of heads, hairs, worn items and
parts per race and sex. Method 2 (step S3): each person's body composed by the engine's own composer
(engine/aga/src/aw_npc_body.c AW_BodyCompose, compiled with the assembly) as it is dressed and stripped of every worn
item: the composed model's bytes, faces and skin rows, what it refuses, the bytes held while it is made and the time it
takes on the machine that runs the report. Names and numbers only; no game data in the report.

  python3 tools/npc_body_methods.py RUN --data-files DIR [--out FILE]

build.py runs it after a passed image build (npc_body_count_step): RUN/npc-body-methods.json. A measurement: it never
fails the build (no compiler, no image, no masters: skipped, said once)."""
import argparse
import ctypes
import itertools
import json
import os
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
STRIP_ITEMS = 10                       # the worn items a strip is enumerated over (2^10 assemblies at most)
HEAD = struct.Struct('<4si3f3ff3f8if')


class _Body(ctypes.Structure):
    _fields_ = [('count', ctypes.c_int), ('slot', ctypes.c_int * PARTS_MAX),
                ('model', (ctypes.c_char * PARTS_PATH) * PARTS_MAX), ('table', ctypes.c_char * PARTS_PATH),
                ('anm', ctypes.c_char * 48), ('weapon_bone', ctypes.c_int), ('shield_bone', ctypes.c_int),
                ('weight', ctypes.c_float), ('height', ctypes.c_float), ('beast', ctypes.c_int)]


class _Compose(ctypes.Structure):
    """aw_npc_body.h aw_body_compose_t"""
    _fields_ = [('refused', ctypes.c_int), ('part', ctypes.c_int), ('verts', ctypes.c_int), ('faces', ctypes.c_int),
                ('tiles', ctypes.c_int), ('tiles_shared', ctypes.c_int), ('skin_rows', ctypes.c_int),
                ('bytes', ctypes.c_long)]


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
    return handle


def compose_facts(handle, raws):
    """One body composed by the engine's composer from part files RAWS (as the loader reads them): {composed, refused,
    faces, verts, tiles, tiles_shared, skin_rows, bytes (the composed model), parts_bytes, ms (this machine)}."""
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
            'skin_rows': info.skin_rows, 'bytes': info.bytes, 'parts_bytes': sum(len(r) for r in raws),
            'ms': round(ms, 3)}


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


def assembler(handle, recipe):
    """assemble(race, female, head, hair, items) -> [(slot, model path)] or None, over the recipe text RECIPE."""
    def assemble(race, female, head, hair, items):
        arr = (ctypes.c_char_p * max(1, len(items)))(*[i.encode('ascii') for i in items])
        b = _Body()
        if not handle.AW_PartsAssemble(recipe, len(recipe), race.encode('ascii'), int(female),
                                       head.encode('ascii') if head else None, hair.encode('ascii') if hair else None,
                                       arr, len(items), ctypes.byref(b)):
            return None
        return [(b.slot[i], b.model[i].value.decode('ascii')) for i in range(b.count)]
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


def _median(values):
    values = sorted(values)
    return values[len(values) // 2] if values else None


def _p90(values):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * .9))] if values else None


def measure(run, data_files, log=print):
    """The report of RUN's image (RUN/image/boot/id1) against DATA_FILES' masters."""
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
    log('=== PHASE 1/4: body methods: the engine assembly and the masters ===')
    # the compiled assembly in the run's scratch, never the system temp (tools/build_scratch.py); gone after it
    with scratch_dir(prefix='aw-body-methods-', near=run) as scratch:
        handle = engine_assembly(scratch)
        if handle is None:
            return {'skipped': 'no C compiler for the engine assembly'}
        assemble = assembler(handle, recipe_path.read_bytes())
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
            return compose_facts(handle, raws)

        log('=== PHASE 2/4: body methods: every person the maps place (%.1f s) ===' % (time.time() - t0))
        rows = []
        for path in map_files(id1 / 'maps'):
            for f in census.map_rows(path):
                identifier = (f.get('aw_source_id') or '').casefold()
                if f.get('classname') in census.ACTOR_CLASSES and identifier in kinds['NPC_'] and \
                        str(f.get('model', '')).endswith('.mdl'):
                    rows.append((path.name, identifier, f['model']))
        log('=== PHASE 3/4: body methods: %d people placed, assembled from parts (%.1f s) ===' % (len(rows), time.time() - t0))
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
        log('=== PHASE 4/4: body methods: the places and the census (%.1f s) ===' % (time.time() - t0))
        return summarize(people, left, mdl, t0)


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
        'format': 'AmiWind body methods 1', 'seconds': round(time.time() - t0, 1), 'left_out': dict(left),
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
    """build.py's step after a passed image build: RUN/npc-body-methods.json and one summary line. Never fails."""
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
    p.add_argument('--out', type=Path)
    a = p.parse_args(argv)
    report = measure(a.run, a.data_files, log=lambda line: print(line, flush=True))
    out = a.out or (a.run / REPORT)
    out.write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
    print('wrote %s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
