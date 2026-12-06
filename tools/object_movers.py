# SPDX-License-Identifier: GPL-3.0-only
"""Per-node movers for animated world objects (ENDGAME-CHAMBER-COLLAPSE-63, with DOOR-MOVERS-56: its track mode,
beside the hinge and slide modes of gates and trapdoors).

An animated world object of the original (the Heart Chamber's collapse: in_akulakhan00 and in_dagoth_bridge00) is a
model whose NODES carry keyframes in its own x-files (meshes/i/xin_akulakhan00.nif with xin_akulakhan00.kf; rule
from OpenMW file mwrender/objectanimation.cpp with animation.cpp addAnimSource: an object plays its own .kf, and
MWScript's PlayGroup starts a group of it, mwscript/animationextensions.cpp). The pieces are rigid: no skinning
(measured 2026-11-11 on both collapse models). Far too many
triangles for an alias actor (in_akulakhan00: 15,217 on its body node; an alias model takes 666 faces), so each
moving node becomes a mover: its pieces one placed store model, its motion a track of world transforms the engine
plays when the group starts. Measured 2026-11-11 on the original data: in_akulakhan00 has 14 movers over Death1
(26.6 s), the rope bridge one.

This module is the builder's half:
- moved_nodes(rig, group): the nodes a group moves (any point of the node more than MOVE_LIMIT game units off its
  start, or a turn over TURN_LIMIT degrees), each with how far;
- tracks(rig, group, nodes): each mover's transform per frame at RATE frames a second (position in game units,
  rotation as a unit quaternion), relative to the object's own origin;
- pack / unpack: the track record (format below), read by the engine with the room;
- budget(...): the sheet's numbers (resident bytes, frames, movers).

Track record 'AWTK' version 1 (AWMV is the saved games' mover block, aw_hinged_door.c), big-endian like the
animation tables (aw_skel.h), read by engine/aga/src/aw_track.c:
  4s magic, u16 version, u16 movers, u16 frames, u16 rate x 16, f32 position unit (game units per step),
  u16 sound keys, u16 0; per mover u16 node number (in the model's node order), u16 0, 32-byte NUL-padded node name;
  per sound key u16 frame, 30-byte NUL-padded sound id; then per mover per frame 7 x s16: x, y, z in position units,
  quaternion w, x, y, z x 32767. The last frame is held (OpenMW holds an object's last pose when a group ends).
"""
import struct

MAGIC = b'AWTK'
VERSION = 1
RATE = 8.0                  # frames a second (the animation tables' rate, skeletal_actor)
MOVE_LIMIT = 1.0            # game units (4 are one Quake unit), as creature_tables.DRIFT_LIMIT
TURN_LIMIT = 0.5            # degrees
NAME = 32
SOUND = 30
MAX_MOVERS = 64
Q = 32767.0


def group_window(rig, group):
    """(source index, start, stop) of GROUP's 'start' and 'stop' text keys in the newest source that has them."""
    for si in range(len(rig.sources) - 1, -1, -1):
        ev = rig.sources[si]['events']
        a, b = '%s: start' % group, '%s: stop' % group
        if a in ev and b in ev and ev[b] > ev[a]:
            return si, float(ev[a]), float(ev[b])
    raise ValueError('%s: no %s group in its keyframe files' % (rig.model, group))


def sample_times(start, stop, rate=RATE):
    n = int(round((stop - start) * rate)) + 1
    return [start + i / rate for i in range(max(2, n))]


def _worlds(rig, si, times):
    import numpy as np
    return np.array([rig.worlds(si, float(t)) for t in times])


def moved_nodes(rig, group, rate=RATE, move_limit=MOVE_LIMIT, turn_limit=TURN_LIMIT, ride=True, riders=None):
    """[{node, name, move, turn}] of the named nodes GROUP moves, in node order: move = the farthest the node's
    origin gets from its start pose (game units), turn = the largest rotation from it (degrees). RIDE: a moved node
    rigid on its nearest moved ancestor is no mover of its own (appended to RIDERS with 'rides')."""
    import numpy as np
    si, a, b = group_window(rig, group)
    worlds = _worlds(rig, si, sample_times(a, b, rate))
    out = []
    for i, node in enumerate(rig.nodes):
        name = node[0]
        if not name:
            continue
        p = worlds[:, i, 3, :3]
        move = float(np.linalg.norm(p - p[0], axis=1).max())
        r = worlds[:, i, :3, :3]
        cos = [(np.trace(r[0].T @ r[k]) - 1) / 2 for k in range(len(r))]
        turn = float(np.degrees(np.arccos(np.clip(min(cos), -1, 1))))
        if move > move_limit or turn > turn_limit:
            out.append({'node': i, 'name': name, 'move': round(move, 2), 'turn': round(turn, 2)})
    if not ride:
        return out
    # a moved node that keeps its pose on its nearest moved ancestor rides it (one mover, one track: the limbs'
    # geometry nodes and the blight emitters of in_akulakhan00), measured like creature_tables.merge_plan
    moved = {n['node'] for n in out}
    kept = []
    for n in out:
        p = rig.nodes[n['node']][1]
        while p >= 0 and p not in moved:
            p = rig.nodes[p][1]
        if p >= 0:
            rel = worlds[:, n['node']] @ np.linalg.inv(worlds[:, p])
            drift = float(np.linalg.norm(rel[:, 3, :3] - rel[0, 3, :3], axis=1).max())
            cos = [(np.trace(rel[0, :3, :3].T @ rel[k, :3, :3]) - 1) / 2 for k in range(len(rel))]
            turn = float(np.degrees(np.arccos(np.clip(min(cos), -1, 1))))
            if drift <= move_limit and turn <= turn_limit:
                n['rides'] = rig.nodes[p][0]
                if riders is not None:
                    riders.append(n)
                continue
        kept.append(n)
    return kept


def quaternion(m):
    """(w, x, y, z) of a 3x3 rotation in row-vector form (p' = p @ m), as a unit quaternion with w >= 0."""
    import numpy as np
    r = np.asarray(m, float).T              # column form
    t = r[0, 0] + r[1, 1] + r[2, 2]
    if t > 0:
        s = (t + 1.0) ** .5 * 2
        q = [s / 4, (r[2, 1] - r[1, 2]) / s, (r[0, 2] - r[2, 0]) / s, (r[1, 0] - r[0, 1]) / s]
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = (1.0 + r[0, 0] - r[1, 1] - r[2, 2]) ** .5 * 2
        q = [(r[2, 1] - r[1, 2]) / s, s / 4, (r[0, 1] + r[1, 0]) / s, (r[0, 2] + r[2, 0]) / s]
    elif r[1, 1] > r[2, 2]:
        s = (1.0 + r[1, 1] - r[0, 0] - r[2, 2]) ** .5 * 2
        q = [(r[0, 2] - r[2, 0]) / s, (r[0, 1] + r[1, 0]) / s, s / 4, (r[1, 2] + r[2, 1]) / s]
    else:
        s = (1.0 + r[2, 2] - r[0, 0] - r[1, 1]) ** .5 * 2
        q = [(r[1, 0] - r[0, 1]) / s, (r[0, 2] + r[2, 0]) / s, (r[1, 2] + r[2, 1]) / s, s / 4]
    q = np.array(q) / np.linalg.norm(q)
    return q if q[0] >= 0 else -q


def tracks(rig, group, nodes, rate=RATE):
    """{node number: [(x, y, z, qw, qx, qy, qz)] per frame}: each node's world transform over GROUP."""
    si, a, b = group_window(rig, group)
    worlds = _worlds(rig, si, sample_times(a, b, rate))
    return {n['node']: [tuple(float(v) for v in w[n['node'], 3, :3]) + tuple(float(v) for v in
                        quaternion(w[n['node'], :3, :3])) for w in worlds] for n in nodes}


def sound_keys(rig, group, rate=RATE):
    """[(frame, sound id)] of the 'sound: X' text keys inside GROUP (the collapse's endboom1-4, the bridge's
    ropebridge), on the track's frames."""
    si, a, b = group_window(rig, group)
    out = []
    for t, line in rig.sources[si]['keys']:
        if line.startswith('sound:') and a <= t <= b:
            out.append((int(round((t - a) * rate)), line.split(':', 1)[1].strip()))
    return out


def pack(names, track, rate=RATE, sounds=()):
    """The track record of TRACK ({node number: frames}); NAMES {node number: node name}."""
    order = sorted(track)
    if not order or len(order) > MAX_MOVERS:
        raise ValueError('%d movers: 1 to %d' % (len(order), MAX_MOVERS))
    frames = len(track[order[0]])
    if any(len(track[n]) != frames for n in order) or not 2 <= frames <= 0xFFFF:
        raise ValueError('every mover needs the same number of frames (2 to 65535)')
    reach = max(abs(v) for n in order for f in track[n] for v in f[:3]) or 1.0
    unit = reach / 32000.0
    out = bytearray(MAGIC + struct.pack('>HHHHfHH', VERSION, len(order), frames, int(round(rate * 16)), unit,
                                        len(sounds), 0))
    for n in order:
        raw = names[n].encode('cp1252')
        if len(raw) >= NAME:
            raise ValueError('node name too long: %r' % names[n])
        out += struct.pack('>HH', n, 0) + raw.ljust(NAME, b'\0')
    for frame, sound in sounds:
        raw = sound.encode('cp1252')
        if len(raw) >= SOUND or not 0 <= frame < frames:
            raise ValueError('bad sound key %r at %d' % (sound, frame))
        out += struct.pack('>H', frame) + raw.ljust(SOUND, b'\0')
    for n in order:
        for f in track[n]:
            out += struct.pack('>7h', *[int(round(v / unit)) for v in f[:3]],
                               *[max(-32767, min(32767, int(round(v * Q)))) for v in f[3:]])
    return bytes(out)


def unpack(data):
    """{'rate', 'unit', 'names': {node: name}, 'sounds': [(frame, id)], 'track': {node: [(x, y, z, qw, qx, qy, qz)]}}."""
    if data[:4] != MAGIC:
        raise ValueError('Not a mover track record')
    version, movers, frames, rate16, unit, nsounds, _ = struct.unpack_from('>HHHHfHH', data, 4)
    if version != VERSION:
        raise ValueError('Mover track version %d' % version)
    at = 4 + struct.calcsize('>HHHHfHH')
    names = {}
    order = []
    for _ in range(movers):
        n = struct.unpack_from('>H', data, at)[0]
        names[n] = data[at + 4:at + 4 + NAME].rstrip(b'\0').decode('cp1252')
        order.append(n)
        at += 4 + NAME
    sounds = []
    for _ in range(nsounds):
        frame = struct.unpack_from('>H', data, at)[0]
        sounds.append((frame, data[at + 2:at + 2 + SOUND].rstrip(b'\0').decode('cp1252')))
        at += 2 + SOUND
    track = {}
    for n in order:
        rows = []
        for _ in range(frames):
            v = struct.unpack_from('>7h', data, at)
            rows.append(tuple(x * unit for x in v[:3]) + tuple(x / Q for x in v[3:]))
            at += 14
        track[n] = rows
    if at != len(data):
        raise ValueError('Mover track record: %d bytes left over' % (len(data) - at))
    return {'rate': rate16 / 16.0, 'unit': unit, 'names': names, 'sounds': sounds, 'track': track}


def budget(data, movers, triangles=None):
    """The budget sheet's numbers of one object's movers: resident bytes (the record, read with the room and freed
    with it), frames, seconds, transforms a frame while it plays, triangles that move."""
    info = unpack(data)
    frames = len(next(iter(info['track'].values())))
    return {'record_bytes': len(data), 'movers': len(movers), 'frames': frames,
            'seconds': round((frames - 1) / info['rate'], 2), 'transforms_per_frame': len(movers),
            'moving_triangles': triangles, 'bytes_per_mover_frame': 14}


def _matrix(f):
    """The row-vector 4x4 of a track frame (x, y, z, qw, qx, qy, qz)."""
    import numpy as np
    w, x, y, z = f[3:]
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                  [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                  [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r.T                          # row-vector form
    m[3, :3] = f[:3]
    return m


def delta_tracks(track, rest=None):
    """{node: frames} of each mover's motion against its rest, in the object's own space: D_t = inv(R) @ W_t (row
    vectors: a drawn point p moves to p @ D_t), written as (x, y, z, qw, qx, qy, qz). REST {node:
    row-vector 4x4}: the pose the room draws the piece in (the plain model's node, rest_worlds); None: the track's first
    frame. The engine turns and moves each piece's placement by D_t about the object's origin (aw_track.c
    AW_TrackPose)."""
    import numpy as np
    out = {}
    for n, frames in track.items():
        base = np.asarray(rest[n], float) if rest is not None else _matrix(frames[0])
        inv0 = np.linalg.inv(base)
        rows = []
        for f in frames:
            d = inv0 @ _matrix(f)
            rows.append(tuple(float(v) for v in d[3, :3]) + tuple(float(v) for v in quaternion(d[:3, :3])))
        out[n] = rows
    return out


def rest_worlds(N, raw):
    """[(name lower case, row-vector 4x4 world)] of a NIF's NiNodes at rest, depth first (creature_pose.CreatureRig's
    node order, the order prepare_scenery.model_geometry places the pieces in)."""
    import io
    import numpy as np
    d = N.Data()
    d.read(io.BytesIO(raw))
    out = []

    def visit(node, parent):
        if not isinstance(node, N.NiAVObject):
            return
        world = parent
        if isinstance(node, N.NiNode):
            world = np.array(node.get_transform().as_list()) @ parent
            out.append((node.name.decode('cp1252').casefold(), world))
        for child in getattr(node, 'children', []) or []:
            if child is not None:
                visit(child, world)
    for root in d.roots:
        visit(root, np.eye(4))
    return out


def shape_chains(N, raw):
    """{shape path: [(node number, name lower case) from the root down]} of every NiTriShape of a NIF, the paths
    written the way prepare_scenery.model_geometry writes a material's source_shape_path (root[i]/children[j]/...);
    node numbers count the NiNodes depth first, as creature_pose.CreatureRig.nodes does (the chamber's model repeats
    the name __ndl_multimtl_node on every limb, so a name alone does not say which node)."""
    import io
    d = N.Data()
    d.read(io.BytesIO(raw))
    out = {}
    count = [0]

    def visit(node, path, chain):
        if not isinstance(node, N.NiAVObject):
            return
        if isinstance(node, N.NiTriShape):
            out[path] = list(chain)
            return
        if isinstance(node, N.NiNode):
            chain = chain + [(count[0], node.name.decode('cp1252').casefold())]
            count[0] += 1
        for k, child in enumerate(getattr(node, 'children', []) or []):
            if child is not None:
                visit(child, path + '/children[' + str(k) + ']', chain)
    for i, root in enumerate(d.roots):
        visit(root, 'root[' + str(i) + ']', [])
    return out


def material_movers(materials, chains, movers, riders=()):
    """[mover node number or None] per material: the deepest node on the shape's chain that is a mover, or a rider
    (then the mover it rides); None for a still piece. MOVERS / RIDERS: moved_nodes' rows (by node number); a rider's
    mover is its nearest mover ancestor on the chain. Each chain entry's name must be the rows' name for that number
    (the rig and the file read the same way), else ValueError; a material whose shape the file does not have is
    refused too (a piece nobody could place)."""
    by_node = {n['node']: n['name'] for n in list(movers) + list(riders)}
    moving = {n['node'] for n in movers}
    riding = {r['node'] for r in riders}
    out = []
    for m in materials:
        if m.get('source_shape_path') not in chains:
            raise ValueError('material of shape %r: no such shape in the file' % m.get('source_shape_path'))
        chain = chains[m['source_shape_path']]
        for number, name in chain:
            if number in by_node and by_node[number] != name:
                raise ValueError('node %d is %r in the file, %r in the rig' % (number, name, by_node[number]))
        owner = None
        for k in range(len(chain) - 1, -1, -1):
            number = chain[k][0]
            if number in moving:
                owner = number
                break
            if number in riding:
                owner = next((c for c, _ in reversed(chain[:k]) if c in moving), None)
                break
        out.append(owner)
    return out


def split_packet(packet, owners):
    """{owner: (geometry packet, [material numbers of the source kept, in order])} of one model's geometry packet
    (mwad.scene), its faces grouped by their material's owner (material_movers; None = the still pieces). Each part
    keeps only its own vertices and materials, renumbered; the positions are unchanged (the rest pose the room draws).
    Nothing is reduced: every face of the source is in exactly one part."""
    from mwad.scene import pack_geometry, unpack_geometry
    vertices, faces, count = unpack_geometry(packet)
    if len(owners) != count:
        raise ValueError('%d materials, %d owners' % (count, len(owners)))
    groups = {}
    for f in faces:
        groups.setdefault(owners[f[3]], []).append(f)
    out = {}
    for owner, fs in groups.items():
        mats = sorted({f[3] for f in fs})
        mat_at = {m: i for i, m in enumerate(mats)}
        used = sorted({i for f in fs for i in f[:3]})
        at = {v: i for i, v in enumerate(used)}
        out[owner] = (pack_geometry([vertices[v] for v in used],
                                    [[at[f[0]], at[f[1]], at[f[2]], mat_at[f[3]]] for f in fs], len(mats)), mats)
    return out


from pathlib import Path as _Path  # noqa: E402

CONFIG = _Path(__file__).resolve().parents[1] / 'config/object-movers.json'
# A mover part's placement number: MOVER_BASE + its number in the room, in the source-reference range of
# chim.cut.SOURCE_MASK (Morrowind reference numbers stay far below it), so a part over the image budget can still be
# tiled (chim.cut.piece_ref) and every check that maps a piece to its source finds the part.
MOVER_BASE = 0xF00000
STILL = 0xFFFF                 # a row's mover number for the object's still part
SCALE = 0.25                   # Morrowind units to the room's units (chim.interior SCALE)
ROW = struct.Struct('>IIHH')   # part placement number, object reference, mover number (STILL), flags
SOLID = 1                      # a row's flag: the part collides with its own faces, which turn and move with it
TRACK_MAX = 262144             # the engine reads a room's track file up to this size (chim_room.c)


def listed(path=CONFIG):
    """{mesh (lower case, forward slashes, no 'meshes/'): {'group', 'sounds', 'reason'}} of config/object-movers.json
    ('sounds': the SOUN ids of the group's sound keys, a list, empty when it has none)."""
    import json
    data = json.loads(_Path(path).read_text(encoding='utf-8'))
    if data.get('format') != 1:
        raise ValueError('Unknown object movers list format: %s' % path)
    out = {}
    for mesh, row in data['objects'].items():
        if not row.get('group') or not row.get('reason'):
            raise ValueError('%s: an object needs its group and a reason' % mesh)
        if not isinstance(row.get('sounds'), list) or not all(isinstance(s, str) and s for s in row['sounds']):
            raise ValueError('%s: an object needs its list of sound ids (empty when its group has no sound key)' % mesh)
        out[mesh_key(mesh)] = row
    return out


def check_sounds(mesh, keys, sounds):
    """Refuses a listed object whose 'sounds' differ from its group's sound keys KEYS [(frame, id)]."""
    found = sorted({s.casefold() for _, s in keys})
    listed_ids = sorted({s.casefold() for s in sounds})
    if found != listed_ids:
        raise ValueError('%s: its sound keys are %s, config/object-movers.json lists %s' % (mesh, found, listed_ids))


def mesh_key(source):
    key = str(source).replace('\\', '/').casefold()
    return key[len('meshes/'):] if key.startswith('meshes/') else key


def rest_offsets(rest, track):
    """{node: (distance, degrees)} between each mover's rest in the drawn model and the group's first frame: how far
    the drawn pose is from where the group starts (0 when the plain model is the group's first pose)."""
    import numpy as np
    out = {}
    for n, frames in track.items():
        first = _matrix(frames[0])
        r = np.asarray(rest[n], float)
        cos = (np.trace(r[:3, :3].T @ first[:3, :3]) - 1) / 2
        out[n] = (round(float(np.linalg.norm(r[3, :3] - first[3, :3])), 3),
                  round(float(np.degrees(np.arccos(np.clip(cos, -1, 1)))), 3))
    return out


def plan_of(N, read, mesh, group, sounds=None):
    """One listed object's plan: its movers and riders (moved_nodes) on the animated model, the plain model's shape
    chains (the room draws the plain model), each mover's motion against the plain model's rest (delta_tracks) packed
    in room units (positions x SCALE) with the group's sound keys, and how far the drawn rest is from the group's first
    frame. The two models must have the same nodes in the same order (refused otherwise); SOUNDS (the listed ids, None:
    not checked) must be the group's sound keys (check_sounds)."""
    import creature_pose
    rig = creature_pose.CreatureRig(N, read, 'meshes/' + mesh, False)
    riders = []
    nodes = moved_nodes(rig, group, riders=riders)
    if not nodes:
        raise ValueError('%s: %s moves no node' % (mesh, group))
    plain = read('meshes/' + mesh)
    rest = rest_worlds(N, plain)
    if [name for name, _ in rest] != [n[0] for n in rig.nodes]:
        raise ValueError('%s: the plain and the animated model do not have the same nodes' % mesh)
    track = tracks(rig, group, nodes)
    rest_of = {n['node']: rest[n['node']][1] for n in nodes}
    delta = delta_tracks(track, rest_of)
    scaled = {n: [tuple(v * SCALE for v in f[:3]) + tuple(f[3:]) for f in frames] for n, frames in delta.items()}
    keys = sound_keys(rig, group)
    if sounds is not None:
        check_sounds(mesh, keys, sounds)
    record = pack({n['node']: n['name'] for n in nodes}, scaled, RATE, keys)
    return {'group': group, 'movers': nodes, 'riders': riders, 'record': record,
            'chains': shape_chains(N, plain), 'rest_offsets': rest_offsets(rest_of, track),
            'window': list(group_window(rig, group))}


def room_plan(data_files, objects=None):
    """{mesh key: plan_of} of every listed object (config/object-movers.json), read once from the game data for the
    whole stage."""
    from mwad.audit import BSA
    from mwad.paths import child_ci
    from npc_geometry import Assets
    from prepare_scenery import nif_reader
    assets = Assets(_Path(data_files), BSA(child_ci(_Path(data_files), 'Morrowind.bsa')))
    N = nif_reader()
    return {mesh: plan_of(N, assets.read, mesh, row['group'], row.get('sounds'))
            for mesh, row in sorted((objects if objects is not None else listed()).items())}


def scaled_record(record, scale):
    """RECORD with every position times SCALE (a placement drawn at another scale moves its pieces as far)."""
    if abs(scale - 1.0) < 1e-9:
        return record
    info = unpack(record)
    track = {n: [tuple(v * scale for v in f[:3]) + tuple(f[3:]) for f in frames] for n, frames in info['track'].items()}
    return pack(info['names'], track, info['rate'], info['sounds'])


def cut_room(models, selected, archive, out_archive, plan):
    """The listed objects of one room cut into their mover parts: (selected references, rows, report). MODELS (the
    scenery index's model list) gets one record per part, its geometry appended to OUT_ARCHIVE (a copy of the room's
    ARCHIVE, so a part's textures and the still part's authored collision stay at their offsets); each placement of a
    listed object becomes one placement per part at the same spot (number MOVER_BASE + k, 'mover_of' its object).

    Every part is its nodes' own faces, unreduced: the parts together hold exactly the source's faces (the report's
    'source_triangles' and 'triangles' per part, checked equal here).

    Collision, as the original: a model with an authored collision (RootCollisionNode) collides only with it, and the
    group does not move it (moved_nodes: it rides no mover), so the still part keeps it and the moving parts are
    nonsolid; a model without one collides with its drawn faces, which move with their nodes (OpenMW animates such
    shapes), so every part keeps its own faces as its collision (its row's flag SOLID) and the engine turns and moves it
    with the part (chim_room.c TurnPlace, ShiftPlace); a model the original makes nonsolid (an NC marker) stays so in
    every part. A model with an authored collision and no still part is refused. Rows: one (placement number, object
    reference, mover, flags) per part for the room's track file. Nothing listed in the room: (selected, [], {}) and no
    archive written."""
    import hashlib
    import shutil
    from mwad.scene import read_asset, unpack_geometry
    import numpy as np
    hits = [r for r in selected if mesh_key(models[r['model_index']]['source']) in plan]
    if not hits:
        return selected, [], {}
    shutil.copyfile(archive, out_archive)
    rows, report, parts_of, k = [], {}, {}, 0
    with open(archive, 'rb') as src, open(out_archive, 'ab') as dst:
        def put(raw):
            pad = (-dst.tell()) % 512
            dst.write(bytes(pad))
            offset = dst.tell()
            dst.write(raw)
            return {'offset': offset, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        for mi in sorted({r['model_index'] for r in hits}):
            model = models[mi]
            p = plan[mesh_key(model['source'])]
            owners = material_movers(model['materials'], p['chains'], p['movers'], p['riders'])
            authored = bool(model.get('collision'))
            if authored and None not in owners:
                raise ValueError('%s: an authored collision and no still part to keep it' % model['source'])
            nonsolid = (model.get('source_collision') or {}).get('mode') == 'nonsolid'
            order = {n['node']: i for i, n in enumerate(sorted(p['movers'], key=lambda n: n['node']))}
            names = {n['node']: n['name'] for n in p['movers']}
            source_packet = read_asset(src, model)
            source_v, source_f, _ = unpack_geometry(source_packet)
            made, rows_report = [], []
            for owner, (packet, mats) in sorted(split_packet(source_packet, owners).items(),
                                                key=lambda kv: (kv[0] is not None, kv[0] or 0)):
                v, f, _ = unpack_geometry(packet)
                pts = np.array(v)[:, :3]
                materials = [dict(model['materials'][m]) for m in mats]
                rec = dict(model, source='%s#%s' % (model['source'], 'still' if owner is None else owner),
                           vertices=len(v), triangles=len(f), bounds=[pts.min(0).tolist(), pts.max(0).tolist()],
                           materials=materials, textures=sorted({m['texture_index'] for m in materials
                                                                 if m.get('texture_index') is not None}),
                           _archive=str(out_archive), _mover_part=True, **put(packet))
                if owner is not None and authored:
                    rec['collision'] = None
                    rec['source_collision'] = dict(model.get('source_collision') or {}, mode='nonsolid')
                # the model's flames once: on the still part (they stay where they stand), else on the first part
                rec['flames'] = list(model.get('flames') or ()) if not made else []
                models.append(rec)
                own = not authored and not nonsolid
                made.append((len(models) - 1, STILL if owner is None else order[owner], SOLID if own else 0))
                rows_report.append({'part': 'still' if owner is None else '%d %s' % (owner, names[owner]),
                                    'triangles': len(f), 'vertices': len(v),
                                    'collision': ('authored' if authored and owner is None else
                                                  'own faces' if own else 'none')})
            if sum(r['triangles'] for r in rows_report) != len(source_f):
                raise ValueError('%s: the parts hold %d faces, the source %d' % (
                    model['source'], sum(r['triangles'] for r in rows_report), len(source_f)))
            parts_of[mi] = made
            report[model['source']] = {'parts': rows_report, 'source_triangles': len(source_f),
                                       'source_vertices': len(source_v), 'collision': 'authored' if authored
                                       else 'none' if nonsolid else 'drawn faces', 'rest_offsets': {
                                           str(n): v for n, v in p.get('rest_offsets', {}).items()}}
    out = []
    for r in selected:
        if r['model_index'] not in parts_of:
            out.append(r)
            continue
        for part_mi, mover, flags in parts_of[r['model_index']]:
            number = MOVER_BASE + k
            k += 1
            if number > 0xFFFFFF:
                raise ValueError('too many mover parts in one room')
            out.append(dict(r, model_index=part_mi, number=number, mover_of=r['number']))
            rows.append((number, r['number'], mover, flags))
    return out, rows, report


def room_track_file(records, rows):
    """The room's track file (rooms/<room>.awt): 'AWRT', u16 1, u16 0, u32 rows, then ROW per part (sorted by placement
    number: u32 placement number, u32 object reference, u16 mover or STILL, u16 flags), then u32 objects and per object
    reference its AWTK record: u32 object reference, u32 record bytes, the record (padded to 4). RECORDS {object
    reference: AWTK bytes}; ROWS (number, reference, mover, flags)."""
    rows = sorted(rows)
    out = bytearray(b'AWRT' + struct.pack('>HHI', 1, 0, len(rows)))
    for number, ref, mover, flags in rows:
        out += ROW.pack(number, ref, mover, flags)
    objects = sorted(records.items())
    out += struct.pack('>I', len(objects))
    for ref, record in objects:
        out += struct.pack('>II', ref, len(record)) + record + bytes(-len(record) % 4)
    if len(out) > TRACK_MAX:
        raise ValueError('room track file of %d bytes: the engine reads at most %d' % (len(out), TRACK_MAX))
    return bytes(out)


def read_room_track_file(data):
    """{'rows': [(part number, object reference, mover, flags)], 'records': {object reference: AWTK bytes}}
    (room_track_file's inverse)."""
    if data[:4] != b'AWRT' or struct.unpack_from('>H', data, 4)[0] != 1:
        raise ValueError('Not a room track file')
    n = struct.unpack_from('>I', data, 8)[0]
    at = 12
    rows = []
    for _ in range(n):
        rows.append(ROW.unpack_from(data, at))
        at += ROW.size
    objects = struct.unpack_from('>I', data, at)[0]
    at += 4
    records = {}
    for _ in range(objects):
        ref, size = struct.unpack_from('>II', data, at)
        at += 8
        records[ref] = data[at:at + size]
        unpack(records[ref])
        at += size + (-size % 4)
    if at != len(data):
        raise ValueError('Room track file: %d bytes left over' % (len(data) - at))
    return {'rows': rows, 'records': records}


def measure(N, read, mesh, group='death1', rate=RATE):
    """(record bytes, report) of one animated object mesh: its movers for GROUP, the record and the budget."""
    import creature_pose
    rig = creature_pose.CreatureRig(N, read, mesh, False)
    riders = []
    nodes = moved_nodes(rig, group, rate, riders=riders)
    if not nodes:
        raise ValueError('%s: %s moves no node' % (mesh, group))
    track = tracks(rig, group, nodes, rate)
    sounds = sound_keys(rig, group, rate)
    data = pack({n['node']: n['name'] for n in nodes}, track, rate, sounds)
    return data, {'mesh': mesh, 'model': rig.model, 'group': group, 'window': list(group_window(rig, group)),
                  'movers': nodes, 'riders': riders, 'sounds': sounds, 'budget': budget(data, nodes)}


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-files', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True, help='a folder: movers.json and one .awv per mesh')
    p.add_argument('--group', default='death1')
    p.add_argument('meshes', nargs='+')
    a = p.parse_args(argv)
    from mwad.audit import BSA, normpath
    from mwad.paths import child_ci
    from npc_geometry import Assets
    from prepare_scenery import nif_reader
    assets = Assets(a.data_files, BSA(child_ci(a.data_files, 'Morrowind.bsa')))
    a.out.mkdir(parents=True, exist_ok=True)
    doc = {}
    for i, mesh in enumerate(a.meshes, 1):
        print('=== PHASE %d/%d: %s ===' % (i, len(a.meshes), mesh), flush=True)
        data, rep = measure(nif_reader(), assets.read, normpath(mesh), a.group)
        name = Path(mesh).stem.casefold() + '.awv'
        (a.out / name).write_bytes(data)
        doc[mesh] = dict(rep, record=name)
        print('Movers: %s: %d movers, %d bytes' % (mesh, len(rep['movers']), len(data)), flush=True)
    (a.out / 'movers.json').write_text(json.dumps(doc, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    import sys
    from pathlib import Path as _P
    _root = _P(__file__).resolve().parents[1]
    for _p in (_root / 'tools', _root / 'src'):
        while str(_p) in sys.path:
            sys.path.remove(str(_p))
        sys.path.insert(0, str(_p))
    main()
