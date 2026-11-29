# SPDX-License-Identifier: GPL-3.0-only
"""Each creature's own box: the 'Bounding Box' node of its model (CREATURE-RACER-BODY-ABOVE-POSITION-69,
CREATURE-BOX-NOT-OWN-MODEL-69).

The original gives a creature the box of its own model, never a person's (rules from OpenMW 0.53, read, not copied):
components/nifbullet/bulletnifloader.cpp findBoundingBox (lines 85-108) takes the first node named "Bounding Box"
(depth first, any case) and, when its bounding volume is a box with every extent above zero, that box's centre and half
extents as stored; apps/openmw/mwphysics/physicssystem.cpp addActor (555-568) reads it from the animated model
(meshes/r/x<name>.nif, components/misc/resourcehelpers.cpp correctActorModelPath) and falls back to the record's own
model when that has none; apps/openmw/mwphysics/actor.cpp (28-29, 175-201, 250-262) puts it at the actor's position plus
its centre, scaled by the reference's and the record's scale. The player's melee contact reaches from the target's
position up to twice that box's half height (apps/openmw/mwmechanics/combat.cpp getHitContact 735-749, the "cliff
racer" case), and the focus is a ray against the drawn shapes (apps/openmw/mwworld/worldimp.cpp getFocusObject
1712-1740), which that box encloses.

Every actor of this game stood in the person box (world.qc aw_npc_floor: 0 .. 33.25 map units), creatures included.
The cliff racer's model is drawn as the original draws it, its body 195 to 302 game units (5 to 95 per cent of its
vertices) above its root in the idle pose, 49 to 75 map units; its own box runs from 144 to 439 game units, 36 to 110
map units. So the focus and the aim named it under its body where nothing is drawn, and a swing at the drawn body
could not connect (its head line was the person box's top).

This module reads every living creature record's box from the game data and writes the table the engine looks a
creature up in by its record id (aw_source_id): id1/progs/creature_boxes.dat (a binary file of an extension the image
step's palette overlay passes as holding no pixels, tools/sky_palette_overlay.py OPAQUE). Written by the actor library stage
beside the creature bake, outside its units (as tools/creature_held_tags.py writes the item tags): no creature model or
table is baked again for it. The engine (engine/aga/src/aw_actor_clip.c, the second part) uses the box for a creature's
aim box and its melee contact height; collision keeps its box (CREATURE-BOX-NOT-OWN-MODEL-69 keeps the widths and the rotating box).

The format (little-endian): 'AWCB', uint32 version 1, uint32 rows, then per row, sorted by the key: uint32 key (the
32-bit FNV-1a hash of the record id in lower case, the engine's AW_CreatureBoxKey), int16 centre x y z and half extents
x y z in sixteenths of a map unit (map units = game units x 0.25, the creature models' scale; tools/creature_tables.py).
Two record ids of one key are refused. A record whose models have no usable box is left out (it keeps the person box)
and listed with the reason. The record's own scale is not applied: the game draws a creature at its reference's scale
only (CREATURE-SCALE-NOT-HELD-66); the engine scales the box as it draws the model (aw_scale)."""
import io
import struct
from pathlib import Path

MAGIC = b'AWCB'
VERSION = 1
FILE = 'progs/creature_boxes.dat'
MODEL_SCALE = 0.25          # game units to map units (the creature models' scale)
FIXED = 16                  # sixteenths of a map unit
LIMIT = 32767


def key(ident):
    """The 32-bit FNV-1a hash of the record id in lower case (bytes as cp1252): the engine's AW_CreatureBoxKey."""
    h = 0x811C9DC5
    for b in ident.casefold().encode('cp1252', errors='replace'):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def nif_box(N, raw):
    """((cx, cy, cz), (hx, hy, hz)) in game units of the first node named 'Bounding Box' of the NIF bytes RAW, depth
    first through the NiNodes as findBoundingBox walks them; None when there is none, 'invalid' when the first one has
    no box with every extent above zero (the original warns and keeps no box)."""
    d = N.Data()
    d.read(io.BytesIO(raw))

    def find(node):
        if not isinstance(node, N.NiAVObject):
            return None
        if node.name.decode('cp1252', 'replace').casefold() == 'bounding box':
            bb = getattr(node, 'bounding_box', None)
            if not getattr(node, 'has_bounding_box', False) or bb is None or getattr(bb, 'unknown_int', 1) != 1:
                return 'invalid'
            half = tuple(float(v) for v in bb.radius.as_list())
            if not all(h > 0 for h in half):
                return 'invalid'
            return tuple(float(v) for v in bb.translation.as_list()), half
        if isinstance(node, N.NiNode):
            for child in getattr(node, 'children', []) or []:
                if child is not None:
                    found = find(child)
                    if found is not None:
                        return found
        return None
    for root in d.roots:
        found = find(root)
        if found is not None:
            return found
    return None


def mesh_box(N, read, mesh):
    """(box, source model) of a creature mesh: the animated model's box (creature_pose.actor_files, as OpenMW's
    correctActorModelPath), else the mesh's own; (None, why) when neither has a usable one."""
    from creature_pose import actor_files
    from mwad.audit import normpath
    model, _kf = actor_files(read, mesh)
    plain = normpath(mesh if mesh.startswith('meshes/') else 'meshes/' + mesh)
    why = []
    for path in dict.fromkeys((model, plain)):
        try:
            box = nif_box(N, read(path))
        except Exception as error:  # noqa: BLE001 (reported per mesh)
            why.append('%s: %s' % (path, type(error).__name__))
            continue
        if isinstance(box, tuple):
            return box, path
        why.append('%s: %s' % (path, 'an invalid Bounding Box' if box == 'invalid' else 'no Bounding Box'))
    return None, '; '.join(why)


def _mesh_task(task):
    """Worker (module level for the process pool): (data, mesh) -> (mesh, box or None, source or why)."""
    data, mesh = task
    import creature_library
    from prepare_scenery import nif_reader
    assets = creature_library.layered_assets(data)
    box, source = mesh_box(nif_reader(), assets.read, mesh)
    return mesh, box, source


def boxes(data, planned, jobs=1):
    """{mesh: (box, source)} and {mesh: why} of the meshes of every living creature record of PLANNED
    (creature_library.plan), read side by side in JOBS processes (the stage's own share)."""
    meshes = sorted({b['mesh'] for b in planned['bases'].values() if b.get('mesh') and not b.get('dead')})
    tasks = [(str(data), m) for m in meshes]
    if jobs > 1 and len(tasks) > 1:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=min(jobs, len(tasks))) as pool:
            results = list(pool.map(_mesh_task, tasks))
    else:
        results = [_mesh_task(t) for t in tasks]
    found, left = {}, {}
    for mesh, box, source in results:
        if box is None:
            left[mesh] = source
        else:
            found[mesh] = (box, source)
    return found, left


def fixed(value):
    v = int(round(value * MODEL_SCALE * FIXED))
    if not -LIMIT <= v <= LIMIT:
        raise ValueError('A creature box value out of range: %.1f game units' % value)
    return v


def table(planned, found):
    """(bytes, rows {record id: (centre, half) in map units}) of the table: every living record whose mesh has a box."""
    rows, keys = {}, {}
    for ident, base in sorted(planned['bases'].items()):
        if base.get('dead') or base.get('mesh') not in found:
            continue
        (centre, half), _source = found[base['mesh']]
        k = key(ident)
        if k in keys and keys[k] != ident:
            raise ValueError('Two creature records share the box key %08x: %s and %s' % (k, keys[k], ident))
        keys[k] = ident
        rows[ident] = (tuple(fixed(c) for c in centre), tuple(fixed(h) for h in half))
    body = b''.join(struct.pack('<I6h', k, *rows[keys[k]][0], *rows[keys[k]][1]) for k in sorted(keys))
    out = MAGIC + struct.pack('<II', VERSION, len(keys)) + body
    return out, {i: (tuple(c / FIXED for c in r[0]), tuple(h / FIXED for h in r[1])) for i, r in rows.items()}


def read_table(raw):
    """{key: ((cx, cy, cz), (hx, hy, hz))} in map units of a table's bytes (for checks and tests)."""
    if raw[:4] != MAGIC:
        raise ValueError('Not a creature box table')
    version, count = struct.unpack_from('<II', raw, 4)
    if version != VERSION or len(raw) != 12 + 16 * count:
        raise ValueError('A creature box table of another version or size')
    out = {}
    for i in range(count):
        k, cx, cy, cz, hx, hy, hz = struct.unpack_from('<I6h', raw, 12 + 16 * i)
        out[k] = ((cx / FIXED, cy / FIXED, cz / FIXED), (hx / FIXED, hy / FIXED, hz / FIXED))
    return out


def write(data, planned, out_id1, jobs=1):
    """Write OUT_ID1/progs/creature_boxes.dat; returns (rows {record id: box}, {mesh: why it has none})."""
    found, left = boxes(data, planned, jobs)
    raw, rows = table(planned, found)
    path = Path(out_id1) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return rows, left
