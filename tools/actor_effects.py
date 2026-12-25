# SPDX-License-Identifier: GPL-3.0-only
"""The effect parts of a skeletal actor's model, drawn beside its opaque skin (HEART-OF-LORKHAN-LOOK-62,
HEART-EFFECT-SHELLS-OPAQUE-64, HEART-DEATH-LIGHT-BURST-MISSING-72).

A skeletal model's skin is opaque, so the bake leaves out the shapes it cannot draw (creature_residents.effect_shape:
a translucent shell whose texture scrolls, or a shape at material alpha 0 that its alpha keys bring in), and the
particle systems are never part of a skin. Measured 2026-12-23 over the creature residents: only the Heart of
Lorkhan (meshes/r/heart_akulakhan.nif, its keys in xheart_akulakhan.kf) has such parts. The original draws them on the
animation's time: OpenMW gives an actor model's own controllers (visibility, texture scroll, alpha, particles) the
time of the group that plays (apps/openmw/mwrender/animation.cpp addAnimSource, AssignControllerSourcesVisitor; read,
not copied), each mapped by its own frequency, phase and range (chim.anim_poses.controller_time). The Heart's:

  shell   fire, frost, shock, magica: a see-through additive orb (alpha 0.6, blending source alpha onto the scene)
          around the Heart, each shown in one of its idle groups by its node's visibility keys, its texture scrolled
          by its texture keys (one turn a loop);
  glow    large rays, small rays, Mesh01, Mesh03, Mesh04, Mesh05: additive cards that always face the view
          (NiBillboardNode; OpenMW components/nifosg/autotransform.cpp, local x right, y up, z toward the view), at
          material alpha 0 until their alpha keys bring them in after the Heart is gone (23.9 s to 25.9 s of its
          death): the light burst of its end;
  burst   ten particle systems from the emitter at the Heart: two bursts at the start of each of its strike groups
          and of its death (the Heart's own texture's colours and the cloud's), every direction.

What the engine draws (engine/aga/src/aw_actorfx.c): each shell and glow as a sprite that faces the view (a Quake
sprite, its texels by an ordered dither: the magic shells' see-through rule, tools/prepare_magic.py), the shell's
image the shape's own triangles with their own texture seen from the front (prepare_magic.shell_image) at each step of
its texture's scroll, a glow's at each of the magic fade strengths; each burst on the magic effects' particle rule
(aw_magic.c, its emitter numbers read by prepare_magic.emitter). Which sprite frame each part shows, and how much of
each burst is out, is worked out here for every frame of the actor's animation table, from that frame's animation
time: the engine reads the entity's table frame and draws what the record says, nothing more.

The record (progs/<model>.afx beside progs/<model>.mdl; the model's layout names it with a word '*PATH', which the
engine's layout reader skips as any word it does not know and aw_anim.c hands to aw_actorfx.c), little-endian:
  head    48 bytes: 'AWAF', version (1 byte), parts (1), table frames (2), sprite frames (2), sprite side (2),
          4 bytes 0, the sprite's path (32, NUL padded)
  parts   64 bytes each: kind (1: sprite, 2: burst), flags (bit 0: a burst falls), a sprite's frames or a burst's
          count (2), the offset from the model's origin (3 x 2, signed, in 16ths of a map unit, the model's own
          frame: x forward, y left, z up), then a sprite's width and how far it stands toward the view (2 + 2, 16ths),
          or a burst's speed and its random part (16ths a second), life and its random part (milliseconds) and its
          start box (3 x 2, 16ths); a burst's eight colours, brightest first (8 x 3); the part's name (16)
  frames  per part, one byte per table frame: a sprite's frame (255: not drawn), a burst's share out (0 .. 255)
The sprites (progs/<model>_fx.spr): one Quake sprite (IDSP version 1, facing the view), SIDE x SIDE pixels a frame.
"""
import hashlib
import io
import struct

MAGIC = b'AWAF'
VERSION = 1
HEAD = 48
PART = 64
NAME = 16
SPRITE_PATH = 32                # engine/aga/src/aw_actorfx.h AW_AFX_PATH
SIDE = 64                       # prepare_magic.FINE_SIDE: the shells seen close
PHASES = 6                      # steps a texture turn of a scrolling shell, each way
FADES = (1.0, 0.7, 0.45, 0.25)  # prepare_magic.FADES: a glow's strengths
LEAST = 0.125                   # a glow below half the faintest strength is not drawn
GAIN = 1.4                      # prepare_magic.sprite_bytes: a texel's strength x 1.4, at most 1, then the strength
PUSH = 0.9                      # a shell's sprite stands this share of its radius toward the view (its front layer)
HIDDEN = 255
OUT = 255                       # a burst's share out at its end
UNITS = 16.0                    # the record's units a map unit
SCALE = 0.25                    # map units an original unit (prepare_magic.SCALE)
SPRITE, BURST = 1, 2
FALLS = 1
FRAMES_MAX = 255                # sprite frames at most (a frame byte; 255 is not drawn)
IDSP_HEAD = 36
IDSP_FRAME = 20
LEFT_OUT = frozenset(('translucent scrolling effect shell', 'invisible at rest (material alpha 0)'))


def record_path(model):
    """progs/X.mdl -> progs/X.afx"""
    return model[:-4] + '.afx'


def sprite_path(model):
    """progs/X.mdl -> progs/X_fx.spr"""
    return model[:-4] + '_fx.spr'


def layout_word(model):
    """The layout's word naming the record (aw_anim.c prep_layout hands it to aw_actorfx.c)."""
    return '*' + record_path(model)


def _controllers(obj):
    c = getattr(obj, 'controller', None)
    while c is not None:
        yield c
        c = getattr(c, 'next_controller', None)


def _vis(c, t):
    """A NiVisController's value at controller time T: its last key at or before T, the first key's before it
    (OpenMW components/nifosg/controller.cpp VisController::calculate, as chim.anim_poses reads it)."""
    keys = list(c.data.keys)
    if not keys:
        return True
    for i in range(1, len(keys)):
        if float(keys[i].time) > t:
            return bool(keys[i - 1].value)
    return bool(keys[-1].value)


def _float_at(keys, t):
    """[(time, value)] float keys at T, linear between them (chim.anim_poses.interp)."""
    from chim.anim_poses import interp
    if not keys:
        return 0.0
    return float(interp([(k, [v]) for k, v in keys], t)[0][0])


def model_parts(N, raw):
    """The effect parts of a NIF model (module doc): [{name, kind ('shell', 'glow', 'burst'), ...}] in the model's
    order, and [{name, reason}] of the shapes the skin leaves out that no part draws."""
    import numpy as np
    import creature_residents
    import prepare_magic
    data = N.Data()
    data.read(io.BytesIO(raw))
    root = data.roots[0]
    worlds = {}
    parts, lost = [], []

    def texture_of(node, inherited):
        tex, alpha = inherited
        for prop in getattr(node, 'properties', []) or []:
            if prop is None:
                continue
            if isinstance(prop, N.NiTexturingProperty) and prop.has_base_texture and prop.base_texture.source:
                tex = prop.base_texture.source.file_name.decode('cp1252')
            if isinstance(prop, N.NiAlphaProperty):
                alpha = int(prop.flags)
        return tex, alpha

    def first_worlds(node, parent):
        if not isinstance(node, N.NiAVObject):
            return
        world = np.array(node.get_transform().as_list()) @ parent
        worlds[id(node)] = world
        for child in getattr(node, 'children', []) or []:
            if child is not None:
                first_worlds(child, world)
    first_worlds(root, np.eye(4))

    def shape(node, world, vis, billboard, state):
        material = None
        for prop in node.properties:
            if isinstance(prop, N.NiMaterialProperty):
                material = prop
        from prepare_scenery import uv_scroll
        fields = {'alpha': float(material.alpha)} if material is not None else {}
        scroll = uv_scroll(node)
        if scroll:
            fields['uv_scroll'] = scroll
        why = creature_residents.effect_shape(fields)
        if not why:
            return
        name = node.name.decode('cp1252')
        d = node.data
        verts = np.array([[v.x, v.y, v.z, 1.0] for v in d.vertices]) if d is not None and d.vertices else np.zeros((0, 4))
        uv = d.uv_sets[0] if d is not None and getattr(d, 'uv_sets', None) else []
        tris = [tuple(t) for t in d.get_triangles()] if d is not None and hasattr(d, 'get_triangles') else []
        if not len(verts) or len(uv) != len(verts) or not tris or state[0] is None:
            lost.append({'name': name, 'reason': why + ': no textured triangles'})
            return
        base = {'name': name, 'texture': state[0], 'alpha_flags': state[1], 'vis': list(vis),
                'uv': np.array([[t.u, t.v] for t in uv]), 'tris': np.array(tris, dtype=int),
                'triangles': len(tris), 'reason': why}
        if scroll and 0 < fields.get('alpha', 1.0) < 1:
            uvc = next((c for c in _controllers(node) if type(c).__name__ == 'NiUVController' and c.data is not None),
                       None)
            pts = (verts @ world)[:, :3]
            lo, hi = pts.min(0), pts.max(0)
            centre = (lo + hi) / 2
            parts.append(dict(base, kind='shell', material_alpha=fields['alpha'], verts=pts - [centre[0], centre[1], 0],
                              centre=centre, radius=float(np.sqrt(((pts - centre) ** 2).sum(1)).max()), uv_controller=uvc))
            return
        alpha_c = next((c for c in _controllers(material) if type(c).__name__ == 'NiAlphaController' and
                        c.data is not None and int(c.flags) & 8), None) if material is not None else None
        if alpha_c is None:
            lost.append({'name': name, 'reason': why + ': no alpha keys bring it in'})
            return
        frame = billboard if billboard is not None else np.eye(4)
        local = (verts @ world) @ np.linalg.inv(frame)
        parts.append(dict(base, kind='glow', billboard=billboard is not None, alpha_controller=alpha_c,
                          verts=np.stack([local[:, 0], local[:, 2], local[:, 1]], axis=1),
                          centre=frame[3, :3].copy()))

    def walk(node, vis, billboard, inherited):
        if not isinstance(node, N.NiAVObject):
            return
        world = worlds[id(node)]
        own = next((c for c in _controllers(node) if type(c).__name__ == 'NiVisController' and int(c.flags) & 8 and
                    c.data is not None), None)
        if int(getattr(node, 'flags', 0)) & 1 and own is None:
            return                                      # hidden, and nothing shows it
        if own is not None:
            vis = vis + [own]
        if isinstance(node, N.NiBillboardNode):
            billboard = world
        state = texture_of(node, inherited)
        if isinstance(node, N.NiParticles):
            for c in _controllers(node):
                if isinstance(c, N.NiParticleSystemController):
                    e = prepare_magic.emitter(c, ((state[0], False), state[1]), world, N)
                    if e['spread'] < 50:
                        # the engine throws a burst every way (the Heart's all are: vertical angle 90 degrees)
                        lost.append({'name': node.name.decode('cp1252') if node.name else 'particles',
                                     'reason': 'a particle cone (spread %.2f), not drawn' % e['spread']})
                        continue
                    at = worlds.get(id(c.emitter), world) if getattr(c, 'emitter', None) is not None else world
                    parts.append({'name': node.name.decode('cp1252') if node.name else 'particles', 'kind': 'burst',
                                  'emitter': e, 'controller': c, 'texture': state[0], 'alpha_flags': state[1],
                                  'centre': np.array(at[3, :3]), 'vis': list(vis)})
        elif isinstance(node, N.NiTriBasedGeom):
            shape(node, world, vis, billboard, state)
            return
        for child in getattr(node, 'children', []) or []:
            if child is not None:
                walk(child, vis, billboard, state)
    walk(root, [], None, (None, None))
    # a particle system takes its NiBSParticleNode parent's name (idle1 .. idle10): the node the original names
    named = {}
    for block in data.blocks:
        if isinstance(block, N.NiNode):
            for child in getattr(block, 'children', []) or []:
                if child is not None:
                    named[id(child)] = block.name.decode('cp1252')
    for p in parts:
        if p['kind'] == 'burst':
            owner = next((b for b in data.blocks if isinstance(b, N.NiParticles) and
                          any(c is p['controller'] for c in _controllers(b))), None)
            if owner is not None and id(owner) in named:
                p['name'] = named[id(owner)]
    return parts, lost


def _shown(part, t):
    from chim.anim_poses import controller_time
    return all(_vis(c, controller_time(c, t)) for c in part['vis'])


def shell_offset(part, t):
    """(u, v) texture offset of a shell at animation time T (its NiUVController's translation keys, OpenMW
    components/nifosg/controller.cpp UVController: the texture coordinates move by them)."""
    from chim.anim_poses import controller_time
    c = part['uv_controller']
    if c is None:
        return 0.0, 0.0
    tc = controller_time(c, t)
    groups = list(c.data.uv_groups)
    u = _float_at([(float(k.time), float(k.value)) for k in groups[0].keys], tc) if len(groups) > 0 else 0.0
    v = _float_at([(float(k.time), float(k.value)) for k in groups[1].keys], tc) if len(groups) > 1 else 0.0
    return u, v


def phase_of(u, v):
    """The baked step (pu, pv) of a texture offset: each way the nearest of PHASES steps a turn."""
    return int(round((u % 1.0) * PHASES)) % PHASES, int(round((v % 1.0) * PHASES)) % PHASES


def glow_alpha(part, t):
    """A glow's material alpha at animation time T (its NiAlphaController's keys, OpenMW AlphaController)."""
    from chim.anim_poses import controller_time
    c = part['alpha_controller']
    tc = controller_time(c, t)
    return _float_at([(float(k.time), float(k.value)) for k in c.data.data.keys], tc)


def fade_of(alpha):
    """The glow's fade frame (0 .. 3, FADES) at ALPHA, or None below LEAST."""
    if not alpha >= LEAST:
        return None
    return min(range(len(FADES)), key=lambda i: (abs(FADES[i] - alpha), i))


def burst_share(part, t):
    """The share of a burst out at animation time T, 0 .. 1: its count over its emission window, in step with the
    magic effects' rule (aw_magic_rules.c emitted), on its controller's own time."""
    from chim.anim_poses import controller_time
    e = part['emitter']
    tc = controller_time(part['controller'], t)
    if tc < e['start']:
        return 0.0
    span = e['stop'] - e['start']
    return 1.0 if span <= 0.001 else max(0.0, min(1.0, (tc - e['start']) / span))


def _pixels(colour, strength, palette, level):
    """One sprite frame: the texels whose strength x GAIN (at most 1) x LEVEL beats the ordered dither (prepare_magic
    sprite_bytes's rule), in the palette colour of their boosted glow colour; 255 elsewhere."""
    import numpy as np
    import prepare_magic
    S = SIDE
    if colour.shape[:2] != (S, S):
        raise ValueError('A sprite frame of %s pixels, %d x %d expected' % (colour.shape[:2], S, S))
    index = prepare_magic.nearest(prepare_magic.boosted(colour), palette).reshape(S, S)
    threshold = np.array([[(prepare_magic.BAYER[y % 4][x % 4] + 0.5) / 16 for x in range(S)] for y in range(S)])
    return np.where(np.minimum(1.0, strength * GAIN) * level > threshold, index, HIDDEN).astype(np.uint8).tobytes()


def _image(part, textures, uv_shift=(0.0, 0.0)):
    import numpy as np
    import prepare_magic
    g = {'texture': part['texture'], 'root_first': False, 'alpha': part['alpha_flags'], 'verts': part['verts'],
         'uv': part['uv'] + np.asarray(uv_shift, float), 'tris': part['tris']}
    if part['kind'] == 'glow':
        side = 2 * max(float(np.abs(part['verts'][:, 0]).max()), float(np.abs(part['verts'][:, 2]).max())) * 1.08
        return prepare_magic.shell_image([g], textures, grid=SIDE, frame=(side, 0.0))
    return prepare_magic.shell_image([g], textures, grid=SIDE)


def build(parts, times, textures, palette, sprite):
    """(record bytes, sprite bytes, report) of PARTS (model_parts) on a table whose frame i plays animation time
    TIMES[i]; TEXTURES {name: RGBA array}; PALETTE the image's 768 bytes; SPRITE the sprite's game path."""
    import numpy as np
    import prepare_magic
    if len(times) > 65535:
        raise ValueError('An actor effects record takes at most 65535 table frames, not %d' % len(times))
    if len(sprite.encode('ascii')) >= SPRITE_PATH:
        raise ValueError('Sprite path %s is longer than %d characters' % (sprite, SPRITE_PATH - 1))
    frames, seen = [], {}

    def frame_of(pixels):
        key = hashlib.sha256(pixels).digest()
        if key not in seen:
            if len(frames) >= FRAMES_MAX:
                raise ValueError('An actor effects sprite takes at most %d frames' % FRAMES_MAX)
            seen[key] = len(frames)
            frames.append(pixels)
        return seen[key]
    heads, rows, report = [], [], []
    for p in parts:
        row = bytearray([HIDDEN if p['kind'] != 'burst' else 0] * len(times))
        name = p['name'].encode('cp1252', 'replace')[:NAME - 1]
        if p['kind'] == 'shell':
            images = {}
            for i, t in enumerate(times):
                if not _shown(p, t):
                    continue
                ph = phase_of(*shell_offset(p, t))
                if ph not in images:
                    image = _image(p, textures, (ph[0] / float(PHASES), ph[1] / float(PHASES)))
                    if image is None:
                        raise ValueError('%s: the shell has no textured triangles to bake' % p['name'])
                    images[ph] = (frame_of(_pixels(image[0], image[1], palette, p['material_alpha'])), image[2])
                row[i] = images[ph][0]
            side = max([s for _, s in images.values()], default=0.0)
            centre = p['centre']
            width, push = side * SCALE, p['radius'] * PUSH * SCALE
            head = struct.pack('<BBH3hHH', SPRITE, 0, len(images), *[int(round(c * SCALE * UNITS)) for c in centre],
                               int(round(width * UNITS)), int(round(push * UNITS)))
            report.append({'name': p['name'], 'kind': 'shell', 'texture': p['texture'], 'triangles': p['triangles'],
                           'material_alpha': round(p['material_alpha'], 3), 'width': round(width, 2),
                           'radius': round(p['radius'] * SCALE, 2), 'frames': len(images),
                           'shown_frames': sum(1 for b in row if b != HIDDEN)})
        elif p['kind'] == 'glow':
            image = _image(p, textures)
            if image is None:
                raise ValueError('%s: the glow has no textured triangles to bake' % p['name'])
            levels = {}
            for i, t in enumerate(times):
                f = fade_of(glow_alpha(p, t)) if _shown(p, t) else None
                if f is not None:
                    if f not in levels:     # only the strengths its keys reach are baked
                        levels[f] = frame_of(_pixels(image[0], image[1], palette, FADES[f]))
                    row[i] = levels[f]
            width = image[2] * SCALE
            head = struct.pack('<BBH3hHH', SPRITE, 0, len(levels),
                               *[int(round(c * SCALE * UNITS)) for c in p['centre']], int(round(width * UNITS)), 0)
            report.append({'name': p['name'], 'kind': 'glow', 'texture': p['texture'], 'triangles': p['triangles'],
                           'billboard': p['billboard'], 'width': round(width, 2),
                           'shown_frames': sum(1 for b in row if b != HIDDEN)})
        else:
            e = p['emitter']
            for i, t in enumerate(times):
                row[i] = int(round(burst_share(p, t) * OUT)) if _shown(p, t) else 0
            rgba = textures.get(p['texture'])
            ramp = prepare_magic.ramp(rgba, glow=bool(prepare_magic.additive(p['alpha_flags'])) or
                                      p['alpha_flags'] is None) if rgba is not None else [[255, 255, 255]] * 8
            ramp = (list(ramp) + [ramp[-1]] * 8)[:8]
            head = struct.pack('<BBH3hHHHH3H', BURST, FALLS if e['gravity'] else 0, min(65535, e['count']),
                               *[int(round(c * SCALE * UNITS)) for c in p['centre']],
                               int(round(e['speed'] * SCALE * UNITS)), int(round(e['speed_rand'] * SCALE * UNITS)),
                               int(round(e['life'] * 1000)), int(round(e['life_rand'] * 1000)),
                               *[int(round(j * SCALE * UNITS)) for j in e['jitter']])
            head += bytes(min(255, max(0, int(c))) for rgb in ramp for c in rgb)
            report.append({'name': p['name'], 'kind': 'burst', 'texture': p['texture'], 'count': e['count'],
                           'speed': round(e['speed'] * SCALE, 2), 'life': round(e['life'], 3),
                           'window': [round(e['start'], 3), round(e['stop'], 3)], 'gravity': e['gravity'],
                           'out_frames': sum(1 for k in range(1, len(row)) if row[k] > row[k - 1])})
        head = head.ljust(PART - NAME, b'\0') + name.ljust(NAME, b'\0')
        if len(head) != PART:
            raise ValueError('%s: part head of %d bytes' % (p['name'], len(head)))
        heads.append(head)
        rows.append(bytes(row))
    if len(parts) > 255:
        raise ValueError('An actor effects record takes at most 255 parts')
    record = (MAGIC + struct.pack('<BBHHHI', VERSION, len(parts), len(times), len(frames), SIDE, 0) +
              sprite.encode('ascii').ljust(SPRITE_PATH, b'\0') + b''.join(heads) + b''.join(rows))
    S = SIDE
    spr = bytearray(struct.pack('<4siifiiifi', b'IDSP', 1, 2, S * 0.7072, S, S, len(frames), 0.0, 0))
    for pixels in frames:
        spr += struct.pack('<5i', 0, -S // 2, S // 2, S, S) + pixels
    return record, bytes(spr), report


def read_record(raw):
    """The record as the engine reads it: {'frames', 'sprite', 'sprite_frames', 'side', 'parts': [{kind, flags,
    count, offset (map units), width, push, speed, speed_rand, life, life_rand, jitter, ramp, name, row}]}."""
    if raw[:4] != MAGIC or len(raw) < HEAD:
        raise ValueError('Not an actor effects record')
    version, count, frames, sprite_frames, side, _ = struct.unpack_from('<BBHHHI', raw, 4)
    if version != VERSION:
        raise ValueError('Actor effects record version %d' % version)
    if len(raw) != HEAD + count * (PART + frames):
        raise ValueError('Actor effects record of %d bytes, %d expected' % (len(raw), HEAD + count * (PART + frames)))
    out = {'frames': frames, 'sprite_frames': sprite_frames, 'side': side,
           'sprite': raw[16:16 + SPRITE_PATH].rstrip(b'\0').decode('ascii'), 'parts': []}
    for k in range(count):
        h = raw[HEAD + k * PART:HEAD + (k + 1) * PART]
        kind, flags, n = struct.unpack_from('<BBH', h, 0)
        off = [v / UNITS for v in struct.unpack_from('<3h', h, 4)]
        a, b, c, d = struct.unpack_from('<4H', h, 10)
        jitter = [v / UNITS for v in struct.unpack_from('<3H', h, 18)]
        part = {'kind': kind, 'flags': flags, 'count': n, 'offset': off,
                'name': h[PART - NAME:].rstrip(b'\0').decode('cp1252'),
                'row': raw[HEAD + count * PART + k * frames:HEAD + count * PART + (k + 1) * frames]}
        if kind == SPRITE:
            part.update(width=a / UNITS, push=b / UNITS)
        else:
            part.update(speed=a / UNITS, speed_rand=b / UNITS, life=c / 1000.0, life_rand=d / 1000.0, jitter=jitter,
                        ramp=[list(h[24 + 3 * i:27 + 3 * i]) for i in range(8)])
        out['parts'].append(part)
    return out


def read_sprite(raw):
    """(frames, side) of the sprite file, checked as the engine checks it (aw_actorfx.c): IDSP 1, every frame one
    single frame of SIDE x SIDE."""
    ident, version, kind = struct.unpack_from('<4sii', raw, 0)
    width, height, count = struct.unpack_from('<iii', raw, 16)
    if ident != b'IDSP' or version != 1 or kind != 2 or width != height:
        raise ValueError('Not an actor effects sprite')
    if len(raw) != IDSP_HEAD + count * (IDSP_FRAME + width * height):
        raise ValueError('Actor effects sprite of %d bytes' % len(raw))
    for k in range(count):
        t, _, _, w, h = struct.unpack_from('<5i', raw, IDSP_HEAD + k * (IDSP_FRAME + width * width))
        if t != 0 or w != width or h != width:
            raise ValueError('Actor effects sprite frame %d is not one %d x %d frame' % (k, width, width))
    return count, width


def bake(N, assets, palette, raw, times, model):
    """The effects of the model RAW (the animated model the table is made from) on table TIMES, for the skeletal
    model at game path MODEL: {'record': (path, bytes), 'sprite': (path, bytes), 'layout_word': str, 'parts': report,
    'lost': [...], 'bytes': {...}}, or None when the model has no effect parts."""
    parts, lost = model_parts(N, raw)
    if not parts:
        return None
    textures = {}
    for p in parts:
        if p['texture'] and p['texture'] not in textures:
            try:
                textures[p['texture']] = assets.texture(p['texture'])
            except Exception as error:  # noqa: BLE001 (a texture the data lacks: that part is refused below)
                raise ValueError('%s: texture %s: %s' % (p['name'], p['texture'], error))
    path = sprite_path(model)
    record, spr, report = build(parts, list(times), textures, bytes(palette), path)
    read_record(record)
    read_sprite(spr)
    return {'record': (record_path(model), record), 'sprite': (path, spr), 'layout_word': layout_word(model),
            'parts': report, 'lost': lost,
            'bytes': {'record': len(record), 'sprite': len(spr),
                      'sprite_frames': read_sprite(spr)[0], 'side': SIDE}}
