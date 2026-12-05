#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Independent, fail-closed check of packaged initial actor support.

Runs on the host after placement baking. Reads actual BSPs and quantized MDLs;
does not move actors. Only explicitly ground-classified initial states are held
to standing contact. Authored airborne/dead states are reported separately.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from actor_grounding import initial_state
from audit_walkability import Scene, axes
from player_hull import lumps
from actor_frames import MAX_FRAMES
ACTOR_VERTEX_LIMIT=3072     # engine/aga/src/r_local.h MAXALIASVERTS (tests/test_skel_vertex_limit.py)


def entities(raw):
    return [dict(re.findall(r'"([^"\n]+)"\s+"([^"\n]*)"', block))
            for block in re.findall(r'\{[^{}]*\}', lumps(raw)[0].decode('cp1252'))]


def model_header_facts(raw):
    """The alias header's counts as text (ident, version, vertices, triangles, frames, skins, skin size), for errors."""
    if len(raw) < 84:
        return '%d bytes, shorter than the 84-byte header' % len(raw)
    h = struct.unpack_from('<4si3f3ff3f8if', raw)
    ident, version = h[0].decode('latin-1', 'replace'), h[1]
    ns, w, height, nv, nt, nf = h[12:18]
    return ('ident %s version %d, %d vertices, %d triangles, %d frames (limit %d), %d skins (limit 32), skin %dx%d'
            % (ident, version, nv, nt, nf, MAX_FRAMES, ns, w, height))


def named_model_frames(raw, name):
    """model_frames, whose refusals name the model and its header counts (ACTOR-MODEL-ERROR-UNNAMED-48: the build
    stopped with "Unsupported actor model" and no hint which of a town's residents it was)."""
    try:
        return model_frames(raw)
    except (ValueError, struct.error) as error:
        raise ValueError('%s: %s (%s)' % (name, error, model_header_facts(raw))) from error


def model_frames(raw):
    """Decode final quantized alias positions; reject unsupported grouped poses."""
    if len(raw)<84:raise ValueError('Truncated actor model')
    h=struct.unpack_from('<4si3f3ff3f8if',raw)
    ns,w,height,nv,nt,nf=h[12:18]
    # up to the renderer's MAXALIASVERTS (3,072): a skeletal resident with a whole hair goes past 2,000 vertices with
    # its model-budgets.txt line (SKEL-VERTEX-LIMIT-52; skeletal_actor.SKEL_VERTEX_LIMIT)
    if h[:2]!=(b'IDPO',6) or not 0<nv<=ACTOR_VERTEX_LIMIT or not 0<nf<=MAX_FRAMES or not 0<ns<=32:
        raise ValueError('Unsupported actor model')
    if not 0<w<=4096 or not 0<height<=480 or not 0<nt<=4096:
        raise ValueError('Invalid actor model counts')
    if not all(math.isfinite(v) for v in h[2:8]) or min(h[2:5])<=0:
        raise ValueError('Invalid actor model transform')
    at=84
    for _ in range(ns):
        if struct.unpack_from('<i',raw,at)[0]:raise ValueError('Grouped skin needs a support decoder')
        at+=4+w*height
    at+=nv*12+nt*16;frames=[]
    for _ in range(nf):
        if struct.unpack_from('<i',raw,at)[0]:raise ValueError('Grouped frame needs a support decoder')
        at+=28;points=[]
        for i in range(nv):
            xyz=struct.unpack_from('<3B',raw,at+i*4)
            points.append(tuple(xyz[k]*h[2+k]+h[5+k] for k in range(3)))
        at+=nv*4;frames.append(points)
    if at!=len(raw):
        # a skeletal actor (tools/skeletal_actor.py): one rest frame, then its "AWSB" block; the rest frame is the idle
        # pose the actor stands in, so it is the one grounded (the engine streams the block, model_alias_stream.inc)
        from skeletal_actor import BLOCK_HEAD, BLOCK_MAGIC, VERT_BYTES
        if not (nf==1 and raw[at:at+4]==BLOCK_MAGIC and len(raw)==at+BLOCK_HEAD+nv*VERT_BYTES):
            raise ValueError('Actor model length mismatch')
        return RestFrame(frames)
    return frames


class RestFrame(list):
    """A skeletal actor's poses as the ground check sees them: its one stored rest frame. Its layout (<model>.anm)
    names frames of the shared animation table, not of the model, so the rest frame is its idle pose to ground
    (SKEL-GROUND-LAYOUT-TABLE-52)."""
    skeletal = True


def idle_poses(frames, layout=None, intro=False):
    """The poses of FRAMES (model_frames) an actor stands in at its start: its layout's idle group, or the rest
    frame of a skeletal actor."""
    if getattr(frames, 'skeletal', False):
        return list(frames)
    from actor_frames import of_model
    return [frames[i] for i in of_model(len(frames), layout, intro).idle_range()]


def owner(maps, name, point):
    from town_config import runtime_towns
    for town in runtime_towns():
        area,prefix=town['name'],town['prefix']
        if name==area or re.fullmatch(prefix+r'\d{3}',name):
            directory=maps.parent/town['regions']
            if not directory.is_file():raise ValueError('Missing owner directory: '+area)
            for line in directory.read_text().splitlines()[1:]:
                v=line.split();x0,y0,x1,y1=map(float,v[1:5])
                if x0<=point[0]<x1 and y0<=point[1]<y1:
                    if not (maps/(v[0]+'.bsp')).is_file():raise ValueError('Missing owner BSP: '+v[0])
                    return v[0]
            raise ValueError('No owning core for actor in '+name)
    return name


def layout_idle(text):
    """(base, count) of the idle group in an animation kit layout (<model>.anm), or None when the layout
    has no idle group (ANIMKIT-GROUND-CHECK-LAYOUT-35). The layout is read by tools/actor_frames.py."""
    from actor_frames import parse
    return parse(text)[0].get('idle')


def resident_frames(raw, layout=None, intro=False):
    """A resident model's standing poses to check for ground contact: its idle group, as the model's
    frame layout declares it (tools/actor_frames.py: an animation kit layout <model>.anm beside the model,
    else the previous 8-frame idle or 21-frame town actor layout; anything else is refused)."""
    return idle_poses(model_frames(raw), layout, intro)


def layout_of(model_path):
    """The animation kit layout beside a model (<model>.anm), or None."""
    from actor_frames import layout_text
    return layout_text(model_path)


def contact_samples(frames, angles, intro=False, layout=None):
    """Every distinct low rendered vertex in the supported initial idle poses.

    frames: a whole model's poses; its idle group comes from its frame layout (tools/actor_frames.py:
    the kit layout given as `layout`, else the previous 8 idle / 21 town actor layouts; the intro has
    eight idle poses followed by talk/walk poses). An undeclared layout is refused, never skipped.
    This tests low mesh contact, not semantic left/right foot IK or all animation.
    """
    frames=idle_poses(frames, layout, intro)
    basis=axes(angles);samples={}
    for fi,points in enumerate(frames):
        low=min(p[2] for p in points)
        # A half-unit band includes the quantized soles without using the
        # collision-box minimum or mistaking a lowered origin for visible feet.
        for p in points:
            if p[2]>low+.5:continue
            world=tuple(sum(p[j]*basis[j][i] for j in range(3)) for i in range(3))
            key=tuple(round(v,5) for v in world)
            samples.setdefault(key,[]).append(fi)
    return samples


ACTOR_CLASSES = ('aw_npc', 'aw_corpse')
# What a CHIM room's actors are checked against (chim.room_scene.RoomScene.COLLISION; kept here so the receipt needs
# no CHIM import when the image has no CHIM room)
ROOM_COLLISION = 'store models (each placement turned by its record angles), piece tables not read'
CONTACT_ERRORS = (ValueError, KeyError, OSError, struct.error)


def _scan_map(path):
    """Worker: one map's payload hash and its actor entities, in file order."""
    raw = Path(path).read_bytes()
    actors = [e for e in entities(raw) if e.get('classname') in ACTOR_CLASSES]
    return Path(path).name, hashlib.sha256(raw).hexdigest(), actors


def _scan_map_shell(path):
    """Worker: _scan_map plus whether the map is a room shell (chim.interior.is_shell_map: no placed mesh, no
    collision of its own until the image makes it a CHIM room)."""
    from chim.interior import is_shell_map
    return _scan_map(path) + (is_shell_map(Path(path).read_bytes()),)


def _scan_owned(task):
    """Worker: _scan_map (or _scan_map_shell) of one map and owner() for each of its actors, in file order.

    owner() reads the town table (town_config.runtime_towns, every town's settings) and a town's core table for each
    actor: 7.3 s for the 2,743 actors of the v0.0.72-dev4 image check, on the parent alone, which held the map reads
    to under two cores (12 s; 4.5 s here; BUILD-IMAGE-QUEUE-STALL-62). Here it runs on the workers with the same
    arguments; each answer goes back as ('owner', name), or ('raise', the exception) for the audit to raise where it
    asks (that actor's row), or None when the origin does not read as numbers (the audit's own read refuses it
    first)."""
    maps, path, shells = task
    scanned = (_scan_map_shell if shells else _scan_map)(path)
    from map_files import map_stem
    stem = map_stem(scanned[0])
    owners = []
    for e in scanned[2]:
        try:
            point = tuple(map(float, e['origin'].split()))
        except Exception:
            owners.append(None)
            continue
        try:
            owners.append(('owner', owner(Path(maps), stem, point)))
        except Exception as exc:   # raised by the audit only if it reaches this actor's owner
            owners.append(('raise', exc))
    return scanned + (owners,)


def _owned(answer, maps, stem, point):
    """The owner of an actor from _scan_owned's ANSWER: its name, its exception raised, or owner() asked here."""
    if answer is None:
        return owner(maps, stem, point)
    if answer[0] == 'raise':
        raise answer[1]
    return answer[1]


# A resident of a room shell before the image: the room has no collision to stand on until the image installs it as
# a CHIM room, and the image's actor check measures it there on the store models (CHIM-ROOM-SHELL-ACTORS-EARLY-48)
SHELL_DEFERRED = 'deferred-to-chim-room'


def _measure_target(task):
    """Worker: every contact measurement whose canonical owner is one map.

    Returns per request ('ok', measured, failures) or ('error', message): the
    same values and messages the serial audit produced row by row.
    """
    path, requests = task
    scene = None
    results = []
    from map_files import is_chim_room
    room = is_chim_room(path)
    for point, samples in requests:
        try:
            measured = []
            failures = []
            for local, frames in samples:
                foot = tuple(point[k]+local[k] for k in range(3))
                if scene is None:  # built at the first sample, as the serial audit did
                    if room:
                        # a CHIM room: its actors stand on store models (chim.room_scene.RoomScene)
                        from chim.room_scene import RoomScene
                        scene = RoomScene(path, hull=0)
                    else:
                        scene = Scene(Path(path).read_bytes(), hull=0)
                hit = scene.floor((foot[0], foot[1], foot[2]+2), 6)
                sample = dict(foot=foot, frames=sorted(set(frames)), support_status=hit['status'])
                if hit['status'] == 'supported':
                    sample.update(gap=foot[2]-hit['height'], support_reference=hit['reference'])
                    if sample['gap'] < -.5 or sample['gap'] > 1.0:
                        failures.append(sample)
                else:
                    failures.append(sample)
                measured.append(sample)
            results.append(('ok', measured, failures))
        except CONTACT_ERRORS as exc:
            results.append(('error', str(exc)))
    return results


def _measure_cost(task):
    """The order key of a _measure_target task: the number of actors measured on its map. On the v0.0.72-dev4 image
    check's 837 maps (651-745 s of work), largest first by it came within 0.6 s of largest first by the measured
    seconds, simulated on 24 workers; by samples or by map bytes about the same."""
    return len(task[1])


def audit(maps, jobs=1, chim_frames=None, defer_shells=False):
    """Audit every packaged actor; jobs > 1 reads maps and measures in workers.

    Map reading/parsing, each actor's owner() and contact measurement are
    independent per map and run in the shared pool (tools/build_parallel.py);
    the measurements are handed out largest first. Canonical-owner selection,
    overlap-copy comparison, model hashing and row/error order stay serial in
    sorted map order: the first copy of a placement is the canonical one, and
    the receipt's key order is part of its bytes. Output equals jobs=1.

    defer_shells (a scene stage's check, before the image): residents of a room shell map are classified and
    recorded as SHELL_DEFERRED instead of measured; the image's check (defer_shells off) measures them on the CHIM
    room, and a shell still in the image is measured as before and refused.
    """
    from build_parallel import ordered_map
    from map_files import is_chim_room, map_file, map_stem, scene_maps
    maps = Path(maps)
    # every x.bsp and every CHIM room map (IMAGE-ROOM-MAPS-LATE-PASSES-48: the glob of x.bsp checked 0 of the 93
    # room actors once the rooms were CHIM rooms); CHIM frame residents come in through chim_frames
    paths = scene_maps(maps)
    rooms = {map_stem(p.name) for p in paths if is_chim_room(p)}
    from room_actor_bake import room_exceptions
    room_kept = room_exceptions() if rooms else {}
    rows = []; placements = {}; hashes = {}; copies = 0; owner_seen = set()
    model_cache = {}
    pending = {}

    def poses(name):
        p = Path(name)
        if p.is_absolute() or '..' in p.parts:
            raise ValueError('Unsafe actor model path')
        if name not in model_cache:
            raw = (maps.parent/p).read_bytes()
            hashes[name] = hashlib.sha256(raw).hexdigest()
            model_cache[name] = (named_model_frames(raw, name), layout_of(maps.parent/p))
        return model_cache[name]
    shells = set()
    # each actor's owner() is asked on the workers beside its map's read (_scan_owned)
    scanned = ordered_map(_scan_owned, [(str(maps), p, defer_shells) for p in paths], max(1, min(jobs, len(paths))))
    for name, sha, actors, *shell, owners in scanned:
        stem = map_stem(name)
        if shell and shell[0]:
            shells.add(stem)
        map_seen = set()
        hashes['maps/'+name] = sha
        for e, answer in zip(actors, owners):
            copies += 1
            row = dict(map=stem, reference=e.get('aw_ref'), source_id=e.get('aw_source_id'),
                       name=e.get('netname'), model=e.get('model'))
            if stem in rooms:
                row['collision'] = ROOM_COLLISION
            try:
                if not row['source_id']: raise ValueError('Missing original actor identity')
                state = initial_state(row['source_id'], e.get('aw_ref')); row['initial_state'] = state
                kept = room_kept.get((stem, e.get('aw_ref'))) if stem in rooms else None
                if state == 'ground' and kept and kept[0] == row['source_id'].casefold():
                    # a CHIM room resident decided case by case to stay where the game data puts it
                    # (config/actor_room_placements.json 'authored', ROOM-ACTORS-FLOATING-48)
                    state = 'authored'; row.update(initial_state=state, exception_reason=kept[1])
                if int(e.get('aw_ground_mode', -1)) != int(state != 'ground'):
                    raise ValueError('Entity support mode disagrees with classified source')
                if (e['classname'] == 'aw_corpse') != (state == 'authored_dead'):
                    raise ValueError('Death pose/classification mismatch')
                point = tuple(map(float, e['origin'].split())); angles = tuple(map(float, e.get('angles', '0 0 0').split()))
                if len(point) != 3 or len(angles) != 3 or not all(map(math.isfinite, point+angles)):
                    raise ValueError('Invalid actor transform')
                target = _owned(answer, maps, stem, point); row['owner'] = target
                identity = e.get('aw_ref') or ('intro:'+e.get('aw_intro_role', ''))
                key = (target, identity)
                if identity in map_seen: raise ValueError('Duplicate placed reference inside one scene')
                map_seen.add(identity)
                if stem == target: owner_seen.add(key)
                signature = (row['source_id'], row['model'], point, angles, state)
                if key in placements:
                    if signature != placements[key]: raise ValueError('Overlap copy differs from canonical placement')
                    continue
                placements[key] = signature; row['position'] = point
                if state != 'ground':
                    row['status'] = 'explicit-exception'; rows.append(row); continue
                if target in shells:
                    row['status'] = SHELL_DEFERRED; rows.append(row); continue
                frames, layout = poses(row['model'])
                samples = contact_samples(frames, angles, bool(float(e.get('aw_intro_role', 0))), layout)
                requests = pending.setdefault(target, [])
                row['_pending'] = (target, len(requests))
                requests.append((point, list(samples.items())))
            except CONTACT_ERRORS as exc:
                row.update(status='invalid', error=str(exc))
            rows.append(row)
    targets = sorted(pending)
    tasks = [(map_file(maps, target), pending[target]) for target in targets]
    # largest first by the number of actors measured on the map (results still in map order): in map order the long
    # CHIM rooms came late and the pool ran at 11 of 24 cores (v0.0.72-dev4 image check: 837 maps, 40.7-45.2 s in map
    # order, 28.6-29.8 s largest first, the 24-worker ideal 27.4-28.7 s; BUILD-IMAGE-QUEUE-STALL-62)
    measured = dict(zip(targets, ordered_map(_measure_target, tasks, max(1, min(jobs, len(tasks))),
                                             cost=_measure_cost)))
    errors = []
    for row in rows:
        if '_pending' in row:
            target, index = row.pop('_pending')
            result = measured[target][index]
            if result[0] == 'error':
                row.update(status='invalid', error=result[1])
            else:
                _, samples, failures = result
                gaps = [m['gap'] for m in samples if 'gap' in m]
                row.update(status='failed-contact' if failures else 'grounded', sample_count=len(samples),
                           minimum_gap=min(gaps) if gaps else None, maximum_gap=max(gaps) if gaps else None,
                           failures=failures)
                if failures:
                    errors.append(dict(**{k: row[k] for k in ('map', 'reference', 'source_id')},
                                       error='Initial mesh contact outside support tolerance'))
                continue
        if row.get('status') == 'invalid':
            errors.append(row.copy())
    # CHIM-native town residents live in their frame and are fitted on its collision by the town stage
    # (tools/chim_town.py ground_actors); its fit results are judged here like the map actors
    # (BUILD-ACTOR-GATE-CHIM-FRAMES-36): only 'supported' passes, anything else is unresolved
    frame_rows = []
    for town, results in sorted((chim_frames or {}).items()):
        for r in results:
            row = dict(map=town + '-chim', reference=r.get('reference'), source_id=r.get('source_id'),
                       status='grounded' if r.get('status') == 'supported' else 'failed-frame-fit',
                       frame_status=r.get('status'), mesh_contact=r.get('mesh_contact'))
            frame_rows.append(row)
            if row['status'] != 'grounded':
                errors.append(dict(map=row['map'], reference=row['reference'], source_id=row['source_id'],
                                   error='CHIM frame resident not supported on the frame collision (%s)'
                                   % r.get('status')))
    rows += frame_rows
    if not copies and not frame_rows: errors.append(dict(error='No actor placements found'))
    for key in sorted(placements.keys()-owner_seen):  # set order varies between runs
        errors.append(dict(owner=key[0], reference=key[1], error='Canonical owner omits its actor placement'))
    return dict(format=1, status='failed' if errors else 'passed', placement_copies=copies,
                distinct_placements=len(placements), summary=dict(Counter(r['status'] for r in rows)),
                tolerance={'minimum_gap': -.5, 'maximum_gap': 1.0, 'sole_band': .5},
                scope='Initial ground-resident idle poses, packaged point collision, explicit source classification; no moving platforms, footsteps, IK or future animation proof.',
                rows=rows, errors=errors, payload_sha256=hashes,
                **({'chim_frame_actors': len(frame_rows)} if frame_rows else {}),
                **({'chim_rooms': room_summary(rooms, rows)} if rooms else {}))


def room_summary(rooms, rows):
    """Per CHIM room: what its actors were checked against and how they came out (a room with no actor says so)."""
    out = {}
    for room in sorted(rooms):
        mine = [r for r in rows if r.get('map') == room]
        out[room] = dict(collision=ROOM_COLLISION, actors=len(mine),
                         summary=dict(sorted(Counter(r['status'] for r in mine).items())))
    return out


def waivable(error):
    """Findings a maintainer may accept for a private test: ordinary mesh contact, and a CHIM town frame resident not
    supported on its frame collision (owner 2026-10-16, v0.0.41-dev2: three Vivec frame residents). Nothing else."""
    return (error == 'Initial mesh contact outside support tolerance'
            or error.startswith('CHIM frame resident not supported on the frame collision ('))


def load_approved_report(path):
    """Read an explicit owner baseline; only ordinary contact findings qualify."""
    raw = Path(path).read_bytes()
    report = json.loads(raw)
    if (report.get('format') != 1 or report.get('status') != 'failed'
            or not report.get('errors') or not report.get('payload_sha256')
            or report.get('tolerance') != {'minimum_gap': -.5, 'maximum_gap': 1.0, 'sole_band': .5}
            or any(row.get('status') == 'invalid' for row in report.get('rows', []))
            or any(not waivable(error.get('error') or '') for error in report['errors'])):
        raise ValueError('Approved report must contain only unresolved mesh-contact findings')
    return report, hashlib.sha256(raw).hexdigest()


FINDINGS_SCOPE = ('actor findings: every row (map, reference, pose samples, gaps, support), every '
                  'error and the counts equal the approved audit; payload hashes not compared '
                  '(image assembly rewrites map and model bytes; world maps were never approved findings)')


def evidence(report, before_world=False, findings_only=False):
    # The early check has no vf terrain yet; it compares every other payload hash.
    # findings_only (image step, private test): the maintainer approved the findings,
    # not the bytes of maps that image assembly rewrites. Every row and error is
    # still compared exactly; never reduce the comparison to a count.
    view = dict(report)
    if findings_only:
        view.pop('payload_sha256', None)
    elif before_world:
        view['payload_sha256'] = {name: value for name, value in report['payload_sha256'].items()
                                 if not re.fullmatch(r'maps/vf[0-9]{4}\.bsp', name)}
    return json.dumps(view, sort_keys=True, separators=(',', ':'), allow_nan=False)


def require(maps, output, allow_known=None, before_world=False, findings_only=False, jobs=1, chim_frames=None,
            empty_scene=None, defer_shells=False):
    approved = None
    if before_world and findings_only:
        raise ValueError('Choose one actor comparison scope')
    if allow_known:
        if Path(allow_known).resolve() == Path(output).resolve():
            raise ValueError('Approved actor report must be separate from the new audit output')
        approved, approved_hash = load_approved_report(allow_known)
    report = audit(maps, jobs=jobs, chim_frames=chim_frames, defer_shells=defer_shells)
    if empty_scene and report['errors'] == [{'error': 'No actor placements found'}]:
        report.update(status='not-applicable', errors=[], empty_scene=empty_scene)
    raw = json.dumps(report, indent=2) + '\n'
    Path(output).write_bytes(raw.encode('utf-8'))
    acceptance = {'status': 'not-applicable' if report['status'] == 'not-applicable' else 'passed',
                  'unresolved': len(report['errors']),
                  'production_gate_passed': report['status'] == 'passed',
                  'report_sha256': hashlib.sha256(raw.encode('utf-8')).hexdigest(),
                  'comparison_scope': ('before-world; vf payload not yet present' if before_world else
                                       FINDINGS_SCOPE if findings_only else 'complete packaged BSP/actor payload')}
    if report['status'] not in ('passed', 'not-applicable'):
        if approved is None:
            raise ValueError(f"Actor placement gate failed: {len(report['errors'])} unresolved cases; see {output}")
        if evidence(report, before_world, findings_only) != evidence(approved, before_world, findings_only):
            raise ValueError(f'Actor report differs from approved baseline; refusing private-test waiver; see {output}')
        acceptance.update(status='owner-accepted-known-findings', approved_report_sha256=approved_hash)
        print(f"WARNING: PRIVATE TEST ONLY: {len(report['errors'])} unchanged actor-contact findings accepted explicitly. Production actor gate DID NOT PASS.", flush=True)
    # Keep the on-disk audit unmodified and failed. Acceptance is separate evidence.
    report['acceptance'] = acceptance
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('maps',type=Path);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();require(a.maps,a.out)


if __name__=='__main__':main()
