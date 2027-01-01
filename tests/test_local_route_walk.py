# SPDX-License-Identifier: GPL-3.0-only
"""The local route walked as the engine walks it, on the main quest's way out of Arkngthand's Hall of Centrifuge (map
ri0affe0bf72, Interior, base game): from the ramp's top (ex_dwrv_wall40, reference 468521), where the v0.0.76-dev2 walk
stopped, over the Dwemer bridge (ex_dwrv_bridge10, 468519) to the load door beyond it (door_dwrv_load00, 369589);
INTERACT-CENTRIFUGE-HALL-DOOR-BLOCKED-76, LOCALROUTE-LIP-BETWEEN-POINTS-76, ROOM-WALL40-CONVEX-SINKS-RAMP-TOP-76.

The plans: the engine's local route search (engine/aga/src/aw_localroute.c with tests/aga_localroute_world.c), one after
the other as the LOCAL stage makes them (test_local_route_world.Planner.journey: the next lattice on no way, the next plan
from a partial one's end), toward the door's use box (its middle, the box's middle over its bottom) within DOOR_STOP.

The walk: aw_interact.c's local route frame: AW_LocalFollow (the same source) with AW_LR_LOOK and a route point's reach at
the walk speed (aw_pathfind_rules.c AW_RoutePointReach), the view turned to its point, the forward key at the walk speed;
off the route's line by more than AW_LR_OFF_TRACK, or no way along it (AW_PF_PASSED) for AW_IX_STALL_SECONDS: a failed
approach where he stands, facing that way, and the plans made again from there, at most AW_LR_REPLANS times; the frames a
plan takes (AW_LR_FRAME_TRACES probes each) spent standing. The player moved as aw_walk.c AW_WalkPlayer moves him with the
default rules (aw_step_rules 0, aw_jump_rules 1), ported below: the box held on a walkable floor within 0.5 under it (its
up speed the slope's), else off the ground by the original's gravity in OpenMW's physics steps (aw_move_rules.c
AW_MoveFlightSteps: AW_MOVE_GRAVITY and AW_MOVE_MAX_FALL_SPEED x AW_MOVE_UNIT_SCALE, steps of AW_MOVE_PHYSICS_STEP);
sv_phys.c SV_WalkMove: SV_FlyMove (4 bumps, ClipVelocity, the crease, the dead stop), blocked from the ground by a wall or
a slope too steep: from the frame's start up STEPSIZE, across, SV_TryUnstick when that made no progress, SV_WallFriction,
down STEPSIZE, kept only on walkable ground, else the move without the step; held, then glued to the ground within 8.75.

The room as the engine traces it, for both: the room map's own world and clip models by their hull (chim.room_scene
RoomScene; the engine's contact margin taken off along the move), every placement by the engine's own table trace
(chim_placed_clip.c through tests/aga_placed_table.c, the box world-aligned), merged as SV_Move merges them. The ramp's
and the bridge's tables (the bridge's store model, its four placements here) as the tree converts them for a room
placement (chim.placed.variant_unit_placed with the profile the CHIM rooms stage gives them: config/collision-room-plates
.json, config/collision-room-roof.json), in place of the build's.

Not modelled: actors, doors in the way, acceleration and friction (the level speed set to the walk speed every frame),
SV_CheckStuck. Skipped unless AW_LOCALROUTE_ROOM names a build run folder (its room map and store, its room export):

  AW_LOCALROUTE_ROOM=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_local_route_walk.py
"""
import ctypes
import json
import math
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
# src/ ahead of tools/: tools/mwad.py would hide the src/mwad package (BUILD-ACTOR-LIBRARY-MWAD-PATH-47)
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

F3 = ctypes.c_float * 3
F2 = ctypes.c_float * 2
MINS, MAXS = (-7.32, -7.12, -16.625), (7.32, 7.12, 16.625)   # the player's box (player_hull)
DIST_EPSILON = 0.03125                                      # the engine's contact margin (world.c)
STOP_EPSILON = 0.1                                          # sv_phys.c ClipVelocity
SAME_PLANE = .0001       # sv_phys.c: one plane met twice
STEPSIZE = 8.5                                              # sv_phys.c SV_WalkMove
HOLD, GLUE = 0.5, 8.75                                      # aw_walk.c AW_WalkPlayer's support() depths (aw_step_rules 0)

CENTRIFUGE = 'ri0affe0bf72'                     # "Arkngthand, Hall of Centrifuge", Interior, base game
RAMP = (468521, 'meshes/x/ex_dwrv_wall40.nif')  # scale 2, angles pitch -84.27 yaw -90 roll -90, origin -248 564 316
BRIDGE = ((468488, 468492, 468493, 468519), 'meshes/x/ex_dwrv_bridge10.nif')   # one store model; 468519 at -200 728 368
DOOR = (369589, (-235.18170, 970.24778, 383.50476), (-166.18170, 977.97047, 436.50476))   # door_dwrv_load00, use box
# where the walk starts, local map units: the v0.0.76-dev2 stop on the ramp's top (local -219 656 356) and five places
# round it on the ramp, 4 to 16 units off
STARTS = ((-219.0, 656.0), (-219.0, 648.0), (-227.0, 652.0), (-211.0, 652.0), (-235.0, 644.0), (-219.0, 640.0))
# a new character's walk and run (docs/PLAYER_MOVEMENT.md: Nord male, Speed 50, Athletics 35, nothing carried)
SPEEDS = (46.9, 98.4)
FRAME = 1.0 / 40.0
SECONDS = 40.0
DECK_Y, DECK_Z = 665.0, 380.0                   # on the bridge's deck: north of the ramp's end, the box's middle over it


def define(header, name):
    """#define NAME's value in the engine header HEADER (a number, or a quotient of two)"""
    text = (SRC / header).read_text(encoding='latin-1')
    m = re.search(r'#define\s+%s\s+\(?\s*(-?[\d.]+)f?\s*(?:/\s*([\d.]+)f?)?\s*\)?' % re.escape(name), text)
    if not m:
        raise AssertionError('no #define %s in %s' % (name, header))
    return float(m.group(1)) / (float(m.group(2)) if m.group(2) else 1.0)


def room_lump(folder, index, source, ref, profile, bevels):
    """The piece table (lump 4) of the model SOURCE placed as REF in a room, converted as the CHIM rooms stage converts
    it (chim.build: a tilted placement's model built untilted; the exact bevels or a hollow profile's room bevels;
    chim.placed.variant_unit_placed), with PROFILE (its room roof rule applied as room_roof's unit runs it) and BEVELS
    (the room's hollow bevels, chim.interior.room_hollow_bevels)"""
    import room_roof
    from chim import placed as P
    from chim.build import model_exact_bevels
    from chim.models import WALKABLE_EXACT
    from prepare_mesh_bsp import _prepare_model
    mi = next(i for i, m in enumerate(index['models']) if m['source'].replace(chr(92), '/').casefold() == source)
    model = index['models'][mi]
    task = (mi, model, profile, folder / 'scenery.mwpak', index['textures'])
    if profile.get('roof_collision_beyond') is not None:
        prepared = room_roof._run_with_roof(task, _prepare_model)[1]
    else:
        prepared = _prepare_model(task)[1]
    exact = model_exact_bevels(prepared[4])
    wall = int(bevels or 0) if profile.get('hollow_collision') else 0
    if wall:
        exact = WALKABLE_EXACT if wall == 1 else False
    if not P.untilted(ref['rotation_radians']):
        ref = P.untilt(ref)
    unit = {'ref': ref, 'data': prepared, 'texsize': profile.get('texture_size', 64), 'centre': [0.0, 0.0],
            'model': model, 'texture_shas': [t.get('sha256') for t in index['textures']], 'exact': exact,
            'hollow': bool(profile.get('hollow_collision')), 'qbsp': None, 'collision_cache': None, 'hull_patch': True,
            'weld': 'base', 'uv_scroll': 'off', 'keep_chain': False, 'placed': True}
    return bytes(P.variant_unit_placed(unit)['lumps'][4])


def tree_tables(build, room):
    """{reference: lump 4} for the ramp and the bridge's placements as the tree converts them, and the profiles given"""
    from chim.interior import room_hollow_bevels, room_plate_meshes, room_plates, room_settings
    from prepare_area import interior_visual_profile
    from prepare_mesh_bsp import rock_profile
    folder = Path(build) / 'chim-room-batches' / 'scene' / 'area-work' / room / 'source'
    if not (folder / 'scenery-index.json').is_file():
        raise unittest.SkipTest('%s holds no room export of %s' % (build, room))
    index = json.loads((folder / 'scenery-index.json').read_text(encoding='utf-8'))
    bevels = room_hollow_bevels(room_settings(room))
    plates = room_plate_meshes()
    out, profiles = {}, {}
    for refs, source in (((RAMP[0],), RAMP[1]), BRIDGE):
        model = next(m for m in index['models'] if m['source'].replace(chr(92), '/').casefold() == source)
        # the room default (prepare_mesh_bsp.rock_profile), a room roof listing's profile in its place
        # (prepare_area.interior_visual_profile), then the room plates rule (chim.interior.room_plates)
        listed = interior_visual_profile(source)
        profile = room_plates(source, dict(listed) if listed else rock_profile(model['source'], model['triangles']),
                              plates)
        profiles[source] = profile
        first = next(r for r in index['references'] if r['number'] == refs[0])
        lump = room_lump(folder, index, source, first, profile, bevels)
        for number in refs:
            out[number] = lump
    return out, profiles


class Trace:
    __slots__ = ('fraction', 'endpos', 'normal', 'startsolid', 'allsolid', 'ref')

    def __init__(self, fraction=1.0, normal=(0.0, 0.0, 0.0), startsolid=False, allsolid=False, ref=None):
        self.fraction, self.normal, self.startsolid, self.allsolid, self.ref = fraction, normal, startsolid, allsolid, ref


class EngineRoom:
    """A room map as the engine traces the player's box through it: its own world and clip models by their hull, every
    placement by its piece table (OVERRIDE {reference: lump 4} in place of the store's), merged as SV_Move merges them"""

    def __init__(self, map_path, lib, override):
        import numpy as np
        from chim import format as F
        from chim.cut import source_ref
        from chim.placed_clip import PlacedTable, table_pieces
        from chim.room_records import installed_room, store_model_images
        from chim.room_scene import RoomScene
        self.np, self.lib = np, lib
        self.scene = RoomScene(map_path, hull=1)
        room = installed_room(map_path)
        places = room['placements']
        images = store_model_images(Path(map_path).parent.parent, room['store'], [p['model'] for p in places])
        whole = self.scene.brushes
        self.scene.brushes = whole[:len(whole) - len(places)]
        self.keys, self.refs, lo, hi = [], [], [], []
        self.replaced = set()
        for p in places:
            ref = source_ref(p['ref'])
            table = override.get(ref)
            if table is None:
                table = bytes(F.read_brush_image(images[p['model']])[4])
            else:
                self.replaced.add(ref)
            k = lib.pt_add(table, len(table), F3(*p['angles']), F3(*p['origin']))
            if k < 0:
                raise AssertionError('the engine refuses the table of reference %s' % ref)
            shape = PlacedTable(table_pieces(table), p['angles'], p['origin'], MINS, MAXS)
            self.keys.append(k)
            self.refs.append(ref)
            lo.append(shape.lo)
            hi.append(shape.hi)
        self.lo, self.hi = np.array(lo, float), np.array(hi, float)
        self.traces = 0

    def move(self, start, end):
        """SV_Move of the player's box START -> END"""
        np = self.np
        self.traces += 1
        best = Trace()
        hit = self.scene.trace(start, end)
        if hit is not None:
            if hit['fraction'] <= 0:
                best = Trace(0.0, (0.0, 0.0, 0.0), True, True, 'the room map')
            else:
                length = math.dist(start, end)
                best = Trace(max(0.0, hit['fraction'] - DIST_EPSILON / length) if length > 0 else 0.0,
                             tuple(hit['normal']), ref='the room map')
        if not best.allsolid:
            a = np.minimum(start, end) + np.array(MINS) - 1
            b = np.maximum(start, end) + np.array(MAXS) + 1
            near = np.where((self.hi >= a).all(axis=1) & (self.lo <= b).all(axis=1))[0]
            out = (ctypes.c_float * 6)()
            for i in near:
                if not self.lib.pt_trace(self.keys[i], F3(*start), F3(*end), F3(*MINS), F3(*MAXS), out):
                    raise AssertionError('over the engine\'s scratch from %s to %s' % (start, end))
                t = Trace(float(out[0]), (float(out[1]), float(out[2]), float(out[3])), bool(out[4]), bool(out[5]),
                          self.refs[i])
                # world.c SV_ClipToLinks: an all solid, start solid or nearer hit replaces the trace (start solid kept)
                if t.allsolid or t.startsolid or t.fraction < best.fraction:
                    was = best.startsolid
                    best = t
                    best.startsolid = best.startsolid or was
                elif t.startsolid:
                    best.startsolid = True
                if best.allsolid:
                    break
        best.endpos = tuple(start[i] + best.fraction * (end[i] - start[i]) for i in range(3))
        return best

    def trace(self, start, end):
        """The probes' trace (test_local_route_world.World.trace): None for no hit, else fraction (0 in a solid: lr_floor
        and lr_sweep take a start in a solid as solid), normal and the reference met"""
        t = self.move(tuple(start), tuple(end))
        if t.startsolid or t.allsolid:
            return {'fraction': 0.0, 'normal': (0.0, 0.0, 0.0), 'reference': t.ref}
        if t.fraction >= 1:
            return None
        return {'fraction': t.fraction, 'normal': t.normal, 'reference': t.ref}


def clip_velocity(v, n):
    back = v[0] * n[0] + v[1] * n[1] + v[2] * n[2]
    out = [v[i] - n[i] * back for i in range(3)]
    return [0.0 if -STOP_EPSILON < x < STOP_EPSILON else x for x in out]


class Walker:
    """The player's box moved as aw_walk.c AW_WalkPlayer moves it (the module's docstring)"""

    def __init__(self, room, origin, gravity, fall_cap, physics_step, walkable):
        self.w, self.o, self.v, self.ground = room, list(origin), [0.0, 0.0, 0.0], True
        self.forward = (1.0, 0.0, 0.0)
        self.gravity, self.fall_cap, self.physics_step, self.walkable = gravity, fall_cap, physics_step, walkable

    def flight(self, vz, seconds):
        """aw_move_rules.c AW_MoveFlightSteps (no slowfall): the way moved up and the up speed after"""
        moved, n = 0.0, 0
        while seconds > 0 and n < 60:
            step = min(seconds, self.physics_step)
            seconds -= step
            moved += vz * step
            vz = max(vz - step * self.gravity, self.fall_cap)
            n += 1
        return moved, vz

    def fly_move(self, time, walks=False):
        blocked, planes, walks = 0, [], walks or self.ground      # he walks: the ground before the first contact
        original, primal, left, steptrace = list(self.v), list(self.v), time, None
        for _ in range(4):
            if not any(self.v):
                break
            end = [self.o[i] + left * self.v[i] for i in range(3)]
            t = self.w.move(tuple(self.o), tuple(end))
            if t.allsolid:
                self.v = [0.0, 0.0, 0.0]
                return 3, steptrace
            if t.fraction > 0:
                self.o, original, planes = list(t.endpos), list(self.v), []
            if t.fraction == 1:
                break
            nz = t.normal[2]
            if nz >= self.walkable:
                blocked |= 1
                self.ground = True
            if nz == 0 or 0 < nz < self.walkable:
                blocked |= 2
                steptrace = t
            left -= left * t.fraction
            if len(planes) >= 5:
                self.v = [0.0, 0.0, 0.0]
                return 3, steptrace
            if (walks and nz >= self.walkable and sum(self.v[k] * t.normal[k] for k in range(3)) > -2 * STOP_EPSILON and
                    any(all(abs(t.normal[k] - q[k]) < SAME_PLANE for k in range(3)) for q in planes)):
                self.v = [self.v[k] + t.normal[k] for k in range(3)]    # the same floor again: a unit a second off it
                continue
            planes.append(t.normal)
            for i in range(len(planes)):
                new = clip_velocity(original, planes[i])
                if all(j == i or sum(new[k] * planes[j][k] for k in range(3)) >= 0 for j in range(len(planes))):
                    break
            else:
                i = len(planes)
            if i != len(planes):
                self.v = new
            else:
                if len(planes) != 2:
                    self.v = [0.0, 0.0, 0.0]
                    return 7, steptrace
                a, b = planes
                d = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
                s = sum(d[k] * self.v[k] for k in range(3))
                self.v = [d[k] * s for k in range(3)]
            if sum(self.v[k] * primal[k] for k in range(3)) <= 0:
                self.v = [0.0, 0.0, 0.0]
                return blocked, steptrace
        return blocked, steptrace

    def push(self, delta):
        t = self.w.move(tuple(self.o), tuple(self.o[i] + delta[i] for i in range(3)))
        self.o = list(t.endpos)
        return t

    def try_unstick(self, oldvel):
        oldorg = list(self.o)
        for d in ((2, 0), (0, 2), (-2, 0), (0, -2), (2, 2), (-2, 2), (2, -2), (-2, -2)):
            self.push((d[0], d[1], 0.0))
            self.v = [oldvel[0], oldvel[1], 0.0]
            clip, _ = self.fly_move(0.1)
            if abs(oldorg[1] - self.o[1]) > 4 or abs(oldorg[0] - self.o[0]) > 4:
                return clip
            self.o = list(oldorg)
        self.v = [0.0, 0.0, 0.0]
        return 7

    def wall_friction(self, trace):
        n = trace.normal
        d = sum(n[k] * self.forward[k] for k in range(3)) + 0.5
        if d >= 0:
            return
        i = sum(n[k] * self.v[k] for k in range(3))
        side = [self.v[k] - n[k] * i for k in range(3)]
        self.v[0], self.v[1] = side[0] * (1 + d), side[1] * (1 + d)

    def walk_move(self, dt):
        oldground = self.ground
        self.ground = False
        oldorg, oldvel = list(self.o), list(self.v)
        clip, steptrace = self.fly_move(dt, oldground)
        if not clip & 2 or not oldground:
            return
        nosteporg, nostepvel = list(self.o), list(self.v)
        self.o = list(oldorg)
        self.push((0.0, 0.0, STEPSIZE))
        self.v = [oldvel[0], oldvel[1], 0.0]
        clip, steptrace2 = self.fly_move(dt)
        steptrace = steptrace2 or steptrace
        if clip and abs(oldorg[1] - self.o[1]) < DIST_EPSILON and abs(oldorg[0] - self.o[0]) < DIST_EPSILON:
            clip = self.try_unstick(oldvel)
        if clip & 2 and steptrace is not None:
            self.wall_friction(steptrace)
        down = self.push((0.0, 0.0, -STEPSIZE + oldvel[2] * dt))
        if down.fraction < 1 and down.normal[2] >= self.walkable:
            self.ground = True
            return
        self.o, self.v = nosteporg, nostepvel

    def support(self, depth):
        t = self.w.move(tuple(self.o), (self.o[0], self.o[1], self.o[2] - depth))
        return (not t.startsolid and not t.allsolid and t.fraction < 1 and t.normal[2] >= self.walkable), t

    def frame(self, dt, speed):
        self.v[0], self.v[1] = self.forward[0] * speed, self.forward[1] * speed
        held, air, end_vz = False, False, 0.0
        if self.v[2] <= 0:
            ok, t = self.support(HOLD)
            if ok:
                held, self.o, self.ground = True, list(t.endpos), True
                n = t.normal
                self.v[2] = -(n[0] * self.v[0] + n[1] * self.v[1]) / n[2]
        if not held:
            self.ground = False
            moved, end_vz = self.flight(self.v[2], dt)
            self.v[2], air = moved / dt, True
        self.walk_move(dt)
        if air and not self.ground:
            self.v[2] = end_vz
        if held:
            ok, t = self.support(GLUE)
            if ok:
                self.o, self.ground, self.v[2] = list(t.endpos), True, 0.0


def stand(room, x, y, z):
    """The box's middle resting at X Y: dropped from the first height under Z + 60 (4 apart) where it starts free"""
    for k in range(30):
        top = z + 60 - 4 * k
        t = room.move((x, y, top), (x, y, z - 60))
        if not t.startsolid:
            return None if t.fraction >= 1 else t.endpos[2]
    return None


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room map)')
class CentrifugeWalkOut(unittest.TestCase):
    """From the ramp's top, every start, at a walk and a run: the box reaches the bridge's deck and the route's end at
    the door. Up to v0.0.76-dev3 (the ramp's convex conversion, its top 1.2 to 8.5 under its authored triangles: a lip
    onto the deck of 8.52 to 10.89, past the step move's 8.5; the plans' rise between lattice points not judged as the
    walk takes it) none of these 12 runs reached the deck; the ramp's plates with the planner of then, 8 of 12."""

    def test_the_walk_from_the_ramp_to_the_door(self):
        import test_local_route_world as W
        from test_chim_placed_trace import engine
        build = os.environ['AW_LOCALROUTE_ROOM']
        look, off_track = define('aw_localroute.h', 'AW_LR_LOOK'), define('aw_localroute.h', 'AW_LR_OFF_TRACK')
        replans = int(define('aw_localroute.h', 'AW_LR_REPLANS'))
        passed, reach_frame = define('aw_pathfind.h', 'AW_PF_PASSED'), define('aw_pathfind.h', 'AW_PF_REACH_FRAME_MAX')
        stall = define('aw_interact.h', 'AW_IX_STALL_SECONDS')
        scale = define('aw_move.h', 'AW_MOVE_UNIT_SCALE')
        gravity = define('aw_move.h', 'AW_MOVE_GRAVITY') * scale
        fall_cap = define('aw_move.h', 'AW_MOVE_MAX_FALL_SPEED') * scale
        physics_step = define('aw_move.h', 'AW_MOVE_PHYSICS_STEP')
        walkable = define('quakedef.h', 'AW_WALKABLE_Z')
        lo, hi = DOOR[1], DOOR[2]
        goal = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] - MINS[2])
        tables, profiles = tree_tables(build, CENTRIFUGE)
        out = ['map %s, the ramp and the bridge as the tree converts them (%s); the walk %g s at most a run, frames of '
               '%.4f s' % (CENTRIFUGE, ', '.join('%s %s' % (s.rsplit('/', 1)[-1], sorted(p)) for s, p in profiles.items()),
                          SECONDS, FRAME)]
        runs, deck_runs, door_runs = 0, 0, 0
        with tempfile.TemporaryDirectory() as tmp:
            world = W.RoomWorld(build, tmp, CENTRIFUGE)
            room = EngineRoom(world.map, engine(tmp), tables)
            self.assertEqual(room.replaced, {RAMP[0], *BRIDGE[0]})
            world.baked = room
            lib = W.build(tmp)
            lib.AW_LocalFollow.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_int,
                                           ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_int),
                                           ctypes.c_float, ctypes.c_float, ctypes.POINTER(ctypes.c_float),
                                           ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float)]
            lib.lrw_fail_add.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float), ctypes.c_int,
                                         ctypes.c_double]
            cache = {}

            def journey(at, fails):
                key = (tuple(round(c, 1) for c in at), tuple(fails))
                if key not in cache:
                    lines = []
                    planner = W.Planner(lib, world, lines)
                    planner.fmt = W.local
                    for f in fails:
                        lib.lrw_fail_add(F3(*f[:3]), F2(*f[3:]), 0, ctypes.c_double(0))
                    ok, _, _, way = planner.journey(tuple(at), goal, W.DOOR_STOP, 'walk')
                    cache[key] = (ok, way, planner.frames, planner.plans)
                return cache[key]

            for sx, sy in STARTS:
                z = stand(room, sx, sy, 360.0)
                self.assertIsNotNone(z, 'no floor at local %g %g' % (sx, sy))
                for speed in SPEEDS:
                    runs += 1
                    reach = max(8.0, 1.2 * MAXS[0] + 2 * speed * min(FRAME, reach_frame))
                    p = Walker(room, (sx, sy, z), gravity, fall_cap, physics_step, walkable)
                    fails, t, n_replans, deck, how = [], 0.0, 0, False, 'out of time'
                    ok, way, frames, plans = journey(p.o, fails)
                    t += frames * FRAME
                    if len(way) < 2:
                        how = 'no route planned'
                    else:
                        route = (ctypes.c_float * (3 * len(way)))(*[c for q in way for c in q])
                        seg, best_along, best_at = ctypes.c_int(0), -1e9, t
                        while t < SECONDS:
                            to, along, off = F3(), ctypes.c_float(), ctypes.c_float()
                            st = lib.AW_LocalFollow(route, len(way), F3(*p.o), ctypes.byref(seg), look, reach, to,
                                                    ctypes.byref(along), ctypes.byref(off))
                            if st == 1:
                                at_door = (math.hypot(p.o[0] - goal[0], p.o[1] - goal[1]) <= W.DOOR_STOP + reach and
                                           p.o[2] > DECK_Z)
                                how = 'the route\'s end reached%s' % ('' if ok else ' (part of the way)')
                                door_runs += bool(ok and at_door)
                                break
                            why = None
                            if off.value > off_track:
                                why = 'off the route by %.1f' % off.value
                            if along.value > best_along + passed:
                                best_along, best_at = along.value, t
                            if why is None and t - best_at > stall:
                                why = 'no way along the route for %g s' % stall
                            if why:
                                if n_replans >= replans:
                                    how = 'blocked after %d replans (%s)' % (n_replans, why)
                                    break
                                n_replans += 1
                                fails.append((round(p.o[0], 2), round(p.o[1], 2), round(p.o[2], 2),
                                              round(p.forward[0], 3), round(p.forward[1], 3)))
                                ok, way, frames, n = journey(p.o, fails)
                                plans += n
                                t += frames * FRAME
                                if len(way) < 2:
                                    how = 'no route planned after a stall (%s)' % why
                                    break
                                route = (ctypes.c_float * (3 * len(way)))(*[c for q in way for c in q])
                                seg, best_along, best_at = ctypes.c_int(0), -1e9, t
                                continue
                            yaw = math.atan2(to[1] - p.o[1], to[0] - p.o[0])
                            p.forward = (math.cos(yaw), math.sin(yaw), 0.0)
                            p.frame(FRAME, speed)
                            t += FRAME
                            deck = deck or (p.o[1] > DECK_Y and p.o[2] > DECK_Z)
                    deck_runs += deck
                    out.append('from local %.0f %.0f %.2f at %.1f a second: %s at %.2f s, local %.1f %.1f %.1f; the deck '
                               '%s; %d plans, %d replans' % (sx, sy, z, speed, how, t, p.o[0], p.o[1], p.o[2],
                                                            'reached' if deck else 'NOT reached', plans, n_replans))
            for key, (ok, way, frames, plans) in sorted(cache.items(), key=lambda kv: (len(kv[0][1]), kv[0][0])):
                out.append('  plans from local %.0f %.0f %.0f (%d failed approaches): %s in %d plans, %d frames, by %s' % (
                    key[0][0], key[0][1], key[0][2], len(key[1]), 'found' if ok else 'not found', plans, frames,
                    ' '.join('(%.0f %.0f %.0f)' % q for q in way)))
            out.append('%d of %d runs reach the deck, %d the door; %d traces' % (deck_runs, runs, door_runs, room.traces))
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report + '\n')
        self.assertEqual(deck_runs, runs, report)
        self.assertEqual(door_runs, runs, report)


if __name__ == '__main__':
    unittest.main()
