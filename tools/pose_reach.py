# SPDX-License-Identifier: GPL-2.0-or-later
"""How far a creature's poses reach: the check that refuses a creature model the engine could not draw whole in every
pose of its animation table (DEAD-CREATURES-PRESSED-FLAT-79).

A creature on the people's skeleton plays an appended table (tools/creature_tables.py appended_table): its own groups,
then every group of the people's table that it lacks. The model's grid (256 steps an axis, the model's box) is measured
over its own groups alone. The engine poses a frame the grid does not hold on a grid of its own
(engine/aga/src/aw_posegrid.h), and its first cull holds a body up to REACH times the model's own radius from its origin.
So for every such model, over EVERY frame of both tables and not rounded:
  - a frame of its own groups lies on the model's grid (the engine does not measure those: they are the standing and the
    fighting body);
  - no frame reaches farther than REACH radii;
  - the model and both tables can be read: what cannot be measured is refused, never passed.
Any of them not so stops the stage with the models named. tools/actor_library.py runs it beside the bake, after the
people's table is written: no creature unit is baked again for it.

WHICH MODELS IT MEASURES is never taken from what a file looks like. The library's records are the expected set: each
says how its model was baked, the SHA-256 of its files and its table. Every model of every record is read and comes back
as one of KINDS, by its record and by its own bytes, which must agree:
  people   its table extends the people's (version 3): measured, a row;
  own      a table of its own alone (version 2), the model's grid was made over every frame of it: nothing to measure;
  scaled   the same with scale keys (version 4);
  baked    its record says it has no skeleton, and it has none: its frames are its grid.
A file that is missing, cut off, changed since its record or not of its record's kind is a stop, and so is a model that
no answer came back for. What the engine refuses at loading (aw_skel_load.c: another frame count than its table's,
other bones than the base's) is a stop here, too."""
import hashlib
import struct
from pathlib import Path

import numpy as np

REACH = 1.5             # engine/aga/src/aw_posegrid.h AW_POSE_REACH (tests/test_pose_grid.py holds the two together)
STEPS = 255             # the grid's last step
HALF = 0.5              # half a step past the grid's first or last still rounds onto it
CHUNK = 256             # frames posed at once: about 3 MB a hundred vertices
KINDS = ('people', 'own', 'scaled', 'baked')
_base = {}              # {the SHA-256 of a base table's bytes: (its parents, its worlds)}: the last one read, by what it
#                         holds and never by its path, so a table written again under the same name is read again


def worlds(table, first=0, last=None):
    """The bones' world matrices of the frames FIRST..LAST - 1 (default every frame) as the engine reads the table:
    (frames, bones, 4, 4) row-vector matrices, skeletal_actor.table_world for many frames at once."""
    import skeletal_actor as S
    rot, pos = S.dequantise_table(table['q'][first:last], table['p'][first:last], table['scale'])
    local = np.zeros(rot.shape[:2] + (4, 4))
    local[..., :3, :3] = np.moveaxis(S.quat_to_matrix(np.moveaxis(rot, -1, 0)), (0, 1), (-2, -1))
    local[..., 3, :3] = pos
    local[..., 3, 3] = 1.0
    out = np.empty_like(local)
    for bone, parent in enumerate(table['parents']):
        if parent >= bone:
            raise ValueError('bone %d has its parent %d after it' % (bone, parent))
        out[:, bone] = local[:, bone] if parent < 0 else local[:, bone] @ out[:, parent]
    return out


def boxes(model, world):
    """(lows, highs, farthest) of MODEL (skeletal_actor.read_skeletal) posed with every frame of WORLD (worlds), not
    rounded: the box per frame in the steps of the model's grid (frames, 3), and per frame the distance of its
    farthest point from the model's origin in the model's units."""
    lows, highs, far = [], [], []
    second = np.where(model['weight'] > 0, model['second'], -1)
    two = np.flatnonzero(second >= 0)
    share = model['weight'][two] / 255.0
    for at in range(0, len(world), CHUNK):
        w = world[at:at + CHUNK]
        # point by point: its bone's matrix in every frame (vertices, frames, 4, 4)
        m = np.moveaxis(w[:, model['bone']], 0, 1)
        points = np.einsum('vi,vfij->vfj', model['rest'], m[..., :3, :3]) + m[..., 3, :3]
        if len(two):
            m = np.moveaxis(w[:, second[two]], 0, 1)
            other = np.einsum('vi,vfij->vfj', model['rest2'][two], m[..., :3, :3]) + m[..., 3, :3]
            points[two] += (other - points[two]) * share[:, None, None]
        steps = (points - model['pose_origin']) / model['pose_step']
        lows.append(steps.min(axis=0))
        highs.append(steps.max(axis=0))
        far.append(np.sqrt((((steps * model['scale']) + model['origin']) ** 2).sum(axis=2).max(axis=0)))
    return np.concatenate(lows), np.concatenate(highs), np.concatenate(far)


def radius(model):
    """The model's radius as the engine makes it from the frames' box (model.c: RadiusFromBounds + 0.125)."""
    lo, hi = model['origin'], model['origin'] + STEPS * model['scale']
    return float(np.linalg.norm(np.maximum(np.abs(lo), np.abs(hi)))) + 0.125


def measure(model_raw, own, base):
    """The row of one model: {'frames', 'own_out' (the most steps a frame of its OWN table lies past the model's grid),
    'base_out' (the same of the base table's worlds BASE, in the model's units), 'own_grid' (the base frames that get a
    grid of their own), 'radius', 'reach' (the farthest point of any frame, in radii), 'reach_frame', 'problems'}."""
    import skeletal_actor as S
    model = S.read_skeletal(model_raw)
    row = {'frames': own['frames'] + len(base), 'radius': round(radius(model), 3)}
    lo, hi, far = boxes(model, worlds(own))
    out = max(float((-lo).max()), float((hi - STEPS).max()), 0.0)
    row['own_out'] = round(out, 3)
    low, high, farther = boxes(model, base)
    past = np.maximum(-low, high - STEPS)
    row['own_grid'] = int((past > HALF).any(axis=1).sum())
    row['base_out'] = round(float((np.maximum(past, 0).max(axis=0) * model['scale']).max()), 3)
    far = np.concatenate((far, farther))
    at = int(far.argmax())
    row['reach'], row['reach_frame'] = round(float(far[at]) / radius(model), 4), at
    row['problems'] = []
    if out > HALF:
        row['problems'].append('a frame of its own groups lies %.2f steps past the model\'s grid' % out)
    if not far[at] <= REACH * radius(model):
        row['problems'].append('frame %d reaches %.2f radii from the model\'s origin, %.2f allowed' % (
            at, float(far[at]) / radius(model), REACH))
    if not np.isfinite(far).all():
        row['problems'].append('a pose is not a number')
    return row


def whole_model(raw):
    """1 when the alias model RAW has a skeletal block, 0 when it ends after its frames; ValueError when it is neither:
    not an alias model, cut off, or followed by something else."""
    import skeletal_actor as S
    if len(raw) < S.MDL_HEAD or raw[:4] != b'IDPO':
        raise ValueError('not an alias model')
    _, w, h, nv, nt, nf = struct.unpack_from('<6i', raw, 48)
    if min(w, h, nv, nt, nf) < 1:
        raise ValueError('an alias model of %d vertices, %d triangles, %d frames, a skin of %d x %d' % (nv, nt, nf, w, h))
    end = S.MDL_HEAD + 4 + w * h + nv * 12 + nt * 16 + nf * (4 + 24 + nv * 4)
    if len(raw) == end:
        return 0
    if len(raw) > end and S.is_skeletal(raw) and len(raw) == end + S.BLOCK_HEAD + nv * S.VERT_BYTES and \
            struct.unpack_from('>I', raw, end + 44)[0] == nv:
        return 1
    raise ValueError('%d bytes: neither its frames alone (%d) nor those and a skeleton (%d)' % (
        len(raw), end, end + S.BLOCK_HEAD + nv * S.VERT_BYTES))


def open_table(data):
    """(kind, the table as skeletal_actor.read_table gives it, its base's path or None) of an animation table of any
    version the engine plays (aw_skel.h); ValueError, or the reader's own error, for anything else."""
    import creature_tables as T
    import skeletal_actor as S
    if len(data) < 24 or data[:4] != S.TABLE_MAGIC:
        raise ValueError('not an animation table')
    version = struct.unpack_from('>H', data, 4)[0]
    if version == S.TABLE_VERSION:
        return 'own', S.read_table(data), None
    if version == T.SCALED_VERSION:
        return 'scaled', S.read_table(T.from_scaled(data)[0]), None
    if version == T.APPENDED_VERSION:
        plain, base = T.from_appended(data)
        return 'people', S.read_table(plain), base
    raise ValueError('an animation table of version %d, which no reader here knows' % version)


def base_of(data):
    """(parents, worlds) of the base table DATA (_base)."""
    import skeletal_actor as S
    key = hashlib.sha256(data).hexdigest()
    if key not in _base:
        table = S.read_table(data)
        found = (table['parents'], worlds(table))
        _base.clear()
        _base[key] = found
    return _base[key]


def recorded(path, sha256):
    """the bytes of PATH, which must be the ones its record names"""
    data = Path(path).read_bytes()
    if not sha256:
        raise ValueError('the record has no SHA-256 of %s' % Path(path).name)
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError('%s is not the file its record names (SHA-256)' % Path(path).name)
    return data


def check(task):
    """(model path, its kind, row or None, error): TASK (the id1 folder, the model's path in it, what its record says:
    expected()). Whatever cannot be read or is not what the record says is the error; the kind is then None."""
    import skeletal_actor as S
    id1, name, want = task
    try:
        raw = recorded(Path(id1) / name, want['sha256'])
        if whole_model(raw) != (want['method'] == 'skeletal'):
            raise ValueError('its record says %s and it has %s skeleton' % (want['method'], 'no' if want['method'] ==
                                                                           'skeletal' else 'a'))
        if want['method'] != 'skeletal':
            return name, 'baked', None, None
        model = S.read_skeletal(raw)
        if not want['table'] or S.table_file(model['table']) != want['table']:
            raise ValueError('it plays %s and its record says %s' % (model['table'], want['table']))
        kind, own, base = open_table(recorded(Path(id1) / want['table'], want['table_sha256']))
        frames = own['frames']
        if kind == 'people':
            parents, world = base_of((Path(id1) / base).read_bytes())
            if parents != own['parents']:
                raise ValueError('its table\'s bones are not those of %s' % base)
            frames += len(world)
        if model['table_frames'] != frames:
            raise ValueError('it was made for %d frames and its table has %d' % (model['table_frames'], frames))
        return name, kind, measure(raw, own, world) if kind == 'people' else None, None
    except Exception as error:      # unread is unverified: a stop, with the reason
        return name, None, None, '%s: %s' % (type(error).__name__, error)


def expected(models):
    """({model path: {'method', 'sha256', 'table', 'table_sha256'}}, [stops]) of the library's records MODELS: every model
    a record names, its moving one (kf) as well. A record without a model or a method, one that speaks of a moving model (its
    role, or any mover_ field, whatever it holds) and does not name it, and two records that say different things of one
    model, are stops."""
    want, stops = {}, []
    for key, record in sorted(models.items()):
        if not record.get('model') or not record.get('method'):
            stops.append('%s: its record names no %s' % (key, 'method' if record.get('model') else 'model'))
            continue
        if not record.get('mover') and ('mover' in record.get('roles', ()) or
                                        any(k.startswith('mover_') for k in record)):
            stops.append('%s: its record speaks of a moving model and does not name it' % key)
        for role, sha256 in (('model', 'sha256'), ('mover', 'mover_sha256')):
            if record.get(role):
                facts = {'method': record['method'], 'sha256': record.get(sha256), 'table': record.get('table'),
                         'table_sha256': record.get('table_sha256')}
                if want.setdefault(record[role], facts) != facts:
                    stops.append('%s: two records say different things of it' % record[role])
    return want, stops


def check_library(id1, models, jobs=1, log=print):
    """{'rows': {model path: row}, 'kinds': {kind: models}, 'expected': models, 'stops': [lines]} of the library's creature
    MODELS ({key: the bake's record}) as written under ID1, the tables beside them."""
    from build_jobs import resolve_jobs
    from build_parallel import ordered_map
    id1 = Path(id1)
    want, stops = expected(models)
    kinds = dict.fromkeys(KINDS, 0)
    out = {'rows': {}, 'kinds': kinds, 'expected': len(want), 'stops': stops, 'reach_allowed': REACH}
    tasks = [(str(id1), name, facts) for name, facts in sorted(want.items())]
    answered = set()
    if tasks:
        for name, kind, row, error in ordered_map(check, tasks, min(resolve_jobs(jobs), len(tasks)),
                                                  cost=lambda task: (id1 / task[1]).stat().st_size
                                                  if (id1 / task[1]).is_file() else 0):
            answered.add(name)
            if error:
                stops.append('%s: not read (%s)' % (name, error))
                continue
            kinds[kind] += 1
            if kind == 'people':
                out['rows'][name] = row
                stops += ['%s: %s' % (name, p) for p in row['problems']]
    stops += ['%s: no answer came back for it' % name for name in sorted(set(want) - answered)]
    rows = out['rows']
    far = max(rows, key=lambda n: rows[n]['reach']) if rows else None
    log('Actor library: the poses of the %d creature models: %d on the people\'s table, %d of them with frames that take a '
        'grid of their own%s; nothing to measure in %d on a table of their own, %d on one with scale keys and %d baked '
        'without a skeleton; %d refused' % (
            len(want), kinds['people'], sum(1 for r in rows.values() if r['own_grid']),
            ', the farthest %s at %.2f radii (%.2f allowed)' % (far, rows[far]['reach'], REACH) if far else '',
            kinds['own'], kinds['scaled'], kinds['baked'], len(stops)), flush=True)
    return out


def require(id1, models, jobs=1, log=print):
    """check_library's rows; any stop is an error that names the models."""
    out = check_library(id1, models, jobs, log)
    if out['stops']:
        raise ValueError('Creature models the engine could not draw whole in every pose, or that could not be checked: ' +
                         '; '.join(out['stops']))
    return out['rows']
