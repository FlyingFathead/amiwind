#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The look book's whole models (docs/lookbook/CLIFF-RACER-WHOLE.md; CREATURE-RACER-MESH-SPIKE-58): a creature model
that a page of the look book names must be its source's whole model in the actor library a build makes, or the build
stops.

The cliff racer was made whole in v0.0.58. From v0.0.66-dev3 to v0.0.67-dev2 the creature library baked it by a route
that did not read its gallery profile: 474 of its 965 triangles, every triangle on three vertices of its own, 62 open
edges, two pieces. It was made whole again in v0.0.67-dev3. Nothing stopped a build in between. This check reads the
model files the actor library stage wrote, whatever route made them, and stops the build when one is not the whole
model by the page's numbers.

A look book page with a "model" entry is checked here:
  "model": {"mesh": "r/cliffracer.nif", "records": ["cliff racer", ...], "triangles": 965, "vertices": 667,
            "open_edges": 0, "pieces": 1, "within": 0.5, "surface": 1.0, "joins": 244, "open_joins": 0}
Every model file the library's manifest (creature-library.json) has for the mesh (each instance scale; the standing
model and the mover) is measured, and the method copies of a test build (id1/methods/N/<the same path>) where they
exist:
  triangles   the model's faces                                                         equal to the page's
  vertices    the model's stored vertices                                               equal to the page's
  open_edges  edges used by one face once equal positions are welded
              (tools/mesh_seam_check.open_edges)                                        at most the page's
  pieces      parts joined by a shared vertex after the same welding                     equal to the page's
  surface     the share of the source's surface (samples every SPACING units, tools/drawn_collision.sample_triangles)
              whose exact distance to the model's triangles is at most "within" units    at least the page's
  back        the same share from the model's surface to the source's (a spike or a stray face shows here)
                                                                                         at least the page's
  joins       the source's joins: every two of its vertices at one position (mesh_seam_check.WELD decimals) at its
              idle's first time, the copies its parts meet on; the source's count       equal to the page's
  open_joins  the joins whose two copies the engine draws on different points of its grid in at least one pose
              (a join of two different bindings, or two different decoded rest positions, that no pose parts is
              counted too: between two table frames the engine blends the bones, and those copies are not proven
              to stay together there)                                                   at most the page's
The model is read as the engine reads its file: the alias model's first frame (on the skeletal route its rest frame
as stored, quantised in its pose box), in Quake units. The source is the mesh posed at its idle's first time, effect
shapes left out (tools/creature_surface.source_shapes), scaled by the model's instance scale; its own triangle count
must equal the page's. The poses: a skeletal model is posed from its decoded block by its animation table (the file
its block names) at every whole frame of the table, with the engine's own arithmetic (skeletal_actor.engine_pose,
AW_SkelPoseVerts); an ordinary alias model is drawn in every frame it stores. The model's vertex i is the source's
vertex i (the whole route keeps every source vertex in its order); a model with another vertex count has its joins
not measured, which is a problem.
Every record the page names must be in the manifest with that mesh and not left out; a corpse model of the mesh is not
measured, so it stops too. Anything the check cannot read or measure is a problem: there is no warning mode and no
switch.

  whole_model_check.py RUN [--data-files DIR] [--stage actor-library] [--page ID] [--out DIR]
      measures RUN/<stage> (the run's build-state.json names the game data when --data-files is not given), prints one
      line per model file and the verdict; --out also writes the look book's report there (LOOKBOOK-REPORT.json, for
      tools/lookbook.py record); exit 1 on any problem
Phases of tools/build_preflight.py EARLY_CHECKS: stored (the actor library a build takes from an earlier run) and
after:actor-library / after:actor-methods (the one this build has just made).
"""
import argparse
import json
import os
import sys
from pathlib import Path

# The build's stop for the look book page CLIFF-RACER-WHOLE (docs/lookbook/CLIFF-RACER-WHOLE.md;
# CREATURE-RACER-MESH-SPIKE-58, LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72): a weaker measure or a softer verdict here lets a
# broken racer through, so a change must pass the page again (tests/test_whole_model_check.py holds the old form).
# LOOKBOOK CLIFF-RACER-WHOLE: confirmed by the maintainer 2026-12-05 on v0.0.72-dev4; a change here must pass this page
ROOT = Path(__file__).resolve().parents[1]
STAGES =('actor-library', 'actor-methods')     # the stages that write a creature library the image installs
MANIFEST = 'creature-library.json'
CORPSE_KEY = '#dead'                            # creature_library.CORPSE_KEY
METHODS = 'methods'                             # actor_methods.FOLDER: a test build's method copies, id1/methods/N/
SPACING = 0.5                                   # units between the surface samples
COUNTS = ('triangles', 'vertices', 'open_edges', 'pieces', 'joins', 'open_joins')
# the pages that must name their model: one taken out of the book, or its "model" entry taken out, is a problem, so
# the stop cannot go away by an edit of the book alone (LOOKBOOK-CLIFF-RACER-NOT-ENFORCED-72)
REQUIRED_PAGES = ('CLIFF-RACER-WHOLE',)


# ------------------------------------------------------------------------------------------------------------ the pages
def load_book(root=ROOT):
    return json.loads((Path(root) / 'tests/lookbook/pages.json').read_text(encoding='utf-8'))


def spec_problems(page):
    """What a page's "model" entry lacks (none: it can be checked)."""
    pid, spec = page.get('id', '?'), page.get('model')
    if not isinstance(spec, dict):
        return ['%s: "model" is an object with %s' % (pid, ', '.join(('mesh', 'records') + COUNTS + ('within', 'surface')))]
    out = []
    if page.get('kind') != 'image':
        out.append('%s: a page with a model is of kind image' % pid)
    if not isinstance(spec.get('mesh'), str) or not spec['mesh'].endswith('.nif') or spec['mesh'] != spec['mesh'].lower():
        out.append('%s: model mesh: the source mesh as the library keys it (lower case, ".nif")' % pid)
    records = spec.get('records')
    if not isinstance(records, list) or not records or not all(isinstance(r, str) and r for r in records):
        out.append('%s: model records: the creature records drawn with the mesh' % pid)
    for key in COUNTS:
        value = spec.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            out.append('%s: model %s: a whole number' % (pid, key))
    for key, top in (('within', None), ('surface', 1.0)):
        value = spec.get(key)
        if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0 or (top and value > top):
            out.append('%s: model %s: a number above 0%s' % (pid, key, ' and at most %g' % top if top else ''))
    return out


def model_pages(book):
    """[(page, model spec)] of the pages that name a whole model."""
    return [(p, p['model']) for p in book.get('pages') or [] if isinstance(p, dict) and 'model' in p]


# ------------------------------------------------------------------------------------------------------- the measures
def read_model(raw):
    """(first frame positions (n, 3) in Quake units, faces (m, 3)) of an alias model file, as the engine reads it."""
    from creature_surface import read_alias
    pos, faces, _skin, _scale = read_alias(raw)
    return pos, faces


def welded_faces(points, faces):
    """FACES on welded vertices: equal positions (mesh_seam_check.WELD decimals) are one vertex."""
    import numpy as np
    from mesh_seam_check import WELD
    _, inverse = np.unique(np.round(np.asarray(points, float), WELD), axis=0, return_inverse=True)
    return inverse.reshape(-1)[np.asarray(faces)[:, :3]]


def count_pieces(points, faces):
    """The parts of a triangle list joined by a shared vertex once equal positions are welded."""
    parent = {}

    def find(v):
        root = v
        while parent.setdefault(root, root) != root:
            root = parent[root]
        while parent[v] != root:
            parent[v], v = root, parent[v]
        return root
    for tri in welded_faces(points, faces).tolist() if len(faces) else []:
        first = find(tri[0])
        for v in tri[1:]:
            other = find(v)
            if other != first:
                parent[other] = first
    return len({find(v) for v in list(parent)})


def count_open_edges(points, faces):
    from mesh_seam_check import open_edges
    return int(len(open_edges(points, faces))) if len(faces) else 0


def copy_pairs(points):
    """(i, j): every two vertices at one position (mesh_seam_check.WELD decimals), the joins a mesh's parts meet on."""
    import numpy as np
    from mesh_seam_check import WELD
    _, inverse = np.unique(np.round(np.asarray(points, float), WELD), axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    order = np.argsort(inverse, kind='stable')
    bounds = np.r_[0, np.flatnonzero(np.diff(inverse[order])) + 1, len(order)]
    first, second = [], []
    for a, b in zip(bounds[:-1].tolist(), bounds[1:].tolist()):
        if b - a > 1:
            x, y = np.triu_indices(b - a, 1)
            first.append(order[a:b][x])
            second.append(order[a:b][y])
    if not first:
        return np.zeros(0, int), np.zeros(0, int)
    return np.concatenate(first), np.concatenate(second)


def alias_frames(raw):
    """(frames (f, n, 3) of grid positions 0..255, the grid step (3,)) of every frame an alias model stores."""
    import struct
    import numpy as np
    h = struct.unpack_from('<4si3f3ff3f8if', raw, 0)
    step, skins, w, hh, nv, nt, nf = np.array(h[2:5]), h[12], h[13], h[14], h[15], h[16], h[17]
    at = 84
    for _ in range(skins):
        if struct.unpack_from('<i', raw, at)[0] != 0:
            raise ValueError('a skin group, which this check does not read')
        at += 4 + w * hh
    at += 12 * nv + 16 * nt
    frames = []
    for _ in range(nf):
        if struct.unpack_from('<i', raw, at)[0] != 0:
            raise ValueError('a frame group, which this check does not read')
        at += 4 + 8 + 16
        frames.append(np.frombuffer(raw, np.uint8, 4 * nv, at).reshape(nv, 4)[:, :3].astype(int))
        at += 4 * nv
    if not frames:
        raise ValueError('an alias model without a frame')
    return np.stack(frames), step


def drawn_frames(raw, id1):
    """(frames (f, n, 3) of the grid points the engine draws the model's vertices on, the grid step (3,), what was
    posed, the decoded skeletal model or None): a skeletal model posed from its decoded block by its animation table
    (the file its block names, under ID1) at every whole frame of the table, with the engine's own arithmetic
    (skeletal_actor.engine_pose, AW_SkelPoseVerts); an ordinary alias model in every frame it stores."""
    import numpy as np
    from actor_frames import skeletal_frames
    if skeletal_frames(raw) is None:
        frames, step = alias_frames(raw)
        return frames, step, '%d stored frame%s' % (len(frames), '' if len(frames) == 1 else 's'), None
    import skeletal_actor as S
    k = S.read_skeletal(raw)
    table = S.read_table((Path(id1) / k['table']).read_bytes())
    if k['table_frames'] != table['frames']:
        raise ValueError('the model indexes %d frames of %s, the table has %d' % (
            k['table_frames'], k['table'], table['frames']))
    frames = np.stack([S.engine_pose(k, table, f) for f in range(table['frames'])])
    return frames, np.asarray(k['pose_step'], float), 'every frame of its table %s' % k['table'], k


def posed_joins(frames, step, pairs, skeletal=None):
    """{'open_joins', 'parted', 'unproven', 'parted_frames', 'join_gap' (units), 'gap_frame'} of the joins PAIRS (i, j)
    in FRAMES (drawn_frames): a join is parted when its two copies are drawn on different grid points in at least one
    frame; on a SKELETAL model (read_skeletal's) a join that no frame parts but whose copies hang on different bones or
    weights, or have different decoded rest positions, is unproven (the engine blends the bones between frames)."""
    import numpy as np
    i, j = (np.asarray(p, int) for p in pairs)
    out = {'open_joins': 0, 'parted': 0, 'unproven': 0, 'parted_frames': 0, 'join_gap': 0.0, 'gap_frame': None}
    if not len(i):
        return out
    parted = np.zeros(len(i), bool)
    for f, grid in enumerate(frames):
        apart = np.any(grid[i] != grid[j], axis=1)
        if apart.any():
            out['parted_frames'] += 1
            gap = float(np.linalg.norm((grid[i] - grid[j]) * step, axis=1).max())
            if gap > out['join_gap']:
                out['join_gap'], out['gap_frame'] = gap, f
        parted |= apart
    same = np.ones(len(i), bool)
    if skeletal is not None:
        k = skeletal
        sec = np.where(np.asarray(k['weight']) > 0, np.asarray(k['second']), -1)
        wgt = np.where(sec >= 0, np.asarray(k['weight']), 0)
        same = ((k['bone'][i] == k['bone'][j]) & (sec[i] == sec[j]) & (wgt[i] == wgt[j])
                & np.all(k['rest'][i] == k['rest'][j], axis=1)
                & ((sec[i] < 0) | np.all(k['rest2'][i] == k['rest2'][j], axis=1)))
    out['parted'] = int(parted.sum())
    out['unproven'] = int((~parted & ~same).sum())
    out['open_joins'] = out['parted'] + out['unproven']
    return out


def surface_share(from_tris, to_tris, within, spacing=SPACING):
    """(share of FROM_TRIS's surface samples whose exact distance to TO_TRIS is at most WITHIN, the largest distance,
    the samples): no samples or no triangles to measure against is (0.0, inf, n), never a pass."""
    import numpy as np
    from drawn_collision import sample_triangles
    from mold_shell import closest_points
    points, _ = sample_triangles(np.asarray(from_tris, float), spacing)
    if not len(points) or not len(to_tris):
        return 0.0, float('inf'), int(len(points))
    d, _, _ = closest_points(points, np.asarray(to_tris, float))
    return float((d <= within).mean()), float(d.max()), int(len(points))


def source_mesh(data, mesh, biped):
    """(points, faces) of the source mesh posed at its idle's first time, effect shapes left out, Quake units."""
    import numpy as np
    from creature_surface import source_shapes
    shapes = source_shapes(data, mesh, biped)
    points, faces, at = [], [], 0
    for s in shapes:
        p = np.asarray(s['positions'][0], float)
        points.append(p)
        faces.append(np.asarray(s['faces'])[:, :3] + at)
        at += len(p)
    if not points:
        raise ValueError('the source mesh %s has no visible shape' % mesh)
    return np.concatenate(points), np.concatenate(faces)


def measure(raw, source_points, source_faces, within, scale=1.0, id1=None, pairs=None):
    """The row of one model file against its source (scaled by the model's instance SCALE about the origin); with
    PAIRS (the source's joins, copy_pairs) the joins in the poses the engine draws (drawn_frames: ID1 holds the
    animation table a skeletal model names)."""
    import numpy as np
    pos, faces = read_model(raw)
    source = np.asarray(source_points, float)[np.asarray(source_faces)] * float(scale)
    tris = np.asarray(pos, float)[np.asarray(faces)]
    surface, worst, samples = surface_share(source, tris, within)
    back, back_worst, back_samples = surface_share(tris, source, within)
    row = {'triangles': int(len(faces)), 'vertices': int(len(pos)), 'open_edges': count_open_edges(pos, faces),
           'pieces': count_pieces(pos, faces), 'surface': surface, 'surface_worst': worst, 'samples': samples,
           'back': back, 'back_worst': back_worst, 'back_samples': back_samples, 'joins': 0, 'open_joins': None,
           'posed': 'no joins to pose', 'drawn_frames': 0}
    if pairs is None or not len(pairs[0]):
        row['open_joins'] = 0
        return row
    row['joins'] = int(len(pairs[0]))
    if len(pos) != len(source_points):
        row['posed'] = ('the joins are not measured: the model has %d vertices, the source %d (the whole model keeps '
                        'every source vertex in its order)' % (len(pos), len(source_points)))
        return row
    frames, step, what, skeletal = drawn_frames(raw, id1)
    row.update(posed_joins(frames, step, pairs, skeletal), posed=what, drawn_frames=int(len(frames)))
    return row


def verdict(spec, row):
    """[problem] of one measured model file against the page's numbers (none: it is the whole model)."""
    out = []
    for key, word in (('triangles', 'triangles'), ('vertices', 'vertices'), ('pieces', 'pieces')):
        if row[key] != spec[key]:
            out.append('%d %s, the whole model has %d' % (row[key], word, spec[key]))
    if row['open_edges'] > spec['open_edges']:
        out.append('%d open edges, the whole model has %d' % (row['open_edges'], spec['open_edges']))
    if row['surface'] < spec['surface']:
        out.append('%.2f %% of the source surface within %g units of the model (the whole model: %g %%; farthest %.2f)'
                   % (100 * row['surface'], spec['within'], 100 * spec['surface'], row['surface_worst']))
    if row['back'] < spec['surface']:
        out.append('%.2f %% of the model surface within %g units of the source (the whole model: %g %%; farthest %.2f)'
                   % (100 * row['back'], spec['within'], 100 * spec['surface'], row['back_worst']))
    if row['open_joins'] is None:
        out.append(row['posed'])
    elif row['open_joins'] > spec['open_joins']:
        if row.get('parted'):
            out.append('%d of the %d joins of the source open in the poses the engine draws (%s, %d poses: %d with an '
                       'open join; widest gap %.3f units, pose %d; the whole model: %d)'
                       % (row['parted'], row['joins'], row['posed'], row['drawn_frames'], row['parted_frames'],
                          row['join_gap'], row['gap_frame'], spec['open_joins']))
        if row.get('unproven'):
            out.append('%d of the %d joins of the source have their two copies on different bones, weights or decoded '
                       'rest positions: no table frame parts them, but between the frames the engine blends the bones '
                       'and they are not proven to stay together' % (row['unproven'], row['joins']))
    return out


def describe(row, spec):
    text = ('%d triangles, %d vertices, %d open edges, %d piece%s; %.2f %% of the source surface within %g units '
            '(farthest %.3f, %d samples), %.2f %% of the model surface within %g units of the source (farthest %.3f, '
            '%d samples)' % (row['triangles'], row['vertices'], row['open_edges'], row['pieces'],
                             '' if row['pieces'] == 1 else 's', 100 * row['surface'], spec['within'],
                             row['surface_worst'], row['samples'], 100 * row['back'], spec['within'], row['back_worst'],
                             row['back_samples']))
    if row['open_joins'] is None:
        return text + '; ' + row['posed']
    return text + '; %d joins, %d open in %d pose%s the engine draws (%s)' % (
        row['joins'], row['open_joins'], row['drawn_frames'], '' if row['drawn_frames'] == 1 else 's', row['posed'])


# ------------------------------------------------------------------------------------------------------- the library
def model_files(spec, manifest, library):
    """([(label, path, scale)] of every model file the library has for the page's mesh, [problem])."""
    mesh, out, problems = spec['mesh'], [], []
    models = manifest.get('models') or {}
    id1 = Path(library) / 'id1'
    if mesh not in models:
        problems.append('no model of %s in the library' % mesh)
    for key, record in sorted(models.items()):
        if key == mesh + CORPSE_KEY:
            problems.append('%s: a corpse model of the mesh (%s), which this check does not measure' % (
                key, record.get('model')))
            continue
        if key.partition('@')[0] != mesh:
            continue
        for role in ('model', 'mover'):
            path = record.get(role)
            if not path:
                continue
            scale = float(record.get('scale') or 1.0)
            out.append(('%s %s' % (key, path), id1 / path, scale))
            methods = id1 / METHODS
            if methods.is_dir():
                for copy in sorted(methods.glob('*/' + path)):
                    out.append(('%s method %s %s' % (key, copy.relative_to(methods).parts[0], path), copy, scale))
    return out, problems


def record_problems(spec, manifest):
    """Every record the page names is in the library with the page's mesh and is not left out."""
    bases, left = manifest.get('bases') or {}, manifest.get('left_out') or {}
    out = []
    for ident in spec['records']:
        base = bases.get(ident)
        if base is None:
            out.append('the record %s is not in the library' % ident)
        elif base.get('mesh') != spec['mesh'] or base.get('dead'):
            out.append('the record %s is drawn with %s%s, not the whole model of %s' % (
                ident, base.get('mesh'), ' (a corpse)' if base.get('dead') else '', spec['mesh']))
        if ident in left:
            out.append('the record %s was left out: %s' % (ident, left[ident]))
    if spec['mesh'] in left:
        out.append('%s was left out: %s' % (spec['mesh'], left[spec['mesh']]))
    return out


def biped_of(data, mesh):
    """True when a creature record drawn with MESH is two-legged (its flags' bit 1, as tools/actor_library.py reads)."""
    from creature_library import plan
    from mwad.masters import master_path
    planned = plan(master_path(Path(data)).read_bytes())
    return any(planned['bases'][i]['flags'] & 1 for i in planned['meshes'].get(mesh, ()))


def check_library(library, data_files, book=None, pages=None, log=print):
    """({page id: {'rows': [(label, row, problems)], 'problems': [...]}}, [problem]) of the creature library folder
    LIBRARY (its creature-library.json and id1/) against the book's whole-model pages (PAGES: their ids, else all)."""
    book = load_book() if book is None else book
    results, problems = {}, []
    path = Path(library) / MANIFEST
    named = {page['id'] for page, _spec in model_pages(book)}
    for pid in REQUIRED_PAGES:
        if pid not in named and (not pages or pid in pages):
            problems.append('%s: the look book has no such page with a "model" entry: its whole model is not '
                            'measured' % pid)
    for page, spec in model_pages(book):
        if pages and page['id'] not in pages:
            continue
        pid = page['id']
        res = results[pid] = {'rows': [], 'problems': []}
        bad = spec_problems(page)
        if bad:
            res['problems'] += bad
            continue
        if not path.is_file():
            res['problems'].append('%s has no %s: the model of %s is not measured' % (library, MANIFEST, spec['mesh']))
            continue
        if data_files is None:
            res['problems'].append('no game data folder to pose %s from: not measured' % spec['mesh'])
            continue
        try:
            manifest = json.loads(path.read_text(encoding='utf-8'))
            res['problems'] += record_problems(spec, manifest)
            files, bad = model_files(spec, manifest, library)
            res['problems'] += bad
            points, faces = source_mesh(data_files, spec['mesh'], biped_of(data_files, spec['mesh']))
        except Exception as error:  # noqa: BLE001 (what cannot be read is unmeasured: a problem, never a pass)
            res['problems'].append('%s: not measured (%s: %s)' % (spec['mesh'], type(error).__name__, error))
            continue
        if len(faces) != spec['triangles']:
            res['problems'].append('the source %s has %d triangles, the page %d: the game data or the page differs'
                                   % (spec['mesh'], len(faces), spec['triangles']))
        pairs = copy_pairs(points)
        if len(pairs[0]) != spec['joins']:
            res['problems'].append('the source %s has %d joins, the page %d: the game data or the page differs'
                                   % (spec['mesh'], len(pairs[0]), spec['joins']))
        res['source'] = {'triangles': int(len(faces)), 'vertices': int(len(points)),
                         'open_edges': count_open_edges(points, faces), 'pieces': count_pieces(points, faces),
                         'joins': int(len(pairs[0]))}
        for label, file, scale in files:
            if not file.is_file():
                res['problems'].append('%s: the file is not in the library: not measured' % label)
                continue
            try:
                row = measure(file.read_bytes(), points, faces, spec['within'], scale, Path(library) / 'id1', pairs)
            except Exception as error:  # noqa: BLE001
                res['problems'].append('%s: not measured (%s: %s)' % (label, type(error).__name__, error))
                continue
            found = verdict(spec, row)
            res['rows'].append((label, row, found))
            res['problems'] += ['%s: %s' % (label, p) for p in found]
            log('  %s %s: %s' % ('FAIL' if found else 'PASS', label, describe(row, spec)))
    for pid, res in sorted(results.items()):
        problems += ['%s (%s): %s' % (pid, Path(library).name, p) for p in res['problems']]
    return results, problems


# --------------------------------------------------------------------------------------------- the build's early checks
def _data_files(context, run=None):
    """The game data folder: the build's option, else the run's build-state.json, else AMIWIND_DATA_FILES."""
    if getattr(context, 'data_files', None):
        return Path(context.data_files)
    state = Path(run or context.run or '.') / 'build-state.json'
    if state.is_file():
        value = json.loads(state.read_text(encoding='utf-8')).get('data_files')
        if value:
            return Path(value)
    return Path(os.environ['AMIWIND_DATA_FILES']) if os.environ.get('AMIWIND_DATA_FILES') else None


def stored(context):
    """Phase stored: the creature library a build takes from an earlier run."""
    problems = []
    for stage in STAGES:
        if stage not in context.steps:
            continue
        source = context.reused.get(stage)
        if source is None:
            context.log('  %s: made by this build; its whole models are measured the moment it has passed' % stage)
            continue
        problems += check_library(Path(source) / stage, _data_files(context, source), log=context.log)[1]
    return problems


def after(context):
    """Phase after:actor-library and after:actor-methods: the creature library this build has just made."""
    run = Path(context.run)
    problems = []
    for stage in STAGES:
        if context.phase == 'after:' + stage:
            problems += check_library(run / stage, _data_files(context, run), log=context.log)[1]
    return problems
# LOOKBOOK CLIFF-RACER-WHOLE end


# ---------------------------------------------------------------------------------------------- the look book's report
def page_report(book, results, run, stage):
    """The look book's report rows (tools/lookbook.py write_report) of the measured pages."""
    by_id = {p['id']: p for p in book['pages']}
    out = []
    for pid, res in sorted(results.items()):
        page = by_id[pid]
        checks = ['%s %s: %s' % ('FAIL' if found else 'PASS', label, describe(row, page['model']))
                  for label, row, found in res['rows']]
        if res.get('source'):
            s = res['source']
            checks.insert(0, 'source %s posed at its idle\'s first time: %d triangles, %d vertices, %d open edges, %d '
                             'piece%s, %d joins' % (page['model']['mesh'], s['triangles'], s['vertices'],
                                                    s['open_edges'], s['pieces'], '' if s['pieces'] == 1 else 's',
                                                    s.get('joins', 0)))
        checks += ['FAIL ' + p for p in res['problems'] if not any(p.startswith(label + ':')
                                                                  for label, _r, _f in res['rows'])]
        out.append({'page': pid, 'state': 'FAIL' if res['problems'] else 'PASS', 'title': page.get('title', ''),
                    'register': page.get('register', []), 'known': page.get('known', ''), 'checks': checks,
                    'stills': [], 'stop': '', 'session': '%s/%s' % (Path(run).name, stage)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                 epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run', type=Path, help='the run folder')
    ap.add_argument('--data-files', type=Path)
    ap.add_argument('--stage', default='actor-library', choices=STAGES)
    ap.add_argument('--page', action='append', help='a page id (default: every page with a model)')
    ap.add_argument('--out', type=Path, help='write LOOKBOOK-REPORT.json there')
    a = ap.parse_args(argv)
    data = a.data_files or _data_files(argparse.Namespace(data_files=None, run=a.run), a.run)
    book = load_book()
    results, problems = check_library(a.run / a.stage, data, book, a.page)
    if not results:
        problems.append('no look book page with a model%s' % (' named %s' % ', '.join(a.page) if a.page else ''))
    for p in problems:
        print('PROBLEM ' + p)
    if a.out:
        import lookbook
        ok, lines = lookbook.write_report(book, page_report(book, results, a.run, a.stage), a.out)
        print(lines[-1])
    print('WHOLE MODELS %s: %d page%s, %d problem%s' % ('FAIL' if problems else 'PASS', len(results),
                                                        '' if len(results) == 1 else 's', len(problems),
                                                        '' if len(problems) == 1 else 's'))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
    sys.exit(main())
