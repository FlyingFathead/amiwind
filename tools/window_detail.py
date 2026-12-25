# SPDX-License-Identifier: GPL-3.0-only
"""Facade windows drawn as low-poly shapes in the CHIM areas config/window-detail.json names
(SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76).

The exterior rule of config/surface-flattening.json bakes the Nord window statics (ex_nord_win_01, ex_nord_win_02)
into one flat textured panel on their wall (since v0.0.23, for frame time). In the areas this file names, each such
window is a model again: the stone surround standing out of the wall, the shutter set back inside it, the metal strips
and hinges in relief. Its profile is the first rung of the file's ladder whose mesh unit passes the acceptance check
below; the last rung is the original's own triangles with planar merge only. A window that no rung passes stops the
build (ValueError, with the numbers): never a flat panel, never a thinner window.

The acceptance check is measured on the faces the mesh unit wrote (the prepared mesh's polygons,
prepare_mesh_bsp._prepare_model, fanned into triangles) and on the reduced triangles they were merged from (the same
static_lod.reduce_for_profile call), against the original's drawn triangles, in the model's own (source) units:
- outer measures: on every axis the result's bounding box is at least OUTER_MIN of the original's and never larger;
- every part (material) of the original is present, and on every axis each part's own box keeps PART_OUTER_MIN;
- each part's surface facing out of the wall (the row's facing), projected on the wall plane, keeps FRONT_MIN, and
  its surface facing each of the four sides (the surround's reveals, seen at an angle) keeps SIDES_MIN;
- shape: the Hausdorff distance (mesh_methods.shape_error, sampled both ways) is at most HAUSDORFF_MAX source units;
- no opening added or closed (new_open and lost_open 0) and no seam or rim torn (seam_torn and rim_torn 0),
  mesh_methods.reduction_quality;
- the written faces cover the reduced triangles' area (planar merge is lossless): otherwise the measured mesh is not
  the one the unit wrote, and that stops the build too.

Called from the areas' mesh loops (chim.seyda.prepare_area, chim.build.prepare_area), outside every unit worker:
first_rung() gives the profile the area's mesh units run with, settle() judges the unit's result after the batch and
builds the next rung only when one fails. The mesh units' code keys stay as they are; only the named windows' units
change (their profile is part of their key).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config/window-detail.json'
FORMAT = 'amiwind-window-detail-1'
ACCEPTANCE_KEYS = ('outer_min', 'part_outer_min', 'front_min', 'sides_min', 'hausdorff_max')
RUNG_METHODS = ('merge', 'meshopt+merge')
# the prepared mesh's polygons are in map units, the source's x 0.25, and leave out slivers whose doubled area there is
# under 0.05 (planar_merge._triangles, mesh_geometry.surface_polygons)
POLYGON_SCALE = 0.25
SLIVER = 0.05
# profile keys a rung sets itself: the flat panel and any earlier reduction or method keys are left out
RUNG_DROPS = ('flatten', 'visual_panel', 'ratio', 'reducer', 'faces', 'method_version', 'meshopt_error_share',
              'visual_triangle_target', 'lod_preserve_border')


def _key(source):
    return source.replace('\\', '/').lower()


def load(path=CONFIG):
    """The window detail table, checked: its areas, acceptance lines and per-model ladders."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('format') != FORMAT:
        raise ValueError('Not a window detail table: %s' % path)
    if not isinstance(data.get('areas'), list) or not all(isinstance(a, str) for a in data['areas']):
        raise ValueError('Window detail areas must be a list of area ids: %s' % path)
    accept = data.get('acceptance') or {}
    for k in ACCEPTANCE_KEYS:
        if not isinstance(accept.get(k), (int, float)):
            raise ValueError('Window detail acceptance needs %s: %s' % (k, path))
    for k in ('outer_min', 'part_outer_min', 'front_min', 'sides_min'):
        if not 0 < accept[k] <= 1:
            raise ValueError('Window detail acceptance %s must be in (0, 1]: %s' % (k, path))
    for source, row in data.get('models', {}).items():
        if source != _key(source):
            raise ValueError('Window detail rows name lower-case sources with /: %s' % source)
        facing = row.get('facing') or {}
        if facing.get('axis') not in (0, 1, 2) or facing.get('sign') not in (-1, 1):
            raise ValueError('Window detail row %s needs facing axis 0-2 and sign -1 or 1' % source)
        ladder = row.get('ladder') or []
        if not ladder or ladder[-1] != {'method': 'merge'}:
            raise ValueError('Window detail row %s: the last rung must be the original ({"method": "merge"})' % source)
        for rung in ladder:
            if rung.get('method') not in RUNG_METHODS:
                raise ValueError('Window detail row %s: unknown rung method %r' % (source, rung.get('method')))
            if rung['method'] == 'meshopt+merge':
                ratio, share = rung.get('ratio'), rung.get('meshopt_error_share')
                if not (isinstance(ratio, (int, float)) and 0 < ratio < 1):
                    raise ValueError('Window detail row %s: a meshopt rung needs a ratio below 1' % source)
                if not (isinstance(share, (int, float)) and 0 <= share <= 0.05):
                    raise ValueError('Window detail row %s: a meshopt rung needs meshopt_error_share 0..0.05' % source)
    return data


def row_of(area, source, table=None):
    """The table's row for SOURCE when AREA is one of its areas, else None."""
    table = table or load()
    if area not in table['areas']:
        return None
    return table.get('models', {}).get(_key(source))


def rung_profile(profile, rung, source, settings=None):
    """PROFILE as one rung builds it: without the flat panel and earlier reduction keys, with the rung's reduction
    and its method's keys (mesh_methods.apply with the rung's method as the table default)."""
    from mesh_methods import apply
    base = {k: v for k, v in profile.items() if k not in RUNG_DROPS}
    if rung['method'] == 'meshopt+merge':
        base['ratio'] = rung['ratio']
        base['meshopt_error_share'] = rung['meshopt_error_share']
    return apply(base, source, settings, table={'default': rung['method'], 'meshes': {}})


def _fan(polys):
    """The written faces as triangles in source units: (vertices, faces with their material) of prepare_mesh_bsp's
    polygons, each wound to face its polygon's normal (the polygon's own corner order does not keep the winding)."""
    import numpy as np
    points, faces = [], []
    for poly, mat, _axes, _offset, normal in polys:
        poly = np.asarray(poly, float)[:, :3] / POLYGON_SCALE
        base = len(points)
        points.extend(poly.tolist())
        turn = np.cross(poly[1] - poly[0], poly[2] - poly[0]) @ np.asarray(normal, float)
        for i in range(1, len(poly) - 1):
            faces.append([base, base + i, base + i + 1, int(mat)] if turn >= 0 else
                         [base, base + i + 1, base + i, int(mat)])
    return np.asarray(points, float).reshape(-1, 3), np.asarray(faces, int).reshape(-1, 4)


def _bounds(v, f):
    p = v[f[:, :3].reshape(-1), :3]
    return p.min(0), p.max(0)


def _facing(v, f, axis, sign):
    import numpy as np
    t = v[f[:, :3], :3]
    a = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])[:, axis] * sign / 2
    return float(a[a > 0].sum())


def _area(v, f, slivers=False):
    """The triangles' area; SLIVERS False: without the ones the polygon step leaves out (SLIVER)."""
    import numpy as np
    t = v[f[:, :3], :3]
    doubled = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    if not slivers:
        doubled = doubled[doubled * POLYGON_SCALE * POLYGON_SCALE >= SLIVER]
    return float(doubled.sum() / 2)


def measure(model, profile, result, row):
    """The acceptance measures of one mesh unit RESULT ((v, f, polys, pieces, lod), the prepared mesh) of the scenery
    record MODEL built with PROFILE, against the original's drawn triangles; ROW: the table row (its facing)."""
    import numpy as np
    from mesh_methods import reduction_quality, shape_error
    from prepare_mesh_bsp import apply_exterior_selection
    from static_lod import reduce_for_profile
    v, f, polys = np.asarray(result[0], float), np.asarray(result[1], int), result[2]
    f = np.asarray(apply_exterior_selection(f, model), int)
    if profile.get('ratio'):
        rv, rf, _ = reduce_for_profile(v, f, profile, model['materials'], model['source'])
        rv, rf = np.asarray(rv, float), np.asarray(rf, int)
    else:
        rv, rf = v, f
    tv, tf = _fan(polys)
    out = {'faces': len(polys), 'triangles': int(len(rf)), 'written_triangles': int(len(tf))}
    if not len(tf):
        out['missing'] = 'no faces written'
        return out
    lo, hi = _bounds(v, f)
    tlo, thi = _bounds(tv, tf)
    size = hi - lo
    ratio = np.where(size > 1e-6, (thi - tlo) / np.maximum(size, 1e-9), 1.0)
    out['outer'] = [round(float(x), 5) for x in ratio]
    out['larger_by'] = round(float(max(0.0, (thi - hi).max(), (lo - tlo).max())), 5)
    axis, sign = row['facing']['axis'], row['facing']['sign']
    sides = [(a, s) for a in range(3) if a != axis for s in (1, -1)]
    parts = {}
    for mi in sorted(set(f[:, 3].tolist())):
        so, wo = f[f[:, 3] == mi], tf[tf[:, 3] == mi]
        name = str(mi)
        if not len(wo):
            parts[name] = {'missing': True}
            continue
        a, b = _bounds(v, so)
        c, d = _bounds(tv, wo)
        ps = b - a
        part = {'triangles': [int(len(so)), int(len(rf[rf[:, 3] == mi]))],
                'outer': [round(float(x), 5) for x in np.where(ps > 1e-6, (d - c) / np.maximum(ps, 1e-9), 1.0)]}
        front = _facing(v, so, axis, sign)
        part['front'] = round(_facing(tv, wo, axis, sign) / front, 5) if front > 1e-9 else None
        kept = [_facing(tv, wo, ax, s) / _facing(v, so, ax, s) for ax, s in sides if _facing(v, so, ax, s) > 1e-9]
        part['sides'] = round(min(kept), 5) if kept else None
        parts[name] = part
    out['parts'] = parts
    q = reduction_quality(v, f, rv, rf)
    out.update({k: q[k] for k in ('new_open', 'lost_open', 'seam_torn', 'rim_torn')})
    out['hausdorff'] = round(float(shape_error(v, f, tv, tf)[0]), 4)
    reduced_area, written_area = _area(rv, rf), _area(tv, tf, slivers=True)
    out['area_match'] = round(written_area / reduced_area, 6) if reduced_area > 0 else None
    return out


def failures(measures, acceptance):
    """The acceptance lines MEASURES fails: [] when it passes. Every measure that is missing fails."""
    bad = []
    if measures.get('missing'):
        return [measures['missing']]
    if min(measures['outer']) < acceptance['outer_min']:
        bad.append('outer measures %s below %s' % (measures['outer'], acceptance['outer_min']))
    if measures['larger_by'] > 1e-4:
        bad.append('larger than the original by %s units' % measures['larger_by'])
    for name, part in measures['parts'].items():
        if part.get('missing'):
            bad.append('part %s missing' % name)
            continue
        if min(part['outer']) < acceptance['part_outer_min']:
            bad.append('part %s outer measures %s below %s' % (name, part['outer'], acceptance['part_outer_min']))
        if part['front'] is not None and part['front'] < acceptance['front_min']:
            bad.append('part %s front surface %s below %s' % (name, part['front'], acceptance['front_min']))
        if part['sides'] is not None and part['sides'] < acceptance['sides_min']:
            bad.append('part %s side surface %s below %s' % (name, part['sides'], acceptance['sides_min']))
    for k in ('new_open', 'lost_open'):
        if measures[k] != 0:
            bad.append('%s %s' % (k, measures[k]))
    for k in ('seam_torn', 'rim_torn'):
        if measures[k] is None or measures[k] > 0:
            bad.append('%s %s' % (k, measures[k]))
    if measures['hausdorff'] > acceptance['hausdorff_max']:
        bad.append('Hausdorff %s over %s' % (measures['hausdorff'], acceptance['hausdorff_max']))
    if measures['area_match'] is None or abs(measures['area_match'] - 1) > 1e-4:
        bad.append('written faces cover %s of the reduced triangles (not the unit\'s mesh)' % measures['area_match'])
    return bad


def first_rung(area, model, profile, settings=None, table=None):
    """(profile, ladder) for the mesh of scenery record MODEL in AREA, before its unit runs: (PROFILE, None) when the
    table does not name it there; else the first rung's profile and the ladder state settle() takes."""
    table = table or load()
    row = row_of(area, model['source'], table)
    if row is None:
        return profile, None
    first = rung_profile(profile, row['ladder'][0], model['source'], settings)
    return first, {'area': area, 'model': model, 'base': profile, 'settings': settings, 'row': row,
                   'acceptance': table['acceptance'], 'first': first}


def settle(ladder, result, run):
    """(profile, result, record) of a window whose first rung's unit gave RESULT (the prepared mesh): that rung when it
    passes the acceptance check, else the next rung that does, each built by RUN(profile) -> the prepared mesh. RECORD
    holds every rung tried with its measures and failures. No rung passing stops the build: ValueError with the
    numbers."""
    model, row, tried = ladder['model'], ladder['row'], []
    for number, rung in enumerate(row['ladder'], 1):
        if number == 1:
            candidate = ladder['first']
        else:
            candidate = rung_profile(ladder['base'], rung, model['source'], ladder['settings'])
            result = run(candidate)
        measures = measure(model, candidate, result, row)
        bad = failures(measures, ladder['acceptance'])
        tried.append({'rung': number, 'rung_row': rung, 'measures': measures, 'failures': bad})
        if not bad:
            return candidate, result, {'area': ladder['area'], 'source': model['source'], 'rung': number,
                                       'rung_row': rung, 'faces': measures['faces'],
                                       'triangles': measures['triangles'], 'tried': tried}
    raise ValueError('%s: window %s passes no rung of config/window-detail.json (SEYDA-HOUSE-WINDOWS-LOST-IN-'
                     'REDUCTION-76): %s' % (ladder['area'], model['source'],
                                            json.dumps([{'rung': t['rung'], 'failures': t['failures']}
                                                        for t in tried])))


def report_line(record):
    """One build log line for a resolved window."""
    rung = record['rung_row']
    how = rung['method'] + (' e%s' % rung['meshopt_error_share'] if 'meshopt_error_share' in rung else '')
    m = record['tried'][-1]['measures']
    front = min((p['front'] for p in m['parts'].values() if p.get('front') is not None), default=None)
    return ('[chim] %s: window %s drawn as a model, rung %d (%s): %d faces, %d triangles, outer measures %s, front '
            'surface kept %s, Hausdorff %s units' % (record['area'], record['source'], record['rung'], how,
                                                    record['faces'], record['triangles'], min(m['outer']), front,
                                                    m['hausdorff']))
