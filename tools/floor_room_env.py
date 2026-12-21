# SPDX-License-Identifier: GPL-3.0-only
"""The floor-room setting of the CHIM collision (tools/floor_room.py, BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75).

In its own module, as every new collision setting (BUILD-UNIT-KEYS-REACH-64): tools/mesh_geometry_env.py is
import-time code of every bake that imports it, so a constant added there re-keys them all. No shared module imports
this one either: the actor bakes key mesh_geometry_env whole, so naming this setting in one of its functions put the
table into the key of every resident (BUILD-RESIDENTS-REKEYED-FLOOR-ROOM-75).

AMIWIND_COLLISION_FLOOR_ROOM:
- table (the default, a content input in the repository): the meshes of config/collision-floor-room.json, each
  measured (the rule clears a floor the convex pieces stood over, the hole checks pass, its cost recorded); only their
  units are built again;
- off: the method before, every mesh (a developer's A/B);
- all: every mesh of the CHIM frames' mesh loop, for measurement.
A release VERSION (rc or final) refuses off and all (mesh_geometry_env.refuse_in_release, and the build entry,
build_exclusions.resolve with waivers()): a shipped build takes the repository's default, never a machine's
environment.

The opening rule (floor_room.crosses_open, GHOSTGATE-PASSAGE-SEALED-HULL-75) is an option of a row:
config/collision-open-room.json lists the meshes that take it too (each one a row of the floor-room table as well,
measured: the rule opens room the convex pieces filled, the hole checks pass, its cost recorded). Under off no mesh
takes it; under table and all its meshes do (all puts the floor rule alone on every other mesh)."""
import os
from pathlib import Path

FLOOR_ROOM_VARIABLE = 'AMIWIND_COLLISION_FLOOR_ROOM'
FLOOR_ROOM_MODES = ('off', 'table', 'all')
FLOOR_ROOM_DEFAULT = 'table'
FLOOR_ROOM_TABLE = Path(__file__).resolve().parents[1] / 'config/collision-floor-room.json'
FLOOR_ROOM_FORMAT = 'aw-collision-floor-room-1'
OPEN_ROOM_TABLE = FLOOR_ROOM_TABLE.with_name('collision-open-room.json')
OPEN_ROOM_FORMAT = 'aw-collision-open-room-1'


def floor_room_mode(version=None):
    """The floor-room mode of this environment (FLOOR_ROOM_MODES); VERSION: refused for a release build when it is not
    the default."""
    mode = os.environ.get(FLOOR_ROOM_VARIABLE, '').strip() or FLOOR_ROOM_DEFAULT
    if mode not in FLOOR_ROOM_MODES:
        raise ValueError('%s must be %s, not %r' % (FLOOR_ROOM_VARIABLE, ', '.join(FLOOR_ROOM_MODES), mode))
    from mesh_geometry_env import refuse_in_release
    return refuse_in_release(FLOOR_ROOM_VARIABLE, mode, FLOOR_ROOM_DEFAULT, version)


def waivers():
    """The setting as a waiver name when it is not the default (build_exclusions.resolve, beside
    mesh_geometry_env.debug_collision_waivers): refused for rc and final builds."""
    mode = floor_room_mode()
    return [] if mode == FLOOR_ROOM_DEFAULT else ['%s=%s' % (FLOOR_ROOM_VARIABLE, mode)]


def floor_room_meshes(path=FLOOR_ROOM_TABLE):
    """{source path in lower case} of config/collision-floor-room.json (aw-collision-floor-room-1)."""
    import json
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('format') != FLOOR_ROOM_FORMAT or not isinstance(data.get('meshes'), dict):
        raise ValueError('%s: format %s with a meshes table expected' % (path, FLOOR_ROOM_FORMAT))
    from mesh_tables import tracked      # each cached result keys the rows it reads (BUILD-KEY-MESH-TABLE-WHOLE-54)
    return tracked({k.replace(chr(92), '/').casefold() for k in data['meshes']}, path)


def floor_room_applies(source, mode=None, meshes=None):
    """Whether the floor-room rule is in the profile of the mesh SOURCE under MODE (floor_room_mode)."""
    mode = floor_room_mode() if mode is None else mode
    if mode == 'all':
        return True
    if mode == 'off':
        return False
    return source.replace(chr(92), '/').casefold() in (floor_room_meshes() if meshes is None else meshes)


def open_room_meshes(path=OPEN_ROOM_TABLE, floor=FLOOR_ROOM_TABLE):
    """{source path in lower case} of config/collision-open-room.json (aw-collision-open-room-1), the meshes that take
    the opening rule too; each must be a row of the table FLOOR (the opening rule is an option of the floor rule)."""
    import json
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('format') != OPEN_ROOM_FORMAT or not isinstance(data.get('meshes'), dict):
        raise ValueError('%s: format %s with a meshes table expected' % (path, OPEN_ROOM_FORMAT))
    openings = {k.replace(chr(92), '/').casefold() for k in data['meshes']}
    without = openings - set(floor_room_meshes(floor))
    if without:
        raise ValueError('%s: openings without their row in %s: %s' % (path, Path(floor).name,
                                                                       ', '.join(sorted(without))))
    from mesh_tables import tracked
    return tracked(openings, path)


def open_room_applies(source, mode=None, meshes=None):
    """Whether the opening rule is in the profile of the mesh SOURCE under MODE (floor_room_mode): a mesh of
    config/collision-open-room.json, unless the mode is off."""
    mode = floor_room_mode() if mode is None else mode
    if mode == 'off':
        return False
    return source.replace(chr(92), '/').casefold() in (open_room_meshes() if meshes is None else meshes)
