# SPDX-License-Identifier: GPL-3.0-only
"""The method copies of the actor models for the A/B gallery: a TEST BUILD stage only (MESH-SEAM-METHOD-62;
docs/MODEL_REDUCTION.md section 10).

tools/build.py --actor-methods 5,6 adds this stage after the actor library; a build without the option has no such
stage, and no other stage's command or key changes. The stage bakes the actor library's creature and NPC models
named by --models again with each reduction method N (AMIWIND_ACTOR_METHOD=N), through the library's own bakes
(tools/creature_library.py bake, tools/npc_library.py build) on the library's own plan (tools/actor_library.py plan),
and writes OUT: the actor library's own files and manifests, plus id1/methods/N/<each model's path> with its layout
and tag files beside it (a layout's mover named as the same method's copy). The image step installs OUT as the
actor library (build_aga.py --actor-library), so the image step itself is unchanged; the NPC gallery shows a copy by
its method number (engine/aga/src/aw_gallery.c: keys 1 to 9, dbg npcgallery method N), one method's set loaded at a
time (the gallery loads its map again for each choice).

Every method, method 1 included, is baked here by this build's code without the unit cache (AMIWIND_PASS_CACHE off
for the bakes), so the methods are compared bake for bake: the actor library may carry units an earlier build
stored (ACTOR-UNITS-FRESH-BAKE-DIFFERS-72). A model whose method-1 bake differs from the library's own files gets a
method-1 copy (methods/1/<path>: the gallery's method 1 is then this bake, not the image's model) and is named in
actor-methods.json 'image_differs'; a method-N copy is written where its model differs from the method-1 bake. A
model whose animation table differs from the library's is left out of every method (the model names its table by
path). Each copy is measured by the outer-hull check (tools/actor_hull_check.py measure) unless --no-measure.
OUT/actor-methods.json: per model and method its triangles, vertices, bytes and outer-hull row, and what was left
out with the reason.

  actor_methods.py --data-files DIR --palette PAL --library RUN/actor-library --methods 5,6
                   [--models listed|all|NAME,NAME...] --out RUN/actor-methods [--jobs N] [--no-measure]
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# as tools/actor_library.py: src/ ahead of tools/, so tools/mwad.py does not hide the src/mwad package
for _p in (ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

ENV = 'AMIWIND_ACTOR_METHOD'
CACHE_ENV = 'AMIWIND_PASS_CACHE'   # tools/pass_cache.py ENV: 'off' for this stage's bakes
FOLDER = 'methods'
COMPANIONS = ('.anm', '.tag', '.hld')
MANIFESTS = ('creature-library.json', 'npc-library.json', 'actor-library.json')
# The listed models of the A/B (the creatures and people the seam and girth findings named, those the actor library
# makes): the guar family, the Alit, the ash vampires' mesh (Dagoth Ulen's), the cliff racer, Fargoth, Nedhelas and
# Jiub (the opening's 'chargen name'). The residents of the CHIM towns and rooms (Ten-Tongues Weerhat, Ah-Meesei,
# Abassel Asserbassalit) are baked by the town and room stages, not here.
LISTED = ('r/guar.nif', 'r/guar_white.nif', 'r/guar_withpack.nif', 'r/duskyalit.nif', 'r/ascendedsleeper.nif',
          'r/cliffracer.nif', 'fargoth', 'nedhelas', 'chargen name')


def parse_methods(text):
    """The sorted method numbers of TEXT ('5,6'): each a method of config/actor-reduction-methods.json other than 1
    (method 1 is the image's own model)."""
    import seam_methods
    out = set()
    for word in str(text).replace(' ', '').split(','):
        if not word:
            continue
        if not word.isdigit() or int(word) not in seam_methods.METHODS:
            raise ValueError('--actor-methods: %r is not a method number (%s)' % (
                word, ', '.join(str(n) for n in sorted(seam_methods.METHODS))))
        if int(word) == 1:
            raise ValueError('--actor-methods: method 1 is always baked (the image\'s own model, or its copy where '
                             'this build\'s bake differs); name the others (2 to %d)' % max(seam_methods.METHODS))
        out.add(int(word))
    if not out:
        raise ValueError('--actor-methods: no method named')
    return sorted(out)


def _json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def select(names, meshes, npcs, library):
    """(creature meshes {mesh: [ids]}, NPC record ids, {name: reason left out}) of NAMES ('listed', 'all' or a list
    of creature meshes and NPC record ids) among the actor library's plan (MESHES, NPCS) and its manifests."""
    creatures = _json(Path(library) / 'creature-library.json').get('models', {})
    people = _json(Path(library) / 'npc-library.json').get('npcs', {})
    if names == 'all':
        return ({m: ids for m, ids in meshes.items() if m in creatures},
                sorted(n for n in npcs if n in people), {})
    wanted = LISTED if names == 'listed' else tuple(n.strip() for n in names.split(',') if n.strip())
    chosen, ids, left = {}, [], {}
    for name in wanted:
        low = name.casefold()
        if low in meshes:
            if low in creatures:
                chosen[low] = meshes[low]
            else:
                left[name] = 'the actor library made no standing model of it (%s)' % (
                    _json(Path(library) / 'creature-library.json').get('left_out', {}).get(low) or 'not in its models')
        elif low in npcs:
            if low in people:
                ids.append(low)
            else:
                left[name] = 'the NPC library made no model of it'
        else:
            left[name] = 'not an actor of the actor library (a town or room resident is baked by its own stage)'
    return chosen, sorted(set(ids)), left


def _same(a, b):
    a, b = Path(a), Path(b)
    return a.is_file() and b.is_file() and a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()


def _link_or_copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def models_of(creatures, manifest):
    """{name: {'model', 'table', 'triangles', 'vertices', 'kind', 'mesh' or 'ident'}} of one bake's results:
    CREATURES ({variant key: record}, creature_library.bake) and MANIFEST (npc_library.build)."""
    out = {}
    for key, rec in (creatures or {}).items():
        if '@' in key or '#' in key or not rec.get('model'):
            continue
        out[key] = {'kind': 'creature', 'mesh': key, 'model': rec['model'], 'table': rec.get('table'),
                    'triangles': rec.get('triangles'), 'vertices': rec.get('vertices')}
    for ident, npc in ((manifest or {}).get('npcs') or {}).items():
        rec = (manifest.get('models') or {}).get(npc.get('key'))
        if rec and rec.get('model'):
            out[ident] = {'kind': 'npc', 'ident': ident, 'model': rec['model'], 'table': rec.get('table'),
                          'triangles': rec.get('triangles'), 'vertices': rec.get('vertices')}
    return out


def companions(id1, model):
    """The files of MODEL in ID1: the model, then its layout, tags and held items beside it (COMPANIONS)."""
    stem = Path(id1) / model[:-4]
    return [model] + [model[:-4] + ext for ext in COMPANIONS if stem.with_suffix(ext).is_file()]


def method_layout(text, method, copied):
    """A layout's text with each mover ('>PATH') named as method METHOD's copy when that copy was written (COPIED: the
    model paths written for this method); other movers stay the image's own."""
    words = []
    for word in text.split(' '):
        if word.startswith('>') and word[1:].strip() in copied:
            tail = word[1 + len(word[1:].strip()):]
            word = '>%s/%d/%s%s' % (FOLDER, method, word[1:].strip(), tail)
        words.append(word)
    return ' '.join(words)


def bake_method(method, data, palette, meshes, npcs, bipedal, work, jobs, log=print):
    """Bake MESHES and NPCS with METHOD (1: the build's own setting, the variable unset) into WORK/id1 without the
    unit cache; returns ({name: model facts}, {name: error}, seconds). Both variables are restored after the bake."""
    import creature_library as L
    import npc_library as NL
    before = {name: os.environ.get(name) for name in (ENV, CACHE_ENV)}
    began = time.time()
    if method == 1:
        os.environ.pop(ENV, None)
    else:
        os.environ[ENV] = str(method)
    os.environ[CACHE_ENV] = 'off'
    try:
        id1 = Path(work) / 'id1'
        id1.mkdir(parents=True, exist_ok=True)
        creatures, failed = (L.bake(data, palette, meshes, id1, jobs, 'skeletal', bipedal) if meshes else ({}, {}))
        manifest = NL.build(data, palette, npcs, id1, jobs) if npcs else {'npcs': {}, 'models': {}, 'left_out': {}}
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    errors = dict(failed)
    errors.update({k: str(v) for k, v in (manifest.get('left_out') or {}).items()})
    log('Actor methods: method %d: %d models baked, %d left out - took %.1fs' % (
        method, len(models_of(creatures, manifest)), len(errors), time.time() - began), flush=True)
    return models_of(creatures, manifest), errors, time.time() - began


def table_differs(models, work_id1, library_id1):
    """{name: reason} of the method-1 models whose animation table differs from the actor library's: the model names
    its table by path, so they are left out of every method."""
    return {name: 'its animation table differs from the image\'s (%s): the model names its table by path' % facts['table']
            for name, facts in sorted(models.items())
            if facts.get('table') and not _same(Path(work_id1) / facts['table'], Path(library_id1) / facts['table'])}


def compare_own(models, work_id1, library_id1):
    """{name: what differs} of the method-1 models whose files (the model, its layout, tags and held items) differ
    from the actor library's own: those get a method-1 copy."""
    out = {}
    for name, facts in sorted(models.items()):
        for path in companions(work_id1, facts['model']):
            if not _same(Path(work_id1) / path, Path(library_id1) / path):
                out[name] = 'this build\'s method-1 bake differs from the image\'s %s' % path
                break
    return out


def write_copies(method, models, eligible, work_id1, base_id1, library_id1, out_id1, keep=()):
    """Copy METHOD's baked MODELS (names in ELIGIBLE) into OUT_ID1/methods/METHOD/<path> where the model differs from
    BASE_ID1's (method 1's own bake; the library's for method 1), or is named in KEEP (the models with a method-1 copy:
    without its own copy the gallery would show the image's model), and its table is the library's; returns ({name:
    facts with 'bytes' and 'path'}, {name: reason})."""
    written, left, chosen = {}, {}, []
    for name, facts in sorted(models.items()):
        if name not in eligible:
            continue
        table = facts.get('table')
        if name not in keep and _same(Path(work_id1) / facts['model'], Path(base_id1) / facts['model']):
            left[name] = ('the same model as method 1 (its route does not take the method): no copy' if method != 1
                          else 'the image\'s own model: no copy')
        elif table and not _same(Path(work_id1) / table, Path(library_id1) / table):
            left[name] = 'its animation table differs from the image\'s (%s): the model names its table by path' % table
        else:
            chosen.append((name, facts))
    copied = {facts['model'] for _, facts in chosen}
    base = Path(out_id1) / FOLDER / str(method)
    for name, facts in chosen:
        files = companions(work_id1, facts['model'])
        for path in files:
            target = base / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if path.endswith('.anm'):
                text = (Path(work_id1) / path).read_text(encoding='cp1252')
                target.write_text(method_layout(text, method, copied), encoding='cp1252', newline='\n')
            else:
                shutil.copyfile(Path(work_id1) / path, target)
        written[name] = dict(facts, path='%s/%d/%s' % (FOLDER, method, facts['model']),
                             bytes=(base / facts['model']).stat().st_size, files=len(files))
    return written, left


def install_library(library, out):
    """OUT = the actor library's own files (linked where the volume allows, else copied) and its manifests."""
    library, out = Path(library), Path(out)
    for src in sorted((library / 'id1').rglob('*')):
        if src.is_file():
            _link_or_copy(src, out / 'id1' / src.relative_to(library / 'id1'))
    for name in MANIFESTS:
        if (library / name).is_file():
            shutil.copyfile(library / name, out / name)


def measure_copies(rows, out_id1, data, jobs):
    """The outer-hull row of each copy (ROWS {method: {name: facts}}), in place under 'hull' (or 'hull_error')."""
    import actor_hull_check as A
    tasks, where = [], {}
    for method, models in rows.items():
        for name, facts in models.items():
            key = '%d/%s' % (method, name)
            payload = {'mesh': facts['mesh']} if facts['kind'] == 'creature' else {'ident': facts['ident']}
            tasks.append((key, facts['kind'], Path(out_id1) / facts['path'], payload))
            where[key] = facts
    for key, (row, error) in A.measure(tasks, data, jobs).items():
        if row is None:
            where[key]['hull_error'] = error
        else:
            where[key]['hull'] = row


def run(data, palette, library, methods, names, out, jobs=1, measure=True, log=print):
    """The stage: OUT/id1 (the library's files plus the method copies) and OUT/actor-methods.json; returns the
    report."""
    import actor_library
    from mwad.masters import master_path
    began = time.time()
    library, out = Path(library), Path(out)
    palette = Path(palette).read_bytes()
    master = master_path(data).read_bytes()
    residents, town_refs = actor_library.town_cast(library.parent)
    meshes, bipedal, _scales, npcs, _planned, _corpses = actor_library.plan(master, residents, town_refs)
    meshes, ids, left = select(names, meshes, npcs, library)
    log('Actor methods: methods %s for %d creature meshes and %d NPC records (%s); %d named models left out%s' % (
        ', '.join(str(m) for m in methods), len(meshes), len(ids), names, len(left),
        ''.join('\n  %s: %s' % kv for kv in sorted(left.items()))), flush=True)
    install_library(library, out)
    work = out / 'work'
    own_id1, library_id1 = work / 'm1' / 'id1', library / 'id1'
    own, own_errors, own_seconds = bake_method(1, data, palette, meshes, ids, bipedal, work / 'm1', jobs, log)
    out_of_all = table_differs(own, own_id1, library_id1)
    out_of_all.update({k: 'not baked by method 1: %s' % v for k, v in own_errors.items()})
    for name, why in sorted(out_of_all.items()):
        log('Actor methods: %s left out: %s' % (name, why), flush=True)
    eligible = set(own) - set(out_of_all)
    image_differs = compare_own({n: own[n] for n in eligible}, own_id1, library_id1)
    for name, why in sorted(image_differs.items()):
        log('Actor methods: %s: %s; its method-1 copy is that bake' % (name, why), flush=True)
    report = {'format': 2, 'methods': methods, 'models': names, 'left_out': dict(left, **out_of_all),
              'image_differs': image_differs,
              'own': {name: {k: own[name][k] for k in ('model', 'triangles', 'vertices')} for name in sorted(own)},
              'method_rows': {}, 'method_left_out': {}, 'seconds': {'1': round(own_seconds, 1)}}
    rows = {}
    if image_differs:
        rows[1], _ = write_copies(1, own, set(image_differs), own_id1, library_id1, library_id1, out / 'id1')
    for method in methods:
        models, errors, seconds = bake_method(method, data, palette, meshes, ids, bipedal, work / ('m%d' % method),
                                              jobs, log)
        written, skipped = write_copies(method, models, eligible, work / ('m%d' % method) / 'id1', own_id1,
                                        library_id1, out / 'id1', keep=set(image_differs))
        skipped.update({k: 'not baked by method %d: %s' % (method, v) for k, v in errors.items() if k in eligible})
        rows[method] = written
        report['method_left_out'][str(method)] = skipped
        report['seconds'][str(method)] = round(seconds, 1)
        for name, facts in sorted(written.items()):
            base = own.get(name) or {}
            log('Actor methods: %s method %d: %s triangles (%+d against method 1), %s vertices, %d bytes' % (
                name, method, facts['triangles'], (facts['triangles'] or 0) - (base.get('triangles') or 0),
                facts['vertices'], facts['bytes']), flush=True)
    if measure and rows:
        measure_copies(rows, out / 'id1', data, jobs)
    report['method_rows'] = {str(m): {n: {k: v for k, v in f.items() if k != 'table'} for n, f in sorted(r.items())}
                             for m, r in rows.items()}
    report['copies'] = sum(len(r) for r in rows.values())
    report['seconds']['total'] = round(time.time() - began, 1)
    (out / 'actor-methods.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8',
                                            newline='\n')
    log('Actor methods: %d copies of %d models for methods %s (%d method-1 copies: this build\'s bake differs from the '
        'image\'s model) - took %.1fs (actor-methods.json)' % (
            report['copies'], len(eligible), ', '.join(str(m) for m in methods), len(rows.get(1, {})),
            report['seconds']['total']), flush=True)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--palette', type=Path, required=True, help='the census palette the actor library baked with')
    p.add_argument('--library', type=Path, required=True, help='the actor library stage\'s output (RUN/actor-library)')
    p.add_argument('--methods', required=True, help='the method numbers to copy, e.g. 5,6 (not 1: the image\'s own)')
    p.add_argument('--models', default='listed',
                   help='listed (default: the A/B models, LISTED), all (every model of the actor library) or a '
                        'comma-separated list of creature meshes and NPC record ids')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--no-measure', action='store_true', help='leave out the outer-hull row of each copy')
    a = p.parse_args(argv)
    run(a.data_files, a.palette, a.library, parse_methods(a.methods), a.models, a.out, max(1, a.jobs),
        not a.no_measure)


if __name__ == '__main__':
    main()
