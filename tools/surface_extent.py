# SPDX-License-Identifier: GPL-3.0-only
"""Surface extents: the engine's limit, the texel density and the repeat bake (ENGINE-SURFACE-EXTENT-67).

The engine draws a lit surface from a surface-cache block of its texture extent (texels, extents >> mip per axis)
and lights it from a lightmap of (extent >> 4) + 1 samples per axis. Quake's limit is 256 texels, and the converter
cuts every surface whose span passes it (mesh_geometry.split_surface: a guarded span over 240 is cut 224 texels from
its low grid line). A large face with a dense or much repeated texture so becomes many faces: in v0.0.66, 557 model
rows convert to more triangles than the original game's (docs/chim/MESH_METHODS.md "Surface extents"). Splitting
does not change the lit texels in total; it adds faces, edges, spans and duplicated lightmap borders.

THE OWN ROUTE: the models that need it, each by its own row, never a world-wide rebuild (decided for the project on
17 November 2026). config/surface-extent-models.json lists them, keyed by model path and the SHA-256 of the NIF
file, so only those model types change; every other model keeps method 1, the converter's cut at 256, its unit keys
and its bytes. EXPERIMENTAL AND OFF BY DEFAULT (v0.0.76): a default build takes no route at all, so every model,
the listed ones too, keeps method 1, its unit keys and its bytes, and the stages' command lines and environment are
those of a build without this module; a build takes the route with --surface-route own (AMIWIND_SURFACE_ROUTE=own).
A row chooses, for its model, among three switches (each selectable, none deletes the method before):

1. THE LIMIT: a build setting, because the engine is compiled with it (AMIWIND_SURFACE_EXTENT; tools/build.py
   --surface-extent N; -DAW_SURF_EXTENT=N, engine/aga/src/aw_surfext.h: model.c's load check, d_surf.c's cache block
   width and bytes, r_surf.c's lightmap scratch). The tested values only (SUPPORTED; anything else is refused), 256
   the default (Quake's). A routed model is cut at the build's limit, or at its row's own "limit" when lower, with the
   same margin as today: a guarded span over N - 16 is cut N - 32 texels from its low grid line (240 / 224 at 256; the
   1/16-texel guard kept; the brush check, surface_grid.check_lumps, runs at N). The engine accepts every map made at
   a lower limit.
2. THE TEXEL DENSITY ("density": "fit"): a surface the limit would cut gets, along each axis that needs it, its
   texture at half or quarter resolution (box-filtered from the full-size one) and a texel scale to match, the least
   coarsening that fits; where each repeat lies and the geometry are the original's, only the texel count drops: less
   sharp up close, a half or a quarter of the cache bytes and lightmap samples.
3. THE REPEAT BAKE ("repeat_bake": "on"): along an axis where a surface repeats its texture more than REPEAT_BAKE_OVER
   times (in_dagoth_scaffold00's ropes repeat their texture 999 times along their length: a surface of about 64,000
   texels that no limit holds), the texture is averaged along that axis, what so many repeats look like at any
   distance the screen resolves, and that axis gets BAKE_TEXELS_PER_UNIT texels per unit (less where that would still
   be cut). The other axis keeps its mapping; the geometry is kept; no vertex's coordinates are wrapped (that would
   change the interpolation and open seams).

The converter applies 2 and 3 as one plan per surface (plan) before the cut (split_at). A surface with a planned
texture draws a derived texture: the material's texture filtered per axis (FACTORS: full, half, quarter, averaged),
made at build time from the player's own game files like every texture (texture_unit_texel), never shipped.

A/B: AMIWIND_SURFACE_ROUTE=off (the default) draws every listed model by method 1 (the method before), =own takes
the rows' route; AMIWIND_SURFACE_DENSITY and AMIWIND_REPEAT_BAKE (off or fit / on) override every row's own choice on
a build that takes the route, so each switch can be measured alone and together on the same build (tools/build.py
--surface-route, --surface-density, --repeat-bake). The repeat catcher (catch_prepared, write_catcher) runs with the
route only.

Why the default keys do not move: a routed model's mesh is a unit of its own kind ('mesh-extent'), its derived
textures too ('texture-texel'), and its variants and tiles at a limit over 256 ('*-extent', extent_kinds); their
workers are the default ones with the converter's cut, its polygon lists and the brush check's limit swapped for this
module's for the length of the call (as stair_mesh.mesh_unit_stair swaps the collision and model_method2 the drawn
mesh). The default kinds' code never reaches this module (chim.units.CODE_ENTRIES; tests/test_code_key.py), the
row is in the routed model's profile and so in its key (chim.build.mesh_fingerprint), and a model without a row is
handed to the default worker exactly as before.
"""
import hashlib
import json
import math
import os
from pathlib import Path

# numpy is imported inside the functions that use it: tools/build.py's option parser imports this module, and the
# builder's dependency plan runs before any third-party module is installed (tests/test_build_bootstrap_imports.py)

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / 'config' / 'surface-extent-models.json'
UNIT_KIND = 'mesh-extent'
TEXTURE_KIND = 'texture-texel'
ENV_LIMIT = 'AMIWIND_SURFACE_EXTENT'
ENV_ROUTE = 'AMIWIND_SURFACE_ROUTE'          # off (default: method 1 for every model) | own (the rows' route)
ENV_DENSITY = 'AMIWIND_SURFACE_DENSITY'      # unset: each row's own; off | fit: every row (an A/B)
ENV_BAKE = 'AMIWIND_REPEAT_BAKE'             # unset: each row's own; off | on: every row (an A/B)
ROUTE_MODES = ('own', 'off')
ROUTE_DEFAULT = 'off'          # EXPERIMENTAL: no model takes the route unless the build asks (--surface-route own)
DEFAULT = 256
# the tested values: native tests at each (tests/test_surface_extent_native.py), the converter's at each
SUPPORTED = (256, 384, 512, 768, 1024)
DENSITY_MODES = ('off', 'fit')
BAKE_MODES = ('off', 'on')
GUARD = 1 / 16                 # surface_grid.GRID_GUARD: the span a split measures is widened by it on each side
MARGIN = 16                    # a kept span is at most limit - MARGIN (240 at 256), a cut lies limit - 2*MARGIN on
REPEAT_BAKE_OVER = 16.0        # texture repeats along one axis of one surface above which the repeat bake averages it
BAKE_TEXELS_PER_UNIT = 1.0     # texels per Quake unit along an averaged axis (Quake's own scale: a light sample per 16)
MIN_TEXTURE = 16               # the smallest texture side (prepare_quake.miptex: multiples of 16)
AVERAGED = 0                   # a factor: the axis averaged (MIN_TEXTURE texels, all the same)
FACTORS = (1, 2, 4, AVERAGED)  # per axis: full, half, quarter resolution, averaged
KEY_FORM = 'surface-extent-1'  # part of every key of this module's kinds


def _choice(value, env, default, allowed, what):
    v = value if value is not None else (os.environ.get(env) or default)
    v = str(v).strip().lower()
    if v not in allowed:
        raise ValueError('Unsupported %s %r (tested: %s)' % (what, v, ', '.join(allowed)))
    return v


def limit(value=None):
    """The build's surface extent limit: VALUE, else AMIWIND_SURFACE_EXTENT, else 256; only the tested values."""
    raw = value if value is not None else (os.environ.get(ENV_LIMIT) or DEFAULT)
    try:
        n = int(str(raw).strip())
    except ValueError:
        raise ValueError('Unsupported surface extent %r (tested: %s)' % (raw, ', '.join(map(str, SUPPORTED))))
    if n not in SUPPORTED:
        raise ValueError('Unsupported surface extent %d (tested: %s)' % (n, ', '.join(map(str, SUPPORTED))))
    return n


def route(value=None):
    """The build's surface route: VALUE, else AMIWIND_SURFACE_ROUTE, else ROUTE_DEFAULT (off)."""
    return _choice(value, ENV_ROUTE, ROUTE_DEFAULT, ROUTE_MODES, 'surface route')


def density_override(value=None):
    """The build's override of every row's density (None: each row's own)."""
    v = value if value is not None else os.environ.get(ENV_DENSITY)
    return None if v in (None, '') else _choice(v, ENV_DENSITY, 'off', DENSITY_MODES, 'surface density')


def repeat_bake_override(value=None):
    """The build's override of every row's repeat bake (None: each row's own). (Not a bake: tools/reuse_all.py
    uncached_bakes reads a top-level bake_* function of a module that runs a pool as a per-item bake.)"""
    v = value if value is not None else os.environ.get(ENV_BAKE)
    return None if v in (None, '') else _choice(v, ENV_BAKE, 'off', BAKE_MODES, 'repeat bake')


def settings():
    """The build's settings: the limit the engine is compiled with, the route and the two overrides."""
    return {'limit': limit(), 'route': route(), 'density': density_override(), 'repeat_bake': repeat_bake_override()}


# ------------------------------------------------------------------------------------------------ the table

def load_table(path=None):
    """config/surface-extent-models.json, checked: rows keyed by lower-case model path, each with the NIF's SHA-256,
    its switches (density off | fit, repeat_bake off | on, an optional own limit from SUPPORTED) and its record (where
    it came from, the measured counts, the A/B)."""
    data = json.loads(Path(path or TABLE).read_text(encoding='utf-8'))
    if data.get('format') != 1:
        raise ValueError('config/surface-extent-models.json: unknown format')
    for source, row in data['models'].items():
        where = 'config/surface-extent-models.json %s' % source
        if source != source.replace('\\', '/').lower() or not source.startswith('meshes/'):
            raise ValueError('%s: model paths are lower-case meshes/...' % where)
        if len(str(row.get('source_sha256', ''))) != 64:
            raise ValueError('%s: source_sha256 (the NIF file) is required' % where)
        if row.get('density', 'off') not in DENSITY_MODES or row.get('repeat_bake', 'off') not in BAKE_MODES:
            raise ValueError('%s: density is off or fit, repeat_bake off or on' % where)
        if 'limit' in row:
            limit(row['limit'])
        for key in ('source', 'counts', 'ab'):
            if key not in row:
                raise ValueError('%s: every row records its %s' % (where, key))
    for source, row in data.get('exceptions', {}).items():
        if source != source.replace('\\', '/').lower() or len(str(row.get('source_sha256', ''))) != 64 \
                or not row.get('why'):
            raise ValueError('config/surface-extent-models.json exceptions %s: a lower-case path, the NIF\'s '
                             'source_sha256 and why it keeps method 1' % source)
    return data


def row_for(model, table):
    """The row of a scenery-index model, or None: its path and its NIF file's SHA-256 must both match."""
    source = str(model.get('source', '')).replace('\\', '/').lower()
    row = table['models'].get(source)
    if row is None or model.get('source_sha256') != row['source_sha256']:
        return None
    return row


def apply_route(profile, model, table=None, values=None):
    """PROFILE (method 1, as the stage made it) with the model's own route ('surface_route': the limit, density and
    repeat bake it is converted with) when the model has a row and the build takes the route; else PROFILE unchanged.
    The route is part of the profile, so of the mesh unit's key (chim.build.mesh_fingerprint). A method-2 mesh
    (model_method2.is_method2: its drawn mesh is hand-made, not converted) never takes the route."""
    s = values or settings()
    if s['route'] != 'own':
        return profile
    if 'visual_method2' in (profile or {}):     # model_method2.is_method2
        return profile
    table = load_table() if table is None else table
    row = row_for(model, table)
    if row is None:
        return profile
    n = min(int(row.get('limit', s['limit'])), s['limit'])
    spec = {'form': KEY_FORM, 'limit': n,
            'density': s['density'] or row.get('density', 'off'),
            'repeat_bake': s['repeat_bake'] or row.get('repeat_bake', 'off'),
            'bake_over': REPEAT_BAKE_OVER, 'bake_texels_per_unit': BAKE_TEXELS_PER_UNIT}
    if n == DEFAULT and spec['density'] == 'off' and spec['repeat_bake'] == 'off':
        return profile                      # the row asks for nothing method 1 does not do: method 1, its key kept
    return dict(profile, surface_route=spec)


def route_of(profile):
    return (profile or {}).get('surface_route')


# ------------------------------------------------------------------------------------------------ the repeat catcher

CATCH_OVER = 16.0          # a triangle that repeats its texture more than this along one axis is listed
CATCH_EXTREME = 64.0       # and counted apart above this (in_dagoth_scaffold00: 999 on its ropes)


def catch_mesh(vertices, faces):
    """The repeat catcher's numbers of one source mesh (UV-REPEAT-CATCHER-67): per triangle, the larger of its u and v
    ranges in texture repeats; {'triangles', 'max_repeat', 'over_16', 'over_64'}, or None for a mesh without UVs. At
    the default texture size 64, a triangle over 3.75 repeats is cut at limit 256 however it is merged; one over 16
    becomes a surface over 1,024 texels that no tested limit holds whole."""
    import numpy as np
    v, f = np.asarray(vertices, dtype=float), np.asarray(faces, dtype=np.int64)
    if not len(f) or v.ndim != 2 or v.shape[1] < 5:
        return None
    uv = v[:, 3:5][f[:, :3]]
    span = (uv.max(axis=1) - uv.min(axis=1)).max(axis=1)
    return {'triangles': int(len(f)), 'max_repeat': round(float(span.max()), 2),
            'over_16': int((span > CATCH_OVER).sum()), 'over_64': int((span > CATCH_EXTREME).sum())}


def exception_for(model, table):
    source = str(model.get('source', '')).replace('\\', '/').lower()
    row = table.get('exceptions', {}).get(source)
    return row if row is not None and model.get('source_sha256') == row['source_sha256'] else None


def catch_prepared(models, prepared, table):
    """{model path: the catcher's numbers} of the prepared meshes (their source v, f) with a triangle over CATCH_OVER
    repeats, each marked routed (a row of the table) or with its recorded exception."""
    out = {}
    for mi, res in prepared.items():
        stats = catch_mesh(res[0], res[1]) if res is not None else None
        if not stats or not stats['over_16']:
            continue
        model = models[mi]
        exc = exception_for(model, table)
        # routed: the model took its route in this build (its profile carries it; with --surface-route off, none)
        out[str(model['source']).replace('\\', '/').lower()] = dict(
            stats, source_sha256=model.get('source_sha256'), routed=bool(route_of(model.get('_profile'))),
            has_row=row_for(model, table) is not None, exception=exc['why'] if exc else None)
    return out


def write_catcher(out_dir, catches, where='rooms'):
    """The repeat catcher's list of one stage (OUT/surface-catcher.json and .md; never fails the build): every model
    with a triangle over CATCH_OVER repeats, the rooms it stands in, whether it is routed or has an exception. The
    ones with neither are the next rows (or exceptions) to write. Returns the summary for the stage's receipt."""
    from pathlib import Path as _Path
    rows = sorted(catches.items(), key=lambda kv: (-kv[1]['max_repeat'], kv[0]))
    open_rows = [s for s, r in rows if not r.get('has_row') and not r['exception']]
    summary = {'format': 'aw-surface-catcher-1', 'where': where, 'over': CATCH_OVER, 'extreme': CATCH_EXTREME,
               'models': len(rows), 'extreme_models': sum(1 for _, r in rows if r['over_64']),
               'routed': sum(1 for _, r in rows if r['routed']),
               'rows_not_taken': sum(1 for _, r in rows if r.get('has_row') and not r['routed']),
               'exceptions': sum(1 for _, r in rows if r['exception']), 'open': len(open_rows)}
    out_dir = _Path(out_dir)
    (out_dir / 'surface-catcher.json').write_text(json.dumps(dict(summary, rows=dict(rows)), indent=1, sort_keys=True)
                                                  + '\n', encoding='utf-8', newline='\n')
    md = ['# Texture repeats per triangle (the repeat catcher, %s)' % where, '',
          '%(models)d models have a triangle that repeats its texture more than %(over)g times (%(extreme_models)d over '
          '%(extreme)g): %(routed)d on their own surface route, %(rows_not_taken)d with a row this build did not take '
          '(the route off), %(exceptions)d with a recorded exception, %(open)d with neither a row nor an exception '
          '(config/surface-extent-models.json).' % summary, '',
          '| Model | Largest repeat | Triangles over 16 / 64 | Of | Route | Rooms |', '| --- | ---: | ---: | ---: | --- | ---: |']
    for source, r in rows:
        md.append('| `%s` | %.1f | %d / %d | %d | %s | %d |' % (
            source, r['max_repeat'], r['over_16'], r['over_64'], r['triangles'],
            'own route' if r['routed'] else 'row, route off' if r.get('has_row') else
            ('exception: ' + r['exception']) if r['exception'] else 'none',
            len(r.get('rooms', ()))))
    (out_dir / 'surface-catcher.md').write_text('\n'.join(md) + '\n', encoding='utf-8', newline='\n')
    print('[surface catcher] %(models)d models repeat a texture more than %(over)g times on one triangle '
          '(%(extreme_models)d over %(extreme)g): %(routed)d routed, %(exceptions)d exceptions, %(open)d open' % summary
          + (': ' + ', '.join(open_rows[:12]) + (' ...' if len(open_rows) > 12 else '') if open_rows else ''),
          flush=True)
    return summary


def unit_kind(profile, default='mesh'):
    """The unit kind of a room mesh with this profile: UNIT_KIND on the route, else model_method2.unit_kind's (a
    method-2 mesh its own kind, every other mesh DEFAULT), so with the route off every kind is as before."""
    if route_of(profile):
        return UNIT_KIND
    from model_method2 import unit_kind as method2_kind
    return method2_kind(profile, default)


def run_mesh_units(items, worker, jobs, cache, kind='mesh'):
    """run_units for mesh items [(fp, (mi, model, profile, archive, textures))] in their order: the routed meshes on
    their own unit kind and worker (mesh_unit_extent), every other mesh as model_method2.run_mesh_units runs it (a
    method-2 mesh on its own kind, the rest on KIND with WORKER), as before."""
    from chim.units import run_units
    from model_method2 import run_mesh_units as run_method2
    plain = [i for i, (_, task) in enumerate(items) if not route_of(task[2])]
    own = [i for i, (_, task) in enumerate(items) if route_of(task[2])]
    if not own:
        return run_method2(items, worker, jobs, cache, kind)
    out = [None] * len(items)
    for i, result in zip(plain, run_method2([items[i] for i in plain], worker, jobs, cache, kind)):
        out[i] = result
    if own:
        for i, result in zip(own, run_units(UNIT_KIND, [items[i] for i in own], mesh_unit_extent, jobs, cache)):
            out[i] = result
        print('[surface route] %d meshes on their own route: %s' % (len(own), ', '.join(
            sorted({items[i][1][1]['source'] for i in own}))), flush=True)
    return out


def keep_span(n):
    """The largest guarded span the converter keeps whole at limit N (240 at 256)."""
    return n - MARGIN


def cut_offset(n):
    """Where a cut lies from the span's low grid line at limit N (224 at 256)."""
    return n - 2 * MARGIN


def engine_define(n):
    """The engine compile switch of limit N (None for the default: the engine source's own value)."""
    return None if limit(n) == DEFAULT else '-DAW_SURF_EXTENT=%d' % n


def lightmap_side(n):
    """Lightmap samples per axis of the largest surface at limit N (17 at 256)."""
    return (n >> 4) + 1


# ------------------------------------------------------------------------------------------------ the builder

def add_options(parser):
    """--surface-extent, --surface-route, --surface-density, --repeat-bake (tools/build.py)."""
    parser.add_argument('--surface-extent', type=int, choices=SUPPORTED, default=None,
                        help='EXPERIMENTAL surface extent limit in texels (tools/surface_extent.py, '
                             'ENGINE-SURFACE-EXTENT-67): 256 (the default, Quake\'s) or a tested larger value; the '
                             'engine is compiled with it and the models of config/surface-extent-models.json are cut '
                             'at it (every other model stays at 256); sets AMIWIND_SURFACE_EXTENT')
    parser.add_argument('--surface-route', choices=ROUTE_MODES, default=None,
                        help='EXPERIMENTAL. off (default): method 1 for every model, the listed ones too, as before; '
                             'own: the models of config/surface-extent-models.json take their own route (their row\'s '
                             'density and repeat bake, the build\'s limit) and the CHIM rooms stage lists the models '
                             'whose triangles repeat their texture more than 16 times; sets AMIWIND_SURFACE_ROUTE')
    parser.add_argument('--surface-density', choices=DENSITY_MODES, default=None,
                        help='A/B, with --surface-route own: the texel density of every routed model (off or fit), '
                             'whatever its row says; sets AMIWIND_SURFACE_DENSITY')
    parser.add_argument('--repeat-bake', choices=BAKE_MODES, default=None,
                        help='A/B, with --surface-route own: the repeat bake of every routed model (off or on), '
                             'whatever its row says; sets AMIWIND_REPEAT_BAKE')


def apply_args(args):
    """Set the environment from the options; only a given option sets anything, so a default build's stage
    environment is unchanged. Returns the build's record of the settings."""
    given = {ENV_LIMIT: getattr(args, 'surface_extent', None), ENV_ROUTE: getattr(args, 'surface_route', None),
             ENV_DENSITY: getattr(args, 'surface_density', None), ENV_BAKE: getattr(args, 'repeat_bake', None)}
    for env, value in given.items():
        if value is None or (env == ENV_LIMIT and int(value) == DEFAULT) or (env == ENV_ROUTE and value == ROUTE_DEFAULT):
            os.environ.pop(env, None)
        else:
            os.environ[env] = str(value)
    values = settings()
    values['selected_by'] = 'options' if any(os.environ.get(e) for e in given) else 'shipped default'
    return values


def stage_arguments(values=None):
    """The options a converting stage gets for the settings: none at the default, so its command and key stay."""
    s = values or settings()
    return [*(['--surface-extent', str(s['limit'])] if s['limit'] != DEFAULT else []),
            *(['--surface-route', s['route']] if s['route'] != ROUTE_DEFAULT else []),
            *(['--surface-density', s['density']] if s['density'] else []),
            *(['--repeat-bake', s['repeat_bake']] if s['repeat_bake'] else [])]


def stage_options(parser):
    """The same four options on a converting stage's own command line (tools/chim_interiors.py)."""
    add_options(parser)


# ------------------------------------------------------------------------------------------------ the cut

def span(values):
    """(guarded span, low grid line) of one texture axis's texel values, as split_surface measures them."""
    lo = math.floor((float(values.min()) - GUARD) / 16) * 16
    hi = math.ceil((float(values.max()) + GUARD) / 16) * 16
    return hi - lo, lo


def split_at(poly, ax, n):
    """mesh_geometry.split_surface with the limit N a parameter: a guarded span over N - 16 is cut N - 32 texels from
    its low grid line, recursively, s before t. At 256 it gives exactly split_surface's pieces (tests)."""
    import numpy as np
    uv = poly @ ax[:, :3].T + ax[:, 3]
    for a in range(2):
        width, lo = span(uv[:, a])
        if width <= keep_span(n):
            continue
        cut = lo + cut_offset(n)
        dist = uv[:, a] - cut
        front, back = [], []
        for i, p in enumerate(poly):
            j = (i + 1) % len(poly)
            d, e = dist[i], dist[j]
            if d <= 1e-6:
                back.append(p)
            if d >= -1e-6:
                front.append(p)
            if (d > 1e-6 and e < -1e-6) or (d < -1e-6 and e > 1e-6):
                q = p + (poly[j] - p) * d / (d - e)
                front.append(q)
                back.append(q)
        assert len(back) >= 3 and len(front) >= 3
        return split_at(np.array(back), ax, n) + split_at(np.array(front), ax, n)
    return [poly]


# ------------------------------------------------------------------------------------------------ the plan

def plan(poly, ax, texsize, n, density_mode='off', bake_mode='off'):
    """((factor s, factor t), texel axes) of one surface: ax its texel mapping (2 x 4: s and t rows, texsize texels per
    texture repeat). (1, 1) and AX itself when nothing changes: the surface fits N, or no switch applies. Along an axis
    whose span passes N - 16: AVERAGED (the repeat bake, over REPEAT_BAKE_OVER repeats), else 2 or 4 (the density,
    the least that fits, quarter when none fits and the cut takes the rest), else 1 (the cut alone)."""
    import numpy as np
    uv = poly @ ax[:, :3].T + ax[:, 3]
    widths = [span(uv[:, a])[0] for a in range(2)]
    if max(widths) <= keep_span(n) or (density_mode == 'off' and bake_mode == 'off'):
        return (1, 1), ax
    factors, out = [1, 1], np.array(ax, dtype=float)
    for a in range(2):
        if widths[a] <= keep_span(n):
            continue
        extent = float(uv[:, a].max() - uv[:, a].min())
        if bake_mode == 'on' and extent / texsize > REPEAT_BAKE_OVER:
            grad = float(np.linalg.norm(ax[a, :3]))
            length = extent / grad if grad > 0 else 0.0
            target = min(max(float(MIN_TEXTURE), length * BAKE_TEXELS_PER_UNIT), float(keep_span(n) - 2 * MARGIN))
            out[a] = ax[a] * (target / extent)
            factors[a] = AVERAGED
            continue
        if density_mode == 'fit':
            allowed = [d for d in (2, 4) if texsize // d >= MIN_TEXTURE]
            for d in allowed:
                factors[a] = d
                if span(uv[:, a] / d)[0] <= keep_span(n):
                    break
            if factors[a] > 1:
                out[a] = ax[a] / factors[a]
    return tuple(factors), out


def texel_size(texsize, factors):
    """(width, height) of a derived texture: texsize / factor per axis, MIN_TEXTURE where averaged."""
    return tuple(MIN_TEXTURE if f == AVERAGED else texsize // f for f in factors)


def filter_rgb(rgb, factors):
    """RGB (rows t, columns s; floats) box-filtered per axis: FACTORS[0] along s (columns), [1] along t (rows)."""
    import numpy as np
    out = np.asarray(rgb, dtype=float)
    for axis, f in ((1, factors[0]), (0, factors[1])):
        if f == 1:
            continue
        if f == AVERAGED:
            mean = out.mean(axis=axis, keepdims=True)
            out = np.repeat(mean, MIN_TEXTURE, axis=axis)
            continue
        size = out.shape[axis]
        if size % f:
            raise ValueError('Texture side %d is not a multiple of %d' % (size, f))
        shape = list(out.shape)
        shape[axis:axis + 1] = [size // f, f]
        out = out.reshape(shape).mean(axis=axis + 1)
    return out


# ------------------------------------------------------------------------------------------------ the unit kinds

def plannable_materials(model, archive_path, texture_records):
    """{material index: True} where a derived texture may stand in: a texture of its own (not the grey of an
    untextured material), not scrolling or lava (their own drawing paths), not see-through (an average of a cut-out
    is no cut-out: chim.fence)."""
    from chim import fence
    from lava import is_lava_texture
    out = {}
    for i, mat in enumerate(model.get('materials') or []):
        ti = mat.get('texture_index')
        ok = (ti is not None and 0 <= ti < len(texture_records) and not mat.get('uv_scroll')
              and not is_lava_texture(mat.get('texture_source')))
        if ok and archive_path:
            ok = not fence.is_fence(str(archive_path), texture_records[ti])
        out[i] = bool(ok)
    return out


def mesh_unit_extent(task):
    """The CHIM mesh unit of a model on its own route (unit kind 'mesh-extent', profile['surface_route']): the
    default worker (chim.build.mesh_unit, prepare_mesh_bsp._prepare_model) with the cut at the route's limit and the
    plan (density, repeat bake) before it, in both of the converter's polygon lists (the converter's own and the
    planar merge's; the merge is kept when it has fewer faces after the cut, as planar_merge.polygons does). A planned
    surface's material becomes a derived one, numbered after the model's materials and the flattened-panel slot
    (len(materials) + 1 + k), and lod['texel_materials'] lists them: [base material, factor s, factor t] for k = 0, 1,
    ... With nothing to plan and the limit at 256 the result is the default worker's, byte for byte (tests)."""
    import numpy as np
    import planar_merge
    import prepare_mesh_bsp
    from chim.build import mesh_unit
    _mi, model, profile, archive_path, texture_records = task[:5]
    s = route_of(profile)
    n, density_mode, bake_mode = limit(s['limit']), s['density'], s['repeat_bake']
    task = (task[0], model, {k: v for k, v in profile.items() if k != 'surface_route'}, *task[3:])
    texsize = profile.get('texture_size', 64)
    nmat = len(model.get('materials') or [])
    whole = bool(profile.get('flatten') or profile.get('visual_panel') or profile.get('visual_primitive'))
    allowed = {}
    owner, made = {}, {}
    real_polygons, real_split, real_merge = (prepare_mesh_bsp.surface_polygons, prepare_mesh_bsp.split_surface,
                                             planar_merge.polygons)

    def may_plan(material):
        if whole or density_mode == 'off' and bake_mode == 'off':
            return False
        if not allowed:
            allowed.update(plannable_materials(model, archive_path, texture_records))
        return allowed.get(material, False)

    def surface_polygons(*args, **kwargs):
        out = real_polygons(*args, **kwargs)
        for item in out:
            owner[id(item[0])] = (item[0], item[1], None)
        return out

    def split_surface(poly, ax):
        rec = owner.get(id(poly))
        if rec is None or rec[0] is not poly:
            return split_at(np.asarray(poly, float), ax, n)
        _, material, normal = rec
        factors, ax2 = plan(np.asarray(poly, float), ax, texsize, n, density_mode, bake_mode) if may_plan(material) \
            else ((1, 1), ax)
        out = split_at(np.asarray(poly, float), ax2, n)
        if normal is not None:
            out = [planar_merge._lead_with_corner(np.asarray(p, float), normal) for p in out]
        if factors != (1, 1):
            for p in out:
                made[id(p)] = (p, factors, ax2)
        return out

    def polygons(v, f, size):
        base = surface_polygons(v, f)
        tris = planar_merge._triangles(np.asarray(v, float), np.asarray(f, int))
        regions, idx, pos = planar_merge._regions(tris, size)
        merged = []
        for members in regions:
            seed = tris[members[0]]
            for poly in planar_merge._convex_split(members, idx, pos, seed['n']):
                owner[id(poly)] = (poly, seed['m'], seed['n'])
                merged.append((poly, seed['m'], seed['axes'], seed['off'], seed['n']))

        def faces(items):
            return sum(len(split_surface(p, np.column_stack((ax.T * size, off * size)))) for p, _m, ax, off, _n in items)
        return (merged, 'merge') if faces(merged) < faces(base) else (base, 'converter')

    prepare_mesh_bsp.surface_polygons, prepare_mesh_bsp.split_surface = surface_polygons, split_surface
    planar_merge.polygons = polygons
    try:
        v, f, polys, pieces, lod = mesh_unit(task)
    finally:
        prepare_mesh_bsp.surface_polygons, prepare_mesh_bsp.split_surface = real_polygons, real_split
        planar_merge.polygons = real_merge
    if not made:
        return v, f, polys, pieces, lod
    texel, index, out = [], {}, []
    counts = {'density': 0, 'averaged': 0}
    for patch, material, ax, off, normal in polys:
        rec = made.get(id(patch))
        if rec is None or rec[0] is not patch:
            out.append((patch, material, ax, off, normal))
            continue
        _, factors, ax2 = rec
        key = (int(material), *factors)
        if key not in index:
            index[key] = nmat + 1 + len(texel)
            texel.append([int(material), int(factors[0]), int(factors[1])])
        counts['averaged' if AVERAGED in factors else 'density'] += 1
        out.append((patch, index[key], ax2[:, :3].T / texsize, ax2[:, 3] / texsize, normal))
    lod = dict(lod, texel_materials=texel, surface_texels=dict(counts, faces=len(out), **s))
    return v, f, out, pieces, lod


def texture_unit_texel(task):
    """A derived texture (unit kind 'texture-texel'): the material's texture as chim.models.texture_unit makes it
    (prepare_mesh_bsp.material_image: tinted by the diffuse colour, resized to the texture size), box-filtered per axis
    by its record's texel_filter (filter_rgb), then quantized to the palette without dithering."""
    import numpy as np
    from PIL import Image
    from chim.models import engine_texture_name
    from mwad.scene import read_asset
    from prepare_quake import miptex
    pal = Image.new('P', (1, 1))
    pal.putpalette(task['palette'])
    mat = task['model']['materials'][task['material']]
    record = task['textures'][mat['texture_index']]
    size = task['size']
    with open(task['archive'], 'rb') as archive:
        raw = read_asset(archive, read_base(record))
    import struct
    _, w, h = struct.unpack_from('>4sHH', raw)
    rgb = np.frombuffer(raw[8:], np.uint8).reshape(h, w, 4)[:, :, :3].astype(float) * np.array(mat['diffuse'])
    full = np.asarray(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((size, size)), dtype=float)
    out = filter_rgb(full, tuple(record['texel_filter']))
    im = Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8)).quantize(palette=pal,
                                                                                 dither=Image.Dither.NONE)
    return {'miptex': miptex(engine_texture_name(task['kind'], task['glow'], 0), im), 'size': list(im.size),
            'kind': task['kind'], 'glow': task['glow']}


def read_base(record):
    """A derived texture record as the archive reader takes it: its base payload's hash in place of its identity."""
    return dict(record, sha256=record['texel_base_sha256']) if record.get('texel_filter') else record


def extend_records(models, prepared, texture_records):
    """(models, texture records) with the derived materials of the prepared meshes (lod['texel_materials']) in place:
    a planned model's materials gain the flattened-panel slot (a copy, never drawn: a planned model has no panel) and
    one derived material per row, numbered as mesh_unit_extent numbered them; each derived texture is one record
    (the base record with texel_filter and its own identity), shared by every material that derives it alike. Inputs
    without derived materials come back as they were."""
    rows = {mi: res[4]['texel_materials'] for mi, res in prepared.items()
            if len(res) > 4 and isinstance(res[4], dict) and res[4].get('texel_materials')}
    if not rows:
        return models, texture_records
    models, records, made = list(models), list(texture_records), {}
    for mi in sorted(rows):
        model = models[mi]
        mats = list(model['materials'])
        extended = mats + [dict(mats[0], texel_slot='flatten')]
        for base, fs, ft in rows[mi]:
            mat = mats[base]
            ti = mat['texture_index']
            key = (ti, fs, ft)
            if key not in made:
                # its own identity ('sha256': texture keys and unit keys tell it from its base), the base payload's
                # hash kept for reading (the archive reader checks a payload against it: read_base)
                rec = dict(records[ti], texel_filter=[fs, ft], source=None, texel_base_sha256=records[ti].get('sha256'))
                rec['sha256'] = hashlib.sha256(('%s|%s|%d|%d' % (records[ti].get('sha256'), KEY_FORM, fs, ft))
                                               .encode()).hexdigest()
                made[key] = len(records)
                records.append(rec)
            extended.append(dict(mat, texture_index=made[key], texel_filter=[fs, ft]))
        models[mi] = dict(model, materials=extended)
    return models, records


def _with_limit(worker, task):
    """Run a default variant or tile worker with the brush check (surface_grid.check_lumps) at the build's limit."""
    import surface_grid
    before = surface_grid.MAX_EXTENT
    surface_grid.MAX_EXTENT = limit(task.get('surface_extent'))
    try:
        return worker(task)
    finally:
        surface_grid.MAX_EXTENT = before


def variant_unit_extent(task):
    from chim.models import variant_unit
    return _with_limit(variant_unit, task)


def variant_unit_placed_extent(task):
    from chim.placed import variant_unit_placed
    return _with_limit(variant_unit_placed, task)


def tile_unit_extent(task):
    from chim.cut import tile_unit
    return _with_limit(tile_unit, task)


def tile_unit_placed_extent(task):
    from chim.placed import tile_unit_placed
    return _with_limit(tile_unit_placed, task)


def budget_tile_unit_extent(task):
    from chim.budget_tiles import budget_tile_unit
    return _with_limit(budget_tile_unit, task)


def budget_tile_unit_placed_extent(task):
    from chim.budget_tiles import budget_tile_unit_placed
    return _with_limit(budget_tile_unit_placed, task)


def extent_kinds():
    """The default kind -> (its twin at a limit over 256, the twin's worker). A function, not a module table: a
    module-level table naming the workers would put their whole reach (the CHIM converters) into the key of every
    stage that imports this module for its limit alone (tools/build_aga.py; tests/test_build_option_keys.py)."""
    return {
        'variant': ('variant-extent', variant_unit_extent),
        'variant-placed': ('variant-placed-extent', variant_unit_placed_extent),
        'tiles': ('tiles-extent', tile_unit_extent),
        'tiles-placed': ('tiles-placed-extent', tile_unit_placed_extent),
        'tiles-budget': ('tiles-budget-extent', budget_tile_unit_extent),
        'tiles-budget-placed': ('tiles-budget-placed-extent', budget_tile_unit_placed_extent),
    }


def variant_limit(profile):
    """The limit a routed model's variants and tiles are checked at: its route's when over 256, else None (the
    default kinds, keys unchanged: a route at 256 makes no face over 256)."""
    spec = route_of(profile)
    return spec['limit'] if spec and spec['limit'] != DEFAULT else None


def twin(kind, worker, n):
    """(kind, worker) a variant or tile task runs on: the twin when its model's route limit N is over 256 (the
    task's 'surface_extent'), else the kind itself."""
    if not n or n == DEFAULT:
        return kind, worker
    kinds = extent_kinds()
    if kind not in kinds:
        raise ValueError('A surface extent of %s is not supported with unit kind %s (supported: %s)'
                         % (n, kind, ', '.join(sorted(kinds))))
    return kinds[kind]


def run_twinned(run_units, kind, items, worker, jobs, cache, runner=None):
    """Run variant or tile ITEMS [(fp, task)] in order: the tasks with a 'surface_extent' over 256 on the twin of
    KIND, the others on KIND, as before. RUNNER(run_units, kind, items, worker, jobs, cache) runs one group
    (chim.budget_tiles.run_fitting for the variants); default run_units itself."""
    def run(k, group, w):
        return runner(run_units, k, group, w, jobs, cache) if runner else run_units(k, group, w, jobs, cache)
    plain = [i for i, (_, t) in enumerate(items) if not t.get('surface_extent')]
    if len(plain) == len(items):
        return run(kind, items, worker)
    out = [None] * len(items)
    if plain:
        for i, res in zip(plain, run(kind, [items[i] for i in plain], worker)):
            out[i] = res
    by_limit = {}
    for i, (_, t) in enumerate(items):
        if t.get('surface_extent'):
            by_limit.setdefault(t['surface_extent'], []).append(i)
    for n, at in sorted(by_limit.items()):
        k, w = twin(kind, worker, n)
        for i, res in zip(at, run(k, [items[i] for i in at], w)):
            out[i] = res
    return out
