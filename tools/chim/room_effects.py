# SPDX-License-Identifier: GPL-3.0-only
"""The rooms' effect activators (EFFECT-ACTIVATORS-DRAWN-72, step 3; docs/chim/INTERIOR_STORE.md "The rooms' effects").

The interior converter leaves every effect activator of a room out of its scenery (mwad.interior.omission_reason,
'liquid or effect activator': waterfalls, mist, steam, bubbles, lava vents). The room stages keep that rule as it is, so
no room batch re-keys; the CHIM rooms stage (tools/chim/interior.py build) alone brings them back, two ways:

  sheets  an activator whose model has a drawn shape (DRAWN: the waterfall sheets, the lava vents, the Mournhold
          waterfalls, the Dwemer steam pipes) is carried back as the rooms' fine dressing is
          (tools/chim/room_dressing.py: exported, joined to its room's input, stored by the same method within each
          room's headroom at its Fast RAM class), so its model becomes a room placement;
  rows    every particle emitter of an effect activator (the mist, the bubbles, the steam, and the smoke or steam of the
          vents and the pipes) becomes an effect row of its room: an aw_efx entity of the room map (written by the image
          step's chim.interior.room_map, so nothing new is opened on room entry: the engine reads the rows with the map,
          engine/aga/src/aw_efx_world.c). A row: its kind (engine aw_efx.h AW_EFX_MIST .. AW_EFX_BUBBLES), its place in
          the room record's frame (local units: the original position less the room's recentring, a quarter), the
          placement's turn about the vertical (cos, sin: the engine turns the design's plume centre and direction by
          it), its scale, and its reference (aw_ref: a script's Disable hides it; the census credits it).

A plume (mist, spray) is one row at the placement's origin: the kind's design holds the plume's centre from the model's
origin (tools/effect_kinds.py bake_plume), which the engine adds turned and scaled. Puffs (steam, smoke) and bubbles are
one row per emitter of the model, at the emitter's own place (tools/particle_emitters.py emitter_points: each of the lava
river's emitters is a row, a vent's smoke stands at its mouth).

The kind of an activator: the effect kinds' own rule (tools/effect_kinds.py kind_of, the same words in the same order:
the activator's id first, then its first emitter's particle texture; tests/test_room_effects.py holds the two equal).

The kept models (PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72, v0.0.72): the statics, lights and activators that the room
converter keeps as models of their own and whose particles nothing else drew (the mist of tombs and caves, the censers,
the steam of the cave pools and the Dwemer machinery) are read from the room's scenery export by their model
(MODEL_VARIANTS, as the sparkles by MODEL_KINDS) and get rows of their own, each carrying its look's variant (a fifth
number; the engine draws that variant's design, tools/effect_kinds.py VARIANTS). The model itself stays scenery. The
Sotha Sil lights' sparks and the lava sparks of Tel Uvirith, Tower Dungeon (OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72, v0.0.72)
are such variants whose design moves as the original's particles, born at the emitter: their rows stand at the emitters
(MOVING).

The settings (config/room-effects.json, read here alone, so only the CHIM rooms stage keys it): sheets "dressing" (the
default since v0.0.72-dev5) or "deferred" (left out, the method up to v0.0.72-dev4); rows "on" (the default) or "off"
(none, as before).

Measured on the three masters (tools/effect_kinds.py measure, 5 December 2026; drawn triangles reached from a root, no
hidden node, no editor marker; the shapes' textures read): the sheets are x/ex_vivec_waterfall_01, _03, _05 (168 to 216
triangles), x/terrain_lava_vent and _ventlg (970, with a smoke emitter at the mouth), i/in_om_waterfall (216) and _small
(96) and f/furn_dwrv_steam_00 (2,562 textured triangles, a steam emitter); every other effect model
has no drawn shape but an untextured 12-triangle box beside its emitter ('Tri Box01', 'Tri Box02', 'Box01', and in
f/act_bm_pipe_parts00 a box of the model's own name: steam_lavariver, steam_bluegreen, i/act_sotha_steam00,
f/active_bubbles00, the chimney smokes, the Solstheim pipes), which is not carried (the boxes have no texture; how the
original draws such a box was not checked: OpenMW's NIF loader leaves out only hidden nodes, collision, editor markers and
shadows, so a box the original showed would be a later step, with its own register entry).
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / 'config' / 'room-effects.json'
SHEET_METHODS = ('dressing', 'deferred')
ROW_METHODS = ('on', 'off')
# mwad.interior.omission_reason's reason for the effect activators (and the lava pools, which the rooms draw as liquid)
EFFECT_RULE = 'liquid or effect activator'
LIQUID = re.compile(r'(^|[_\\/])in_lava')
# the effect models with a drawn shape (the module text: measured): carried back as sheets
DRAWN = re.compile(r'(^|[\\/])(ex_vivec_waterfall_|terrain_lava_vent|in_om_waterfall|furn_dwrv_steam_)')
# the effect kinds (engine aw_efx.h; tools/effect_kinds.py KINDS) and their looks: a plume is one row a placement
KINDS = {'mist': 1, 'spray': 2, 'steam': 3, 'smoke': 4, 'bubbles': 5, 'sparkle': 6}
PLUMES = ('mist', 'spray', 'sparkle')
ID_KINDS = (('bubble', 'bubbles'), ('mist', 'mist'), ('spray', 'spray'), ('steam', 'steam'), ('smoke', 'smoke'))
# the particle activators chosen by their MODEL (tools/effect_kinds.py MODEL_KINDS, the same map): their ids name no
# effect, so the room converter keeps them as scenery (FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72: 'dagoth ur death
# sparkles', Dagoth Ur, Facility Cavern, kept as its 12-triangle box and its particles drawn by nothing); the rooms
# read them from the room's own scenery export (effect_numbers) and give them their effect row
MODEL_KINDS = {'i/active_dag_port10.nif': 'sparkle'}
# PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72 (v0.0.72): the statics, the lights and the activators the room converter keeps as
# models of their own whose particles nothing else drew: their rows carry their look's VARIANT (tools/effect_kinds.py
# VARIANTS and MODEL_VARIANTS, the same map: {model: (kind, variant)}); read from the scenery export as the sparkles are
MODEL_VARIANTS = {
    'f/furn_mist256.nif': ('mist', 1), 'f/furn_mist512.nif': ('mist', 2),
    'l/light_dae_censer.nif': ('spray', 1), 'l/light_om_censure.nif': ('spray', 2),
    'f/furn_moldcave_pool00.nif': ('steam', 1), 'f/furn_pycave_pool00.nif': ('steam', 1),
    'f/furn_lavacave_pool00.nif': ('steam', 1), 'f/furn_mudcave_pool00.nif': ('steam', 1),
    'f/furn_dwrv_fitting40.nif': ('steam', 2), 'i/in_dwrv_corr2_07.nif': ('steam', 3),
    'i/in_dwrv_corr2_05.nif': ('steam', 3), 'i/in_dwrv_corr2_06.nif': ('steam', 3),
    'f/furn_dwrv_tranny00.nif': ('steam', 3), 'f/furn_dwrv_dynamo00.nif': ('steam', 4),
    'f/furn_dwrv_beltdrive00.nif': ('steam', 5),
    'l/light_sotha_sparks.nif': ('spray', 3), 'l/light_sotha_sparks_hi.nif': ('spray', 4),
    'x/ex_lavaspark03.nif': ('sparkle', 1)}
MODEL_KINDS.update({model: kind for model, (kind, _variant) in MODEL_VARIANTS.items()})
# OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): the models whose variant MOVES as the original's particles (a rising
# design of tools/effect_kinds.py VARIANTS, its particles born at the emitter): one row at each emitter, whatever the
# kind's own rule (PLUMES): the Sotha Sil lights' sparks and the lava sparks (a static, in one room: Tel Uvirith, Tower
# Dungeon)
MOVING = frozenset({'l/light_sotha_sparks.nif', 'l/light_sotha_sparks_hi.nif', 'x/ex_lavaspark03.nif'})
# the emitters a row stands for: every particle kind but the flames' own (the room maps' aw_flame rows draw those)
EMITTER_KINDS = ('smoke', 'steam', 'spray', 'lava', 'blight', 'mist', 'bubble', 'other')
# and, for a model that MOVES, its sparks too (the lava sparks' emitters draw tx_lavaspark, a 'spark' emitter: no flame
# row draws them); the other rooms' rows stay as they were
MOVING_EMITTER_KINDS = EMITTER_KINDS + ('spark',)
# LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 (v0.0.72): the models some of whose particle systems their kind's rows leave out,
# {model: {system index (ghostfence_effects.particle_systems' order): (kind, variant)}} (tools/effect_kinds.py
# EMITTER_VARIANTS, the same map): the lava river steam (an activator: its kind steam by its id, its steam rows at its
# three steam emitters) gets one row more at each of its three spark systems' emitters, each a sparkle variant of its
# own, as a MOVING model's rows (system_points)
EMITTER_VARIANTS = {'steam_lavariver.nif': {0: ('sparkle', 3), 1: ('sparkle', 4), 2: ('sparkle', 5)}}
SCALE = 0.25                     # chim.interior SCALE: local units an original unit
ROOM_ROWS_MAX = 128              # engine aw_efx_world.c AW_EFX_ROOM_ROWS: a room's rows past it are left out, named
CLASSNAME = 'aw_efx'             # engine/aga/qc/world.qc: removed at spawn; the engine reads the rows itself
ROW_KEY = '_aw_efx'              # "kind cos sin scale [variant]" (an underscore key: the QuakeC loader passes it by);
                                 # the variant written only when it is not 0, so every other row is as before


def settings(path=SETTINGS):
    """{'sheets', 'rows'} of the settings file (the module text); a missing file is the defaults."""
    doc = json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).is_file() else {}
    out = {'sheets': doc.get('sheets', 'dressing'), 'rows': doc.get('rows', 'on')}
    if out['sheets'] not in SHEET_METHODS or out['rows'] not in ROW_METHODS:
        raise ValueError('config/room-effects.json: sheets must be %s and rows %s, not %r' % (
            ' or '.join(SHEET_METHODS), ' or '.join(ROW_METHODS), out))
    return out


def _norm(model):
    return (model or '').replace('\\', '/').casefold()


def effect_numbers(work):
    """Reference numbers of a room's effect activators, sorted: its conversion record's 'omitted' rows with EFFECT_RULE
    (the room stage's own selection), and the references of its scenery export (source/scenery-index.json) whose model
    is one of MODEL_KINDS (kept as scenery, their particles drawn by their row); none for a room without a record."""
    try:
        conversion = json.loads((Path(work) / 'conversion.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    numbers = {int(row['reference']) for row in conversion.get('omitted') or () if row.get('reason') == EFFECT_RULE}
    return sorted(numbers | set(model_numbers(work)))


def model_numbers(work):
    """Reference numbers of a room's scenery export whose model is one of MODEL_KINDS (the export read only when its
    text names one of the models' file names: most rooms hold none)."""
    try:
        raw = (Path(work) / 'source' / 'scenery-index.json').read_bytes()
    except OSError:
        return []
    low = raw.lower()
    if not any(_norm(m).rsplit('/', 1)[-1].encode('ascii') in low for m in MODEL_KINDS):
        return []
    try:
        index = json.loads(raw.decode('utf-8'))
    except ValueError:
        return []
    return sorted({int(r['number']) for r in index.get('references') or ()
                   if _norm(r.get('model')) in MODEL_KINDS and r.get('number') is not None})


def is_effect(ref):
    """True for an effect activator the rooms bring back: not a lava pool (the rooms' liquid draws those)."""
    return not (LIQUID.search((ref.get('id') or '').casefold()) or LIQUID.search(_norm(ref.get('model'))))


def is_sheet(ref):
    """True for an effect activator whose model has a drawn shape (DRAWN)."""
    return is_effect(ref) and bool(DRAWN.search(_norm(ref.get('model'))))


def kind_of(object_id, textures=(), model=None):
    """The effect kind of an activator: its model (MODEL_KINDS) first, then its id's word, then its emitters' particle
    textures (the first that names a kind), None for none (tools/effect_kinds.py kind_of)."""
    by_model = MODEL_KINDS.get(_norm(model))
    if by_model:
        return by_model
    low = (object_id or '').casefold()
    for word, kind in ID_KINDS:
        if word in low:
            return kind
    from particle_emitters import kind_of as emitter_kind
    for texture in textures:
        kind = emitter_kind('', texture or '', '')
        kind = {'bubble': 'bubbles'}.get(kind, kind)
        if kind in KINDS:
            return kind
    return None


def turn(ref):
    """(cos, sin) of the placement's turn about the vertical: where its model's +X points (prepare_scenery
    reference_rotation, model to world); (1, 0) for a model standing on its side with +X straight up."""
    from prepare_scenery import reference_rotation
    rotation = reference_rotation(ref)
    x, y = float(rotation[0][0]), float(rotation[1][0])
    n = math.hypot(x, y)
    return (x / n, y / n) if n > 1e-6 else (1.0, 0.0)


def variant_of(model):
    """The variant of the look a placement of MODEL is drawn with (MODEL_VARIANTS), 0 the kind's own."""
    return MODEL_VARIANTS.get(_norm(model), (None, 0))[1]


def rows_of(ref, offset, points, kind, variant=0, at_emitters=False):
    """The effect rows of one placement REF (its game position, rotation, scale) of a room moved by OFFSET (its
    recentring, original units), its model's emitters POINTS ([(particle kind, model-frame point)]), its KIND and the
    VARIANT of its look: a plume one row at its origin, puffs and bubbles one per emitter, and so is every kind when
    AT_EMITTERS (a variant that moves, MOVING). [] for no emitter or no kind. A row carries 'variant' only when it is
    not 0."""
    import numpy as np
    from prepare_scenery import reference_rotation
    if kind not in KINDS or not points:
        return []
    scale = float(ref.get('scale', 1.0) or 1.0)
    position = np.array([float(v) for v in ref['position'][:3]])
    rotation = reference_rotation(ref)
    c, s = turn(ref)
    places = ([position] if kind in PLUMES and not at_emitters else
              [rotation @ np.array(p) * scale + position for _, p in points])
    more = {'variant': int(variant)} if variant else {}
    return [dict({'kind': kind, 'origin': [round((float(at[k]) - offset[k]) * SCALE, 3) for k in range(3)],
                  'turn': [round(c, 4), round(s, 4)], 'scale': round(scale, 4), 'reference': int(ref['number'])}, **more)
            for at in places]


def model_points(data_files, models):
    """{model: [(particle kind, model-frame point)]} of MODELS (their record paths), the emitters of every kind but the
    flames' (EMITTER_KINDS; a model of MOVING its sparks too, MOVING_EMITTER_KINDS; particle_emitters.emitter_points:
    the emitter node's place under the scenery root rule), and {model: [the
    particle textures]}; a model the game data does not hold has none."""
    from particle_emitters import _PARTICLE_MARK, _read, _sources, emitter_points
    from prepare_scenery import nif_reader
    _, files = _sources(data_files)
    N = nif_reader()
    points, textures = {}, {}
    for model in sorted(set(models)):
        path = 'meshes/' + _norm(model)
        source = files.get(path)
        raw = _read(source) if source is not None else b''
        kinds = MOVING_EMITTER_KINDS if _norm(model) in MOVING else EMITTER_KINDS
        found = emitter_points(raw, N, kinds, path) if _PARTICLE_MARK in raw else []
        points[model] = [(k, p) for k, p, _ in found]
        textures[model] = [row.get('texture', '') for _, _, row in found]
    return points, textures


def system_points(data_files, models):
    """{model: [(kind, variant, model-frame point)]} of the MODELS of EMITTER_VARIANTS: each listed particle system's
    emitter place (ghostfence_effects.particle_systems: the scenery root rule of emitter_points) with its kind and
    variant, in the order of their systems; a system the model does not hold, or a model the game data does not hold,
    gives none."""
    from ghostfence_effects import particle_systems
    from particle_emitters import _read, _sources
    from prepare_scenery import nif_reader
    _, files = _sources(data_files)
    N = nif_reader()
    out = {}
    for model in sorted(set(models)):
        picks = EMITTER_VARIANTS.get(_norm(model))
        if not picks:
            continue
        source = files.get('meshes/' + _norm(model))
        raw = _read(source) if source is not None else b''
        systems = particle_systems(raw, N) if raw else []
        out[model] = [(kind, variant, tuple(float(v) for v in systems[index]['emitter'][3][:3]))
                      for index, (kind, variant) in sorted(picks.items()) if index < len(systems)]
    return out


def room_rows(data_files, effects):
    """({room: [rows]}, report): the effect rows of every room of EFFECTS ({room: {'offset', 'refs'}}: its effect
    activators as read from the game data and its recentring, chim.room_dressing.room_references), at most ROOM_ROWS_MAX
    a room (the nearest the room's middle kept; the rest named in the report). The report: rows and placements by
    kind, the references with no kind or no emitter, the rooms over the cap. A model of EMITTER_VARIANTS gets, beside
    its kind's rows, one row at each listed system's emitter, of that system's kind and variant (system_points)."""
    from collections import Counter
    models = {r['model'] for room in effects.values() for r in room['refs']}
    points, textures = model_points(data_files, models) if models else ({}, {})
    listed = [m for m in models if _norm(m) in EMITTER_VARIANTS]
    systems = system_points(data_files, listed) if listed else {}
    out, by_kind, placed, none, over = {}, Counter(), Counter(), [], {}
    for room in sorted(effects):
        rows = []
        for ref in sorted(effects[room]['refs'], key=lambda r: r['number']):
            kind = kind_of(ref.get('id'), textures.get(ref['model'], ()), ref['model'])
            got = rows_of(ref, effects[room]['offset'], points.get(ref['model'], ()), kind, variant_of(ref['model']),
                          at_emitters=_norm(ref['model']) in MOVING)
            more = [row for k, v, p in systems.get(ref['model'], ())
                    for row in rows_of(ref, effects[room]['offset'], [('spark', p)], k, v, at_emitters=True)]
            if not got and not more:
                none.append({'room': room, 'reference': ref['number'], 'id': ref.get('id'), 'model': ref['model'],
                             'why': 'no effect kind' if kind not in KINDS else 'no particle emitter in its model'})
                continue
            for k in sorted(({kind} if got else set()) | {r['kind'] for r in more}):
                placed[k] += 1
            rows += got + more
        if len(rows) > ROOM_ROWS_MAX:
            mid = [sum(r['origin'][k] for r in rows) / len(rows) for k in range(3)]
            rows.sort(key=lambda r: sum((r['origin'][k] - mid[k]) ** 2 for k in range(3)))
            over[room] = len(rows) - ROOM_ROWS_MAX
            rows = rows[:ROOM_ROWS_MAX]
        for r in rows:
            by_kind[r['kind']] += 1
        if rows:
            out[room] = rows
    report = {'rows': sum(by_kind.values()), 'rooms': len(out), 'rows_by_kind': dict(sorted(by_kind.items())),
              'placements_by_kind': dict(sorted(placed.items())), 'not_drawn': none, 'rooms_over_cap': over}
    return out, report


def entity_rows(rows):
    """The room map entities of a room's effect ROWS (room_rows), in their order: a row of variant 0 as every row was
    before variants (four numbers), another with its variant as a fifth number (an engine before v0.0.72's variants
    reads the first four and draws the kind's own design)."""
    return [{'classname': CLASSNAME, 'origin': '%.2f %.2f %.2f' % tuple(r['origin']), 'aw_ref': '%d' % r['reference'],
             ROW_KEY: '%d %.4f %.4f %.4f' % (KINDS[r['kind']], r['turn'][0], r['turn'][1], r['scale']) +
             (' %d' % r['variant'] if r.get('variant') else '')}
            for r in rows]
