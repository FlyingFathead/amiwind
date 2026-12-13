#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The NPC face gallery: stills of many characters, their camera records, and the marks drawn on them
(NPC-FACE-GALLERY-RANKED-73).

The NPC gallery's still camera (`dbg npcgallery view body|face|left|right`, docs/CHARACTER_MODEL_GALLERY.md "Views for
stills") frames one model at a time and prints one record line that holds everything needed to turn a pixel of the
still back into a ray in the world. This tool takes those stills for many characters in test sessions, gathers them
with their records into one index for the Toolkit's Faces page (amiwind-toolkit/faces.html, served by
tools/toolkit_serve.py --faces SET), and turns a mark drawn on a still back into rays and the drawn model's triangles.

  scripts    session scripts (docs/FS-UAE-DEVELOPMENT.md "Batches") that take the four stills of each chosen character
             of an image's gallery/actors.txt, --chunk characters a script, and the plan (faces-plan.json) beside them
  collect    finished sessions' stills paired with their record lines: the faces index (faces.json, format
             amiwind-faces-1, config/schemas/amiwind-faces-1.json) in the set folder the Faces page serves
  unproject  a pixel of a still (or every mark of the set's rankings.json) as a ray in the world and, with --id1, the
             triangles of the drawn model it meets, nearest first

Usage:
  face_gallery.py scripts (--actors FILE | --image DIR) --out DIR [--ids ID,ID,...] [--race RACE] [--sex female|male]
                  [--kind npc|creature|all] [--limit N] [--chunk N] [--master ESM ...] [--fov-body 40] [--fov-head 20]
                  [--settle S] [--aw-commands]
  face_gallery.py collect --plan DIR/faces-plan.json --out SET SESSION [SESSION ...] [--screen X,Y,W,H] [--copy]
  face_gallery.py unproject --index SET/faces.json --id ID --view VIEW --at X,Y [--at X,Y ...] [--id1 DIR] [--json]
  face_gallery.py unproject --index SET/faces.json --rankings SET/rankings.json [--id1 DIR] [--json]
  face_gallery.py unproject --record "Gallery view face: ..." --still-size W,H --at X,Y [--screen X,Y,W,H] [--id1 DIR]

Python standard library only; a skeletal model's triangles are posed with tools/skeletal_actor.py (numpy), loaded
only when unproject is given --id1.
"""
import argparse
import json
import math
import os
import re
import shutil
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORMAT = 'amiwind-faces-1'
PLAN_FORMAT = 'amiwind-faces-plan-1'
RANKINGS_FORMAT = 'amiwind-faces-rankings-1'
INDEX_NAME = 'faces.json'
RANKINGS_NAME = 'rankings.json'
LOG_NAME = 'rankings-log.jsonl'
PLAN_NAME = 'faces-plan.json'
VIEWS = ('body', 'face', 'left', 'right')
DEFAULT_FOV = {'body': 40, 'face': 20, 'left': 20, 'right': 20}     # aw_gallery.c, without a fov after the view
RANKS = ('good', 'off', 'broken')
# the fault kinds of a mark, with the colour the page draws them in (the page reads this list from the server)
KINDS = (('hole', 'Hole or open seam', '#ff4d4d'),
         ('texture', 'Wrong or missing texture', '#ffb000'),
         ('sunk', 'Face sunk or flattened', '#b07cff'),
         ('thin', 'Thin or stick limb', '#3fd0ff'),
         ('spike', 'Spike or stray face', '#ff5fd2'),
         ('part', 'Wrong part or placement', '#7dff6a'),
         ('other', 'Other', '#f2f2f2'))
KIND_KEYS = tuple(k for k, _, _ in KINDS)
TOOLS = ('pen', 'line')
LIMITS = {'note': 2000, 'mark_note': 500, 'marks': 200, 'points': 4000}
MARK_ID = re.compile(r'^[A-Za-z0-9_-]{1,40}$')
# a session's still is a grab of the emulator's 1024x768 screen; the game's picture is this rectangle of it (the
# session tool's --rec-crop help: the FS-UAE window at 800x600 shows it at 155,98,712,446). Not measured here: a still
# of another size is taken whole, and --screen gives the rectangle when it is known to be elsewhere.
SCREEN_GRAB = (1024, 768)
GAME_RECT = (155, 98, 712, 446)
CATALOGUE_PATHS = ('boot/id1/gallery/actors.txt', 'id1/gallery/actors.txt', 'gallery/actors.txt', 'actors.txt')
# the engine's batch name (aw_exec_rules.c id_ok): 1 to 31 of A-Z a-z 0-9 _ - .
BATCH_NAME = re.compile(r'^[A-Za-z0-9_.-]{1,31}$')

RECORD = re.compile(r'Gallery view (body|face|left|right): (.+?) #(-?\d+) (model=\S.*?)\s*$')
NOT_SHOWN = re.compile(r'Gallery view (body|face|left|right): (.+?) #(-?\d+) not shown: (.*?)\s*$')
LISTS = {'aim': 3, 'cam': 3, 'angles': 3, 'fov': 2, 'vrect': 4, 'vid': 2, 'center': 2, 'scale': 2, 'origin': 3,
         'actor_angles': 3, 'axis_scale': 3, 'mdl_scale': 3, 'mdl_origin': 3, 'box': 6, 'light': 2}
WHOLE_LISTS = ('vrect', 'vid', 'light')
INTS = ('lod', 'frame', 'bone', 'points')
FLOATS = ('dist', 'hfov', 'vfov', 'aspect', 'uv')
NEEDED = ('cam', 'angles', 'center', 'scale', 'vid')
MODEL_FIELDS = ('model', 'frame', 'origin', 'actor_angles', 'axis_scale', 'mdl_scale', 'mdl_origin')


class Refused(ValueError):
    """A request, a file or an option that cannot be used; the text says why."""


class NotListed(Exception):
    """The model's triangles cannot be listed; the text says why."""


def utc_now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def write_json(path, doc):
    """PATH written whole or not at all (a file beside it, then put in its place)."""
    path = Path(path)
    tmp = path.with_name('%s.tmp%d' % (path.name, os.getpid()))
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    os.replace(tmp, path)


# ---------------------------------------------------------------- the record line and the projection

def parse_record(line):
    """One record line of a gallery view (docs/CHARACTER_MODEL_GALLERY.md "The record line") as a dict of its fields,
    numbers as numbers; None when LINE holds none. Raises ValueError for a record line that is cut or broken."""
    m = RECORD.search(line or '')
    if not m:
        return None
    rec = {'view': m.group(1), 'id': m.group(2), 'number': int(m.group(3))}
    for word in m.group(4).split():
        key, sep, value = word.partition('=')
        if not sep or not key:
            raise ValueError('a record word without its value: %r' % word)
        if key in LISTS:
            vals = [float(v) for v in value.split(',')]
            if len(vals) != LISTS[key] or not all(math.isfinite(v) for v in vals):
                raise ValueError('record field %s: %r' % (key, value))
            rec[key] = [int(round(v)) for v in vals] if key in WHOLE_LISTS else vals
        elif key in INTS:
            rec[key] = int(value)
        elif key in FLOATS:
            rec[key] = float(value)
            if not math.isfinite(rec[key]):
                raise ValueError('record field %s: %r' % (key, value))
        else:
            rec[key] = value
    missing = [k for k in NEEDED if k not in rec]
    if missing:
        raise ValueError('the record has no %s' % ', '.join(missing))
    if rec['scale'][0] == 0 or rec['scale'][1] == 0 or rec['vid'][0] <= 0 or rec['vid'][1] <= 0:
        raise ValueError('the record has a zero scale or screen')
    return rec


def parse_not_shown(line):
    """(view, id, number, reason) of a "Gallery view V: ID #N not shown: REASON." line, or None."""
    m = NOT_SHOWN.search(line or '')
    return (m.group(1), m.group(2), int(m.group(3)), m.group(4).rstrip('.')) if m else None


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vectors(angles):
    """Quake's AngleVectors (mathlib.c): forward, right and up of (pitch, yaw, roll) in degrees."""
    p, y, r = (math.radians(a) for a in angles)
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    return ((cp * cy, cp * sy, -sp),
            (-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp),
            (cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp))


def _scales(rec, alias):
    """The projection's scale: the record's, times uv for the model renderer (1 in a normal view)."""
    k = rec.get('uv', 1.0) if alias else 1.0
    return rec['scale'][0] * k, rec['scale'][1] * k


def project(rec, point, alias=True):
    """A world point to the screen pixel (u, v) of the record's view, counted from the screen's top left, as fractions
    (the renderer draws a model's vertex on the whole pixel below); None behind the camera."""
    forward, right, up = vectors(rec['angles'])
    d = _sub(point, rec['cam'])
    z = _dot(d, forward)
    if z <= 0:
        return None
    xs, ys = _scales(rec, alias)
    return (rec['center'][0] + xs * _dot(d, right) / z, rec['center'][1] - ys * _dot(d, up) / z)


def pixel_ray(rec, u, v, alias=True):
    """The ray of the screen point (u, v) (a pixel's middle is its whole number + 0.5): the camera and the unit
    direction along forward + ((u - cx) / sx) right - ((v - cy) / sy) up."""
    forward, right, up = vectors(rec['angles'])
    xc, yc = rec['center']
    xs, ys = _scales(rec, alias)
    a, b = (u - xc) / xs, -(v - yc) / ys
    d = tuple(forward[i] + a * right[i] + b * up[i] for i in range(3))
    n = math.sqrt(_dot(d, d))
    return tuple(rec['cam']), tuple(c / n for c in d)


def screen_rect(size, override=None):
    """The rectangle (x, y, w, h) of a still that holds the game's screen, and where it comes from."""
    if override:
        return tuple(override), 'given'
    if size and tuple(size) == SCREEN_GRAB:
        return GAME_RECT, 'the game picture of a 1024x768 session grab (155,98,712,446; not measured on this still)'
    if size:
        return (0, 0, size[0], size[1]), 'the whole still'
    return None, 'the still has no known size'


def still_to_screen(rec, rect, x, y):
    """A point of the still (its pixels' own coordinates, the middle of pixel i at i + 0.5) on the game's screen."""
    rx, ry, rw, rh = rect
    return ((x - rx) * rec['vid'][0] / rw, (y - ry) * rec['vid'][1] / rh)


def screen_to_still(rec, rect, u, v):
    rx, ry, rw, rh = rect
    return (rx + u * rw / rec['vid'][0], ry + v * rh / rec['vid'][1])


# ---------------------------------------------------------------- the drawn model

def id1_reader(id1):
    """A reader of the image's id1 files as the engine finds them: the file itself, else the stored file its name is an
    alias of (id1/file-aliases.txt, tools/payload_share.py)."""
    import payload_share
    id1 = Path(id1)
    table = id1 / payload_share.ALIAS_FILE
    aliases = payload_share.read_alias_table(table.read_bytes()) if table.is_file() else {}

    def read(rel):
        if '..' in Path(rel).parts:
            raise NotListed('the path %s leaves the id1 folder' % rel)
        p = id1 / rel
        if p.is_file():
            return p.read_bytes()
        stored = aliases.get(rel.casefold())
        if stored and (id1 / stored).is_file():
            return (id1 / stored).read_bytes()
        raise NotListed('no file %s under %s (nor an alias of one)' % (rel, id1))
    return read


def decoded_model(raw, read):
    """The model as the engine decodes it for its triangles and frames (tools/payload_share.py, model.c): a shared
    shape put back in place, and a shared or tiled skin given back as that many zero pixels (the skin's own pixels
    are not needed here, only where the blocks after it start)."""
    import payload_share
    try:
        if payload_share.is_shape_shared(raw):
            raw = payload_share.expand_shared_shape(raw, read)
    except ValueError as e:
        raise NotListed('the shared shape cannot be read: %s' % e)
    shape = payload_share.shape_of(raw)
    if shape and raw[84:88] != struct.pack('<i', 0):
        w, h = struct.unpack_from('<2i', raw, 52)
        raw = raw[:84] + struct.pack('<i', 0) + bytes(w * h) + raw[shape[0]:]
    return raw


def _model_parts(data):
    """The Quake model's header fields, its triangles and the offsets of its frames; where the standard part ends."""
    if len(data) < 84 or data[:4] != b'IDPO' or struct.unpack_from('<i', data, 4)[0] != 6:
        raise NotListed('not a Quake model file (IDPO version 6)')
    scale = struct.unpack_from('<3f', data, 8)
    origin = struct.unpack_from('<3f', data, 20)
    skins, w, h, nv, nt, nf = struct.unpack_from('<6i', data, 48)
    at = 84
    for _ in range(skins):
        group = struct.unpack_from('<i', data, at)[0]
        at += 4
        if group == 0:
            at += w * h
        elif group == 1:
            count = struct.unpack_from('<i', data, at)[0]
            at += 4 + 4 * count + count * w * h
        else:
            raise NotListed('a skin of a kind this reader does not know (%r)' % data[at - 4:at])
    at += nv * 12
    tris = [struct.unpack_from('<4i', data, at + 16 * i)[1:] for i in range(nt)]
    at += nt * 16
    frames = []
    for _ in range(nf):
        kind = struct.unpack_from('<i', data, at)[0]
        at += 4
        if kind == 0:
            frames.append((at + 24, 'single'))
            at += 24 + nv * 4
        else:
            count = struct.unpack_from('<i', data, at)[0]
            at += 4 + 8 + 4 * count
            frames.append((at + 24, 'group'))
            at += count * (24 + nv * 4)
    if at > len(data) or any(not (0 <= i < nv) for t in tris for i in t):
        raise NotListed('the model file is cut or its triangles name no vertex')
    return {'scale': scale, 'origin': origin, 'nv': nv, 'nt': nt, 'tris': tris, 'frames': frames, 'end': at}


def model_points(id1, rec):
    """The drawn model's vertices in world units at the record's frame, its triangles, and how they were read.
    Raises NotListed with the reason when they cannot be read."""
    missing = [k for k in MODEL_FIELDS if k not in rec]
    if missing:
        raise NotListed('the record has no %s' % ', '.join(missing))
    read = id1_reader(id1)
    data = decoded_model(read(rec['model']), read)
    parts = _model_parts(data)
    frame = rec['frame']
    if data[parts['end']:parts['end'] + 4] == b'AWSB':
        try:
            import skeletal_actor
        except ImportError as e:
            raise NotListed('a skeletal model needs numpy to pose it (%s)' % e)
        try:
            model = skeletal_actor.read_skeletal(data)
            table = skeletal_actor.read_table(read(model['table']))
        except ValueError as e:
            raise NotListed('the skeletal model or its table cannot be read: %s' % e)
        if not 0 <= frame < table['frames']:
            raise NotListed('frame %d is not a frame of %s (%d frames)' % (frame, model['table'], table['frames']))
        grid = [tuple(float(c) for c in g) for g in skeletal_actor.engine_pose(model, table, frame)]
        how = ('skeletal: %s posed at its frame %d by tools/skeletal_actor.py engine_pose (the table alone: an '
               'entity\'s extra layers are not applied)' % (model['table'], frame))
    else:
        if not 0 <= frame < len(parts['frames']):
            raise NotListed('frame %d is not a frame of the model (%d frames)' % (frame, len(parts['frames'])))
        at, kind = parts['frames'][frame]
        grid = [tuple(float(c) for c in data[at + 4 * i:at + 4 * i + 3]) for i in range(parts['nv'])]
        how = 'frame %d of the model%s' % (frame, ' (a frame group: its first frame)' if kind == 'group' else '')
    fa, ra, ua = vectors((-rec['actor_angles'][0], rec['actor_angles'][1], rec['actor_angles'][2]))
    o, ax, ms, mo = rec['origin'], rec['axis_scale'], rec['mdl_scale'], rec['mdl_origin']
    points = []
    for g in grid:
        m = [ax[k] * (g[k] * ms[k] + mo[k]) for k in range(3)]
        points.append(tuple(o[i] + m[0] * fa[i] - m[1] * ra[i] + m[2] * ua[i] for i in range(3)))
    return points, parts['tris'], how


def ray_hits(origin, direction, points, tris):
    """The triangles the ray meets in front of its origin, nearest first (Moller-Trumbore, both sides)."""
    hits = []
    for index, (a, b, c) in enumerate(tris):
        p0 = points[a]
        e1, e2 = _sub(points[b], p0), _sub(points[c], p0)
        pv = _cross(direction, e2)
        det = _dot(e1, pv)
        if abs(det) < 1e-12:
            continue
        tv = _sub(origin, p0)
        u = _dot(tv, pv) / det
        if u < 0 or u > 1:
            continue
        qv = _cross(tv, e1)
        v = _dot(direction, qv) / det
        if v < 0 or u + v > 1:
            continue
        t = _dot(e2, qv) / det
        if t > 0:
            hits.append({'triangle': index, 'vertices': [a, b, c], 'distance': round(t, 4),
                         'point': [round(origin[i] + t * direction[i], 4) for i in range(3)]})
    hits.sort(key=lambda h: h['distance'])
    return hits


# ---------------------------------------------------------------- the catalogue and the masters

def find_catalogue(image):
    for rel in CATALOGUE_PATHS:
        p = Path(image) / rel
        if p.is_file():
            return p
    raise Refused('no gallery/actors.txt under %s (looked for %s)' % (image, ', '.join(CATALOGUE_PATHS)))


def read_actors(path):
    """The rows of an NPC Gallery v2.0 catalogue (gallery/actors.txt, tools/gallery_v2.py): number, kind, record id,
    name, race, class, cell and model of each, in the catalogue's order (by name)."""
    lines = Path(path).read_bytes().decode('cp1252', 'replace').splitlines()
    head = lines[0].split() if lines else []
    if len(head) != 2 or head[0] != 'AWG2' or not head[1].isdigit():
        raise Refused('%s is not an NPC Gallery v2.0 catalogue (its first line is not "AWG2 N")' % path)
    rows = []
    for n, line in enumerate(lines[1:], 2):
        if not line:
            continue
        f = line.split('\t')
        if len(f) < 8 or not f[0].isdigit():
            raise Refused('%s line %d: not a catalogue row' % (path, n))
        rows.append({'number': int(f[0]), 'kind': f[1], 'id': f[2], 'name': f[3], 'race': f[4], 'class': f[5],
                     'cell': f[6], 'model': f[7]})
    if len(rows) != int(head[1]):
        raise Refused('%s says %s rows and holds %d' % (path, head[1], len(rows)))
    return rows


def read_masters(paths):
    """{record id (casefolded): {'sex', 'head', 'hair'}} of the NPC_ records of the masters, a later one over an
    earlier one (the original's head and hair parts, and the female flag)."""
    for p in (ROOT / 'tools', ROOT / 'src'):          # src/ ahead of tools/ (tools/mwad.py would hide src/mwad)
        while str(p) in sys.path:
            sys.path.remove(str(p))
        sys.path.insert(0, str(p))
    from mwad.esm import records, string, subrecords
    out = {}
    for path in paths:
        for tag, flags, payload in records(Path(path).read_bytes()):
            if tag != 'NPC_' or flags & 0x20:
                continue
            fields = dict(subrecords(payload))
            if 'NAME' not in fields or 'DELE' in fields:
                continue
            flag = struct.unpack('<I', fields['FLAG'][:4])[0] if len(fields.get('FLAG', b'')) >= 4 else None
            out[string(fields['NAME']).casefold()] = {
                'sex': None if flag is None else 'female' if flag & 1 else 'male',
                'head': string(fields['BNAM']).casefold() if 'BNAM' in fields else '',
                'hair': string(fields['KNAM']).casefold() if 'KNAM' in fields else ''}
    return out


def still_stem(ident, number):
    stem = re.sub(r'[^a-z0-9]+', '_', ident.casefold()).strip('_')
    return stem or 'n%d' % number


def choose(rows, ids=None, races=(), sex=None, kind='npc', limit=0, masters=None):
    """The rows to take stills of, and the asked ids that matched none: by record id, gallery number or exact name
    (the first by number when several share it), in the order asked; else every row of the kind, race and sex asked,
    in the catalogue's order."""
    masters = masters or {}
    kinds = {'npc': ('NPC_',), 'creature': ('CREA',), 'all': ('NPC_', 'CREA')}[kind]
    picked, missing = [], []
    if ids:
        by_id = {r['id'].casefold(): r for r in rows}
        by_number = {r['number']: r for r in rows}
        by_name = {}
        for r in sorted(rows, key=lambda r: r['number']):
            by_name.setdefault(r['name'].casefold(), r)
        for want in ids:
            w = want.strip()
            r = by_id.get(w.casefold()) or (by_number.get(int(w)) if w.isdigit() else None) or by_name.get(w.casefold())
            if r is None:
                missing.append(w)
            elif r not in picked:
                picked.append(r)
    else:
        race_set = {r.casefold() for r in races}
        for r in rows:
            m = masters.get(r['id'].casefold(), {})
            if r['kind'] in kinds and (not race_set or r['race'].casefold() in race_set) and \
                    (not sex or m.get('sex') == sex):
                picked.append(r)
    if limit:
        picked = picked[:limit]
    return picked, missing


# ---------------------------------------------------------------- scripts

def script_lines(rows, chunk_no, chunks, fov, settle=1, aw=False, batch_prefix='f'):
    """One session script (docs/FS-UAE-DEVELOPMENT.md "Batches" and the session steps) that takes the four stills of
    each row (a dict with number, id, name and 'stills' {view: still name}); returns its lines."""
    gallery = 'aw_charplane' if aw else 'dbg npcgallery'
    stream_off = 'aw_consolestream 1' if aw else 'dbg consolestream off'
    out = ['# Face gallery stills, script %d of %d: %d characters, %d stills (tools/face_gallery.py scripts,'
           % (chunk_no, chunks, len(rows), 4 * len(rows)),
           '# NPC-FACE-GALLERY-RANKED-73). Each character: the gallery shows it by its number, then each view (body, face,',
           '# left, right) is waited for by its record line, "Gallery view VIEW: ID #NUMBER" (its "not shown" line counts',
           '# too: collect says why), then %s s of play and one still. Commands: %s.'
           % (settle, 'the engine\'s own (aw_charplane, aw_consolestream)' if aw else 'the debug words (dbg ...)'),
           'until loaded 180',
           'batch %sstart%02d timeout 60' % (batch_prefix, chunk_no),
           stream_off,
           'end']
    for row in rows:
        out.append('# %d %s: %s (%s%s)' % (row['number'], row['id'], row['name'], row.get('race') or row.get('kind'),
                                           ', ' + row['sex'] if row.get('sex') else ''))
        for k, view in enumerate(VIEWS):
            name = '%s%04d%s' % (batch_prefix, row['seq'], view)
            wait = 'waitfor line "Gallery view %s: %s #%d" timeout %d' % (view, row['id'], row['number'],
                                                                           90 if k == 0 else 45)
            out.append('batch %s timeout %d' % (name, 150 if k == 0 else 90))
            out.append('%s view %s %g' % (gallery, view, fov[view]))
            if k == 0:
                out.append('%s %d' % (gallery, row['number']))
            out.append(wait)
            out.append('end')
            out.append('wait %g' % settle)
            out.append('shot %s' % row['stills'][view])
    out += ['batch %send%02d timeout 60' % (batch_prefix, chunk_no), '%s view off' % gallery, 'end']
    return out


def safe_for_script(ident):
    """A record id the script can wait for: no quote, | or line break (the step parser's reserved characters)."""
    return not any(c in ident for c in '"|\r\n') and len(ident) <= 95


def make_scripts(rows, out, chunk=25, fov=None, settle=1, aw=False, source=None, masters=None, master_paths=(),
                 log=print):
    """The scripts (faces-NN.txt) and the plan (faces-plan.json) in OUT; returns the plan. SETTLE: whole seconds (the
    session's wait step counts whole seconds)."""
    fov = dict(DEFAULT_FOV, **(fov or {}))
    masters = masters or {}
    settle = int(settle)
    if settle < 1:
        raise Refused('the settle wait is at least 1 whole second')
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    chars, used, skipped = [], set(), []
    for seq, r in enumerate(rows, 1):
        if not safe_for_script(r['id']):
            skipped.append({'id': r['id'], 'why': 'its record id has a quote, | or a line break'})
            continue
        stem = still_stem(r['id'], r['number'])
        if stem in used:
            stem = '%s_n%d' % (stem, r['number'])
        used.add(stem)
        m = masters.get(r['id'].casefold(), {})
        chars.append(dict(r, seq=seq, sex=m.get('sex'), head=m.get('head', ''), hair=m.get('hair', ''),
                          stills={v: '%s_%s' % (stem, v) for v in VIEWS}))
    chunk = max(1, int(chunk))
    groups = [chars[i:i + chunk] for i in range(0, len(chars), chunk)]
    plan = {'format': PLAN_FORMAT, 'made': utc_now(), 'tool': 'tools/face_gallery.py scripts',
            'actors': str(source) if source else None, 'masters': [str(p) for p in master_paths],
            'commands': 'aw' if aw else 'dbg', 'fov': fov, 'settle': settle, 'views': list(VIEWS),
            'scripts': [], 'skipped': skipped, 'characters': []}
    for n, group in enumerate(groups, 1):
        name = 'faces-%02d.txt' % n
        lines = script_lines(group, n, len(groups), fov, settle, aw)
        (out / name).write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
        plan['scripts'].append({'script': name, 'characters': [c['id'] for c in group]})
        for c in group:
            plan['characters'].append({k: c[k] for k in ('id', 'number', 'kind', 'name', 'race', 'class', 'cell',
                                                         'model', 'sex', 'head', 'hair', 'stills')}
                                      | {'script': name})
        log('face_gallery scripts: %s, %d characters, %d stills' % (out / name, len(group), 4 * len(group)))
    write_json(out / PLAN_NAME, plan)
    return plan


# ---------------------------------------------------------------- collect

def png_size(path):
    try:
        with open(path, 'rb') as f:
            head = f.read(24)
    except OSError:
        return None
    if head[:8] == b'\x89PNG\r\n\x1a\n' and head[12:16] == b'IHDR':
        return list(struct.unpack('>II', head[16:24]))
    return None


def log_lines(session):
    """The console lines of a session folder (logs/console.log, else the remote folder's awctl/console.log)."""
    for rel in ('logs/console.log', 'awctl/console.log'):
        p = Path(session) / rel
        if p.is_file():
            return p.read_bytes().decode('utf-8', 'replace').splitlines()
    return []


def pair_records(lines, wanted):
    """WANTED: (key, still) in the order the script takes them, key = (view, id, number). Each still's record is the
    last line of its key at or after the previous still's line and before the next still's first line, so a view
    framed twice gives its second record. Returns {still: (line, parsed record or None, not-shown reason or None)}."""
    where = {}
    for i, line in enumerate(lines):
        if 'Gallery view ' not in line:
            continue
        ns = parse_not_shown(line)
        if ns:
            where.setdefault(ns[:3], []).append(i)
            continue
        m = RECORD.search(line)
        if m:
            where.setdefault((m.group(1), m.group(2), int(m.group(3))), []).append(i)
    out, pos = {}, 0
    for k, (key, still) in enumerate(wanted):
        cands = [i for i in where.get(key, ()) if i >= pos]
        if not cands:
            continue
        limit = len(lines)
        if k + 1 < len(wanted):
            nxt = [i for i in where.get(wanted[k + 1][0], ()) if i > cands[0]]
            limit = nxt[0] if nxt else limit
        chosen = [i for i in cands if i < limit][-1]
        ns = parse_not_shown(lines[chosen])
        try:
            rec = None if ns else parse_record(lines[chosen])
            bad = None
        except ValueError as e:
            rec, bad = None, 'its record line cannot be read: %s' % e
        out[still] = (lines[chosen].strip(), rec, ns[3] if ns else bad)
        pos = chosen + 1
    return out


def collect(plan_path, out, sessions, screen=None, copy=False, log=print):
    """The faces index of the sessions' stills (OUT/faces.json); returns it."""
    plan = json.loads(Path(plan_path).read_text(encoding='utf-8'))
    if plan.get('format') != PLAN_FORMAT:
        raise Refused('%s is not a faces plan (%s)' % (plan_path, PLAN_FORMAT))
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sessions = [Path(s).resolve() for s in sessions]
    for s in sessions:
        if not (s / 'shots').is_dir() and not log_lines(s):
            raise Refused('%s is not a session folder (no shots/ and no logs/console.log)' % s)
        if not copy and not s.is_relative_to(out):
            raise Refused('the session folder %s is not inside the set folder %s: give a set folder that holds the '
                          'sessions, or --copy to copy the stills into SET/stills' % (s, out))
    chars = plan['characters']
    found, records = {}, {}
    for s in sessions:                                   # a still in several sessions: the last folder given wins
        lines = log_lines(s)
        script = (s / 'script.txt').read_text(encoding='utf-8', errors='replace') if (s / 'script.txt').is_file() else ''
        wanted = []
        for c in chars:
            for v in VIEWS:
                name = c['stills'][v]
                png = s / 'shots' / (name + '.png')
                if png.is_file():
                    found[name] = (s, png)
                if png.is_file() or ('shot %s\n' % name) in script:
                    wanted.append(((v, c['id'], c['number']), name))
        for name, got in pair_records(lines, wanted).items():
            if name in found and found[name][0] != s:
                continue
            records[name] = got + (s,)
    counts = {'characters': len(chars), 'stills': 0, 'shown': 0, 'not_shown': 0, 'no_record': 0, 'missing': 0}
    index_chars = []
    for c in chars:
        entry = {k: c.get(k) for k in ('id', 'number', 'kind', 'name', 'race', 'class', 'cell', 'model', 'sex', 'head',
                                       'hair')}
        entry['stills'] = {}
        for v in VIEWS:
            name = c['stills'][v]
            s, png = found.get(name, (None, None))
            line, rec, reason, rs = records.get(name, (None, None, None, None))
            if png is not None and not png.resolve().is_relative_to(out):
                target = out / 'stills' / png.name
                target.parent.mkdir(exist_ok=True)
                shutil.copy2(png, target)
                png = target
            size = png_size(png) if png else None
            rect, rect_from = screen_rect(size, screen)
            status = ('not shown' if reason and rec is None and line and parse_not_shown(line) else
                      'shown' if png and rec else 'no record' if png else 'missing')
            counts['stills'] += 1
            counts[status.replace(' ', '_')] += 1
            still = {'file': png.resolve().relative_to(out).as_posix() if png else None, 'name': name, 'status': status,
                     'size': size, 'screen': list(rect) if rect else None, 'screen_from': rect_from,
                     'line': line, 'record': rec}
            if reason:
                still['reason'] = reason
            if s or rs:
                still['session'] = (s or rs).relative_to(out).as_posix() if (s or rs).is_relative_to(out) else str(s or rs)
            entry['stills'][v] = still
        index_chars.append(entry)
    doc = {'format': FORMAT, 'made': utc_now(), 'tool': 'tools/face_gallery.py collect',
           'plan': {'file': str(Path(plan_path)), 'actors': plan.get('actors'), 'commands': plan.get('commands'),
                    'fov': plan.get('fov')},
           'sessions': [s.relative_to(out).as_posix() if s.is_relative_to(out) else str(s) for s in sessions],
           'counts': counts, 'characters': index_chars}
    write_json(out / INDEX_NAME, doc)
    log('face_gallery collect: %s: %d characters, %d stills: %d shown, %d not shown, %d without a record line, %d '
        'missing' % (out / INDEX_NAME, counts['characters'], counts['stills'], counts['shown'], counts['not_shown'],
                     counts['no_record'], counts['missing']))
    return doc


# ---------------------------------------------------------------- the rankings (the Faces page saves through the server)

def empty_rankings():
    return {'format': RANKINGS_FORMAT, 'index': INDEX_NAME, 'characters': {}}


def read_rankings(path):
    path = Path(path)
    if not path.is_file():
        return empty_rankings()
    doc = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(doc, dict) or doc.get('format') != RANKINGS_FORMAT or not isinstance(doc.get('characters'), dict):
        raise Refused('%s is not a faces rankings file (%s)' % (path, RANKINGS_FORMAT))
    return doc


def _text(value, limit, what):
    if value is None:
        return ''
    if not isinstance(value, str):
        raise Refused('%s is not text' % what)
    if len(value) > limit:
        raise Refused('%s is longer than %d characters' % (what, limit))
    return value


def apply_ranking(index, rankings, body, who, when):
    """One character's rank, note and marks as the page sends them, checked against the index and put into RANKINGS
    (in place). Each mark keeps its points in its still's own pixels (the middle of pixel i at i + 0.5) and gets the
    still's file, size, screen rectangle and camera record copied from the index beside them; who and when come from
    the caller (the server), never from the page. A mark already saved keeps its first who and when (and a "changed"
    time when it changed). Returns the character's new entry."""
    if not isinstance(body, dict):
        raise Refused('the ranking is not a JSON object')
    ident = body.get('id')
    char = next((c for c in index.get('characters', ()) if c.get('id') == ident), None) if isinstance(ident, str) else None
    if char is None:
        raise Refused('no character %r in the faces index' % (ident,))
    rank = body.get('rank') or ''
    if rank not in ('',) + RANKS:
        raise Refused('rank %r is not one of %s' % (rank, ', '.join(RANKS)))
    note = _text(body.get('note'), LIMITS['note'], 'the note')
    marks_in = body.get('marks') or []
    if not isinstance(marks_in, list) or len(marks_in) > LIMITS['marks']:
        raise Refused('marks: a list of at most %d' % LIMITS['marks'])
    old = rankings['characters'].get(ident) or {}
    before = {m.get('id'): m for m in old.get('marks', ())}
    marks, seen = [], set()
    for k, m in enumerate(marks_in, 1):
        if not isinstance(m, dict):
            raise Refused('mark %d is not an object' % k)
        mid = m.get('id')
        if not isinstance(mid, str) or not MARK_ID.match(mid) or mid in seen:
            raise Refused('mark %d: its id is missing, repeated or not 1 to 40 of A-Z a-z 0-9 _ -' % k)
        seen.add(mid)
        view = m.get('view')
        still = char['stills'].get(view) if view in VIEWS else None
        if not still or not still.get('file'):
            raise Refused('mark %d: %r is not a still of %s' % (k, view, ident))
        if m.get('kind') not in KIND_KEYS:
            raise Refused('mark %d: kind %r is not one of %s' % (k, m.get('kind'), ', '.join(KIND_KEYS)))
        if m.get('tool') not in TOOLS:
            raise Refused('mark %d: tool %r is not pen or line' % (k, m.get('tool')))
        pts = m.get('points')
        if not isinstance(pts, list) or not pts or len(pts) > LIMITS['points'] or (m['tool'] == 'line' and len(pts) != 2):
            raise Refused('mark %d: a pen mark has 1 to %d points, a line 2' % (k, LIMITS['points']))
        size = still.get('size')
        points = []
        for p in pts:
            if not (isinstance(p, list) and len(p) == 2 and all(isinstance(c, (int, float)) and not isinstance(c, bool)
                                                                and math.isfinite(c) for c in p)):
                raise Refused('mark %d: a point is not [x, y]' % k)
            if size and not (0 <= p[0] <= size[0] and 0 <= p[1] <= size[1]):
                raise Refused('mark %d: point %r is outside the still (%d x %d)' % (k, p, size[0], size[1]))
            points.append([round(float(p[0]), 1), round(float(p[1]), 1)])
        mark = {'id': mid, 'view': view, 'kind': m['kind'], 'tool': m['tool'], 'points': points,
                'note': _text(m.get('note'), LIMITS['mark_note'], 'mark %d\'s note' % k),
                'still': still['file'], 'still_size': size, 'screen': still.get('screen'), 'record': still.get('record')}
        prev = before.get(mid)
        if prev:
            mark['who'], mark['when'] = prev.get('who'), prev.get('when')
            same = all(prev.get(f) == mark[f] for f in ('view', 'kind', 'tool', 'points', 'note'))
            if not same:
                mark['changed'] = when
            elif prev.get('changed'):
                mark['changed'] = prev['changed']
        else:
            mark['who'], mark['when'] = who, when
        marks.append(mark)
    entry = {'name': char.get('name'), 'number': char.get('number'), 'rank': rank, 'note': note, 'marks': marks,
             'who': who, 'when': when, 'first': old.get('first') or when}
    rankings['characters'][ident] = entry
    rankings['updated'] = when
    return entry


# ---------------------------------------------------------------- unproject

_MODELS = {}


def unproject_points(rec, rect, points, id1=None):
    """Each still point (x, y) as a screen point, a ray and, with ID1, the model's triangles it meets."""
    model = None
    if id1:
        key = json.dumps([str(id1)] + [rec.get(k) for k in MODEL_FIELDS])
        if key not in _MODELS:
            try:
                _MODELS[key] = model_points(id1, rec)
            except NotListed as e:
                _MODELS[key] = str(e)
        model = _MODELS[key]
    out = {'model': rec.get('model'), 'frame': rec.get('frame'), 'screen': list(rect),
           'triangles': ('listed: ' + model[2]) if isinstance(model, tuple) else
                        ('not listed: ' + model) if model else 'not listed: no --id1 folder with the model given',
           'points': []}
    if isinstance(model, tuple) and rec.get('part') == 'whole' and len(rec.get('box') or ()) == 6:
        # the body view frames the whole model: its box in the record against the box of the points read here, a check
        # that the frame and the pose read are the ones drawn
        got = [min(p[k] for p in model[0]) for k in range(3)] + [max(p[k] for p in model[0]) for k in range(3)]
        out['box_check'] = 'the model read spans the record\'s box within %.3f units' % max(
            abs(a - b) for a, b in zip(got, rec['box']))
    for x, y in points:
        u, v = still_to_screen(rec, rect, x, y)
        origin, direction = pixel_ray(rec, u, v)
        item = {'still': [x, y], 'screen': [round(u, 3), round(v, 3)], 'origin': [round(c, 4) for c in origin],
                'direction': [round(c, 6) for c in direction]}
        if isinstance(model, tuple):
            item['hits'] = ray_hits(origin, direction, model[0], model[1])
        out['points'].append(item)
    return out


def _pair(text, what, n=2, cast=float):
    vals = [cast(v) for v in text.split(',')]
    if len(vals) != n:
        raise Refused('%s: %d numbers separated by commas' % (what, n))
    return vals


def _report(title, result, out):
    out.append(title)
    out.append('  model %s, frame %s; triangles %s' % (result['model'], result['frame'], result['triangles']))
    if result.get('box_check'):
        out.append('  ' + result['box_check'])
    out.append('  the game\'s screen in the still: x %g y %g w %g h %g' % tuple(result['screen']))
    for p in result['points']:
        out.append('  still %g,%g = screen %g,%g: ray from %s along %s' % (p['still'][0], p['still'][1], p['screen'][0],
                                                                        p['screen'][1], p['origin'], p['direction']))
        if 'hits' in p:
            if not p['hits']:
                out.append('    meets no triangle of the model')
            for h in p['hits'][:6]:
                out.append('    triangle %d (vertices %s) at %g units, point %s' % (h['triangle'], h['vertices'],
                                                                                    h['distance'], h['point']))


def unproject_main(a):
    results, text = [], []
    if a.record:
        rec = parse_record(a.record)
        if rec is None:
            raise Refused('--record is not a "Gallery view VIEW: ID #N model=..." line')
        size = _pair(a.still_size, '--still-size', cast=int) if a.still_size else None
        rect, rect_from = screen_rect(size, _pair(a.screen, '--screen', 4) if a.screen else None)
        if rect is None:
            raise Refused('give --still-size W,H (or --screen X,Y,W,H)')
        pts = [_pair(p, '--at') for p in a.at or []]
        r = dict(unproject_points(rec, rect, pts, a.id1), id=rec['id'], view=rec['view'], screen_from=rect_from)
        results.append(r)
        _report('%s %s (%s)' % (rec['id'], rec['view'], rect_from), r, text)
    else:
        if not a.index:
            raise Refused('give --index SET/faces.json (or --record)')
        index = json.loads(Path(a.index).read_text(encoding='utf-8'))
        chars = {c['id']: c for c in index.get('characters', ())}
        jobs = []
        if a.rankings:
            for ident, entry in read_rankings(a.rankings)['characters'].items():
                for m in entry.get('marks', ()):
                    jobs.append((ident, m['view'], m['points'], '%s mark %s (%s, %s)' % (ident, m['id'], m['kind'], m['tool'])))
        else:
            if not (a.id and a.view and a.at):
                raise Refused('give --id ID --view VIEW --at X,Y (or --rankings)')
            jobs.append((a.id, a.view, [_pair(p, '--at') for p in a.at], '%s %s' % (a.id, a.view)))
        for ident, view, pts, title in jobs:
            still = (chars.get(ident) or {}).get('stills', {}).get(view)
            if not still or not still.get('record'):
                text.append('%s: no record for this still in the index' % title)
                continue
            rect = still.get('screen') or screen_rect(still.get('size'), None)[0]
            if a.screen:
                rect = _pair(a.screen, '--screen', 4)
            r = dict(unproject_points(still['record'], rect, pts, a.id1), id=ident, view=view, title=title,
                     screen_from='given' if a.screen else still.get('screen_from'))
            results.append(r)
            _report('%s (%s)' % (title, r['screen_from']), r, text)
    print(json.dumps(results, indent=1) if a.json else '\n'.join(text))
    return 0


# ---------------------------------------------------------------- main

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('scripts', help='session scripts for the stills of chosen characters')
    s.add_argument('--actors', type=Path, help='an NPC Gallery v2.0 catalogue (gallery/actors.txt)')
    s.add_argument('--image', type=Path, help='an image folder: its gallery/actors.txt (boot/id1/gallery/actors.txt)')
    s.add_argument('--out', type=Path, required=True, help='the folder for the scripts and the plan')
    s.add_argument('--ids', help='record ids, gallery numbers or exact names, separated by commas (in this order)')
    s.add_argument('--race', action='append', default=[], help='only this race (repeatable; not with --ids)')
    s.add_argument('--sex', choices=('female', 'male'), help='only this sex (needs --master; not with --ids)')
    s.add_argument('--kind', choices=('npc', 'creature', 'all'), default='npc', help='which rows without --ids (npc)')
    s.add_argument('--limit', type=int, default=0, help='at most N characters')
    s.add_argument('--chunk', type=int, default=25, help='characters a script (25)')
    s.add_argument('--master', action='append', default=[], type=Path,
                   help='a master (Morrowind.esm, Tribunal.esm, Bloodmoon.esm; repeatable, in load order) for each '
                        'NPC\'s sex, head and hair')
    s.add_argument('--fov-body', type=float, default=DEFAULT_FOV['body'], help='the body view\'s fov (40)')
    s.add_argument('--fov-head', type=float, default=DEFAULT_FOV['face'], help='the face, left and right views\' fov (20)')
    s.add_argument('--settle', type=int, default=1, help='whole seconds of play between a view\'s record and its still (1)')
    s.add_argument('--aw-commands', action='store_true',
                   help='the engine\'s own commands (aw_charplane, aw_consolestream) instead of the debug words, for an '
                        'image whose debug-commands.txt lacks their rows')
    c = sub.add_parser('collect', help='the faces index of finished sessions')
    c.add_argument('--plan', type=Path, required=True, help='the scripts\' faces-plan.json')
    c.add_argument('--out', type=Path, required=True, help='the set folder (faces.json is written there)')
    c.add_argument('--screen', help='X,Y,W,H: where the game\'s screen is in every still (default: 155,98,712,446 in a '
                                    '1024x768 grab, else the whole still)')
    c.add_argument('--copy', action='store_true', help='copy stills of sessions outside the set folder into SET/stills')
    c.add_argument('sessions', nargs='+', type=Path, help='the session folders (each with shots/ and logs/console.log)')
    u = sub.add_parser('unproject', help='a still\'s pixel as a ray and the model\'s triangles it meets')
    u.add_argument('--index', type=Path, help='the set\'s faces.json')
    u.add_argument('--id', help='the record id')
    u.add_argument('--view', choices=VIEWS)
    u.add_argument('--at', action='append', help='X,Y in the still\'s own pixels (repeatable)')
    u.add_argument('--rankings', type=Path, help='every mark of this rankings.json, each of its points')
    u.add_argument('--record', help='a record line itself, instead of --index')
    u.add_argument('--still-size', help='W,H of the still, with --record')
    u.add_argument('--screen', help='X,Y,W,H: where the game\'s screen is in the still')
    u.add_argument('--id1', type=Path, help='the image\'s id1 folder (the model files and their tables): list the '
                                           'triangles each ray meets')
    u.add_argument('--json', action='store_true', help='the results as JSON')
    a = p.parse_args(argv)
    try:
        if a.cmd == 'scripts':
            if bool(a.actors) == bool(a.image):
                raise Refused('give --actors FILE or --image DIR')
            if a.ids and (a.race or a.sex):
                raise Refused('--race and --sex choose rows only without --ids')
            if a.sex and not a.master:
                raise Refused('--sex needs --master (the catalogue has no sex)')
            source = a.actors or find_catalogue(a.image)
            rows = read_actors(source)
            print('face_gallery scripts: %s, %d rows' % (source, len(rows)), flush=True)
            masters = read_masters(a.master) if a.master else {}
            if a.master:
                print('face_gallery scripts: %d NPC records of %d masters' % (len(masters), len(a.master)), flush=True)
            ids = [i for i in (a.ids or '').split(',') if i.strip()] if a.ids else None
            picked, missing = choose(rows, ids, a.race, a.sex, a.kind, a.limit, masters)
            for w in missing:
                print('face_gallery scripts: no row for %r' % w, flush=True)
            if not picked:
                raise Refused('no character chosen')
            fov = {'body': a.fov_body, 'face': a.fov_head, 'left': a.fov_head, 'right': a.fov_head}
            for v, f in fov.items():
                if not 10 <= f <= 170:
                    raise Refused('the %s view\'s fov %g is outside 10 to 170' % (v, f))
            plan = make_scripts(picked, a.out, a.chunk, fov, a.settle, a.aw_commands, source, masters, a.master)
            for skipped in plan['skipped']:
                print('face_gallery scripts: left out %s: %s' % (skipped['id'], skipped['why']), flush=True)
            print('face_gallery scripts: %s (%d characters in %d scripts); then run each script as its own session '
                  'into a folder of the set and: face_gallery.py collect --plan %s --out SET SESSION ...'
                  % (Path(a.out) / PLAN_NAME, len(plan['characters']), len(plan['scripts']), Path(a.out) / PLAN_NAME),
                  flush=True)
            return 1 if missing else 0
        if a.cmd == 'collect':
            collect(a.plan, a.out, a.sessions, _pair(a.screen, '--screen', 4) if a.screen else None, a.copy)
            return 0
        return unproject_main(a)
    except (Refused, ValueError, OSError) as e:
        print('face_gallery %s: REFUSED: %s' % (a.cmd, e), flush=True)
        return 2


if __name__ == '__main__':
    sys.exit(main())
